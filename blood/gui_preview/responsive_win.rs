//! Detached responsive native Win32 preview. No engine, audio or desktop capture.
mod render;
mod layout;
use layout::{R,Layout};
use std::{cell::Cell,ffi::c_void,io::Write,path::Path,ptr::{null,null_mut}};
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
    fn SetProcessDPIAware()->i32;
}
#[link(name="gdi32")]extern "system"{
    fn CreateSolidBrush(color:u32)->H;fn DeleteObject(h:H)->i32;
    fn SetBkMode(dc:H,m:i32)->i32;fn SetTextColor(dc:H,c:u32)->u32;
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
struct S{theme:usize,style:usize,running:bool,motion:bool,reduced:bool,sound:bool,tick:u64}
const INITIAL:S=S{theme:0,style:0,running:false,motion:true,reduced:false,sound:false,tick:0};
thread_local!{static STATE:Cell<S>=Cell::new(INITIAL);}
fn wide(s:&str)->Vec<u16>{s.encode_utf16().chain(Some(0)).collect()}
fn col(c:render::Rgb)->u32{c[0]|(c[1]<<8)|(c[2]<<16)}
fn info(w:i32,h:i32)->Bi{Bi{header:Bih{size:40,w,h:-h,planes:1,bpp:32,compression:0,image:0,xppm:0,yppm:0,used:0,important:0},color:[0;4]}}
fn frame(s:S)->Vec<u8>{let st=[render::Style::Ascii,render::Style::Dots,render::Style::Glitch,render::Style::Solid][s.style];render::frame(s.theme,st,s.running,s.tick,s.motion,s.reduced)}
fn changed(mut s:S,i:usize)->S{match i{0..=4=>s.theme=i,5..=8=>s.style=i-5,9=>{s.running=!s.running;s.tick=0},10=>s.motion=!s.motion,11=>s.reduced=!s.reduced,12=>s.sound=!s.sound,_=>{}}s}
fn active(s:S,i:usize)->bool{match i{0..=4=>s.theme==i,5..=8=>s.style==i-5,9=>s.running,10=>s.motion,11=>s.reduced,12=>s.sound,_=>false}}
fn label(s:S,i:usize)->&'static str{let on=active(s,i);match i{0..=4=>THEMES[i],5..=8=>STYLES[i-5],9=>if on{"Stop demo"}else{"Start demo"},10=>if on{"Motion ON"}else{"Motion OFF"},11=>if on{"Reduce ON"}else{"Reduce OFF"},_=>if on{"Sound ON"}else{"Sound OFF"}}}
fn key_action(w:Wp)->Option<usize>{match w{0x31..=0x39=>Some(w-0x31),0x44=>Some(9),0x4d=>Some(10),0x52=>Some(11),0x53=>Some(12),_=>None}}
fn change(i:usize){STATE.with(|c|c.set(changed(c.get(),i)))}
unsafe fn fill(dc:H,r:R,c:u32)->bool{
    let b=CreateSolidBrush(c);if b.is_null(){return false}
    let ok=FillRect(dc,&r,b)!=0;DeleteObject(b);ok
}
unsafe fn txt(dc:H,x:i32,y:i32,s:&str,c:u32)->bool{
    let v=wide(s);SetBkMode(dc,1)!=0&&SetTextColor(dc,c)!=0xffff_ffff&&TextOutW(dc,x,y,v.as_ptr(),(v.len()-1)as i32)!=0
}
unsafe fn draw(dc:H,w:i32,h:i32,s:S)->bool{
    let [bg,ink,a,b]=render::PALETTES[s.theme];
    let mut ok=fill(dc,R{l:0,t:0,r:w,b:h},col(bg));
    let Some(q)=layout::layout(w,h) else{return ok&&txt(dc,12,12,"Resize to at least 400 x 480",col(ink))};
    ok&=txt(dc,16,12,"BuildForge / Native Rust preview",col(ink));
    let panel=render::mix(bg,a,30);
    ok&=fill(dc,q.hero,col(panel));
    ok&=fill(dc,R{l:q.hero.l,t:q.hero.t,r:q.hero.l+8,b:q.hero.t+3},col(b));
    ok&=txt(dc,q.hero.l+12,q.hero.t+10,"ANVIL  /  visual demo",col(ink));
    let f=frame(s);if f.len()!=render::W*render::H*3{return false}
    let mut dib=Vec::with_capacity(render::W*render::H*4);
    for p in f.chunks_exact(3){dib.extend([p[2],p[1],p[0],0]);}
    ok&=SetStretchBltMode(dc,3)!=0;
    ok&=StretchDIBits(dc,q.anvil.l,q.anvil.t,q.anvil.width(),q.anvil.height(),0,0,
        render::W as i32,render::H as i32,dib.as_ptr().cast(),&info(render::W as i32,render::H as i32),0,ROP)>0;
    for i in 0..13{
        let r=q.buttons[i];let on=active(s,i);
        ok&=fill(dc,r,col(render::mix(bg,a,if on{88}else{35})));
        let notch=R{l:r.l,t:r.t,r:r.l+4,b:r.b};
        if on{ok&=fill(dc,notch,col(b));}
        ok&=txt(dc,r.l+8,r.t+6,label(s,i),col(ink));
    }
    ok&=fill(dc,q.footer,col(panel));
    ok&=txt(dc,q.footer.l+8,q.footer.t+6,"OFFLINE  /  Sound pref only  /  Esc closes",col(b));
    ok
}
unsafe extern "system" fn wnd(h:H,m:u32,w:Wp,l:Lp)->Lp{
    match m{
        0x000f=>{let mut p:Paint=std::mem::zeroed();let dc=BeginPaint(h,&mut p);
            if !dc.is_null(){let mut r=R::default();if GetClientRect(h,&mut r)!=0{draw(dc,r.r,r.b,STATE.with(Cell::get));}EndPaint(h,&p);}0}
        0x0014=>1,
        0x0005=>{InvalidateRect(h,null(),0);0}
        0x0201=>{let x=l as u16 as i16 as i32;let y=((l as usize>>16)as u16)as i16 as i32;let mut r=R::default();
            if GetClientRect(h,&mut r)!=0{if let Some(i)=layout::layout(r.r,r.b).and_then(|q|q.hit(x,y)){change(i);InvalidateRect(h,null(),0);}}0}
        0x0113=>{if w==1{let redraw=STATE.with(|c|{let mut s=c.get();if s.running&&s.motion&&!s.reduced{s.tick=s.tick.wrapping_add(1);c.set(s);true}else{false}});if redraw{InvalidateRect(h,null(),0);}}0}
        0x0100=>{if w==27{DestroyWindow(h);}else if let Some(i)=key_action(w){change(i);InvalidateRect(h,null(),0);}0}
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
    let [bg,_,a,b]=render::PALETTES[s.theme];
    if pixel(px,d.w,0,0)!=expected_color(bg){return Err("wrong canvas color".into())}
    for (i,r) in q.buttons.iter().enumerate(){
        let expected=if active(s,i){b}else{render::mix(bg,a,35)};
        if pixel(px,d.w,r.l+1,r.t+1)!=expected_color(expected){return Err(format!("control {} pixels",i))}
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
    s.theme==4&&s.style==3&&s.running&&!s.motion&&s.reduced&&s.sound&&
    (0x31..=0x39).all(|k|key_action(k)==Some(k-0x31))&&key_action(0x44)==Some(9)&&frame(s).len()==render::W*render::H*3
}
unsafe fn offscreen_suite(dir:&Path)->Result<(),String>{
    std::fs::create_dir(dir).map_err(|e|e.to_string())?;
    let mut pixels=0usize;let mut frames=0;
    for theme in 0..5{for style in 0..4{
        let s=S{theme,style,running:true,tick:12,..INITIAL};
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
    println!("OFFSCREEN_GDI frames={} verified_exact_anvil_pixels={} control_sample_checks={} saved=8 desktop=none window=none audio=none engine=none",frames,pixels,frames*13);
    Ok(())
}
unsafe fn run(args:&[String])->i32{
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
