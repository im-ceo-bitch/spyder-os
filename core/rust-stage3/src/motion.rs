//! Time-based, interruptible gesture physics, independent of refresh rate.
fn finite(v: f32, fallback: f32) -> f32 { if v.is_finite() { v } else { fallback } }
pub fn unit(v: f32) -> f32 { finite(v, 0.0).clamp(0.0, 1.0) }
pub fn rubber(v: f32) -> f32 {
    let v = finite(v, 0.0);
    let excess = if v < 0.0 { v } else if v > 1.0 { v - 1.0 } else { return v };
    let edge = if excess < 0.0 { 0.0 } else { 1.0 };
    edge + excess.signum() * 0.16 * (1.0 - (-excess.abs() * 3.0).exp())
}
pub fn destination(p: f32, velocity: f32, was_open: bool) -> bool {
    let p = unit(p);
    let predicted = unit(p + finite(velocity, 0.0).clamp(-8.0, 8.0) * 0.12);
    if (predicted - p).abs() > 0.18 && (p - if was_open { 1.0 } else { 0.0 }).abs() > 0.045 {
        predicted > p
    } else { p >= if was_open { 0.58 } else { 0.42 } }
}
#[derive(Clone, Copy, Debug)]
pub struct Spring { from: f32, target: f32, velocity: f32, duration: f32, reduced: bool }
impl Spring {
    pub fn new(from: f32, target: f32, velocity: f32, reduced: bool) -> Self {
        let from = finite(from, 0.0).clamp(-0.16, 1.16);
        let target = unit(target);
        let delta = target - from;
        let duration = if delta.abs() < 0.0001 { 0.0 } else if reduced { 0.12 } else { (0.32 * (0.45 + 0.55 * delta.abs())).clamp(0.10, 0.50) };
        let omega = if duration > 0.0 { 8.0 / duration } else { 0.0 };
        let velocity = if reduced { 0.0 } else { (finite(velocity,0.0) * delta.signum()).clamp(0.0,omega*delta.abs()) * delta.signum() };
        Self { from, target, velocity, duration, reduced }
    }
    pub fn duration(self) -> f32 { self.duration }
    pub fn sample(self, t: f32) -> f32 {
        let t = finite(t,0.0).max(0.0);
        if t >= self.duration { return self.target; }
        if t == 0.0 { return self.from; }
        if self.reduced { return self.from + (self.target-self.from)*t/self.duration; }
        let w = 8.0/self.duration;
        let a = self.from-self.target;
        let raw = |s: f32| self.target + (a + (self.velocity+w*a)*s)*(-w*s).exp();
        let end = raw(self.duration)-self.from;
        if end.abs() < 1e-7 { return self.target; }
        (self.from + (raw(t)-self.from)*(self.target-self.from)/end).clamp(self.from.min(self.target),self.from.max(self.target))
    }
}
#[derive(Debug, Default)]
pub struct Motion { value: f32, origin: f32, last: f32, last_t: f32, velocity: f32, spring: Option<(Spring,f32)> }
impl Motion {
    pub fn value(&self) -> f32 { self.value }
    pub fn active(&self) -> bool { self.spring.is_some() }
    pub fn reset(&mut self, value: f32) { *self = Self { value:unit(value), ..Self::default() }; }
    pub fn begin(&mut self, t: f32) { self.tick(t); self.origin=self.value; self.last=self.value; self.last_t=finite(t,0.0); self.velocity=0.0; self.spring=None; }
    pub fn drag(&mut self, delta: f32, distance: f32, t: f32) {
        self.value=rubber(self.origin+finite(delta,0.0)/finite(distance,1.0).max(1.0));
        let dt=finite(t,self.last_t)-self.last_t;
        if dt>=0.001 { self.velocity=((self.value-self.last)/dt).clamp(-8.0,8.0); self.last=self.value; self.last_t=t; }
    }
    pub fn release(&mut self, t: f32, reduced: bool) -> bool {
        let velocity=if t-self.last_t>0.10 { 0.0 } else { self.velocity };
        let open=destination(self.value,velocity,self.origin>0.5);
        self.animate(if open {1.0}else{0.0},velocity,t,reduced);open
    }
    pub fn animate(&mut self, target:f32, velocity:f32, t:f32, reduced:bool) { self.spring=Some((Spring::new(self.value,target,velocity,reduced),finite(t,0.0))); }
    pub fn tick(&mut self, t:f32) {
        if let Some((s,start))=self.spring { let dt=finite(t,start)-start;self.value=s.sample(dt);if dt>=s.duration(){self.spring=None;} }
    }
}
