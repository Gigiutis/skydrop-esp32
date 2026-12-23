# SkyDrop for the classic ESP32

A Rust data logger for **teacher-supervised, passive parachute trials with a lightweight school model only**. Use an open passive parachute that works even with all electronics off. Keep the servo disconnected for these trials. Never use SkyDrop for a person, animal or valuable load. Use video alone if the electronics are uncertain.

**[Download the complete Windows x64 kit](https://github.com/Gigiutis/skydrop-esp32/releases/download/v1.0.0/SkyDrop-v1.0.0-Windows-x64.zip)** · [Field guide and printable trial log](docs/SkyDrop-Field-Guide.pdf) · [Wiring sheet](docs/SkyDrop-Wiring.pdf) · [Release files and checksums](https://github.com/Gigiutis/skydrop-esp32/releases/tag/v1.0.0)

Use the Windows kit for the executable, merged images, offline example and source. The source-only archives are for development. Extract the **whole** kit to a writable folder. Open `SkyDrop.exe`, choose **7** and check for five OK lines. Use **0** to exit. No board is needed to try the simulated data. Drag `Example/Synthetic-backup.bin` onto `SkyDrop.exe` and compare the new export with `Example/CSV`. Keep these simulated rows separate from experimental results.

**Verification limits** — Rust tests, cross-builds, emulator checks and Windows menu tests cover software. The physical board, GY-521, USB bridge, power circuit, latch, timing and descent remain unverified. A recorded event cannot confirm physical release or canopy opening. The Windows executable is unsigned. Follow school software policy and use the correct USB bridge driver for your board.

## Start with the logger

1. Read the field guide and wiring sheet. Use a dedicated, unencrypted classic ESP32. Installation replaces its program and partition table.
2. Disconnect the converter, battery and servo. Leave GPIO27 open. With the board off, wire the sensor below. Connect only a USB data cable. Choose **1** to install the logger. Use **2** and press EN to check for about 1,000 mg and `still=true`.
3. Test on the table. Leave GPIO27 open for at least 5 seconds after power-up. Connect it to GND for 2 seconds, then remove the connection. Hold absolutely still for 4 seconds. Leave power on for at least **30 seconds from removal**. The device needs a fresh gesture after each reset.
4. Disconnect and reconnect USB to test persistence. Choose **3**. Open the newest `Exports/Batch-.../Summary.csv` and `Run-001.csv`. A partial run is explicitly marked. Keep `SkyDrop-backup.bin` with the CSVs. Drop a backup onto the EXE to decode it again.
5. Use **LOGGER** or video alone for passive trials. Never drop a model with a cable attached. Options **4** (BENCH) and **5** (AUTO) preserve the existing optional positional SG90 images. Keep any servo checks on a restrained bench with a teacher, starting unloaded. Never rely on powered recovery.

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

The firmware requests a 200 Hz MPU-6050 sample rate. SkyDrop checks new data at a nominal 100 Hz for 24 seconds. Each row includes a measured relative timestamp, acceleration and rotation axes, vector magnitude, quality flags and events. Use video for release, first contact and physical opening. Record the measured height and every trial on page 4 of the field guide.

The default detector needs a stationary preflight check followed by at least seven fresh measurements below 0.35 g spanning at least 60 ms. It operates only during seconds 3–13. In logger mode it marks detection without PWM. In automatic mode grounding GPIO27 cancels the run's release permission. Reboot always returns to the startup interlock. Timers can inhibit release and end recording. Time alone never commands a release.

Up to 48 fixed 64 KiB slots occupy the partition from 0x100000 to 0x3FFFFF. No SD card, radio, external LED or second adapter is required. The image is merged for **offset 0x000000** on a classic ESP32 with a 40 MHz crystal and a recognized 4, 8 or 16 MiB flash device. Only the first 4 MiB are used. Do not erase the whole chip, write a padded full-chip file or use a different partition layout.

## Source and development

- `src/` contains the no-std detector, MPU burst decoder and journal shared with the host.
- `board/` contains the embedded Rust application, pin drivers, partition map and a separate simulator-only example.
- `desk/` contains the offline Rust installer, live diagnostics and CSV decoder.
- `tests/` and `tools/` contain deterministic traces, fault injection, image validation and emulator checks.
- `vendor/xtensa-lx-rt/` includes the documented upstream startup fix for older ESP32 revisions.

Use stable Rust 1.100.1 for `cargo test --locked` and `cargo build --locked --release -p skydrop-desk`. For firmware use espup 0.19.0, Xtensa Rust 1.100.0.0, espflash 4.7.0 and Python 3.10+ for the build scripts only. Install with `espup install --targets esp32 --toolchain-version 1.100.0.0 --crosstool-toolchain-version 16.1.0_20260609`, load its environment and run `python tools/build.py --qemu`. With Espressif QEMU on PATH, run `python tools/qemu_test.py`. Never flash `qemu-check.bin`. Only use the five files in `build/firmware` with their matching manifest. See the [CI workflow](.github/workflows/build.yml) for exact build commands.

## Reproducing and checking the release

The Linux job runs `python3 tools/qemu_test.py --example` and `python3 tools/serial_test.py`. It uses only private QEMU flash files. The physical images should stop when no MPU is attached. A separate simulation produces two complete runs and an intentionally interrupted run. Its binary never belongs in the Windows kit.

The Windows packaging job downloads all inputs from the **same CI run**. It places the renamed Windows executable at `kit/SkyDrop.exe`, checked images under `kit/firmware`, synthetic data under `kit/Example` and dependency notices at `kit/THIRD-PARTY.txt`. From a matching Git checkout, `python tools/package_release.py pack kit dist` creates a kit ZIP, a separate exact source snapshot, two PDFs and a checksum manifest. On Windows it extracts the ZIP and exercises the executable, including opening a simulated backup twice.

To check downloaded assets against the tagged Git checkout, place those five release assets in an empty directory and run `python tools/package_release.py verify DIRECTORY`. This checks the archives, every tracked file, both manifests, the ESP32 images and sample CSVs without launching the executable. Rebuilding requires the separate development toolchains, dependency downloads and Git. The ready-to-use kit works offline after any board-specific driver is installed.

The print masters are included. To regenerate them, install ReportLab 4.4.10 and run `python docs/render.py FONT_DIRECTORY` using the two Inter TTF files named in the script. Font terms are in [Inter-OFL.txt](docs/Inter-OFL.txt).

## Reference documents

Check your exact board schematic first. The [Espressif DevKitC V4 guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html#power-supply-options) describes single-source power for the reference board. The [InvenSense MPU-6050 product specification](https://cdn.sparkfun.com/assets/a/4/6/8/e/MPU_6050.pdf) describes sensor ranges and the address pin. Breakout boards and Type-C clones can differ. Use the signal names on the [wiring sheet](docs/SkyDrop-Wiring.pdf) and confirm the exact hardware with a teacher.
