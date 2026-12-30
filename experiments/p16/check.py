"""P16 targeted checks. Run with python -B experiments/p16/check.py from repo root."""

import sys, json, tempfile, shutil, subprocess as sp
from pathlib import Path as P

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu"]
from elftools.elf.elffile import ELFFile
import run as r

if not __debug__:
    raise RuntimeError("enable assertions")
r.pin = "46f63455a9fadcb4f376e9ec816de2686d5f9e82"
out = P("experiments/p16/results")
out.mkdir(parents=True, exist_ok=True)


def exec_in(*cmd):
    return sp.check_output(cmd, cwd=w, env=r.env, text=True, encoding="utf8")


def evidence(row, path):
    import capstone as cs, hashlib

    arm = row["target"].startswith("thumb")
    with path.open("rb") as f:
        e = ELFFile(f)
        seg = [s for s in e.iter_segments() if s["p_type"] == "PT_LOAD"]
        syms = {s.name: s for s in e.get_section_by_name(".symtab").iter_symbols()}
        assert not any("__rust_alloc" in n or n in ("malloc", "free") for n in syms)
        (pipe,) = [v for k, v in syms.items() if "4PIPE" in k]
        text = e.get_section_by_name(".text")
        md = (
            cs.Cs(cs.CS_ARCH_ARM, cs.CS_MODE_THUMB | cs.CS_MODE_MCLASS)
            if arm
            else cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_32)
        )
        asm = {}
        for k, v in syms.items():
            if "6sensor" not in k or v["st_info"]["type"] != "STT_FUNC":
                continue
            a = v["st_value"] & (~1 if arm else -1)
            b = a - text["sh_addr"]
            asm[k] = [
                f"{i.address:x} {i.mnemonic} {i.op_str}"
                for i in md.disasm(text.data()[b : b + v["st_size"]], a)
            ]
        row.update(
            pipe=pipe["st_size"],
            address=pipe["st_value"],
            stacks=syms["tt_stacks"]["st_size"],
            state=syms["tt_state"]["st_size"],
            sections={
                s.name: s["sh_size"] for s in e.iter_sections() if s["sh_flags"] & 2
            },
            file=sum(s["p_filesz"] for s in seg),
            memory=sum(s["p_memsz"] for s in seg),
            load=hashlib.sha256(b"".join(s.data() for s in seg)).hexdigest(),
        )
        if arm:
            row["flash"] = sum(
                s["sh_size"]
                for s in e.iter_sections()
                if s["sh_flags"] & 2 and s["sh_type"] != "SHT_NOBITS"
            )
        if row["mode"] in ("Full", "Auto"):
            r.write(out / (row["mode"] + ("-arm" if arm else "-pc") + ".json"), asm)
    return row


def trace(row):
    r.write(
        w / "out/p9.json",
        dict(
            results=[
                dict(
                    row,
                    role="sampler",
                    variant="p9",
                    rx=row["output"].encode().hex(),
                    tx=[],
                    fragments=[],
                )
            ]
        ),
    )
    src = (
        P("experiments/p10/trace.py")
        .read_text()
        .replace('take(16 if role == "monitor" else 8)', "take(len(rx))")
        .replace(
            "_, _, kernel, users = m.layout(image)",
            """with image.open("rb") as stream:
        s=m.ELFFile(stream).get_section_by_name(".stacks")
        assert s["sh_size"]==3104
        start=s["sh_addr"]-m.BASE
    kernel=(6144,8192)
    users=[(start+16,start+2064),(start+2080,start+3104)]""",
        )
    )
    sp.run([sys.executable, "-B", "-", w], input=src.encode(), check=True)
    return r.read(w / "out/p9-sampler.json")


def machine():
    rows = []
    p = w / "systems/sampler/src/main.rs"
    src = p.read_text()
    for label, port, mode in [
        ("Full", "Direct", "All"),
        ("Auto", "Direct", "Auto"),
        ("Manual", "Direct", "Manual<InSlot>"),
        ("Fallback", "Split", "Auto"),
    ]:
        p.write_text(
            src.replace("full::{Auto, Bound, Direct}", "full::*")
            .replace("Port = Direct", "Port = " + port)
            .replace("Mode = Auto", "Mode = " + mode),
            newline="\n",
        )
        pair = json.loads(exec_in("node", "experiments/p15/check.mjs", r.deps))
        assert len(pair) == 2
        for row in pair:
            row.update(mode=label, port=port)
            path = w / "target" / row["target"] / "release/sampler"
            assert r.sha(path) == row["sha256"]
            evidence(row, path)
            print(
                label,
                row["target"],
                row.get("flash", row["file"]),
                row["pipe"],
                flush=True,
            )
            rows.append(row)
        r.write(out / "machine.json", rows)
        if label in ("Full", "Auto"):
            r.write(out / (label + "-sp.json"), trace(pair[0]))
    for a, b, c, d in zip(rows[:2], rows[2:4], rows[4:6], rows[6:]):
        assert a["pipe"] == d["pipe"] > b["pipe"] == c["pipe"]
        assert (
            a["load"] == d["load"]
            and b["load"] == c["load"]
            and a["output"] == b["output"] == c["output"] == d["output"]
        )
    r.write(out / "tools.json", r.read(w / "out/inputs.json"))


