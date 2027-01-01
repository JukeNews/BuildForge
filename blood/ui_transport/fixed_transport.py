"""Fixed synthetic child only, capturing real bounded pipe transport for native replay."""
import ast, hashlib, json, os, subprocess, sys, threading, time
from pathlib import Path
ENGINE_SHA="afa137a0629f0fe63bd37dd7d991ed55b1d78d52a571a70b475bbb813f41d09d"
LIMIT=262144
MAX_LINES=16
MODES=("success","cancel","malformed","overflow","timeout","duplicate","missing","truncated","flood")
PROGRESS=dict(done=1,total=2,active=1,queued=0,ram=4.0,seconds=1,stopping=False,cancelled=False,budget=100,target=1,reserve=1.0,priority="scheduler only",active_units=[],compiled=1,cached=0,failed=0)
RECEIPT=dict(expected_units=2,compiled=1,cached=1,failed=0,all_translated_objects_ready=True,android_link_verified=False,device_execution_verified=False,stopped=False,cancelled=False,selected_cancel_requests=[],retry_overrides={},mixed_flags=False,link_requested=False,track_dependencies=False)

def producer_source(source):
    assert hashlib.sha256(source).hexdigest()==ENGINE_SHA
    node=next(x for x in ast.parse(source).body if isinstance(x,ast.FunctionDef) and x.name=="event")
    emitter=ast.unparse(node)
    assert emitter=="def event(kind, **fields):\n    print(json.dumps({'event': kind, **fields}, ensure_ascii=True), flush=True)"
    return emitter

def fixed_child(emitter):
    return "import json,sys,time\n"+emitter+"\n"+repr_source()

def repr_source():
    return "progress="+repr(PROGRESS)+"\nreceipt="+repr(RECEIPT)+r'''
mode=sys.argv[1]
event("progress",**progress)
if mode=="timeout":
    time.sleep(20)
elif mode=="cancel":
    if sys.stdin.buffer.readline()!=b"cancel\n":sys.exit(2)
    receipt.update(cached=0,all_translated_objects_ready=False,stopped=True,cancelled=True)
    event("finished",**receipt)
    sys.exit(3)
elif mode=="malformed":
    print('{"event":',flush=True)
elif mode=="overflow":
    print("x"*262145,flush=True)
elif mode=="flood":
    for i in range(20):event("warning",message="bounded flood")
elif mode=="truncated":
    sys.stdout.write('{"event":"finished"');sys.stdout.flush();sys.exit(0)
elif mode=="missing":
    sys.exit(0)
event("finished",**receipt)
if mode=="duplicate":event("finished",**receipt)
'''
def collect(mode,emitter):
    assert mode in MODES
    env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","PATH","TEMP","TMP","LANG","LC_ALL"}}
    p=subprocess.Popen([sys.executable,"-I","-B","-u","-c",fixed_child(emitter),mode],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,shell=False)
    items=[]; observed=[]; errors=[]
    def reader():
        try:
            while True:
                b=p.stdout.readline(LIMIT+2)
                if not b:
                    observed.append("eof");return
                if len(b)>LIMIT+1 or not b.endswith(b"\n"):
                    errors.append("overflow" if len(b)>LIMIT else "truncated")
                    return
                if len(items)>=MAX_LINES:
                    errors.append("line-count");return
                try:
                    line=b[:-1].rstrip(b"\r").decode("utf-8","strict")
                except UnicodeError:
                    errors.append("encoding");return
                items.append(line)
        except (OSError,ValueError):
            errors.append("read-error")
    def control():
        try:
            if mode=="cancel":
                p.stdin.write(b"cancel\n");p.stdin.flush()
        except (BrokenPipeError,OSError,ValueError):
            errors.append("control-error")
        finally:
            p.stdin.close()
    r=threading.Thread(target=reader,daemon=True);c=threading.Thread(target=control,daemon=True)
    r.start();c.start()
    timed=False
    try:
        rc=p.wait(timeout=2 if mode=="timeout" else 10)
    except subprocess.TimeoutExpired:
        timed=True;p.kill();rc=p.wait(timeout=5)
    finally:
        r.join(timeout=5);c.join(timeout=5)
        assert not r.is_alive() and not c.is_alive(),"worker join timeout"
        p.stdout.close()
    if timed:errors.append("timeout")
    return dict(mode=mode,lines=items,rc=rc,eof="eof" in observed,joined=not c.is_alive(),drain_joined=not r.is_alive(),faults=errors,timed=timed)

