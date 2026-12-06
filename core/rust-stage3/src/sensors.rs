//! Bounded parallax input. Native sensor acquisition is a separate HAL gate.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Tilt { pub x:f32, pub y:f32 }
#[derive(Clone, Copy, Debug)]
pub struct Parallax { target:Tilt, current:Tilt, pub enabled:bool, pub visible:bool, pub low_power:bool, pub reduced:bool }
impl Default for Parallax { fn default()->Self { Self{target:Tilt::default(),current:Tilt::default(),enabled:true,visible:true,low_power:false,reduced:false} } }
impl Parallax {
    pub fn sample(&mut self,x:f32,y:f32) { if x.is_finite() && y.is_finite() {self.target=Tilt{x:x.clamp(-1.0,1.0),y:y.clamp(-1.0,1.0)};} }
    /// Input is gravity in m/s², transformed into display axes by the platform adapter.
    pub fn gravity(&mut self,x:f32,y:f32,z:f32) { let n=(x*x+y*y+z*z).sqrt(); if n.is_finite()&&(7.0..=12.0).contains(&n){self.sample(x/n,y/n);} }
    pub fn active(&self)->bool { self.enabled&&self.visible&&!self.low_power&&!self.reduced }
    pub fn tick(&mut self,dt:f32)->Tilt {
        if !self.active(){self.current=Tilt::default();self.target=Tilt::default();return self.current;}
        let dt=if dt.is_finite(){dt.clamp(0.0,0.1)}else{0.0};let a=1.0-(-12.0*dt).exp();
        self.current.x+=(self.target.x-self.current.x)*a;self.current.y+=(self.target.y-self.current.y)*a;
        if (self.target.x-self.current.x).abs()+(self.target.y-self.current.y).abs()<=0.0005 {self.current=self.target;}
        self.current
    }
    pub fn moving(&self)->bool { self.active() && ((self.target.x-self.current.x).abs()+(self.target.y-self.current.y).abs()>0.0005) }
}
