"""Isolated .30 Windows AMD64 BuildForge scalar ABI, not product qualification."""
import ctypes,hashlib,json,os,shutil,sys,subprocess
from pathlib import Path
from ctypes import wintypes
from stage030 import stage,sha,need,run
ROOT=Path(__file__).resolve().parents[2]
PINS={
"blood/main.blood":"2d5ced788e550bca8ee9f587e4a5a74a95ebf89c28357a613ccb0f715450196f",
"blood/package.blood":"c0f0a90f14931f0273983875ae3d5534cfc3a5dd2dffb094ea78ff24a706729d",
"blood/policy.blood":"59a50de2de09e4a2f64cbcb416adcf392d0e3d0c03d4ea1550cb52627e91fc4c",
"blood/tests.blood":"6aad1270f8ef4b65ffeb31105194a3480d32e25f8b510775cf862ce1216c2b5b",
"blood/LICENSE":"a7224fa67c7badc6acb4ab2b7253e22511fb6d4e9f884b02f8e6924aa862c4bd",
"blood/toolchain.lock.json":"531ce527ff11dd96ae0aa202ca1d1262b5cbb9ce40f7735707229b7bf3664f86",
"blood/windows/ci_windows.py":"5d39b0aa47e4d9064cae2c52923b4be667b35e8812d9a6655135c1999ec02930",
"blood/windows/pe_probe.py":"d7be789fff9b3d47cc5b3a2ec03e93c7d070e69f0137e1fa888ee918247dd953",
"blood/windows/win_observe.py":"6fae5cfa6be645d4a861e4e8e0f5facfab04aa3e162d0222633b0d3d3ce28bbc",
"blood/windows/stage_archive.py":"c75ba1f6cd11c2289af0c4dcf1ba6ad1ebe89a56c54ee340159e3ee6c7c69533",
"blood/windows/pins-windows.json":"5e39e6e522b8780298226814b8788a2ca9efda6fed1fa14da839a82de0d9471b",
"blood/elf_audit.py":"74557ea7c35def3e36b91ecabd8333b99a2a77ded521e99a0a7f6c38beba82c4",
"elf_compat.py":"e727b8eba74e3ec04e94f8f43800523f81c1b4ee3ae73356ec47d634f498c3cf"}
def check_pins():
 for n,h in PINS.items():
  p=ROOT/n;need(p.is_file() and not p.is_symlink() and sha(p)==h,"source digest differs: "+n)
def helpers():
 check_pins()
 sys.path.insert(0,str(ROOT/"blood/windows"))
 import ci_windows,pe_probe,win_observe
 return ci_windows,pe_probe,win_observe
def worker(d):
 ci,pe,_=helpers();host=ci.native_x64();p=d/"component.dll"
 need(p.is_file() and not p.is_symlink(),"not actual local library");p=p.resolve(strict=True);before=pe.inspect(p)
 abi=pe.inprocess_pair(host["host_machine"],host["process_machine"],host["caller"],before);need(abi["route"]=="windows-x64-native-host","not native route")
 lib=ctypes.CDLL(str(p),winmode=0x100|0x800)
 k=ctypes.WinDLL("kernel32.dll",use_last_error=True);fn=k.GetModuleFileNameW;fn.argtypes=[wintypes.HMODULE,wintypes.LPWSTR,wintypes.DWORD];fn.restype=wintypes.DWORD
 buf=ctypes.create_unicode_buffer(32768);n=fn(lib._handle,buf,len(buf))
 need(0<n<len(buf)-1 and os.path.samefile(buf.value,p) and sha(Path(buf.value))==before["sha256"],"loaded DLL identity differs")
 lib.blood_thread_enter.argtypes=[];lib.blood_thread_enter.restype=ctypes.c_int32
 lib.blood_thread_leave.argtypes=[];lib.blood_thread_leave.restype=None
 lib.blood_last_trap_code.argtypes=[];lib.blood_last_trap_code.restype=ctypes.c_int32
 need(sha(d/"tests.blood")==PINS["blood/tests.blood"],"fixture mismatch")
 rows=ci.parse_vectors(d,"buildforge_page",636);call=lib.buildforge_pt_load_mask_v1;call.argtypes=[ctypes.c_uint64]*6;call.restype=ctypes.c_int32
 passes=ci.registered_passes(lib,[(call,args,want) for sym,args,want,typ in rows])
 need(len(passes)==5 and len({t for t,n in passes})==5 and all(n==636 for t,n in passes),"incomplete native ABI proof")
 need(sha(p)==before["sha256"] and sha(d/"tests.blood")==PINS["blood/tests.blood"],"fixture changed")
 print(json.dumps({"native_dll_cases":636,"native_dll_calls":sum(n for t,n in passes),"distinct_registered_threads":5,"per_thread_cases":[n for t,n in passes],"trap_checked_every_call":True,"actual_loaded_dll_matches":True,"actual_caller_dll_abi":abi["route"],"caller_sha256":abi["caller_sha256"],"dll_sha256":abi["dll_sha256"]},sort_keys=True))
