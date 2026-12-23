"""R28 capture groups. Invoke from the integration root, without python -O."""

from variants import ROOT, b, e, Path, sys, sp, tempfile, shutil, sub
import run26, test26, measure26


BASE = ROOT.parent / "r27/rebuild"
b.ROOT = run26.ROOT = test26.ROOT = ROOT
b.OUT = measure26.OUT = ROOT / "matched"
measure26.WORK = Path("target/matched28")
run26.REG = ROOT / "regression"
run26.PREV = BASE


def images():
    # Keep exactly the same platform entry. Only experimental stand-ins need
    # the new constructor name. The actual B/C/D/Q bodies are frozen.
    prepare = b.prepare

    def adapter(dst, case, arch):
        prepare(dst, case, arch)
        if case != "E":
            p = dst / "src/lib.rs"
            p.write_text(
                sub(p.read_text(), "pub fn new(", "pub fn pair("), newline="\n"
            )

    b.prepare = adapter
    try:
        b.images()
    finally:
        b.prepare = prepare


def host():
    test26.ablate()
    test26.host()
    assert (ROOT / "behavior.csv").read_text() == (BASE / "behavior.csv").read_text()
    # Also exercise the production pair constructor with both sealed FIFOs.
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        dst = Path(tmp) / "components/control"
        shutil.copytree(
            "components/control", dst, ignore=shutil.ignore_patterns("target")
        )
        shutil.copytree("src/contracts", Path(tmp) / "src/contracts")
        src = (
            (b.SRC / "test.rs")
            .read_text()
            .replace("::new(&mut data)", "::pair(&mut data)")
        )
        assert src.count("::pair(") == 2
        out = ["queue,words,digest,exhaustion"]
        for q in ["Ring", "Shift"]:
            (dst / "src/main.rs").write_text(src.replace("Ring", q))
            result = (
                sp.check_output(["cargo", "run", "--offline", "--release"], cwd=dst)
                .decode()
                .strip()
            )
            assert "E," + result in (ROOT / "behavior.csv").read_text().splitlines()
            out.append(q + "," + result)
        (ROOT / "pair.csv").write_text("\n".join(out) + "\n", newline="\n")


def boots(mode):
    if mode == "trace" and not measure26.DLL.exists():
        measure26.build()
    for arch in e.ARCHES:
        for i, order in enumerate(measure26.ORDERS):
            for case in order:
                measure26.sample(arch, case, i, mode)


if __name__ == "__main__":
    assert __debug__
    ROOT.mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1]
    if cmd in ("--clients", "--features", "--extensions"):
        run26.main()
    elif cmd == "images":
        images()
    elif cmd == "history":
        b.historical()
    elif cmd == "host":
        host()
    elif cmd in ("trace", "time"):
        boots(cmd)
    else:
        raise ValueError(cmd)
