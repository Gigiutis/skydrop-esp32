//! Model only the registers and transfer boundaries that the program uses.
//! These bytes are synthetic and cannot establish timing or electrical quality.
use embedded_hal::{
    delay::DelayNs,
    i2c::{ErrorKind, ErrorType, I2c, Operation},
};
use skydrop::{
    imu::{Decoder, Fault, Sample},
    sensor,
};

struct Chip {
    reg: [u8; 128],
    transactions: usize,
    fail_at: Option<usize>,
    reads: Vec<(usize, usize)>,
    writes: Vec<Vec<u8>>,
}
impl Default for Chip {
    fn default() -> Self {
        let mut reg = [0; 128];
        reg[0x75] = 0x68;
        reg[0x6b] = 0x40;
        Self {
            reg,
            transactions: 0,
            fail_at: None,
            reads: vec![],
            writes: vec![],
        }
    }
}
impl ErrorType for Chip {
    type Error = ErrorKind;
}
impl I2c for Chip {
    fn transaction(&mut self, address: u8, ops: &mut [Operation<'_>]) -> Result<(), Self::Error> {
        assert_eq!(address, 0x68);
        self.transactions += 1;
        if self.fail_at == Some(self.transactions) {
            return Err(ErrorKind::Bus);
        }
        match ops {
            [Operation::Write(packet)] => {
                self.writes.push(packet.to_vec());
                let start = packet[0] as usize;
                self.reg[start..start + packet.len() - 1].copy_from_slice(&packet[1..]);
            }
            [Operation::Write(reg), Operation::Read(out)] => {
                assert_eq!(reg.len(), 1);
                let start = reg[0] as usize;
                self.reads.push((start, out.len()));
                out.copy_from_slice(&self.reg[start..start + out.len()]);
                if start == 0x3a {
                    self.reg[start] = 0;
                }
            }
            _ => panic!("unexpected transaction shape"),
        }
        Ok(())
    }
}

#[derive(Default)]
struct Wait(Vec<u32>);
impl DelayNs for Wait {
    fn delay_ns(&mut self, _: u32) {
        panic!("unexpected sub-millisecond wait");
    }
    fn delay_ms(&mut self, ms: u32) {
        self.0.push(ms);
    }
}

#[test]
fn reset_then_wake_configure_readback_and_coherent_burst() {
    let mut chip = Chip::default();
    let mut wait = Wait::default();
    sensor::init(&mut chip, &mut wait).unwrap();
    assert_eq!(wait.0, [150, 150, 100, 100]);
    assert_eq!(
        chip.writes,
        [
            vec![0x6b, 0x80],
            vec![0x6b, 1, 0],
            vec![0x19, 4, 3, 24, 24],
            vec![0x37, 0, 1]
        ]
    );
    assert_eq!(
        chip.reads,
        [(0x75, 1), (0x75, 1), (0x6b, 2), (0x19, 4), (0x37, 2)]
    );
    let mut d = Decoder::default();
    chip.reg[0x3a..=0x48].copy_from_slice(&[1, 8, 0, 0, 0, 0, 0, 55, 0, 0, 164, 0, 0, 255, 255]);
    assert_eq!(
        sensor::read(&mut chip, &mut d, true),
        Ok(Sample {
            a: [2048, 0, 0],
            w: [164, 0, -1]
        })
    );
    assert_eq!(chip.reads.last(), Some(&(0x3a, 15)));
    assert_eq!(sensor::read(&mut chip, &mut d, false), Err(Fault::Stale));
    chip.reg[0x3a] = 1;
    assert_eq!(sensor::read(&mut chip, &mut d, false), Err(Fault::Stale));
    chip.reg[0x3a] = 1;
    chip.reg[0x3c] = 17;
    assert_eq!(sensor::read(&mut chip, &mut d, false).unwrap().a[0], 2065);
}

#[test]
fn wrong_device_is_rejected_without_writes_and_configuration_drift_inhibits() {
    let mut other = Chip::default();
    other.reg[0x75] = 0x70;
    assert_eq!(
        sensor::init(&mut other, &mut Wait::default()),
        Err(Fault::Config)
    );
    assert!(other.writes.is_empty());
    for addr in [0x75, 0x6b, 0x6c, 0x19, 0x1a, 0x1b, 0x1c, 0x37, 0x38] {
        let mut chip = Chip::default();
        sensor::init(&mut chip, &mut Wait::default()).unwrap();
        chip.reg[addr] ^= 1;
        assert_eq!(
            sensor::read(&mut chip, &mut Decoder::default(), true),
            Err(Fault::Config)
        );
        assert!(!chip.reads.contains(&(0x3a, 15)));
    }
}

#[test]
fn failing_any_initial_or_sampling_transaction_never_returns_an_old_sample() {
    for n in 1..=14 {
        let mut chip = Chip {
            fail_at: Some(n),
            ..Chip::default()
        };
        let result = sensor::init(&mut chip, &mut Wait::default());
        if n <= 9 {
            assert_eq!(result, Err(Fault::Bus));
        } else {
            result.unwrap();
            assert_eq!(
                sensor::read(&mut chip, &mut Decoder::default(), true),
                Err(Fault::Bus)
            );
        }
        assert_eq!(chip.transactions, n);
    }
}
