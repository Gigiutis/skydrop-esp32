"""Collect Rust package information and bundled license texts for the kit."""
from collections import defaultdict
import json
from pathlib import Path
import subprocess
import sys


def main(out):
    result = subprocess.check_output([
        "cargo", "+1.100.1", "metadata", "--locked", "--format-version", "1", "--all-features"
    ])
    packages = json.loads(result)["packages"]
    index = [
        "SkyDrop    /    Third-party notices",
        "",
        "Inventory from the locked Rust workspace, including build-only and",
        "target-specific dependencies. Inclusion does not imply that every",
        "listed package is linked into every image. Sources for each version",
        "are available at https://crates.io/crates/NAME/VERSION.",
        "",
        "The patched Xtensa runtime is in source/vendor/xtensa-lx-rt.",
        "Inter font terms are in source/docs/Inter-OFL.txt.",
        "Rust standard library: https://www.rust-lang.org/policies/licenses",
        "Image generation: espflash 4.7.0 and the ESP-IDF bootloader.",
        "https://github.com/esp-rs/espflash",
        "https://github.com/espressif/esp-idf/blob/master/LICENSE",
        "",
    ]
    texts = defaultdict(list)
    for pkg in sorted(packages, key=lambda x: (x["name"], x["version"])):
        if pkg["source"] is None and pkg["name"].startswith("skydrop"):
            continue
        label = f"{pkg['name']} {pkg['version']}"
        root = Path(pkg["manifest_path"]).parent
        paths = {p for p in root.iterdir() if p.name.upper().startswith(
            ("LICENSE", "LICENCE", "COPYING", "NOTICE", "UNLICENSE", "COPYRIGHT"))}
        if pkg.get("license_file"):
            paths.add(root / pkg["license_file"])
        found = False
        for p in sorted(paths):
            if p.is_file() and p.resolve().is_relative_to(root.resolve()):
                body = p.read_text(encoding="utf-8-sig", errors="replace").strip()
                if body:
                    texts[body].append(f"{label} / {p.name}")
                    found = True
        suffix = "" if found else "  (see upstream source)"
        index.append(f"{label}    {pkg.get('license') or 'see license file'}{suffix}")
    for body, names in texts.items():
        index.extend(["", "=" * 72, *names, "", body])
    if not texts or not any("espflash " in p for p in index):
        raise RuntimeError("dependency metadata missing")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(index) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(packages)} workspace packages, {len(texts)} distinct notice texts")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
