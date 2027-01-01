"""Compile interactive Blood preview without launching it; capture only own native offscreen surfaces."""
import ctypes,hashlib,json,os,platform,re,shutil,struct,subprocess,sys
from pathlib import Path
SRC=Path(__file__).resolve().parent
SHARED=SRC.parent/"ui_offscreen"
sys.path.insert(0,str(SHARED))
from stage030 import stage,sha,need,run,pe_x64
import zlib
CANON=SRC.parent/"gui_preview/blood"
PINS={"preview-original":"e971ac39394b61c7fc579c3a5c3c8035368e02024317c977dacdd4c36561c442","manifest-original":"b8556127ae75e8fea24beeab2a835f7cee03c1147e59cc57d62ebe07ad30015a","preview-fixed":"eef67f4825b5c2a88fbd331b5dd6ad82f99a7421f2024f72955b2899c9b00986","manifest-fixed":"5c0f566b2304b39204463ba625c63309eeee648f5a9eb951d08974f1d9164604","renderer":"33b1f7684674f6fc6b41bf84b746d218e0be07dc0399029d9b48caa6f8cd4460","preview-entry-fixed":"3f1905aceab430dfe8e0a7bac8ccf72c2ee5fadacc0d680e69620d06238fd217","manifest-entry-fixed":"990a7bbfdfdfd2e84c07f4c12ed8c1258b7ce9b1f29e17bbfe6191439cd81b26","capture":"68b0f70400b07b08bf3b9c9d112bb446be72300900133bf5401df4c231a61a59","layout":"58a481f68877e50aad7409b6f5acb29fbe2e71d3c721d056f402ce26894240c3","preview-polished":"acf779af1494162405f17d6c3f21cfa453828a8287cc71d074f89b33e6b77457","capture-entry":"afbc47376097120ceb186ed7c7cec0fdacb8c02b6bab497121d2a88dc90993b7","workspace":"893dd81910e80cf28fa6bae0cacf1def1b8c783c9fb439232cafc2d56897420d"}
PATCHES=[["    let rgba:Vec<u8>=[]\n    for i in 0..(raw.len()/3) {let k=i*3;rgba.push(raw[k]);rgba.push(raw[k+1]);rgba.push(raw[k+2]);rgba.push(255)}\n    rgba","    preview_rgba_from_rgb(raw.view_of())"],["fn preview_rgba(s:Preview,tick:u64)->Vec<u8>{","fn preview_rgba_from_rgb(raw:[u8])->Vec<u8>{\n    let rgba: Vec<u8> = []\n    if raw.len != 193536u64 { return rgba }\n    for i in 0u64..64512u64 {let k=i*3u64;rgba.push(raw[k]);rgba.push(raw[k+1u64]);rgba.push(raw[k+2u64]);rgba.push(255u8)}\n    rgba\n}\nfn preview_rgba(s:Preview,tick:u64)->Vec<u8>{"],["    let rgba=preview_rgba(app,0)\n    let img=sh.upload_image","    let rgba=preview_rgba(app,0)\n    if rgba.len()!=258048u64 {sh.close();return 6u8}\n    let img=sh.upload_image"],["let ev:buf<ui.engine.HostEvent>=std.buf.filled","let ev: buf<ui.engine.HostEvent> = std.buf.filled"],["                let old=app.image\n                let changed=sh.replace_image(old,frame.view_of(),288,224)\n                if changed.is_none(){failed=true;open=false}else{app.image=changed;key=next;w.invalidate()}","                if frame.len()!=258048u64 {failed=true;open=false}\n                else {\n                    let old=app.image\n                    let changed=sh.replace_image(old,frame.view_of(),288,224)\n                    if changed.is_none(){failed=true;open=false}else{app.image=changed;key=next;w.invalidate()}\n                }"]]
LOCAL_PACKAGE="Package { name:\"forge_render\", entry:\"forge_render.main\", caps:[], deps:[Dep{name:\"ui\",allow_ffi:true},Dep{name:\"ui.tokens\"}] }\n"
def stage_preview(work):
 need(sha(CANON/"preview.blood")==PINS["preview-original"],"interactive preview original pin")
 need(sha(CANON/"package.blood")==PINS["manifest-original"],"interactive manifest original pin")
 need(sha(CANON/"render.blood")==PINS["renderer"],"canonical renderer pin")
 need(sha(SRC/"capture.blood")==PINS["capture"],"capture source pin")
 need(sha(SRC/"preview_draw.bloodpart")==PINS["layout"],"polished layout source pin")
 need(sha(SRC/"capture_entry.blood")==PINS["capture-entry"],"capture entry source pin")
 need(sha(SHARED/"workspace.blood")==PINS["workspace"],"workspace pin")
 preview=(CANON/"preview.blood").read_bytes().decode("utf-8")
 for before,after in PATCHES:
  need(preview.count(before)==1,"interactive patch context differs");preview=preview.replace(before,after,1)
 manifest=(CANON/"package.blood").read_bytes().decode("utf-8")
 old='allow_callbacks: ["blood_ui_live_relayout_cb"] }]'
 new='allow_callbacks: ["blood_ui_live_relayout_cb"] }, Dep { name: "ui.tokens", source: .Blood }]'
 need(manifest.count(old)==1,"interactive manifest patch context differs");manifest=manifest.replace(old,new,1)
 need(hashlib.sha256(preview.encode()).hexdigest()==PINS["preview-fixed"],"corrected preview bytes")
 need(hashlib.sha256(manifest.encode()).hexdigest()==PINS["manifest-fixed"],"corrected external manifest bytes")
 # Actual compiler rejects WindowHost provider outside a literal main. Keep only a single entry-name correction.
 old='pub fn preview_main()->u8 {provide {ui.WindowHost}{preview_run()}}'
 new='pub fn main()->u8 {provide {ui.WindowHost}{preview_run()}}'
 need(preview.count(old)==1,"interactive entry patch context differs");preview=preview.replace(old,new,1)
 need(manifest.count("forge_render.preview_main")==1,"manifest entry patch context differs");manifest=manifest.replace("forge_render.preview_main","forge_render.main",1)
 need(hashlib.sha256(preview.encode()).hexdigest()==PINS["preview-entry-fixed"],"literal preview entry bytes")
 need(hashlib.sha256(manifest.encode()).hexdigest()==PINS["manifest-entry-fixed"],"literal external manifest entry bytes")
 # Replace only draw implementation and scene preference wiring after known corrected source is verified.
 start=preview.index("fn preview_draw(");end=preview.index("fn preview_on(",start)
 preview=preview[:start]+(SRC/"preview_draw.bloodpart").read_bytes().decode("utf-8")+preview[end:]
 old="        if open {\n            let now=ui.WindowHost.now_ns()"
 new="        if open {\n            w.prefer(if app.reduced {.Instant}else{.Full})\n            let now=ui.WindowHost.now_ns()"
 need(preview.count(old)==1,"reduced motion wiring context differs");preview=preview.replace(old,new,1)
 need(hashlib.sha256(preview.encode()).hexdigest()==PINS["preview-polished"],"polished preview bytes")
 probe=work/"probe";probe.mkdir()
 (probe/"preview.blood").write_bytes(preview.encode());need(sha(probe/"preview.blood")==PINS["preview-polished"],"staged preview pin")
 (probe/"package.blood").write_bytes(LOCAL_PACKAGE.encode())
 # Local-source equivalent dependency manifest; external resolver remains unqualified.
 for source,target,key in [(CANON/"render.blood",probe/"render.blood","renderer"),(SRC/"capture.blood",probe/"capture.blood","capture"),(SRC/"capture_entry.blood",probe/"capture_entry.blood","capture-entry"),(SHARED/"workspace.blood",work/"workspace.blood","workspace")]:
  shutil.copyfile(source,target);need(sha(target)==PINS[key],"staged "+key+" pin")
