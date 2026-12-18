//! Append-only 64 KiB runs. There is no erase operation in the board API.
//! All written pages are confirmed by reading the entire page back.

use crate::{
    flight::{Frame, Mode, Outcome, Settings, Summary, flag},
    imu::Sample,
};
pub const BASE: u32 = 0x10_0000;
pub const END: u32 = 0x40_0000;
pub const TABLE: u32 = 0x8000;
pub const SLOT: usize = 65536;
pub const PAGE: usize = 256;
pub const SLOTS: u8 = ((END - BASE) as usize / SLOT) as u8;
pub const MAX_SAMPLES: usize = 2540;
pub const LOG_BYTES: usize = (END - BASE) as usize;
const VERSION: u8 = 1;
const ABSENT: u32 = u32::MAX;

// Factory + custom SkyDrop partition + ESP-IDF MD5 record. Exact bytes
// are checked against the generated images by tools/check_images.py.
pub const LAYOUT: [u8; 96] = [
    0xAA, 0x50, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x0F, 0x00, 0x66, 0x61, 0x63, 0x74,
    0x6F, 0x72, 0x79, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0xAA, 0x50, 0x40, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x30, 0x00, 0x73, 0x6B, 0x79, 0x64,
    0x72, 0x6F, 0x70, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0xEB, 0xEB, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
    0xA2, 0xE5, 0x48, 0x68, 0xB3, 0xA6, 0xC9, 0x69, 0x63, 0xB8, 0x16, 0x9F, 0xB0, 0xEB, 0xF5, 0x82,
];

pub fn layout_ok(table: &[u8]) -> bool {
    table.len() == 4096 && table.starts_with(&LAYOUT) && blank(&table[96..])
}

pub fn blank(bytes: &[u8]) -> bool {
    bytes.iter().all(|b| *b == 255)
}

/// Input is JEDEC in manufacturer/type/density order, e.g. 0xef4016.
/// A bootloader header alone is not evidence of physical flash size.
pub fn physical_size(id: u32) -> Option<u32> {
    let [_, maker, kind, code] = id.to_be_bytes();
    if matches!(maker, 0 | 255) || matches!(kind, 0 | 255) {
        return None;
    }
    let density = if maker == 0x1f {
        match kind & 31 {
            7 => 22,
            8 => 23,
            9 => 24,
            _ => return None,
        }
    } else {
        code
    };
    (22..=24).contains(&density).then(|| 1u32 << density)
}

pub fn crc32(data: &[u8]) -> u32 {
    let mut crc = !0u32;
    for &b in data {
        crc ^= u32::from(b);
        for _ in 0..8 {
            crc = (crc >> 1) ^ ((crc & 1).wrapping_neg() & 0xedb8_8320);
        }
    }
    !crc
}

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    Size,
    Layout,
    Full,
    Io,
    Verify,
    Limit,
    Invalid,
}

pub trait Flash {
    fn read(&mut self, addr: u32, to: &mut [u8]) -> Result<(), Error>;
    fn program(&mut self, addr: u32, page: &[u8; PAGE]) -> Result<(), Error>;
}

#[repr(align(4))]
struct Aligned<const N: usize>([u8; N]);

pub struct Vacant<'a, F> {
    flash: &'a mut F,
    id: u8,
}

/// Start after the highest non-erased slot, including torn writes, unknown
/// bytes and slots with damaged headers. Never backfill holes.
pub fn open<F: Flash>(flash: &mut F, capacity: u32) -> Result<Vacant<'_, F>, Error> {
    if !matches!(capacity, 0x400000 | 0x800000 | 0x1000000) {
        return Err(Error::Size);
    }
    let mut block = Aligned([0u8; 4096]);
    flash.read(TABLE, &mut block.0)?;
    if !layout_ok(&block.0) {
        return Err(Error::Layout);
    }
    let mut at = END;
    while at > BASE {
        at -= 4096;
        flash.read(at, &mut block.0)?;
        if !blank(&block.0) {
            let last = ((at - BASE) / SLOT as u32) as u8 + 1;
            return if last >= SLOTS {
                Err(Error::Full)
            } else {
                Ok(Vacant {
                    flash,
                    id: last + 1,
                })
            };
        }
    }
    Ok(Vacant { flash, id: 1 })
}

