use crate::Result;
use skydrop::{
    flight::{Frame, Mode, flag::*},
    imu::{DPS_SCALE, G},
    journal::{self, BASE, END, LOG_BYTES, Report, SLOT, Status},
};
use std::{
    fmt::Write as _,
    fs::{self, File},
    io::Write,
    path::{Path, PathBuf},
};

pub const RAW: &str = "SkyDrop-backup.bin";
const HEADER: &str = "log_id,mode,status,index,time_us,ax_raw,ay_raw,az_raw,gx_raw,gy_raw,gz_raw,ax_g,ay_g,az_g,gx_deg_s,gy_deg_s,gz_deg_s,magnitude_g,data_fault,timing_gap,accel_clip,gyro_clip,shock,grounded,still,armed,low_g,arm_us,detection_us,release_command_us,bench_command_us,center_us,off_us,cancelled,output_error,inhibited,flags_hex\r\n";
const SUMMARY: &str = "log_id,mode,status,outcome,samples,bad_pages,fault_rows,clipped_rows,threshold_g,minimum_duration_us,minimum_samples,arm_us,detection_us,release_command_us,bench_command_us,requested_release_pulse_us\r\n";

pub fn new_directory(parent: &Path) -> Result<PathBuf> {
    fs::create_dir_all(parent)?;
    for n in 1..=99999 {
        let name = parent.join(format!("Batch-{n:03}"));
        match fs::create_dir(&name) {
            Ok(()) => return Ok(name),
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => continue,
            Err(e) => return Err(e.into()),
        }
    }
    Err("No unused batch name".into())
}

fn durable(path: &Path, data: &[u8]) -> Result<()> {
    let mut f = File::create_new(path)?;
    f.write_all(data)?;
    f.sync_all()?;
    drop(f);
    if fs::read(path)? != data {
        return Err("Local file did not verify".into());
    }
    Ok(())
}

fn time(t: Option<u32>) -> String {
    t.map(|x| x.to_string()).unwrap_or_default()
}

fn row(out: &mut String, r: Report, i: usize, f: Frame) {
    let flag = |bit| u8::from(f.flags & bit != 0);
    let at = |bit| time((flag(bit) == 1).then_some(f.time_us));
    let updated = |bit| time(f.output_us.filter(|_| flag(bit) == 1));
    let mode = r.mode.map_or("unknown", Mode::name);
    write!(out, "{},{mode},{:?},{i},{},", r.id, r.status, f.time_us).unwrap();
    if let Some(s) = f.sample {
        for axis in s.a.into_iter().chain(s.w) {
            write!(out, "{axis},").unwrap();
        }
        for axis in s.a {
            write!(out, "{:.6},", f64::from(axis) / f64::from(G)).unwrap();
        }
        for axis in s.w {
            write!(out, "{:.4},", f64::from(axis) / DPS_SCALE).unwrap();
        }
        write!(out, "{:.6},", f64::from(s.norm2()).sqrt() / f64::from(G)).unwrap();
    } else {
        out.push_str(",,,,,,,,,,,,,");
    }
    let fault = match f.flags & DATA_ERROR {
        BUS => "bus",
        STALE => "stale",
        INVALID => "invalid",
        CONFIG => "config",
        0 => "",
        _ => "unknown",
    };
    write!(out, "{fault},").unwrap();
    for bit in [GAP, ACCEL_CLIP, GYRO_CLIP, SHOCK, GROUND, REST, ARMED, LOW] {
        write!(out, "{},", flag(bit)).unwrap();
    }
    let command = updated(COMMAND);
    let (release, bench) = if flag(MANUAL) == 1 {
        ("", command.as_str())
    } else {
        (command.as_str(), "")
    };
    write!(
        out,
        "{},{},{release},{bench},{},{},{},{},{},0x{:08x}\r\n",
        at(ARM_EVENT),
        at(DETECTED),
        updated(CENTER),
        updated(OFF),
        flag(CANCEL),
        flag(OUTPUT_ERROR),
        flag(INHIBIT),
        f.flags
    )
    .unwrap();
}

fn summary(line: &mut String, r: Report) {
    let mode = r.mode.map_or("unknown", Mode::name);
    let outcome = r
        .summary
        .map_or_else(|| "Unconfirmed".into(), |x| format!("{:?}", x.outcome));
    write!(
        line,
        "{},{mode},{:?},{outcome},{},{},{},{},",
        r.id, r.status, r.samples, r.bad_pages, r.faults, r.clips
    )
    .unwrap();
    if let Some(s) = r.settings {
        write!(
            line,
            "{:.3},{},{},",
            s.threshold_mg as f64 / 1000.,
            s.duration_us,
            s.minimum_samples
        )
        .unwrap();
    } else {
        line.push_str(",,,");
    }
    let s = r.summary.unwrap_or_default();
    let (cmd, bench) = match r.mode {
        Some(m) if m.bench() => (None, s.command),
        Some(_) => (s.command, None),
        None => (None, None),
    };
    let pulse = s
        .command
        .and_then(|_| r.mode.and_then(Mode::pulse))
        .map(|x| x.to_string())
        .unwrap_or_default();
    write!(
        line,
        "{},{},{},{},{pulse}\r\n",
        time(s.armed),
        time(s.detected),
        time(cmd),
        time(bench)
    )
    .unwrap();
}

