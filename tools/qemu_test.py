"""Boot merged images and test the journal through QEMU's emulated SPI flash.

Real firmware must stop with no MPU. Only a separate, marker-guarded example
receives synthetic sensor data. It has no PWM driver.
"""
from pathlib import Path
from hashlib import md5
import csv
import shutil
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
from check_images import MODES, LOG, all_images, require

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
FLASH = 4 << 20
SLOT = 1 << 16
EXE = ".exe" if os.name == "nt" else ""
DESK = Path(os.getenv("DESK", ROOT/"target"/"release"/("skydrop-desk"+EXE))).resolve()
QEMU = os.getenv("QEMU", "qemu-system-xtensa"+EXE)


def launch(path, marker, mode=None):
    cmd = [QEMU, "-nographic", "-machine", "esp32", "-monitor", "none",
           "-serial", "stdio", "-no-reboot", "-drive", f"file={path.name},if=mtd,format=raw"]
    lines = queue.Queue()
    # On Linux the stdio backend closes the UART on EOF from /dev/null.
    # Keep the input pipe open until the marker is read and QEMU exits.
    with subprocess.Popen(cmd, cwd=path.parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
        def reader():
            for raw in proc.stdout:
                lines.put(raw.decode("utf-8",errors="replace").strip())
            lines.put(None)
        th = threading.Thread(target=reader,daemon=True)
        th.start()
        deadline = time.monotonic() + 60
        trace = []
        try:
            while time.monotonic() < deadline:
                try:
                    line = lines.get(timeout=0.5)
                except queue.Empty:
                    continue
                if line is None:
                    break
                trace.append(line)
                if "QEMU FAIL" in line:
                    break
                if marker in line:
                    if mode:
                        require(f"SKYDROP/1 BOOT mode={mode} pwm=off" in trace, "incorrect boot banner")
                    print(line,flush=True)
                    return trace
            raise RuntimeError("Missing "+marker+"\n"+"\n".join(trace[-22:]))
        finally:
            proc.kill()
            proc.wait(timeout=10)
            th.join(5)


def merged(name):
    return bytearray((BUILD/"firmware"/f"{name}.bin").read_bytes().ljust(FLASH,b"\xff"))


def boot_tests(path):
    for mode in MODES:
        initial = merged(mode)
        path.write_bytes(initial)
        trace = launch(path, f"STOP mode={mode} SENSOR", mode)
        require("SKYDROP/1 FLASH bytes=4194304 next=1" in trace, "flash check")
        require(path.read_bytes()==initial,"unexpected write without sensor")
    full = merged("auto-plus")
    full[-1]=0
    path.write_bytes(full)
    launch(path,"STOP mode=auto-plus FULL","auto-plus")
    require(path.read_bytes()==full,"overwrote full flash")
    bad = merged("logger")
    bad[0x802c]=ord("x")
    bad[0x8050:0x8060]=md5(bad[0x8000:0x8040]).digest()
    path.write_bytes(bad)
    launch(path,"STOP mode=logger PARTITION","logger")
    require(path.read_bytes()==bad,"wrote to an unexpected layout")


def flash_exercise(path):
    raw=bytearray((BUILD/"qemu-check.bin").read_bytes().ljust(FLASH,b"\xff"))
    raw[0x9000:0x9010]=b"SKYDROP-QEMU-001"
    path.write_bytes(raw)
    for i,marker in enumerate(["QEMU SAVED id=1 commands=1","QEMU INTERRUPTED id=2","QEMU SAVED id=3 commands=0"]):
        offset=LOG+i*SLOT
        before=path.read_bytes()
        launch(path,marker)
        after=path.read_bytes()
        require(before[:offset]==after[:offset] and before[offset+SLOT:]==after[offset+SLOT:],
                "write outside new slot")
        require(after[offset:offset+4]==b"SKYD","reservation missing")


def read_csv(path):
    with path.open(newline="",encoding="ascii") as f:
        rows=list(csv.DictReader(f))
    require(all(None not in row and None not in row.values() for row in rows),"misaligned CSV")
    return rows


def check_csv(out):
    summary=read_csv(out/"Summary.csv")
    require([(r["status"],r["samples"]) for r in summary]==[
        ("Saved","2400"),("Incomplete","500"),("Saved","2400")], "recovery or sample count")
    first=read_csv(out/"Run-001.csv")
    second=read_csv(out/"Run-002-PARTIAL.csv")
    third=read_csv(out/"Run-003.csv")
    require([len(first),len(second),len(third)]==[2400,500,2400],"CSV lengths")
    require(first[0]["az_g"]=="1.000000" and first[0]["magnitude_g"]=="1.000000","units")
    require(first[490]["accel_clip"]=="1" and first[490]["gyro_clip"]=="1","clipping")
    require(first[505]["data_fault"]=="bus" and not first[505]["ax_g"],"missing measurement")
    require(first[506]["data_fault"]=="stale" and not first[506]["gx_raw"],"stale")
    for rows in (first,second,third):
        require([r["arm_us"] for r in rows if r["arm_us"]]==["3000000"],"arm")
        require([r["detection_us"] for r in rows if r["detection_us"]]==["4360000"],"detection")
    require([r["release_command_us"] for r in first if r["release_command_us"]]==["4360025"],"command time")
    require(not any(r["release_command_us"] for r in third+second),"logger commanded servo")
    print("PASS: 5,300 CSV rows after three emulated boots, including 500 recovered rows.")


def export_test(path):
    out=path.parent/"Exports"
    for file in (path,out/"Batch-001"/"SkyDrop-backup.bin"):
        subprocess.run([DESK,"--decode",file,out],check=True)
    for folder in ("Batch-001","Batch-002"):
        check_csv(out/folder)
        require((out/folder/"SkyDrop-backup.bin").read_bytes()==path.read_bytes()[LOG:],"raw backup mismatch")
    bad=bytearray(path.read_bytes())
    bad[LOG+256+32]^=1
    damaged=path.with_name("damaged.bin")
    damaged.write_bytes(bad)
    subprocess.run([DESK,"--decode",damaged,out],check=True)
    rows=read_csv(out/"Batch-003"/"Summary.csv")
    require(rows[0]["status"]=="Damaged" and rows[0]["samples"]=="2390","bad CRC page exported")
    require(rows[2]["status"]=="Saved","collateral damage")
    print("PASS: corrupt page isolated. Remaining valid pages and later runs recovered.")


if __name__=="__main__":
    all_images(BUILD/"firmware")
    with tempfile.TemporaryDirectory(prefix="skydrop-") as tmp:
        path=Path(tmp)/"flash.bin"
        boot_tests(path)
        flash_exercise(path)
        if "--skip-export" not in sys.argv:
            export_test(path)
            if "--example" in sys.argv:
                # Only the validated synthetic log area and CSVs, never an emulator
                # executable, marker, or flash dump, belong in the Windows kit.
                batch = path.parent / "Exports" / "Batch-001"
                example = BUILD / "Example"
                (example / "CSV").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(batch / "SkyDrop-backup.bin", example / "Synthetic-backup.bin")
                for csv_file in batch.glob("*.csv"):
                    shutil.copyfile(csv_file, example / "CSV" / csv_file.name)
    print("QEMU checks complete. No physical sensors, USB bridge, power circuit or latch tested.")
