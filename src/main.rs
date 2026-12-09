#![no_std]
#![no_main]

use esp_hal::{
    delay::Delay,
    gpio::{Input, InputConfig, Pull},
    i2c::master::{Config, I2c},
    time::{Duration, Instant},
};
use esp_println::println;

#[cfg(feature = "servo-release")]
use esp_hal::{
    gpio::DriveMode,
    ledc::{Ledc, LowSpeed, channel, channel::ChannelIFace, timer, timer::TimerIFace},
    time::Rate,
};

esp_bootloader_esp_idf::esp_app_desc!();

const IMU: u8 = 0x68;
const SAMPLE_COUNT: usize = 600;
const SAMPLE_INTERVAL: Duration = Duration::from_millis(10);
const PRE_RELEASE_SAMPLES: usize = 50;
static SAMPLES: static_cell::StaticCell<[Sample; SAMPLE_COUNT]> = static_cell::StaticCell::new();

#[derive(Clone, Copy, Default)]
struct Sample {
    time_us: u64,
    acceleration: Option<[i16; 3]>,
}

#[esp_hal::main]
fn main() -> ! {
    let peripherals = esp_hal::init(esp_hal::Config::default());
    let delay = Delay::new();
    let mut bus = I2c::new(peripherals.I2C0, Config::default())
        .expect("I2C configuration")
        .with_sda(peripherals.GPIO21)
        .with_scl(peripherals.GPIO22);
    let arm = Input::new(
        peripherals.GPIO27,
        InputConfig::default().with_pull(Pull::Up),
    );

    let mut identity = [0];
    if bus.write_read(IMU, &[0x75], &mut identity).is_err() || identity[0] != 0x68 {
        fail("MPU6050 missing at 0x68");
    }
    // Wake the sensor, set its filter, and select the ±16 g range.
    bus.write(IMU, &[0x6B, 0x01])
        .unwrap_or_else(|_| fail("MPU6050 wake failed"));
    delay.delay_millis(100);
    bus.write(IMU, &[0x1A, 0x03, 0x00, 0x18])
        .unwrap_or_else(|_| fail("MPU6050 configuration failed"));

    println!("Ready. Briefly connect GPIO27 to GND, then disconnect to arm.");
    while arm.is_low() {
        delay.delay_millis(10);
    }
    while arm.is_high() {
        delay.delay_millis(10);
    }
    while arm.is_low() {
        delay.delay_millis(10);
    }

    #[cfg(feature = "servo-release")]
    let ledc = Ledc::new(peripherals.LEDC);
    #[cfg(feature = "servo-release")]
    let pwm_timer = {
        let mut pwm_timer = ledc.timer::<LowSpeed>(timer::Number::Timer0);
        pwm_timer
            .configure(timer::config::Config {
                duty: timer::config::Duty::Duty12Bit,
                clock_source: timer::LSClockSource::APBClk,
                frequency: Rate::from_hz(50),
            })
            .expect("servo timer");
        pwm_timer
    };

    #[cfg(feature = "servo-release")]
    let release_channel = {
        let mut output = ledc.channel(channel::Number::Channel0, peripherals.GPIO18);
        output
            .configure(channel::config::Config {
                timer: &pwm_timer,
                duty_pct: 6, // 1.2 ms, initial latch position
                drive_mode: DriveMode::PushPull,
            })
            .expect("servo channel");
        output
    };

    println!("Recording starts in 3 seconds.");
    delay.delay_millis(3000);
    let samples = SAMPLES.init_with(|| [Sample::default(); SAMPLE_COUNT]);
    let start = Instant::now();
    let mut next = start;
    let mut cue_us = 0;
    for (index, sample) in samples.iter_mut().enumerate() {
        while Instant::now() < next {
            core::hint::spin_loop();
        }

        if index == PRE_RELEASE_SAMPLES {
            cue_us = start.elapsed().as_micros();
            #[cfg(feature = "servo-release")]
            release_channel.set_duty(9).expect("release pulse"); // 1.8 ms
        }

        let time_us = start.elapsed().as_micros();
        let mut raw = [0; 6];
        let acceleration = bus.write_read(IMU, &[0x3B], &mut raw).ok().map(|()| {
            [
                i16::from_be_bytes([raw[0], raw[1]]),
                i16::from_be_bytes([raw[2], raw[3]]),
                i16::from_be_bytes([raw[4], raw[5]]),
            ]
        });
        *sample = Sample {
            time_us,
            acceleration,
        };
        next = Instant::now().max(next + SAMPLE_INTERVAL);
    }

    #[cfg(feature = "servo-release")]
    release_channel.set_duty(0).expect("stop servo pulses");

    // Repeat the capture so a serial terminal can connect after the drop.
    loop {
        println!(
            "# BEGIN,scale_lsb_per_g=2048,cue_us={cue_us},servo={}",
            cfg!(feature = "servo-release")
        );
        println!("time_us,ax_raw,ay_raw,az_raw");
        for sample in samples.iter() {
            match sample.acceleration {
                Some([x, y, z]) => println!("{},{x},{y},{z}", sample.time_us),
                None => println!("{},,,", sample.time_us),
            }
        }
        println!("# END");
        delay.delay_millis(5000);
    }
}

fn fail(message: &str) -> ! {
    let delay = Delay::new();
    loop {
        println!("{message}");
        delay.delay_millis(1000);
    }
}

#[panic_handler]
fn panic(info: &core::panic::PanicInfo<'_>) -> ! {
    println!("{info}");
    loop {
        core::hint::spin_loop();
    }
}