fn get32(a: &[u8], i: usize) -> u32 {
    u32::from_le_bytes([a[i], a[i + 1], a[i + 2], a[i + 3]])
}
fn put32(a: &mut [u8], i: usize, v: u32) {
    a[i..i + 4].copy_from_slice(&v.to_le_bytes())
}
fn get_time(a: &[u8], i: usize) -> Option<u32> {
    let v = get32(a, i);
    (v != ABSENT).then_some(v)
}

impl<'a, F: Flash> Vacant<'a, F> {
    pub fn id(&self) -> u8 {
        self.id
    }

    pub fn start(self, mode: Mode, settings: Settings) -> Result<Writer<'a, F>, Error> {
        if !settings.valid() {
            return Err(Error::Invalid);
        }
        let mut w = Writer {
            slot: self,
            buf: Aligned([255; PAGE]),
            count: 0,
            seq: 0,
            failed: false,
        };
        let b = &mut w.buf.0;
        b[8] = mode as u8;
        b[9] = settings.minimum_samples;
        b[10..12].copy_from_slice(&settings.threshold_mg.to_le_bytes());
        put32(b, 12, settings.duration_us);
        put32(b, 16, crate::flight::PERIOD_US);
        put32(b, 20, crate::flight::RUN_US);
        w.seal(0, 0)?;
        w.seq = 1;
        Ok(w)
    }

    fn write(&mut self, seq: u8, bytes: &[u8; PAGE]) -> Result<(), Error> {
        let addr = BASE + u32::from(self.id - 1) * SLOT as u32 + u32::from(seq) * PAGE as u32;
        if !(BASE..=END - PAGE as u32).contains(&addr) {
            return Err(Error::Limit);
        }
        let mut actual = Aligned([0u8; PAGE]);
        self.flash.read(addr, &mut actual.0)?;
        if !blank(&actual.0) {
            return Err(Error::Verify);
        }
        self.flash.program(addr, bytes)?;
        self.flash.read(addr, &mut actual.0)?;
        if &actual.0 != bytes {
            return Err(Error::Verify);
        }
        Ok(())
    }
}

