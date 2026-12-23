"""R34 equal-input ARM / IA-32 differential boots. Run from repository root."""

import sys, shutil, tempfile, json, hashlib, csv, io
from pathlib import Path

sys.path[:0] = ["tools/route_a", "sdk", "tools/paper"]
import compose, model21 as m
from interaction16 import exercise
from verify16 import Replay
from platform20 import stack, message
from compare23 import measure
import edge24 as edge

ROOT = Path("results/paper/r34")
MODES = ("full", "auto", "manual")


def options(mode, manual="none", peer=None, withdraw=()):
    return dict(
        mode=mode,
        manual=manual if mode == "manual" else None,
        peer=peer,
        withdraw=withdraw,
    )


def key(plan):
    values = {k: v for k, v in plan.items() if k != "contracts"}
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def table(f, header, rows, record):
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(header.split())
    w.writerows(rows)
    if record:
        f.parent.mkdir(exist_ok=True, parents=True)
        f.write_text(stream.getvalue(), newline="\n")
    assert f.read_text() == stream.getvalue(), f


def capture(app, d, arch, opts, role, inputs, record):
    name = "lifecycle" if role == "lifecycle" else "monitor"
    img = d / (name + ".elf")
    if record and not ("--resume" in sys.argv and (d / "trace.json").is_file()):
        work = Path("target") / ("r34-" + role + "-" + arch)
        image = work / img.name
        compose.build(app, image.resolve(), arch, **opts)
        with m.device(work.name, name) if arch == "arm" else m.pc(role, image) as sock:
            sock.settimeout(35)
            if role == "lifecycle":
                log = m.receive(sock, m.oracle(inputs).encode()).decode()
            else:
                sp = stack(image, arch)
                m.receive(sock, message(0, sp))
                if role == "edge":
                    log = []
                    edge.drive(
                        sock, sp, 1024 if arch == "arm" else 4096, True, True, log
                    )
                else:
                    log = exercise(sock, *inputs)
        d.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(image, img)
        if arch == "arm":
            shutil.copyfile(image.with_suffix(".ram"), img.with_suffix(".ram"))
        (d / "system.toml").write_text((app / "system.toml").read_text(), newline="\n")
        (d / "trace.json").write_text(json.dumps(log) + "\n", newline="\n")
    assert (d / "system.toml").read_text() == (app / "system.toml").read_text()
    log = json.loads((d / "trace.json").read_bytes())
    if role == "lifecycle":
        assert log == m.oracle(inputs)
        values = m.sizes(img, arch)
    elif role == "sampler":
        replay = Replay(log)
        assert exercise(replay, *inputs) == log and not replay.items
        values = measure(img, arch)
    else:
        edge.drive(
            None, stack(img, arch), 1024 if arch == "arm" else 4096, True, True, log
        )
        values = measure(img, arch)
    return log, values, hashlib.sha256(img.read_bytes()).hexdigest()


def history(arch, record):
    base = ROOT / "history" / arch
    ref = list(
        csv.DictReader(Path("results/paper/r26/assembly.csv").read_text().splitlines())
    )
    ref = [r for r in ref if r["case"] == "E"]
    assert (
        len(ref) == 24
        and len({(r["queue"], r["protocol"], r["shared"], r["buffers"]) for r in ref})
        == 24
    )
    rows = []
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        app = Path(tmp).resolve() / "client"
        compose.create("sampler", app)
        for i, r in enumerate(ref):
            q, p, h, b = (
                r["queue"],
                r["protocol"],
                r["shared"] == "True",
                int(r["buffers"]),
            )
            good = r["legal"] == "True"
            assert good == (not h or b == 1 or p == "Tagged")
            cfg = f'role="sampler"\nqueue="{q}"\nprotocol="{p}"\nshared={str(h).lower()}\nbuffers={b}\npool="slots"\n'
            (app / "system.toml").write_text(cfg)
            generated = None
            for mode in MODES:
                opts = options(
                    mode,
                    peer=dict(Tagged="tagged", OneShot="single", Draining="drain")[p],
                )
                try:
                    plan = compose.checked_plan(app, arch, **opts)
                except ValueError as exc:
                    assert not good and "overlapping clients" in str(exc), exc
                    rows.append([i, mode, 0, 0, "rejected", 0, "", "", "", "", ""])
                    continue
                assert good
                if generated is None:
                    generated = key(plan)
                    log, values, sha = capture(
                        app, base / str(i), arch, opts, "sampler", (p, h, b), record
                    )
                assert key(plan) == generated and not plan["contracts"]["guards"]
                rows.append(
                    [
                        i,
                        mode,
                        1,
                        1,
                        "linked" if mode == "full" else "identical-input",
                        len(log),
                        *values,
                        sha,
                    ]
                )
            print(arch, i, good, flush=True)
    table(
        base / "matrix.csv",
        "index mode legal accepted link frames file static_or_loaded msp task sha256",
        rows,
        record,
    )


CASES = [
    ("default", {}, "none", []),
    ("linked", dict(queue="linked"), "none", []),
    ("buddy", dict(allocator="buddy"), "none", []),
    ("kill", dict(exit="kill"), "none", []),
    ("new", dict(queue="linked", allocator="buddy"), "both", []),
    ("no-ready", {}, "ready", ["ready"]),
    ("no-book", {}, "book", ["book"]),
    ("no-proof", {}, "both", ["ready", "book"]),
]


def compare(arch, record):
    base = ROOT / "comparison" / arch
    rows = []
    for label, params, manual, withdraw in CASES + [("edge", {}, "none", [])]:
        role = "edge" if label == "edge" else "lifecycle"
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            app = Path(tmp).resolve() / "client"
            compose.create(role, app)
            if role == "lifecycle":
                cfg = m.config(params)
                (app / "system.toml").write_text(m.manifest(cfg))
            traces = []
            for mode in MODES:
                opts = options(mode, manual, withdraw=withdraw)
                plan = compose.checked_plan(app, arch, **opts)
                guards = plan["contracts"]["guards"]
                expect = "both" if mode == "full" and role == "lifecycle" else manual
                assert (
                    guards
                    == dict(
                        both=["book", "ready"], none=[], book=["book"], ready=["ready"]
                    )[expect]
                )
                folder = base / label / mode
                log, values, sha = capture(
                    app,
                    folder,
                    arch,
                    opts,
                    role,
                    cfg["scheduler"] if role == "lifecycle" else None,
                    record,
                )
                info = plan["contracts"]
                if record:
                    (folder / "decision.json").write_text(
                        json.dumps(info, indent=2) + "\n", newline="\n"
                    )
                assert json.loads((folder / "decision.json").read_bytes()) == info
                if role == "edge":
                    log = [(r["tx"], r["rx"]) for r in log]
                traces.append(log)
                rows.append([label, mode, expect, *values, sha])
                print(arch, label, mode, values, flush=True)
            assert traces[0] == traces[1] == traces[2]
    table(
        base / "matrix.csv",
        "case mode guards file static_or_loaded msp task sha256",
        rows,
        record,
    )


if __name__ == "__main__":
    assert __debug__
    for arch in ("arm", "ia32"):
        if arch in sys.argv or not {"arm", "ia32"}.intersection(sys.argv):
            for kind, op in [("history", history), ("compare", compare)]:
                if kind in sys.argv or not {"history", "compare"}.intersection(
                    sys.argv
                ):
                    op(arch, "--record" in sys.argv)
