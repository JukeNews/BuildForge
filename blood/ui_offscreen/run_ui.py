"""Native Windows x64 Blood UI probe; toy or pinned real-anvil offscreen readback, or explicit hold."""
import ctypes,hashlib,json,os,platform,re,shutil,struct,subprocess,sys
from pathlib import Path
from stage030 import stage,sha,need,run,pe_x64
SRC=Path(__file__).resolve().parent
PINS={"probe/main.blood":"f8939bfe174ea731f79b5defc1613c8eaccb5e519d0985e4ab4279c3b88583ab","probe/package.blood":"aa060e818f8094120788b66f9750da4155d5c24d6937b89f57c8c13586c41905","workspace.blood":"893dd81910e80cf28fa6bae0cacf1def1b8c783c9fb439232cafc2d56897420d"}
ANVIL_SOURCE_SHA="d710e04b0ffe87e1d240aef0a60d57894ffcc7a1676ece2a3fe45c9282d4920b"
ANVIL_RENDER_SHA="33b1f7684674f6fc6b41bf84b746d218e0be07dc0399029d9b48caa6f8cd4460"
def main():
 need(len(sys.argv) in (5,6),"expected archive,toolchain,scratch,upstream[,anvil]")
 mode=sys.argv[5] if len(sys.argv)==6 else "toy"
 need(mode in ("toy","anvil"),"unknown probe mode")
 pins=dict(PINS)
 if mode=="anvil":pins.update({"probe/anvil.blood":ANVIL_SOURCE_SHA,"probe/render.blood":ANVIL_RENDER_SHA})
 entry="forge_probe.anvil.main" if mode=="anvil" else "forge_probe.main"
 name="actual anvil controls reach four sampled states" if mode=="anvil" else "probe toggle is actually reachable"
 frames=4 if mode=="anvil" else 2
 need(os.name=="nt" and platform.machine().lower() in ("amd64","x86_64") and struct.calcsize("P")==8,"native Windows x64")
 a,b=ctypes.c_ushort(),ctypes.c_ushort();k=ctypes.WinDLL("kernel32",use_last_error=True);k.GetCurrentProcess.restype=ctypes.c_void_p;k.IsWow64Process2.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ushort),ctypes.POINTER(ctypes.c_ushort)]
 need(k.IsWow64Process2(k.GetCurrentProcess(),ctypes.byref(a),ctypes.byref(b)) and a.value==0 and b.value==0x8664,"not native AMD64")
 archive,tc,scratch,upstream=map(Path,sys.argv[1:5]);profile=json.loads((SRC/"full-census.json").read_text());stage(archive,tc,profile)
 for n in profile["profile"]["exe"]:
  script=scratch/"trust.ps1";script.write_text("param([string]$p) $s=Get-AuthenticodeSignature -LiteralPath $p; if ($s.Status -ne 'Valid' -or !$s.TimeStamperCertificate -or $s.SignerCertificate.Subject -notmatch 'Anomaly Innovations') { exit 1 }; Write-Output 'Official signed compiler trust PASS'",encoding="utf-8");run(["pwsh","-NoProfile","-File",script,tc/n],os.environ.copy(),scratch)
 work=scratch/"ui-workspace";work.mkdir()
 run([sys.executable,"-B",SRC/"stage_vendor.py",upstream,work/"vendor"],os.environ.copy(),scratch)
 for n,h in pins.items():
  source=(SRC.parent/"gui_preview/blood/render.blood") if n=="probe/render.blood" else SRC/n
  need(sha(source)==h,"probe source pin: "+n)
  if n=="probe/render.blood":need(source.stat().st_size==4607,"canonical renderer byte count")
  p=work/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,p);need(sha(p)==h,"copied source pin: "+n)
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
 run([compiler,"check",entry,"--offline"],env,work,timeout=600)
 t=run([compiler,"test","--list","-k",name,"--offline"],env,work,timeout=600);need("listed=1 picked=1 executed=0 passed=0 failed=0 skipped=0 refused=0" in t,"named probe test census")
 # UI FakeShell still reaches host-bound definitions. Preserve actual VM refusal as a separate negative, never a suite pass.
 v=subprocess.run([str(compiler),"test","--engine","vm","--dev","-k",name,"--offline"],env=env,cwd=work,capture_output=True,timeout=600)
 vt=(v.stdout+v.stderr).decode("utf-8","replace");print(vt,end="",flush=True)
 if v.returncode==0:
  need("picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0" in vt,"VM suite incomplete");vm_result="passed"
 else:
  need("host effects require native execution" in vt and "picked=1 executed=0 passed=0 failed=0 skipped=0 refused=1" in vt,"unexpected VM refusal");vm_result="refused-host-effects"
 t=run([compiler,"test","--engine","native","--dev","-k",name,"--offline"],env,work,timeout=600);need("picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0" in t,"actual native named test incomplete")
 exe=scratch/("forge-anvil.exe" if mode=="anvil" else "forge-probe.exe");run([compiler,"build",entry,"--target","x86_64-pc-windows-msvc","--release","--offline","-o",exe],env,work,timeout=900)
 pe_x64(exe);digest=sha(exe);print(json.dumps(dict(stage="native-compile",mode=mode,entry=entry,exe_sha256=digest,compiler=profile["expected_upstream_banner"],native_host="0x8664",native_suite_count=1,vm_result=vm_result,release=False),sort_keys=True),flush=True)
 try:r=subprocess.run([str(exe)],env=env,cwd=work,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
 except subprocess.TimeoutExpired:raise RuntimeError("GPU HOLD: native offscreen driver timeout, not a pass") from None
 print(json.dumps(dict(stage="offscreen-readback",mode=mode,frames=frames,rc=r.returncode,output_sha256=hashlib.sha256(r.stdout).hexdigest(),error_sha256=hashlib.sha256(r.stderr).hexdigest(),same_exe=sha(exe)==digest),sort_keys=True),flush=True)
 if r.returncode==2:raise RuntimeError("GPU HOLD: native offscreen surface unavailable; compile only")
 need(r.returncode==0 and sha(exe)==digest,"native GPU control/readback failed")
 print(json.dumps(dict(scope=f"native GPU offscreen {frames}-frame readback, no desktop/engine/audio",mode=mode,entry=entry,frames=frames,samples_per_frame=8 if mode=="anvil" else 16,state_activations=3 if mode=="anvil" else 1,sampled_animation=mode=="anvil",compiler=profile["expected_upstream_banner"],vendor_commit="c28f09053cb2fdabfd3bd6ee6aa8222ad3614309",vendor_blobs=584,source_pins=pins,exe_sha256=digest,native_suite_count=1,vm_result=vm_result,actual_offscreen_pass=True,release=False),sort_keys=True))
if __name__=="__main__":main()
