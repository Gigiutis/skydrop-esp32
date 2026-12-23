"""Pack or compare a SkyDrop release from the matching Git checkout.

Python 3.10+, standard library. The Windows CI job also runs the extracted app.
Usage: python tools/package_release.py pack kit dist
       python tools/package_release.py verify dist
"""
import argparse
from hashlib import sha256
import io
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import time
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from check_images import MODES, all_images, require
from kit_test import run_kit
from qemu_test import check_csv

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Gigiutis/skydrop-esp32"
TAG = "v1.0.0"
NAME = f"SkyDrop-{TAG}"
KIT = NAME + "-Windows-x64.zip"
SOURCE = NAME + "-source.zip"
SUMS = "SHA256SUMS.txt"
PDF = ("SkyDrop-Field-Guide.pdf", "SkyDrop-Wiring.pdf")
CSV = ("Summary.csv", "Run-001.csv", "Run-002-PARTIAL.csv", "Run-003.csv")
FIRMWARE = [f"firmware/{name}.bin" for name in MODES] + ["firmware/" + SUMS]
INPUTS = ["SkyDrop.exe", "THIRD-PARTY.txt", "Example/Synthetic-backup.bin",
          *FIRMWARE, *["Example/CSV/" + file for file in CSV]]
DOCS = {file: "docs/" + file for file in (*PDF, "START-HERE.txt")}
DOCS["Example/README.txt"] = "docs/Example.txt"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def snapshot():
    revision = git("rev-parse", "HEAD").decode().strip()
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "invalid Git revision")
    require(os.getenv("GITHUB_SHA", revision) == revision, "unexpected checkout")
    # Read blobs as stored. Never pick up local exports, credentials or ignored files.
    tree = git("ls-tree", "-r", "-z", "HEAD").split(b"\0")
    files = {}
    for entry in filter(None, tree):
        meta, path = entry.split(b"\t", 1)
        mode, kind, object_id = meta.split()
        require(kind == b"blob" and mode in (b"100644", b"100755"), "unexpected object")
        name = path.decode("utf-8")
        require(not name.lower().endswith((".bin", ".exe", ".elf", ".zip", ".part")),
                "do not bundle generated binaries from source")
        files[name] = git("cat-file", "blob", object_id.decode())
    require("src/sensor.rs" in files and "board/src/sensor.rs" not in files, "sensor path")
    require(f'version = "{TAG[1:]}"'.encode() in files["Cargo.toml"], "version mismatch")
    return revision, files


def manifest(files):
    return "".join(f"{sha256(data).hexdigest()}  {path}\n"
                   for path, data in sorted(files.items())).encode("utf-8")


def zip_bytes(root, files):
    dst = io.BytesIO()
    stamp = time.gmtime(int(git('show', '-s', '--format=%ct', 'HEAD')))[:6]
    with ZipFile(dst, "w") as z:
        for path, data in sorted(files.items()):
            require(all(part not in ("", ".", "..") for part in path.split("/"))
                    and "\\" not in path and ":" not in path, "unsafe archive path")
            info = ZipInfo(root + "/" + path, stamp)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    return dst.getvalue()


def unpack(blob, root, expected):
    """Read an exact allowlist before writing any temporary files."""
    with ZipFile(io.BytesIO(blob)) as z:
        names = z.namelist()
        require(len(names) == len({p.casefold() for p in names}), "duplicate ZIP member")
        require(set(names) == {root + "/" + p for p in expected}, "wrong ZIP file list")
        require(sum(i.file_size for i in z.infolist()) < 64 << 20, "unexpected archive size")
        require(z.testzip() is None, "bad ZIP CRC")
        return {p: z.read(root + "/" + p) for p in expected}


