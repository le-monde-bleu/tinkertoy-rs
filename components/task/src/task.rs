//! A control block only pays for the selected components.
use tt_interfaces::Priority;
pub struct Task<S, Properties = (), IO = ()> {
    pub stack: S,
    pub properties: Properties,
    pub io: IO,
}
#[derive(Default)]
pub struct Shared {
    pub handler: usize,
}
#[derive(Default)]
pub struct Dedicated {
    pub sp: usize,
}
pub struct Recyclable<B> {
    pub sp: usize,
    pub allocation: B,
}
pub trait StackPointer {
    fn sp(&self) -> usize;
    fn save(&mut self, value: usize);
}
impl StackPointer for Dedicated {
    fn sp(&self) -> usize {
        self.sp
    }
    fn save(&mut self, value: usize) {
        self.sp = value
    }
}
impl<B> StackPointer for Recyclable<B> {
    fn sp(&self) -> usize {
        self.sp
    }
    fn save(&mut self, value: usize) {
        self.sp = value
    }
}
#[derive(Default)]
pub struct Attributes<I = u8> {
    pub id: I,
    pub priority: u8,
    pub quantum: u16,
}
impl<S, I, K> Priority for Task<S, Attributes<K>, I> {
    fn priority(&self) -> u8 {
        self.properties.priority
    }
}
/// A fallible step takes ownership, so any partial result is dropped on error.
pub trait Init<T, E> {
    fn init(self, value: T) -> Result<T, E>;
}
impl<T, E, F: FnOnce(T) -> Result<T, E>> Init<T, E> for F {
    fn init(self, value: T) -> Result<T, E> {
        self(value)
    }
}
pub struct Chain<A, B>(pub A, pub B);
impl<T, E, A: Init<T, E>, B: Init<T, E>> Init<T, E> for Chain<A, B> {
    fn init(self, value: T) -> Result<T, E> {
        self.1.init(self.0.init(value)?)
    }
}
pub trait Finalize<T> {
    fn finish(self, task: T);
}
impl<T, F: FnOnce(T)> Finalize<T> for F {
    fn finish(self, task: T) {
        self(task)
    }
}
impl<S, P, I> Task<S, P, I> {
    pub fn retire(self, io: impl Finalize<I>, props: impl Finalize<P>, stack: impl Finalize<S>) {
        io.finish(self.io);
        props.finish(self.properties);
        stack.finish(self.stack)
    }
}
/// Saved ARMv7-M frame: software saves r4-r11, then hardware stacks r0-xPSR.
#[repr(C)]
#[derive(Default)]
pub struct Frame {
    pub saved: [u32; 8],
    pub args: [u32; 4],
    pub r12: u32,
    pub lr: u32,
    pub pc: u32,
    pub xpsr: u32,
}
impl Frame {
    pub fn entry(pc: u32, exit: u32) -> Self {
        Self {
            pc: pc & !1,
            lr: exit | 1,
            xpsr: 1 << 24,
            ..Self::default()
        }
    }
}
/// IA-32 non-privilege-changing frame in Architecture/x86/Context.hpp.
/// The caller resolves the original EDX va_list into checked argument words.
#[repr(C)]
#[derive(Default)]
pub struct X86Frame {
    pub edi: u32,
    pub esi: u32,
    pub ebp: u32,
    pub esp: u32,
    pub ebx: u32,
    pub edx: u32,
    pub ecx: u32,
    pub eax: u32,
    pub eip: u32,
    pub cs: u32,
    pub eflags: u32,
}
pub struct X86Call<'a> {
    pub frame: &'a mut X86Frame,
    pub args: &'a [u32],
}
impl Call for X86Call<'_> {
    #[inline]
    fn argument(&self, n: usize) -> Option<u32> {
        if n == 0 {
            Some(self.frame.eax)
        } else {
            self.args.get(n - 1).copied()
        }
    }
    #[inline]
    fn reply(&mut self, value: u32) {
        self.frame.eax = value
    }
}
pub trait Call {
    fn argument(&self, n: usize) -> Option<u32>;
    fn reply(&mut self, value: u32);
}
impl Call for Frame {
    fn argument(&self, n: usize) -> Option<u32> {
        self.args.get(n).copied()
    }
    fn reply(&mut self, value: u32) {
        self.args[0] = value
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Request {
    Service(u8),
    Tick,
    Receive,
    Unknown,
}
pub fn identify(exception: u32, service: u32) -> Request {
    match exception {
        11 if service <= 255 => Request::Service(service as u8),
        15 => Request::Tick,
        22 => Request::Receive,
        _ => Request::Unknown,
    }
}
pub trait Mapper<C: Call> {
    type Next;
    fn route(&mut self, request: Request, context: &mut C) -> Self::Next;
}
pub fn dispatch<C: Call, M: Mapper<C>>(
    mapper: &mut M,
    context: &mut C,
    request: Request,
    common: impl FnOnce(&mut M, &mut C),
) -> M::Next {
    let next = mapper.route(request, context);
    common(mapper, context);
    next
}

/// Each injector sees the same previous context and the updated destination.
pub trait Injector<M, T> {
    fn inject(&mut self, mapper: &mut M, previous: T, next: &mut T);
}
impl<M, T, F: FnMut(&mut M, T, &mut T)> Injector<M, T> for F {
    fn inject(&mut self, m: &mut M, p: T, n: &mut T) {
        self(m, p, n)
    }
}
impl<M, T: Copy, A: Injector<M, T>, B: Injector<M, T>> Injector<M, T> for Chain<A, B> {
    fn inject(&mut self, m: &mut M, p: T, n: &mut T) {
        self.0.inject(m, p, n);
        self.1.inject(m, p, n)
    }
}
pub fn dispatch_with<C: Call, M: Mapper<C>>(
    mapper: &mut M,
    context: &mut C,
    request: Request,
    previous: M::Next,
    mut injections: impl Injector<M, M::Next>,
) -> M::Next {
    let mut next = mapper.route(request, context);
    injections.inject(mapper, previous, &mut next);
    next
}
/// Externally assigned storage remains borrowed until the task is retired.
pub struct Assigned<'a> {
    data: &'a mut [u8],
    sp: usize,
}
impl<'a> Assigned<'a> {
    pub fn build(
        data: &'a mut [u8],
        init: impl FnOnce(&mut [u8]) -> Option<usize>,
    ) -> Option<Self> {
        let sp = init(data)?;
        (sp < data.len()).then_some(Self { data, sp })
    }
}
impl StackPointer for Assigned<'_> {
    fn sp(&self) -> usize {
        self.sp
    }
    fn save(&mut self, sp: usize) {
        assert!(sp < self.data.len());
        self.sp = sp
    }
}
