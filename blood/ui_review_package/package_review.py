"""Build review-only ZIP, with exact extracted self-test and no GUI launch."""
import hashlib,json,os,re,shutil,stat,subprocess,sys,zipfile
from pathlib import Path
SRC=Path(__file__).resolve().parent
ROOT=SRC.parent.parent
BASE=SRC.parent/"ui_interactive"
EVENTS=SRC.parent/"ui_events"
sys.path.insert(0,str(EVENTS))
from run_events import PINS,need,sha,run,pe_x64
sys.path.insert(0,str(BASE))
from run_interactive import png_proof
BASE_COMMIT="54c6050f8ffe8edb8a2bc156056c166a0478220c"
LICENSE_BLOBS={"LICENSE":"e950f7cb430ec974c41e5e9b5add3dc44b25270c","notices/Blood/LICENSE":"66aed1269d38e8aa2c090fbe20c52775e0fa9b32","notices/Blood/THIRD-PARTY-NOTICES.md":"71cb5298a352b6b8c3cbf9553980d7c6222494ef","notices/Blood/UNICODE-LICENSE.txt":"56da58912807030b451a4700687d5bd02c72d6ed"}
INBOX={"kernel32.dll","kernelbase.dll","ntdll.dll","advapi32.dll","user32.dll","gdi32.dll","gdi32full.dll","shell32.dll","shlwapi.dll","ole32.dll","oleaut32.dll","bcrypt.dll","bcryptprimitives.dll","ws2_32.dll","comdlg32.dll","comctl32.dll","d3d12.dll","d3d11.dll","dxgi.dll","dwrite.dll","dcomp.dll","dwmapi.dll","imm32.dll","msvcrt.dll","ucrtbase.dll","shcore.dll","uxtheme.dll","version.dll","winmm.dll","cfgmgr32.dll","d2d1.dll","psapi.dll","windowscodecs.dll","secur32.dll","crypt32.dll","rpcrt4.dll","normaliz.dll","iphlpapi.dll","userenv.dll","msimg32.dll","powrprof.dll"}
def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def native_imports(exe,env,cwd):
    report=run(["dumpbin.exe","/DEPENDENTS",exe],env,cwd)
    libs=sorted(set(m.group(1).lower() for m in re.finditer(r"(?im)^\s+([a-z0-9_.-]+\.dll)\s*$",report)))
    need(bool(libs),"empty DLL import listing")
    need(all(x in INBOX or x=="vcruntime140.dll" or x.startswith(("api-ms-win-crt-","api-ms-win-core-","ext-ms-win-")) for x in libs),"unexpected non-inbox DLL outside documented runtime: "+str(libs))
    return libs
