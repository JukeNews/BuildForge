"""Only a pure .30 detached configuration fixture; no application/engine launch."""
import ctypes,hashlib,json,os,platform,shutil,struct,sys
from pathlib import Path
SRC=Path(__file__).resolve().parent
ROOT=SRC.parent.parent
SHARED=SRC.parent/"ui_offscreen"
sys.path.insert(0,str(SHARED))
from stage030 import stage,sha,need,run
def main():
 need(os.name=="nt" and platform.machine().lower() in ("amd64","x86_64") and struct.calcsize("P")==8,"native Windows x64")
 a,b=ctypes.c_ushort(),ctypes.c_ushort();k=ctypes.WinDLL("kernel32",use_last_error=True);k.GetCurrentProcess.restype=ctypes.c_void_p;k.IsWow64Process2.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ushort),ctypes.POINTER(ctypes.c_ushort)]
 need(k.IsWow64Process2(k.GetCurrentProcess(),ctypes.byref(a),ctypes.byref(b)) and a.value==0 and b.value==0x8664,"not native AMD64")
 need(len(sys.argv)==4,"archive,toolchain,scratch")
 archive,tc,scratch=map(Path,sys.argv[1:4]);profile=json.loads((SHARED/"full-census.json").read_text());stage(archive,tc,profile)
 for n in profile["profile"]["exe"]:
  script=scratch/"trust.ps1";script.write_text("param([string]$p) $s=Get-AuthenticodeSignature -LiteralPath $p; if ($s.Status -ne 'Valid' -or !$s.TimeStamperCertificate -or $s.SignerCertificate.Subject -notmatch 'Anomaly Innovations') { exit 1 }; Write-Output 'Official signed compiler trust PASS'",encoding="utf-8")
  run(["pwsh","-NoProfile","-File",script,tc/n],os.environ.copy(),scratch)
 work=scratch/"config-fixture";work.mkdir()
 shutil.copyfile(SRC/"config.blood",work/"config.blood")
 (work/"package.blood").write_bytes(b'Package {name:"forge_config_fixture",entry:"forge_config_fixture.main",caps:[]}\n')
 # Oracle parses selected pinned source AST nodes only; no application or engine import/execution.
 run([sys.executable,"-B",SRC/"source_oracle.py",ROOT,work/"oracle_tests.blood"],os.environ.copy(),scratch)
 need(sha(work/"oracle_tests.blood")=="124a232ed9f6ecd1e8dad0c0e38fd6957625e922ab0f55da4191b2613dd9e399","generated source oracle fixture identity")
 allowed={"PATH","SYSTEMROOT","WINDIR","COMSPEC","PATHEXT","INCLUDE","LIB","LIBPATH","PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMW6432","SYSTEMDRIVE","VSINSTALLDIR","VCINSTALLDIR","VCTOOLSINSTALLDIR","WINDOWSSDKDIR","WINDOWSSDKVERSION","UNIVERSALCRTSDKDIR","UCRTVERSION"}
 env={n.upper():v for n,v in os.environ.items() if n.upper() in allowed}
 for n in ("home","tmp","cache"):(scratch/n).mkdir()
 env.update(HOME=str(scratch/"home"),USERPROFILE=str(scratch/"home"),LOCALAPPDATA=str(scratch/"home"),APPDATA=str(scratch/"home"),TEMP=str(scratch/"tmp"),TMP=str(scratch/"tmp"),BLOOD_PKG_CACHE=str(scratch/"cache"),BLOOD_TOOLCHAIN="local",BLOOD_TOOLCHAIN_AUTO="0",BLOOD_OFFLINE="1",BLOOD_STD_STORE=str(tc/"share/blood/std-store"),BLOOD_CC=os.environ["BLOOD_CC"],BLOOD_NO_VERDICT_CACHE="1")
 b=tc/"bin/blood.exe"
 need(run([b,"--version"],env,work).strip()==profile["expected_upstream_banner"],"compiler banner")
 run([b,"check","--offline"],env,work,timeout=600)
 listing=run([b,"test","--list","--offline"],env,work,timeout=600)
 need("listed=3 picked=3 executed=0 passed=0 failed=0 skipped=0 refused=0" in listing,"unexpected test census")
 result=run([b,"test","--engine","native","--dev","--offline"],env,work,timeout=600)
 need("picked=3 executed=3 passed=3 failed=0 skipped=0 refused=0" in result,"native config fixture incomplete")
 print(json.dumps(dict(stage="pure detached configuration fixture",compiler=profile["expected_upstream_banner"],native_host="0x8664",native_tests_passed=3,app_sha256=sha(ROOT/"app.py"),engine_sha256=sha(ROOT/"engine.py"),fixture_sha256=sha(work/"config.blood"),oracle_tests_sha256=sha(work/"oracle_tests.blood"),oracle_checks=1323,actual_profile_persistence=False,actual_engine_launch=False,command_construction=False,production_ui=False,release=False),sort_keys=True),flush=True)
if __name__=="__main__":main()
