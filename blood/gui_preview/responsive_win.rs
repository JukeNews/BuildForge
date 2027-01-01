//! Detached responsive native Win32 preview. No engine, audio or desktop capture.
mod render;
mod layout;
mod events;
mod product_status;
use product_status::ProductStatus;
use events::{Phase,Event,Progress,Receipt};
use layout::{R,Layout};
use std::{cell::RefCell,ffi::c_void,io::Write,path::Path,ptr::{null,null_mut}};
type H=*mut c_void;type Wp=usize;type Lp=isize;
#[repr(C)] #[derive(Copy,Clone,Default)] struct Pt{x:i32,y:i32}
#[repr(C)] struct Wc{style:u32,proc:Option<unsafe extern "system" fn(H,u32,Wp,Lp)->Lp>,cls_extra:i32,wnd_extra:i32,instance:H,icon:H,cursor:H,bg:H,menu:*const u16,name:*const u16}
#[repr(C)] struct Msg{hwnd:H,msg:u32,wp:Wp,lp:Lp,time:u32,pt:Pt,private:u32}
#[repr(C)] struct Paint{dc:H,erase:i32,rect:R,restore:i32,update:i32,reserved:[u8;32]}
#[repr(C)] struct Bih{size:u32,w:i32,h:i32,planes:u16,bpp:u16,compression:u32,image:u32,xppm:i32,yppm:i32,used:u32,important:u32}
#[repr(C)] struct Bi{header:Bih,color:[u8;4]}
#[link(name="user32")]extern "system"{
    fn RegisterClassW(p:*const Wc)->u16;
    fn CreateWindowExW(ex:u32,c:*const u16,t:*const u16,style:u32,x:i32,y:i32,w:i32,h:i32,parent:H,menu:H,inst:H,lp:H)->H;
    fn DefWindowProcW(h:H,m:u32,w:Wp,l:Lp)->Lp;
    fn ShowWindow(h:H,n:i32)->i32;fn UpdateWindow(h:H)->i32;
    fn AdjustWindowRect(r:*mut R,style:u32,menu:i32)->i32;
    fn GetClientRect(h:H,r:*mut R)->i32;
    fn GetMessageW(m:*mut Msg,h:H,min:u32,max:u32)->i32;
    fn TranslateMessage(m:*const Msg)->i32;fn DispatchMessageW(m:*const Msg)->Lp;
    fn DestroyWindow(h:H)->i32;fn PostQuitMessage(n:i32);
    fn BeginPaint(h:H,p:*mut Paint)->H;fn EndPaint(h:H,p:*const Paint)->i32;
    fn FillRect(dc:H,r:*const R,br:H)->i32;
    fn InvalidateRect(h:H,p:*const R,erase:i32)->i32;
    fn LoadCursorW(inst:H,id:*const u16)->H;
    fn SetTimer(h:H,id:usize,ms:u32,cb:H)->usize;fn KillTimer(h:H,id:usize)->i32;
    fn SetProcessDPIAware()->i32;fn GetKeyState(key:i32)->i16;
}
#[link(name="gdi32")]extern "system"{
    fn CreateSolidBrush(color:u32)->H;fn DeleteObject(h:H)->i32;
    fn SetBkMode(dc:H,m:i32)->i32;fn SetTextColor(dc:H,c:u32)->u32;
    fn CreateFontW(height:i32,width:i32,esc:i32,orient:i32,weight:i32,italic:u32,underline:u32,strikeout:u32,charset:u32,out:u32,clip:u32,quality:u32,pitch:u32,face:*const u16)->H;
    fn GetTextExtentPoint32W(dc:H,s:*const u16,n:i32,size:*mut Pt)->i32;
    fn TextOutW(dc:H,x:i32,y:i32,s:*const u16,n:i32)->i32;
    fn SetStretchBltMode(dc:H,m:i32)->i32;
    fn StretchDIBits(dc:H,x:i32,y:i32,w:i32,h:i32,sx:i32,sy:i32,sw:i32,sh:i32,bits:*const c_void,bi:*const Bi,usage:u32,rop:u32)->i32;
    fn CreateCompatibleDC(dc:H)->H;fn DeleteDC(dc:H)->i32;
    fn CreateDIBSection(dc:H,bi:*const Bi,usage:u32,bits:*mut H,section:H,off:u32)->H;
    fn SelectObject(dc:H,obj:H)->H;fn GdiFlush()->i32;
}
#[link(name="kernel32")]extern "system"{fn GetModuleHandleW(s:*const u16)->H;}
const ROP:u32=0x00cc0020;
const STYLE:u32=0x00cf0000; // overlapped, resizable
const THEMES:[&str;5]=["Obsidian","Biolum","UV","Solar","Emerald"];
const STYLES:[&str;4]=["ASCII","Dots","Glitch","Solid"];
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
struct S{theme:usize,style:usize,running:bool,motion:bool,reduced:bool,sound:bool,tick:u64,focus:usize,phase:Option<Phase>,product:Option<ProductStatus>,pending:Option<u64>}
const INITIAL:S=S{theme:0,style:0,running:false,motion:true,reduced:false,sound:false,tick:0,focus:0,phase:None,product:None,pending:None};
thread_local!{static STATE:RefCell<Demo>=RefCell::new(Demo::new());}
fn wide(s:&str)->Vec<u16>{s.encode_utf16().chain(Some(0)).collect()}
fn col(c:render::Rgb)->u32{c[0]|(c[1]<<8)|(c[2]<<16)}
fn info(w:i32,h:i32)->Bi{Bi{header:Bih{size:40,w,h:-h,planes:1,bpp:32,compression:0,image:0,xppm:0,yppm:0,used:0,important:0},color:[0;4]}}
fn frame(s:S)->Vec<u8>{let st=[render::Style::Ascii,render::Style::Dots,render::Style::Glitch,render::Style::Solid][s.style];render::frame(s.theme,st,s.running,s.tick,s.motion,s.reduced)}
fn changed(mut s:S,i:usize)->S{if i<13{s.focus=i;}match i{0..=4=>s.theme=i,5..=8=>s.style=i-5,9=>{s.running=!s.running;s.tick=0},10=>s.motion=!s.motion,11=>s.reduced=!s.reduced,12=>s.sound=!s.sound,_=>{}}s}
fn active(s:S,i:usize)->bool{match i{0..=4=>s.theme==i,5..=8=>s.style==i-5,9=>s.phase.map_or(s.running,|p|matches!(p,Phase::Starting|Phase::Running|Phase::Paused|Phase::Draining|Phase::Cancelling|Phase::Finalizing)),10=>s.motion,11=>s.reduced,12=>s.sound,_=>false}}
fn label(s:S,i:usize)->&'static str{let on=active(s,i);match i{0..=4=>THEMES[i],5..=8=>STYLES[i-5],9=>if on{"Stop demo"}else{"Start demo"},10=>if on{"Motion ON"}else{"Motion OFF"},11=>if on{"Reduce ON"}else{"Reduce OFF"},_=>if on{"Sound ON"}else{"Sound OFF"}}}
fn cycle_focus(mut s:S,back:bool)->S{s.focus=(s.focus+if back{12}else{1})%13;s}
fn key_action(w:Wp)->Option<usize>{match w{0x31..=0x39=>Some(w-0x31),0x44=>Some(9),0x4d=>Some(10),0x52=>Some(11),0x53=>Some(12),_=>None}}
fn change(i:usize){STATE.with(|c|c.borrow_mut().activate(i))}
struct Demo{view:S,job:product_status::Model,clock:u64,age:u64,drain_ticks:u8}
impl Demo{
 fn new()->Self{let mut job=product_status::Model::new();job.state.set_sound(false);job.state.take_stop();let mut s=Self{view:INITIAL,job,clock:0,age:0,drain_ticks:0};s.sync();s}
 fn sync(&mut self){let v=self.job.view();self.view.phase=Some(self.job.state.phase);self.view.product=Some(v.status);self.view.pending=v.requested_budget;self.view.running=self.job.state.phase==Phase::Running||v.status==ProductStatus::PauseDraining;self.view.sound=self.job.state.sound;}
 fn pulse(&mut self){self.job.state.take_stop();if let Some(token)=self.job.state.poll(self.clock){let _valid=self.job.state.valid_play(token);/* explicitly no audio sink */}self.sync()}
 fn progress(&mut self,budget:u64,active:u64,n:u64){let j=self.job.state.generation;let _=self.job.consume(j,Event::Progress(Progress{done:n,total:2,compiled:n,cached:0,failed:0,active,budget,stopping:false,cancelled:false}),self.clock);self.sync();}
 fn finish(&mut self,rc:i64,cancel:bool){let j=self.job.state.generation;let complete=rc==0;let compiled=if complete{2}else{self.job.state.done};let failed=if rc==1{1}else{0};let _=self.job.consume(j,Event::Finished(Receipt{expected:2,compiled,cached:0,failed,complete,linked:false,device:false,stopped:cancel,cancelled:cancel,link_requested:false}),self.clock);
 self.job.state.exited(j,rc,self.clock);self.job.state.drained(j,self.clock);self.job.state.joined(j,self.clock);self.pulse();}
 fn activate(&mut self,i:usize){if i>=13{return}self.view.focus=i;
 if i==9{match self.job.state.phase{Phase::Disconnected|Phase::Success|Phase::Failed|Phase::Cancelled|Phase::Stopped=>{
 if let Some(j)=self.job.state.generation.checked_add(1){if self.job.start(j,self.clock){self.age=0;self.drain_ticks=0;self.view.tick=0;self.progress(100,1,0);self.pulse();}}
 },Phase::Running|Phase::Paused=>{self.job.cancel(self.job.state.generation);self.finish(3,true)},_=>{} }}
 else if i==12{self.job.state.set_sound(!self.job.state.sound);self.pulse()}
 else{self.view=changed(self.view,i)}self.sync();}
 fn key(&mut self,w:Wp,shift:bool){if w==9{self.view=cycle_focus(self.view,shift)}
 else if w==13||w==32{self.activate(self.view.focus)}
 else if w==0x50{let v=self.job.view();let next=if v.requested_budget==Some(0)||v.requested_budget.is_none()&&self.job.state.phase==Phase::Paused{100}else{0};self.job.request_budget(self.job.state.generation,next);self.sync();}
 else if let Some(i)=key_action(w){self.activate(i)}}
 fn timer(&mut self)->bool{self.clock=self.clock.saturating_add(80);let before=self.view;
 let v=self.job.view();
 if let Some(budget)=v.requested_budget{self.drain_ticks=0;self.progress(budget,1,self.job.state.done);}
 else if v.status==ProductStatus::PauseDraining{self.drain_ticks=self.drain_ticks.saturating_add(1);
 if self.drain_ticks>=10{let n=self.job.state.done+1;if n>=2{self.finish(0,false)}else{self.age=self.age.max(20);self.progress(0,0,n);}}}
 else if self.job.state.phase==Phase::Running{
 self.age+=1;if self.age==20{self.progress(100,1,1);}
 if self.age>=40{self.finish(0,false)}
 }
 if self.view.running&&self.view.motion&&!self.view.reduced{self.view.tick=self.view.tick.wrapping_add(1)}
 self.pulse();self.view!=before}
}

