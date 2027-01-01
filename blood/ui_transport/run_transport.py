"""Fixed synthetic transport; native replay only, no live user build."""
import ctypes,hashlib,json,os,platform,re,struct,subprocess,sys
from pathlib import Path
SRC=Path(__file__).resolve().parent
ROOT=SRC.parent.parent
SHARED=SRC.parent/"ui_offscreen"
EVENTS=SRC.parent/"ui_events"
assert hashlib.sha256((EVENTS/"run_events.py").read_bytes()).hexdigest()=="8a070ca5106db431a6f5a30f37c7999fc2c28b232c5ff93d0258d67dde8ccca4","event runner source pin"
sys.path.insert(0,str(EVENTS))
from run_events import stage_event_preview,PINS,stage,sha,need,run,pe_x64
from fixed_transport import fixture
def main():
 need(os.name=="nt" and platform.machine().lower() in ("amd64","x86_64") and struct.calcsize("P")==8,"native Windows x64")
 a,b=ctypes.c_ushort(),ctypes.c_ushort();k=ctypes.WinDLL("kernel32",use_last_error=True);k.GetCurrentProcess.restype=ctypes.c_void_p;k.IsWow64Process2.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ushort),ctypes.POINTER(ctypes.c_ushort)]
 need(k.IsWow64Process2(k.GetCurrentProcess(),ctypes.byref(a),ctypes.byref(b)) and a.value==0 and b.value==0x8664,"not native AMD64")
 need(len(sys.argv)==5,"archive,toolchain,scratch,upstream")
 archive,tc,scratch,upstream=map(Path,sys.argv[1:5]);profile=json.loads((SHARED/"full-census.json").read_text());stage(archive,tc,profile)
 for n in profile["profile"]["exe"]:
  script=scratch/"trust.ps1";script.write_text("param([string]$p) $s=Get-AuthenticodeSignature -LiteralPath $p; if ($s.Status -ne 'Valid' -or !$s.TimeStamperCertificate -or $s.SignerCertificate.Subject -notmatch 'Anomaly Innovations') { exit 1 }; Write-Output 'Official signed compiler trust PASS'",encoding="utf-8");run(["pwsh","-NoProfile","-File",script,tc/n],os.environ.copy(),scratch)
 work=scratch/"ui-workspace";work.mkdir()
 run([sys.executable,"-B",SHARED/"stage_vendor.py",upstream,work/"vendor"],os.environ.copy(),scratch)
 stage_event_preview(work)
 data,records=fixture((ROOT/"engine.py").read_bytes())
 (work/"probe"/"transport_fixture_tests.blood").write_bytes(data)
 transport_sha=hashlib.sha256(data).hexdigest()
 print(json.dumps({"stage":"actual-fixed-child-pipe","cases":[{k:v for k,v in r.items() if k!="lines"} for r in records],"transcript_source_sha256":transport_sha,"fixture_replay":True},sort_keys=True),flush=True)
 allowed={"PATH","SYSTEMROOT","WINDIR","COMSPEC","PATHEXT","INCLUDE","LIB","LIBPATH","PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMW6432","SYSTEMDRIVE","VSINSTALLDIR","VCINSTALLDIR","VCTOOLSINSTALLDIR","WINDOWSSDKDIR","WINDOWSSDKVERSION","UNIVERSALCRTSDKDIR","UCRTVERSION"}
 env={n.upper():v for n,v in os.environ.items() if n.upper() in allowed}
 for n in ("home","tmp","cache"):(scratch/n).mkdir()
 env.update(HOME=str(scratch/"home"),USERPROFILE=str(scratch/"home"),LOCALAPPDATA=str(scratch/"home"),APPDATA=str(scratch/"home"),TEMP=str(scratch/"tmp"),TMP=str(scratch/"tmp"),BLOOD_PKG_CACHE=str(scratch/"cache"),BLOOD_TOOLCHAIN="local",BLOOD_TOOLCHAIN_AUTO="0",BLOOD_OFFLINE="1",BLOOD_STD_STORE=str(tc/"share/blood/std-store"),BLOOD_CC=os.environ["BLOOD_CC"],BLOOD_NO_VERDICT_CACHE="1")
 cc=env["BLOOD_CC"];cv=run([cc,"--version"],env,work);match=re.search(r"clang version (\d+)",cv);need(match and int(match[1])>=19,"Clang19+ required");vendor=work/"vendor/pkg/ui"
 flags=["--target=x86_64-pc-windows-msvc","-std=c23","-fsyntax-only","-DWIN32_LEAN_AND_MEAN","-DNOMINMAX","-DUNICODE","-D_UNICODE","-DCOBJMACROS"]
 run([cc,*flags,*["-I"+str(vendor/x) for x in (".","win","mac")],vendor/"win/d3d12_win.c"],env,work)
 for n in ("d3d12","dxgi","dwrite","dcomp","dwmapi","imm32","ole32","oleaut32","dxguid","user32","gdi32"):
  need(any((Path(p)/(n+".lib")).is_file() for p in env["LIB"].split(";") if p),"missing SDK library: "+n)
 compiler=tc/"bin/blood.exe";need(run([compiler,"--version"],env,work).strip()==profile["expected_upstream_banner"],"compiler banner")
 run([compiler,"check","forge_render.main","--offline"],env,work,timeout=600)
 tests=("BuildForge fixed child pipe transcript drives native synthetic preview",)
 results=[]
 for name in tests:
  t=run([compiler,"test","--list","-k",name,"--offline"],env,work,timeout=600);need("listed=1 picked=1 executed=0 passed=0 failed=0 skipped=0 refused=0" in t,"named test census")
  v=subprocess.run([str(compiler),"test","--engine","vm","--dev","-k",name,"--offline"],env=env,cwd=work,capture_output=True,timeout=600)
  vt=(v.stdout+v.stderr).decode("utf-8","replace");print(vt,end="",flush=True)
  if v.returncode==0:
   need("picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0" in vt,"VM suite incomplete");vm="passed"
  else:
   need(name=="BuildForge fixed child pipe transcript drives native synthetic preview" and "host effects require native execution" in vt and "picked=1 executed=0 passed=0 failed=0 skipped=0 refused=1" in vt,"unexpected VM refusal");vm="refused-host-effects"
  t=run([compiler,"test","--engine","native","--dev","-k",name,"--offline"],env,work,timeout=600);need("picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0" in t,"native test incomplete")
  results.append(dict(name=name,vm=vm,native="passed"))
 exe=scratch/"forge-transport-preview.exe"
 run([compiler,"build","forge_render.main","--target","x86_64-pc-windows-msvc","--release","--offline","-o",exe],env,work,timeout=900);pe_x64(exe)
 print(json.dumps(dict(stage="synthetic-transport-native-replay",entry="forge_render.main",exe_sha256=sha(exe),compiler=profile["expected_upstream_banner"],native_host="0x8664",tests=results,source_pins=PINS,transport_source_sha256=transport_sha,synthetic_subprocess=True,actual_pipe=True,live_native_pipe=False,interactive_launched=False,engine_launched=False,audio_playback=False,release=False),sort_keys=True),flush=True)
if __name__=="__main__":main()
