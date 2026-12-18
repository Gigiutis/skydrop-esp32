# Xtensa runtime compatibility

This is the crates.io distribution of `xtensa-lx-rt` 0.22.0, used under its
MIT license. Its original source is [esp-hal at 2ce5ce1](https://github.com/esp-rs/esp-hal/tree/2ce5ce1487a3d4dcb7ec18177c9108b648cc5d1e/xtensa-lx-rt).
The Cargo cache metadata, redundant original manifest, changelog and
crate-local lockfile are omitted.

One patch to `src/lib.rs` backports the runtime part of
[esp-rs/esp-hal#6497](https://github.com/esp-rs/esp-hal/commit/8a70d09fe0065d5387dac82e4fbe937e95e496e1).
It keeps the complete reset routine in one assembly block. With the unpatched
runtime and Xtensa Rust 1.100, the test image linked successfully but fell
through into the exception handler instead of entering main. QEMU exposed
the failure. The HAL part of that upstream change concerns the S3 section
switch. SkyDrop uses only the original ESP32.

The 1.1.x HAL series supports older ESP32 revisions found in 32D modules.
Re-evaluate the patch and silicon support together before changing versions.