def build_note(revision):
    run = os.environ.get("GITHUB_RUN_ID")
    origin = f"{REPO}/actions/runs/{run}" if run else "Local packaging, see build logs"
    return f"""SkyDrop {TAG}    /    Windows x64    /    Classic ESP32

Source commit    {revision}
Project          {REPO}
Build            {origin}

Scope of the release checks

* Windows debug and Linux release host tests with locked Rust dependencies.
* Five merged classic ESP32 images, checked headers, modes, partitions,
  checksums and log boundary. Flash offset 0x000000. Use SkyDrop.exe.
* Espressif QEMU checks for absent sensor, full storage, wrong layout,
  interrupted saves, reboot, damaged pages and recovery of 5,300 sample
  rows in three synthetic runs. The simulator executable is excluded.
* Virtual serial install, independent readback, log preservation, backup,
  export and isolated erase. Only disposable emulated flash is used.
* Windows executable from a fresh ZIP extraction. Menu option 7, cancelled
  servo choices, two file-open exports, comparison with the reference CSVs
  and rejection of corrupt or mismatched firmware files.

Read the linked build log for the result of each check. These are software
checks. No physical board, USB bridge, sensor, battery, converter, servo,
latch, real timing, parachute opening or drop performance was verified.
Use only a lightweight school model and independent passive recovery under
teacher supervision. The program is unsigned. Hashes check byte integrity.

The Windows tool and images are ready to use offline. Rebuilding the source
requires separately installed toolchains and dependencies listed in README.md.
""".encode("utf-8")


def pack(inputs, revision, src):
    files = {name: (inputs / name).read_bytes() for name in INPUTS}
    files.update({k: src[v] for k, v in DOCS.items()})
    files.update({"source/" + name: data for name, data in src.items()})
    files["BUILD.txt"] = build_note(revision)
    files[SUMS] = manifest(files)
    assets = {KIT: zip_bytes(NAME, files), SOURCE: zip_bytes(NAME + "-source", src)}
    assets.update({k: files[k] for k in PDF})
    assets[SUMS] = manifest(assets)
    return assets


def verify(assets, revision, src, launch=False):
    require(set(assets) == {KIT, SOURCE, SUMS, *PDF}, "wrong assets")
    require(assets[SUMS] == manifest({k: v for k, v in assets.items() if k != SUMS}),
            "release hashes differ")
    source = unpack(assets[SOURCE], NAME + "-source", src)
    require(source == src, "source ZIP differs from git")
    expected = {*INPUTS, *DOCS, "BUILD.txt", SUMS, *("source/" + k for k in src)}
    kit = unpack(assets[KIT], NAME, expected)
    inner_manifest = kit.pop(SUMS)
    require(inner_manifest == manifest(kit), "kit hashes differ")
    require(all(kit["source/" + k] == v for k, v in src.items()), "kit source mismatch")
    require(all(kit[k] == src[v] for k, v in DOCS.items()), "documentation mismatch")
    require(all(kit[k] == assets[k] and kit[k].startswith(b"%PDF-") for k in PDF), "PDF")
    require(revision.encode() in kit["BUILD.txt"], "missing revision")
    require(b"espflash" in kit["THIRD-PARTY.txt"], "missing dependency information")
    exe = kit["SkyDrop.exe"]
    pos = struct.unpack_from("<I", exe, 60)[0]
    require(exe[:2] == b"MZ" and exe[pos:pos+6] == b"PE\0\0\x64\x86", "not Windows x64")
    require(len(kit["Example/Synthetic-backup.bin"]) == 3 << 20, "backup size")
    with tempfile.TemporaryDirectory(prefix="SkyDrop package ") as tmp:
        # All member names were checked against exact expected names above.
        with ZipFile(io.BytesIO(assets[KIT])) as archive:
            archive.extractall(tmp)
        folder = Path(tmp) / NAME
        require(all((folder / name).read_bytes() == data for name, data in kit.items()),
                "extraction mismatch")
        all_images(folder / "firmware")
        check_csv(folder / "Example/CSV")
        if launch:
            run_kit(folder)
    print(f"PASS: {len(src)} source files, {len(expected)} kit entries, commit {revision}")
    print(assets[SUMS].decode(), end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    make = commands.add_parser("pack")
    make.add_argument("inputs", type=Path)
    make.add_argument("output", type=Path)
    check = commands.add_parser("verify")
    check.add_argument("output", type=Path)
    args = parser.parse_args()
    revision, src = snapshot()
    if args.action == "pack":
        generated = pack(args.inputs, revision, src)
        args.output.mkdir(parents=True, exist_ok=True)
        require(not any(args.output.iterdir()), "use a new or empty output folder")
        for name, data in generated.items():
            with (args.output / name).open("xb") as f:
                f.write(data)
    assets = {p.name: p.read_bytes() for p in args.output.iterdir()}
    verify(assets, revision, src, launch=(args.action == "pack" and os.name == "nt"))


if __name__ == "__main__":
    main()
