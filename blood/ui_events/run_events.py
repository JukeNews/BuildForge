"""Isolated native source-level BuildForge event adapter; no engine process, audio or desktop launch."""
import ast,contextlib,ctypes,hashlib,io,json,os,platform,re,shutil,struct,subprocess,sys
from pathlib import Path
SRC=Path(__file__).resolve().parent
ROOT=SRC.parent.parent
SHARED=SRC.parent/"ui_offscreen"
BASE=SRC.parent/"ui_interactive"
if hashlib.sha256((BASE/"run_interactive.py").read_bytes()).hexdigest()!="6e8ac28af5bdf7fcf9a835659b6de1bf548fa439cc35e56bd9f42daa15ad0280":raise RuntimeError("preserved polished staging gate differs")
sys.path.insert(0,str(BASE))
from run_interactive import stage_preview
from stage030 import stage,sha,need,run,pe_x64
PINS={"engine":"afa137a0629f0fe63bd37dd7d991ed55b1d78d52a571a70b475bbb813f41d09d","app":"73b997f0e342a37efcd44046e8d6062874d126bc6fa88b372438e13c193bf7cd","baseline-preview":"acf779af1494162405f17d6c3f21cfa453828a8287cc71d074f89b33e6b77457","adapter":"ee02c3802cf84c37111b7ee443d6aba5028961e8eabb3f825c482aad5d28bf07","preview":"28428ec9f73504133217059cb451ecb66416550f0bebb1aa15c07e50c36016cd","preview-test":"73558cf85354e2f1ad3a15014439a5a7088dd0c7910917b99d604073b896cf52","producer-fixture":"06e483816e06f6931ca7fd66614a234886f71850fb415f3776a2c4bce6bb9216"}
PATCHES=[["reset_clock:bool=false, began:u64=0 }","reset_clock:bool=false, began:u64=0, build:forge_events.State=forge_events.State{} }"],["let state=if s.reduced{","let state=if forge_events.has_session(s.build){forge_events.label(s.build)}else if s.reduced{"],["v.text(\"state\",state,value)","v.text(\"state\",state,value)\n                if forge_events.has_session(s.build){v.text(\"progress\",forge_events.counts_label(s.build),caption)}"],[".Sound=>s.sound=!s.sound",".Sound=>{s.sound=!s.sound;forge_events.set_sound(mut s.build,s.sound)}"],["fn preview_rgba(s:Preview,tick:u64)->Vec<u8>{","fn preview_running(s:Preview)->bool {if forge_events.has_session(s.build){forge_events.motion_active(s.build)}else{s.animate}}\nfn preview_apply_line(mut s:Preview,j:u64,line:str,t:u64)->bool {forge_events.consume(mut s.build,j,line,t)}\nfn preview_rgba(s:Preview,tick:u64)->Vec<u8>{"],["forge_frame(s.theme,s.style,s.animate,tick","forge_frame(s.theme,s.style,preview_running(s),tick"],["render_pose(s.animate,tick","render_pose(preview_running(s),tick"],["if app.animate&&app.motion","if preview_running(app)&&app.motion"]]
def producer_fixture():
 need(sha(ROOT/"engine.py")==PINS["engine"],"actual engine producer changed")
 need(sha(ROOT/"app.py")==PINS["app"],"actual app drain/job architecture changed")
 node=next(x for x in ast.parse((ROOT/"engine.py").read_bytes()).body if isinstance(x,ast.FunctionDef) and x.name=="event")
 # Only the exact pinned pure JSONL emitter. Do not import engine, invoke run/plan, or start any child.
 need(ast.unparse(node)=="def event(kind, **fields):\n    print(json.dumps({'event': kind, **fields}, ensure_ascii=True), flush=True)","unexpected producer helper")
 scope={"json":json};exec(compile(ast.Module(body=[node],type_ignores=[]),"<pinned-engine-event>","exec"),scope)
 def emit(kind,fields):
  out=io.StringIO()
  with contextlib.redirect_stdout(out):scope["event"](kind,**fields)
  return out.getvalue()
 progress=emit("progress",dict(done=1,total=2,active=1,queued=0,ram=4.0,seconds=1,stopping=False,cancelled=False,budget=100,target=1,reserve=1.0,priority="scheduler only",active_units=[],compiled=1,cached=0,failed=0))
 receipt=emit("finished",dict(expected_units=2,compiled=1,cached=1,failed=0,all_translated_objects_ready=True,android_link_verified=False,device_execution_verified=False,stopped=False,cancelled=False,selected_cancel_requests=[],retry_overrides={},mixed_flags=False,link_requested=False,track_dependencies=False))
 fixture='namespace forge_events\ntest "BuildForge exact producer JSONL shape" {\n    let s=State{}\n    assert begin(mut s,1u64,false)\n    let _=take_stop(mut s)\n    assert accepted(mut s,1u64,0u64)\n    assert consume(mut s,1u64,'+json.dumps(progress)+',1u64)\n    assert s.done==1u64 && s.total==2u64\n    assert consume(mut s,1u64,'+json.dumps(receipt)+',2u64)\n    exited(mut s,1u64,0i64,3u64);drained(mut s,1u64,4u64);joined(mut s,1u64,5u64)\n    assert s.phase==.Success && s.done==2u64\n}\n'
 data=fixture.encode();need(hashlib.sha256(data).hexdigest()==PINS["producer-fixture"],"actual producer fixture differs")
 return data
