"""Rebuild each N8 candidate. Python drives tests only."""

import sys, json, csv, shutil, subprocess
from pathlib import Path as P

sys.path[:0] = ["tools/n10", "tools/n5", "tools/n4"]
import external as ext
import run5, replay
from n5.verify import features
from run5 import board, measure

assert __debug__
a = sys.argv[1]
dest = P("results/open-assembly/n15") / a
dest.mkdir(parents=True, exist_ok=True)
controls = "--controls" in sys.argv
work = P("target") / (("twins-" if controls else "trial-") + a)
work.mkdir(exist_ok=True)
src = work / "source"
for file in subprocess.check_output(
    [
        "git",
        "ls-files",
        "Cargo.toml",
        "board.ld",
        "src",
        "components",
        "platforms",
        "apps",
        "systems",
    ],
    text=True,
).splitlines():
    p = P(file)
    if (
        p.suffix in (".rs", ".s", ".ld", ".toml")
        and p.name not in ("role-build.rs", "build.rs", "system.toml")
        and not (
            file.startswith("systems/")
            and p.name == "Cargo.toml"
            and p.parent.name != "staging"
        )
    ):
        (src / p).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(p, src / p)
shutil.copytree(
    "examples/n15",
    src / "examples/n15",
    dirs_exist_ok=True,
    ignore=shutil.ignore_patterns("downstream", "target", "cargo-home"),
)
cfgs = {k: v for k, v, _ in run5.candidates(a)}
recipes = {
    k: (f, s)
    for k, f, s in (
        l.split("|") for l in P("tools/n4/recipes.txt").read_text().splitlines()
    )
}
lc = dict(replay.recipes())


def select(r, k):
    if r == "pipeline":
        return [
            v
            for i, v in enumerate("dense dynamic multi shift slots".split())
            if int(k.split("/")[-1]) >> i & 1
        ]
    if r in ("monitor", "actuator"):
        return [[], ["replace"], ["fixed"]][int(k.split("/")[-1])]
    if r == "gateway":
        return ["fmt"] if k == "fmt" else []
    if r == "thermal":
        return []
    if r == "lifecycle":
        f, s = recipes[k.split("/")[-1]]
        (src / "systems/lifecycle/src/system.rs").write_text(s + "\n", newline="\n")
        return [f] if f else []
    return sorted(features(cfgs[k.split("/")[-1]]))


def boot(r, k, image):
    if r == "lifecycle":
        key = k.split("/")[-1]
        replay.boot(a, key, "n15", lc[key], image)
        return json.loads(image.with_suffix(".json").read_bytes())["trace"]
    sp = (
        board.stack(image, a)
        if r != "gateway" and (a == "arm" or r != "pipeline")
        else None
    )
    with board.device(work.name, "monitor") if a == "arm" else board.pc(r, image) as s:
        s.settimeout(40)
        if r in ("edge", "sampler"):
            board.receive(s, board.message(0, sp))
            c = cfgs[k.split("/")[-1]]
            frames = run5.check(s, r, c, a, sp)
            run5.check(None, r, c, a, sp, frames)
            return frames
        if r == "thermal":
            frames = [["", board.receive(s, board.message(15, sp)).hex()]]
            for tx, rx in json.loads(
                (
                    P("results/paper/r23/downstream") / a / "thermal/frames.json"
                ).read_bytes()
            )[1:]:
                if tx:
                    s.sendall(bytes.fromhex(tx))
                frames.append([tx, board.receive(s, bytes.fromhex(rx)).hex()])
            return frames
        return board.exercise_role(s, r, sp)


def sizes(role, image):
    if role == "lifecycle":
        # The lifecycle harness executes lifecycle.elf in its own scratch folder.
        return json.loads(image.with_suffix(".json").read_bytes())["sizes"]
    return measure(image, a)


