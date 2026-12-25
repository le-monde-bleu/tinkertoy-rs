// Closed R36 choices. Guard selection is reserved to the checked package.
macro_rules! book {
    (free_list) => { FreeList<4> };
    (fixed) => { Fixed<SLOT> };
    (fast) => { Fast<SLOT> };
    (bounded) => { Bounded<SLOT,false> };
    (bounded_fast) => { Bounded<SLOT,true> };
    (buddy) => { Buddy<1> };
}

macro_rules! new_book {
    (free_list) => {
        BookType::new(4 * SLOT)
    };
    (buddy) => {
        BookType::new(SLOT, 4)
    };
    ($other:ident) => {
        BookType::new(4)
    };
}
macro_rules! align_type {
    (constant,$n:tt) => { Constant<$n> };
    (exact,0) => { Exact };
    (power_of_two,0) => { PowerOfTwo };
}

macro_rules! props {
    (none) => { () };
    (id) => { u8 };
    (level) => { Fields<(),u8> };
    (fields) => { Fields<u8,u8> };
    (wide) => { Fields<u32,u32> };
    (packed) => { tinkertoy_rs::attributes::Packed };
    (state) => { scheduler::State };
    (attributes) => { task::Attributes };
}

macro_rules! queue_type {
    (fifo) => { Fifo<4> };
    (lazy) => { Lazy<4,L,Levels> };
    (linked) => { scheduler::Linked<4,L> };
    (sparse) => { Sparse<fn(usize)->Box<dyn Policy>> };
}

macro_rules! new_queue {
    (fifo,drop) => {
        Fifo::default()
    };
    (lazy,drop) => {
        Lazy::new(Levels)
    };
    (linked,drop) => {
        scheduler::Linked::default()
    };
    (sparse,drop) => {
        Sparse::new(factory as fn(usize) -> Box<dyn Policy>)
    };
    (sparse,retain) => {
        Sparse::retained(factory as fn(usize) -> Box<dyn Policy>)
    };
}

macro_rules! rules {
    (round_robin) => {
        RoundRobin
    };
    (feedback) => {
        Feedback
    };
}

macro_rules! rank {
    (1) => {
        ()
    };
    ($other:tt) => {
        usize
    };
}

macro_rules! clock_type {
    (0) => {
        ()
    };
    ($other:tt) => {
        u16
    };
}

macro_rules! budget {
    (0) => {
        ()
    };
    ($n:tt) => {
        $n
    };
}

macro_rules! on_tick {
    (ignore) => { Ignore };
    (rotate) => { Rotate };
    (standard) => { Standard };
    (countdown) => { Countdown<Standard> };
}

macro_rules! checked {
    (checked) => {
        true
    };
    (frame) => {
        false
    };
}

macro_rules! counted {
    (count) => {
        true
    };
    (drop) => {
        false
    };
}

macro_rules! kill {
    (kill) => {
        true
    };
    (terminate) => {
        false
    };
}

macro_rules! lifecycle {
    (memory: $book:ident, $align:ident($a:tt),
     ready: $queue:ident, $ret:ident, $levels:tt, $rules:ident, $pre:literal,
     events: $create:ident, $wake:ident, $priority:ident, $own:ident, $tick:ident($q:tt),
     task: $props:ident, $init:ident, $finish:ident, $exit:ident $(,)?) => {
        const L: usize = $levels;
        const PRE: bool = $pre;
        const CHECKED: bool = checked!($init);
        const COUNTED: bool = counted!($finish);
        const KILL: bool = kill!($exit);
        const TICKS: usize = if $q == 0 { 1 } else { $q };

        // Shape constraints only. These do not authorize removal of checks.
        const _: () = {
            assert!(L >= 1 && L <= 4, "levels outside 1..4");
            assert!(matches!($a, 0 | 2 | 4 | 8 | 16 | 32 | 64)
                && ($a != 0) == matches!(Alignment::$align, Alignment::constant),
                "invalid alignment");
            assert!(!matches!(QueueKind::$queue, QueueKind::fifo) || L == 1,
                "fifo requires one level");
            assert!(matches!(QueueKind::$queue, QueueKind::sparse) == cfg!(feature="alloc"),
                "sparse requires exactly one heap");
            let timed = matches!(TickKind::$tick, TickKind::countdown | TickKind::standard);
            assert!($q <= 16 && ($q > 0) == timed, "invalid quantum");
            assert!(!matches!(PolicyKind::$rules, PolicyKind::feedback) || (L > 1 && timed),
                "feedback requires multiple levels and budget");
            let _ = (OnCreate::$create, OnWake::$wake, OnPriority::$priority, OnSelf::$own);
        };

        type Props = props!($props);
        type BookType = book!($book);
        #[cfg(n6_omit_ready)]
        type ReadyQueue = queue_type!($queue);
        #[cfg(n6_omit_book)]
        type StackBook = BookType;
        #[cfg(not(n6_omit_book))]
        type StackBook = guards::CheckedBook<BookType, 4>;
        #[cfg(not(n6_omit_ready))]
        type ReadyQueue = guards::CheckedReady<queue_type!($queue), 4, L>;
        type Engine = Multi<4, L, PRE, rules!($rules), ReadyQueue, rank!($levels), clock_type!($q)>;
        tinkertoy_rs::schedule_profile!(Routes {
            Create => $create, Wake => $wake, Priority => $priority, SelfPriority => $own,
            Tick => on_tick!($tick), Block => Standard, Yield => Standard,
            Terminate => Standard, Kill => Keep
        });
        type Tasks = Controller<
            StackBook, align_type!($align, $a),
            4, L, PRE, Assembler<Engine, Routes>, Props
        >;
        struct System;
        impl crate::assembly::Assemble for System {
            type Product = Tasks;
            fn assemble() -> Tasks {
                #[cfg(n6_omit_book)]
                let book = new_book!($book);
                #[cfg(not(n6_omit_book))]
                let book = guards::CheckedBook::new(new_book!($book), 4 * SLOT, 8);
                let stacks = Allocator::new(book);
                #[cfg(n6_omit_ready)]
                let ready = new_queue!($queue, $ret);
                #[cfg(not(n6_omit_ready))]
                let ready = ReadyQueue::new(new_queue!($queue, $ret));
                let engine = Engine::fresh(budget!($q), rules!($rules), ready);
                Tasks::from_fresh(stacks, engine.profile())
            }
        }
    };
}
#[allow(non_camel_case_types)]
enum Alignment {
    exact,
    constant,
    power_of_two,
}
#[allow(non_camel_case_types)]
enum QueueKind {
    fifo,
    lazy,
    linked,
    sparse,
}
#[allow(non_camel_case_types)]
enum TickKind {
    ignore,
    rotate,
    standard,
    countdown,
}
#[allow(non_camel_case_types)]
enum PolicyKind {
    round_robin,
    feedback,
}
enum OnCreate {
    Standard,
    Higher,
    Keep,
}
enum OnWake {
    Standard,
    Balance,
    Keep,
}
enum OnPriority {
    Standard,
    Keep,
}
enum OnSelf {
    Standard,
    Balance,
}
