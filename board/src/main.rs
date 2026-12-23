#![no_std]
#![no_main]
#![forbid(unsafe_code)]

use esp_hal::{
    delay::Delay,
    gpio::{Input, InputConfig, Pull},
    i2c::master::{Config, I2c, SoftwareTimeout},
    time::{Duration, Instant},
    timer::timg::{MwdtStage, TimerGroup},
};
use esp_println::println;
use skydrop::{
    flight::{Controller, Gesture, Mode, Output, PERIOD_US, RUN_US, Settings},
    imu::{Decoder, G},
    journal, sensor,
};
use skydrop_fw::Storage;

#[cfg(feature = "servo")]
use {
    embedded_hal::pwm::SetDutyCycle,
    esp_hal::{
        gpio::DriveMode,
        ledc::{
            LSGlobalClkSource, Ledc, LowSpeed, channel, channel::ChannelIFace, timer,
            timer::TimerIFace,
        },
        time::Rate,
    },
};

// Identify the exact mode in the flash image. Omit the wall-clock build date.
use esp_bootloader_esp_idf as boot;
boot::esp_app_desc!(
    env!("CARGO_PKG_VERSION"),
    MODE.project(),
    "\0",
    "\0",
    boot::ESP_IDF_COMPATIBLE_VERSION,
    boot::MMU_PAGE_SIZE,
    0,
    u16::MAX,
    boot::SECURE_VERSION
);

const MODE: Mode = match (
    cfg!(feature = "servo"),
    cfg!(feature = "bench"),
    cfg!(feature = "minus"),
) {
    (false, _, _) => Mode::Logger,
    (true, false, false) => Mode::AutoPlus,
    (true, false, true) => Mode::AutoMinus,
    (true, true, false) => Mode::BenchPlus,
    (true, true, true) => Mode::BenchMinus,
};

fn halt(message: &str) -> ! {
    loop {
        println!("SKYDROP/1 STOP mode={} {message}", MODE.name());
        Delay::new().delay_millis(1000);
    }
}

