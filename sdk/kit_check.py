"""Closed image review. The input index is maintained by the SDK owner."""

from pathlib import Path
import sys, hashlib, io, json, re

# Installed SDKs use the host's pinned parsing libraries.
local = Path(__file__).resolve().parents[1] / "target/r44/.emu"
if local.is_dir():
    sys.path.insert(0, str(local))
import capstone as cs
from elftools.elf.elffile import ELFFile

REVIEW = json.loads(Path(__file__).with_name("kit-review.json").read_bytes())


def require(predicate, reason):
    if not predicate:
        raise ValueError(reason)


def fit(needed, limit):
    require(0 <= needed <= limit, "stack budget")


def bound(graph, node, edge, trail=()):
    require(node not in trail, "recursive edge")
    require(node in graph, "unknown target")
    frame, children = graph[node]
    return frame + max(
        (edge + bound(graph, x, edge, trail + (node,)) for x in children), default=0
    )


def allocation(ins, arm):
    m = ins.mnemonic
    op = ins.op_str
    reg = "sp" if arm else "esp"
    if m in ("push", "push.w"):
        return 4 * len(ins.operands) if arm else 4
    if m in ("sub", "sub.w") and op.startswith(reg + ","):
        require(ins.operands[-1].type == cs.CS_OP_IMM, "dynamic stack")
        n = ins.operands[-1].imm
        require(n >= 0, "dynamic stack")
        return n
    if arm and op.endswith("[sp, #-0x4]!") and m == "str":
        return 4
    if reg in [ins.reg_name(x) for x in ins.regs_access()[1]]:
        require(
            m.startswith(("add", "pop", "ret", "call", "int", "ldr")),
            "unknown stack writer",
        )
    require("[esp -" not in op and "[sp, #-" not in op, "below SP")
    return 0


def graph_for(elf, arm, mode):
    text = elf.get_section_by_name(".text")
    decoder = (
        cs.Cs(cs.CS_ARCH_ARM, cs.CS_MODE_THUMB | cs.CS_MODE_MCLASS)
        if arm
        else cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_32)
    )
    decoder.detail = True
    functions = {}
    names = {}
    for s in elf.get_section_by_name(".symtab").iter_symbols():
        if not s["st_size"] or s["st_info"]["type"] != "STT_FUNC":
            continue
        addr = s["st_value"] & ~int(arm)
        name = re.sub("17h[a-f0-9]{16}E$", "", s.name)
        off = addr - text["sh_addr"]
        raw = text.data()[off : off + s["st_size"]]
        ops = list(decoder.disasm(raw, addr))
        require(sum(i.size for i in ops) == s["st_size"], "incomplete disassembly")
        functions[name] = ops
        names[addr] = name

    def one(suffix):
        found = [k for k in functions if k.endswith(suffix)]
        require(len(found) == 1, "unknown target")
        return found[0]

    start = one("runtime5start")
    callbacks = [one("client" + str(len(n)) + n) for n in mode["callbacks"]]
    route = "handle" if arm else "route"
    indirect = {start: callbacks, route: [one("foundation6rotate")]}
    if selector := mode.get("selector"):
        indirect[route].append(one("client" + str(len(selector)) + selector))
    graph = {}
    resolved = {}
    if not arm:
        # Reviewed leaf assembly in boot.s. The forward memmove path
        # branches to memcpy before either push. No nested call.
        for symbol in elf.get_section_by_name(".symtab").iter_symbols():
            if symbol.name in ("memcpy", "memmove", "memset"):
                names[symbol["st_value"]] = symbol.name
                graph[symbol.name] = [4 if symbol.name == "memset" else 8, []]
    # Start at every entry from the audited assembly. A reference in a
    # panic formatting table is not a call (rust_begin_unwind ignores it).
    pending = [start, "boot" if arm else "setup", route]
    while pending:
        k = pending.pop()
        if k in graph:
            continue
        ops = functions[k]
        costs = {i.address: allocation(i, arm) for i in ops}
        targets = set()
        for i in ops:
            if i.mnemonic in ("call", "bl", "blx"):
                if i.operands[0].type == cs.CS_OP_IMM:
                    dest = i.operands[0].imm
                    require(dest in names, "unknown target")
                    targets.add(names[dest])
                else:
                    require(k in indirect, "unknown indirect call")
                    resolved[hex(i.address)] = indirect[k]
                    targets.update(indirect[k])
            elif i.group(cs.CS_GRP_JUMP) or i.mnemonic in ("cbz", "cbnz"):
                if i.mnemonic in ("bx", "bxeq") and i.op_str == "lr":
                    continue
                require(i.operands[-1].type == cs.CS_OP_IMM, "unknown branch")
                dest = i.operands[-1].imm
                if (
                    arm
                    and k == "__aeabi_memmove"
                    and i.mnemonic == "b.w"
                    and dest in names
                    and "memmove" in names[dest]
                ):
                    targets.add(names[dest])
                    continue
                require(dest in costs, "external tail branch")
                require(
                    not any(n for pc, n in costs.items() if dest <= pc <= i.address),
                    "stack-growing loop",
                )
        graph[k] = [sum(costs.values()), sorted(targets)]
        pending.extend(targets)
    require(len(resolved) == 3, "indirect sites")
    edge = 0 if arm else 4
    peaks = {k: bound(graph, k, edge) for k in graph}
    return (
        graph,
        resolved,
        peaks[start],
        peaks["boot" if arm else "setup"],
        peaks[route],
    )


