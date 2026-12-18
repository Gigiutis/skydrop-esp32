//! Read and program through the original ESP32 serial loader and the
//! espflash RAM stub. Export does not depend on the state of the application.
use crate::{Result, export};
use espflash::{
    connection::{Connection, ResetAfterOperation, ResetBeforeOperation},
    flasher::Flasher,
    target::{Chip, DefaultProgressCallback, XtalFrequency},
};
use md5::{Digest, Md5};
use serialport::{SerialPortInfo, SerialPortType, UsbPortInfo};
use skydrop::journal::{self, BASE, END, LOG_BYTES, SLOT, TABLE};
use std::{
    fs,
    io::{self, Read},
    path::Path,
    time::{Duration, Instant},
};

pub struct Link {
    flasher: Flasher,
    manual: bool,
}

fn checked_size(raw: u32) -> Result<u32> {
    // RDID arrives least-significant byte first in SPI_W0 on classic ESP32.
    let [maker, kind, density, _] = raw.to_le_bytes();
    let id = u32::from_be_bytes([0, maker, kind, density]);
    journal::physical_size(id).ok_or_else(|| {
        format!("Unknown or too small flash (JEDEC {id:06x}). Nothing was written.").into()
    })
}

fn allowed_security(word0: u32, word6: u32) -> bool {
    // Only ordinary, unprovisioned school boards. Never change eFuses.
    word0 & (0x7f << 20) == 0 && word6 & (3 << 4) == 0
}

impl Link {
    pub fn connect(info: SerialPortInfo, manual: bool, baud: u32) -> Result<Self> {
        let port = serialport::new(&info.port_name, 115200)
            .timeout(Duration::from_secs(3))
            .open_native()?;
        let usb = match info.port_type {
            SerialPortType::UsbPort(usb) => usb,
            _ => UsbPortInfo {
                vid: 0,
                pid: 0,
                serial_number: None,
                manufacturer: None,
                product: None,
            },
        };
        let (after, before) = if manual {
            (
                ResetAfterOperation::NoResetNoStub,
                ResetBeforeOperation::NoReset,
            )
        } else {
            (
                ResetAfterOperation::HardReset,
                ResetBeforeOperation::DefaultReset,
            )
        };
        let conn = Connection::new(port, usb, after, before, baud);
        let mut f = Flasher::connect(conn, true, true, false, Some(Chip::Esp32), Some(baud))?;
        if f.chip() != Chip::Esp32 || f.secure_download_mode() {
            return Err("Only a standard classic ESP32 kit is supported.".into());
        }
        let chip = Chip::Esp32;
        let wd0 = chip.read_efuse_raw(f.connection(), 0, 0)?;
        let wd6 = chip.read_efuse_raw(f.connection(), 0, 6)?;
        if !allowed_security(wd0, wd6) {
            return Err("This board has security provisioning. No changes made.".into());
        }
        let dev = f.device_info()?;
        if dev.crystal_frequency != XtalFrequency::_40Mhz {
            return Err("Expected a 40 MHz classic ESP32 crystal.".into());
        }
        // espflash defaults unknown sizes to 4 MiB. Do not rely on that
        // fallback. Its flash_detect leaves the actual RDID in the W0 register.
        f.flash_detect()?.ok_or("Flash did not respond")?;
        let regs = chip.spi_registers();
        if f.connection().read_reg(regs.cmd())? & (1 << 18) != 0 {
            return Err("Flash ID read still busy. No changes made.".into());
        }
        let raw = f.connection().read_reg(regs.w0())?;
        let bytes = checked_size(raw)?;
        if bytes != (1u32 << (20 + dev.flash_size.encode_flash_size()?)) {
            return Err("Flash size readings disagree. Nothing was written.".into());
        }
        let rev = dev
            .revision
            .map(|(a, b)| format!("{a}.{b}"))
            .unwrap_or_else(|| "unknown".into());
        println!(
            "Classic ESP32, revision {rev}, {} MiB detected. Using the first 4 MiB.",
            bytes >> 20
        );
        Ok(Self { flasher: f, manual })
    }

    fn digest(&mut self, addr: u32, len: usize) -> Result<[u8; 16]> {
        Ok(self.flasher.checksum_md5(addr, len as u32)?.to_be_bytes())
    }

    fn layout(&mut self) -> Result<bool> {
        let mut table = [255; 4096];
        table[..96].copy_from_slice(&journal::LAYOUT);
        Ok(self.digest(TABLE, 4096)? == <[u8; 16]>::from(Md5::digest(table)))
    }

    pub fn install(&mut self, binary: &[u8]) -> Result<()> {
        if binary.len().next_multiple_of(4096) > BASE as usize {
            return Err("Image too large".into());
        }
        println!("Writing the bootloader, partition table and app. Leave USB connected.");
        self.flasher
            .write_bin_to_flash(0, binary, &mut DefaultProgressCallback)?;
        println!("Image written and verified. Press EN once with BOOT released.");
        Ok(())
    }

