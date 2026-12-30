"""Run from repo root. Windows tool paths follow the P22 comparison."""

from pathlib import Path as P
import tempfile, subprocess as sp, os, sys, shutil

assert __debug__
pin = "586007ed703a7c344cd02f339c569b4812b9b498"
dest = P(sys.argv[1]).resolve()
env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")


def run(w, *jobs):
    def call(script, *args):
        print(script, args, flush=True)
        sp.run(
            [sys.executable, "-B", "experiments/" + script + ".py", w, *args],
            env=env,
            check=True,
        )

    for job in jobs:
        if job in ("stage", "ports", "cpp", "rust"):
            src = (
                P("experiments/p22-eval/build.py")
                .read_text()
                .replace("c6d4740ee700c551a6892dd57eb9578173db7bfc", pin)
            )
            sp.run(
                [sys.executable, "-B", "-", w, job],
                input=src.encode(),
                env=env,
                check=True,
            )
        elif job == "loop":
            call("compare/loop", "cpp", "rust", "word", "freertos", "zephyr")
        elif job == "trace":
            for trial in [[], ["trial2"], ["trial3"]]:
                call("compare/measurements", "trace", "freertos", "zephyr", *trial)
        elif job == "perf":
            call("compare/measurements", "rtt", "guest")
        elif job == "layout":
            call("compare/layout")
        elif job == "size":
            call("p25-eval/size")
        elif job == "events":
            call("p25-eval/events")
        elif job == "archive":
            call("p22-eval/archive")
        elif job == "save":
            shutil.copytree(w / "out", dest)
        else:
            raise ValueError(job)


if len(sys.argv) > 2:
    run(P(sys.argv[2]).resolve(), *sys.argv[3:])
else:
    assert not dest.exists()
    with tempfile.TemporaryDirectory(prefix="tt25eval-", dir=P.home()) as d:
        run(
            P(d),
            "stage",
            "ports",
            "cpp",
            "rust",
            "size",
            "loop",
            "trace",
            "layout",
            "perf",
            "events",
            "archive",
            "save",
        )

    if dest.exists():
        sp.run(
            [sys.executable, "-B", "experiments/p25-eval/audit.py", dest],
            env=env,
            check=True,
        )
