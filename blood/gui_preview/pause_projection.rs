//! Standalone pure product-status acceptance model; not wired to GUI or engine.
#[path="events.rs"] mod events;
use events::{Event, Phase, Progress, Receipt, State, Tone};

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
enum ProductStatus { Base(Phase), PauseUnconfirmed, PauseDraining, Paused }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
struct View { status:ProductStatus, requested_budget:Option<u64> }
struct Model { state:State, accepted:Option<(u64,Progress)>, pending:Option<(u64,u64)> }
impl Model {
 fn new()->Self{Self{state:State::default(),accepted:None,pending:None}}
 fn start(&mut self,j:u64,t:u64)->bool{if !self.state.begin(j,false){return false}self.accepted=None;self.pending=None;self.state.take_stop();self.state.accepted(j,t)}
 fn request_budget(&mut self,j:u64,budget:u64)->bool{
   if j==0||j!=self.state.generation||budget>100||!matches!(self.state.phase,Phase::Running|Phase::Paused){return false}
   self.pending=Some((j,budget));true
 }
 fn consume(&mut self,j:u64,e:Event,t:u64)->bool{
   let accepted=self.state.consume(j,e,t);
   if accepted {if let Event::Progress(p)=e{self.accepted=Some((j,p));if self.pending==Some((j,p.budget)){self.pending=None}}}
   self.clear_pending_if_not_live();accepted
 }
 fn clear_pending_if_not_live(&mut self){if !matches!(self.state.phase,Phase::Running|Phase::Paused){self.pending=None}}
 fn stop(&mut self,j:u64){self.state.request_stop(j);self.clear_pending_if_not_live()}
 fn cancel(&mut self,j:u64){self.state.request_cancel(j);self.clear_pending_if_not_live()}
 fn view(&self)->View{
   let status=match (self.state.phase,self.accepted) {
    (Phase::Paused,Some((j,p))) if j==self.state.generation&&p.budget==0=>if p.active>0{ProductStatus::PauseDraining}else{ProductStatus::Paused},
    (Phase::Paused,_)=>ProductStatus::PauseUnconfirmed,
    (p,_)=>ProductStatus::Base(p),
   };
   let requested_budget=if matches!(self.state.phase,Phase::Running|Phase::Paused){self.pending.filter(|(j,_)|*j==self.state.generation).map(|(_,b)|b)}else{None};
   View{status,requested_budget}
 }
}
fn progress(done:u64,active:u64,budget:u64,stopping:bool,cancelled:bool)->Event{
 Event::Progress(Progress{done,total:3,compiled:done,cached:0,failed:0,active,budget,stopping,cancelled})
}
fn receipt(complete:bool,cancelled:bool)->Event{
 Event::Finished(Receipt{expected:3,compiled:if complete{3}else{2},cached:0,failed:0,complete,linked:false,device:false,stopped:!complete,cancelled,link_requested:false})
}
fn check(m:&Model,status:ProductStatus,pending:Option<u64>){assert_eq!(m.view(),View{status,requested_budget:pending})}
fn base(m:&Model,p:Phase){check(m,ProductStatus::Base(p),None)}
fn step(n:u32,description:&str){println!("CASE {n:02} PASS {description}")}
fn main(){
 let mut m=Model::new();assert!(m.start(1,0));assert!(m.consume(1,progress(0,2,100,false,false),0));base(&m,Phase::Running);assert_eq!(m.state.poll(0).unwrap().tone,Tone::Start1);step(1,"accepted start and backend running");
 assert!(m.request_budget(1,0));check(&m,ProductStatus::Base(Phase::Running),Some(0));step(2,"local pause request is pending");
 assert!(m.consume(1,progress(0,2,0,false,false),2));check(&m,ProductStatus::PauseDraining,None);step(3,"budget zero with two active drains");
 assert!(m.consume(1,progress(1,1,0,false,false),3));check(&m,ProductStatus::PauseDraining,None);step(4,"budget zero with one active drains");
 assert!(m.consume(1,progress(2,0,0,false,false),4));check(&m,ProductStatus::Paused,None);step(5,"only accepted zero active is paused");
 assert!(m.request_budget(1,75));check(&m,ProductStatus::Paused,Some(75));assert!(m.consume(1,progress(2,0,0,false,false),5));check(&m,ProductStatus::Paused,Some(75));step(6,"resume requested remains pending through older budget observation");
 assert!(m.consume(1,progress(2,1,75,false,false),6));base(&m,Phase::Running);assert_eq!(m.state.generation,1);assert_eq!(m.state.poll(190).unwrap().tone,Tone::Start2);assert_eq!(m.state.poll(380),None);step(7,"same generation resume no new start cues");
 assert!(!m.consume(2,progress(0,0,0,false,false),381));assert!(!m.request_budget(2,0));base(&m,Phase::Running);step(8,"stale or future generation request/event rejected");
 let mut bad=Model::new();assert!(bad.start(1,0));assert!(bad.consume(1,progress(2,0,0,false,false),1));assert!(!bad.consume(1,progress(1,0,0,false,false),2));base(&bad,Phase::Finalizing);assert!(!bad.consume(1,Event::Malformed,3));base(&bad,Phase::Finalizing);assert!(bad.pending.is_none());step(9,"regressive or malformed progress cannot falsely pause");
 let mut stop=Model::new();assert!(stop.start(1,0));assert!(stop.consume(1,progress(2,0,0,false,false),1));assert!(stop.request_budget(1,75));stop.stop(1);base(&stop,Phase::Draining);step(10,"explicit stop outranks paused and pending resume");
 assert!(!stop.request_budget(1,100));assert!(stop.consume(1,progress(2,0,75,true,false),2));base(&stop,Phase::Draining);step(11,"raising budget does not undo stop");
 let mut cancel=Model::new();assert!(cancel.start(1,0));assert!(cancel.consume(1,progress(2,1,0,false,false),1));cancel.cancel(1);base(&cancel,Phase::Cancelling);assert!(!cancel.request_budget(1,100));step(12,"explicit cancel outranks pause-draining");
 for (model,iscancelled,phase) in [(&mut stop,false,Phase::Stopped),(&mut cancel,true,Phase::Cancelled)] {
  assert!(model.consume(1,receipt(false,iscancelled),3));model.state.exited(1,3,4);model.state.drained(1,5);model.state.joined(1,6);base(model,phase);assert_eq!(model.state.poll(1000),None);assert!(model.start(2,1001));assert_eq!(model.state.generation,2);base(model,Phase::Running);assert!(!model.consume(1,progress(0,0,0,false,false),1002));base(model,Phase::Running);
 }
 step(13,"incomplete rc3 stop and cancel distinct, fresh generation only");
 assert!(m.consume(1,receipt(true,false),400));m.state.exited(1,0,401);m.state.joined(1,402);base(&m,Phase::Finalizing);assert_eq!(m.state.poll(403),None);step(14,"receipt exit and one barrier cannot complete");
 m.state.drained(1,404);base(&m,Phase::Success);assert_eq!(m.state.poll(439),None);assert_eq!(m.state.poll(440).unwrap().tone,Tone::Finish);assert_eq!(m.state.poll(1000),None);step(15,"verified success schedules exactly one end cue");
 bad.state.exited(1,0,10);bad.state.watchdog(5010);base(&bad,Phase::Failed);assert!(bad.state.quarantine);assert!(!bad.start(2,5011));bad.state.cleanup_confirmed(1);assert!(bad.start(2,5012));base(&bad,Phase::Running);step(16,"fault watchdog quarantine blocks next start until confirmed cleanup");
 println!("PAUSE_DRAIN_PROJECTION PASS cases=16 actual_engine=none actual_process_control=none actual_gui=none audio=none");
}