def admit(data, arch, spec):
    digest = hashlib.sha256(data).hexdigest()
    mode = REVIEW.get(digest)
    require(
        mode and mode["arch"] == arch and mode["config"] == spec,
        "unreviewed ELF or configuration",
    )
    key = digest
    slots = 1 if spec["model"] == "events" else 2
    arm = arch == "arm"
    e = ELFFile(io.BytesIO(data))
    symbols = {
        s.name: s["st_value"] for s in e.get_section_by_name(".symtab").iter_symbols()
    }
    (space,) = [
        s
        for s in e.get_section_by_name(".symtab").iter_symbols()
        if "runtime5SPACE" in s.name
    ]
    size = 1024 if arm else 4096
    base = space["st_value"]
    require(space["st_size"] == slots * size and base % 16 == 0, "slot layout")
    graph, indirect, thread, boot, kernel = graph_for(e, arm, mode)
    # Worst synchronous exception at the deepest point, including panic paths.
    # Thumb STKALIGN may add one word. i386 entry leaves four bytes below top.
    task = thread + (32 + 4 + 32 if arm else 4 + 12 + 32)
    areas = []

    def area(name, lo, hi, n):
        fit(n, hi - lo)
        require(all(hi <= a["low"] or lo >= a["high"] for a in areas), "overlap")
        areas.append(
            dict(
                name=name,
                low=lo,
                high=hi,
                required=n,
                capacity=hi - lo,
                margin=hi - lo - n,
            )
        )

    if arm:
        # reset's SVC frame is discarded before boot. One additional fault frame.
        area("MSP", 0x20001800, 0x20002000, max(36, boot, kernel) + 36)
    else:
        a = symbols["stack_a_top"]
        k = symbols["kernel_top"]
        area("bootstrap", a - 4096, a, max(8, 4 + boot))
        area("kernel", k - 8192, k, 8 + 8 + 4 + kernel)
    for i in range(slots):
        area("task" + str(i), base + i * size, base + (i + 1) * size, task)
    return dict(
        image=key,
        sha256=digest,
        areas=areas,
        graph=graph,
        indirect=indirect,
        ordinary=[boot, kernel, thread],
        exception=dict(
            hardware=32 if arm else 12,
            software=32,
            alignment=4 if arm else 0,
            initial_gap=0 if arm else 4,
        ),
    )
