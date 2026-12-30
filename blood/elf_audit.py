"""Opt-in same-host differential check. It only synthesizes ELF records in the job's
temporary directory, and loads the Blood library produced by that job.
Timing is a diagnostic for this call boundary, never an app speedup claim."""
import ctypes, importlib.util, itertools, statistics, struct, time
from pathlib import Path

def differential(repo, libpath, temp):
    ref = Path(repo)/'elf_compat.py'
    spec = importlib.util.spec_from_file_location('buildforge_reference_elf', ref)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    lib = ctypes.CDLL(str(Path(libpath).resolve(strict=True)))
    lib.blood_thread_enter.argtypes = []
    lib.blood_thread_enter.restype = ctypes.c_int32
    lib.blood_thread_leave.argtypes = []
    lib.blood_thread_leave.restype = None
    lib.blood_last_trap_code.argtypes = []
    lib.blood_last_trap_code.restype = ctypes.c_int32
    f = lib.buildforge_pt_load_mask_v1
    f.argtypes = [ctypes.c_uint64]*6
    f.restype = ctypes.c_int32
    if lib.blood_thread_enter() != 0:
        raise RuntimeError('Blood registration refused')
    def call(*args):
        result = f(*args)
        if lib.blood_last_trap_code() != 0:
            raise RuntimeError('Blood trap')
        return result
    def reference(extent, offset, vaddr, filesz, memsz, align):
        if filesz > memsz or offset+filesz > extent or vaddr+memsz > (1<<64):
            return -1
        if align > 1 and (align.bit_count() != 1 or (offset-vaddr)%align):
            return -1
        return 3 if align >= 16384 else 1 if align >= 4096 else 0
    # kind, start, virtual address, filesz, memsz, align; valid scalar values.
    segments = [(1,0,0,512,512,16384), (1,0,0,512,600,4096),
                (1,200,200,200,201,256), (1,496,496,16,16,4096),
                (1,496,496,17,18,4096), (1,0,(1<<64)-1,1,1,1),
                (1,0,(1<<64)-1,1,2,1), (1,0,1,16,16,4096),
                (1,0,0,9,8,16), (1,0,0,1,1,24), (4,0,1,9,8,24)]
    sample=Path(temp)/'interop-synthetic.elf'
    corpus=[(s,) for s in segments]+list(itertools.product(segments,repeat=2))
    checked=0;status={'malformed':0,'none':0,'4k':0,'4k+16k':0}
    try:
        for machine in (62,183):
            for seq in corpus:
                buf=bytearray(512);buf[:7]=b'\x7fELF\x02\x01\x01'
                struct.pack_into('<HHI',buf,16,3,machine,1)
                struct.pack_into('<Q',buf,32,64)
                struct.pack_into('<HHH',buf,52,64,56,len(seq))
                for i,(kind,o,v,fs,ms,a) in enumerate(seq):
                    struct.pack_into('<IIQQQQQQ',buf,64+56*i,kind,0,o,v,0,fs,ms,a)
                sample.write_bytes(buf)
                try: actual=m.compatible_page_sizes(sample,machine)
                except ValueError:actual=None
                masks=[call(len(buf),*s[1:]) for s in seq if s[0]==1]
                if not masks or -1 in masks: observed=None
                else:
                    joined=3
                    for e in masks: joined &= e
                    observed=[page for bit,page in ((1,4096),(2,16384)) if bit&joined]
                if actual!=observed:raise RuntimeError('ELF parser and scalar audit disagree')
                checked+=1;status['malformed' if actual is None else 'none' if not actual else '4k' if len(actual)==1 else '4k+16k']+=1
        if checked!=264 or not all(status.values()):raise RuntimeError('incomplete whole-file coverage')
        inputs=[(512,*s[1:]) for s in segments if s[0]==1]
        def timed(fn):
            start=time.perf_counter_ns(); fingerprint=0
            for _ in range(384):
                for args in inputs:fingerprint+=fn(*args)
            return (time.perf_counter_ns()-start)/(384*len(inputs)),fingerprint
        sums=[];pt=[];bt=[]
        for i in range(7):
            order=[('py',reference),('ffi',call)] if i%2==0 else [('ffi',call),('py',reference)]
            for label,fn in order:
                ns,fp=timed(fn);sums.append(fp)
                if i: (pt if label=='py' else bt).append(ns)
        if len(set(sums))!=1:raise RuntimeError('timed inputs produced different results')
        return {'synthetic_files_vs_actual_parser':checked,'outcomes':status,
                'scalar_only_ns_per_call_median':{'python':round(statistics.median(pt),2),'blood_ctypes_with_trap':round(statistics.median(bt),2)},
                'scope':'same-host synthetic scalar checks only; excludes file I/O, whole-app and shipping performance'}
    finally:
        lib.blood_thread_leave()
        sample.unlink(missing_ok=True)

if __name__ == '__main__':
    import argparse, json, tempfile
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,required=True,help='trusted BuildForge checkout')
    parser.add_argument('--built-lib',type=Path,required=True,help='fresh local native component from this exact checkout')
    parser.add_argument('--scratch',type=Path,required=True,help='existing disposable parent, not the source checkout')
    args=parser.parse_args()
    # Never overwrite an existing user file; even the diagnostic fixture gets a new directory.
    with tempfile.TemporaryDirectory(prefix='elf-differential-',dir=args.scratch) as scratch:
        print(json.dumps(differential(args.repo,args.built_lib,scratch),sort_keys=True))