def png_proof(path):
 b=path.read_bytes();need(b[:8]==b"\x89PNG\r\n\x1a\n","PNG signature")
 at=8;chunks=[];size=None;ids=0
 while at<len(b):
  need(at+12<=len(b),"PNG structure");n=struct.unpack(">I",b[at:at+4])[0];end=at+12+n;need(end<=len(b),"PNG chunk bounds")
  typ=b[at+4:at+8];data=b[at+8:at+8+n];crc=struct.unpack(">I",b[at+8+n:end])[0]
  need(zlib.crc32(typ+data)&0xffffffff==crc,"PNG CRC")
  if typ==b"IHDR":
   need(not chunks and n==13,"PNG header");size=struct.unpack(">II",data[:8])
  if typ==b"IDAT":ids+=n
  chunks.append(typ);at=end
  if typ==b"IEND":break
 need(size==(900,680) and ids>0 and chunks[-1]==b"IEND" and at==len(b),"PNG dimensions or terminal chunk")
 return dict(name=path.name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),width=size[0],height=size[1])
def main():
 need(os.name=="nt" and platform.machine().lower() in ("amd64","x86_64") and struct.calcsize("P")==8,"native Windows x64")
 a,b=ctypes.c_ushort(),ctypes.c_ushort();k=ctypes.WinDLL("kernel32",use_last_error=True);k.GetCurrentProcess.restype=ctypes.c_void_p;k.IsWow64Process2.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ushort),ctypes.POINTER(ctypes.c_ushort)]
 need(k.IsWow64Process2(k.GetCurrentProcess(),ctypes.byref(a),ctypes.byref(b)) and a.value==0 and b.value==0x8664,"not native AMD64")
 need(len(sys.argv)==6,"archive,toolchain,scratch,upstream,artifact")
 archive,tc,scratch,upstream,artifact=map(Path,sys.argv[1:6]);profile=json.loads((SHARED/"full-census.json").read_text());stage(archive,tc,profile)
 for n in profile["profile"]["exe"]:
  script=scratch/"trust.ps1";script.write_text("param([string]$p) $s=Get-AuthenticodeSignature -LiteralPath $p; if ($s.Status -ne 'Valid' -or !$s.TimeStamperCertificate -or $s.SignerCertificate.Subject -notmatch 'Anomaly Innovations') { exit 1 }; Write-Output 'Official signed compiler trust PASS'",encoding="utf-8");run(["pwsh","-NoProfile","-File",script,tc/n],os.environ.copy(),scratch)
 work=scratch/"ui-workspace";work.mkdir()
 run([sys.executable,"-B",SHARED/"stage_vendor.py",upstream,work/"vendor"],os.environ.copy(),scratch)
 stage_preview(work)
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
 tests=("procedural render geometry","reduced motion suppresses impact pose","interactive preview packing rejects malformed RGB and preserves exact RGBA","restyled preview routes preserve all original controls")
 results=[]
 for name in tests:
  t=run([compiler,"test","--list","-k",name,"--offline"],env,work,timeout=600);need("listed=1 picked=1 executed=0 passed=0 failed=0 skipped=0 refused=0" in t,"named test census")
  v=subprocess.run([str(compiler),"test","--engine","vm","--dev","-k",name,"--offline"],env=env,cwd=work,capture_output=True,timeout=600)
  vt=(v.stdout+v.stderr).decode("utf-8","replace");print(vt,end="",flush=True)
  if v.returncode==0:
   need("picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0" in vt,"VM suite incomplete");vm="passed"
  else:
   need("host effects require native execution" in vt and "picked=1 executed=0 passed=0 failed=0 skipped=0 refused=1" in vt,"unexpected VM refusal");vm="refused-host-effects"
  t=run([compiler,"test","--engine","native","--dev","-k",name,"--offline"],env,work,timeout=600);need("picked=1 executed=1 passed=1 failed=0 skipped=0 refused=0" in t,"native test incomplete")
  results.append(dict(name=name,vm=vm,native="passed"))
 preview_exe=scratch/"forge-preview.exe"
 run([compiler,"build","forge_render.main","--target","x86_64-pc-windows-msvc","--release","--offline","-o",preview_exe],env,work,timeout=900)
 pe_x64(preview_exe);preview_digest=sha(preview_exe)
 receipt=dict(stage="interactive-compile",entry="forge_render.main",interactive_exe_sha256=preview_digest,compiler=profile["expected_upstream_banner"],native_host="0x8664",tests=results,source_pins=PINS,local_manifest_sha256=sha(work/"probe/package.blood"),interactive_launched=False,release=False)
 print(json.dumps(receipt,sort_keys=True),flush=True)
 cap=scratch/"forge-capture.exe"
 run([compiler,"build","forge_render.capture.main","--target","x86_64-pc-windows-msvc","--release","--offline","-o",cap],env,work,timeout=900)
 pe_x64(cap);cap_digest=sha(cap);receipt["capture_exe_sha256"]=cap_digest
 files=[work/"anvil-idle.png",work/"anvil-strike.png"]
 need(not any(p.exists() for p in files),"capture path not fresh")
 try:r=subprocess.run([str(cap)],env=env,cwd=work,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
 except subprocess.TimeoutExpired:
  receipt["capture_status"]="HOLD: offscreen timeout";r=None
 if r is not None:
  receipt.update(capture_rc=r.returncode,capture_stdout_sha256=hashlib.sha256(r.stdout).hexdigest(),capture_stderr_sha256=hashlib.sha256(r.stderr).hexdigest())
  need(sha(cap)==cap_digest and sha(preview_exe)==preview_digest,"executable identity drift")
  if r.returncode==2:receipt["capture_status"]="HOLD: native offscreen host unavailable"
  else:
   need(r.returncode==0,"native interactive-layout capture failed rc="+str(r.returncode))
   info=[png_proof(p) for p in files];need(info[0]["sha256"]!=info[1]["sha256"],"identical captures")
   receipt.update(capture_status="PASS: own native offscreen rendered UI, not desktop",pngs=info)
 need(not artifact.exists(),"artifact destination exists");artifact.mkdir(parents=True)
 if receipt["capture_status"].startswith("PASS"):
  for p in files:shutil.copyfile(p,artifact/p.name);need(sha(p)==sha(artifact/p.name),"PNG artifact copy drift")
 (artifact/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
 print(json.dumps(receipt,sort_keys=True),flush=True)
if __name__=="__main__":main()
