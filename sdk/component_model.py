"""Compile closed component choices to static Rust bindings."""

SCHEMA = {
    "memory": {
        "heap": ("none", "free_list", "buddy", "bitmap"),
        "allocator": ("free_list", "fixed", "fast", "bounded", "bounded_fast", "buddy"),
        "alignment": ("exact", "constant", "power_of_two"),
        "align_bytes": (0, 2, 4, 8, 16, 32, 64),
    },
    "scheduler": {
        "levels": (1, 2, 3, 4),
        "queue": ("linked", "fifo", "lazy", "sparse"),
        "retention": ("drop", "retain"),
        "policy": ("round_robin", "feedback"),
        "preempt": (True, False),
        "create": ("standard", "higher", "keep"),
        "wake": ("standard", "balance", "keep"),
        "priority": ("standard", "keep"),
        "self_priority": ("standard", "balance"),
        "tick": ("ignore", "rotate", "standard", "countdown"),
        "quantum": tuple(range(17)),
    },
    "lifecycle": {
        "properties": (
            "none",
            "id",
            "level",
            "fields",
            "wide",
            "packed",
            "state",
            "attributes",
        ),
        "initializer": ("frame", "checked"),
        "finalizer": ("drop", "count"),
        "exit": ("terminate", "kill"),
    },
}


def validate(c):
    if set(c) != {"role", *SCHEMA}:
        raise ValueError("expected role, memory, scheduler and lifecycle")
    for section, fields in SCHEMA.items():
        values = c[section]
        if not isinstance(values, dict) or values.keys() != fields.keys():
            raise ValueError(f"{section}: expected {', '.join(fields)}")
        for k, choices in fields.items():
            v = values[k]
            if type(v) is not type(choices[0]) or v not in choices:
                raise ValueError(f"{section}.{k}: expected {choices}")
    m, s = c["memory"], c["scheduler"]
    if (m["alignment"] == "constant") != bool(m["align_bytes"]):
        raise ValueError("memory.align_bytes must be positive exactly for constant")
    if s["queue"] == "fifo" and s["levels"] != 1:
        raise ValueError("scheduler.queue=fifo requires levels=1")
    if s["queue"] != "sparse" and s["retention"] != "drop":
        raise ValueError("retention=retain requires sparse")
    timed = s["tick"] in ("standard", "countdown")
    if timed != bool(s["quantum"]):
        raise ValueError("positive quantum required exactly for standard or countdown")
    if s["policy"] == "feedback" and (not timed or s["levels"] == 1):
        raise ValueError("feedback requires multiple levels and a budget")
    if (s["queue"] == "sparse") != (m["heap"] != "none"):
        raise ValueError("only sparse requires a heap")


def components(c, platform):
    """One provider per capability. A state owner may delegate operations."""
    nodes = []

    def add(
        port,
        name,
        requires=(),
        state=(),
        contracts=(),
        resources=None,
        lifecycle="static",
    ):
        nodes.append(
            dict(
                provides=port,
                implementation=name,
                requires=list(requires),
                state=list(state),
                contracts=list(contracts),
                resources=resources or {},
                lifecycle=lifecycle,
            )
        )

    role = c["role"]
    add(
        "machine",
        platform,
        state=["frames", "interrupts"],
        contracts=["validate saved frame"],
        lifecycle="boot",
    )
    if role == "lifecycle":
        m, s, t = c["memory"], c["scheduler"], c["lifecycle"]
        add("alignment", m["alignment"], resources={"multiple": m["align_bytes"]})
        add(
            "allocator",
            m["allocator"],
            ["alignment", "machine"],
            ["stack blocks"],
            ["exclusive until retirement"],
            dict(slots=4, slot_bytes=1024 if platform == "arm" else 4096),
            "allocate/free",
        )
        heap = m["heap"] != "none"
        if heap:
            add(
                "heap",
                m["heap"],
                ["machine"],
                ["heap blocks"],
                ["8 byte alignment", "mask interrupts"],
                dict(bytes=1024, records=20),
                "allocate/free",
            )
        add(
            "queue",
            s["queue"],
            ["heap"] if heap else [],
            state=["ready ids"],
            contracts=["only ready tasks"],
            resources=dict(levels=s["levels"], heap=s["queue"] == "sparse"),
            lifecycle=s["retention"],
        )
        events = ["create", "wake", "tick", "priority", "self_priority"]
        for event in events:
            add(event, s[event], ["queue"], lifecycle="dispatch")
        add(
            "scheduler",
            s["policy"],
            events,
            ["running", "rank", "budget"],
            ["unique running task"],
            dict(preempt=s["preempt"], quantum=s["quantum"]),
            "dispatch",
        )
        add(
            "properties",
            t["properties"],
            ["scheduler"],
            ["task metadata"],
            ["scheduler owns rank"],
            lifecycle="mirror",
        )
        add(
            "initializer",
            t["initializer"],
            ["properties", "allocator"],
            contracts=["rollback before publish"],
            lifecycle="create",
        )
        add(
            "finalizer",
            t["finalizer"],
            ["properties"],
            contracts=["once after removal"],
            lifecycle="retire",
        )
        add(
            "controller",
            t["exit"],
            ["initializer", "finalizer", "scheduler"],
            ["live slots"],
            ["vacant before free"],
            lifecycle="create/retire",
        )
        required = ["controller"]
    else:
        if role == "edge":
            c = dict(c, buffers=c["clients"], shared=c["clients"] > 1)
        deps = {"controller": ["scheduler"], "protocol": ["queue", "pool"]}
        required = []
        for field, value in c.items():
            if field in ("role", "backends", "backend", "buffers", "shared"):
                continue
            required.append(field)
            external = c.get("backends", {}).get(field) or (
                c.get("backend") if field == "pool" else None
            )
            resources = (
                {x: c[x] for x in ("buffers", "shared") if x in c}
                if field == "protocol"
                else {}
            )
            add(
                field,
                value,
                deps.get(field, ()),
                [] if field == "formatter" else [field],
                (
                    ["tag overlapping clients"]
                    if field == "protocol"
                    else ["Rust interface"]
                ),
                resources,
                "service",
            )
            if external is not None:
                nodes[-1]["path"] = external
    add("application", role, ["machine", *required], lifecycle="run")
    verify(nodes)
    return nodes


