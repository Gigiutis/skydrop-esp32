use flight::flag::*;
use skydrop::flight::{self, *};
use skydrop::imu::{Fault, G, Reading, Sample};

const STILL: Reading = Ok(Sample {
    a: [0, 0, G],
    w: [0; 3],
});
const FALL: Reading = Ok(Sample {
    a: [10, 3, -5],
    w: [80; 3],
});

#[derive(Default)]
struct Servo {
    history: Vec<(u32, Output)>,
    fail: Option<Output>,
}
fn step(c: &mut Controller, servo: &mut Servo, t: u32, input: Reading, ground: bool) -> Frame {
    c.step(t, input, ground, |signal| {
        servo.history.push((t, signal));
        if servo.fail == Some(signal) {
            None
        } else {
            Some(t + 37)
        }
    })
}
fn setup(mode: Mode, rest: Reading) -> (Controller, Servo) {
    let mut c = Controller::new(mode, Settings::default()).unwrap();
    let mut s = Servo::default();
    for t in (0..=3_500_000).step_by(10_000) {
        step(&mut c, &mut s, t, rest, false);
    }
    (c, s)
}
fn advance(c: &mut Controller, s: &mut Servo, first: u32, count: u32, input: Reading) {
    for i in 0..count {
        step(c, s, first + i * 10_000, input, false);
    }
}
fn releases(s: &Servo) -> usize {
    s.history
        .iter()
        .filter(|(_, o)| matches!(o, Output::Release(_)))
        .count()
}

#[test]
fn startup_grounded_bounce_and_overlong_press_never_arm() {
    let mut g = Gesture::default();
    for ms in (0..=5000).step_by(10) {
        assert!(!g.update(ms, true));
    }
    for ms in (5010..=6500).step_by(10) {
        assert!(!g.update(ms, false));
    }
    assert!(!g.update(6510, true));
    assert!(!g.update(6540, false));
    for ms in (6550..=7800).step_by(10) {
        assert!(!g.update(ms, false));
    }
    for ms in (7810..=14000).step_by(10) {
        assert!(!g.update(ms, true));
    }
    for ms in (14010..=16000).step_by(10) {
        assert!(!g.update(ms, false));
    }
    for ms in (16010..=18000).step_by(10) {
        assert!(!g.update(ms, true));
    }
    for ms in (18010..18110).step_by(10) {
        assert!(!g.update(ms, false));
    }
    assert!(g.update(18110, false));
    for ms in (18120..=22000).step_by(10) {
        assert!(!g.update(ms, false));
    }
}

#[test]
fn both_jumper_edges_allow_short_bounce_but_missing_observation_resets_the_hold() {
    for gap in [false, true] {
        let mut g = Gesture::default();
        let mut starts = Vec::new();
        for t in (0..=5000).step_by(5) {
            if gap && (1600..1900).contains(&t) {
                continue;
            }
            let low =
                (1200..1215).contains(&t) || (1220..3200).contains(&t) || (3210..3225).contains(&t);
            if g.update(t, low) {
                starts.push(t);
            }
        }
        if gap {
            assert!(starts.is_empty());
        } else {
            assert_eq!(starts, [3325]);
        }
    }
    let mut g = Gesture::default();
    for t in (0..=5000).step_by(10) {
        assert!(!g.update(t, (1200..3500).contains(&t) && t % 30 != 0));
    }
}

#[test]
fn a_short_hold_cannot_be_pieced_together_from_several_taps() {
    let mut g = Gesture::default();
    for t in (0..=5500).step_by(10) {
        assert!(!g.update(t, (1300..2190).contains(&t) || (2250..3100).contains(&t)));
    }
}

#[test]
fn storage_failure_can_only_finish_an_existing_release_until_cancel_or_deadline() {
    let (mut c, mut s) = setup(Mode::AutoPlus, STILL);
    assert!(!c.release_active(3_500_000, false));
    advance(&mut c, &mut s, 3_510_000, 7, FALL);
    assert!(c.release_active(3_570_010, false));
    assert!(!c.release_active(3_580_000, true));
    assert!(c.release_active(4_369_999, false));
    assert!(!c.release_active(4_370_000, false));
    step(&mut c, &mut s, 3_580_000, STILL, true);
    assert!(!c.release_active(3_590_000, false));
    assert_eq!(releases(&s), 1);
}

