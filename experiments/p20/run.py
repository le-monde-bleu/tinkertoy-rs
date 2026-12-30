"""P20 clean-room acceptance. Run from the repository root."""

import sys, subprocess as sp, re, json, tempfile, io, tarfile, shutil
from pathlib import Path as P

sys.path.insert(0, "experiments/p19")
from common import r, inspect

if not __debug__:
    raise RuntimeError("requires assertions")
pin = "1a8a20fe1a6c091cdb0026d8d96f3a1e85ea7435"
out = P("experiments/p20/results").resolve()
out.mkdir(exist_ok=True)
env = dict(r.env, CARGO_NET_OFFLINE="true")
env.pop("P9_ONLY", None)


def run(*args, cwd=None, **extra):
    return sp.check_output(
        args, cwd=cwd or w, env=dict(env, **extra), text=True, encoding="utf8"
    )


def extract():
    paths = ".cargo Cargo.toml Cargo.lock modules foundation composition apps systems experiments/target_table.py experiments/machine.mjs experiments/p1/baseline.json experiments/p3 experiments/p4 experiments/p5 experiments/p6 experiments/p7 experiments/p96 experiments/p11/strong.rs experiments/p15/results/replay.txt experiments/p10 experiments/p14/check.mjs experiments/p15/check.mjs experiments/p17/check.mjs experiments/p18 experiments/p19/work.mjs experiments/p9/check.mjs experiments/p2/check.mjs experiments/p8/check.mjs".split()
    data = sp.check_output(["git", "archive", pin, *paths])
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for m in tar:
            if m.isfile():
                p = w / m.name
                assert w in p.resolve().parents
                p.parent.mkdir(exist_ok=True, parents=True)
                p.write_bytes(tar.extractfile(m).read())
    assert not (w / "target").exists()
    (w / "out").mkdir()
    r.write(
        out / "source.json",
        dict(
            commit=pin,
            archive=r.hashlib.sha256(data).hexdigest(),
            paths=paths,
            rust=run("rustc", "-Vv"),
            node=run("node", "-v").strip(),
        ),
    )


def host():
    tests = []
    for label, prefix in [("host", []), ("miri", ["+nightly-2025-02-01", "miri"])]:
        data = run(
            "cargo",
            *prefix,
            "test",
            "--frozen",
            "--workspace",
            "--features",
            "tt-composition/machine",
            "--lib",
            "--tests",
            "--",
            "--test-threads=1",
            "--nocapture",
            *(["--skip", "bounded_full"] if prefix else []),
        )
        names = sorted(re.findall(r"^test (\S+) \.\.\.", data, re.M))
        print(label, len(names), flush=True)
        assert (
            names
            and "FAILED" not in data
            and len(names) == sum(map(int, re.findall(r"ok\. (\d+) passed;", data)))
        )
        tests.append(names)
        (out / (label + ".txt")).write_text(
            data.rstrip("\n") + "\n", encoding="utf8", newline="\n"
        )
    assert tests[0] == sorted(tests[1] + ["bounded_full"])


def boards():
    def node(script, only="arm,pc,p9,monitor,actuator,gateway"):
        print(script, only, flush=True)
        return json.loads(
            run("node", "experiments/" + script + ".mjs", r.deps, P9_ONLY=only)
        )

    result = {}
    for n in ["p2", "p7", "p8", "p14", "p17"]:
        data = node(n + "/check")
        result[n] = data
        for row in data["results"] if n == "p2" else data:
            name = row.get("bin", dict(p2="p2", p14="recycle", p17="mixed").get(n))
            path = w / "target" / row["target"] / "release" / name
            if n == "p17":
                path = path.with_suffix(".on" if row["journal"] else ".off")
            if n == "p2" and row["mode"] == "probe":
                continue
            inspect(path, row)
            if n == "p17":
                assert (b"JOURNAL" in path.read_bytes()) == row["journal"]
                old = next(
                    b
                    for b in r.read(P("experiments/p18/results/boards.json"))
                    if (b["target"], b["journal"]) == (row["target"], row["journal"])
                )
                assert (
                    row["output"] == old["output"]
                    and row["stacks"] == old["stacks"]
                    and row["sections"][".bss"] == old["bss"]
                )
                row["delta"] = row["file"] - old["file"]
                row["same_elf"] = row["sha256"] == old["sha256"]
    r.write(out / "machine.json", result)


