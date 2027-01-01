import ast,hashlib,types,sys
from pathlib import Path
root=Path(sys.argv[1]);out=Path(sys.argv[2])
app=(root/'app.py').read_bytes().decode('utf-8')
engine=(root/'engine.py').read_bytes().decode('utf-8')
assert hashlib.sha256(app.encode()).hexdigest()=="73b997f0e342a37efcd44046e8d6062874d126bc6fa88b372438e13c193bf7cd"
assert hashlib.sha256(engine.encode()).hexdigest()=="afa137a0629f0fe63bd37dd7d991ed55b1d78d52a571a70b475bbb813f41d09d"
a=ast.parse(app); e=ast.parse(engine)
appcls=next(x for x in a.body if isinstance(x,ast.ClassDef) and x.name=="App")
defs=next(x for x in a.body if isinstance(x,ast.FunctionDef) and x.name=="defaults")
fields={k.arg:k.value for k in defs.body[0].value.keywords}
assert ast.unparse(fields["workers"])=="min(32, os.cpu_count() or 2)"
assert {k:ast.literal_eval(fields[k]) for k in ("name","link","link_page_size","link_name")}=={"name":"New Android project","link":False,"link_page_size":4096,"link_name":"liboutput.so"}
def expr(node,scope):return eval(compile(ast.Expression(node),"<exact-selected-pure-expression>","eval"),scope)
worker_oracle=fields["workers"]
cpu_cases=[None,0,1,2,4,8,12,16,32,64,128]
default_results=[]
for cpu in cpu_cases:
 got=expr(worker_oracle,{"os":types.SimpleNamespace(cpu_count=lambda:cpu)})
 expected=min(32,cpu if cpu else 2)
 assert got==expected
 default_results.append((cpu,got))
make=next(x for x in appcls.body if isinstance(x,ast.FunctionDef) and x.name=="make_ui")
preset=next(x for x in ast.walk(make) if isinstance(x,ast.Lambda) and ast.unparse(x.body)=="self.v['workers'].set(str(min(n, os.cpu_count() or n)))")
pure_preset=preset.body.args[0]
preset_count=0
for cpu in cpu_cases:
 for n in (4,12,16):
  got=expr(pure_preset,{"n":n,"os":types.SimpleNamespace(cpu_count=lambda:cpu)})
  assert got==str(min(n,cpu if cpu else n));preset_count+=1
# Use only exact numeric guard, not plan() or paths.
plan=next(x for x in e.body if isinstance(x,ast.FunctionDef) and x.name=="plan")
guard=next(x for x in ast.walk(plan) if isinstance(x,ast.If) and ast.unparse(x.test)=="not 21 <= api <= 35 or opt not in ('0', '1', '2') or (not 1 <= workers <= 64) or (not 2 <= reserve <= 64) or (not 0.5 <= headroom <= 8)")
worker_checked=0
for n in range(-4,70):
 result=expr(guard.test,dict(api=21,opt="1",workers=n,reserve=4,headroom=2))
 assert result==(not 1<=n<=64);worker_checked+=1
change=next(x for x in appcls.body if isinstance(x,ast.FunctionDef) and x.name=="change_budget")
assert len(change.body)==5 and isinstance(change.body[-1],ast.If)
assert ast.unparse(change.body[-1].test)=="self.controlfile and self.proc"
# Exclude actual write branch, execute source-pinned pure UI arithmetic only.
safe_change=ast.FunctionDef(name="pure_budget",args=change.args,body=change.body[:4],decorator_list=[])
class Var:
 def set(self,v):self.value=v
scope={}
exec(compile(ast.fix_missing_locations(ast.Module(body=[safe_change],type_ignores=[])),"<pure-budget>","exec"),scope)
s=types.SimpleNamespace(budget=Var(),budget_text=Var())
budget_checked=0
def model_budget(tenths):
 n=max(0,min(1000,tenths))
 q,r=divmod(n,10)
 return q+(r>5 or (r==5 and q%2==1))
for t in range(-100,1101):
 scope["pure_budget"](s,str(t/10))
 v=model_budget(t)
 label={0:"Pause",25:"Eco",50:"Balanced",75:"Performance",100:"Maximum"}.get(v,"Custom")
 assert s.budget.value==v and s.budget_text.value==f"{v}% · {label}";budget_checked+=1
freeze=next(x for x in appcls.body if isinstance(x,ast.FunctionDef) and x.name=="freeze_inputs")
busy=next(x for x in appcls.body if isinstance(x,ast.FunctionDef) and x.name=="set_busy")
assert ast.unparse(freeze.body[0].iter)=="self.inputs + self.profile_controls"
class Widget:
 def __init__(self):self.state=None
 def configure(self,**kw):self.state=kw["state"]