def verify(nodes):
    ports, owned = set(), set()
    for node in nodes:
        if node["provides"] in ports or owned.intersection(node["state"]):
            raise ValueError("duplicate provider or state owner")
        ports.add(node["provides"])
        owned.update(node["state"])
    for node in nodes:
        missing = set(node["requires"]) - ports
        if missing:
            raise ValueError(f"missing providers: {sorted(missing)}")
    graph = {node["provides"]: node for node in nodes}
    if "protocol" in graph:
        node = graph["protocol"]
        r = node["resources"]
        if r["shared"] and r["buffers"] > 1 and node["implementation"] != "Tagged":
            raise ValueError(
                "sampler.protocol: overlapping clients require wire tags (Tagged)"
            )
    pending = set(ports)
    while pending:
        ready = {
            name for name in pending if pending.isdisjoint(graph[name]["requires"])
        }
        if not ready:
            raise ValueError(f"dependency cycle: {sorted(pending)}")
        pending -= ready


def generate(nodes, guards=()):
    impl = {x["provides"]: x["implementation"] for x in nodes}
    res = {x["provides"]: x["resources"] for x in nodes}
    book, args = {
        "free_list": ("FreeList<4>", "4*SLOT"),
        "fixed": ("Fixed<SLOT>", "4"),
        "fast": ("Fast<SLOT>", "4"),
        "bounded": ("Bounded<SLOT,false>", "4"),
        "bounded_fast": ("Bounded<SLOT,true>", "4"),
        "buddy": ("Buddy<1>", "SLOT,4"),
    }[impl["allocator"]]
    align = {
        "exact": "Exact",
        "power_of_two": "PowerOfTwo",
        "constant": f'Constant<{res["alignment"]["multiple"]}>',
    }[impl["alignment"]]
    prop = dict(
        none="()",
        id="u8",
        level="Fields<(),u8>",
        fields="Fields<u8,u8>",
        wide="Fields<u32,u32>",
        packed="tinkertoy_rs::attributes::Packed",
        state="scheduler::State",
        attributes="task::Attributes",
    )[impl["properties"]]
    q = impl["queue"]
    levels = res["queue"]["levels"]
    quantum = res["scheduler"]["quantum"]
    policy = "Feedback" if impl["scheduler"] == "feedback" else "RoundRobin"
    method = (
        "retained"
        if next(x for x in nodes if x["provides"] == "queue")["lifecycle"] == "retain"
        else "new"
    )
    backend, ctor = {
        "fifo": ("Fifo<4>", "Fifo::default()"),
        "lazy": ("Lazy<4,L,Levels>", "Lazy::new(Levels)"),
        "linked": ("scheduler::Linked<4,L>", "scheduler::Linked::default()"),
        "sparse": (
            "Sparse<fn(usize)->Box<dyn Policy>>",
            f"Sparse::{method}(factory as fn(usize)->Box<dyn Policy>)",
        ),
    }[q]
    prefix = ""
    if guards:
        from pathlib import Path

        source = (
            Path(__file__).resolve().parents[1]
            / "components/resource-guards/src/guards.rs"
        )
        prefix = '#[path="' + source.as_posix() + '"] mod guards;'
    if "ready" in guards:
        backend = f"guards::CheckedReady<{backend},4,L>"
        ctor = f"guards::CheckedReady::new({ctor})"
    stack_type = "BookType"
    stack_ctor = f"BookType::new({args})"
    if "book" in guards:
        stack_type = "guards::CheckedBook<BookType,4>"
        stack_ctor = f"guards::CheckedBook::new({stack_ctor},4*SLOT,8)"
    rank = "usize" if levels > 1 else "()"
    clock = "u16" if quantum else "()"
    engine = f"Engine::fresh({quantum or '()'}, {policy}, {ctor}).profile()"
    init = f"Tasks::from_fresh(stacks,{engine})"
    routes = ",".join(
        f"{key.title().replace('_','')}=>{impl[key].title()}"
        for key in ["create", "wake", "priority", "self_priority"]
    )
    tick = (
        "Countdown<Standard>" if impl["tick"] == "countdown" else impl["tick"].title()
    )
    return (
        prefix
        + f"""
const L:usize={levels};
const PRE:bool={str(res['scheduler']['preempt']).lower()};
const CHECKED:bool={str(impl['initializer']=='checked').lower()};
const COUNTED:bool={str(impl['finalizer']=='count').lower()};
const KILL:bool={str(impl['controller']=='kill').lower()};
const TICKS:usize={quantum or 1};
type Props={prop};
type BookType={book};
type Engine=Multi<4,L,PRE,{policy},{backend},{rank},{clock}>;
tinkertoy_rs::schedule_profile!(Routes {{
    {routes},Tick=>{tick},Block=>Standard,Yield=>Standard,Terminate=>Standard,Kill=>Keep
}});
type Tasks=Controller<{stack_type},{align},4,L,PRE,Assembler<Engine,Routes>,Props>;
fn tasks()->Tasks {{
    let stacks=Allocator::new({stack_ctor});
    {init}
}}
"""
    )