def apps():
    def node(script, only="arm,pc,p9,monitor,actuator,gateway"):
        return json.loads(
            run("node", "experiments/" + script + ".mjs", r.deps, P9_ONLY=only)
        )

    def ref(group):
        return r.read(P("experiments/p19/results") / (group + ".json"))

    result = {}
    result["apps"] = []

    def verify(rows, base):
        for row in rows:
            path = w / "target" / row["target"] / "release" / row["role"]
            inspect(path, row)
            old = next(
                x
                for x in base
                if x["target"] == row["target"]
                and x.get("role", "sampler") == row["role"]
            )
            for key in ("tx", "normalized", "output", "stacks"):
                if key in old:
                    assert row[key] == old[key], (row["role"], key, row[key], old[key])
            row["same_elf"] = row["sha256"] == old["sha256"]
            row["delta"] = row["file"] - old["file"]
            row["same_load"] = row["load"] == old["load"]
            row["path_bytes"] = path.read_bytes().count(str(w).encode())
            result["apps"].append(row)

    verify(node("p19/work"), ref("work"))
    verify(
        [dict(x, role="sampler") for x in node("p15/check")],
        [x for x in ref("sampler") if x["recipe"] == "Auto"],
    )
    verify(
        node("p9/check")["results"],
        ref("water") + [x for x in ref("gateway") if x["recipe"] == "word"],
    )
    p = w / "experiments/p9/check.mjs"
    p.write_text(
        p.read_text().replace('"--features","boot"', '"--features","boot,batch"')
    )
    verify(
        node("p9/check", "arm,pc,p9,gateway")["results"],
        [x for x in ref("gateway") if x["recipe"] == "safe"],
    )
    assert len(result["apps"]) == 18
    r.write(out / "boards.json", result)


def external():
    r.downstream(w)
    for label in ("field", "routes"):
        rows = r.read(w / "out" / (label + ".json"))
        r.write(out / (label + ".json"), rows)


def clients():
    for cmd in ("check", "audit"):
        run(sys.executable, "-B", "experiments/p18/" + cmd + ".py")
    fresh = r.read(w / "experiments/p18/results/summary.json")
    old = r.read(P("experiments/p18/results/summary.json"))
    assert all(v == old[k] for k, v in fresh.items() if not k.endswith("_ms"))
    r.write(out / "replacement.json", fresh)


def gates():
    for cmd in ("p4/check", "p5/check", "p6/check", "p7/external"):
        text = run(sys.executable, "-B", "experiments/" + cmd + ".py")
        (out / (cmd.split("/")[0] + ".txt")).write_text(
            text, encoding="utf8", newline="\n"
        )
    src = """import runpy,json,pathlib
g=runpy.run_path("experiments/p96/check.py")
p=pathlib.Path.cwd()
print(json.dumps({t:g["run"](p,p/"out"/t,False,t) for t in (g["ARM"],g["PC"])}))"""
    r.write(out / "constraints.json", json.loads(run(sys.executable, "-B", "-c", src)))


