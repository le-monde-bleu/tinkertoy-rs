#![no_std]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}

#[cfg(local)]
#[allow(dead_code, unused_imports)]
#[path = "../sampler.rs"]
mod sampler;

#[cfg(any(local, domain))]
#[no_mangle]
pub extern "C" fn step(input: u32) -> u32 {
    use tinkertoy_rs::request::Rule;
    #[cfg(local)]
    type Id = sampler::Local;
    #[cfg(domain)]
    type Id = tinkertoy_rs::request::Tagged;
    let mut a = Id::default();
    let mut b = Id::default();
    let key = a.begin().unwrap();
    let other = b.begin().unwrap();
    b.accept(if input & 1 == 0 { other } else { key }) as u32
}

#[cfg(any(borrow, cell))]
#[no_mangle]
pub extern "C" fn step(input: u32) -> u32 {
    #[inline(never)]
    fn write(buf: &mut [u8; 8], x: u8) {
        buf[0] = x;
        buf[7] = x.wrapping_add(1)
    }
    let mut bytes = [0u8; 8];
    #[cfg(borrow)]
    write(core::hint::black_box(&mut bytes), input as u8);
    #[cfg(cell)]
    {
        let cell = core::cell::RefCell::new(&mut bytes);
        let Ok(mut b) = core::hint::black_box(&cell).try_borrow_mut() else {
            return 255;
        };
        write(&mut b, input as u8);
    }
    (bytes[0] ^ bytes[7]) as u32
}