if controls:
    # Reproduce the same source path lengths and identical bin path. Only the
    # legacy board script expects its linker files one directory closer.
    for item in ["board.ld", "platforms/ia32/link.ld"]:
        destfile = src / "examples" / item
        destfile.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(item, destfile)
    for path in ["systems/common/build.rs", "systems/role-build.rs"]:
        shutil.copyfile(path, src / path)
    for role, case in dict(
        monitor="0",
        actuator="0",
        gateway="0",
        thermal="0",
        pipeline="31",
        edge="12",
        sampler="10",
        lifecycle="default",
    ).items():
        if "--life" in sys.argv and role != "lifecycle":
            continue
        trial = json.loads((dest / (role + "-" + case + ".json")).read_bytes())
        assert not trial["features"]
        cargo = src / "examples/n15" / role
        script = (
            "role-build.rs" if role in ("thermal", "gateway") else "common/build.rs"
        )
        manifest = cargo / "Cargo.toml"
        text = manifest.read_text().replace(
            "[package]", f'[package]\nbuild="../../../systems/{script}"'
        )
        import re

        manifest.write_text(re.sub("field-[a-z]+", "image-" + role, text), newline="\n")
        shutil.copyfile(P("systems") / role / "Cargo.lock", cargo / "Cargo.lock")
        target = ext.targets[a]
        path = work.resolve() / "cache"
        ext.cargo(
            cargo.resolve(),
            "build",
            "--frozen",
            "--release",
            "--target",
            target,
            extra={"CARGO_TARGET_DIR": str(path)},
        )
        image = work / "monitor.elf"
        shutil.copyfile(path / target / "release/node", image)
        rec = dict(
            sha256=ext.sha(image),
            frames=boot(role, trial["key"], image),
            sizes=sizes(role, image),
        )
        with image.open("rb") as f:
            rec["sections"] = {
                s.name: s.data_size
                for s in board.ELFFile(f).iter_sections()
                if s["sh_flags"] & 2
            }
        print(role, rec["sizes"], trial["sizes"], flush=True)
        (dest / ("control-" + role + ".json")).write_text(
            json.dumps(rec, indent=2) + "\n", newline="\n"
        )
        if role == "edge":
            shutil.copyfile(image, work / "before.elf")
            # Build the real package again, using the same runtime paths.
            shutil.copyfile(P("examples/n15/edge/Cargo.toml"), manifest)
            shutil.copyfile(P("examples/n15/edge/Cargo.lock"), cargo / "Cargo.lock")
            ext.cargo(
                cargo.resolve(),
                "build",
                "--frozen",
                "--release",
                "--target",
                target,
                extra={"CARGO_TARGET_DIR": str(path)},
            )
            shutil.copyfile(path / target / "release/node", work / "after.elf")
    sys.exit(0)

for row in csv.DictReader(P("results/native/n7/coverage.csv").open()):
    if row["arch"] != a:
        continue
    r, k = row["role"], row["key"]
    if "--life" in sys.argv and r != "lifecycle":
        continue
    out = dest / (r + "-" + row["case"] + ".json")
    if out.exists() and "--resume" in sys.argv:
        continue
    if (
        "--defaults" in sys.argv
        and r == "lifecycle"
        and k != "native/" + a + "/default"
    ):
        continue
    flags = select(r, k)
    if "--defaults" in sys.argv and flags:
        continue
    print(a, r, k, flags, flush=True)
    reason = (
        None if row["result"] == "plan" else "overlapping clients require wire tags"
    )
    opts = ["--features", ",".join(flags)] if flags else []
    target = ext.targets[a]
    path = work.resolve() / "cache"
    err = ext.cargo(
        (src / "examples/n15" / r).resolve(),
        "build",
        "--frozen",
        "--release",
        "--target",
        target,
        *opts,
        extra={"CARGO_TARGET_DIR": str(path)},
        reason=reason,
    )
    rec = dict(row, features=flags, diagnostic=err)
    if not err:
        image = work / "monitor.elf"
        shutil.copyfile(path / target / "release/node", image)
        rec.update(
            sha256=ext.sha(image), frames=boot(r, k, image), sizes=sizes(r, image)
        )
        with image.open("rb") as f:
            rec["sections"] = {
                s.name: s.data_size
                for s in board.ELFFile(f).iter_sections()
                if s["sh_flags"] & 2
            }
        if r == "edge":
            rec["base"] = board.stack(image, a)
    out.write_text(json.dumps(rec, indent=2) + "\n", newline="\n")