pub struct Writer<'a, F> {
    slot: Vacant<'a, F>,
    buf: Aligned<PAGE>,
    count: usize,
    seq: u8,
    failed: bool,
}
impl<F: Flash> Writer<'_, F> {
    fn seal(&mut self, seq: u8, n: u8) -> Result<(), Error> {
        if self.failed {
            return Err(Error::Invalid);
        }
        self.failed = true;
        let b = &mut self.buf.0;
        b[0..4].copy_from_slice(b"SKYD");
        b[4..8].copy_from_slice(&[VERSION, self.slot.id, seq, n]);
        let crc = crc32(&b[..248]);
        put32(b, 248, crc);
        b[252..].copy_from_slice(b"DONE");
        self.slot.write(seq, b)?;
        self.buf.0.fill(255);
        self.failed = false;
        Ok(())
    }
    pub fn push(&mut self, f: Frame) -> Result<(), Error> {
        if self.failed || self.count >= MAX_SAMPLES {
            self.failed = true;
            return Err(Error::Limit);
        }
        let off = 8 + (self.count % 10) * 24;
        let b = &mut self.buf.0[off..off + 24];
        put32(b, 0, f.time_us);
        if let Some(sample) = f.sample {
            for (i, x) in sample.a.iter().chain(&sample.w).enumerate() {
                b[4 + 2 * i..6 + 2 * i].copy_from_slice(&x.to_le_bytes());
            }
        }
        put32(b, 16, f.flags);
        put32(b, 20, f.output_us.unwrap_or(ABSENT));
        self.count += 1;
        if self.count.is_multiple_of(10) {
            self.seal(self.seq, 10)?;
            self.seq += 1;
        }
        Ok(())
    }
    pub fn finish(mut self, s: Summary) -> Result<(), Error> {
        if self.failed || self.count == 0 || s.outcome == Outcome::Pending {
            return Err(Error::Invalid);
        }
        let tail = (self.count % 10) as u8;
        if tail != 0 {
            self.seal(self.seq, tail)?;
        }
        let b = &mut self.buf.0;
        put32(b, 8, self.count as u32);
        put32(b, 12, s.armed.unwrap_or(ABSENT));
        put32(b, 16, s.detected.unwrap_or(ABSENT));
        put32(b, 20, s.command.unwrap_or(ABSENT));
        b[24] = s.outcome as u8;
        self.seal(255, 0)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Status {
    Empty,
    Incomplete,
    Damaged,
    Saved,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Report {
    pub id: u8,
    pub mode: Option<Mode>,
    pub settings: Option<Settings>,
    pub status: Status,
    pub summary: Option<Summary>,
    pub samples: usize,
    pub bad_pages: u16,
    pub faults: usize,
    pub clips: usize,
}

fn valid(b: &[u8], id: u8, seq: u8) -> bool {
    &b[..4] == b"SKYD"
        && b[4..7] == [VERSION, id, seq]
        && &b[252..] == b"DONE"
        && get32(b, 248) == crc32(&b[..248])
}

fn frame(b: &[u8]) -> Frame {
    let flags = get32(b, 16);
    let value = |i: usize| i16::from_le_bytes([b[i], b[i + 1]]);
    Frame {
        time_us: get32(b, 0),
        flags,
        output_us: get_time(b, 20),
        sample: (flags & flag::DATA_ERROR == 0).then(|| Sample {
            a: [value(4), value(6), value(8)],
            w: [value(10), value(12), value(14)],
        }),
    }
}

/// Never present a torn page as measurements. Preserve original sample indices
/// on either side of a hole. A good footer alone cannot make a run complete.
pub fn decode(id: u8, slot: &[u8], mut visit: impl FnMut(usize, Frame)) -> Result<Report, Error> {
    if slot.len() != SLOT || !(1..=SLOTS).contains(&id) {
        return Err(Error::Limit);
    }
    let mut r = Report {
        id,
        mode: None,
        settings: None,
        status: Status::Empty,
        summary: None,
        samples: 0,
        bad_pages: 0,
        faults: 0,
        clips: 0,
    };
    if blank(slot) {
        return Ok(r);
    }
    r.status = Status::Incomplete;
    let h = &slot[..PAGE];
    if valid(h, id, 0) && h[7] == 0 {
        r.mode = Mode::ALL.get(h[8] as usize).copied();
        let settings = Settings {
            minimum_samples: h[9],
            threshold_mg: u16::from_le_bytes([h[10], h[11]]),
            duration_us: get32(h, 12),
        };
        if settings.valid() {
            r.settings = Some(settings);
        }
    }
    if r.mode.is_none() || r.settings.is_none() {
        r.bad_pages += 1;
    }
    let mut continuous = true;
    let mut previous = None;
    let mut observed = Summary::default();
    for seq in 1..=254 {
        let b = &slot[seq * PAGE..(seq + 1) * PAGE];
        if blank(b) {
            continue;
        }
        if !valid(b, id, seq as u8) || !(1..=10).contains(&b[7]) {
            r.bad_pages += 1;
            continue;
        }
        if (seq - 1) * 10 != r.samples {
            continuous = false;
        }
        for j in 0..usize::from(b[7]) {
            let f = frame(&b[8 + 24 * j..]);
            if previous.is_some_and(|prev| f.time_us <= prev) {
                continuous = false;
            }
            previous = Some(f.time_us);
            if f.flags & flag::ARM_EVENT != 0 {
                observed.armed = Some(f.time_us);
            }
            if f.flags & flag::DETECTED != 0 {
                observed.detected = Some(f.time_us);
            }
            if f.flags & flag::COMMAND != 0 {
                observed.command = f.output_us;
            }
            if f.flags & (flag::DATA_ERROR | flag::GAP) != 0 {
                r.faults += 1;
            }
            if f.flags & (flag::ACCEL_CLIP | flag::GYRO_CLIP) != 0 {
                r.clips += 1;
            }
            visit((seq - 1) * 10 + j, f);
            r.samples += 1;
        }
    }
    let tail = &slot[255 * PAGE..];
    if valid(tail, id, 255) && tail[7] == 0 {
        if let Some(&outcome) = Outcome::ALL.get(tail[24] as usize) {
            let summary = Summary {
                armed: get_time(tail, 12),
                detected: get_time(tail, 16),
                command: get_time(tail, 20),
                outcome,
            };
            observed.outcome = outcome;
            r.summary = Some(summary);
            if get32(tail, 8) as usize == r.samples
                && r.samples != 0
                && outcome != Outcome::Pending
                && summary == observed
            {
                r.status = Status::Saved;
            } else {
                continuous = false;
            }
        } else {
            r.bad_pages += 1;
        }
    } else if !blank(tail) {
        r.bad_pages += 1;
    }
    if !continuous || r.bad_pages > 0 {
        r.status = Status::Damaged;
    }
    Ok(r)
}