#[test]
fn bench_does_not_drive_on_a_bouncing_or_interrupted_release() {
    for long in [false, true] {
        let (mut c, mut s) = setup(Mode::BenchMinus, STILL);
        for i in 351..=610 {
            let high = if long { 5 } else { 1 };
            let grounded = i == 370 || (375..540).contains(&i) || (540 + high..550).contains(&i);
            step(&mut c, &mut s, i * 10_000, STILL, grounded);
            if i < 560 {
                assert_eq!(releases(&s), 0);
            }
        }
        assert_eq!(releases(&s), usize::from(!long));
        assert_eq!(
            c.summary().outcome,
            if long {
                Outcome::Cancelled
            } else {
                Outcome::BenchCommand
            }
        );
    }
}

#[test]
fn supported_in_every_orientation_never_fires_by_time() {
    for a in [
        [G, 0, 0],
        [-G, 0, 0],
        [0, G, 0],
        [0, -G, 0],
        [0, 0, G],
        [0, 0, -G],
        [1182; 3],
    ] {
        let held = Ok(Sample { a, w: [-5, 30, 0] });
        let (mut c, mut s) = setup(Mode::AutoPlus, held);
        assert_eq!(c.summary().armed, Some(3_000_000));
        advance(&mut c, &mut s, 3_510_000, 2050, held);
        assert_eq!(
            s.history,
            [(2_000_000, Output::Center), (13_000_000, Output::Off)]
        );
        assert_eq!(c.summary().outcome, Outcome::NoTrigger);
        assert_eq!(c.summary().command, None);
    }
}

#[test]
fn bad_preflight_never_produces_a_pulse() {
    for reading in [
        FALL,
        Err(Fault::Bus),
        Err(Fault::Stale),
        Err(Fault::Config),
        Ok(Sample {
            a: [G, 0, 0],
            w: [0, 1200, 0],
        }),
    ] {
        let (mut c, mut s) = setup(Mode::AutoPlus, reading);
        advance(&mut c, &mut s, 3_510_000, 90, FALL);
        assert!(s.history.is_empty());
        assert!(c.summary().armed.is_none());
    }
}

#[test]
fn changing_orientation_during_preflight_is_not_stationary() {
    let mut c = Controller::new(Mode::AutoPlus, Settings::default()).unwrap();
    let mut s = Servo::default();
    for i in 0..=350 {
        let a = if i % 2 == 0 { [0, G, 0] } else { [G, 0, 0] };
        step(
            &mut c,
            &mut s,
            10_000 * i,
            Ok(Sample { a, w: [0; 3] }),
            false,
        );
    }
    assert!(s.history.is_empty());
}

#[test]
fn genuine_low_g_detects_once_and_records_successful_hardware_write_separately() {
    for (mode, pulse) in [(Mode::AutoPlus, 1700), (Mode::AutoMinus, 1300)] {
        let (mut c, mut s) = setup(mode, STILL);
        advance(&mut c, &mut s, 3_510_000, 6, FALL);
        assert_eq!(c.summary().detected, None);
        let f = step(&mut c, &mut s, 3_570_000, FALL, false);
        assert_eq!(f.flags & (DETECTED | COMMAND), DETECTED | COMMAND);
        assert_eq!(f.output_us, Some(3_570_037));
        advance(&mut c, &mut s, 3_580_000, 100, FALL);
        advance(&mut c, &mut s, 4_580_000, 100, STILL);
        advance(&mut c, &mut s, 5_580_000, 100, FALL);
        assert_eq!(
            s.history,
            [
                (2_000_000, Output::Center),
                (3_570_000, Output::Release(pulse)),
                (4_370_000, Output::Off)
            ]
        );
        assert_eq!(c.summary().detected, Some(3_570_000));
        assert_eq!(c.summary().command, Some(3_570_037));
        assert_eq!(c.summary().outcome, Outcome::Commanded);
    }
}

#[test]
fn logger_records_detection_without_any_servo_write() {
    let (mut c, mut s) = setup(Mode::Logger, STILL);
    advance(&mut c, &mut s, 3_510_000, 80, FALL);
    assert_eq!(c.summary().detected, Some(3_570_000));
    assert_eq!(c.summary().command, None);
    assert_eq!(c.summary().outcome, Outcome::DetectedOnly);
    assert!(s.history.is_empty());
}

#[test]
fn brief_dips_and_per_axis_trap_do_not_trigger() {
    let (mut c, mut s) = setup(Mode::AutoPlus, STILL);
    for i in 351..1200 {
        let input = if i % 7 == 0 {
            Ok(Sample {
                a: [500, 500, 500],
                w: [0; 3],
            })
        } else {
            FALL
        };
        step(&mut c, &mut s, 10_000 * i, input, false);
    }
    assert_eq!(releases(&s), 0);
}

