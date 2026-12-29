//! QEMU 9.2 plugin API v4, Windows x64, one Cortex-M vCPU per process.
//! Loaded by QEMU only. Callbacks run on the sole TCG thread.
use std::ffi::{c_char, c_void};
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
// Only UART1 DR accesses count; runs are separate from host RTT trials.
#[no_mangle]
pub static qemu_plugin_version: i32 = 4;
static mut FILE: Option<BufWriter<File>> = None;
static mut INSNS: u64 = 0;
static mut STORE: Option<extern "C" fn(u32) -> bool> = None;

unsafe extern "C" fn sample(cpu: u32, _: P) {
    assert_eq!(cpu, 0);
    INSNS += 1;
}
unsafe extern "C" fn memory(_: u32, info: u32, addr: u64, _: P) {
    if addr == 0x4000d000 {
        let i = INSNS;
        let flag = STORE.unwrap()(info) as u8;
        writeln!(
            (*std::ptr::addr_of_mut!(FILE)).as_mut().unwrap(),
            "{i} {flag}"
        )
        .unwrap();
    }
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
    let mem = api!(
        null_mut(),
        qemu_plugin_register_vcpu_mem_cb,
        extern "C" fn(P, unsafe extern "C" fn(u32, u32, u64, P), i32, i32, P)
    );
    let hook = api!(
        null_mut(),
        qemu_plugin_register_vcpu_insn_exec_cb,
        extern "C" fn(P, unsafe extern "C" fn(u32, P), i32, P)
    );
    for i in 0..n {
        let op = insn(tb, i);
        hook(op, sample, 0, null_mut());
        mem(op, memory, 0, 3, null_mut());
    }
}
unsafe extern "C" fn finish(_: u64, _: P) {
    (*std::ptr::addr_of_mut!(FILE))
        .take()
        .unwrap()
        .flush()
        .unwrap();
}
#[no_mangle]
pub unsafe extern "C" fn qemu_plugin_install(
    id: u64,
    _: P,
    _: i32,
    _: *const *const c_char,
) -> i32 {
    FILE = Some(BufWriter::new(File::create("io.txt").unwrap()));
    STORE = Some(api!(
        null_mut(),
        qemu_plugin_mem_is_store,
        extern "C" fn(u32) -> bool
    ));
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
