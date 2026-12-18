//! QEMU-only executable. Does not configure GPIO/PWM or use any real sensors.
//! The test harness adds a private marker to scratch flash. Not a flight image.
#![no_std]
#![no_main]

use esp_println::println;
use skydrop::{
    flight::*,
    imu::*,
    journal::{self, Flash},
};
use skydrop_fw::Storage;
esp_bootloader_esp_idf::esp_app_desc!();

#[esp_hal::main]
fn main() -> ! {
    let p = esp_hal::init(esp_hal::Config::default());
    let (mut flash, size) = Storage::attach(p.FLASH).unwrap();
    let mut key = [0u8; 16];
    flash.read(0x9000, &mut key).unwrap();
    assert_eq!(&key, b"SKYDROP-QEMU-001");
    let slot = journal::open(&mut flash, size).unwrap();
    let id = slot.id();
    assert!((1..=3).contains(&id));
    let mode = if id == 1 {
        Mode::AutoPlus
    } else {
        Mode::Logger
    };
    let settings = Settings::default();
    let mut control = Controller::new(mode, settings).unwrap();
    let mut writer = slot.start(mode, settings).unwrap();
    println!("QEMU START id={id}");
    let mut commands = 0;
    for i in 0..2400 {
        let t = i * PERIOD_US;
        let sample = match i {
            430..=460 => Ok(Sample {
                a: [3, -2, 10],
                w: [20, 5, 7],
            }),
            490 => Ok(Sample {
                a: [0, 0, i16::MIN],
                w: [i16::MAX, 0, 0],
            }),
            505 => Err(Fault::Bus),
            506 => Err(Fault::Stale),
            _ => Ok(Sample {
                a: [0, 0, G],
                w: [0; 3],
            }),
        };
        let frame = control.step(t, sample, false, |o| {
            if matches!(o, Output::Release(_)) {
                commands += 1;
            }
            Some(t + 25)
        });
        writer.push(frame).unwrap();
        if id == 2 && i == 505 {
            stop("QEMU INTERRUPTED id=2")
        }
    }
    let s = control.summary();
    assert_eq!(s.detected, Some(4_360_000));
    assert_eq!(commands, if id == 1 { 1 } else { 0 });
    writer.finish(s).unwrap();
    println!("QEMU SAVED id={id} commands={commands}");
    stop("QEMU PASS")
}

fn stop(message: &str) -> ! {
    println!("{message}");
    loop {
        core::hint::spin_loop()
    }
}

#[panic_handler]
fn panic(info: &core::panic::PanicInfo<'_>) -> ! {
    println!("QEMU FAIL {info}");
    stop("FAILED")
}
