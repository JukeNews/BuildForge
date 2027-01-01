//! Pure responsive layout for the isolated Rust preview; no platform calls.
#[repr(C)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct R { pub l:i32,pub t:i32,pub r:i32,pub b:i32 }
impl R {
    pub fn width(self)->i32 {self.r-self.l}
    pub fn height(self)->i32 {self.b-self.t}
    pub fn hit(self,x:i32,y:i32)->bool {x>=self.l&&x<self.r&&y>=self.t&&y<self.b}
    pub fn overlaps(self,b:R)->bool {self.l<b.r&&self.r>b.l&&self.t<b.b&&self.b>b.t}
}
#[derive(Clone, Debug)]
pub struct Layout {pub hero:R,pub anvil:R,pub buttons:[R;13],pub footer:R,pub wide:bool}
const PAD:i32=16;
const GAP:i32=8;
const BTN:i32=30;
fn grid(area:R,cols:i32,i:i32)->R {
    let row=i/cols;let col=i%cols;
    let available=area.width()-(cols-1)*GAP;
    let left=area.l+col*available/cols+col*GAP;
    let right=area.l+(col+1)*available/cols+col*GAP;
    let top=area.t+row*(BTN+GAP);
    R{l:left,t:top,r:right,b:top+BTN}
}
pub fn layout(w:i32,h:i32)->Option<Layout> {
    if !(400..=4096).contains(&w)||!(480..=2160).contains(&h){return None}
    let mut buttons=[R::default();13];
    let cols=if w>=620{5}else{3};
    let theme=R{l:PAD,t:42,r:w-PAD,b:0};
    for i in 0..5{buttons[i]=grid(theme,cols,i as i32);}
    let body_t=42+((5+cols-1)/cols)*(BTN+GAP);
    let footer=R{l:PAD,t:h-40,r:w-PAD,b:h-12};
    let body_b=footer.t-GAP;
    let wide=w>=700;
    let (hero,controls)=if wide {
        let controls=R{l:w-PAD-228,t:body_t,r:w-PAD,b:body_b};
        (R{l:PAD,t:body_t,r:controls.l-GAP,b:body_b},controls)
    } else {
        let ctop=body_b-4*BTN-3*GAP;
        (R{l:PAD,t:body_t,r:w-PAD,b:ctop-GAP},R{l:PAD,t:ctop,r:w-PAD,b:body_b})
    };
    for i in 5..13 {buttons[i]=grid(controls,2,(i-5) as i32);}
    // Integer scale keeps the CPU pixel design crisp. It is never enlarged: the
    // compact mechanical motif must not displace the controls.
    let (aw,ah)=if hero.width()>=320&&hero.height()>=264{(288,224)}
                else if hero.width()>=176&&hero.height()>=152{(144,112)}
                else{return None};
    let ax=hero.l+(hero.width()-aw)/2;
    let ay=hero.t+32+(hero.height()-32-ah)/2;
    let anvil=R{l:ax,t:ay,r:ax+aw,b:ay+ah};
    Some(Layout{hero,anvil,buttons,footer,wide})
}
impl Layout {
    pub fn hit(&self,x:i32,y:i32)->Option<usize>{self.buttons.iter().position(|r|r.hit(x,y))}
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn control_bounds_and_hit_regions(){
        for (w,h) in [(400,480),(480,640),(619,500),(620,500),(699,500),(700,500),(760,540),(1040,620),(1600,900)] {
            let q=layout(w,h).unwrap();
            let whole=R{l:0,t:0,r:w,b:h};
            for (i,a) in q.buttons.iter().enumerate(){
                assert!(whole.hit(a.l,a.t)&&whole.hit(a.r-1,a.b-1));
                assert!(a.width()>=100&&a.height()==BTN);
                assert_eq!(q.hit((a.l+a.r)/2,(a.t+a.b)/2),Some(i));
                assert!(!a.overlaps(q.hero)&&!a.overlaps(q.footer));
                for b in &q.buttons[..i]{assert!(!a.overlaps(*b));}
            }
            assert!(q.hero.hit(q.anvil.l,q.anvil.t)&&q.hero.hit(q.anvil.r-1,q.anvil.b-1));
            assert_eq!(q.hit(q.anvil.l,q.anvil.t),None);
            assert_eq!(q.hit(-1,-1),None);assert!(!q.hero.overlaps(q.footer));
            assert!(matches!((q.anvil.width(),q.anvil.height()),(144,112)|(288,224)));
        }
    }
    #[test] fn responsive_and_too_small(){
        assert!(!layout(480,640).unwrap().wide);
        assert!(layout(760,540).unwrap().wide);
        assert!(layout(399,480).is_none());
        assert!(layout(400,479).is_none());
        assert!(layout(5000,480).is_none());
    }
}
