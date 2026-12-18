//! Offline Windows console. No network, Python, IDE or serial monitor required.
mod export;
mod images;
mod usb;
use skydrop::flight::Mode;
use std::{
    env, fs,
    io::{self, Write},
    path::{Path, PathBuf},
};
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn ask(prompt: &str) -> Result<String> {
    print!("{prompt}");
    io::stdout().flush()?;
    let mut s = String::new();
    if io::stdin().read_line(&mut s)? == 0 {
        return Err("Input closed".into());
    }
    Ok(s.trim().to_string())
}

fn port() -> Result<serialport::SerialPortInfo> {
    let ports = serialport::available_ports()?;
    for p in &ports {
        let desc = match &p.port_type {
            serialport::SerialPortType::UsbPort(u) => u.product.as_deref().unwrap_or("USB serial"),
            _ => "serial port",
        };
        println!("  {}   {desc}", p.port_name);
    }
    if ports.is_empty() {
        println!("No ports listed. Check Device Manager > Ports and the data cable.");
    }
    let input = ask("Type the board port (like COM5 or 5): ")?;
    if input.is_empty() {
        return Err("No port selected.".into());
    }
    let name = if input.bytes().all(|b| b.is_ascii_digit()) {
        format!("COM{input}")
    } else {
        input
    };
    if let Some(p) = ports
        .into_iter()
        .find(|x| x.port_name.eq_ignore_ascii_case(&name))
    {
        return Ok(p);
    }
    // PTYs are usable serial devices but are not enumerated as USB bridges.
    #[cfg(target_os = "linux")]
    if name
        .strip_prefix("/dev/pts/")
        .and_then(|n| n.parse::<u32>().ok())
        .is_some()
    {
        return Ok(serialport::SerialPortInfo {
            port_name: name,
            port_type: serialport::SerialPortType::Unknown,
        });
    }
    #[cfg(windows)]
    if name
        .to_ascii_uppercase()
        .strip_prefix("COM")
        .and_then(|x| x.parse::<u16>().ok())
        .is_some()
    {
        return Ok(serialport::SerialPortInfo {
            port_name: name.to_ascii_uppercase(),
            port_type: serialport::SerialPortType::Unknown,
        });
    }
    Err("Port not found. Unplug, check which COM disappears and reconnect.".into())
}

fn check(folder: &Path) -> Result<()> {
    for mode in Mode::ALL {
        let image = images::load(folder, mode)?;
        println!("OK  {}.bin  {} bytes", mode.name(), image.len());
    }
    Ok(())
}

fn action(root: &Path, choice: &str) -> Result<()> {
    let folder = root.join("firmware");
    if choice == "7" {
        return check(&folder);
    }
    let mode = match choice {
        "1" => Some(Mode::Logger),
        "4" | "5" => {
            println!("Use a positional SG90 only. Start with an unloaded BENCH test.");
            println!("Both start at 1500 us. PLUS moves to 1700 us and MINUS to 1300 us.");
            if choice == "5" {
                println!("AUTO requires a passed stationary latch test in the SAME direction.");
            }
            let sign = ask("Type + or - for the tested direction, or Enter to cancel: ")?;
            match (choice, sign.as_str()) {
                ("4", "+") => Some(Mode::BenchPlus),
                ("4", "-") => Some(Mode::BenchMinus),
                ("5", "+") => Some(Mode::AutoPlus),
                ("5", "-") => Some(Mode::AutoMinus),
                _ => return Ok(()),
            }
        }
        "2" | "3" | "6" => None,
        _ => return Ok(()),
    };
    println!("USB only. Disconnect battery, converter, servo and arm jumper.");
    println!("Wait until recording has finished. Close any other serial program.");
    let info = port()?;
    if choice == "2" {
        return usb::status(&info.port_name);
    }
    let image = if let Some(m) = mode {
        let image = images::load(&folder, m)?;
        println!(
            "Install {} on {}? This replaces the board program and partition table.",
            m.name(),
            info.port_name
        );
        println!("SkyDrop log slots are outside this write. Use only a dedicated board.");
        if ask("Type INSTALL to continue: ")? != "INSTALL" {
            return Ok(());
        }
        Some(image)
    } else {
        None
    };
    let connection = ask("Enter = normal USB, S = slow, M = manual BOOT: ")?.to_ascii_uppercase();
    let (manual, baud) = match connection.as_str() {
        "" => (false, 460800),
        "S" => (false, 115200),
        "M" => {
            ask("Hold BOOT, tap EN, release BOOT, then press Enter here. ")?;
            (true, 115200)
        }
        _ => return Ok(()),
    };
    println!("Connecting to {}...", info.port_name);
    let mut board = usb::Link::connect(info, manual, baud)?;
    if let Some(image) = image {
        board.install(&image)
    } else {
        board.backup(
            &export::new_directory(&root.join("Exports"))?,
            choice == "6",
        )
    }
}

fn interactive(root: PathBuf) -> Result<()> {
    loop {
        println!(
            "\n  SkyDrop   /   ESP32   /   offline kit v{}",
            env!("CARGO_PKG_VERSION")
        );
        println!("  1   Install LOGGER (start here, no servo)");
        println!("  2   Check live sensor and status");
        println!("  3   Save ALL runs to CSV");
        println!("  4   Install BENCH for stationary servo checks");
        println!("  5   Install AUTO for a tested latch");
        println!("  6   Back up, then optionally clear all logs");
        println!("  7   Check the five firmware files (no board)");
        println!("  0   Exit");
        let choice = ask("\nChoose a number: ")?;
        if choice == "0" {
            break;
        }
        if let Err(e) = action(&root, &choice) {
            eprintln!("\nStopped: {e}");
            eprintln!(
                "For USB trouble, check COM and the data cable, press EN or retry with S or M."
            );
            eprintln!("See the field guide. Keep any backups. Never erase to fix a cable.");
        }
    }
    Ok(())
}

fn main() -> Result<()> {
    let root = env::current_exe()?
        .parent()
        .ok_or("Missing application folder")?
        .to_path_buf();
    let args: Vec<_> = env::args_os().skip(1).collect();
    match args.as_slice() {
        [] => interactive(root),
        [flag, folder] if flag == "--check" => check(Path::new(folder)),
        [flag, file, parent] if flag == "--decode" => {
            let data = fs::read(file)?;
            let dir = export::new_directory(Path::new(parent))?;
            export::export(&dir, &data)?;
            Ok(())
        }
        [file] if Path::new(file).is_file() => {
            let data = fs::read(file)?;
            let dir = export::new_directory(&root.join("Exports"))?;
            let result = export::export(&dir, &data);
            if let Err(ref e) = result {
                eprintln!("{e}");
            }
            ask("Press Enter to close. ")?;
            result.map(|_| ())
        }
        _ => Err("Use --check FIRMWARE_FOLDER or --decode BACKUP_FILE EXPORT_FOLDER".into()),
    }
}
