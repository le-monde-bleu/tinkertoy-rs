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
extra = "--recipes" in sys.argv
smoke = "--defaults" in sys.argv
dest = P("results/open-assembly/n21") / (
    ("recipes-" if extra else "defaults-" if smoke else "") + a
)
dest.mkdir(parents=True, exist_ok=True)

work = P("target") / (
    ("recipes21-" if extra else "defaults21-" if smoke else "final21-") + a
)
work.mkdir(exist_ok=True)
src = work / "source"


def copy():
    for d in (
        "src",
        "components",
        "assembly",
        "platforms",
        "apps",
        "systems",
        "examples/n15",
    ):
        shutil.copytree(
            d,
            src / d,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target", "cargo-home", "downstream"),
        )
    for f in ("Cargo.toml", "board.ld"):
        shutil.copyfile(f, src / f)


copy()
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
        if not smoke:
            (src / "systems/lifecycle/src/system.rs").write_text(s + "\n", newline="\n")
        return ["bounded-sparse"] if f else []
    return sorted(features(cfgs[k.split("/")[-1]]))


def boot(r, k, image):
    if r == "lifecycle":
        key = k.split("/")[-1]
        replay.boot(a, key, "n21-defaults" if smoke else "n15", lc[key], image)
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


rows = csv.DictReader(P("results/native/n7/coverage.csv").open())
if extra:
    rows = [
        dict(
            arch=a, role="lifecycle", case=k, key="native/" + a + "/" + k, result="plan"
        )
        for k in recipes
    ]
for row in rows:
    if row["arch"] != a:
        continue
    r, k = row["role"], row["key"]
    if (
        len(sys.argv) > 2
        and not sys.argv[2].startswith("--")
        and r not in sys.argv[2].split(",")
    ):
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
        with image.open("rb") as f:
            names = [
                s.name
                for s in board.ELFFile(f).get_section_by_name(".symtab").iter_symbols()
            ]
        assert not any(
            x in n
            for n in names
            for x in (
                "__rust_alloc",
                "__rg_alloc",
                "__rust_realloc",
                "__rust_dealloc",
                "__rdl_alloc",
            )
        )
        rec["no_heap"] = True
        if not flags:
            shutil.copyfile(image, work / ("default-" + r + ".elf"))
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