def verify(records):
    by={v["mode"]:v for v in records}
    assert set(by)==set(MODES)
    for v in records:
        assert v["joined"] and v["drain_joined"] and len(v["lines"])<=MAX_LINES
        assert json.loads(v["lines"][0])==dict(event="progress",**PROGRESS)
    assert by["success"]["rc"]==0 and by["success"]["eof"] and not by["success"]["faults"]
    assert json.loads(by["success"]["lines"][1])==dict(event="finished",**RECEIPT)
    assert by["duplicate"]["lines"][1]==by["duplicate"]["lines"][2] and by["duplicate"]["rc"]==0
    assert by["cancel"]["rc"]==3 and by["cancel"]["eof"] and not by["cancel"]["faults"]
    assert json.loads(by["cancel"]["lines"][1])["cancelled"] is True
    assert by["malformed"]["lines"][1]=='{"event":' and by["malformed"]["rc"]==0
    assert "overflow" in by["overflow"]["faults"]
    assert "line-count" in by["flood"]["faults"]
    assert "truncated" in by["truncated"]["faults"]
    assert by["timeout"]["timed"] and by["timeout"]["rc"]!=0
    assert by["missing"]["rc"]==0 and len(by["missing"]["lines"])==1

def fixture(source):
    records=[collect(m,producer_source(source)) for m in MODES]
    verify(records)
    # Actual transport lines are escaped as string values, never executed as source.
    body=["namespace forge_render", 'test "BuildForge fixed child pipe transcript drives native synthetic preview" {']
    for i,v in enumerate(records,1):
        j=f"{i}u64"
        body.extend(["    {","    let app=Preview{image:ui.ImageId.none()}",
            f"    assert forge_events.begin(mut app.build,{j},false)",
            "    let _=forge_events.take_stop(mut app.build)",
            f"    assert forge_events.accepted(mut app.build,{j},0u64)",
            f"    assert !preview_apply_line(mut app,{i+100}u64,forge_events.sample_success(),1u64)",
            "    assert app.build.done==0u64"])
        if v["mode"]=="cancel":body.append(f"    forge_events.request_cancel(mut app.build,{j})")
        # Deliberately deliver actual observed exit before already-buffered lines.
        body.append(f"    forge_events.exited(mut app.build,{j},{v['rc']}i64,2u64)")
        body.append("    assert app.build.phase==.Finalizing")
        for line in v["lines"]:
            expect=not line=='{"event":'
            body.append(f"    assert {' ' if expect else '!'}preview_apply_line(mut app,{j},{json.dumps(line)},3u64)")
        if v["faults"]:
            body.append(f'    assert !preview_apply_line(mut app,{j},"invalid transport record",4u64)')
        # Drain worker stopped, not necessarily clean EOF; fault prevents success.
        body.extend([f"    forge_events.drained(mut app.build,{j},5u64)",
            "    assert app.build.phase!=.Success",
            f"    forge_events.joined(mut app.build,{j},6u64)"])
        phase="Success" if v["mode"] in ("success","duplicate") else "Cancelled" if v["mode"]=="cancel" else "Failed"
        body.extend([f"    assert app.build.phase==.{phase}",
            f'    assert forge_events.label(app.build)=="Synthetic: {phase.lower()}"',
            "    assert preview_key(app,12u64).pose==0u64",
            "    assert app.build.finish==.Some(440u64)" if phase=="Success" else "    assert app.build.finish==.None",
            "    let scene=ui.Scene.open<PreviewMsg>(96u64,900.0,680.0)",
            "    scene.prefer(.Instant)",
            "    let shell=ui.FakeShell{};let text=ui.OutlineText{advance:8.5}",
            "    let _=scene.step_with(app,mut shell,text,preview_draw)",
            '    let .Some(_)=scene.rect_of(ui.key("forge").child("stage").child("prefs").child("progress")) else {assert false;return}',
            "    }"])
    body.append("}")
    return ("\n".join(body)+"\n").encode(),records
