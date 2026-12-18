//! MPU-6050 conversions and freshness checks used by both targets.
//! A single I2C burst starts at INT_STATUS and ends at GYRO_ZOUT_L.

pub const ADDRESS: u8 = 0x68;
pub const G: i16 = 2048; // +/-16 g
pub const DPS_SCALE: f64 = 16.4; // +/-2000 degrees/s
pub const CONFIG: [u8; 4] = [4, 3, 0x18, 0x18]; // 1 kHz / 5, DLPF=3, FS=3, AFS=3

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Fault {
    Bus,
    Stale,
    Invalid,
    Config,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Sample {
    pub a: [i16; 3],
    pub w: [i16; 3],
}

pub type Reading = Result<Sample, Fault>;

impl Sample {
    /// All three -32768 inputs fit in u32 when squared individually in i32.
    pub fn norm2(self) -> u32 {
        self.a.iter().map(|&x| i32::from(x).pow(2) as u32).sum()
    }

    pub fn under(self, mg: u16) -> bool {
        u64::from(self.norm2()) * 1_000_000 < (G as u64 * u64::from(mg)).pow(2)
    }

    pub fn still(self) -> bool {
        !self.under(850) && self.under(1150) && self.w.iter().all(|v| v.unsigned_abs() <= 164)
    }

    pub fn same_pose(self, other: Self) -> bool {
        self.a
            .iter()
            .zip(other.a)
            .all(|(&x, y)| x.abs_diff(y) <= 205)
    }

    pub fn clipped(axes: [i16; 3]) -> bool {
        axes.iter().any(|&x| x.unsigned_abs() >= 32760)
    }
}

#[derive(Default)]
pub struct Decoder {
    previous: Option<[u8; 15]>,
}

impl Decoder {
    pub fn decode(&mut self, raw: [u8; 15]) -> Reading {
        if raw[0] & 1 == 0 {
            return Err(Fault::Stale);
        }
        if raw[0] != 1 || raw[1..].iter().all(|v| *v == 0) || raw[1..].iter().all(|v| *v == 255) {
            return Err(Fault::Invalid);
        }
        // A repeated bit-for-bit packet including temperature cannot extend
        // a low-g streak. Noise normally changes at least one least-significant bit.
        if self.previous.replace(raw) == Some(raw) {
            return Err(Fault::Stale);
        }
        let pair = |i: usize| i16::from_be_bytes([raw[i], raw[i + 1]]);
        Ok(Sample {
            a: [pair(1), pair(3), pair(5)],
            w: [pair(9), pair(11), pair(13)],
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn burst_order_signs_temperature_skipped_and_data_ready() {
        let mut d = Decoder::default();
        let mut raw = [
            1, 0x80, 0, 0, 1, 0xff, 0xfe, 0x12, 0x34, 0x7f, 0xff, 0x08, 0, 0xff, 0xff,
        ];
        assert_eq!(
            d.decode(raw),
            Ok(Sample {
                a: [-32768, 1, -2],
                w: [32767, 2048, -1]
            })
        );
        assert_eq!(d.decode(raw), Err(Fault::Stale));
        raw[8] += 1;
        assert!(d.decode(raw).is_ok());
        raw[0] = 0;
        assert_eq!(d.decode(raw), Err(Fault::Stale));
        assert_eq!(d.decode([255; 15]), Err(Fault::Invalid));
        let mut empty = [0; 15];
        empty[0] = 1;
        assert_eq!(d.decode(empty), Err(Fault::Invalid));
    }
    #[test]
    fn saturation_is_not_an_overflow_or_a_fall() {
        let s = Sample {
            a: [i16::MIN; 3],
            w: [0; 3],
        };
        assert_eq!(s.norm2(), 3_221_225_472);
        assert!(!s.under(350));
        assert!(!s.still());
        assert!(Sample::clipped(s.a));
    }
    #[test]
    fn threshold_is_strict_and_in_milli_g() {
        let s = Sample {
            a: [1024, 0, 0],
            w: [0; 3],
        };
        assert!(!s.under(500));
        assert!(s.under(501));
    }
}