def qualify(preview,cap,work,scratch,artifact,env,profile):
    need(not artifact.exists(),"artifact directory already exists");artifact.mkdir()
    licenses={name:((ROOT/"LICENSE") if name=="LICENSE" else work/"vendor"/Path(name).name).read_bytes() for name in LICENSE_BLOBS}
    for name,data in licenses.items():need(blob(data)==LICENSE_BLOBS[name],"license blob mismatch: "+name)
    names={"BuildForge-Blood-Preview.exe":preview,"BuildForge-Blood-Offscreen-Selftest.exe":cap}
    imports={n:native_imports(p,env,work) for n,p in names.items()}
    runtime=Path(env["SYSTEMROOT"])/"System32"/"vcruntime140.dll"
    need(runtime.is_file(),"required installed Microsoft x64 VC runtime missing");pe_x64(runtime)
    runtime_script=scratch/"check-runtime.ps1"
    runtime_script.write_text('param([string]$p) $s=Get-AuthenticodeSignature -LiteralPath $p; if ($s.Status -ne "Valid" -or $s.SignerCertificate.Subject -notmatch "Microsoft") { throw "VC runtime publisher trust failed" }; $v=(Get-Item -LiteralPath $p).VersionInfo; if ($v.CompanyName -notmatch "Microsoft") { throw "VC runtime product identity failed" }; Write-Output ($v.FileVersion)',encoding="utf-8")
    runtime_version=run(["pwsh","-NoProfile","-File",runtime_script,runtime],env,work).strip()
    version_match=re.match(r"(\d+)\.(\d+)\.(\d+)",runtime_version);tool_match=re.match(r"(\d+)\.(\d+)\.(\d+)",Path(env["VCTOOLSINSTALLDIR"]).name)
    need(version_match and tool_match and tuple(map(int,version_match.groups()))>=tuple(map(int,tool_match.groups())),"installed VC runtime older than build toolset or unknown version")
    runtime_proof=dict(required="Microsoft Visual C++ v14 Redistributable x64 (already installed)",file="vcruntime140.dll",version=runtime_version,build_tools=Path(env["VCTOOLSINSTALLDIR"]).name,sha256=sha(runtime),microsoft_signed=True,bundled=False,official_reference="https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist",initial_gate_failure="53103789193: dynamic VCRUNTIME140.dll rejected by no-external-runtime rule")
    trust=scratch/"check-unsigned.ps1";trust.write_text("param([string]$p) $s=Get-AuthenticodeSignature -LiteralPath $p; if ($s.Status -ne 'NotSigned') { throw 'Expected unsigned review executable' }; Write-Output 'Unsigned review executable verified'",encoding="utf-8")
    for p in names.values():run(["pwsh","-NoProfile","-File",trust,p],env,work)
    git_head=subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],timeout=10).decode().strip()
    need(re.fullmatch("[0-9a-f]{40}",git_head) is not None,"source HEAD")
    prov=dict(kind="unsigned standalone GUI review demo",source_head=git_head,verified_preview_base=BASE_COMMIT,compiler=profile["expected_upstream_banner"],native_host="0x8664",source_pins=PINS,license_blobs=LICENSE_BLOBS,imports=imports,runtime_prerequisite=runtime_proof,executables={n:{"bytes":p.stat().st_size,"sha256":sha(p)} for n,p in names.items()},interactive_launched=False,engine_launched=False,audio_playback=False,updater=False,installer=False,release=False,qualification="own offscreen self-test is separately verified after extraction; no clean-machine test")
    files={n:p.read_bytes() for n,p in names.items()}
    files.update(licenses);files["README.txt"]=(SRC/"README.txt").read_bytes()
    files["PROVENANCE.json"]=(json.dumps(prov,sort_keys=True,indent=2)+"\n").encode()
    files["SHA256SUMS.txt"]="".join(hashlib.sha256(d).hexdigest()+"  "+n+"\n" for n,d in sorted(files.items())).encode()
    z=artifact/"BuildForge-Blood-Offline-Preview-Windows-x64.zip"
    with zipfile.ZipFile(z,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as f:
        for n,d in sorted(files.items()):
            info=zipfile.ZipInfo(n,date_time=(2027,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=(stat.S_IFREG|0o644)<<16
            f.writestr(info,d)
    target=scratch/"package-extracted";target.mkdir()
    with zipfile.ZipFile(z) as f:
        need(f.testzip() is None,"ZIP CRC")
        entries=f.infolist();need(len(entries)==len(files) and set(x.filename for x in entries)==set(files),"ZIP inventory")
        for x in entries:
            n=x.filename;p=target.joinpath(*n.split("/"))
            need(p.resolve().is_relative_to(target) and stat.S_ISREG(x.external_attr>>16),"unsafe ZIP regular entry")
            data=f.read(x);need(data==files[n],"ZIP source drift")
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
            need(p.read_bytes()==files[n],"extracted byte drift")
    for n,p in names.items():need(sha(target/n)==sha(p),"extracted executable identity")
    run_dir=scratch/"empty-selftest-output";run_dir.mkdir()
    env2={k:v for k,v in env.items() if k in ("SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","HOME","USERPROFILE","LOCALAPPDATA","APPDATA")}
    env2["PATH"]=str(Path(env["SYSTEMROOT"])/"System32")
    result=subprocess.run([str(target/"BuildForge-Blood-Offscreen-Selftest.exe")],cwd=run_dir,env=env2,capture_output=True,timeout=60,shell=False)
    need(result.returncode==0,"extracted offscreen self-test failed rc="+str(result.returncode))
    shots=[png_proof(run_dir/n) for n in ("anvil-idle.png","anvil-strike.png")]
    need(shots[0]["sha256"]!=shots[1]["sha256"],"identical offscreen proof")
    need(set(p.name for p in run_dir.iterdir())=={"anvil-idle.png","anvil-strike.png"},"unexpected output")
    for shot in shots:shutil.copyfile(run_dir/shot["name"],artifact/shot["name"])
    receipt=dict(prov,archive=z.name,archive_sha256=sha(z),archive_bytes=z.stat().st_size,zip_members=len(files),extracted_all_bytes_match=True,extracted_selftest_rc=result.returncode,offscreen_pngs=shots,clean_machine_tested=False)
    (artifact/"receipt.json").write_bytes((json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode())
    (artifact/(z.name+".sha256")).write_bytes((sha(z)+"  "+z.name+"\n").encode())
    print(json.dumps(receipt,sort_keys=True),flush=True)
