"""Run from repo root. Standalone host tools; no changes to R36 sources."""

import struct, csv, hashlib, json, os, subprocess as sp, sys, statistics
from pathlib import Path

ROOT = Path.cwd()
HERE = ROOT / "tools/foundation"
OUT = ROOT / "results/foundation/r37"
OUT.mkdir(exist_ok=True, parents=True)
WORK = ROOT / "target/r37"
EMU = Path(os.getenv("TT_EMU", "../tinkertoy-toolchains/python-emu")).resolve()
sys.path.insert(0, str(EMU))
import unicorn as u
from unicorn import arm_const as a, x86_const as x
from elftools.elf.elffile import ELFFile

BASE = "6ab3f0e4372546619b2c816e57063401ff15431b"
TYPES = {
    "raw": "Held<FreeList<N>,N>",
    "checked": "Held<CheckedBook<FreeList<N>,N>,N>",
    "central": "Central<N>",
    "fixed": "Fixed<N>",
    "bits": "Bits<N>",
}
TYPES.update({"g_" + k: "Guard<" + v + ",N>" for k, v in TYPES.items()})
TYPES["g_compact"] = "Compact<N>"
CAPS = (2, 4, 8, 16)
TARGETS = {"arm": "thumbv7m-none-eabi", "ia32": "i686-unknown-linux-gnu"}


def table(file, header, rows):
    with (OUT / file).open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)


def dump(file, data):
    (OUT / file).write_text(
        json.dumps(data, sort_keys=True, indent=2) + "\n", newline="\n", encoding="utf8"
    )


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build():
    (WORK / "src").mkdir(parents=True, exist_ok=True)
    (WORK / "Cargo.toml").write_text(
        """[package]
name="slots"
edition="2021"
version="0.0.0"
[workspace]
[dependencies]
tinkertoy-rs={path="../.."}
tt-resource-guards={path="../../components/resource-guards"}
[profile.release]
opt-level="s"
panic="abort"
lto=true
codegen-units=1
""",
        newline="\n",
    )
    (WORK / "src/main.rs").write_bytes((HERE / "slots.rs").read_bytes())
    funcs = {k + str(n): v.replace("N", str(n)) for k, v in TYPES.items() for n in CAPS}
    (WORK / "src/bindings.rs").write_text(
        "".join(f"expose!({k},{v});\n" for k, v in funcs.items()), newline="\n"
    )
    # Use the existing i386 freestanding memory routines, not a CRT.
    asm = (
        (ROOT / "platforms/ia32/boot.s")
        .read_text()
        .split(".global bcmp, memmove")[1]
        .split(".section .data")[0]
    )
    with (WORK / "src/main.rs").open("a") as f:
        f.write(
            '\n#[cfg(target_arch="x86")]\ncore::arch::global_asm!(r#".text\n.global bcmp, memmove'
            + asm
            + '"#, options(raw));\n'
        )
    for arch, target in TARGETS.items():
        flags = (
            []
            if arch == "arm"
            else [
                "-Clinker=rust-lld",
                "-Clinker-flavor=ld.lld",
                "-Crelocation-model=static",
                "-Clink-arg=-melf_i386",
                "-Clink-arg=-Ttext=0x100000",
            ]
        )
        cmd = [
            "cargo",
            "rustc",
            "--offline",
            "--release",
            "--target",
            target,
            "--bin",
            "slots",
            "--",
            "-Clink-arg=--entry=raw2",
            *flags,
            *["-Clink-arg=--undefined=" + k for k in funcs],
        ]
        sp.run(
            cmd,
            cwd=WORK,
            check=True,
            env=dict(os.environ, CARGO_TARGET_DIR=str(WORK / "target")),
        )
        yield arch, WORK / "target" / target / "release/slots"


exhausted = []


