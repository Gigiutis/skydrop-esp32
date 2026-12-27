"""Package the illustrated companion without compiling or editing the v1.0.0 kit.

From a checkout of v1.0.0-docs.1 with Python 3.10+:
  python assembly/package_docs.py pack ORIGINAL.zip dist
  python assembly/package_docs.py verify ORIGINAL.zip dist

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
ORIGINAL = "38c755b09f01ba0dc07bdc9c3296051d369319dfeffce956c333a63ae665d304"
TRIAL_SHA = "acc6875f1531cdaba19570efe1717e111a08d11f9bb137401b78371345a49994"
ROOT = "SkyDrop-v1.0.0/"
KIT = "SkyDrop-v1.0.0-Windows-x64-Illustrated.zip"
GUIDE = "SkyDrop-Illustrated-Assembly.pdf"
SHEET = "SkyDrop trial sheet.pdf"
INTRO = "READ-FIRST-Assembly.txt"
MASTER = "Assembly-source/render_assembly.py"
MANIFEST = "ASSEMBLY-SHA256SUMS.txt"
SUMS = "SHA256SUMS.txt"


def check(test, reason):
    if not test:
        raise ValueError(reason)


def sums(files):
    return "".join(f"{sha256(files[n]).hexdigest()}  {n}\n"
                   for n in sorted(files)).encode("ascii")


def original_members(path):
    check(sha256(path.read_bytes()).hexdigest() == ORIGINAL,
          "Expected the original published v1.0.0 Windows x64 ZIP")
    with ZipFile(path) as z:
        check(z.testzip() is None and len(z.namelist()) == 75, "Original ZIP integrity")
        files = {k.removeprefix(ROOT): z.read(k) for k in z.namelist() if k.startswith(ROOT)}
        check(len(files) == 75, "Original names and root folder")
        before = z.start_dir
    check(files[SUMS] == sums({k: v for k, v in files.items() if k != SUMS}),
          "Original 74-file manifest")
    firmware = {k.split("/", 1)[1]: v for k, v in files.items()
                if k.startswith("firmware/") and k.endswith(".bin")}
    check(len(firmware) == 5 and sorted(files["firmware/" + SUMS].splitlines())
          == sorted(sums(firmware).splitlines()), "Original five-image manifest")
    return files, before


def additions(files):
    extra = {GUIDE: (HERE / GUIDE).read_bytes(), SHEET: (HERE / SHEET).read_bytes(),
             INTRO: (HERE / INTRO).read_bytes(), MASTER: (HERE / "render_assembly.py").read_bytes()}
    check(sha256(extra[SHEET]).hexdigest() == TRIAL_SHA, "Original 15-trial sheet")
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
    # Store the five additions with fixed metadata for identical cross-OS output.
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
        check(len(names) == len(expected) == 80 and len(set(names)) == 80,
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
    print("PASS: 75 original members byte-identical after extraction, including both manifests.")
    print("PASS: all 80 ZIP paths, checksums, preserved compressed data and extracted contents.")
    print("PASS: original trial sheet, renderer, instructions, guide and 79-file supplement manifest.")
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
