"""Verify exact official public tag/package objects before copying into isolated probe workspace."""
import hashlib,io,pathlib,subprocess,sys,tarfile
src=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve()
pin='c28f09053cb2fdabfd3bd6ee6aa8222ad3614309'
trees={'pkg/abi':'70b4055caa81e972203a7178a93120272d6063a7','pkg/color':'708f4e25bec6f9d06568d001613afcb27cd4c12a','pkg/gpu':'1f8cacc72f30e6b6b66acf6d1005ff4f4511b724','pkg/motion':'a3b3ffe706535ba5cb24b139a469ab6d4c8a6ead','pkg/ui':'1f92bf29388246b2e86effe6d853743e429fa460','pkg/verify':'888f16e463dab6e97eba01cd9bc8b7d87884149c'}
licenses={'LICENSE':'66aed1269d38e8aa2c090fbe20c52775e0fa9b32','THIRD-PARTY-NOTICES.md':'71cb5298a352b6b8c3cbf9553980d7c6222494ef','UNICODE-LICENSE.txt':'56da58912807030b451a4700687d5bd02c72d6ed'}
def git(*args):return subprocess.check_output(['git','-C',str(src),*args],timeout=90)
def require(ok,why):
 if not ok:raise SystemExit(why)
require(git('rev-parse','HEAD').decode().strip()==pin,'upstream HEAD mismatch')
for path,oid in (trees|licenses).items():require(git('rev-parse',f'{pin}:{path}').decode().strip()==oid,f'identity mismatch: {path}')
paths=list(trees)+list(licenses);expected={};folded=set()
for record in git('ls-tree','-rz',pin,'--',*paths).split(b'\0'):
 if not record:continue
 lhs,raw=record.split(b'\t',1);mode,kind,oid=lhs.decode('ascii').split();name=raw.decode('utf-8');p=pathlib.PurePosixPath(name)
 require(mode in ('100644','100755') and kind=='blob' and len(oid)==40,'nonregular entry')
 require(not p.is_absolute() and not any(x in ('','.','..') or ':' in x or '\\' in x or x.endswith(('.', ' ')) for x in p.parts),'unsafe path')
 require(name.casefold() not in folded and name not in expected,'duplicate/case collision');folded.add(name.casefold());expected[name]=oid
require(len(expected)==584,'unexpected blob count')
archive=git('archive','--format=tar',pin,'--',*paths);entries={}
with tarfile.open(fileobj=io.BytesIO(archive),mode='r:') as tar:
 for member in tar:
  if member.isdir():continue
  require(member.isfile() and member.name in expected and member.name not in entries,'unexpected archive member')
  f=tar.extractfile(member);require(f is not None,'missing bytes');data=f.read()
  oid=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest();require(oid==expected[member.name],f'blob mismatch: {member.name}');entries[member.name]=data
require(set(entries)==set(expected),'missing archive member');require(sum(map(len,entries.values()))==19921751,'source byte-count mismatch')
require(not out.exists(),'vendor destination exists');out.mkdir(parents=True)
for name,data in sorted(entries.items()):
 p=out.joinpath(*pathlib.PurePosixPath(name).parts);require(p.resolve().is_relative_to(out),'unsafe output');p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 require(hashlib.sha1(b'blob '+str(p.stat().st_size).encode()+b'\0'+p.read_bytes()).hexdigest()==expected[name],f'written bytes drift: {name}')
print(f'VENDOR PASS commit={pin} blobs={len(entries)} bytes={sum(map(len,entries.values()))}')
