import io, json, gzip, subprocess as sp, sys, os, hashlib, shutil, tarfile, tempfile
from pathlib import Path as P

pin = "d85212af67ce1400627af3692886b7bcfcee352a"
here = P("experiments/phase1").resolve()
deps = P("../tinkertoy-rs-open/target").resolve()
cpp = P("../tinkertoy-rs/target/ref").resolve()
env = dict(
    os.environ,
    CARGO_INCREMENTAL="0",
    P9_ONLY="arm,pc,p9,cpp,gateway,monitor,actuator",
    PYTHONDONTWRITEBYTECODE="1",
)
for k in (
    "CARGO_TARGET_DIR",
    "RUSTFLAGS",
    "CARGO_ENCODED_RUSTFLAGS",
    "CARGO_PROFILE_RELEASE_DEBUG",
    "RUSTC_BOOTSTRAP",
):
    env.pop(k, None)


def write(p, obj):
    p.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def prepare(w):
    w.mkdir()
    # Paths inside the pinned Git archive retain the original tools/ layout.
    paths = ".cargo Cargo.toml Cargo.lock foundation modules composition systems/smoke systems/irrigation apps/monitor apps/actuator apps/gateway experiments/machine.mjs experiments/p1/baseline.json experiments/p9/check.mjs experiments/p10 experiments/p3/downstream experiments/p5/scan.rs tools/trace_sp.rs tools/measure.py tools/active_report.py tools/board.py tools/cpp.py results/2026-12-18-acceptance/accept-apps".split()
    paths += [
        "results/2026-12-18/cpp-" + role + ".elf"
        for role in ("monitor", "actuator", "gateway")
    ]
    data = sp.check_output(["git", "archive", pin, *paths])
    with tarfile.open(fileobj=io.BytesIO(data)) as arc:
        for m in arc:
            if m.isfile():
                p = w / m.name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(arc.extractfile(m).read())
    (w / "out").mkdir()
    write(
        w / "out/inputs.json",
        dict(
            pin=pin,
            archive=hashlib.sha256(data).hexdigest(),
            rustc=sp.check_output(["rustc", "-Vv"]).decode(),
        ),
    )


def compare(w):
    out = w / "out"
    for name in ("cpp.py", "trace.py"):
        if name == "trace.py":
            rows = json.loads(
                sp.check_output(
                    ["node", "experiments/p9/check.mjs", deps], cwd=w, env=env
                )
            )
            assert len(rows["results"]) == 9
            write(out / "p9.json", rows)
        sp.run(
            [sys.executable, "-B", "experiments/p10/" + name, w], env=env, check=True
        )
    downstream(w)


def downstream(w):
    with tempfile.TemporaryDirectory(prefix="phase1-ext-", dir=P.home()) as tmp:
        for mode in ["field", "routes"]:
            rows = json.loads(
                sp.check_output(
                    ["node", "experiments/p10/field.mjs", deps, P(tmp) / mode, mode],
                    cwd=w,
                    env=env,
                )
            )
            write(w / "out" / (mode + ".json"), rows)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("python -B experiments/phase1/run.py NEW_DIRECTORY")
    dest = P(sys.argv[1]).resolve()
    if dest.exists():
        raise FileExistsError(dest)
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            pin,
            "--",
            "experiments/p10",
            "experiments/p1011",
            "experiments/p1",
            "experiments/tools",
        ],
        check=True,
    )
    with tempfile.TemporaryDirectory(prefix="ph1-", dir=P.home()) as tmp:
        w = P(tmp) / "clean"
        prepare(w)
        compare(w)
        for command in [
            ["pathcheck.py"],
            ["replace.py"],
            ["perf.py", "rtt", "guest"],
            ["report.py"],
            ["verify.py"],
        ]:
            name, *args = command
            sp.run(
                [
                    sys.executable,
                    "-B",
                    here / name,
                    w / "out" if name == "verify.py" else w,
                    *args,
                ],
                check=True,
                env=env,
            )
        shutil.copytree(w / "out", dest)
