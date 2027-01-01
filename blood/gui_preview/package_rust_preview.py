"""Package and replay the exact unsigned, offline Rust GUI preview on its own CI host."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import struct
import subprocess
import sys
import zipfile

SOURCE = "80adfaa0fcad8722de3baefe82b675e8864b63f4"
RUST_COMMIT = "20ddd01716a87c0fcf06ae4752d85a4abc15bcdf"
EXE = "BuildForge-Rust-Preview.exe"
ZIP = "BuildForge-Rust-Offline-Preview-Windows-x64.zip"
SCOPE = "unsigned offline synthetic GUI demo; no installer, engine, updater, audio or device"
README = """# BuildForge Rust Offline Preview — Windows x64

Unsigned demonstration only, not a BuildForge installer or replacement.
Extract this ZIP into its own folder. If you choose to review the visible demo,
open BuildForge-Rust-Preview.exe. Engine and actual audio are disconnected.

Controls: 1–5 theme, 6–9 glyph style, D start/cancel a synthetic two-unit demo,
P pause/resume it, M motion, R reduced motion, S sound-preference indicator,
Tab / Shift+Tab focus, Enter / Space activates, Escape closes. Mouse activation
is also available. Sound emits no audio. The demo does not compile or link files.

The included checksum detects corruption, not authenticity. Native evidence
comes from the extracted executable's --self-test and --event-suite, using its
own offscreen memory surfaces only. A visible-window, clean-machine, DPI,
screen-reader, dependency and product-installation review is still outstanding.

BuildForge license: LICENSE.txt (unaltered).
Rust toolchain copyright and license notices: notices/rust/.
"""
def need(value, reason):
    if not value:
        raise RuntimeError(reason)
def sha(data):
    return hashlib.sha256(data).hexdigest()
def regular(path, limit=32*1024*1024):
    need(path.is_file() and not path.is_symlink(), "missing/nonregular required member")
    n=path.stat().st_size
    need(0<n<=limit, "empty/oversized member")
    return path.read_bytes()
def safe_path(name):
    p=PurePosixPath(name)
    return bool(name) and not p.is_absolute() and p.as_posix()==name and all(
        x not in ("", ".", "..") and ":" not in x and "\\" not in x for x in p.parts)
def pe_check(data):
    need(data[:2]==b"MZ" and len(data)>64, "not PE")
    pe=struct.unpack_from("<I",data,60)[0]
    need(pe<=len(data)-26 and data[pe:pe+4]==b"PE\0\0", "bad PE header")
    need(struct.unpack_from("<H",data,pe+4)[0]==0x8664 and struct.unpack_from("<H",data,pe+24)[0]==0x20b, "not Windows x64 PE32+")
def run():
    exe, license_file, rustdoc, out, extraction, proof = map(Path,sys.argv[1:])
    need(exe.name==EXE and os.name=="nt", "expected native Windows preview")
    data=regular(exe); pe_check(data)
    members={EXE:data,"LICENSE.txt":regular(license_file),"README.md":README.encode("utf-8")}
    for name in ("COPYRIGHT.html","COPYRIGHT-library.html"):
        b=regular(rustdoc/name)
        need(b"<html" in b.lower() or b"<!doctype html" in b.lower(), "missing official HTML notice")
        members["notices/rust/"+name]=b
    licenses=rustdoc/"licenses"
    need(licenses.is_dir() and not licenses.is_symlink(), "missing installed Rust license set")
    files=sorted(licenses.iterdir())
    need(0<len(files)<=256,"unexpected Rust license census")
    for file in files:
        need(file.is_file() and safe_path(file.name), "unexpected Rust license entry")
        members["notices/rust/licenses/"+file.name]=regular(file)
    manifest={"schema":1,"scope":SCOPE,"source_commit":SOURCE,"rustc_commit":RUST_COMMIT,
              "target":"x86_64-pc-windows-msvc","signed":False,
              "files":{name:{"bytes":len(b),"sha256":sha(b)} for name,b in sorted(members.items())}}
    members["MANIFEST.json"]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode("utf-8")
    out.mkdir(); archive=out/ZIP
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,b in sorted(members.items()):
            need(safe_path(name),"unsafe member")
            item=zipfile.ZipInfo(name,(1980,1,1,0,0,0));item.compress_type=zipfile.ZIP_DEFLATED
            item.external_attr=(stat.S_IFREG|0o644)<<16
            z.writestr(item,b)
    checksum=sha(archive.read_bytes())
    (out/"SHA256SUMS.txt").write_text(checksum+"  "+ZIP+"\n",encoding="ascii")
    need((out/"SHA256SUMS.txt").read_text(encoding="ascii").strip()==sha(archive.read_bytes())+"  "+ZIP,"archive checksum")
    extraction.mkdir()
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist()
        need(len(infos)==len(members) and set(z.namelist())==set(members),"archive member census")
        need(z.testzip() is None,"CRC mismatch")
        for item in infos:
            name=item.filename
            need(safe_path(name) and not item.is_dir() and stat.S_ISREG(item.external_attr>>16),"unsafe zip entry")
            b=z.read(item);need(b==members[name],"archive byte mismatch")
            dest=extraction.joinpath(*PurePosixPath(name).parts)
            dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
    m=json.loads((extraction/"MANIFEST.json").read_bytes())
    need(m==manifest,"manifest mismatch")
    for name,entry in m["files"].items():
        b=regular(extraction.joinpath(*PurePosixPath(name).parts))
        need(len(b)==entry["bytes"] and sha(b)==entry["sha256"],"extracted member mismatch")
    app=extraction/EXE
    pe_check(regular(app))
    def check(args, marker):
        r=subprocess.run([str(app),*args],cwd=extraction,stdin=subprocess.DEVNULL,capture_output=True,
                         text=True,encoding="utf-8",errors="strict",timeout=30,check=False)
        need(r.returncode==0 and marker in r.stdout and not r.stderr, "extracted executable failed: "+r.stdout+r.stderr)
        print(r.stdout.strip())
        return r.stdout.strip()
    output1=check(["--self-test"],"Native responsive ABI/state/layout self-test PASS")
    output2=check(["--event-suite",str(proof)],"EVENT_RENDER status_frames=6 compact_checks=6 distinct_status_regions=6 exact_wide_anvil_pixels=387072 desktop=none window=none audio=none engine=none")
    names={f"event-{n}-760x540.ppm" for n in ("idle","running","paused","cancelled","complete","failed")}
    need({x.name for x in proof.iterdir()}==names,"unexpected proof frames")
    frame_hashes={}
    for n in sorted(names):
        b=regular(proof/n);header=b"P6\n760 540\n255\n"
        need(b.startswith(header) and len(b)==len(header)+760*540*3,"invalid actual PPM")
        frame_hashes[n]=sha(b)
    need(len(set(frame_hashes.values()))==6,"duplicate rendered frames")
    receipt={"scope":SCOPE,"source_commit":SOURCE,"rustc_commit":RUST_COMMIT,"zip_sha256":checksum,
             "zip_bytes":archive.stat().st_size,"manifest_sha256":sha(members["MANIFEST.json"]),
             "executable_sha256":sha(data),"license_file_count":len(files),"member_count":len(members),
             "native_checks":[output1,output2],"frame_sha256":frame_hashes,
             "extracted_unicode_path":True,"engine":False,"audio":False,"desktop":False,"installer":False}
    (out/"REVIEW-RECEIPT.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":
    run()