def execute(arch, image):
    arm = arch == "arm"
    cpu = (
        u.Uc(u.UC_ARCH_ARM, u.UC_MODE_THUMB | u.UC_MODE_MCLASS)
        if arm
        else u.Uc(u.UC_ARCH_X86, u.UC_MODE_32)
    )
    cpu.mem_map(0x300000, 4096)
    cpu.mem_map(0x370000, 0x11000)
    with image.open("rb") as file:
        elf = ELFFile(file)
        for seg in elf.iter_segments():
            if seg["p_type"] == "PT_LOAD" and seg["p_filesz"]:
                base = seg["p_vaddr"] & ~4095
                cpu.mem_map(
                    base, (seg["p_vaddr"] - base + seg["p_memsz"] + 4095) & ~4095
                )
                cpu.mem_write(seg["p_vaddr"], seg.data())
        funcs = {
            s.name: s["st_value"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
        }
    state, top, end = 0x300000, 0x380000, 0x3F0000
    spreg, pc, ret = (
        (a.UC_ARM_REG_SP, a.UC_ARM_REG_PC, a.UC_ARM_REG_R0)
        if arm
        else (x.UC_X86_REG_ESP, x.UC_X86_REG_EIP, x.UC_X86_REG_EAX)
    )

    def step(c, address, n, _):
        meter[0] += 1
        meter[1] = min(meter[1], c.reg_read(spreg))

    cpu.hook_add(u.UC_HOOK_CODE, step)

    def call(cmd, arg=0):
        meter[:] = [0, top]
        if arm:
            for reg, val in [
                (spreg, top),
                (a.UC_ARM_REG_LR, end + 1),
                (ret, state),
                (a.UC_ARM_REG_R1, cmd),
                (a.UC_ARM_REG_R2, arg),
            ]:
                cpu.reg_write(reg, val)
        else:
            cpu.reg_write(spreg, top - 4)
            cpu.mem_write(top - 4, struct.pack("<4I", end, state, cmd, arg))
        cpu.emu_start(funcs[method + str(n)] | int(arm), end, count=20000)
        assert cpu.reg_read(pc) == end and cpu.reg_read(spreg) == top, (
            arch,
            n,
            method,
            cmd,
            hex(cpu.reg_read(pc)),
        )
        return cpu.reg_read(ret), meter[0], top - meter[1]

    meter = []
    for method in TYPES:
        for n in CAPS:
            width = call(0)[0]
            if method.startswith("g_"):

                def checked(cmd, arg, expected, op):
                    nonlocal step_no
                    val, ticks, depth = call(cmd, arg)
                    assert val == expected, (
                        arch,
                        method,
                        n,
                        step_no,
                        op,
                        val,
                        expected,
                    )
                    accepted = val != 0xFFFFFFFF if cmd == 1 else bool(val)
                    rows.append(
                        [
                            arch,
                            method,
                            n,
                            width,
                            step_no,
                            len(live),
                            op,
                            arg,
                            val,
                            int(accepted),
                            ticks,
                            depth,
                        ]
                    )
                    step_no += 1

                step_no = 0
                live = set()
                rows = []
                for gen in (1, 2):
                    for i in range(n):
                        checked(1, 0, gen * 256 + i, "take")
                        live.add(i)
                    for i in reversed(range(n)):
                        token = gen * 256 + i
                        if gen == 2:
                            checked(2, token - 256, 0, "stale")
                        checked(2, token + 65536, 0, "early")
                        checked(2, token, 1, "retire")
                        checked(2, token, 0, "repeat")
                        if i == n - 1:
                            checked(1, 0, 0xFFFFFFFF, "busy")
                        checked(2, token + 65536, 1, "detach")
                        live.remove(i)
                        checked(2, token + 65536, 0, "double")
                if n == 2:
                    for gen in range(3, 256):
                        tok = gen * 256
                        assert (
                            call(1)[0] == tok
                            and call(2, tok)[0] == 1
                            and call(2, tok + 65536)[0] == 1
                        )
                    assert call(1)[0] == 0xFFFFFFFF and call(2, 255 * 256)[0] == 0
                    exhausted.append([arch, method, n, 255, 1])
                yield from rows
                continue
            active = set()
            ops = (
                [(1, 0)] * (n + 1)
                + [(2, i) for i in range(0, n, 2)]
                + [(2, 0), (2, n)]
                + [(1, 0)] * (n // 2)
                + [(2, i) for i in reversed(range(n))]
            )
            for seq, (cmd, arg) in enumerate(ops):
                expected = (
                    min(set(range(n)) - active, default=0xFFFFFFFF)
                    if cmd == 1
                    else int(arg in active)
                )
                value, ticks, stack = call(cmd, arg)
                assert value == expected, (arch, method, n, seq, value, expected)
                ok = value != 0xFFFFFFFF if cmd == 1 else value == 1
                yield [
                    arch,
                    method,
                    n,
                    width,
                    seq,
                    len(active),
                    "take" if cmd == 1 else "put",
                    arg,
                    value,
                    int(ok),
                    ticks,
                    stack,
                ]
                if ok:
                    if cmd == 1:
                        active.add(value)
                    else:
                        active.remove(arg)
            assert not active


def main():
    assert __debug__
    rows = []
    images = {}
    for arch, image in build():
        images[arch] = sha(image)
        rows.extend(execute(arch, image))
    assert len(exhausted) == 12
    table("exhaustion.csv", "arch method slots last_generation closed", exhausted)
    table(
        "operations.csv",
        "arch method slots state_bytes step live op arg result ok instruction_hooks sp_bytes",
        rows,
    )
    summary = []
    for arch in TARGETS:
        for m in TYPES:
            for n in CAPS:
                r = [v for v in rows if v[:3] == [arch, m, n] and v[9]]
                assert len(r) == (6 if m.startswith("g_") else 3) * n
                costs = [
                    statistics.median(v[10] for v in r if v[6] == op)
                    for op in ("take", "put" if not m.startswith("g_") else "detach")
                ]
                summary.append(
                    [
                        arch,
                        m,
                        n,
                        r[0][3],
                        *costs,
                        max(v[10] for v in r),
                        max(v[11] for v in r),
                    ]
                )
    table(
        "summary.csv",
        "arch method slots state_bytes median_take median_put_or_detach max_hooks max_sp",
        summary,
    )
    dump("probe.json", dict(elf=images, unicorn=u.__version__, operations=len(rows)))
    print("PASS", len(rows))


if __name__ == "__main__":
    main()
