"""Test-only live fixed-child stdout to native stdin. No production process API."""
import json,os,queue,subprocess,sys,threading
from pathlib import Path
from fixed_transport import producer_source,fixed_child,PROGRESS,RECEIPT

def reader(p,max_line,max_records):
    q=queue.Queue(max_records+2)
    def worker():
        try:
            for _ in range(max_records):
                b=p.stdout.readline(max_line+2)
                if not b:q.put_nowait(None);return
                if len(b)>max_line+1 or not b.endswith(b"\n"):
                    q.put_nowait(RuntimeError("invalid record framing"));return
                q.put_nowait(b.rstrip(b"\r\n"))
            q.put_nowait(RuntimeError("record limit"))
        except Exception as e:q.put_nowait(e)
    t=threading.Thread(target=worker,daemon=True);t.start()
    return q,t

def take(q):
    v=q.get(timeout=10)
    if isinstance(v,Exception):raise v
    return v

def finish(p,t):
    if p.poll() is None:p.kill()
    p.wait(timeout=5)
    t.join(timeout=5)
    assert not t.is_alive()
    if not p.stdin.closed:p.stdin.close()
    p.stdout.close()

def live(exe,source,mode,env):
    assert mode in ("success","cancel")
    producer=subprocess.Popen([sys.executable,"-I","-B","-u","-c",fixed_child(producer_source(source)),mode],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,shell=False)
    pq,pt=reader(producer,262144,16)
    native=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,shell=False)
    nq,nt=reader(native,4096,32)
    count=0
    def frame(data,expected):
        nonlocal count
        native.stdin.write(data+b"\n");native.stdin.flush()
        assert take(nq)==b"ACK Synthetic: "+expected
        count+=1
    try:
        frame(b"!START",b"building")
        first=take(pq);assert json.loads(first)==dict(event="progress",**PROGRESS)
        frame(b"E2:"+first,b"building") # stale owner, no progress mutation
        frame(b"E1:"+first,b"building")
        if mode=="cancel":frame(b"!CANCEL",b"cancelling")
        control_errors=[]
        def control():
            try:
                if mode=="cancel":producer.stdin.write(b"cancel\n");producer.stdin.flush()
                producer.stdin.close()
            except OSError as e:control_errors.append(str(e))
        control=threading.Thread(target=control,daemon=True);control.start()
        final=take(pq);expected=RECEIPT.copy()
        if mode=="cancel":expected.update(cached=0,all_translated_objects_ready=False,stopped=True,cancelled=True)
        assert json.loads(final)==dict(event="finished",**expected)
        frame(b"E1:"+final,b"finalizing")
        assert take(pq) is None
        rc=producer.wait(timeout=5)
        assert rc==(3 if mode=="cancel" else 0)
        pt.join(timeout=5);control.join(timeout=5)
        assert not pt.is_alive() and not control.is_alive() and not control_errors
        frame(b"!EXIT3" if rc==3 else b"!EXIT0",b"finalizing")
        frame(b"!DRAIN",b"finalizing")
        frame(b"!JOIN",b"finalizing")
        frame(b"!END",b"finalizing")
        # An actual END acknowledgement must not imply completion before physical stdin EOF.
        try:
            early=nq.get(timeout=.2)
        except queue.Empty:pass
        else:raise AssertionError(("premature result before EOF",early))
        native.stdin.close()
        assert take(nq)==b"RESULT Synthetic: "+(b"cancelled" if rc==3 else b"success")
        assert take(nq) is None and native.wait(timeout=5)==0
        return dict(mode=mode,child_rc=rc,owner_frames=count,producer_eof=True,reader_joined=True,control_joined=True,native_eof_result=True,early_result=False)
    finally:
        finish(native,nt);finish(producer,pt)

def negative(exe,env):
    p=json.dumps(dict(event="progress",**PROGRESS),separators=(",",":")).encode()
    r=json.dumps(dict(event="finished",**RECEIPT),separators=(",",":")).encode()
    base=b"!START\nE1:"+p+b"\nE1:"+r+b"\n!EXIT0\n!DRAIN\n!JOIN\n"
    cases={
       "unterminated-end":base+b"!END",
       "trailing-after-end":base+b"!END\nx",
       "missing-end":base,
       "duplicate-exit":base+b"!EXIT0\n!END\n",
       "missing-join":base.replace(b"!JOIN\n",b"")+b"!END\n",
       "overlong":b"!START\nE1:"+b"x"*262145+b"\n",
       "invalid-utf8":b"!START\nE1:\xff\n",
       "forged-control-as-event":b"!START\nE1:"+r+b"\nE1:!EXIT0\n!DRAIN\n!JOIN\n!END\n",
       "frame-count":b"!START\n"+(b"E2:"+p+b"\n")*32,
    }
    out=[]
    for name,data in cases.items():
        q=subprocess.run([str(exe)],input=data,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=15,shell=False)
        assert q.returncode==2 and b"RESULT " not in q.stdout,(name,q.returncode,q.stdout[:1024])
        out.append(name)
    return out

def qualify(exe,source,env):
    live_cases=[live(exe,source,m,env) for m in ("success","cancel")]
    neg=negative(exe,env)
    return dict(live_cases=live_cases,strict_framing_negatives=neg,actual_native_stdin_pipe=True,production_engine=False,desktop=False,audio=False)
