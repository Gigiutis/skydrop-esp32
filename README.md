# SkyDrop ESP32

Rust firmware for the physics expo drop model. It records six seconds of three-axis acceleration at a nominal 100 Hz. The optional servo mode commands the release about 0.5 seconds into the recording. The CSV includes measured sample timestamps and the release-command timestamp, which may precede actual latch movement.

## Wiring

| Part | ESP32-32D |
| --- | --- |
| GY-521 SDA | GPIO21 |
| GY-521 SCL | GPIO22 |
| GY-521 VCC / GND | 3V3 / GND |
| GY-521 AD0 | GND (address 0x68) |
| Arm jumper | GPIO27 to GND, then remove |
| SG90 signal (optional) | GPIO18 |
| SG90 power (optional) | Separate regulated 5 V supply with ground shared with ESP32 |

## Build and run

Install the Xtensa Rust toolchain with [espup](https://github.com/esp-rs/espup) and install [espflash](https://github.com/esp-rs/espflash). Load the environment printed by espup, then run:

```sh
cargo +esp build --release
cargo +esp run --release
```

For servo control, add `--features servo-release` to either command. Bench-test the pulse endpoints with the latch disconnected before using them. Logger-only mode is the default. Briefly ground GPIO27 then remove the jumper to start a three-second countdown. In logger-only mode, release the model manually during the recording window.

The ESP32 retains one recording in RAM until power loss or reset. Capture a complete block between `# BEGIN` and `# END` at 115200 baud, keeping the board powered and avoiding a serial adapter or terminal that resets it on connect. If using an independently powered ESP32 for a drop, use a 3.3 V USB-UART adapter with RX and GND only for readout. Avoid simultaneously feeding the board from USB power and the battery converter. Re-arm by resetting the ESP32 after saving the data.

Divide the raw axes by 2048 for acceleration in g. Blank values mark failed reads. Values at the sensor limits may be clipped.
