//! Deterministic single-run flight logic. All times are measured, not sample indices.
use crate::imu::{Fault, Reading, Sample};

pub const PERIOD_US: u32 = 10_000;
pub const RUN_US: u32 = 24_000_000;
pub const CENTER_AT: u32 = 2_000_000;
pub const ARM_AT: u32 = 3_000_000;
pub const DEADLINE: u32 = 13_000_000;
pub const PULSE_TRAIN_US: u32 = 800_000;
pub const MIN_SPACING: u32 = 5_000;
pub const MAX_SPACING: u32 = 15_000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Settings {
    pub threshold_mg: u16,
    pub duration_us: u32,
    pub minimum_samples: u8,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            threshold_mg: 350,
            duration_us: 60_000,
            minimum_samples: 7,
        }
    }
}

impl Settings {
    pub fn valid(self) -> bool {
        (100..=600).contains(&self.threshold_mg)
            && (30_000..=250_000).contains(&self.duration_us)
            && (4..=30).contains(&self.minimum_samples)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Mode {
    Logger = 0,
    AutoPlus = 1,
    AutoMinus = 2,
    BenchPlus = 3,
    BenchMinus = 4,
}
impl Mode {
    pub const ALL: [Self; 5] = [
        Self::Logger,
        Self::AutoPlus,
        Self::AutoMinus,
        Self::BenchPlus,
        Self::BenchMinus,
    ];
    pub const fn name(self) -> &'static str {
        match self {
            Self::Logger => "logger",
            Self::AutoPlus => "auto-plus",
            Self::AutoMinus => "auto-minus",
            Self::BenchPlus => "bench-plus",
            Self::BenchMinus => "bench-minus",
        }
    }
    pub const fn project(self) -> &'static str {
        match self {
            Self::Logger => "skydrop-logger",
            Self::AutoPlus => "skydrop-auto-plus",
            Self::AutoMinus => "skydrop-auto-minus",
            Self::BenchPlus => "skydrop-bench-plus",
            Self::BenchMinus => "skydrop-bench-minus",
        }
    }
    pub fn bench(self) -> bool {
        matches!(self, Self::BenchPlus | Self::BenchMinus)
    }
    pub fn pulse(self) -> Option<u16> {
        match self {
            Self::Logger => None,
            Self::AutoPlus | Self::BenchPlus => Some(1700),
            Self::AutoMinus | Self::BenchMinus => Some(1300),
        }
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
#[repr(u8)]
pub enum Outcome {
    #[default]
    Pending,
    NotStill,
    SensorFault,
    Cancelled,
    ImpactLock,
    NoTrigger,
    DetectedOnly,
    Commanded,
    BenchCommand,
    OutputFault,
}
impl Outcome {
    pub const ALL: [Self; 10] = [
        Self::Pending,
        Self::NotStill,
        Self::SensorFault,
        Self::Cancelled,
        Self::ImpactLock,
        Self::NoTrigger,
        Self::DetectedOnly,
        Self::Commanded,
        Self::BenchCommand,
        Self::OutputFault,
    ];
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Summary {
    pub armed: Option<u32>,
    pub detected: Option<u32>,
    pub command: Option<u32>,
    pub outcome: Outcome,
}

pub mod flag {
    pub const BUS: u32 = 1;
    pub const STALE: u32 = 1 << 1;
    pub const INVALID: u32 = 1 << 2;
    pub const CONFIG: u32 = 1 << 3;
    pub const GAP: u32 = 1 << 4;
    pub const ACCEL_CLIP: u32 = 1 << 5;
    pub const GYRO_CLIP: u32 = 1 << 6;
    pub const SHOCK: u32 = 1 << 7;
    pub const GROUND: u32 = 1 << 8;
    pub const REST: u32 = 1 << 9;
    pub const ARMED: u32 = 1 << 10;
    pub const LOW: u32 = 1 << 11;
    pub const DETECTED: u32 = 1 << 12;
    pub const COMMAND: u32 = 1 << 13;
    pub const CANCEL: u32 = 1 << 14;
    pub const CENTER: u32 = 1 << 15;
    pub const OFF: u32 = 1 << 16;
    pub const OUTPUT_ERROR: u32 = 1 << 17;
    pub const MANUAL: u32 = 1 << 18;
    pub const ARM_EVENT: u32 = 1 << 19;
    pub const INHIBIT: u32 = 1 << 20;
    pub const DATA_ERROR: u32 = BUS | STALE | INVALID | CONFIG;
}
use flag::*;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Frame {
    pub time_us: u32,
    pub sample: Option<Sample>,
    pub flags: u32,
    /// Time after a successful actuator update, not a sensor timestamp.
    pub output_us: Option<u32>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Output {
    Center,
    Release(u16),
    Off,
}

#[derive(Default, Clone, Copy)]
enum Phase {
    #[default]
    NeedOpen,
    Open(u64),
    Ready,
    Pressed(u64),
    Confirm {
        start: u64,
        open: u64,
    },
}

enum Contact {
    Waiting,
    Accepted,
    Rejected,
}

/// One deliberate open -> held low -> debounced open sequence.
/// Starting with the strap already installed never qualifies.
#[derive(Default)]
pub struct Gesture {
    phase: Phase,
    last: Option<u64>,
}
impl Gesture {
    pub fn update(&mut self, ms: u64, ground: bool) -> bool {
        matches!(self.advance(ms, ground), Contact::Accepted)
    }
    fn advance(&mut self, ms: u64, ground: bool) -> Contact {
        use Phase::*;
        // Loss of observation must never count as holding a jumper.
        if self
            .last
            .replace(ms)
            .is_some_and(|last| ms < last || ms - last > 100)
        {
            self.phase = NeedOpen;
        }
        self.phase = match (self.phase, ground) {
            (NeedOpen, false) => Open(ms),
            (Open(start), _) if ms - start >= 1000 => {
                if ground {
                    Pressed(ms)
                } else {
                    Ready
                }
            }
            (Open(_), true) => NeedOpen,
            (Ready, true) => Pressed(ms),
            // Ignore short contact bounce on insertion without crediting it
            // toward the hold. A real interruption starts a new sequence.
            (Pressed(start), false) if ms - start < 30 => Ready,
            (Pressed(start), false) if (1000..=5000).contains(&(ms - start)) => {
                Confirm { start, open: ms }
            }
            (Pressed(start), true) if ms - start <= 5000 => Pressed(start),
            (Confirm { start, open }, true) if ms - open < 30 && ms - start <= 5000 => {
                Pressed(start)
            }
            (Confirm { open, .. }, false) if ms - open >= 100 => {
                self.phase = NeedOpen;
                return Contact::Accepted;
            }
            (Pressed(_), _) | (Confirm { .. }, true) => {
                self.phase = NeedOpen;
                return Contact::Rejected;
            }
            (same, _) => same,
        };
        Contact::Waiting
    }
}

#[derive(Default)]
struct Rest {
    anchor: Option<(u32, Sample)>,
    count: u16,
}

impl Rest {
    fn observe(&mut self, t: u32, sample: Option<Sample>) {
        match sample.filter(|s| s.still()) {
            None => *self = Self::default(),
            Some(s) if self.anchor.is_some_and(|(_, a)| s.same_pose(a)) => {
                self.count = self.count.saturating_add(1)
            }
            Some(s) => {
                self.anchor = Some((t, s));
                self.count = 1;
            }
        }
    }
    fn ready(&self, t: u32, min_us: u32, min_count: u16) -> bool {
        self.count >= min_count
            && self
                .anchor
                .is_some_and(|(since, _)| t.saturating_sub(since) >= min_us)
    }
}

pub struct Controller {
    mode: Mode,
    settings: Settings,
    summary: Summary,
    last: Option<u32>,
    bad: u8,
    rest: Rest,
    qualified: bool,
    low: Option<(u32, u16)>,
    manual: Gesture,
    driven: bool,
    stop_at: Option<u32>,
}

impl Controller {
    pub fn new(mode: Mode, settings: Settings) -> Option<Self> {
        settings.valid().then(|| Self {
            mode,
            settings,
            summary: Summary::default(),
            last: None,
            bad: 0,
            rest: Rest::default(),
            qualified: false,
            low: None,
            // GPIO27 must have been continuously open through preflight.
            manual: Gesture {
                phase: Phase::Ready,
                last: None,
            },
            driven: false,
            stop_at: None,
        })
    }
    pub fn summary(&self) -> Summary {
        self.summary
    }

    /// On a storage error, allow only a release already issued to finish.
    /// The cancel input still terminates that output immediately.
    pub fn release_active(&self, t: u32, ground: bool) -> bool {
        self.driven && !ground && self.stop_at.is_some_and(|end| t < end)
    }

    // Called only while the outcome is Pending. Terminal outcomes are latched.
    fn decide(&mut self, f: &mut Frame, ground: bool) -> Option<Output> {
        let t = f.time_us;
        let armed = self.summary.armed.is_some();
        if ground && !(self.mode.bench() && armed) {
            self.summary.outcome = Outcome::Cancelled;
            f.flags |= CANCEL;
        } else if f.flags & (GAP | CONFIG) != 0 || self.bad >= 3 {
            self.summary.outcome = Outcome::SensorFault;
        } else if f.flags & (SHOCK | ACCEL_CLIP | GYRO_CLIP) != 0 {
            self.summary.outcome = Outcome::ImpactLock;
        } else if t >= DEADLINE {
            self.summary.outcome = Outcome::NoTrigger;
        }
        if self.summary.outcome != Outcome::Pending {
            return None;
        }

        if !self.qualified && t >= CENTER_AT {
            if !self.rest.ready(t, 1_000_000, 95) {
                self.summary.outcome = Outcome::NotStill;
                return None;
            }
            self.qualified = true;
            // Allow a transient on first centering, then check stillness again.
            self.rest = Rest::default();
            return self.mode.pulse().map(|_| Output::Center);
        }
        if !armed && t >= ARM_AT {
            if !self.rest.ready(t, 500_000, 45) {
                self.summary.outcome = Outcome::NotStill;
                return None;
            }
            self.summary.armed = Some(t);
            f.flags |= ARM_EVENT;
        }
        self.summary.armed?;
        f.flags |= ARMED;

        if self.mode.bench() {
            if f.flags & REST == 0 {
                self.summary.outcome = Outcome::NotStill;
                return None;
            }
            match self.manual.advance(u64::from(t / 1000), ground) {
                Contact::Waiting => (),
                Contact::Accepted if self.rest.ready(t, 500_000, 45) => {
                    f.flags |= MANUAL;
                    return self.mode.pulse().map(Output::Release);
                }
                _ => {
                    self.summary.outcome = Outcome::Cancelled;
                    f.flags |= CANCEL;
                }
            }
            return None;
        }
        if f.flags & LOW == 0 {
            self.low = None;
            return None;
        }
        let (start, count) = self.low.get_or_insert((t, 0));
        *count = count.saturating_add(1);
        if t - *start < self.settings.duration_us
            || *count < u16::from(self.settings.minimum_samples)
        {
            return None;
        }
        self.summary.detected = Some(t);
        f.flags |= DETECTED;
        if let Some(us) = self.mode.pulse() {
            Some(Output::Release(us))
        } else {
            self.summary.outcome = Outcome::DetectedOnly;
            None
        }
    }

    /// Run once per new bus transaction, including unsuccessful attempts.
    /// The driver returns its actual update time, or None on failure.
    pub fn step(
        &mut self,
        t: u32,
        reading: Reading,
        ground: bool,
        mut drive: impl FnMut(Output) -> Option<u32>,
    ) -> Frame {
        let mut f = Frame {
            time_us: t,
            sample: reading.ok(),
            flags: 0,
            output_us: None,
        };
        if ground {
            f.flags |= GROUND;
        }
        let gap = match self.last.replace(t) {
            Some(last) => !(MIN_SPACING..=MAX_SPACING).contains(&t.saturating_sub(last)),
            None => t > MAX_SPACING,
        };
        if gap {
            f.flags |= GAP;
        }
        match reading {
            Err(fault) => {
                self.bad = self.bad.saturating_add(1);
                f.flags |= match fault {
                    Fault::Bus => BUS,
                    Fault::Stale => STALE,
                    Fault::Invalid => INVALID,
                    Fault::Config => CONFIG,
                };
            }
            Ok(s) => {
                self.bad = 0;
                if Sample::clipped(s.a) {
                    f.flags |= ACCEL_CLIP;
                }
                if Sample::clipped(s.w) {
                    f.flags |= GYRO_CLIP;
                }
                if !s.under(4000) {
                    f.flags |= SHOCK;
                }
                if s.still() {
                    f.flags |= REST;
                }
                if s.under(self.settings.threshold_mg) {
                    f.flags |= LOW;
                }
            }
        }
        self.rest.observe(t, f.sample);
        if self.summary.outcome == Outcome::Pending
            && let Some(output) = self.decide(&mut f, ground)
        {
            // A failed write may leave the old duty active. Always try to stop it.
            self.driven = true;
            if let Some(at) = drive(output) {
                f.output_us = Some(at);
                if output == Output::Center {
                    f.flags |= CENTER;
                } else {
                    f.flags |= COMMAND;
                    self.summary.command = Some(at);
                    self.summary.outcome = if self.mode.bench() {
                        Outcome::BenchCommand
                    } else {
                        Outcome::Commanded
                    };
                    self.stop_at = Some(t.saturating_add(PULSE_TRAIN_US));
                }
            } else {
                self.summary.outcome = Outcome::OutputFault;
                f.flags |= OUTPUT_ERROR;
            }
        }
        if self.summary.outcome != Outcome::Pending {
            f.flags |= INHIBIT;
            if self.driven && !self.release_active(t, ground) {
                if let Some(at) = drive(Output::Off) {
                    f.output_us = Some(at);
                    f.flags |= OFF;
                    self.driven = false;
                } else {
                    f.flags |= OUTPUT_ERROR;
                    self.summary.outcome = Outcome::OutputFault;
                }
            }
        }
        f
    }
}
