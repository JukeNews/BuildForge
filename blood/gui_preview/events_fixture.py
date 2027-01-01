"""Test-only strict producer JSONL fixture decoder, not an app/engine adapter."""
import json, pathlib, sys
P = "done total compiled cached failed active budget".split()
R = "expected_units compiled cached failed".split()
B = "stopping cancelled".split()
RB = "all_translated_objects_ready android_link_verified device_execution_verified stopped cancelled link_requested".split()
def pairs(items):
    out = {}
    for k,v in items:
        if k in out: raise ValueError("duplicate key")
        out[k]=v
    return out
def reject(value): raise ValueError(value)
def convert(line):
    try:
        if len(line.encode("utf8")) > 262144: raise ValueError("length")
        d=json.loads(line, object_pairs_hook=pairs, parse_constant=reject)
        if type(d) is not dict or len(d)>64: raise ValueError("object")
        event=d["event"]
        if event in ("phase","warning","unit"): return "Event::Notice"
        if event=="error": return "Event::Error"
        if event not in ("progress","finished"): raise ValueError("kind")
        number, boolean = (P,B) if event=="progress" else (R,RB)
        for k in number:
            if type(d[k]) is not int or not 0<=d[k]<=2**64-1: raise ValueError(k)
        for k in boolean:
            if type(d[k]) is not bool: raise ValueError(k)
        keys=number+boolean
        names=keys if event=="progress" else "expected compiled cached failed complete linked device stopped cancelled link_requested".split()
        fields=",".join(f"{name}:{str(d[k]).lower()}" for k,name in zip(keys,names))
        return ("Event::Progress(Progress{" if event=="progress" else "Event::Finished(Receipt{")+fields+"})"
    except (ValueError,KeyError,TypeError,RecursionError):
        return "Event::Malformed"
if __name__=="__main__":
    src,dst=map(pathlib.Path,sys.argv[1:])
    lines=src.read_text(encoding="utf8").splitlines()
    dst.write_text("const FIXTURE: [Event; "+str(len(lines))+"] = ["+",\n".join(map(convert,lines))+"];\n",encoding="utf8")
