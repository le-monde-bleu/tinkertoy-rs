#![forbid(unsafe_code)]
#[path = "../platforms/bounds.rs"]
mod bounds;
#[path = "../platforms/host.rs"]
mod host;
#[path = "../platforms/io.rs"]
mod io;
use io::Serial;
#[test]
fn mask_preserves_input() {
    let mut port = host::Port::default();
    port.inject(&[0, 255]);
    assert!(!port.pending());
    port.rx_irq(true);
    assert!(port.pending());
    assert_eq!(port.read(), Some(0));
    port.rx_irq(false);
    port.inject(&[42]);
    assert!(!port.pending());
    port.rx_irq(true);
    while let Some(b) = port.read() {
        port.write(&[b]);
    }
    assert_eq!(port.output, [255, 42]);
    assert!(!port.pending());
}
#[test]
fn exception_frames_fit_one_stack() {
    use tinkertoy_rs::task::{Frame, X86Frame};
    for (size, header, frame, alignment) in [
        (1024, 16, core::mem::size_of::<Frame>(), 8),
        (4096, 0, core::mem::size_of::<X86Frame>(), 4),
    ] {
        let base = 0x20001000;
        for id in 0..4 {
            let low = base + (size + header) * id;
            for sp in low - 64..=low + size + 64 {
                let expected = sp >= low && sp + frame <= low + size && sp % alignment == 0;
                assert_eq!(bounds::fits(sp, low, size, frame, alignment), expected);
            }
        }
        assert!(!bounds::fits(
            usize::MAX - 7,
            usize::MAX - 7,
            size,
            frame,
            alignment
        ));
        assert!(!bounds::fits(base, base, frame - 1, frame, alignment));
        assert!(!bounds::fits(base, base, size, frame, 0));
    }
}

#[path = "../platforms/irq.rs"]
mod irq;
#[test]
fn only_wired_lines_reach_services() {
    use irq::{decode, Cause::*};
    for vector in 0..=255 {
        assert_eq!(
            decode::<11, 15, 22>(vector),
            match vector {
                11 => Service,
                15 => Tick,
                22 => Receive,
                _ => Fault,
            }
        );
        assert_eq!(
            decode::<255, 32, 36>(vector),
            match vector {
                255 => Service,
                32 => Tick,
                36 => Receive,
                _ => Fault,
            }
        );
    }
}
