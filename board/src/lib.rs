#![no_std]
//! Classic ESP32 flash adapter. Both the real application and the separate
//! QEMU exercise use the same storage peripheral, range checks and journal.
use embedded_storage::nor_flash::{NorFlash, ReadNorFlash};
use esp_storage::FlashStorage;
use skydrop::journal::{self, BASE, END, Error, Flash, PAGE};

pub struct Storage<'d>(FlashStorage<'d>);

impl<'d> Storage<'d> {
    pub fn attach(flash: esp_hal::peripherals::FLASH<'d>) -> Result<(Self, u32), Error> {
        if esp_hal::efuse::flash_encryption() {
            return Err(Error::Layout);
        }
        // esp-storage 0.9 reports the *image header* size. Independently check
        // the JEDEC identity cached by the second-stage bootloader in ROM RAM.
        unsafe extern "C" {
            static g_rom_flashchip: u32;
        }
        // SAFETY: ESP32 ROM ABI, first aligned field is device_id. It is
        // initialized by the bootloader. No second core or driver writes it here.
        let id = unsafe { core::ptr::read_volatile(&raw const g_rom_flashchip) };
        let density = journal::physical_size(id).ok_or(Error::Size)?;
        let driver = FlashStorage::new(flash);
        if driver.capacity() != END as usize {
            return Err(Error::Size);
        }
        Ok((Self(driver), density))
    }
}

impl Flash for Storage<'_> {
    fn read(&mut self, addr: u32, buf: &mut [u8]) -> Result<(), Error> {
        self.0.read(addr, buf).map_err(|_| Error::Io)
    }
    fn program(&mut self, addr: u32, page: &[u8; PAGE]) -> Result<(), Error> {
        if !(BASE..=END - PAGE as u32).contains(&addr) || !addr.is_multiple_of(PAGE as u32) {
            return Err(Error::Limit);
        }
        // NorFlash::write only programs erased bits. Do not use Storage::write,
        // which would perform a sector read/erase/modify cycle.
        self.0.write(addr, page).map_err(|_| Error::Io)
    }
}