unsafe fn fill(dc:H,r:R,c:u32)->bool{
    let b=CreateSolidBrush(c);if b.is_null(){return false}
    let ok=FillRect(dc,&r,b)!=0;DeleteObject(b);ok
}
unsafe fn txt(dc:H,x:i32,y:i32,s:&str,c:u32)->bool{
    let v=wide(s);SetBkMode(dc,1)!=0&&SetTextColor(dc,c)!=0xffff_ffff&&TextOutW(dc,x,y,v.as_ptr(),(v.len()-1)as i32)!=0
}
const ROOT_BG:render::Rgb=[11,14,21];
const HEADER_START:render::Rgb=[23,26,42];
const DEEP:[render::Rgb;5]=[[32,33,60],[18,48,68],[51,29,67],[54,41,25],[19,55,43]];
const PANEL:render::Rgb=[19,25,35];
const BORDER:render::Rgb=[42,53,71];
const IDLE:render::Rgb=[21,27,38];
const SELECTED:render::Rgb=[40,50,71];
const INK:render::Rgb=[240,242,248];
const MUTED:render::Rgb=[178,189,208];
const BADGE_BG:render::Rgb=[48,38,29];
const BADGE_INK:render::Rgb=[244,211,163];
fn accent(s:S)->render::Rgb{render::PALETTES[s.theme][2]}
fn state_text(s:S)->&'static str{match s.pending{Some(0)=>return "Pause requested",Some(_)=>return "Resume requested",None=>{}}if s.product==Some(ProductStatus::PauseDraining){return "Draining active jobs"}if s.product==Some(ProductStatus::PauseUnconfirmed){return "Pause not confirmed"}if let Some(p)=s.phase{return match p{Phase::Disconnected=>"Idle",Phase::Starting=>"Demo: starting",Phase::Running=>"Demo: running",Phase::Paused=>"Demo: paused",Phase::Draining=>"Demo: stopping",Phase::Cancelling=>"Demo: cancelling",Phase::Finalizing=>"Demo: finalizing",Phase::Success=>"Demo: complete",Phase::Failed=>"Demo: failed",Phase::Stopped=>"Demo: stopped",Phase::Cancelled=>"Demo: cancelled"}}if s.reduced{"Reduced motion - static"}else if !s.motion{"Animation disabled"}else if s.running{"Working sample"}else{"Idle"}}
unsafe fn stroke(dc:H,r:R,c:render::Rgb)->bool{
    fill(dc,R{l:r.l,t:r.t,r:r.r,b:r.t+1},col(c))&&
    fill(dc,R{l:r.l,t:r.b-1,r:r.r,b:r.b},col(c))&&
    fill(dc,R{l:r.l,t:r.t,r:r.l+1,b:r.b},col(c))&&
    fill(dc,R{l:r.r-1,t:r.t,r:r.r,b:r.b},col(c))
}
unsafe fn gradient(dc:H,r:R,a:render::Rgb,b:render::Rgb)->bool{
    let mut ok=true;let steps=48;let inner=R{l:r.l+1,t:r.t+1,r:r.r-1,b:r.b-1};
    for i in 0..steps{
        let l=inner.l+i*inner.width()/steps;let rr=inner.l+(i+1)*inner.width()/steps;
        ok&=fill(dc,R{l,t:inner.t,r:rr,b:inner.b},col(render::mix(a,b,(i*255/(steps-1))as u32)));
    }ok
}
unsafe fn txt_box(dc:H,r:R,s:&str,c:render::Rgb,size:i32,weight:i32,pad:i32)->bool{
    if r.width()<2*pad||r.height()<size{return false}
    let face=wide("Segoe UI");let font=CreateFontW(-size,0,0,0,weight,0,0,0,1,0,0,5,0,face.as_ptr());
    if font.is_null(){return false}
    let old=SelectObject(dc,font);
    if old.is_null()||old as isize == -1{DeleteObject(font);return false}
    let v=wide(s);let mut measure=Pt::default();
    let fits=GetTextExtentPoint32W(dc,v.as_ptr(),(v.len()-1)as i32,&mut measure)!=0&&
        measure.x<=r.width()-2*pad&&measure.y<=r.height();
    if !fits{eprintln!("Text fit failed: {s} measured {}x{} in {}x{}",measure.x,measure.y,r.width(),r.height());}
    let ok=fits&&txt(dc,r.l+pad,r.t+(r.height()-measure.y)/2,s,col(c));
    SelectObject(dc,old);DeleteObject(font);ok
}
unsafe fn draw(dc:H,w:i32,h:i32,s:S)->bool{
    let ac=accent(s);let mut ok=fill(dc,R{l:0,t:0,r:w,b:h},col(ROOT_BG));
    let Some(q)=layout::layout(w,h) else{return ok&&txt(dc,12,12,"Resize to at least 400 x 480",col(INK))};
    let compact=!q.wide;
    ok&=gradient(dc,q.header,HEADER_START,DEEP[s.theme]);ok&=stroke(dc,q.header,[52,64,85]);
    ok&=txt_box(dc,q.title,"BuildForge",INK,if compact{17}else{25},700,0);
    ok&=txt_box(dc,q.subtitle,"NATIVE PREVIEW / ANVIL LAB",MUTED,if compact{10}else{12},500,0);
    ok&=fill(dc,q.badge,col(BADGE_BG));ok&=stroke(dc,q.badge,[102,80,57]);
    ok&=txt_box(dc,q.badge,if compact{"ENGINE OFFLINE"}else{"ENGINE DISCONNECTED"},BADGE_INK,11,600,7);
    ok&=txt_box(dc,q.theme_label,"THEME",ac,if compact{10}else{12},600,0);
    ok&=fill(dc,q.hero,col(PANEL));ok&=stroke(dc,q.hero,BORDER);
    ok&=txt_box(dc,q.hero_label,"ANVIL / STYLE SAMPLE",ac,12,600,0);
    if let Some(note)=q.hero_note{ok&=txt_box(dc,note,"Procedural geometry / no audio",MUTED,11,400,0);}
    let f=frame(s);if f.len()!=render::W*render::H*3{return false}
    let mut dib=Vec::with_capacity(render::W*render::H*4);
    for p in f.chunks_exact(3){dib.extend([p[2],p[1],p[0],0]);}
    ok&=SetStretchBltMode(dc,3)!=0;
    ok&=StretchDIBits(dc,q.anvil.l,q.anvil.t,q.anvil.width(),q.anvil.height(),0,0,
        render::W as i32,render::H as i32,dib.as_ptr().cast(),&info(render::W as i32,render::H as i32),0,ROP)>0;
    ok&=fill(dc,q.controls,col(PANEL));ok&=stroke(dc,q.controls,BORDER);
    ok&=txt_box(dc,q.state_label,"PREVIEW STATE",ac,if compact{10}else{12},600,0);
    ok&=txt_box(dc,q.state_value,state_text(s),INK,if compact{11}else{16},500,0);
    for i in 0..13{
        let r=q.buttons[i];let on=active(s,i);let focus=s.focus==i;
        ok&=fill(dc,r,col(if on{SELECTED}else{IDLE}));
        ok&=stroke(dc,r,if focus{INK}else if on{ac}else{BORDER});
        if on{ok&=fill(dc,R{l:r.l+2,t:r.t+2,r:r.l+5,b:r.b-2},col(ac));}
        ok&=txt_box(dc,r,label(s,i),if on||focus{INK}else{MUTED},if compact{11}else{12},500,9);
    }
    ok&=fill(dc,q.footer,col(PANEL));ok&=stroke(dc,q.footer,BORDER);
    ok&=txt_box(dc,q.footer,if s.phase.is_some(){if compact{"OFFLINE / P: Pause demo / No audio"}else{"01 / OFFLINE DEMO  |  P: Pause / resume. No engine or audio."}}else if compact{"OFFLINE / Sound preference only"}else{"01 / UI PREVIEW  |  No build launched. Sound preference only."},MUTED,if compact{10}else{12},500,8);
    ok
}
unsafe extern "system" fn wnd(h:H,m:u32,w:Wp,l:Lp)->Lp{
    match m{
        0x000f=>{let mut p:Paint=std::mem::zeroed();let dc=BeginPaint(h,&mut p);
            if !dc.is_null(){let mut r=R::default();if GetClientRect(h,&mut r)!=0{draw(dc,r.r,r.b,STATE.with(|c|c.borrow().view));}EndPaint(h,&p);}0}
        0x0014=>1,
        0x0005=>{InvalidateRect(h,null(),0);0}
        0x0201=>{let x=l as u16 as i16 as i32;let y=((l as usize>>16)as u16)as i16 as i32;let mut r=R::default();
            if GetClientRect(h,&mut r)!=0{if let Some(i)=layout::layout(r.r,r.b).and_then(|q|q.hit(x,y)){change(i);InvalidateRect(h,null(),0);}}0}
        0x0113=>{if w==1{let redraw=STATE.with(|c|c.borrow_mut().timer());if redraw{InvalidateRect(h,null(),0);}}0}
        0x0100=>{if w==27{DestroyWindow(h);}else if l&(1<<30)==0||w==9{STATE.with(|c|c.borrow_mut().key(w,GetKeyState(0x10)<0));InvalidateRect(h,null(),0);}0}
        0x0002=>{KillTimer(h,1);PostQuitMessage(0);0}
        _=>DefWindowProcW(h,m,w,l)
    }
}
struct Dib{dc:H,bitmap:H,old:H,bits:H,w:i32,h:i32}
impl Dib{
    unsafe fn new(w:i32,h:i32)->Result<Self,String>{
        if layout::layout(w,h).is_none(){return Err("unsupported offscreen dimensions".into())}
        // NULL source means a new memory DC and own DIB. No desktop or client is read.
        let dc=CreateCompatibleDC(null_mut());if dc.is_null(){return Err("memory DC".into())}
        let mut bits:H=null_mut();let bitmap=CreateDIBSection(dc,&info(w,h),0,&mut bits,null_mut(),0);
        if bitmap.is_null()||bits.is_null(){if !bitmap.is_null(){DeleteObject(bitmap);}DeleteDC(dc);return Err("DIB".into())}
        let old=SelectObject(dc,bitmap);
        if old.is_null()||old as isize == -1{DeleteObject(bitmap);DeleteDC(dc);return Err("select DIB".into())}
        Ok(Self{dc,bitmap,old,bits,w,h})
    }
    unsafe fn pixels(&self)->&[u8]{std::slice::from_raw_parts(self.bits.cast::<u8>(),(self.w*self.h*4)as usize)}
}
impl Drop for Dib{fn drop(&mut self){unsafe{SelectObject(self.dc,self.old);DeleteObject(self.bitmap);DeleteDC(self.dc);}}}
fn pixel(px:&[u8],w:i32,x:i32,y:i32)->[u8;3]{let i=((y*w+x)*4)as usize;[px[i+2],px[i+1],px[i]]}
fn expected_color(c:render::Rgb)->[u8;3]{c.map(|x|x as u8)}
unsafe fn verify_frame(d:&Dib,q:&Layout,s:S)->Result<usize,String>{
    let px=d.pixels();
    let ac=accent(s);
    if pixel(px,d.w,0,0)!=expected_color(ROOT_BG){return Err("wrong canvas color".into())}
    if pixel(px,d.w,q.header.l+1,q.header.t+1)!=expected_color(HEADER_START)||
       pixel(px,d.w,q.header.r-2,q.header.t+1)!=expected_color(DEEP[s.theme]){
        return Err("header gradient endpoints".into())
    }
    for(i,r)in q.buttons.iter().enumerate(){
        let on=active(s,i);let focus=s.focus==i;
        let edge=if focus{INK}else if on{ac}else{BORDER};
        let marker=if on{ac}else{IDLE};
        if pixel(px,d.w,r.l,r.t)!=expected_color(edge)||pixel(px,d.w,r.l+3,r.t+3)!=expected_color(marker){
            return Err(format!("control {} focus/selection pixels",i))
        }
    }
    let f=frame(s);let mut verified=0;
    if q.anvil.width()==render::W as i32&&q.anvil.height()==render::H as i32{
        for y in 0..render::H{for x in 0..render::W{
            let i=(y*render::W+x)*3;
            if pixel(px,d.w,q.anvil.l+x as i32,q.anvil.t+y as i32)!=[f[i],f[i+1],f[i+2]]{return Err("1:1 anvil pixel mismatch".into())}
            verified+=1;
        }}
    }else{
        let first=pixel(px,d.w,q.anvil.l,q.anvil.t);
        if !(q.anvil.t..q.anvil.b).any(|y|(q.anvil.l..q.anvil.r).any(|x|pixel(px,d.w,x,y)!=first)){
            return Err("empty compact anvil".into())
        }
    }
    Ok(verified)
}
unsafe fn one_offscreen(w:i32,h:i32,s:S,save:Option<&Path>)->Result<usize,String>{
    let q=layout::layout(w,h).ok_or("layout")?;
    let d=Dib::new(w,h)?;
    if !draw(d.dc,w,h,s)||GdiFlush()==0{return Err("offscreen drawing failed".into())}
    let verified=verify_frame(&d,&q,s)?;
    if let Some(path)=save{
        let mut f=std::fs::OpenOptions::new().create_new(true).write(true).open(path).map_err(|e|e.to_string())?;
        write!(f,"P6\n{} {}\n255\n",w,h).map_err(|e|e.to_string())?;
        let mut rgb=Vec::with_capacity((w*h*3)as usize);
        for p in d.pixels().chunks_exact(4){rgb.extend([p[2],p[1],p[0]]);}
        f.write_all(&rgb).map_err(|e|e.to_string())?;f.sync_all().map_err(|e|e.to_string())?;
    }
    Ok(verified)
}
const SEQ:[usize;13]=[1,0,2,3,4,6,5,7,8,9,10,11,12];
fn self_test()->bool{
    use std::mem::{size_of,offset_of};
    if cfg!(target_pointer_width="64")&&(size_of::<Wc>(),size_of::<Msg>(),size_of::<Paint>(),size_of::<Bih>(),offset_of!(Wc,proc),offset_of!(Msg,wp),offset_of!(Msg,pt),offset_of!(Paint,reserved))!=(72,48,72,40,8,16,36,36){return false}
    let mut s=INITIAL;
    for dims in [(400,480),(480,640),(760,540),(1040,620)]{
        let Some(q)=layout::layout(dims.0,dims.1) else{return false};
        s=INITIAL;
        for i in SEQ{let r=q.buttons[i];if q.hit(r.l+5,r.t+5)!=Some(i){return false}let n=changed(s,i);if n==s{return false}s=n;}
        if q.hit(q.anvil.l,q.anvil.t).is_some(){return false}
    }
    s.theme==4&&s.style==3&&s.running&&!s.motion&&s.reduced&&s.sound&&s.focus==12&&
    cycle_focus(s,false).focus==0&&cycle_focus(INITIAL,true).focus==12&&
    (0x31..=0x39).all(|k|key_action(k)==Some(k-0x31))&&key_action(0x44)==Some(9)&&frame(s).len()==render::W*render::H*3
}
unsafe fn offscreen_suite(dir:&Path)->Result<(),String>{
    std::fs::create_dir(dir).map_err(|e|e.to_string())?;
    let mut pixels=0usize;let mut frames=0;
    for theme in 0..5{for style in 0..4{
        let s=S{theme,style,running:true,tick:12,focus:(theme*4+style)%13,..INITIAL};
        let path=dir.join(format!("theme-{}-style-{}-760x540.ppm",theme,style));
        pixels+=one_offscreen(760,540,s,if style==theme%4{Some(&path)}else{None})?;frames+=1;
    }}
    for (w,h,s,name) in [
        (400,480,S{theme:1,style:1,..INITIAL},"compact-dots-400x480.ppm"),
        (480,640,S{theme:4,style:0,reduced:true,..INITIAL},"stacked-ascii-480x640.ppm"),
        (1040,620,S{theme:2,style:3,running:true,tick:18,..INITIAL},"wide-solid-1040x620.ppm")
    ]{
        pixels+=one_offscreen(w,h,s,Some(&dir.join(name)))?;frames+=1;
    }
    println!("OFFSCREEN_GDI frames={} verified_exact_anvil_pixels={} control_sample_checks={} gradient_endpoint_checks={} saved=8 desktop=none window=none audio=none engine=none",frames,pixels,frames*26,frames*2);
    Ok(())
}
fn event_snapshots()->[(S,&'static str,&'static str);7]{
    let mut d=Demo::new();let idle=d.view;d.key(0x44,false);for _ in 0..12{d.timer();}let running=d.view;
    d.key(0x50,false);d.timer();let draining=d.view;for _ in 0..10{d.timer();}let paused=d.view;
    d.key(0x44,false);let cancelled=d.view;d.key(0x44,false);for _ in 0..40{d.timer();}let complete=d.view;
    d.key(0x44,false);d.finish(1,false);let failed=d.view;
    [(idle,"idle","Idle"),(running,"running","Demo: running"),(draining,"draining","Draining active jobs"),(paused,"paused","Demo: paused"),(cancelled,"cancelled","Demo: cancelled"),(complete,"complete","Demo: complete"),(failed,"failed","Demo: failed")]
}
unsafe fn event_suite(dir:&Path,include_drain:bool)->Result<(),String>{
    std::fs::create_dir(dir).map_err(|e|e.to_string())?;
    let mut unique=std::collections::HashSet::new();let mut exact=0usize;let mut count=0;
    for(s,name,label_expected) in event_snapshots(){
        if !include_drain&&name=="draining"{continue}
        if state_text(s)!=label_expected{return Err("status label mismatch".into())}
        let w=760;let h=540;let q=layout::layout(w,h).ok_or("layout")?;
        let d=Dib::new(w,h)?;if !draw(d.dc,w,h,s)||GdiFlush()==0{return Err("event draw failed".into())}exact+=verify_frame(&d,&q,s)?;
        let mut region=Vec::new();let px=d.pixels();for y in q.state_value.t..q.state_value.b{for x in q.state_value.l..q.state_value.r{region.extend(pixel(px,w,x,y));}}
        if !region.chunks_exact(3).any(|p|p==expected_color(INK)){return Err("missing status text ink".into())}
        if !unique.insert(region){return Err("duplicate status raster".into())}
        one_offscreen(w,h,s,Some(&dir.join(format!("event-{name}-760x540.ppm"))))?;
        one_offscreen(400,480,s,None)?;count+=1;
    }
    println!("EVENT_RENDER status_frames={} compact_checks={} distinct_status_regions={} exact_wide_anvil_pixels={} desktop=none window=none audio=none engine=none",count,count,unique.len(),exact);
    Ok(())
}
unsafe fn run(args:&[String])->i32{
    if args.len()==3&&(args[1]=="--event-suite"||args[1]=="--drain-event-suite"){return match event_suite(Path::new(&args[2]),args[1]=="--drain-event-suite"){Ok(())=>0,Err(e)=>{eprintln!("HOLD: {}",e);4}};}

    if args.len()==2&&args[1]=="--self-test"{return if self_test(){println!("Native responsive ABI/state/layout self-test PASS");0}else{3}}
    if args.len()==3&&args[1]=="--offscreen-suite"{
        return match offscreen_suite(Path::new(&args[2])){Ok(())=>0,Err(e)=>{eprintln!("HOLD: {}",e);4}};
    }
    if args.len()!=1{return 64}
    SetProcessDPIAware();
    let inst=GetModuleHandleW(null());let name=wide("BuildForgeResponsiveRustPreviewV2");let title=wide("BuildForge - Native Rust preview (no engine)");
    let c=Wc{style:0,proc:Some(wnd),cls_extra:0,wnd_extra:0,instance:inst,icon:null_mut(),cursor:LoadCursorW(null_mut(),32512usize as *const u16),bg:null_mut(),menu:null(),name:name.as_ptr()};
    if RegisterClassW(&c)==0{return 2}
    let mut r=R{l:0,t:0,r:760,b:540};if AdjustWindowRect(&mut r,STYLE,0)==0{return 2}
    let h=CreateWindowExW(0,name.as_ptr(),title.as_ptr(),STYLE,0x80000000u32 as i32,0x80000000u32 as i32,r.r-r.l,r.b-r.t,null_mut(),null_mut(),inst,null_mut());
    if h.is_null(){return 2}
    ShowWindow(h,5);UpdateWindow(h);
    if SetTimer(h,1,80,null_mut())==0{DestroyWindow(h);return 5}
    let mut msg:Msg=std::mem::zeroed();loop{
        let n=GetMessageW(&mut msg,null_mut(),0,0);
        if n==-1{return 6}if n==0{return msg.wp as i32}
        TranslateMessage(&msg);DispatchMessageW(&msg);
    }
}
fn main(){let args:Vec<_>=std::env::args().collect();std::process::exit(unsafe{run(&args)});}

