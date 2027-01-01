//! Shared synthetic status projection, no I/O.
use crate::events::{Event,Phase,Progress,State};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum ProductStatus { Base(Phase), PauseUnconfirmed, PauseDraining, Paused }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct View { pub status:ProductStatus, pub requested_budget:Option<u64> }
pub struct Model { pub state:State, accepted:Option<(u64,Progress)>, pending:Option<(u64,u64)> }
impl Model {
 pub fn new()->Self{Self{state:State::default(),accepted:None,pending:None}}
 pub fn start(&mut self,j:u64,t:u64)->bool{if !self.state.begin(j,false){return false}self.accepted=None;self.pending=None;self.state.take_stop();self.state.accepted(j,t)}
 pub fn request_budget(&mut self,j:u64,budget:u64)->bool{
   if j==0||j!=self.state.generation||budget>100||!matches!(self.state.phase,Phase::Running|Phase::Paused){return false}
   self.pending=Some((j,budget));true
 }
 pub fn consume(&mut self,j:u64,e:Event,t:u64)->bool{
   let accepted=self.state.consume(j,e,t);
   if accepted {if let Event::Progress(p)=e{self.accepted=Some((j,p));if self.pending==Some((j,p.budget)){self.pending=None}}}
   self.clear_pending_if_not_live();accepted
 }
 fn clear_pending_if_not_live(&mut self){if !matches!(self.state.phase,Phase::Running|Phase::Paused){self.pending=None}}
 pub fn stop(&mut self,j:u64){self.state.request_stop(j);self.clear_pending_if_not_live()}
 pub fn cancel(&mut self,j:u64){self.state.request_cancel(j);self.clear_pending_if_not_live()}
 pub fn view(&self)->View{
   let status=match (self.state.phase,self.accepted) {
    (Phase::Paused,Some((j,p))) if j==self.state.generation&&p.budget==0=>if p.active>0{ProductStatus::PauseDraining}else{ProductStatus::Paused},
    (Phase::Paused,_)=>ProductStatus::PauseUnconfirmed,
    (p,_)=>ProductStatus::Base(p),
   };
   let requested_budget=if matches!(self.state.phase,Phase::Running|Phase::Paused){self.pending.filter(|(j,_)|*j==self.state.generation).map(|(_,b)|b)}else{None};
   View{status,requested_budget}
 }
}