    fn read_logs(&mut self, dir: &Path) -> Result<Vec<u8>> {
        let mut data = vec![255; LOG_BYTES];
        // Avoid spending minutes downloading empty flash. Validate every
        // nonempty chunk twice, by the stub's transfer digest and local readback.
        const STEP: usize = 4 * SLOT;
        let empty: [u8; 16] = Md5::digest(&data[..STEP]).into();
        for (n, chunk) in data.as_chunks_mut::<STEP>().0.iter_mut().enumerate() {
            let addr = BASE + (n * STEP) as u32;
            let digest = self.digest(addr, STEP)?;
            if digest == empty {
                continue;
            }
            println!("  Reading slots {} to {}...", 4 * n + 1, 4 * n + 4);
            let tmp = dir.join(format!("block-{n:02}.part"));
            if tmp.exists() {
                return Err("Refusing to overwrite an existing download".into());
            }
            self.flasher
                .read_flash(addr, STEP as u32, 4096, 4, tmp.clone())?;
            let b = fs::read(&tmp)?;
            if b.len() != STEP || <[u8; 16]>::from(Md5::digest(&b)) != digest {
                return Err("USB data did not verify. Reconnect and try the slow option.".into());
            }
            chunk.copy_from_slice(&b);
            fs::remove_file(tmp)?;
        }
        Ok(data)
    }

    pub fn backup(&mut self, dir: &Path, allow_clear: bool) -> Result<()> {
        let layout = self.layout()?;
        if !layout {
            println!("Warning: partition table differs. Recovery only. Erasing is disabled.");
            if allow_clear {
                return Err("Install a checked SkyDrop image before clearing.".into());
            }
        }
        println!("Reading saved runs. Keep USB connected.");
        let data = self.read_logs(dir)?;
        let reports = export::export(dir, &data)?;
        if allow_clear && !reports.is_empty() {
            println!(
                "This will permanently clear ALL on-board runs, including partial or unknown data."
            );
            println!("A full verified raw backup and the CSV files are in the folder above.");
            if crate::ask("Type CLEAR ALL to erase the log area only, or Enter to keep it: ")?
                == "CLEAR ALL"
            {
                if !self.layout()?
                    || fs::read(dir.join(export::RAW))? != data
                    || self.digest(BASE, LOG_BYTES)? != <[u8; 16]>::from(Md5::digest(&data))
                {
                    return Err("Backup, layout, or board contents changed. No erase.".into());
                }
                println!("Erasing the log area only. Do not unplug.");
                for addr in (BASE..END).step_by(SLOT) {
                    self.flasher.erase_region(addr, SLOT as u32)?;
                }
                if self.digest(BASE, LOG_BYTES)?
                    != <[u8; 16]>::from(Md5::digest(vec![255; LOG_BYTES]))
                {
                    return Err("Erase incomplete. Keep the backup and retry.".into());
                }
                println!("Checked empty. The next run is 001.");
            } else {
                println!("All runs kept.")
            }
        }
        if !self.manual {
            self.flasher.connection().reset_after(true, Chip::Esp32)?;
        }
        println!("Press EN before using the board again.");
        Ok(())
    }
}

pub fn status(port: &str) -> Result<()> {
    let mut serial = serialport::new(port, 115200)
        .timeout(Duration::from_millis(250))
        .open()?;
    serial.write_data_terminal_ready(false)?;
    serial.write_request_to_send(false)?;
    println!("Press EN once now. Keep the arm jumper out and the sensor still.");
    println!("At rest look for IDLE, still=true and mg close to 1000.");
    let start = Instant::now();
    let mut count = 0;
    let mut buf = [0; 256];
    let mut line = Vec::new();
    while start.elapsed() < Duration::from_secs(18) && count < 6 {
        match serial.read(&mut buf) {
            Ok(n) => {
                for &c in &buf[..n] {
                    if c == b'\n' {
                        let text = String::from_utf8_lossy(&line);
                        if let Some(i) = text.find("SKYDROP/1") {
                            println!("{}", &text[i..]);
                            if text.contains(" IDLE ")
                                || text.contains(" STOP ")
                                || text.contains(" SAVED ")
                            {
                                count += 1;
                            }
                        }
                        line.clear();
                    } else if c.is_ascii_graphic() || c == b' ' {
                        if line.len() > 512 {
                            line.clear();
                        }
                        line.push(c);
                    }
                }
            }
            Err(e) if e.kind() == io::ErrorKind::TimedOut => {}
            Err(e) => return Err(e.into()),
        }
    }
    if count == 0 {
        return Err("No SkyDrop status. Check COM, cable and BOOT, then try EN.".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn unknown_or_small_flash_has_no_default() {
        assert_eq!(checked_size(0x1640ef).unwrap(), 4 << 20);
        assert_eq!(checked_size(0x1740c8).unwrap(), 8 << 20);
        for raw in [0, 0xffffff, 0x1540ef, 0x8040ef, 0xff40c8] {
            assert!(checked_size(raw).is_err());
        }
    }
    #[test]
    fn secured_devices_are_blocked() {
        assert!(allowed_security(0, 0));
        for b in 20..=26 {
            assert!(!allowed_security(1 << b, 0));
        }
        for b in 4..=5 {
            assert!(!allowed_security(0, 1 << b));
        }
    }
}