def paired():
    import sample

    root = w.parent / "clean123"
    # Reuse P19's counter probes on a fresh tree at the original path length.
    shutil.copytree(w, root, ignore=shutil.ignore_patterns("target", "out"))
    m = root / "experiments/machine.mjs"
    m.write_text(
        m.read_text()
        .replace("function start(", "export const marks=[];\nfunction start(")
        .replace(
            "b => receive(String.fromCharCode(b))",
            "b => {if(b===10)marks.push(vm.get_instruction_counter());receive(String.fromCharCode(b))}",
        )
    )
    js = root / "experiments/p15/check.mjs"
    js.write_text(
        js.read_text()
        .replace("import {start", "import {marks,start")
        .replace("output});", "output,marks:[...marks]});")
    )
    rows = []

    def verify(d, label):
        for row in json.loads(run("node", "experiments/p15/check.mjs", r.deps, cwd=d)):
            row["recipe"] = label
            path = d / "target" / row["target"] / "release/sampler"
            inspect(path, row)
            old = next(
                x
                for x in r.read(P("experiments/p19/results/sampler.json"))
                if x["target"] == row["target"] and x["recipe"] == label
            )
            assert row["output"] == old["output"]
            row["same_elf"] = row["sha256"] == old["sha256"]
            if row["marks"]:
                row["counter"] = row["marks"][-1] - row["marks"][0]
                assert row["counter"] == old["marks"][-1] - old["marks"][0]
                row["paths"] = path.read_bytes().count(str(d).encode())
            else:
                assert row["same_elf"]
            row["delta"] = row["file"] - old["file"]
            rows.append(row)
            r.write(out / "paired.json", rows)

    sample.machine(root, verify)
    assert [x["load"] for x in rows[2:4]] == [x["load"] for x in rows[4:6]]


def rights():
    rust = ["rustc", "--edition=2021", "--crate-type=lib"]
    ext = []
    for name, path in [
        ("tt_modules", "modules/src/lib.rs"),
        ("tt_startup", "foundation/common/lib.rs"),
    ]:
        run(*rust, "--crate-name", name, path)
        ext += ["--extern", name + "=lib" + name + ".rlib"]
    seen = set()
    record = []
    prefix = "struct D; impl Config<1> for D {const STACKS:[usize;1]=[1024];const RX:bool=false;const TIMER:bool=false;} impl Policy for D {fn handle(&mut self,c:Context,_:Trap,_:u32)->Action{Action::Run(c.current,0)}} impl Startup<1> for D {type State=D;fn boot()->D{D} fn main(_:Device)->!{loop{}} "
    device = [
        ("E0308", "fn save(c:Context)->fn()->Option<u8>{c.read}"),
        ("E0499", "fn pair(c:Context){let a=&mut *c.read;let b=&mut *c.read;a();b();}"),
        (
            "lifetime may not live long enough",
            "fn leak(c:Context)->&'static mut dyn FnMut()->Option<u8>{c.read}",
        ),
        ("pass", "fn pair(c:Context){let a=&mut *c.read;a();let b=&mut *c.read;b();}"),
        ("E0423", "fn new()->Device{Device(())}"),
        ("E0382", "fn copy(d:Device){let a=d;let b=d;}"),
        ("E0049", prefix + "fn greet(_:u32,_:fn(&[u8])){}}"),
        (
            "pass",
            prefix
            + "fn greet(_:u32,send:&mut impl FnMut(&[u8])){send(&[1]);send(&[2]);}}",
        ),
        (
            "lifetime may not live long enough",
            prefix
            + "fn greet(_:u32,send:&mut impl FnMut(&[u8])){fn hold(_: &'static mut dyn FnMut(&[u8])){} hold(send);}}",
        ),
    ]
    for i in range(13, 19):
        pre = {
            13: "use tt_startup::*;",
            14: "use tt_modules::services::pool::*;use tt_startup::FrameCommit;",
            17: "use tt_modules::services::{local::*,full::*};",
        }.get(i, "use tt_modules::services::full::*;")
        for label, body in (
            device if i == 13 else r.read(P(f"experiments/p{i}/results/compile.json"))
        ):
            if (pre, body) in seen:
                continue
            seen.add((pre, body))
            src = "#![no_std]\n#![forbid(unsafe_code)]\n" + pre + body
            p = sp.run(
                [*rust, *ext, "--emit=metadata", "-"],
                cwd=w,
                capture_output=True,
                input=src.encode(),
            )
            assert (
                not p.returncode
                if label == "pass"
                else p.returncode and label.encode() in p.stderr
            ), (src, p.stderr)
            record.append([i, label, body])
    r.write(out / "rights.json", record)