#[test]
fn minimum_sample_count_and_duration_are_both_enforced() {
    let (mut c, mut s) = setup(Mode::AutoPlus, STILL);
    for i in 0..6 {
        step(&mut c, &mut s, 3_512_000 + i * 12_000, FALL, false);
    }
    assert_eq!(releases(&s), 0);
    step(&mut c, &mut s, 3_584_000, FALL, false);
    assert_eq!(releases(&s), 1);
    let (mut c, mut s) = setup(Mode::AutoPlus, STILL);
    for i in 0..7 {
        step(&mut c, &mut s, 3_508_000 + i * 8_000, FALL, false);
    }
    assert_eq!(releases(&s), 0);
}

#[test]
fn isolated_fault_breaks_evidence_and_persistent_fault_inhibits() {
    for fault in [Fault::Bus, Fault::Stale, Fault::Invalid] {
        let (mut c, mut s) = setup(Mode::AutoPlus, STILL);
        advance(&mut c, &mut s, 3_510_000, 5, FALL);
        step(&mut c, &mut s, 3_560_000, Err(fault), false);
        advance(&mut c, &mut s, 3_570_000, 6, FALL);
        assert_eq!(releases(&s), 0);
        advance(&mut c, &mut s, 3_630_000, 3, Err(fault));
        advance(&mut c, &mut s, 3_660_000, 100, FALL);
        assert_eq!(releases(&s), 0);
        assert_eq!(c.summary().outcome, Outcome::SensorFault);
    }
}

#[test]
fn gap_regression_duplicate_time_and_impact_lock_out_the_run() {
    for (time, reading, expected) in [
        (3_550_000, FALL, GAP),
        (3_500_000, FALL, GAP),
        (3_490_000, FALL, GAP),
        (
            3_510_000,
            Ok(Sample {
                a: [i16::MIN, i16::MAX, i16::MIN],
                w: [i16::MIN; 3],
            }),
            ACCEL_CLIP | GYRO_CLIP,
        ),
        (
            3_510_000,
            Ok(Sample {
                a: [5 * G, 0, 0],
                w: [0; 3],
            }),
            SHOCK,
        ),
        (3_510_000, Err(Fault::Config), CONFIG),
    ] {
        let (mut c, mut s) = setup(Mode::AutoPlus, STILL);
        let f = step(&mut c, &mut s, time, reading, false);
        assert_eq!(f.flags & expected, expected);
        advance(&mut c, &mut s, time + 10_000, 40, FALL);
        assert_eq!(releases(&s), 0);
    }
}

#[test]
fn disarm_has_priority_even_on_the_deciding_sample_and_survives_bounce() {
    let (mut c, mut s) = setup(Mode::AutoPlus, STILL);
    advance(&mut c, &mut s, 3_510_000, 6, FALL);
    step(&mut c, &mut s, 3_570_000, FALL, true);
    advance(&mut c, &mut s, 3_580_000, 150, FALL);
    assert_eq!(releases(&s), 0);
    assert_eq!(c.summary().outcome, Outcome::Cancelled);
    assert_eq!(s.history.last().unwrap().1, Output::Off);
}

#[test]
fn failed_pwm_is_never_reported_as_a_release_command_and_never_retried() {
    let (mut c, mut s) = setup(Mode::AutoMinus, STILL);
    s.fail = Some(Output::Release(1300));
    advance(&mut c, &mut s, 3_510_000, 150, FALL);
    assert_eq!(releases(&s), 1);
    assert_eq!(s.history.last().unwrap().1, Output::Off);
    assert_eq!(c.summary().detected, Some(3_570_000));
    assert_eq!(c.summary().command, None);
    assert_eq!(c.summary().outcome, Outcome::OutputFault);
}

#[test]
fn bench_requires_second_deliberate_stationary_gesture_and_ignores_falls() {
    let (mut c, mut s) = setup(Mode::BenchMinus, STILL);
    advance(&mut c, &mut s, 3_510_000, 15, FALL);
    assert_eq!(releases(&s), 0);
    let (mut c, mut s) = setup(Mode::BenchPlus, STILL);
    for i in 351..=500 {
        step(&mut c, &mut s, i * 10_000, STILL, true);
    }
    assert_eq!(releases(&s), 0);
    advance(&mut c, &mut s, 5_010_000, 160, STILL);
    assert_eq!(releases(&s), 1);
    assert_eq!(c.summary().detected, None);
    assert!(c.summary().command.is_some());
    assert_eq!(c.summary().outcome, Outcome::BenchCommand);
}

#[test]
fn unsafe_configurations_are_rejected() {
    for p in [
        Settings {
            threshold_mg: 1000,
            ..Settings::default()
        },
        Settings {
            duration_us: 0,
            ..Settings::default()
        },
        Settings {
            minimum_samples: 1,
            ..Settings::default()
        },
    ] {
        assert!(Controller::new(Mode::AutoPlus, p).is_none());
    }
}
