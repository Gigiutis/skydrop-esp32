"""Run at repository root. Python 3.10+ standard library, cargo +esp and espflash."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
from check_images import MODES, all_images, verify

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
ESPFLASH=os.environ.get("ESPFLASH","espflash")
TARGET="xtensa-esp32-none-elf"
BUILD=Path("target")/TARGET/"release"
OUTPUT=Path("build/firmware")


def run(*args):
    print("+", *args, flush=True)
    subprocess.run(args, check=True)


def image(mode, features, example=False):
    options=["--example","qemu"] if example else []
    if features:
        options += ["--features",features]
    run("cargo","+esp","build","--locked","--release","-p","skydrop-fw",
        "-Zbuild-std=core","--target",TARGET,*options)
    elf=BUILD/("examples/qemu" if example else "skydrop-fw")
    product=(Path("build") if example else OUTPUT)/(mode+".bin")
    run(ESPFLASH,"save-image","--skip-update-check","--chip","esp32",
        "--flash-size","4mb","--flash-freq","40mhz","--flash-mode","dio",
        "--partition-table-offset","0x8000","--partition-table","board/partitions.csv",
        "--merge","--skip-padding",elf,product)
    verify(product.read_bytes(),None if example else mode)
    shutil.copyfile(elf,Path("build")/(mode+".elf"))


if __name__=="__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    version=subprocess.check_output([ESPFLASH,"--version"],text=True)
    if "4.7.0" not in version:
        sys.exit("Use espflash 4.7.0")
    for name,features in MODES.items():
        image(name,features)
    all_images(OUTPUT,write=True)
    if "--qemu" in sys.argv:
        image("qemu-check","",True)
