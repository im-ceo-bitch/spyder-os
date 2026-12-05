use spyder_foundation::LinuxHal;
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut args = std::env::args_os().skip(1);
    match (args.next(), args.next(), args.next()) {
        (Some(cmd), None, None) if cmd == "snapshot" => {
            println!("{}", LinuxHal::new("/").snapshot().json());
            ExitCode::SUCCESS
        }
        (Some(cmd), Some(root), None) if cmd == "snapshot-fixture" => {
            println!(
                "{}",
                LinuxHal::new(std::path::PathBuf::from(root))
                    .snapshot()
                    .json()
            );
            ExitCode::SUCCESS
        }
        _ => {
            eprintln!("Usage: spyder-system snapshot | snapshot-fixture ROOT");
            ExitCode::from(2)
        }
    }
}