def lengths():
    # Only re-link IA-32 where path length changed. No UART/timing rerun.
    target = "i686-unknown-linux-gnu"
    rows = []
    for name, dep, pkg, role, features in [
        ("short", "gateway", "tt-irrigation", "gateway", "boot,batch"),
        ("long", "work", "tt-workloads", None, "boot"),
        ("long", "water", "tt-irrigation", None, "boot"),
    ]:
        folder = w.parent / ("root" if name == "short" else "longer")
        if not folder.exists():
            shutil.copytree(w, folder, ignore=shutil.ignore_patterns("target", "out"))
        run(
            "cargo",
            "build",
            "--frozen",
            "--release",
            "-p",
            pkg,
            "--features",
            features,
            "--target",
            target,
            *(["--bin", role] if role else ["--bins"]),
            cwd=folder,
        )
        for old in r.read(P("experiments/p19/results") / (dep + ".json")):
            if old["target"] != target or (role and old["recipe"] != "safe"):
                continue
            image = folder / "target" / target / "release" / old["role"]
            data = image.read_bytes()
            row = dict(target=target, role=old["role"], sha256=r.sha(image))
            inspect(image, row)
            row["paths"] = data.count(str(folder).encode())
            row["path_len"] = len(str(folder))
            assert (
                row["paths"] > 0
                and row["file"] == old["file"]
                and row["memory"] == old["memory"]
                and row["sections"] == old["sections"]
            ), row
            rows.append(row)
    assert len(rows) == 7
    r.write(out / "lengths.json", rows)


def supplement():
    # Bind the original P8 audit to the actual clean build, not the historical results.
    data = r.read(out / "machine.json")
    for target in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
        run(
            "cargo",
            "build",
            "--frozen",
            "--release",
            "-p",
            "tt-smoke",
            "--bin",
            "threads",
            "--bin",
            "events",
            "--features",
            "probe",
            "--target",
            target,
        )
    for row in data["p8"]:
        path = w / "target" / row["target"] / "release" / row["bin"]
        assert r.sha(path) == row["sha256"] or str(w).encode() in path.read_bytes()
        row["sha256"] = r.sha(path)
    r.write(w / "experiments/p8/results.json", data["p8"])
    r.write(
        out / "p8.json",
        json.loads(run(sys.executable, "-B", P("experiments/p8/audit.py").resolve())),
    )
    js = w / "experiments/p17/off.mjs"
    js.write_text(
        r"""import {start,cargo,graph,arm,pc,hash} from "../machine.mjs";
 import {join} from "node:path";
 const rows=[];
 for(const target of [arm,pc]){
 cargo("build","--release","--frozen","-p","tt-mixed","--bin","mixed","--target",target,"--features","boot");
 const image=join(graph.target_directory,target,"release","mixed");
 const output=await start(target,image,"MIX TAG RETRY\nMIX HOT 80 COOL 22\n");
 rows.push({target,output,sha256:hash(image)});
 }
 console.log(JSON.stringify(rows));"""
    )
    rows = json.loads(run("node", js, r.deps))
    for row in rows:
        inspect(w / "target" / row["target"] / "release/mixed", row)
        old = next(
            x for x in data["p17"] if not x["journal"] and x["target"] == row["target"]
        )
        assert (
            old["file"] == row["file"]
            and row["stacks"] == old["stacks"]
            and not row["pool"]
        )
    r.write(out / "off.json", rows)


with tempfile.TemporaryDirectory(prefix="tt-p20-re-", dir=P.home()) as tmp:
    w = P(tmp) / "clean"
    extract()
    for job in sys.argv[1:] or [
        "host",
        "boards",
        "apps",
        "external",
        "clients",
        "gates",
        "paired",
        "rights",
        "lengths",
        "supplement",
    ]:
        globals()[job]()
    if not sys.argv[1:]:
        sp.run([sys.executable, "-B", "experiments/p20/audit.py"], check=True)