def verify():
    import re

    base = ["--frozen", "-p", "tt-modules"]
    rust = ["rustc", "--edition=2021"]
    exec_in(
        *rust, "--crate-name", "tt_modules", "--crate-type=lib", "modules/src/lib.rs"
    )
    rust += ["--extern", "tt_modules=libtt_modules.rlib"]
    records = []
    for code, body in [
        ("pass", "fn ok(){let _=Bound::<Direct,Manual<InSlot>,1,1>::new();}"),
        ("E0277", "fn bad(){let _=Bound::<Split,Manual<InSlot>,1,1>::new();}"),
        ("E0599", "fn bad(x:Sealed<'_,1,InSlot>){x.defer();}"),
        ("E0308", "fn bad(x:Sealed<'_,1,InSlot>){Split::release(x);}"),
        ("E0382", "fn bad(x:Deferred){x.confirm();x.confirm();}"),
        ("E0277", "struct Claim; impl Select<Split> for Claim{type Flag=InSlot;}"),
        ("E0277", "struct Port;fn bad(){let _=Bound::<Port,Auto,1,1>::new();}"),
    ]:
        p = sp.run(
            [*rust, "--crate-type=lib", "--emit=metadata", "-"],
            cwd=w,
            input=("use tt_modules::services::full::*;" + body).encode(),
            capture_output=True,
        )
        assert (
            not p.returncode
            if code == "pass"
            else p.returncode and code.encode() in p.stderr
        ), p.stderr
        records.append([code, body])
    r.write(out / "compile.json", records)
    old = P("experiments/p11/strong.rs").read_text()
    events = old.split("for (op, t, ok) in [")[1].split("] {")[0]
    assert events.count("(") == 19
    (w / "events.rs").write_text("[" + events + "]")

    def specialize(source):
        alias = "type F = <tt_modules::services::full::Auto as tt_modules::services::full::Select<tt_modules::services::full::Direct>>::Flag;\n"
        return re.sub(
            r"(Full|Owner)::<(\w+, \d+)(, \d+)?>",
            lambda m: m[1] + "::<" + m[2] + (m[3] or ", {u32::MAX}") + ", F>",
            re.sub(r"(Loan|Sealed|Channel::)<([^>]+)>", r"\1<\2,F>", source),
        ).replace("use tt_modules::", alias + "use tt_modules::", 1)

    for name in ["full", "full_model"]:
        path = w / "modules/tests" / (name + ".rs")
        path.with_name("auto_" + name + ".rs").write_text(specialize(path.read_text()))
    for label in ["Full", "Auto"]:
        src = P("experiments/p15/replay.rs").read_text()
        (w / "replay.rs").write_text(src if label == "Full" else specialize(src))
        exec_in(*rust, "replay.rs", "-o", "replay.exe")
        trace = exec_in(str(w / "replay.exe"))
        assert (
            trace.strip() == P("experiments/p15/results/replay.txt").read_text().strip()
        )
    (out / "replay.txt").write_text(trace, newline="\n")
    for name, args in [
        (
            "host",
            [
                "test",
                *base,
                "--lib",
                "--test",
                "protection",
                "--test",
                "full",
                "--test",
                "auto_full",
                "--test",
                "selection",
            ],
        ),
        (
            "model",
            [
                "test",
                *base,
                "--release",
                "--test",
                "full_model",
                "--test",
                "auto_full_model",
                "--",
                "--nocapture",
                "--test-threads=1",
            ],
        ),
        (
            "miri",
            [
                "+nightly-2025-02-01",
                "miri",
                "test",
                *base,
                "--test",
                "auto_full",
                "--test",
                "selection",
            ],
        ),
    ]:
        data = exec_in("cargo", *args)
        if name == "model":
            lines = re.findall("slots=.*mismatches=0", data)
            assert len(lines) == 4 and lines[:2] == lines[2:]
        (out / (name + ".txt")).write_text(data.strip() + "\n", newline="\n")


with tempfile.TemporaryDirectory(prefix="tt-p16-", dir=P.home()) as tmp:
    w = P(tmp) / "clean"
    sp.run(
        ["git", "diff", "--quiet", r.pin, "--", "foundation", "composition"], check=True
    )
    r.prepare(w)
    for file in ["Cargo.toml", "Cargo.lock"]:
        shutil.copyfile(file, w / file)
    for folder in [
        "modules",
        "apps/sampler",
        "systems/sampler",
        "composition",
        "systems/irrigation",
        "systems/smoke",
        "foundation",
    ]:
        shutil.copytree(
            folder,
            w / folder,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target"),
        )
    (w / "experiments/p15").mkdir()
    shutil.copyfile("experiments/p15/check.mjs", w / "experiments/p15/check.mjs")
    for k in sys.argv[1:] or ["verify", "machine"]:
        globals()[k]()