pub fn region(raw: &[u8]) -> Result<&[u8]> {
    match raw.len() {
        LOG_BYTES => Ok(raw),
        n if n == END as usize => Ok(&raw[BASE as usize..]),
        _ => Err("Expected a 3 MiB SkyDrop backup or 4 MiB ESP32 dump".into()),
    }
}

pub fn export(dir: &Path, data: &[u8]) -> Result<Vec<Report>> {
    let data = region(data)?;
    durable(&dir.join(RAW), data)?;
    let mut index = SUMMARY.to_owned();
    let mut reports = Vec::new();
    for (n, bytes) in data.as_chunks::<SLOT>().0.iter().enumerate() {
        if journal::blank(bytes) {
            continue;
        }
        let id = n as u8 + 1;
        let mut rows = Vec::new();
        let r = journal::decode(id, bytes, |i, f| rows.push((i, f)))
            .map_err(|_| "Invalid record size")?;
        summary(&mut index, r);
        println!(
            "  Run {id:03}   {:?}   {} samples   {} bad pages",
            r.status, r.samples, r.bad_pages
        );
        if r.samples > 0 {
            let mut csv = String::from(HEADER);
            for (i, frame) in rows {
                row(&mut csv, r, i, frame);
            }
            let suffix = if r.status == Status::Saved {
                ""
            } else {
                "-PARTIAL"
            };
            durable(
                &dir.join(format!("Run-{id:03}{suffix}.csv")),
                csv.as_bytes(),
            )?;
        }
        reports.push(r);
    }
    durable(&dir.join("Summary.csv"), index.as_bytes())?;
    if reports.is_empty() {
        println!(
            "No runs found. Confirm the arm gesture and wait 30 seconds after removing the jumper."
        );
    }
    if reports.iter().any(|r| r.status != Status::Saved) {
        println!(
            "Incomplete or damaged run. Only intact pages were exported. Keep the backup and record a failed trial."
        );
    }
    println!("Saved and checked in {}", dir.display());
    Ok(reports)
}

#[cfg(test)]
mod tests {
    use super::*;
    use skydrop::{
        flight::{Settings, Summary},
        imu::Sample,
    };
    fn r(mode: Mode) -> Report {
        Report {
            id: 1,
            mode: Some(mode),
            settings: Some(Settings::default()),
            status: Status::Saved,
            summary: Some(Summary::default()),
            samples: 1,
            bad_pages: 0,
            faults: 0,
            clips: 0,
        }
    }

    #[test]
    fn csv_aligned_missing_values_and_units() {
        for sample in [
            None,
            Some(Sample {
                a: [0, 0, -2048],
                w: [164, 0, -164],
            }),
        ] {
            let f = Frame {
                time_us: 90,
                flags: if sample.is_none() {
                    BUS | GAP
                } else {
                    DETECTED | COMMAND
                },
                output_us: Some(95),
                sample,
            };
            let mut s = String::new();
            row(&mut s, r(Mode::AutoPlus), 0, f);
            let v: Vec<_> = s.trim().split(',').collect();
            assert_eq!(v.len(), HEADER.split(',').count());
            if sample.is_some() {
                assert_eq!(
                    &v[11..18],
                    [
                        "0.000000",
                        "0.000000",
                        "-1.000000",
                        "10.0000",
                        "0.0000",
                        "-10.0000",
                        "1.000000"
                    ]
                );
                assert_eq!(&v[28..31], ["90", "95", ""]);
            } else {
                assert!(v[5..18].iter().all(|x| x.is_empty()));
                assert_eq!(&v[18..20], ["bus", "1"]);
            }
        }
    }
    #[test]
    fn bench_is_never_misidentified_as_automatic() {
        let mut s = String::new();
        row(
            &mut s,
            r(Mode::BenchMinus),
            0,
            Frame {
                time_us: 10,
                flags: MANUAL | COMMAND,
                output_us: Some(15),
                sample: Some(Sample::default()),
            },
        );
        assert_eq!(
            s.split(',').skip(28).take(3).collect::<Vec<_>>(),
            ["", "", "15"]
        );
        for mode in Mode::ALL {
            let mut line = String::new();
            summary(&mut line, r(mode));
            assert_eq!(line.split(',').count(), SUMMARY.split(',').count());
        }
    }
    #[test]
    fn no_overwrites_even_if_an_earlier_export_was_interrupted() {
        let base = std::env::temp_dir().join(format!(
            "sky-test-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let first = new_directory(&base).unwrap();
        let second = new_directory(&base).unwrap();
        assert_ne!(first, second);
        let file = first.join(RAW);
        durable(&file, b"original").unwrap();
        assert!(durable(&file, b"replacement").is_err());
        assert_eq!(fs::read(&file).unwrap(), b"original");
        assert!(region(&[0; 30]).is_err());
        fs::remove_file(file).unwrap();
        fs::remove_dir(first).unwrap();
        fs::remove_dir(second).unwrap();
        fs::remove_dir(base).unwrap();
    }
}
