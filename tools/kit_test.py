"""Exercise the offline kit as a user would, without opening a serial port.

Run with the kit directory as the single argument. Work on a private copy so
the shipped kit never contains test exports or intentionally damaged files.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from qemu_test import check_csv, require
from check_images import MODES, all_images


def run_kit(original):
    with tempfile.TemporaryDirectory(prefix="SkyDrop test ") as tmp:
        kit = Path(tmp) / "Physics Expo" / "SkyDrop"
        kit.mkdir(parents=True)
        app = Path(shutil.copy2(original / "SkyDrop.exe", kit))
        fw = Path(shutil.copytree(original / "firmware", kit / "firmware"))
        sample = original / "Example" / "Synthetic-backup.bin"
        all_images(fw)
        require(len(sample.read_bytes()) == 3 << 20, "sample size")

        def execute(*args, keys="", ok=True):
            result = subprocess.run([app, *args], input=keys, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=60, cwd=tmp, errors="replace")
            require((result.returncode == 0) == ok, result.stdout)
            return result.stdout

        menu = execute(keys="7\n4\n\n5\n\n0\n")
        require("Stopped:" not in menu and "Install LOGGER" in menu, menu)
        for mode in MODES:
            require(menu.count(f"OK  {mode}.bin") == 1, menu)
        require("AUTO requires" in menu, "missing AUTO warning")
        print("PASS: SkyDrop.exe menu 7 checked all five files, 4 and 5 cancelled.")
        print(execute("--check", fw))
        # Explorer drops a file by passing the path as one argument.
        for n in (1, 2):
            out = execute(sample, keys="\n")
            require("Saved and checked" in out and "Press Enter to close" in out, out)
            batch = kit / "Exports" / f"Batch-{n:03}"
            check_csv(batch)
            require((batch / "SkyDrop-backup.bin").read_bytes() == sample.read_bytes(),
                    "example backup did not round-trip")
            comparator = original / "Example" / "CSV"
            require({x.name for x in batch.glob("*.csv")} ==
                    {x.name for x in comparator.glob("*.csv")}, "unexpected CSV files")
            for csv in batch.glob("*.csv"):
                require((comparator / csv.name).read_bytes() == csv.read_bytes(),
                        "Windows CSV differs from the reference export")
        print("PASS: Explorer-style backup argument, separate batches and raw readback.")
        truncated = kit / "truncated sample.bin"
        truncated.write_bytes(sample.read_bytes()[:-1])
        error = execute(truncated, keys="\n", ok=False)
        require("Expected a 3 MiB SkyDrop backup" in error, error)
        require(not list((kit / "Exports" / "Batch-003").glob("*")), "invalid data exported")
        check_csv(kit / "Exports" / "Batch-001")
        print("PASS: truncated backup rejected without replacing previous CSVs.")
        image = fw / "logger.bin"
        clean = image.read_bytes()
        image.write_bytes(clean[:-1] + bytes([clean[-1] ^ 1]))
        require("checksum mismatch" in execute(keys="7\n0\n"), "missed corrupt image")
        execute("--check", fw, ok=False)
        image.write_bytes((fw / "bench-plus.bin").read_bytes())
        require("disagree" in execute(keys="7\n0\n"), "missed swapped image")
        image.write_bytes(clean)
        (fw / "SHA256SUMS.txt").unlink()
        require("Stopped:" in execute(keys="7\n0\n"), "missed missing manifest")
        print("PASS: corrupt image, swapped mode and missing manifest rejected.")


if __name__ == "__main__":
    run_kit(Path(sys.argv[1]).resolve())
