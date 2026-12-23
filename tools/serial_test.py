"""Linux CI only. Connect the unmodified Rust desktop program to QEMU via PTY.

The port is allocated here, never taken from an argument or the host port list.
Every write/erase goes to a temporary, privately generated QEMU flash file.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import tty
from qemu_test import BUILD, DESK, QEMU, LOG, check_csv, flash_exercise, require


def interact(app, path, answer, expect):
    master,slave=os.openpty()
    try:
        tty.setraw(slave)
        port=os.ttyname(slave)
        require(port.startswith("/dev/pts/") and port.rsplit("/",1)[1].isdecimal(),"not a virtual port")
        cmd=[QEMU,"-nographic","-machine","esp32","-monitor","none","-serial","stdio",
             "-drive",f"file={path.name},if=mtd,format=raw",
             "-global","driver=esp32.gpio,property=strap_mode,value=0x0f"]
        with subprocess.Popen(cmd,cwd=path.parent,stdin=master,stdout=master,stderr=subprocess.PIPE) as emulator:
            try:
                time.sleep(1)
                require(emulator.poll() is None,"emulator exited")
                run=subprocess.run([app],input=answer.format(port=port),text=True,timeout=150,
                                   stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True)
                print(run.stdout,flush=True)
                require(expect in run.stdout and "Stopped:" not in run.stdout,"serial test failed")
            finally:
                emulator.kill()
                emulator.wait(timeout=5)
                print(emulator.stderr.read().decode(errors="replace")[-500:])
    finally:
        os.close(slave)
        os.close(master)


def main():
    with tempfile.TemporaryDirectory(prefix="skydrop-serial-") as tmp:
        root=Path(tmp)
        app=shutil.copy2(DESK,root/"skydrop")
        shutil.copytree(BUILD/"firmware",root/"firmware")
        path=root/"flash.bin"
        flash_exercise(path)
        logs=path.read_bytes()[LOG:]
        interact(app,path,"1\n{port}\nINSTALL\nM\n\n0\n","Image written and verified")
        logger=(root/"firmware"/"logger.bin").read_bytes()
        require(path.read_bytes().startswith(logger),"firmware readback mismatch")
        require(path.read_bytes()[LOG:]==logs,"install overwrote logs")
        before=path.read_bytes()
        interact(app,path,"3\n{port}\nM\n\n0\n","Saved and checked")
        require(path.read_bytes()==before,"export changed flash")
        out=root/"Exports"/"Batch-001"
        check_csv(out)
        require((out/"SkyDrop-backup.bin").read_bytes()==logs,"transferred logs do not match flash")
        interact(app,path,"6\n{port}\nM\n\n\n0\n","All runs kept.")
        require(path.read_bytes()==before,"blank confirmation erased logs")
        require((root/"Exports"/"Batch-002"/"SkyDrop-backup.bin").read_bytes()==logs,
                "cancelled clear did not archive")
        print("PASS: blank confirmation preserves all runs and saves a verified backup.")
        interact(app,path,"6\n{port}\nM\n\nCLEAR ALL\n0\n","Checked empty")
        require((root/"Exports"/"Batch-003"/"SkyDrop-backup.bin").read_bytes()==logs,"failed to archive")
        require(path.read_bytes()==before[:LOG]+b"\xff"*len(logs),"incorrect erase range")
        print("PASS: virtual serial install, independent readback, export, backup and isolated log erase.")


if __name__=="__main__":
    main()
