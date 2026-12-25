"""Measure actual Cargo artifacts against frozen SDK observations."""

import csv, json, shutil, subprocess as sp, sys, hashlib
from pathlib import Path as P
# Only the historical oracle uses the frozen R36 SDK. Never replace the
# candidate checker, ELF or its evidence with the baseline.
import os
if "N10_R36" in os.environ:
    oracle = P(os.environ["N10_R36"]).resolve()
    assert sp.check_output(["git","-C",oracle,"rev-parse","HEAD"],text=True).strip() == "6ab3f0e4372546619b2c816e57063401ff15431b"
    sys.path.insert(0, str(oracle / "sdk"))
    import compose, resource_contracts
    assert resource_contracts.ROOT == oracle and compose.ROOT == oracle
from observe import out, binary, targets, sha

sys.path[:0] = ["tools/n5", "tools/r34"]
import matrix34 as old
from run5 import check, board, measure
from verify import semantic

m = old.m
baseline = P("results/paper/r35")
metrics = "file static_or_loaded msp task".split()


def read(p):
    return list(csv.DictReader(p.read_text().splitlines()))


def save(p, header, rows):
    with (out / p).open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)


def boot(f, arch, role, inputs, previous):
    w = P("target") / ("measure6-" + arch)
    w.mkdir(exist_ok=True)
    name = "lifecycle" if role == "lifecycle" else "monitor"
    image = w / (name + ".elf")
    shutil.copyfile(f, image)
    with m.device(w.name, name) if arch == "arm" else m.pc(role, image) as sock:
        sock.settimeout(40)
        if role == "lifecycle":
            log = m.receive(
                sock, m.oracle(m.config(inputs)["scheduler"]).encode()
            ).decode()
            assert log == previous
        else:
            base = board.stack(image, arch)
            board.receive(sock, board.message(0, base))
            log = check(sock, role, inputs, arch, base)
    if role == "lifecycle":
        return log, m.sizes(image, arch)
    if role == "sampler":
        assert json.loads(json.dumps(log)) == previous
    else:

        def values(t):
            return [[x["path"], x["tx"], x["rx"]] for x in t]

        ref = baseline / "comparison" / arch / "edge/full/monitor.elf"
        assert semantic(inputs, values(log), arch, base) == semantic(
            inputs, values(previous), arch, board.stack(ref, arch)
        )
        log = values(log)
    return log, measure(image, arch)


def compare(arch, phase):
    samples = phase == "sampler"
    folder = baseline / ("history" if samples else "comparison") / arch
    rows = read(folder / "matrix.csv")
    configs = [r for r in read(P("results/paper/r26/assembly.csv")) if r["case"] == "E"]
    decisions = []
    sizes = []
    traces = {}
    keys = {}
    bad = 0
    for r in rows:
        label = r["index" if samples else "case"]
        mode = r["mode"]
        case = label + "-" + mode
        root = P("target/n6") / arch / (phase + "-" + case)
        if samples and r["legal"] == "0":
            assert "overlap needs tagged" in root.with_suffix(".log").read_text()
            bad += 1
            continue
        flags = root.with_suffix(".flags").read_text().strip()
        cfg = root.with_suffix(".cfg").read_text().strip().split(",")
        role = "sampler" if samples else "edge" if label == "edge" else "lifecycle"
        f = root.with_suffix(".elf")
        native = root.with_suffix(".csv").read_text()
        actual = list(csv.reader(native.splitlines()))
        if samples:
            d = configs[int(label)]
            inputs = dict(
                role=role,
                protocol=d["protocol"],
                shared=d["shared"] == "True",
                buffers=int(d["buffers"]),
                queue=d["queue"],
                pool="slots",
            )
            previous = folder / label
            peer = dict(Tagged="tagged", OneShot="single", Draining="drain")[
                inputs["protocol"]
            ]
            import tempfile

            with tempfile.TemporaryDirectory(dir="target") as tmp:
                app = P(tmp).resolve() / "client"
                old.compose.create(role, app)
                shutil.copyfile(previous / "system.toml", app / "system.toml")
                hist = old.compose.checked_plan(
                    app, arch, **old.options(mode, peer=peer)
                )["contracts"]
        else:
            previous = folder / label / mode
            hist = json.loads((previous / "decision.json").read_bytes())
            inputs = next(
                (p for k, p, *_ in old.CASES if k == label),
                dict(role=role, clients=2, scheduler="preempt"),
            )
        expected = [
            [
                v["obligation"],
                v["owner"],
                v["location"],
                v["action"],
                v["reason"],
                "+".join(v["evidence"]),
            ]
            for v in hist["decisions"]
        ]
        replay = sp.check_output([binary, "historical", arch, role, flags], text=True)
        assert list(csv.reader(replay.splitlines())) == expected, (
            case,
            replay,
            expected,
        )
        assert native.replace("matched N6", "matched R33") == replay
        assert (
            sorted(x[0] for x in actual if x[0] in ["ready", "book"] and x[3] == "keep")
            == hist["guards"]
        )
        assert sorted("n6_omit_" + x[0] for x in actual if x[3] == "omit") == sorted(
            x for x in cfg if "omit" in x
        )
        for x in actual:
            decisions.append([arch, role, label, mode, *x])
        ref = json.loads((previous / "trace.json").read_bytes())
        log, values = boot(f, arch, role, inputs, ref)
        t = hashlib.sha256(json.dumps(log).encode()).hexdigest()
        traces[t] = log
        if mode == "full":
            keys[label] = t
        assert t == keys[label]
        delta = [
            int(v) - int(r[k]) if v != "" else ""
            for k, v in zip(metrics, values, strict=True)
        ]
        sizes.append(
            [
                arch,
                role,
                label,
                mode,
                flags,
                "+".join(hist["guards"]) or "none",
                *values,
                *delta,
                sha(f),
                t,
            ]
        )
        print(arch, case, values, delta, flush=True)
    assert (len(sizes), bad) == ((60, 12) if samples else (27, 0))
    prefix = phase + "-" + arch
    save(
        prefix + "-decisions.csv",
        "arch role case mode obligation owner location action reason evidence",
        decisions,
    )
    save(
        prefix + "-sizes.csv",
        "arch role case mode features guards file static_or_loaded msp task delta_file delta_static_or_loaded delta_msp delta_task sha256 trace",
        sizes,
    )
    (out / (prefix + "-uart.json")).write_text(
        json.dumps(traces, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    assert __debug__
    if sys.argv[2] == "n1":
        arch = sys.argv[1]
        stem = P("target/n6") / arch / "n1-default-manual"
        f = stem.with_suffix(".elf")
        assert stem.with_suffix(".flags").read_text().strip() == "manual,both"
        assert "omit" not in stem.with_suffix(".cfg").read_text()
        trace = json.loads(
            (baseline / "comparison" / arch / "default/full/trace.json").read_bytes()
        )
        log, values = boot(f, arch, "lifecycle", {}, trace)
        rows = list(
            csv.DictReader(
                stem.with_suffix(".csv").read_text().splitlines(),
                fieldnames="obligation owner location action reason evidence".split(),
            )
        )
        (out / f"n1-{arch}.json").write_text(
            json.dumps(
                dict(decisions=rows, sha256=sha(f), trace=log, sizes=values), indent=2
            )
            + "\n"
        )
    else:
        compare(*sys.argv[1:])
