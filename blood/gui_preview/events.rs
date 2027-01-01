//! Detached pure event state adapter. No process, file, device or sound APIs.
#[derive(Debug,Copy,Clone,PartialEq,Eq)] pub enum Phase{Disconnected,Starting,Running,Paused,Draining,Cancelling,Finalizing,Success,Failed,Stopped,Cancelled}
#[derive(Debug,Copy,Clone,PartialEq,Eq)] pub enum Tone{Start1,Start2,Finish}
#[derive(Debug,Copy,Clone,PartialEq,Eq)] pub struct Play{pub generation:u64,pub epoch:u64,pub tone:Tone}
#[derive(Debug,Copy,Clone,PartialEq,Eq)] pub struct Receipt{pub expected:u64,pub compiled:u64,pub cached:u64,pub failed:u64,pub complete:bool,pub linked:bool,pub device:bool,pub stopped:bool,pub cancelled:bool,pub link_requested:bool}
#[derive(Debug,Copy,Clone,PartialEq,Eq)] pub struct Progress{pub done:u64,pub total:u64,pub compiled:u64,pub cached:u64,pub failed:u64,pub active:u64,pub budget:u64,pub stopping:bool,pub cancelled:bool}
#[derive(Debug,Copy,Clone,PartialEq,Eq)] pub enum Event{Progress(Progress),Finished(Receipt),Notice,Error,Malformed}
#[derive(Debug,Clone)] pub struct State{
pub generation:u64,pub phase:Phase,pub link_requested:bool,pub spawned:bool,pub spawn_at:u64,
pub done:u64,pub total:u64,pub compiled:u64,pub cached:u64,pub failed:u64,
pub receipt:Option<Receipt>,pub exit:Option<(i64,u64)>,pub drained:bool,pub joined:bool,pub fault:bool,pub quarantine:bool,pub stop_requested:bool,pub cancel_requested:bool,
pub sound:bool,pub epoch:u64,pub stop_pending:bool,first:Option<u64>,second:Option<u64>,finish:Option<u64>,last:Option<u64>}
impl Default for State{fn default()->Self{Self{generation:0,phase:Phase::Disconnected,link_requested:false,spawned:false,spawn_at:0,done:0,total:0,compiled:0,cached:0,failed:0,receipt:None,exit:None,drained:false,joined:false,fault:false,quarantine:false,stop_requested:false,cancel_requested:false,sound:true,epoch:0,stop_pending:false,first:None,second:None,finish:None,last:None}}}
impl State{
pub fn terminal(&self)->bool{matches!(self.phase,Phase::Success|Phase::Failed|Phase::Stopped|Phase::Cancelled)}
fn current(&self,j:u64)->bool{j!=0&&j==self.generation&&!self.terminal()}
fn invalidate(&mut self){self.first=None;self.second=None;self.finish=None;self.stop_pending=true;if self.epoch==u64::MAX{self.sound=false}else{self.epoch+=1}}
pub fn begin(&mut self,j:u64,link:bool)->bool{if j==0||j<=self.generation||self.quarantine||!(self.phase==Phase::Disconnected||self.terminal()){return false}self.invalidate();*self=Self{generation:j,phase:Phase::Starting,link_requested:link,sound:self.sound,epoch:self.epoch,stop_pending:true,..Self::default()};true}
pub fn take_stop(&mut self)->bool{std::mem::take(&mut self.stop_pending)}
pub fn set_sound(&mut self,on:bool){if self.sound!=on&&self.epoch!=u64::MAX{self.invalidate();self.sound=on&&self.epoch!=u64::MAX}}
pub fn accepted(&mut self,j:u64,t:u64)->bool{if !self.current(j)||self.spawned||self.phase!=Phase::Starting{return false}self.spawned=true;self.spawn_at=t;self.phase=Phase::Running;if self.sound{self.first=Some(t);self.second=Some(t.saturating_add(190))}true}
pub fn valid_play(&self,p:Play)->bool{self.sound&&!self.stop_pending&&p.generation==self.generation&&p.epoch==self.epoch}
pub fn poll(&mut self,t:u64)->Option<Play>{if !self.sound||self.stop_pending||self.last.is_some_and(|last|t<last||t-last<190){return None}
let (slot,tone)=if self.first.is_some(){(&mut self.first,Tone::Start1)}else if self.second.is_some(){(&mut self.second,Tone::Start2)}else{(&mut self.finish,Tone::Finish)};
if t<(*slot)?{return None}*slot=None;self.last=Some(t);Some(Play{generation:self.generation,epoch:self.epoch,tone})}
fn mark_fault(&mut self){if !self.fault{self.fault=true;self.invalidate()}self.phase=Phase::Finalizing;}
fn settle(&mut self,t:u64){if self.terminal()||self.exit.is_none()||!self.drained||!self.joined{return}let Some(r)=self.receipt else{self.phase=Phase::Failed;self.invalidate();return};let (rc,_)=self.exit.unwrap();
if self.fault||!self.spawned{self.phase=Phase::Failed;self.invalidate()}
else if rc==0&&r.complete&&!r.stopped&&!r.cancelled&&(!r.link_requested||r.linked){self.phase=Phase::Success;if self.sound&&!self.stop_requested&&!self.cancel_requested{self.finish=Some(t.max(self.spawn_at.saturating_add(440)))}}
else{self.phase=if rc==3&&r.cancelled&&!r.complete{Phase::Cancelled}else if rc==3&&r.stopped&&!r.complete{Phase::Stopped}else{Phase::Failed};self.invalidate()}}
pub fn request_stop(&mut self,j:u64){if self.current(j)&&self.spawned&&!self.stop_requested&&!self.cancel_requested&&self.exit.is_none()&&self.receipt.is_none(){self.stop_requested=true;self.invalidate();self.phase=Phase::Draining}}
pub fn request_cancel(&mut self,j:u64){if self.current(j)&&self.spawned&&!self.cancel_requested&&self.exit.is_none()&&self.receipt.is_none(){self.cancel_requested=true;self.invalidate();self.phase=Phase::Cancelling}}
pub fn exited(&mut self,j:u64,rc:i64,t:u64){if !self.current(j){return}if self.exit.is_some_and(|(old,_)|old!=rc){self.mark_fault()}self.exit=Some((rc,self.exit.map_or(t,|(_,at)|at)));self.phase=Phase::Finalizing;self.settle(t)}
pub fn drained(&mut self,j:u64,t:u64){if self.current(j){self.drained=true;self.settle(t)}}
pub fn joined(&mut self,j:u64,t:u64){if self.current(j){self.joined=true;self.settle(t)}}
pub fn watchdog(&mut self,t:u64){if !self.terminal()&&self.exit.is_some_and(|(_,at)|t>=at&&t-at>=5000)&&(!self.drained||!self.joined){self.phase=Phase::Failed;self.quarantine=true;self.invalidate()}}
pub fn cleanup_confirmed(&mut self,j:u64){if j==self.generation&&self.terminal(){self.quarantine=false}}
pub fn consume(&mut self,j:u64,event:Event,t:u64)->bool{if !self.current(j)||!self.spawned{return false}
let ok=if self.drained{false}else{match event{
Event::Progress(p)=>{if self.receipt.is_some()||!valid_progress(p)||self.total!=0&&(self.total!=p.total||p.done<self.done){false}else{
self.done=p.done;self.total=p.total;self.compiled=p.compiled;self.cached=p.cached;self.failed=p.failed;
if p.cancelled&&!self.cancel_requested{self.cancel_requested=true;self.invalidate()}if p.stopping&&!self.stop_requested{self.stop_requested=true;self.invalidate()}
if self.exit.is_none()&&!self.fault{self.phase=if self.cancel_requested{Phase::Cancelling}else if self.stop_requested{Phase::Draining}else if p.budget==0{Phase::Paused}else{Phase::Running}}true}},
Event::Finished(r)=>{if !valid_receipt(r)||r.link_requested!=self.link_requested||self.total!=0&&self.total!=r.expected||self.receipt.is_some_and(|old|old!=r){false}else{self.receipt=Some(r);self.done=r.compiled+r.cached+r.failed;self.total=r.expected;self.compiled=r.compiled;self.cached=r.cached;self.failed=r.failed;self.phase=Phase::Finalizing;true}},
Event::Notice=>true,Event::Error=>{self.mark_fault();true},Event::Malformed=>false}};
if !ok{self.mark_fault()}self.settle(t);ok}
}
fn valid_progress(p:Progress)->bool{p.total>0&&p.total<=1_000_000&&p.done<=p.total&&[p.compiled,p.cached,p.failed].iter().all(|&x|x<=p.done)&&p.compiled+p.cached+p.failed<=p.done&&p.active<=p.total&&p.budget<=100&&(!p.cancelled||p.stopping)}
fn valid_receipt(r:Receipt)->bool{r.expected>0&&r.expected<=1_000_000&&[r.compiled,r.cached,r.failed].iter().all(|&x|x<=r.expected)&&r.compiled+r.cached+r.failed<=r.expected&&r.complete==(r.compiled+r.cached==r.expected&&r.failed==0)&&!r.device&&(!r.linked||r.complete&&r.link_requested)&&(!r.complete||!r.stopped&&!r.cancelled)&&(!r.cancelled||r.stopped)}
#[cfg(test)] mod tests {
use super::*;
include!(env!("FORGE_FIXTURE_RS"));
fn fresh()->State{let mut s=State::default();assert!(s.begin(1,false));assert!(s.take_stop());assert!(s.accepted(1,0));s}
fn finish(s:&mut State,i:usize,rc:i64){assert!(s.consume(1,FIXTURE[i],1));s.exited(1,rc,2);s.drained(1,3);s.joined(1,4)}
#[test]fn shape_and_type_boundaries(){assert!(matches!(FIXTURE[0],Event::Progress(_)));assert!(matches!(FIXTURE[1],Event::Finished(_)));
for i in [8,9,10,16,17,18,19]{assert_eq!(FIXTURE[i],Event::Malformed,"fixture {i}");let mut s=fresh();assert!(!s.consume(1,FIXTURE[i],1));finish(&mut s,1,0);assert_eq!(s.phase,Phase::Failed);assert_eq!(s.poll(1000),None)}
assert_eq!(FIXTURE[11],Event::Notice);assert_eq!(FIXTURE[12],Event::Error)}
#[test]fn complete_barriers_all_orders(){let mut good=0;for a in 0..4{for b in 0..4{for c in 0..4{for d in 0..4{let order=[a,b,c,d];if (0..4).any(|n|!order.contains(&n)){continue}let mut s=fresh();let admissible=order.iter().position(|&n|n==0)<order.iter().position(|&n|n==2);for (i,n) in order.into_iter().enumerate(){let t=i as u64+10;match n{0=>{s.consume(1,FIXTURE[1],t);},1=>s.exited(1,0,t),2=>s.drained(1,t),_=>s.joined(1,t)}if i<3{assert_ne!(s.phase,Phase::Success)}}if admissible{assert_eq!(s.phase,Phase::Success);good+=1}else{assert_eq!(s.phase,Phase::Failed)}}}}}assert_eq!(good,12)}
#[test]fn cue_spacing_duplicate_and_delayed_poll(){let mut s=fresh();assert!(!s.accepted(1,1));assert!(s.consume(1,FIXTURE[0],2));finish(&mut s,1,0);assert_eq!(s.phase,Phase::Success);
let p=s.poll(800).unwrap();assert_eq!(p.tone,Tone::Start1);assert!(s.valid_play(p));assert_eq!(s.poll(989),None);assert_eq!(s.poll(990).unwrap().tone,Tone::Start2);assert_eq!(s.poll(1179),None);assert_eq!(s.poll(1180).unwrap().tone,Tone::Finish);assert_eq!(s.poll(2000),None)}
#[test]fn progress_pause_stop_and_cancel(){let mut s=fresh();assert!(s.consume(1,FIXTURE[2],1));assert_eq!(s.phase,Phase::Paused);assert!(s.consume(1,FIXTURE[0],2));assert_eq!(s.phase,Phase::Running);assert!(s.consume(1,FIXTURE[3],3));assert_eq!(s.phase,Phase::Cancelling);assert!(s.take_stop());finish(&mut s,4,3);assert_eq!(s.phase,Phase::Cancelled);assert_eq!(s.poll(1000),None);let mut q=fresh();q.request_stop(1);assert_eq!(q.phase,Phase::Draining);finish(&mut q,5,3);assert_eq!(q.phase,Phase::Stopped)}
#[test]fn failed_and_conflicting_receipts(){for i in [13,14]{let mut s=fresh();assert!(s.consume(1,FIXTURE[0],1));assert!(!s.consume(1,FIXTURE[i],2));finish(&mut s,1,0);assert_eq!(s.phase,Phase::Failed)}
let mut s=fresh();assert!(s.consume(1,FIXTURE[1],1));assert!(s.consume(1,FIXTURE[1],2));assert!(!s.consume(1,FIXTURE[4],3));s.exited(1,0,4);s.drained(1,5);s.joined(1,6);assert_eq!(s.phase,Phase::Failed);
let mut s=fresh();s.exited(1,0,1);s.exited(1,3,2);assert!(s.consume(1,FIXTURE[1],3));s.drained(1,4);s.joined(1,5);assert_eq!(s.phase,Phase::Failed)}
#[test]fn link_barrier_and_rc(){for (i,rc,phase) in [(6,0,Phase::Failed),(7,0,Phase::Success),(7,1,Phase::Failed)]{let mut s=State::default();assert!(s.begin(1,true));s.take_stop();s.accepted(1,0);finish(&mut s,i,rc);assert_eq!(s.phase,phase)}}
#[test]fn mute_quarantine_stale_tokens(){let mut s=fresh();let p=s.poll(0).unwrap();s.set_sound(false);assert!(!s.valid_play(p));assert!(s.take_stop());s.set_sound(true);assert!(s.take_stop());assert!(s.poll(190).is_none());s.request_cancel(1);assert!(s.take_stop());s.exited(1,0,10);s.watchdog(5009);assert!(!s.quarantine);s.watchdog(5010);assert!(s.quarantine);assert!(!s.begin(2,false));s.cleanup_confirmed(2);assert!(!s.begin(2,false));s.cleanup_confirmed(1);assert!(s.begin(2,false));assert!(!s.consume(1,FIXTURE[1],5011));assert!(!s.valid_play(p));assert!(s.take_stop());assert!(s.accepted(2,5012));assert_eq!(s.poll(5012).unwrap().generation,2)}
#[test]fn receipt_before_exit_no_early_finish(){let mut s=fresh();assert!(s.consume(1,FIXTURE[1],1));s.drained(1,2);assert!(!s.consume(1,FIXTURE[11],3));s.joined(1,4);assert_eq!(s.phase,Phase::Finalizing);s.exited(1,0,5);assert_eq!(s.phase,Phase::Failed);
let mut s=fresh();assert!(s.consume(1,FIXTURE[1],1));s.exited(1,0,2);s.joined(1,3);assert_eq!(s.phase,Phase::Finalizing);s.drained(1,4);assert_eq!(s.phase,Phase::Success);assert_eq!(s.poll(0).unwrap().tone,Tone::Start1);assert_eq!(s.poll(190).unwrap().tone,Tone::Start2);assert_eq!(s.poll(439),None);assert_eq!(s.poll(440).unwrap().tone,Tone::Finish)}
}
