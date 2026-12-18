use esp_hal::{Blocking, delay::Delay, i2c::master::I2c};
use skydrop::imu::{ADDRESS, CONFIG, Decoder, Fault, Reading};

type Bus<'d> = I2c<'d, Blocking>;

fn registers<const N: usize>(bus: &mut Bus<'_>, addr: u8) -> Result<[u8; N], Fault> {
    let mut buf = [0; N];
    bus.write_read(ADDRESS, &[addr], &mut buf)
        .map_err(|_| Fault::Bus)?;
    Ok(buf)
}

fn verify(bus: &mut Bus<'_>) -> Result<(), Fault> {
    if registers::<1>(bus, 0x75)? != [0x68]
        || registers::<2>(bus, 0x6b)? != [1, 0]
        || registers::<4>(bus, 0x19)? != CONFIG
        || registers::<2>(bus, 0x37)? != [0, 1]
    {
        Err(Fault::Config)
    } else {
        Ok(())
    }
}

pub fn init(bus: &mut Bus<'_>) -> Result<(), Fault> {
    let delay = Delay::new();
    delay.delay_millis(150);
    if registers::<1>(bus, 0x75)? != [0x68] {
        return Err(Fault::Config);
    }
    bus.write(ADDRESS, &[0x6b, 0x80]).map_err(|_| Fault::Bus)?;
    delay.delay_millis(150);
    bus.write(ADDRESS, &[0x6b, 1, 0]).map_err(|_| Fault::Bus)?;
    delay.delay_millis(100);
    let [divider, filter, gyro, accel] = CONFIG;
    bus.write(ADDRESS, &[0x19, divider, filter, gyro, accel])
        .map_err(|_| Fault::Bus)?;
    // Each INT_STATUS read clears DATA_RDY. The INT pin is not needed.
    bus.write(ADDRESS, &[0x37, 0, 1]).map_err(|_| Fault::Bus)?;
    delay.delay_millis(100);
    verify(bus)
}

pub fn read(bus: &mut Bus<'_>, decoder: &mut Decoder, check: bool) -> Reading {
    if check {
        verify(bus)?;
    }
    decoder.decode(registers(bus, 0x3a)?)
}