class Combo(Widget):pass
ns={"ttk":types.SimpleNamespace(Combobox=Combo)}
exec(compile(ast.Module(body=[freeze,busy],type_ignores=[]),"<exact-fake-widget-state>","exec"),ns)
lock_checked=0
for preflight in (False,True):
 for running in (False,True):
  fake=types.SimpleNamespace(inputs=[Widget(),Combo()],profile_controls=[Combo(),Widget()],live_slider=Widget(),start_btn=Widget(),proc=running)
  fake.freeze_inputs=lambda locked:ns["freeze_inputs"](fake,locked)
  ns["set_busy"](fake,preflight)
  locked=preflight or running
  assert fake.start_btn.state==("disabled" if locked else "normal")
  for w in fake.inputs+fake.profile_controls:
   assert w.state==("disabled" if locked else "readonly" if isinstance(w,Combo) else "normal")
  assert fake.live_slider.state is None
  lock_checked+=1
assert "self.live_slider" not in [ast.unparse(x) for x in ast.walk(make) if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr in ("append","extend") and "self.inputs" in ast.unparse(x)]
print(dict(default_cases=default_results,preset_cases=preset_count,worker_guard_cases=worker_checked,budget_cases=budget_checked,lock_cases=lock_checked,path_or_process_touched=False,native_Blood_compiled=False))
# Emit only numeric source-oracle values into an independent native test, never application code.
cpus=[0 if x is None else x for x in cpu_cases]
worker_values=[x[1] for x in default_results]
preset_values=[]
for cpu in cpu_cases:
 for n in (4,12,16):
  preset_values.append(int(expr(pure_preset,{"n":n,"os":types.SimpleNamespace(cpu_count=lambda:cpu)})))
budget_values=[]
for t in range(-100,1101):
 scope["pure_budget"](s,str(t/10))
 budget_values.append(s.budget.value)
def arr(values,suffix):return "["+",".join(str(x)+suffix for x in values)+"]"
fixture='''namespace forge_config_fixture
test "source-pinned worker and budget oracle" {
 let cpus:[u64;11] = '''+arr(cpus,"u64")+'''
 let defaults_expected:[u64;11] = '''+arr(worker_values,"u64")+'''
 let presets:[u64;3] = [4u64,12u64,16u64]
 let preset_expected:[u64;33] = '''+arr(preset_values,"u64")+'''
 for i in 0u64..11u64 {
  assert defaults(cpus[i]).workers==defaults_expected[i]
  for j in 0u64..3u64 {
   let c=defaults(cpus[i])
   assert preset(mut c,presets[j],cpus[i])
   assert c.workers==preset_expected[i*3u64+j]
  }
 }
 for n in 0u64..70u64 {
  let c=defaults(8u64);let before=c
  let ok=set_workers(mut c,n)
  assert ok==(n>=1u64&&n<=64u64)
  if ok{assert c.workers==n}else{assert c==before}
 }
 let expected:[i64;1201] = '''+arr(budget_values,"i64")+'''
 let c=defaults(8u64)
 let t:i64 = -100i64
 for i in 0u64..1201u64{
  set_budget_tenths(mut c,t);assert c.budget==expected[i]
  t+=1i64
 }
 set_budget_tenths(mut c,0i64);assert budget_label(c)=="0% · Pause"
 set_budget_tenths(mut c,250i64);assert budget_label(c)=="25% · Eco"
 set_budget_tenths(mut c,500i64);assert budget_label(c)=="50% · Balanced"
 set_budget_tenths(mut c,750i64);assert budget_label(c)=="75% · Performance"
 set_budget_tenths(mut c,1000i64);assert budget_label(c)=="100% · Maximum"
 set_budget_tenths(mut c,510i64);assert budget_label(c)=="51% · Custom"
}
test "source-pinned lock and budget independence" {
 let modes:[bool;2] = [false,true]
 for pre in modes {
  for active in modes {
   let c=defaults(8u64);simulation_lock(mut c,pre,active)
   let before=c
   let ok=set_workers(mut c,11u64)
   assert ok==!(pre||active)
   if pre||active {
    assert c==before
    assert !set_link(mut c,true)&&!set_page(mut c,16384u64)&&!choose_profile(mut c,.New,8u64)
    assert c==before
   }
   set_budget_tenths(mut c,755i64)
   assert c.budget==76i64&&locked(c)==(pre||active)
  }
 }
}
'''
out.write_bytes(fixture.encode("utf-8"))
print("source oracle native fixture sha256",hashlib.sha256(fixture.encode()).hexdigest())
