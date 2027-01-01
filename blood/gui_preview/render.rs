pub const W:usize=288; pub const H:usize=224;
pub type Rgb=[u32;3];
pub const PALETTES:[[Rgb;4];5]=[
 [[7,6,12],[242,239,255],[155,140,255],[110,231,245]],
 [[4,9,17],[224,251,255],[56,189,248],[125,249,255]],
 [[10,6,18],[255,232,240],[192,132,252],[255,101,122]],
 [[12,7,5],[255,245,224],[251,146,60],[253,224,71]],
 [[4,12,9],[230,255,245],[52,211,153],[110,231,183]],
];
const GLYPH:[[u32;7];7]=[[0;7],[0,0,31,0,31,0,0],[10,10,31,10,31,10,10],[0,4,4,31,4,4,0],[14,17,21,21,23,16,14],[0,0,0,31,0,0,0],[0,21,14,31,14,21,0]];
#[derive(Clone,Copy,Debug,PartialEq,Eq)] pub enum Style {Ascii,Dots,Glitch,Solid}
pub fn mix(a:Rgb,b:Rgb,w:u32)->Rgb{core::array::from_fn(|i|(a[i]*(255-w)+b[i]*w+127)/255)}
pub fn pose(running:bool,tick:u64,motion:bool,reduced:bool)->usize{if running&&motion&&!reduced{((tick/6)%4) as usize}else{0}}
pub fn role(cx:usize,cy:usize,p:usize,spark:bool)->usize{
 let hy=[5,9,13,9][p];
 if (21..=28).contains(&cx)&&(hy..=hy+2).contains(&cy){return 4}
 if (29..=40).contains(&cx){let mid=hy+1-(cx-29)/4;if (mid..=mid+1).contains(&cy){return 5}}
 if spark&&matches!((cx,cy),(17,13)|(18,14)|(20,12)|(29,12)|(31,14)|(32,13)|(15,15)|(34,15)){return 6}
 if cy==16&&(8..=39).contains(&cx){return 1}
 if (cy==17&&(10..=39).contains(&cx))||(cy==18&&(13..=36).contains(&cx))||(cy==19&&(16..=33).contains(&cx))||((20..=23).contains(&cy)&&(19..=29).contains(&cx)){return 2}
 if (cy==24&&(16..=32).contains(&cx))||(cy==25&&(12..=36).contains(&cx)){return 3} 0
}
pub fn mask(style:Style,r:usize,px:usize,py:usize,cx:usize,cy:usize)->bool{ match style {
 Style::Solid=>true,
 Style::Ascii=>px<5&&py<7&&(GLYPH[r][py]&(1u32<<(4-px)))!=0,
 Style::Dots=>{let radius=if r==6{1}else{2};px.abs_diff(2).pow(2)+py.abs_diff(3).pow(2)<=radius*radius},
 Style::Glitch=>px<5&&py<7&&(r==6||(px*3+py+cx+cy)%4<if r==1||r==4{3}else{2}),
}}
pub fn frame(theme:usize,style:Style,running:bool,tick:u64,motion:bool,reduced:bool)->Vec<u8>{
 let [bg,ink,a,b]=PALETTES[theme];let colors=[bg,mix(ink,b,80),mix(a,ink,96),mix(bg,a,180),mix(ink,a,128),mix(a,b,65),b];
 let p=pose(running,tick,motion,reduced);let spark=p==2&&tick%6<3;let mut out=Vec::with_capacity(W*H*3);
 for y in 0..H {for x in 0..W {let glow=38usize.saturating_sub(x.abs_diff(W/2)*38/(W/2)+y*38/H) as u32;let r=role(x/6,y/8,p,spark);
 let mut c=if r==0||!mask(style,r,x%6,y%8,x/6,y/8){mix(bg,a,glow)}else{colors[r]};
 if style==Style::Solid&&(1..=5).contains(&r){c=mix(c,b,((x+y)%17) as u32);}out.extend(c.map(|v|v as u8));}}
 out
}
pub fn ppm(rgb:&[u8])->Vec<u8>{assert_eq!(rgb.len(),W*H*3);let mut out=b"P6\n288 224\n255\n".to_vec();out.extend_from_slice(rgb);out}
#[cfg(test)] mod tests{use super::*;#[test]fn geometry(){assert_eq!(role(21,5,0,false),4);assert_eq!(role(21,13,2,true),4);assert_eq!(role(17,13,2,true),6);assert_eq!(role(8,16,0,false),1);assert_eq!(role(24,21,0,false),2);assert_eq!(role(12,25,0,false),3);assert_eq!(role(11,25,0,false),0);}
#[test]fn styles_and_reduced(){for style in [Style::Ascii,Style::Dots,Style::Glitch,Style::Solid]{assert_eq!(frame(0,style,true,12,true,true),frame(0,style,false,0,true,false));assert_eq!(frame(0,style,true,12,false,false),frame(0,style,false,0,true,false));}assert_ne!(frame(3,Style::Solid,true,12,true,false),frame(3,Style::Solid,true,15,true,false));}
#[test]fn ppm_and_mix(){assert_eq!(mix([0,0,255],[255,0,0],128),[128,0,127]);let rgb=frame(4,Style::Dots,true,12,true,false);assert_eq!(rgb.len(),W*H*3);assert_eq!(ppm(&rgb).len(),15+W*H*3);}}