#[esp_hal::main]
fn main() -> ! {
    let p = esp_hal::init(esp_hal::Config::default());
    let mut delay = Delay::new();
    let pin = Input::new(p.GPIO27, InputConfig::default().with_pull(Pull::Up));

    // No PWM at boot. In logger builds GPIO18 stays low for the entire run.
    #[cfg(not(feature = "servo"))]
    let _low = esp_hal::gpio::Output::new(p.GPIO18, esp_hal::gpio::Level::Low, Default::default());
    #[cfg(not(feature = "servo"))]
    let set_output = |_: Output| false;

    #[cfg(feature = "servo")]
    let mut ledc = Ledc::new(p.LEDC);
    #[cfg(feature = "servo")]
    let pwm_timer = {
        ledc.set_global_slow_clock(LSGlobalClkSource::APBClk);
        let mut timer = ledc.timer::<LowSpeed>(timer::Number::Timer0);
        timer
            .configure(timer::config::Config {
                duty: timer::config::Duty::Duty14Bit,
                clock_source: timer::LSClockSource::APBClk,
                frequency: Rate::from_hz(50),
            })
            .unwrap_or_else(|_| halt("PWM_TIMER"));
        timer
    };
    #[cfg(feature = "servo")]
    let mut set_output = {
        let mut ch = ledc.channel(channel::Number::Channel0, p.GPIO18);
        ch.configure(channel::config::Config {
            timer: &pwm_timer,
            duty_pct: 0,
            drive_mode: DriveMode::PushPull,
        })
        .unwrap_or_else(|_| halt("PWM_CHANNEL"));
        move |cmd: Output| {
            let us = match cmd {
                Output::Center => 1500,
                Output::Off => 0,
                Output::Release(us) => u32::from(us),
            };
            let duty = ((us * 16384 + 10_000) / 20_000) as u16;
            ch.set_duty_cycle(duty).is_ok()
        }
    };
    println!("SKYDROP/1 BOOT mode={} pwm=off", MODE.name());
    let (mut flash, size) =
        Storage::attach(p.FLASH).unwrap_or_else(|_| halt("FLASH_SIZE_OR_ENCRYPTION"));
    let vacant = match journal::open(&mut flash, size) {
        Ok(slot) => slot,
        Err(journal::Error::Full) => halt("FULL export and archive"),
        Err(journal::Error::Layout) => halt("PARTITION"),
        Err(_) => halt("FLASH_READ"),
    };
    let id = vacant.id();
    println!("SKYDROP/1 FLASH bytes={size} next={id}");
    let mut bus = I2c::new(
        p.I2C0,
        Config::default()
            .with_software_timeout(SoftwareTimeout::Transaction(Duration::from_millis(5))),
    )
    .unwrap_or_else(|_| halt("I2C_CONFIG"))
    .with_sda(p.GPIO21)
    .with_scl(p.GPIO22);

    let mut wdt = TimerGroup::new(p.TIMG0).wdt;
    wdt.set_timeout(MwdtStage::Stage0, Duration::from_millis(1500));
    wdt.enable();
    wdt.feed();
    if sensor::init(&mut bus, &mut delay).is_err() {
        wdt.disable();
        halt("SENSOR check 0x68 3V3 SDA21 SCL22 AD0=GND then EN");
    }
    let mut decoder = Decoder::default();
    let mut gesture = Gesture::default();
    let idle = Instant::now();
    let mut print_at = 0;
    loop {
        wdt.feed();
        let ms = idle.elapsed().as_millis();
        let ground = pin.is_low();
        if gesture.update(ms, ground) {
            break;
        }
        if ms >= print_at {
            print_at = ms + 1000;
            match sensor::read(&mut bus, &mut decoder, true) {
                Ok(s) => {
                    let mg = (u64::from(s.norm2()) * 1_000_000).isqrt() / G as u64;
                    println!(
                        "SKYDROP/1 IDLE mode={} next={id} mg={mg} still={} grounded={ground}",
                        MODE.name(),
                        s.still()
                    );
                }
                Err(e) => println!("SKYDROP/1 IDLE mode={} sensor={e:?}", MODE.name()),
            }
        }
        delay.delay_millis(5);
    }

    let settings = Settings::default();
    let mut control = Controller::new(MODE, settings).unwrap_or_else(|| halt("BAD_SETTINGS"));
    let mut log = vacant.start(MODE, settings).unwrap_or_else(|_| {
        wdt.disable();
        halt("FLASH_START")
    });
    println!("SKYDROP/1 RECORD id={id} keep still");
    delay.delay_millis(10);
    let origin = Instant::now();
    let elapsed = || origin.elapsed().as_micros() as u32;
    let mut next = 0;
    let mut count = 0u32;
    let mut flash_ok = true;
    while next < RUN_US {
        wdt.feed();
        while elapsed() < next {
            core::hint::spin_loop();
        }
        // Re-check the live range, power, interrupt mode and identity.
        // Always take the measurement timestamp *after* the bus transaction.
        let input = sensor::read(&mut bus, &mut decoder, count.is_multiple_of(25));
        let at = elapsed();
        let frame = control.step(at, input, pin.is_low(), |cmd| {
            // Last pin check, immediately before a nonzero command.
            if cmd != Output::Off && pin.is_low() {
                return None;
            }
            set_output(cmd).then(elapsed)
        });
        if log.push(frame).is_err() {
            flash_ok = false;
            // No further detections. Don't truncate a pulse train that has
            // already started just because the log write failed.
            #[cfg(feature = "servo")]
            while control.release_active(elapsed(), pin.is_low()) {
                wdt.feed();
                delay.delay_millis(1);
            }
            break;
        }
        count += 1;
        next += PERIOD_US;
        // Do not take several back-to-back readings after a delay.
        let now = elapsed();
        if now > next {
            next = now + PERIOD_US;
        }
    }
    #[cfg(feature = "servo")]
    if !set_output(Output::Off) {
        esp_hal::system::software_reset()
    }
    wdt.feed();
    let summary = control.summary();
    let saved = flash_ok && log.finish(summary).is_ok();
    wdt.disable();
    if !saved {
        halt("INCOMPLETE flash write failed; export before reuse")
    }
    loop {
        println!(
            "SKYDROP/1 SAVED id={id} samples={count} outcome={:?} reset for next run",
            summary.outcome
        );
        delay.delay_millis(1000);
    }
}

#[panic_handler]
fn panic(_info: &core::panic::PanicInfo<'_>) -> ! {
    // Reset the PWM peripheral and return to the boot interlock.
    esp_hal::system::software_reset()
}
