//! Pure responsive layout for the isolated Rust preview; no platform calls.
#[repr(C)] #[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct R { pub l:i32,pub t:i32,pub r:i32,pub b:i32 }
impl R{
    pub fn width(self)->i32{self.r-self.l} pub fn height(self)->i32{self.b-self.t}
    pub fn hit(self,x:i32,y:i32)->bool{x>=self.l&&x<self.r&&y>=self.t&&y<self.b}
    pub fn overlaps(self,b:R)->bool{self.l<b.r&&self.r>b.l&&self.t<b.b&&self.b>b.t}
}
#[derive(Clone, Debug)]
pub struct Layout{
    pub header:R,pub title:R,pub subtitle:R,pub badge:R,pub theme_label:R,
    pub hero:R,pub hero_label:R,pub hero_note:Option<R>,pub anvil:R,
    pub controls:R,pub state_label:R,pub state_value:R,pub buttons:[R;13],pub footer:R,pub wide:bool
}
fn grid(area:R,cols:i32,i:i32,btn:i32,gap:i32)->R{
    let row=i/cols;let col=i%cols;let available=area.width()-(cols-1)*gap;
    let left=area.l+col*available/cols+col*gap;
    let right=area.l+(col+1)*available/cols+col*gap;
    let top=area.t+row*(btn+gap);R{l:left,t:top,r:right,b:top+btn}
}
pub fn layout(w:i32,h:i32)->Option<Layout>{
    if !(400..=4096).contains(&w)||!(480..=2160).contains(&h){return None}
    let compact=w<700;let wide=w>=700;
    let margin=if compact{12}else{18};let gap=if compact{6}else{10};let btn=if compact{25}else{30};
    let width=(w-2*margin).min(860);let l=(w-width)/2;let r=l+width;
    let header=R{l,t:margin,r,b:margin+if compact{45}else{68}};
    let badge_width=if compact{122}else{170};
    let badge=R{l:r-badge_width-10,t:header.t+(header.height()-25)/2,r:r-10,b:header.t+(header.height()-25)/2+25};
    let title=R{l:l+12,t:header.t+if compact{3}else{4},r:badge.l-8,b:header.t+if compact{28}else{40}};
    let subtitle=R{l:l+12,t:title.b,r:badge.l-8,b:header.b-3};
    let mut buttons=[R::default();13];
    let (theme_label,theme,cols,body_t)=if compact{
        let tl=R{l,t:header.b+3,r,b:header.b+17};
        let area=R{l,t:tl.b+2,r,b:0};
        let bottom=area.t+2*btn+gap;
        (tl,area,3,bottom+gap)
    }else{
        let tl=R{l,t:header.b+gap,r:l+65,b:header.b+gap+btn};
        let area=R{l:tl.r+gap,t:tl.t,r,b:0};
        (tl,area,5,area.t+btn+gap)
    };
    for i in 0..5{buttons[i]=grid(theme,cols,i as i32,btn,gap);}
    let footer=R{l,t:h-margin-if compact{24}else{28},r,b:h-margin};
    let body_b=footer.t-gap;
    let (hero,controls,state_label,state_value,control_grid)=if wide{
        let cw=(width*37/100).clamp(228,320);
        let c=R{l:r-cw,t:body_t,r,b:body_b};
        let label=R{l:c.l+12,t:c.t+10,r:c.r-12,b:c.t+28};
        let value=R{l:label.l,t:label.b+2,r:label.r,b:label.b+25};
        let grid=R{l:c.l+12,t:value.b+10,r:c.r-12,b:c.b-12};
        (R{l,t:body_t,r:c.l-gap,b:body_b},c,label,value,grid)
    }else{
        let grid_h=4*btn+3*gap;let ctop=body_b-grid_h-30;
        let c=R{l,t:ctop,r,b:body_b};
        let label=R{l:c.l+10,t:c.t+4,r:c.l+115,b:c.t+23};
        let value=R{l:label.r+5,t:label.t,r:c.r-10,b:label.b};
        let grid=R{l:c.l+10,t:c.t+26,r:c.r-10,b:c.b-4};
        (R{l,t:body_t,r,b:ctop-gap},c,label,value,grid)
    };
    for i in 5..13{buttons[i]=grid(control_grid,2,(i-5)as i32,btn,gap);}
    let hero_label=R{l:hero.l+10,t:hero.t+4,r:hero.r-10,b:hero.t+23};
    let (aw,ah)=if hero.width()>=320&&hero.height()>=264{(288,224)}
      else if hero.width()>=176&&hero.height()>=137{(144,112)}else{return None};
    let spare=hero.height()-23-ah;
    let note=if spare>=22{Some(R{l:hero.l+10,t:hero.b-22,r:hero.r-10,b:hero.b-3})}else{None};
    let usable=hero.height()-23-if note.is_some(){22}else{0};
    let ax=hero.l+(hero.width()-aw)/2;let ay=hero.t+23+(usable-ah)/2;
    let anvil=R{l:ax,t:ay,r:ax+aw,b:ay+ah};
    Some(Layout{header,title,subtitle,badge,theme_label,hero,hero_label,hero_note:note,anvil,controls,state_label,state_value,buttons,footer,wide})
}
impl Layout{pub fn hit(&self,x:i32,y:i32)->Option<usize>{self.buttons.iter().position(|r|r.hit(x,y))}}
#[cfg(test)] mod tests{
 use super::*;
 #[test]fn control_bounds_and_hit_regions(){
    for(w,h)in[(400,480),(480,640),(619,500),(620,500),(699,500),(700,500),(760,540),(1040,620),(1600,900)]{
        let q=layout(w,h).unwrap();let whole=R{l:0,t:0,r:w,b:h};
        assert!(q.header.hit(q.badge.l,q.badge.t)&&!q.badge.overlaps(q.title)&&!q.badge.overlaps(q.subtitle));
        for(i,a)in q.buttons.iter().enumerate(){assert!(whole.hit(a.l,a.t)&&whole.hit(a.r-1,a.b-1));assert!(a.width()>=85&&a.height()>=25);
            assert_eq!(q.hit((a.l+a.r)/2,(a.t+a.b)/2),Some(i));assert!(!a.overlaps(q.hero)&&!a.overlaps(q.footer)&&!a.overlaps(q.header));
            for b in &q.buttons[..i]{assert!(!a.overlaps(*b));}
            if i>=5{assert!(q.controls.hit(a.l,a.t)&&q.controls.hit(a.r-1,a.b-1));assert!(!a.overlaps(q.state_label)&&!a.overlaps(q.state_value));}
        }
        assert!(q.hero.hit(q.anvil.l,q.anvil.t)&&q.hero.hit(q.anvil.r-1,q.anvil.b-1));
        assert_eq!(q.hit(q.anvil.l,q.anvil.t),None);assert_eq!(q.hit(-1,-1),None);
        assert!(!q.hero.overlaps(q.footer)&&!q.hero.overlaps(q.controls)&&!q.hero_label.overlaps(q.anvil));
        if let Some(n)=q.hero_note{assert!(!n.overlaps(q.anvil));}
        assert!(matches!((q.anvil.width(),q.anvil.height()),(144,112)|(288,224)));
    }
 }
 #[test]fn responsive_and_too_small(){assert!(!layout(480,640).unwrap().wide);assert!(layout(760,540).unwrap().wide);assert!(layout(399,480).is_none());assert!(layout(400,479).is_none());assert!(layout(5000,480).is_none());}
}
