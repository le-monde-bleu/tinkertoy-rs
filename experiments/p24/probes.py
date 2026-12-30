import json, sys, subprocess as sp
from pathlib import Path as P


def isolated(w, p, out):
    args = []
    for path in sorted((w / "apps").glob("*/src/lib.rs")):
        name = path.parents[1].name
        p["run"](
            "rustc", "--edition=2021", "--crate-name", name, "--crate-type=rlib", path
        )
        args += ["--extern", f"{name}=lib{name}.rlib"]
    assert len(args) == 16
    p["run"](
        "rustc",
        "--edition=2021",
        "--test",
        P("experiments/p24/apps.rs").resolve(),
        *args,
        "-o",
        "app.exe",
    )
    log = p["run"](w / "app.exe")
    assert "8 passed" in log
    (out / "isolated.txt").write_text(log.strip() + "\n", newline="\n")


def boundary(w, p, out):
    (w / "out").mkdir()
    src = P("experiments/p22-eval/boundary.py").read_text()
    for a, b in [
        ('["boot", "boot,batch"]', '["boot","boot,batch","boot,batch-copy"]'),
        (
            "else n)\n                    if binary",
            'else "copy" if mode.endswith("-copy") else n)\n                    if binary',
        ),
        ("assert len(images) == 9", "assert len(images)==10"),
    ]:
        assert src.count(a) == 1
        src = src.replace(a, b)
    sp.run(
        [sys.executable, "-B", "-", w], check=True, input=src.encode(), env=p["r"].env
    )
    data = p["r"].read(w / "out/boundary.json")
    for v in data.values():
        for name, img in v["images"].items():
            assert ("modules/src/services/requests.rs" in img["files"]) == (
                name in ("word", "gateway", "copy")
            )
            if name in ("word", "gateway", "copy"):
                assert ("modules/src/services/pool.rs" in img["files"]) == (
                    name != "word"
                )
    p["r"].write(out / "boundary.json", data)


def swaps(w, p, out):
    def change(path, a, b):
        f = w / path
        assert f.read_text().count(a) == 1
        f.write_text(f.read_text().replace(a, b))

    for name, role in [
        ("jobs", "pipeline"),
        ("registry", "thermal"),
        ("array", "lifecycle"),
    ]:
        folder = P("systems", role, "src")
        (w / folder / (name + ".rs")).write_text(
            P("experiments/p21", name + ".rs")
            .read_text()
            .replace("tt_mixed", "tt_stages")
        )
    change(
        "systems/thermal/src/main.rs",
        "use tt_modules::execution::Registry as Handlers;",
        "mod registry;use registry::Sparse as Handlers;",
    )
    change("systems/thermal/src/main.rs", "new(Handlers([", "new(Handlers::new([")
    change(
        "systems/pipeline/src/main.rs",
        "type Jobs = transfer::Fifo;",
        "mod jobs; type Jobs=jobs::Ring;",
    )
    change(
        "systems/lifecycle/src/main.rs",
        "type ReadyQueue = Fifo<2>;",
        "mod array;type ReadyQueue=array::Array<2>;",
    )
    change(
        "systems/edge/src/main.rs",
        "type Mode = Auto;",
        "type Mode=tt_modules::services::full::All;",
    )
    change(
        "systems/sampler/src/main.rs",
        "type Port = Direct;",
        "type Port=tt_modules::services::full::Split;",
    )
    src = P("experiments/p17/check.mjs").read_text()
    src = (
        src[: src.index("assert.deepEqual")]
        + """const results=[];
for(const target of [arm,pc]) for(const journal of [true,false]){
 cargo("build","--release","--frozen","-p","tt-mixed","--target",target,"--features",journal?"boot,journal":"boot");
 const image=join(graph.target_directory,target,"release","mixed");
 const output=await start(target,image,"MIX TAG RETRY\\n"+(journal?"MIX LOG 2 ACK\\n":"")+"MIX HOT 80 COOL 22\\n");
 results.push({target,journal,output,sha256:hash(image)});
}
console.log(JSON.stringify(results));"""
    )
    (w / "experiments/p17").mkdir()
    (w / "experiments/p17/check.mjs").write_text(src)
    rows = []
    for script in ["p17/check", "p15/check", "p19/work"]:
        for x in json.loads(
            p["run"]("node", "experiments/" + script + ".mjs", p["r"].deps)
        ):
            x.setdefault("role", "mixed" if "journal" in x else "sampler")
            if "journal" not in x:
                p["inspect"](w / "target" / x["target"] / "release" / x["role"], x)
            if x["role"] in ("sampler", "edge"):
                assert list(x["pool"].values()) == [20]
            rows.append(x)
    assert len(rows) == 14
    p["r"].write(out / "swaps.json", rows)
