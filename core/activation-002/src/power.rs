//! Conservative eligibility policy; no hardware writes. Linux battery temp uses tenths of C.
pub fn battery_allows_suspend(capacity: Option<u32>, temp: Option<i32>, health: &str) -> bool {
    capacity.is_some_and(|v| (20..=100).contains(&v))
        && temp.is_some_and(|v| (50..=400).contains(&v))
        && health == "Good"
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn valid() { assert!(battery_allows_suspend(Some(53),Some(277),"Good")); }
    #[test] fn fail_closed() { for (c,t,h) in [(None,Some(277),"Good"),(Some(19),Some(277),"Good"),(Some(50),None,"Good"),(Some(50),Some(401),"Good"),(Some(50),Some(277),"Unknown")] { assert!(!battery_allows_suspend(c,t,h)); } }
}