#[cfg(test)]
mod preview_tests{
    use super::*;
    fn lum(rgb:render::Rgb)->f64{
        let v=rgb.map(|x|{let c=x as f64/255.0;if c<=0.04045{c/12.92}else{((c+0.055)/1.055).powf(2.4)}});
        v[0]*0.2126+v[1]*0.7152+v[2]*0.0722
    }
    fn contrast(a:render::Rgb,b:render::Rgb)->f64{let x=lum(a);let y=lum(b);(x.max(y)+0.05)/(x.min(y)+0.05)}
    #[test]fn typed_demo_keyboard_state_and_no_animation_when_paused(){
        let mut d=Demo::new();assert_eq!(d.view.phase,Some(Phase::Disconnected));assert!(!d.view.sound);
        for _ in 0..9{d.key(9,false)}assert_eq!(d.view.focus,9);assert_eq!(d.view.phase,Some(Phase::Disconnected));d.key(13,false);
        assert_eq!(d.view.phase,Some(Phase::Running));let j=d.job.state.generation;assert!(d.view.running);
        for _ in 0..12{d.timer();}assert_eq!(d.job.state.done,0);
        d.key(0x50,false);assert_eq!(state_text(d.view),"Pause requested");assert_eq!(d.view.phase,Some(Phase::Running));
        d.timer();assert_eq!(state_text(d.view),"Draining active jobs");assert!(d.view.running);assert!(active(d.view,9));assert_eq!(label(d.view,9),"Stop demo");
        for _ in 0..9{d.timer();assert_eq!(state_text(d.view),"Draining active jobs");assert_eq!(d.job.state.done,0)}
        d.timer();assert_eq!(state_text(d.view),"Demo: paused");assert_eq!(d.view.phase,Some(Phase::Paused));assert!(!d.view.running);assert_eq!(d.job.state.done,1);let tick=d.view.tick;
        for _ in 0..50{d.timer();}assert_eq!(d.view.tick,tick);assert_eq!(d.job.state.done,1);assert_eq!(d.job.state.generation,j);
        d.key(0x50,false);assert_eq!(state_text(d.view),"Resume requested");assert_eq!(d.view.phase,Some(Phase::Paused));d.timer();assert_eq!(d.view.phase,Some(Phase::Running));assert_eq!(d.job.state.generation,j);
        d.key(0x44,false);assert_eq!(d.view.phase,Some(Phase::Cancelled));assert!(!active(d.view,9));assert_eq!(label(d.view,9),"Start demo");
        d.key(32,false);assert_eq!(d.job.state.generation,j+1);d.key(0x52,false);assert!(d.view.reduced);assert_eq!(state_text(d.view),"Demo: running");for _ in 0..40{d.timer();}assert_eq!(d.view.phase,Some(Phase::Success));assert_eq!(d.view.tick,0);assert_eq!(d.job.state.done,2);
        d.key(0x53,false);assert!(d.view.sound);assert_eq!(d.view.focus,12);d.key(0x44,false);for _ in 0..10{d.timer();}d.finish(1,false);
        assert_eq!(d.view.phase,Some(Phase::Failed));assert!(!d.view.running);assert_eq!(d.job.state.poll(99999),None);
    }
    #[test]fn seven_status_snapshots_derive_from_events(){
        let rows=event_snapshots();for (row,phase) in rows.iter().zip([Phase::Disconnected,Phase::Running,Phase::Paused,Phase::Paused,Phase::Cancelled,Phase::Success,Phase::Failed]){assert_eq!(row.0.phase,Some(phase));assert_eq!(state_text(row.0),row.2);assert_eq!(row.0.running,phase==Phase::Running||row.1=="draining")}
    }
    #[test]fn interrupt_and_late_completion_during_synthetic_drain(){
        let mut d=Demo::new();d.key(0x44,false);d.key(0x50,false);d.timer();assert_eq!(state_text(d.view),"Draining active jobs");
        d.key(0x50,false);assert_eq!(state_text(d.view),"Resume requested");d.timer();assert_eq!(state_text(d.view),"Demo: running");assert_eq!(d.job.state.done,0);assert_eq!(d.job.state.generation,1);
        d.key(0x50,false);d.timer();d.key(0x44,false);assert_eq!(state_text(d.view),"Demo: cancelled");assert_eq!(d.job.state.done,0);
        d.key(0x44,false);for _ in 0..20{d.timer();}assert_eq!(d.job.state.done,1);d.key(0x50,false);d.timer();assert_eq!(state_text(d.view),"Draining active jobs");for _ in 0..10{d.timer();}
        assert_eq!(state_text(d.view),"Demo: complete");assert_eq!(d.job.state.done,2);assert_eq!(d.job.state.generation,2);
    }
    #[test]fn measured_palette_contrast(){
        for theme in 0..5{
            let ac=accent(S{theme,..INITIAL});
            assert!(contrast(ac,ROOT_BG)>=4.5&&contrast(ac,PANEL)>=4.5);
            assert!(contrast(INK,DEEP[theme])>=4.5&&contrast(MUTED,DEEP[theme])>=4.5);
        }
        assert!(contrast(INK,SELECTED)>=4.5&&contrast(MUTED,IDLE)>=4.5&&contrast(BADGE_INK,BADGE_BG)>=4.5);
        assert!(contrast(INK,IDLE)>=4.5&&contrast(MUTED,PANEL)>=4.5);
    }
    #[test]fn keyboard_focus_is_separate_from_activation(){
        let mut s=INITIAL;
        for i in 1..=13{s=cycle_focus(s,false);assert_eq!(s.focus,i%13);assert_eq!(s.theme,0);assert_eq!(s.style,0);assert!(!s.running);}
        s=cycle_focus(s,true);assert_eq!(s.focus,12);assert!(!s.sound);
        s=changed(s,s.focus);assert!(s.sound);assert_eq!(s.focus,12);
        s=changed(s,3);assert_eq!(s.theme,3);assert_eq!(s.focus,3);assert!(s.sound);
    }
}
