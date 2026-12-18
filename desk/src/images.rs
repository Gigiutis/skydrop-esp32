use crate::Result;
use sha2::{Digest, Sha256};
use skydrop::{
    flight::Mode,
    journal::{BASE, TABLE, layout_ok},
};
use std::{fs, path::Path};

fn validate(b: &[u8], mode: Mode) -> Result<()> {
    // The bootloader lives at 0x1000 inside a merged image written at zero.
    // Never permit erase rounding at the end to enter the log partition.
    if b.len() < 0x10120
        || b.len().next_multiple_of(4096) > BASE as usize
        || !b.len().is_multiple_of(4)
        || !layout_ok(&b[TABLE as usize..TABLE as usize + 4096])
    {
        return Err("Wrong firmware size or partition table".into());
    }
    for offset in [0x1000, 0x10000] {
        if b[offset] != 0xe9
            || b[offset + 2..offset + 4] != [2, 0x20]
            || b[offset + 12..offset + 14] != [0, 0]
            || b[offset + 23] != 1
        {
            return Err("Expected a classic ESP32 DIO 4 MB image".into());
        }
    }
    let name = b[0x10050..0x10070]
        .split(|v| *v == 0)
        .next()
        .unwrap_or_default();
    if name != mode.project().as_bytes() {
        return Err(
            "Firmware name and selected mode disagree. Extract the complete kit again.".into(),
        );
    }
    Ok(())
}

pub fn load(folder: &Path, mode: Mode) -> Result<Vec<u8>> {
    let name = format!("{}.bin", mode.name());
    let b = fs::read(folder.join(&name))?;
    validate(&b, mode)?;
    let manifest = fs::read_to_string(folder.join("SHA256SUMS.txt"))?;
    let wanted = format!("{:x}  {name}", Sha256::digest(&b));
    if !manifest.lines().any(|s| s == wanted) {
        return Err("Image checksum mismatch. Extract a clean copy.".into());
    }
    Ok(b)
}

#[cfg(test)]
mod tests {
    use super::*;
    use skydrop::journal::LAYOUT;
    #[test]
    fn wrong_chip_mode_or_overlapping_image_rejected() {
        let mut b = vec![255; 0x11000];
        for offset in [0x1000, 0x10000] {
            b[offset] = 0xe9;
            b[offset + 2] = 2;
            b[offset + 3] = 0x20;
            b[offset + 12..offset + 14].fill(0);
            b[offset + 23] = 1;
        }
        b[0x8000..0x8060].copy_from_slice(&LAYOUT);
        b[0x10050..0x1005f].copy_from_slice(b"skydrop-logger\0");
        assert!(validate(&b, Mode::Logger).is_ok());
        assert!(validate(&b, Mode::AutoMinus).is_err());
        b[0x1000c] = 9;
        assert!(validate(&b, Mode::Logger).is_err());
        b[0x1000c] = 0;
        b.resize(BASE as usize + 4, 255);
        assert!(validate(&b, Mode::Logger).is_err());
    }
}
