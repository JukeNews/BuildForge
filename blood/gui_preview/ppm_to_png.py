"""Validate own synthetic DIB PPM outputs and encode PNG; no external libraries."""
import hashlib,json,re,struct,sys,zlib
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
def chunk(kind,data):
 return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
expected={
 "theme-0-style-0-760x540.ppm":(760,540),"theme-1-style-1-760x540.ppm":(760,540),
 "theme-2-style-2-760x540.ppm":(760,540),"theme-3-style-3-760x540.ppm":(760,540),
 "theme-4-style-0-760x540.ppm":(760,540),"compact-dots-400x480.ppm":(400,480),
 "stacked-ascii-480x640.ppm":(480,640),"wide-solid-1040x620.ppm":(1040,620)}
if sys.argv[3:] in (['--events'],['--drain-events']):
 names=('idle','running','paused','cancelled','complete','failed')+ (('draining',) if sys.argv[3:]==['--drain-events'] else ())
 expected={f'event-{name}-760x540.ppm':(760,540) for name in names}
elif sys.argv[3:]: raise RuntimeError('unknown mode')
root,out=map(Path,sys.argv[1:3]);out.mkdir()
if {p.name for p in root.iterdir()}!=set(expected):raise RuntimeError("unexpected frame set")
rows=[]
for name,(w,h) in sorted(expected.items()):
 raw=(root/name).read_bytes();m=re.match(rb"P6\n([0-9]+) ([0-9]+)\n255\n",raw)
 if m is None or (int(m[1]),int(m[2]))!=(w,h) or len(raw)-m.end()!=w*h*3:raise RuntimeError("invalid PPM: "+name)
 rgb=raw[m.end():]
 if len(set(rgb))<6:raise RuntimeError("empty image: "+name)
 scan=b"".join(b"\0"+rgb[y*w*3:(y+1)*w*3] for y in range(h))
 png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(scan,9))+chunk(b"IEND",b"")
 dest=out/name.replace(".ppm",".png")
 with dest.open("xb") as f:f.write(png)
 rows.append({"name":dest.name,"width":w,"height":h,"ppm_sha256":sha(raw),"png_sha256":sha(png),"png_bytes":len(png)})
receipt={"scope":"actual native GDI memory DIB; no visible window, desktop capture, engine or audio","frames":rows}
(out/"receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",encoding="utf-8")
print(json.dumps(receipt,sort_keys=True))
