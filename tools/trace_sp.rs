//! QEMU 9.2 plugin API v4, Windows x64, one Cortex-M vCPU per process.
//! With --cfg p6_services, record exception edges and R0 instead of MSP.
//! Loaded by QEMU only. Callbacks run on the sole TCG thread.
use std::ffi::{c_char, c_void, CStr};
use std::fs::File;
use std::io::{BufWriter, Write};
use std::ptr::null_mut;
type P = *mut c_void;
#[link(name = "kernel32")]
extern "system" {
    fn GetModuleHandleA(name: *const c_char) -> P;
    fn GetProcAddress(handle: P, name: *const c_char) -> P;
}
macro_rules! api {
    ($dll:expr,$name:ident,$ty:ty) => {{
        let sym = GetProcAddress(
            GetModuleHandleA($dll),
            concat!(stringify!($name), "\0").as_ptr().cast(),
        );
        assert!(!sym.is_null(), "missing {}", stringify!($name));
        std::mem::transmute::<P, $ty>(sym)
    }};
}
const GLIB: *const c_char = c"libglib-2.0-0.dll".as_ptr();
#[repr(C)]
struct Array {
    data: P,
    len: u32,
}
#[repr(C)]
struct Reg {
    handle: P,
    name: *const c_char,
    feature: *const c_char,
}
#[no_mangle]
pub static qemu_plugin_version: i32 = 4;
type Read = extern "C" fn(P, P) -> i32;
struct Trace {
    file: BufWriter<File>,
    registers: [P; 4],
    buf: *mut Array,
    read: Read,
    last: [u32; 4],
    pc: u32,
    count: u64,
    save: u32,
}
static mut TRACE: *mut Trace = null_mut();

unsafe extern "C" fn init(_: u64, cpu: u32) {
    assert_eq!(cpu, 0);
    let t = &mut *TRACE;
    let a = api!(
        null_mut(),
        qemu_plugin_get_registers,
        extern "C" fn() -> *mut Array
    )();
    for r in std::slice::from_raw_parts((*a).data.cast::<Reg>(), (*a).len as usize) {
        let name = CStr::from_ptr(r.name).to_str().unwrap();
        if let Some(index) = [
            "sp",
            if cfg!(p6_services) { "r0" } else { "msp" },
            "psp",
            "xpsr",
        ]
        .iter()
        .position(|s| *s == name)
        {
            t.registers[index] = r.handle
        }
    }
    assert!(t.registers.iter().all(|h| !h.is_null()));
    api!(GLIB, g_array_free, extern "C" fn(P, i32) -> P)(a.cast(), 1);
}
unsafe extern "C" fn sample(cpu: u32, addr: P) {
    assert_eq!(cpu, 0);
    let t = &mut *TRACE;
    let pc = addr as usize as u32;
    let mut state = [0; 4];
    for (dst, &reg) in state.iter_mut().zip(&t.registers) {
        (*t.buf).len = 0;
        assert_eq!((t.read)(reg, t.buf.cast()), 4);
        *dst = (*t.buf).data.cast::<u32>().read_unaligned();
    }
    state[3] &= 511;
    t.count += 1;
    // Emit both edges of the software push even when it leaves architectural PSP unchanged.
    let emit = if cfg!(p6_services) {
        state[3] != t.last[3]
    } else {
        state != t.last || pc == t.save || t.pc == t.save
    };
    if emit {
        t.file.write_all(&t.count.to_le_bytes()).unwrap();
        for v in [t.pc, pc, state[0], state[1], state[2], state[3]] {
            t.file.write_all(&v.to_le_bytes()).unwrap()
        }
        t.last = state;
    }
    t.pc = pc;
}
unsafe extern "C" fn translate(_: u64, tb: P) {
    let n = api!(
        null_mut(),
        qemu_plugin_tb_n_insns,
        extern "C" fn(P) -> usize
    )(tb);
    let insn = api!(
        null_mut(),
        qemu_plugin_tb_get_insn,
        extern "C" fn(P, usize) -> P
    );
    let addr = api!(null_mut(), qemu_plugin_insn_vaddr, extern "C" fn(P) -> u64);
    let hook = api!(
        null_mut(),
        qemu_plugin_register_vcpu_insn_exec_cb,
        extern "C" fn(P, unsafe extern "C" fn(u32, P), i32, P)
    );
    for i in 0..n {
        let op = insn(tb, i);
        hook(op, sample, 1, addr(op) as usize as P);
    }
}
unsafe extern "C" fn finish(_: u64, _: P) {
    let mut t = Box::from_raw(TRACE);
    t.file.write_all(&t.count.to_le_bytes()).unwrap();
    t.file.flush().unwrap();
    api!(GLIB, g_byte_array_free, extern "C" fn(P, i32) -> P)(t.buf.cast(), 1);
}
#[no_mangle]
unsafe extern "C" fn qemu_plugin_install(
    id: u64,
    _: P,
    argc: i32,
    argv: *const *const c_char,
) -> i32 {
    assert_eq!(argc, 2);
    let arg = |i| CStr::from_ptr(*argv.add(i)).to_str().unwrap();
    TRACE = Box::into_raw(Box::new(Trace {
        file: BufWriter::new(File::create(arg(0).strip_prefix("out=").unwrap()).unwrap()),
        save: arg(1).strip_prefix("save=").unwrap().parse().unwrap(),
        registers: [null_mut(); 4],
        read: api!(null_mut(), qemu_plugin_read_register, Read),
        buf: api!(GLIB, g_byte_array_new, extern "C" fn() -> *mut Array)(),
        last: [u32::MAX; 4],
        pc: 0,
        count: 0,
    }));
    api!(
        null_mut(),
        qemu_plugin_register_vcpu_init_cb,
        extern "C" fn(u64, unsafe extern "C" fn(u64, u32))
    )(id, init);
    api!(
        null_mut(),
        qemu_plugin_register_vcpu_tb_trans_cb,
        extern "C" fn(u64, unsafe extern "C" fn(u64, P))
    )(id, translate);
    api!(
        null_mut(),
        qemu_plugin_register_atexit_cb,
        extern "C" fn(u64, unsafe extern "C" fn(u64, P), P)
    )(id, finish, null_mut());
    0
}
