"""One Sampler client. The alternative owners live only in disposable builds."""

from common import *
import gzip, struct


def control(mode):
    return (
        P("experiments/p19/compare.rs").read_text()
        + P("experiments/p19/" + mode + ".rs").read_text()
    )


def models(w):
    rust = ["rustc", "--edition=2021"]
    sp.run(
        [*rust, "--crate-type=lib", "--crate-name", "tt_modules", "modules/src/lib.rs"],
        cwd=w,
        check=True,
    )
    src = (
        P("modules/tests/full_model.rs")
        .read_text()
        .replace(
            "use tt_modules::services::{full::*, pool::Error};",
            "mod compare; use compare::*; use tt_modules::services::{full::Phase,pool::Error};",
        )
    )
    (w / "model.rs").write_text(src)

    for mode in ("central", "local"):
        (w / "compare.rs").write_text(control(mode))
        sp.run(
            [
                *rust,
                "--extern",
                "tt_modules=libtt_modules.rlib",
                "-O",
                "--test",
                "model.rs",
                "-o",
                "model.exe",
            ],
            cwd=w,
            check=True,
        )
        data = sp.check_output([w / "model.exe", "--nocapture"], text=True)
        assert "states=2989" in data and data.count("mismatches=0") == 2
        (dest / (mode + ".txt")).write_text(data.strip() + "\n", newline="\n")


def trace(w, row, label):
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
    summary = r.read(w / "out/p9-sampler.json")
    assert summary["meta"]["sha256"] == row["sha256"]
    path = w / "out/p9-sampler.gz"
    shutil.copyfile(path, dest / (label + "-sp.gz"))
    registers = list(
        struct.iter_unpack("<Q6I", gzip.decompress(path.read_bytes())[:-8])
    )
    svc = [
        v[0]
        for i, v in enumerate(registers)
        if i
        and v[0] >= summary["active"]["first"]
        and v[-1] == 11
        and registers[i - 1][-1] != 11
    ]
    assert len(svc) == 19, svc
    summary["svc"] = svc
    r.write(dest / (label + "-sp.json"), summary)


def prepare(w):
    r.pin = pin
    r.prepare(w)
    for folder in ("apps/sampler", "systems/sampler", "systems/mixed"):
        shutil.copytree(folder, w / folder, ignore=shutil.ignore_patterns("target"))
    m = w / "experiments/machine.mjs"
    src = (
        m.read_text()
        .replace("function start(", "export const marks=[];\nfunction start(")
        .replace(
            "b => receive(String.fromCharCode(b))",
            "b => {if(b===10)marks.push(vm.get_instruction_counter());receive(String.fromCharCode(b))}",
        )
    )
    m.write_text(src)
    js = (
        P("experiments/p15/check.mjs")
        .read_text()
        .replace("import {start", "import {marks,start")
        .replace("output});", "output,marks:[...marks]});")
    )
    (w / "experiments/p15").mkdir()
    (w / "experiments/p15/check.mjs").write_text(js)


def machine(w, inspect_only=None):
    src = w / "systems/sampler/src/main.rs"
    orig = src.read_text()
    rows = []
    for label, mode in [
        ("Full", "All"),
        ("Auto", "Auto"),
        ("Manual", "Manual<InSlot>"),
        ("central", None),
        ("local", None),
    ]:
        if mode:
            code = orig.replace("full::{Auto, Bound, Direct}", "full::*").replace(
                "type Mode = Auto;", "type Mode = " + mode + ";"
            )
        else:
            code = (
                orig[: orig.index("use tt_modules")]
                + "mod compare; use tt_modules::services::pool::Error;\n"
                + orig[orig.index("use tt_startup") : orig.index("type Port")]
                + "type Pipe=compare::Channel<2,2>;\n"
                + orig[orig.index("static PIPE") :]
            )
            code = code.replace("Port::release(done);", "done.give();").replace(
                "Port::release(w.finish().ok().unwrap());",
                "w.finish().ok().unwrap().give();",
            )
            src.with_name("compare.rs").write_text(control(label))
        src.write_text(code, newline="\n")
        if inspect_only:
            inspect_only(w, label)
            continue
        pair = json.loads(
            sp.check_output(
                ["node", "experiments/p15/check.mjs", r.deps], cwd=w, env=r.env
            )
        )
        for row in pair:
            row["recipe"] = label
            inspect(w / "target" / row["target"] / "release/sampler", row)
            if row["target"] != arm:
                assert len(row["marks"]) == 3
        rows += pair
        r.write(dest / "sampler.json", rows)
        if label != "Manual":
            trace(w, pair[0], label)
        else:
            assert all(a["load"] == b["load"] for a, b in zip(rows[2:4], pair))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="tt-p19-sample-", dir=P.home()) as tmp:
        w = P(tmp) / "work"
        prepare(w)
        for job in sys.argv[1:] or ["models", "machine"]:
            globals()[job](w)