def stage_event_preview(work):
 stage_preview(work)
 probe=work/"probe"
 need(sha(probe/"preview.blood")==PINS["baseline-preview"],"polished source pin")
 preview=(probe/"preview.blood").read_bytes().decode("utf-8")
 for before,after in PATCHES:
  need(preview.count(before)==1,"event preview patch context differs");preview=preview.replace(before,after,1)
 need(hashlib.sha256(preview.encode()).hexdigest()==PINS["preview"],"event preview candidate pin")
 (probe/"preview.blood").write_bytes(preview.encode())
 for n,k in [("events.blood","adapter"),("preview_events_tests.blood","preview-test")]:
  need(sha(SRC/n)==PINS[k],"event adapter source pin: "+n)
  shutil.copyfile(SRC/n,probe/n);need(sha(probe/n)==PINS[k],"staged event source pin: "+n)
 (probe/"producer_fixture_tests.blood").write_bytes(producer_fixture())
 need(sha(probe/"producer_fixture_tests.blood")==PINS["producer-fixture"],"staged producer pin")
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
 tests=("BuildForge adapter rejects malformed JSON and stale jobs","BuildForge adapter waits receipt exit drain and join","BuildForge silent clink queue only two start and one verified end","BuildForge cancel mute fault and watchdog invalidate cues","BuildForge adapter twelve admissible receipt barrier orders","BuildForge exact producer JSONL shape","BuildForge synthetic event status is visible through preserved preview")
 results=[]
 for name in tests:
  t=run([compiler,"test","--list","-k",name,"--offline"],env,work,timeout=600);need("listed=1 picked=1 executed=0 passed=0 failed=0 skipped=0 refused=0" in t,"named test census")
  v=subprocess.run([str(compiler),"test","--engine","vm","--dev","-k",name,"--offline"],env=env,cwd=work,capture_output=True,timeout=600)
  vt=(v.stdout+v.stderr).decode("utf-8","replace");print(vt,end="",flush=True)
  if v.returncode==0:
   need("picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0" in vt,"VM suite incomplete");vm="passed"
  else:
   need(name=="BuildForge synthetic event status is visible through preserved preview" and "host effects require native execution" in vt and "picked=1 executed=0 passed=0 failed=0 skipped=0 refused=1" in vt,"unexpected VM refusal");vm="refused-host-effects"
  t=run([compiler,"test","--engine","native","--dev","-k",name,"--offline"],env,work,timeout=600);need("picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0" in t,"native test incomplete")
  results.append(dict(name=name,vm=vm,native="passed"))
 exe=scratch/"forge-event-preview.exe"
 run([compiler,"build","forge_render.main","--target","x86_64-pc-windows-msvc","--release","--offline","-o",exe],env,work,timeout=900);pe_x64(exe)
 print(json.dumps(dict(stage="synthetic-event-preview",entry="forge_render.main",exe_sha256=sha(exe),compiler=profile["expected_upstream_banner"],native_host="0x8664",tests=results,source_pins=PINS,interactive_launched=False,engine_launched=False,audio_playback=False,release=False),sort_keys=True),flush=True)
if __name__=="__main__":main()
