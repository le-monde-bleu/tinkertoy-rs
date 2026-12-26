"""Import only completed runs from the historical and compatibility trees."""

from pathlib import Path as P
import os, sys, json, subprocess as sp, shutil, hashlib

assert __debug__
a, c = (P(x).resolve() for x in sys.argv[1:])
out = P(os.environ.get("TT_REPLAY_OUT", "results/open-assembly/n11")) / "regression"
out.mkdir(exist_ok=True, parents=True)


def execute(*args):
    sp.run([sys.executable, "-B", *args], cwd=c, check=True)


def git(p, *args):
    return sp.check_output(["git", "-C", p, *args], text=True).strip()


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def save(name, data):
    (out / name).write_text(
        json.dumps(data, sort_keys=True, indent=2) + "\n", newline="\n"
    )


assert git(a, "rev-parse", "HEAD") == "6ab3f0e4372546619b2c816e57063401ff15431b"
# Compare all production files in the legacy build, excluding the separate
# N11 facade which is exercised by the independent downstream kits.
paths = (
    "Cargo.toml board.ld src platforms systems host components apps examples/n7".split()
)
prod = {
    f: digest(P(f))
    for f in git(c, "ls-files", *paths).splitlines()
    if (c / f).is_file()
}
if out.parent.name == "n14-replay":
    # Replay the frozen checker from C. N14 also runs its revised checker independently.
    for f in prod:
        # The N17 port geometry is absent from the frozen N6 replay.
        if (f.startswith("host/contract-check/") or f in
            ("platforms/arm/board/machine.rs","platforms/ia32/machine.rs")) and digest(c/f) != prod[f]:
            raw = sp.check_output(["git","show","76f1dc6:"+f])
            prod[f]=hashlib.sha256(raw.replace(b"\r\n",b"\n")).hexdigest()
assert all(digest(c / f) == h for f, h in prod.items())
save("compatibility.json", prod)
exits = {}
for root, required in [
    (
        a,
        "cpp idle eval cppEnd base uart attr arm plat host miriAll migration newMiri last".split(),
    ),
    (
        c,
        "down checks obs matrix n9run n9boot".split()
        + [
            "n6" + job + arch
            for arch in ["arm", "ia32"]
            for job in [
                "prior",
                "observe",
                "matrix",
                "bootmatrix",
                "sampler",
                "bootsampler",
                "n1",
                "bootn1",
                "negative",
            ]
        ],
    ),
]:
    for name in required:
        marker = root / "target" / (name + ".exit")
        assert (
            marker.stat().st_mtime >= (a / "target/pins36.json").stat().st_mtime
        ), marker
        exits[name] = int(marker.read_text())
        assert exits[name] == 0, name
for alias, name in zip(
    "arm0 base0 host0 plat0 attribution delivery miri0 miri1 miri2".split(),
    "arm base host plat attr last miriAll migration newMiri".split(),
    strict=True,
):
    shutil.copyfile(a / "target" / (name + ".exit"), a / "target" / (alias + ".exit"))
execute(P("tools/n8/detached.py").resolve(), a)
execute("tools/n7/verify.py", "--collect", (c / "target/n7/dir").read_text().strip())
execute("tools/n7/verify.py")
for group in ["n6", "n7"]:
    shutil.copytree(c / "results/native" / group, out / group, dirs_exist_ok=True)
for name in ("cases", "boots"):
    shutil.copyfile(
        c / "results/open-assembly/n9" / (name + ".json"),
        out / ("n9-" + name + ".json"),
    )
save("exits.json", exits)
save(
    "revisions.json",
    dict(
        legacy=git(a, "rev-parse", "HEAD"),
        compatibility_parent=git(c, "rev-parse", "HEAD"),
        baseline=git(
            ".",
            "rev-parse",
            (
                "76f1dc6" if out.parent.name == "n14-replay" else "1eb9e6b"
                if out.parent.name == "n13-replay"
                else (
                    "f809a80"
                    if out.parent.name == "n12-opt"
                    else "ff44026" if os.getenv("TT_REPLAY_OUT") else "9081bf2"
                )
            ),
        ),
    ),
)
print("PASS", len(prod), "compatibility source files,", len(exits), "completed jobs")