def main():
 ci,pe,obs=helpers();ci.native_x64();archive,tc,scratch=map(Path,sys.argv[1:4])
 pin=json.loads(Path(__file__).with_name("full-census.json").read_text());stage(archive,tc,pin)
 for name in pin["profile"]["exe"]:
  script=scratch/"verify-signature.ps1";script.write_text("param([string]$p) $s=Get-AuthenticodeSignature -LiteralPath $p; if ($s.Status -ne 'Valid' -or !$s.TimeStamperCertificate -or $s.SignerCertificate.Subject -notmatch 'Anomaly Innovations') { exit 1 }; Write-Output 'Official signed compiler trust PASS'",encoding="utf-8")
  run(["pwsh","-NoProfile","-File",script,tc/name],os.environ.copy(),scratch)
 work=scratch/"source";work.mkdir()
 for n in ("main.blood","package.blood","policy.blood","tests.blood"):shutil.copyfile(ROOT/"blood"/n,work/n)
 env=ci.isolated_sdk_env(os.environ)
 for n in ("home","tmp","cache"):(scratch/n).mkdir()
 env.update(HOME=str(scratch/"home"),USERPROFILE=str(scratch/"home"),LOCALAPPDATA=str(scratch/"home"),APPDATA=str(scratch/"home"),TEMP=str(scratch/"tmp"),TMP=str(scratch/"tmp"),BLOOD_PKG_CACHE=str(scratch/"cache"),BLOOD_TOOLCHAIN="local",BLOOD_STD_STORE=str(tc/"share/blood/std-store"),BLOOD_CC=os.environ["BLOOD_CC"],BLOOD_OFFLINE="1",BLOOD_NO_VERDICT_CACHE="1",SOURCE_DATE_EPOCH="0")
 b=tc/"bin/blood.exe"
 need(run([b,"--version"],env,work).strip()==pin["expected_upstream_banner"],"wrong compiler banner")
 run([b,"check","--offline"],env,work);run([b,"--frozen","check","--offline"],env,work)
 for eng,mode in (("vm","--dev"),("native","--dev"),("native","--release")):
  t=run([b,"--frozen","test","--engine",eng,mode,"--offline"],env,work);need("picked=16 executed=16 passed=16 failed=0 skipped=0 refused=0" in t,"incomplete suite")
 smoke=work/"component-smoke.exe";dll=work/"component.dll";hdr=work/"component.h"
 run([b,"--frozen","build","--target","windows-x64","--emit","exe","--release","--offline","-o",smoke],env,work)
 proof,out,err=obs.run_observed(smoke,[],work,env,0x8664,0x8664)
 need(proof["rc"]==0 and proof["actual_image_matches"] and proof["process_executed"] and proof["architecture"]["route"]=="windows-x64-native-host" and out==b"Detached synthetic parity prototype.\n" and not err,"smoke proof")
 run([b,"--frozen","build","--target","windows-x64","--emit","cdylib","--emit-header",hdr,"--release","--offline","-o",dll],env,work)
 python=Path(sys.executable);proof,out,err=obs.run_observed(python,["-B",Path(__file__).resolve(),"--worker",work],work,env,0x8664,0x8664,timeout=300)
 need(proof["rc"]==0 and proof["actual_image_matches"] and proof["process_executed"] and proof["architecture"]["route"]=="windows-x64-native-host" and not err,"actual caller proof")
 result=json.loads(out);need(result["caller_sha256"]==proof["image"]["sha256"] and result["dll_sha256"]==sha(dll) and result["native_dll_calls"]==3180 and result["distinct_registered_threads"]==5 and result["actual_loaded_dll_matches"] is True,"incomplete native receipt")
 txt=run([python,"-B",ROOT/"blood/elf_audit.py","--repo",ROOT,"--built-lib",dll,"--scratch",scratch],env,work);audit=json.loads(txt)
 need(audit["synthetic_files_vs_actual_parser"]==264 and audit["outcomes"]=={"malformed":184,"none":44,"4k":28,"4k+16k":8},"parser scope mismatch")
 check_pins()
 print(json.dumps({"scope":"native Windows x64 BuildForge synthetic component only","fixture_ref":"a6b35bd5d879dc2a029f69de077cad72003d2916","checkout_commit":os.environ.get("GITHUB_SHA"),"archive_sha256":pin["profile"]["archive_sha256"],"store":pin["store"],"compiler":pin["expected_upstream_banner"],"suite_each":16,"suite_runs":3,"native":result,"synthetic_parser_cases":264,"smoke_sha256":sha(smoke),"header_sha256":sha(hdr),"release":False},sort_keys=True))
if __name__=="__main__":
 if len(sys.argv)==3 and sys.argv[1]=="--worker":worker(Path(sys.argv[2]).resolve())
 else:main()
