//! UI-only energy policy. No writes to clocks, PMIC, charge or thermal registers.
#[derive(Debug)]
pub struct Energy { conserving: bool }
impl Default for Energy {fn default()->Self{Self{conserving:true}}}
impl Energy {
    pub fn update(&mut self, battery: Option<u64>, thermal: Option<f64>) -> bool {
        let low = battery.is_some_and(|v| v <= 20);
        let hot = thermal.is_some_and(|v| v.is_finite() && v >= 65.0);
        if low || hot || !battery.is_some_and(|v|v<=100) || !thermal.is_some_and(|v|v.is_finite()&&(-40.0..=150.0).contains(&v)) { self.conserving = true; }
        else if battery.is_some_and(|v| (25..=100).contains(&v)) && thermal.is_some_and(|v| v.is_finite() && v <= 58.0) { self.conserving = false; }
        self.conserving
    }
    pub fn frame_ms(&self, gpu: bool) -> u64 { match (gpu,self.conserving) { (true,false)=>16,(true,true)=>33,(false,false)=>66,(false,true)=>125 } }
}
#[cfg(test)] mod tests { use super::*;
 #[test] fn hysteresis() { let mut e=Energy::default(); assert!(!e.update(Some(80),Some(35.))); assert!(e.update(Some(20),Some(35.))); assert!(e.update(Some(23),Some(35.))); assert!(e.update(None,None)); assert!(!e.update(Some(25),Some(58.))); assert!(e.update(Some(70),Some(65.))); assert!(e.update(Some(70),Some(60.))); }
 #[test] fn budgets() { let mut e=Energy::default(); assert_eq!(e.frame_ms(false),125); e.update(Some(80),Some(35.)); assert_eq!(e.frame_ms(false),66); e.update(Some(10),None); assert_eq!(e.frame_ms(false),125); assert_eq!(e.frame_ms(true),33); }
}
