use std::{env,process::Command};
fn main(){
    println!("cargo:rerun-if-changed=tools/font_atlas.py");
    println!("cargo:rerun-if-changed=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf");
    let out=env::var_os("OUT_DIR").expect("OUT_DIR");
    let status=Command::new("/usr/bin/python3").arg("tools/font_atlas.py").arg(out).status().expect("Python build tool required (not runtime)");
    assert!(status.success(),"Font atlas generation failed");
}
