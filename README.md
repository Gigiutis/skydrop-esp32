# SkyDrop for the classic ESP32

A Rust flight recorder and optional one-shot parachute latch for a **lightweight school model**. Use a positional SG90 only after an unloaded check and a successful stationary latch test. A servo command cannot tell you whether a canopy opened. Keep an independent passive recovery option. Never use this for a person, animal or valuable load.

**Verification status** — Host tests, Xtensa builds and QEMU exercise software. Your exact Type-C board, GY-521, power circuit, servo, latch, timing and descent have to be tested on the bench and under teacher supervision.

## Start with the logger

1. Use the complete Windows kit. Extract it to a writable folder. Read the field guide and wiring sheet. Open `SkyDrop.exe` on Windows x64. The program works offline. A USB driver may be needed for your specific board.
2. Disconnect the converter, battery and servo. Leave GPIO27 open. With the board off, wire the sensor below. Connect only a USB data cable. Choose **1** to install the logger. Use **2** and press EN to check for about 1,000 mg and `still=true`.
3. Test on the table. Leave GPIO27 open for at least 5 seconds after power-up. Connect it to GND for 2 seconds, then remove the connection. Hold absolutely still for 4 seconds. Leave power on for at least **30 seconds from removal**. The device needs a fresh gesture after each reset.
4. Disconnect and reconnect USB to test persistence. Choose **3**. Open the newest `Exports/Batch-.../Summary.csv` and `Run-001.csv`. A partial run is explicitly marked. Keep `SkyDrop-backup.bin` with the CSVs. Drop a backup onto the EXE to decode it again.
5. Check passive recovery first. For servo work use **4** on a restrained bench model with the horn unloaded, then with the latch. Use **5** only with a proven direction, stable supply and teacher approval. Follow the field guide before attaching a servo. Never fly with a cable.

Changing between these SkyDrop images leaves the log area alone. Installing replaces the board program and partition table. Use a dedicated, unencrypted board. Only **6** can clear the log area, after a fresh verified backup and an explicit `CLEAR ALL`. Run numbers restart at 001 after clearing. Use the batch name as well as the run number in your notes.

## Wiring by label

| ESP32 | Connect to |
|---|---|
| 3V3 | GY-521 VCC |
| GND | GY-521 GND and AD0, common return |
| GPIO21 / GPIO22 | GY-521 SDA / SCL respectively |
| GPIO27 | Removable jumper to GND, normally open |
| GPIO18 | Optional positional servo signal |
| Verified 5 V input | Regulated board branch in battery mode only |

Keep servo power on a separate branch from the adjusted converter output with a common ground. Do not power it from the ESP32. Never power the board from USB and the converter at once. The proposed three alkaline AAA cells and MT3608 have **not** been load-tested. A board sold as 32D Type-C can differ from the reference kit. Read the actual pin labels and check voltage and polarity with a meter. Use passive trials with video if power, electronics or recovery are unreliable.

## What it records

The MPU-6050 runs at 200 Hz. SkyDrop checks new data at a nominal 100 Hz for 24 seconds. Each row includes a measured relative timestamp, acceleration and rotation axes, vector magnitude, quality flags and events. Use video for release, first contact and physical opening. Measure height and landing error separately.

The default detector needs a stationary preflight check followed by at least seven fresh measurements below 0.35 g spanning at least 60 ms. It operates only during seconds 3–13. In logger mode it marks detection without PWM. In automatic mode grounding GPIO27 cancels the run's release permission. Reboot always returns to the startup interlock. Timers can inhibit release and end recording. Time alone never commands a release.

Up to 48 fixed 64 KiB slots occupy the partition from 0x100000 to 0x3FFFFF. No SD card, radio, external LED or second adapter is required. The image is merged for **offset 0x000000** on a classic ESP32 with a 40 MHz crystal and a recognized 4, 8 or 16 MiB flash device. Only the first 4 MiB are used. Do not erase the whole chip, write a padded full-chip file or use a different partition layout.

## Source and development

- `src/` contains the no-std detector, MPU burst decoder and journal shared with the host.
- `board/` contains the embedded Rust application, pin drivers, partition map and a separate simulator-only example.
- `desk/` contains the offline Rust installer, live diagnostics and CSV decoder.
- `tests/` and `tools/` contain deterministic traces, fault injection, image validation and emulator checks.
- `vendor/xtensa-lx-rt/` includes the documented upstream startup fix for older ESP32 revisions.

Use stable Rust 1.100.1 for `cargo test --locked` and `cargo build --locked --release -p skydrop-desk`. For firmware use espup 0.19.0, Xtensa Rust 1.100.0.0, espflash 4.7.0 and Python 3.10+ for the build scripts only. Install with `espup install --targets esp32 --toolchain-version 1.100.0.0 --crosstool-toolchain-version 16.1.0_20260609`, load its environment and run `python tools/build.py --qemu`. With Espressif QEMU on PATH, run `python tools/qemu_test.py`. Never flash `qemu-check.bin`. Only use the five files in `build/firmware` with their matching manifest. See the [CI workflow](.github/workflows/build.yml) for exact build commands.
