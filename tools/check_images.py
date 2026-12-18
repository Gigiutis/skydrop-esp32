"""Independent, offline checks of each merged classic ESP32 image."""
from hashlib import md5, sha256
from pathlib import Path
from struct import pack, unpack_from
import sys

MODES = {"logger": "", "bench-plus": "bench", "bench-minus": "bench,minus",
         "auto-plus": "servo", "auto-minus": "servo,minus"}
APP = 0x10000
LOG = 0x100000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def table():
    def part(kind, address, size, name):
        return pack("<HBBII16sI", 0x50AA, kind, 0, address, size, name, 0)
    data = part(0, APP, LOG-APP, b"factory") + part(0x40, LOG, 0x300000, b"skydrop")
    return (data + b"\xeb\xeb" + b"\xff"*14 + md5(data).digest()).ljust(4096, b"\xff")


def check_image(raw, start, limit):
    magic, count, spi, size, entry = unpack_from("<BBBBI", raw, start)
    require((magic, spi, size) == (0xE9, 2, 0x20), "wrong ESP header, DIO or flash geometry")
    require(1 <= count <= 16 and raw[start+23] == 1, "bad segment count or missing SHA-256")
    require(unpack_from("<H",raw,start+12)[0] == 0, "wrong chip")
    require(unpack_from("<H",raw,start+15)[0] == 0, "excludes earlier ESP32 revisions")
    pos = start + 24
    checksum = 0xef
    contains_entry = False
    for _ in range(count):
        address, length = unpack_from("<II", raw, pos)
        pos += 8
        require(length % 4 == 0 and pos + length <= limit, "invalid segment range")
        contains_entry |= address <= entry < address + length and address >= 0x40000000
        for byte in raw[pos:pos+length]:
            checksum ^= byte
        pos += length
    require(contains_entry, "entry point outside executable image")
    pos |= 15
    require(pos+33 <= limit and raw[pos] == checksum, "bad XOR checksum")
    pos += 1
    require(raw[pos:pos+32] == sha256(raw[start:pos]).digest(), "bad appended SHA-256")
    return pos+32


def verify(raw, mode):
    require(APP+288 < len(raw) <= LOG and len(raw) % 4 == 0, "overlap or truncated binary")
    require(raw[:0x1000] == b"\xff"*0x1000, "merged offset must be 0")
    end = check_image(raw, 0x1000, 0x8000)
    require(raw[end:0x8000] == b"\xff"*(0x8000-end), "bootloader padding")
    require(raw[0x8000:0x9000] == table(), "partition location, geometry or MD5")
    require(raw[0x9000:APP] == b"\xff"*(APP-0x9000), "unexpected partition data")
    require(check_image(raw, APP, len(raw)) == len(raw), "unexpected trailing padding")
    require(raw[APP+32:APP+36] == b"\x32\x54\xcd\xab", "app descriptor")
    if mode:
        actual = raw[APP+80:APP+112].split(b"\0")[0].decode("ascii")
        require(actual == "skydrop-"+mode, f"incorrect mode: {actual}")
    return sha256(raw).hexdigest()


def all_images(folder, write=False):
    records = []
    for mode in MODES:
        name = mode+".bin"
        raw = (folder/name).read_bytes()
        digest = verify(raw, mode)
        records.append(f"{digest}  {name}\n")
        print(f"{name}  {len(raw)} bytes  {digest}")
    manifest = folder/"SHA256SUMS.txt"
    if write:
        manifest.write_text("".join(records), encoding="ascii", newline="\n")
    require(manifest.read_text(encoding="ascii") == "".join(records), "incorrect SHA256SUMS")
    require(len(set(r[:64] for r in records)) == len(MODES), "duplicate images")


if __name__ == "__main__":
    all_images(Path(sys.argv[1]) if len(sys.argv)>1 else Path("firmware"))
