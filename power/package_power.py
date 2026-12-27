"""Append only the new power supplement to the v1.0.0-docs.1 illustrated kit.

From a checkout of v1.0.0-docs.2 with Python 3.10+:
  python power/package_power.py pack ORIGINAL.zip dist
  python power/package_power.py verify ORIGINAL.zip dist

The optional last argument is a NEW directory to hold an extracted kit for
the original Windows test, e.g. python tools/kit_test.py unpack/SkyDrop-v1.0.0
"""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_STORED

HERE = Path(__file__).resolve().parent
ORIGINAL = "5fe7a06c4ca7d536ba4f5b999d18be5a9c876a47cd03bd4e07086693eab7c660"
ROOT = "SkyDrop-v1.0.0/"
KIT = "SkyDrop-v1.0.0-Windows-x64-Illustrated-Power.zip"
GUIDE = "SkyDrop-Power-Options.pdf"
MASTER = "Power-source/render_power.py"
MANIFEST = "POWER-SHA256SUMS.txt"
PREVIOUS = "ASSEMBLY-SHA256SUMS.txt"
SUMS = "SHA256SUMS.txt"


def check(test, reason):
    if not test:
        raise ValueError(reason)


def sums(files):
    return "".join(f"{sha256(files[n]).hexdigest()}  {n}\n"
                   for n in sorted(files)).encode("ascii")


def original_members(path):
    check(sha256(path.read_bytes()).hexdigest() == ORIGINAL,
          "Expected the published v1.0.0-docs.1 illustrated Windows x64 ZIP")
    with ZipFile(path) as z:
        check(z.testzip() is None and len(z.namelist()) == 80, "Original ZIP integrity")
        files = {k.removeprefix(ROOT): z.read(k) for k in z.namelist() if k.startswith(ROOT)}
        check(len(files) == 80, "Original names and root folder")
        before = z.start_dir
    check(files[PREVIOUS] == sums({k: v for k, v in files.items() if k != PREVIOUS}),
          "Illustrated kit manifest")
    legacy = {n: data for n, data in files.items() if n not in {
        PREVIOUS, "SkyDrop-Illustrated-Assembly.pdf", "SkyDrop trial sheet.pdf",
        "READ-FIRST-Assembly.txt", "Assembly-source/render_assembly.py", SUMS}}
    check(len(legacy) == 74 and files[SUMS] == sums(legacy), "v1.0.0 manifest")
    firmware = {k.split("/", 1)[1]: v for k, v in files.items()
                if k.startswith("firmware/") and k.endswith(".bin")}
    check(len(firmware) == 5 and sorted(files["firmware/" + SUMS].splitlines())
          == sorted(sums(firmware).splitlines()), "Original five-image manifest")
    return files, before


def additions(files):
    extra = {GUIDE: (HERE / GUIDE).read_bytes(), MASTER: (HERE / "render_power.py").read_bytes()}
    check(extra[GUIDE].startswith(b"%PDF-") and extra[GUIDE].rstrip().endswith(b"%%EOF"),
          "Guide is incomplete")
    extra[MANIFEST] = sums(files | extra)
    check(not set(extra).intersection(files), "Name collision")
    return extra


def pack(original, dest, extra):
    dest.mkdir(parents=True, exist_ok=True)
    check(not list(dest.iterdir()), "Use an empty output folder")
    kit = dest / KIT
    shutil.copyfile(original, kit)
    # Keep the original local file headers and compressed data verbatim.
    # Store the three additions with fixed metadata for identical cross-OS output.
    with ZipFile(kit, "a") as z:
        for name, data in sorted(extra.items()):
            header = ZipInfo(ROOT + name, (2026, 12, 27, 0, 0, 0))
            header.create_system = 3
            header.external_attr = 0o100644 << 16
            z.writestr(header, data, compress_type=ZIP_STORED)
    (dest / GUIDE).write_bytes(extra[GUIDE])
    (dest / SUMS).write_bytes(sums({KIT: kit.read_bytes(), GUIDE: extra[GUIDE]}))


def verify(original, dest, files, before, extra, extracted):
    check({x.name for x in dest.iterdir()} == {KIT, GUIDE, SUMS}, "Release file set")
    kit = dest / KIT
    raw = kit.read_bytes()
    check(raw[:before] == original.read_bytes()[:before], "Original compressed entries changed")
    check((dest / GUIDE).read_bytes() == extra[GUIDE], "Standalone PDF differs")
    check((dest / SUMS).read_bytes() == sums({KIT: raw, GUIDE: extra[GUIDE]}),
          "Public release checksums")
    expected = files | extra
    extracted.mkdir(parents=True, exist_ok=False)
    with ZipFile(kit) as z:
        names = z.namelist()
        check(len(names) == len(expected) == 83 and len(set(names)) == 83,
              "Missing or duplicate paths")
        check(set(names) == {ROOT + n for n in expected}, "Unexpected ZIP member")
        check(z.testzip() is None, "ZIP CRC failure")
        for name, data in expected.items():
            check(z.read(ROOT + name) == data, "Content mismatch in " + name)
        z.extractall(extracted)
    found = {p.relative_to(extracted).as_posix() for p in extracted.rglob("*") if p.is_file()}
    check(found == set(names), "Extracted file set mismatch")
    for name, data in expected.items():
        check((extracted / ROOT / name).read_bytes() == data, "Extraction changed " + name)
    print("PASS: 80 prior members byte-identical after extraction, including all three manifests.")
    print("PASS: all 83 ZIP paths, checksums, preserved compressed data and extracted contents.")
    print("PASS: new two-page PDF, its editable source and 82-file checksum manifest.")
    print((dest / SUMS).read_text(encoding="ascii"), end="")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("pack", "verify"))
    cli.add_argument("original", type=Path)
    cli.add_argument("dest", type=Path)
    cli.add_argument("extracted", nargs="?", type=Path)
    args = cli.parse_args()
    files, before = original_members(args.original)
    extra = additions(files)
    if args.action == "pack":
        pack(args.original, args.dest, extra)
    with tempfile.TemporaryDirectory(prefix="SkyDrop-verify-") as tmp:
        verify(args.original, args.dest, files, before, extra,
               args.extracted or Path(tmp) / "extracted")


if __name__ == "__main__":
    main()
