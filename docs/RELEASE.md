## Start with the complete Windows kit

Download **SkyDrop-v1.0.0-Windows-x64.zip**, extract the whole folder and read the field guide. Open **SkyDrop.exe** and choose **7** to check all five firmware files without a board. Drag **Example/Synthetic-backup.bin** onto the app to try an export offline. The example contains only simulated data.

For teacher-supervised passive trials with a lightweight school model, use **LOGGER** or video alone. Keep the servo disconnected and use an independent passive parachute. Never use the system for a person, animal or valuable load.

### Included

- Portable Windows x64 installer, live status and CSV export tool
- Five original firmware variants for classic ESP32, with a verified partition layout and SHA-256 manifest
- Field guide, printable trial log, wiring sheet, synthetic recovery example and the complete project source
- A separate source ZIP, copies of both PDFs and SHA256SUMS.txt for the downloads

### Verification limits

The release checks exercise the Rust tests, merged images, Espressif QEMU, virtual serial install/readback/export/erase, and the Windows menu and file-open path of the extracted ZIP. The simulated example contains 5,300 rows, including 500 recovered from an incomplete run.

**Physical hardware, electrical compatibility, real USB, sensor accuracy, timing, servo movement, canopy opening and drop performance remain unverified.** A command cannot confirm that a parachute opened. Keep any servo checks on a restrained bench. Use a dedicated board, since installation replaces the program and partition table.

The executable is unsigned. Follow school software policy. A compatible USB bridge driver may be needed. Development toolchains and external build dependencies are separate.
