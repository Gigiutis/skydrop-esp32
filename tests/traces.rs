//! Deterministic stress traces. No randomness from the machine and no measured data.
use skydrop::{
    flight::*,
    imu::{Fault, G, Reading, Sample},
};

const REST: Reading = Ok(Sample {
    a: [0, 0, G],
    w: [0; 3],
});
const LOW: Reading = Ok(Sample {
    a: [-8, 20, -31],
    w: [80, -30, 50],
});

fn next(seed: &mut u32) -> u32 {
    *seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
    *seed
}

#[test]
fn thousands_of_noisy_and_interrupted_descents_match_an_independent_oracle() {
    for trial in 0..2048u32 {
        let mut seed = trial + 7642;
        let mode = Mode::ALL[trial as usize % 3];
        let mut c = Controller::new(mode, Settings::default()).unwrap();
        let (mut since, mut n, mut expected, mut inhibit, mut commands) = (0, 0, None, false, 0);
        let mut previous = 0;
        let mut gap = false;
        for i in 0..975 {
            let t = if gap {
                previous + 30_000
            } else {
                i * 10_000 + next(&mut seed) % 1900
            };
            gap = false;
            let r = next(&mut seed);
            let mut ground = false;
            let mut input = REST;
            if i > 360 {
                if r.is_multiple_of(2357) {
                    ground = true;
                }
                if r.is_multiple_of(2189) {
                    gap = true;
                }
                input = if r.is_multiple_of(1193) {
                    Err(Fault::Config)
                } else if r.is_multiple_of(901) {
                    Ok(Sample {
                        a: [9 * G, 0, 0],
                        w: [0; 3],
                    })
                } else if i % 47 < 17 || (trial % 7 == 0 && i > 500) {
                    let a = |j| ((r >> j) & 255u32) as i16 - 127;
                    Ok(Sample {
                        a: [a(0), a(8), a(16)],
                        w: [0, 7, 19],
                    })
                } else {
                    REST
                };
                if r.is_multiple_of(23) && i % 2 == 0 {
                    input = Err(Fault::Stale);
                }
            }
            // No consecutive missing reads in this trace. Magnitudes are
            // deliberately well outside the trigger boundary in both directions.
            if ground
                || t.saturating_sub(previous) > 15_000
                || t < previous
                || matches!(input, Err(Fault::Config))
                || input.is_ok_and(|s| s.a[0] > 4 * G)
            {
                inhibit = true;
            }
            if input.is_ok_and(|s| s.a[2].unsigned_abs() < 150) && !inhibit {
                if n == 0 {
                    since = t;
                }
                n += 1;
                if n >= 7 && t - since >= 60_000 && expected.is_none() {
                    expected = Some(t);
                }
            } else {
                n = 0;
            }
            let frame = c.step(t, input, ground, |cmd| {
                if matches!(cmd, Output::Release(_)) {
                    commands += 1;
                    assert_eq!(Some(t), expected, "trace {trial}");
                    assert!(!inhibit);
                    assert_ne!(mode, Mode::Logger);
                }
                Some(t + 8)
            });
            assert_eq!(frame.sample, input.ok());
            assert_eq!(c.summary().detected, expected, "trace {trial}, sample {i}");
            previous = t;
        }
        assert_eq!(
            commands,
            usize::from(mode != Mode::Logger && expected.is_some())
        );
    }
}

#[test]
fn configurable_threshold_with_exact_boundary_and_noise() {
    let s = Settings {
        threshold_mg: 500,
        duration_us: 90_000,
        minimum_samples: 12,
    };
    let mut c = Controller::new(Mode::Logger, s).unwrap();
    for i in 0..=600 {
        let input = if i < 400 {
            REST
        } else if i < 500 {
            Ok(Sample {
                a: [0, 1024, 0],
                w: [0; 3],
            })
        } else {
            Ok(Sample {
                a: [0, 1023, 0],
                w: [0; 3],
            })
        };
        c.step(i * 10_000, input, false, |_| panic!("PWM in logger"));
    }
    assert_eq!(c.summary().detected, Some(5_110_000));
}

#[test]
fn early_fall_late_fall_stop_failure_and_failed_center() {
    for start in [210, 295, 1295, 1300, 1600] {
        let mut c = Controller::new(Mode::AutoPlus, Settings::default()).unwrap();
        for i in 0..2400 {
            let input = if i >= start { LOW } else { REST };
            c.step(i * 10_000, input, false, |cmd| {
                assert!(!matches!(cmd, Output::Release(_)));
                Some(i * 10_000 + 1)
            });
        }
        assert!(c.summary().detected.is_none());
    }
    for fail_at in [Output::Center, Output::Off] {
        let mut c = Controller::new(Mode::AutoPlus, Settings::default()).unwrap();
        let mut failed = false;
        let mut stopped = false;
        let mut releases = 0;
        for i in 0..500 {
            c.step(
                i * 10_000,
                if i >= 350 { LOW } else { REST },
                false,
                |cmd| {
                    if cmd == fail_at && !failed {
                        failed = true;
                        return None;
                    }
                    if cmd == Output::Off {
                        stopped = true;
                    }
                    if matches!(cmd, Output::Release(_)) {
                        releases += 1;
                    }
                    Some(i * 10_000 + 1)
                },
            );
        }
        assert!(failed && stopped);
        assert_eq!(c.summary().outcome, Outcome::OutputFault);
        assert_eq!(releases, usize::from(fail_at == Output::Off));
    }
}

#[test]
fn cancellation_after_trigger_stops_pwm_and_never_rearms() {
    let mut c = Controller::new(Mode::AutoMinus, Settings::default()).unwrap();
    let mut log = vec![];
    for i in 0..2000 {
        c.step(
            i * 10_000,
            if i >= 350 { LOW } else { REST },
            i == 357,
            |cmd| {
                log.push((i, cmd));
                Some(i * 10_000 + 15)
            },
        );
    }
    assert_eq!(
        log,
        [
            (200, Output::Center),
            (356, Output::Release(1300)),
            (357, Output::Off)
        ]
    );
    assert_eq!(c.summary().command, Some(3_560_015));
    assert_ne!(c.summary().command, None);
    let reset = Controller::new(Mode::AutoMinus, Settings::default()).unwrap();
    assert_eq!(reset.summary(), Summary::default());
}
