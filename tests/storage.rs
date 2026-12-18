use skydrop::{flight::*, imu::*, journal::*};

struct Nor {
    bytes: Vec<u8>,
    left: usize,
    poison: bool,
    failed_read: bool,
}
impl Default for Nor {
    fn default() -> Self {
        let mut bytes = vec![0xff; END as usize];
        bytes[TABLE as usize..TABLE as usize + 96].copy_from_slice(&LAYOUT);
        Self {
            bytes,
            left: usize::MAX,
            poison: false,
            failed_read: false,
        }
    }
}
impl Flash for Nor {
    fn read(&mut self, addr: u32, to: &mut [u8]) -> Result<(), Error> {
        if self.failed_read {
            return Err(Error::Io);
        }
        to.copy_from_slice(&self.bytes[addr as usize..][..to.len()]);
        Ok(())
    }
    fn program(&mut self, addr: u32, page: &[u8; PAGE]) -> Result<(), Error> {
        assert_eq!(addr % PAGE as u32, 0);
        assert!((BASE..END).contains(&addr));
        for (i, &x) in page.iter().enumerate() {
            if self.left == 0 {
                return Err(Error::Io);
            }
            self.left -= 1;
            let b = &mut self.bytes[addr as usize + i];
            assert_eq!(*b, 255, "overwriting NOR");
            *b = x;
        }
        if self.poison {
            self.bytes[addr as usize + 4] ^= 8;
        }
        Ok(())
    }
}
fn record(flash: &mut Nor, n: usize) -> Result<(), Error> {
    let mut w = open(flash, END)?.start(Mode::Logger, Settings::default())?;
    for i in 0..n {
        w.push(Frame {
            time_us: i as u32 * PERIOD_US,
            sample: Some(Sample {
                a: [G, -25, 17],
                w: [712, 23, -30],
            }),
            flags: flag::REST,
            output_us: None,
        })?;
    }
    w.finish(Summary {
        outcome: Outcome::NotStill,
        ..Summary::default()
    })
}
fn inspect(f: &Nor, id: u8) -> Report {
    let offset = BASE as usize + (id as usize - 1) * SLOT;
    decode(id, &f.bytes[offset..offset + SLOT], |_, _| {}).unwrap()
}

#[test]
fn crc_reference_and_jedec_whitelist() {
    assert_eq!(crc32(b"123456789"), 0xcbf43926);
    for id in [
        0, 0x1540ef, 0xffffff, 0x123415, 0x123419, 0x004016, 0xff4016,
    ] {
        assert_eq!(physical_size(id), None);
    }
    assert_eq!(physical_size(0xef4016), Some(END));
    assert_eq!(physical_size(0xc84017), Some(2 * END));
    assert_eq!(physical_size(0x204018), Some(4 * END));
}

#[test]
fn bad_layout_capacity_and_read_errors_prevent_writes() {
    let mut f = Nor::default();
    assert!(matches!(open(&mut f, END - 1), Err(Error::Size)));
    for i in [0, 14, 40, 63, 65, 80, 93, 123, 3000] {
        f.bytes[TABLE as usize + i] ^= 1;
        assert!(matches!(open(&mut f, END), Err(Error::Layout)));
        f.bytes[TABLE as usize + i] ^= 1;
    }
    f.failed_read = true;
    assert!(matches!(open(&mut f, END), Err(Error::Io)));
    assert!(blank(&f.bytes[BASE as usize..]));
}

#[test]
fn repeated_reboots_fill_all_slots_and_never_wrap() {
    let mut f = Nor::default();
    let before = f.bytes[..BASE as usize].to_vec();
    for id in 1..=SLOTS {
        record(&mut f, 2400).unwrap();
        let r = inspect(&f, id);
        assert_eq!(r.status, Status::Saved);
        assert_eq!(r.samples, 2400);
        assert_eq!(r.id, id);
        assert_eq!(r.mode, Some(Mode::Logger));
    }
    let full = f.bytes.clone();
    assert_eq!(record(&mut f, 200), Err(Error::Full));
    assert_eq!(full, f.bytes);
    assert_eq!(before, f.bytes[..BASE as usize]);
}

#[test]
fn nonblank_data_even_without_a_header_is_never_allocated() {
    let mut f = Nor::default();
    f.bytes[BASE as usize + 3 * SLOT + 10_234] = 0;
    assert_eq!(open(&mut f, END).unwrap().id(), 5);
    f.bytes[END as usize - 1] = 0;
    assert!(matches!(open(&mut f, END), Err(Error::Full)));
}

#[test]
fn power_cuts_and_torn_commit_preserve_previous_save_and_recover_only_valid_pages() {
    // Place the test near the end for fast repeated high-water scans.
    let mut f = Nor::default();
    f.bytes[END as usize - 3 * SLOT - 1] = 0;
    record(&mut f, 23).unwrap();
    let old = f.bytes[END as usize - 3 * SLOT..END as usize - 2 * SLOT].to_vec();
    for cut in 0..=PAGE * 5 {
        f.bytes[END as usize - 2 * SLOT..].fill(255);
        f.left = cut;
        let result = record(&mut f, 23);
        assert_eq!(result.is_ok(), cut == PAGE * 5);
        assert_eq!(
            f.bytes[END as usize - 3 * SLOT..END as usize - 2 * SLOT],
            old
        );
        assert_eq!(inspect(&f, SLOTS - 2).status, Status::Saved);
        let report = inspect(&f, SLOTS - 1);
        if cut == PAGE * 5 {
            assert_eq!(report.status, Status::Saved);
        } else {
            assert_ne!(report.status, Status::Saved, "cut {cut}");
        }
        assert!(report.samples <= 23);
        if (2 * PAGE..3 * PAGE).contains(&cut) {
            assert_eq!(report.samples, 10);
        }
        assert_eq!(
            open(&mut f, END).unwrap().id(),
            if cut == 0 { SLOTS - 1 } else { SLOTS }
        );
    }
}

#[test]
fn write_readback_and_crc_catch_silent_corruption() {
    let mut f = Nor {
        poison: true,
        ..Nor::default()
    };
    assert_eq!(record(&mut f, 45), Err(Error::Verify));
    f.poison = false;
    record(&mut f, 45).unwrap();
    f.bytes[BASE as usize + SLOT + PAGE * 2 + 33] ^= 1;
    let damaged = inspect(&f, 2);
    assert_eq!(damaged.status, Status::Damaged);
    assert_eq!(damaged.samples, 35);
    assert_eq!(damaged.bad_pages, 1);
}

#[test]
fn record_bounds_errors_do_not_touch_the_next_slot() {
    let mut f = Nor::default();
    assert_eq!(record(&mut f, MAX_SAMPLES + 1), Err(Error::Limit));
    assert!(blank(&f.bytes[BASE as usize + SLOT..]));
    assert_ne!(inspect(&f, 1).status, Status::Saved);
    for id in [0, SLOTS + 1] {
        assert_eq!(decode(id, &vec![0; SLOT], |_, _| {}), Err(Error::Limit));
    }
    assert_eq!(decode(1, &[0; 123], |_, _| {}), Err(Error::Limit));
}
