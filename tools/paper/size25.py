"""Same-path comparison, varying only the R24 assertion syntax in the middle arm."""

import csv, io, json, shutil, subprocess as sp, sys, tempfile, zipfile
from pathlib import Path
from control25 import PIN, FILES, e
from compare23 import measure, ELFFile, sha

OUT = Path("results/paper/r25/size")
CHECK = "--check" in sys.argv


def main():
    assert __debug__
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow("case arch file loaded msp task fmt_symbol_bytes sha256".split())
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        base = Path(tmp).resolve()
        fw = base / "fw"
        app = base / "edge-client"
        for case in ("r24", "plain", "r25"):
            if not CHECK:
                if case == "r24":
                    with zipfile.ZipFile(
                        io.BytesIO(
                            sp.check_output(
                                ["git", "archive", "--format=zip", PIN, *FILES]
                            )
                        )
                    ) as z:
                        z.extractall(fw)
                    sp.run(
                        [sys.executable, fw / "sdk/compose.py", "new", "edge", app],
                        check=True,
                    )
                elif case == "plain":
                    p = fw / "platforms/shared/edge.rs"
                    a = p.read_text()
                    old = "assert_eq!(pool.take(slot).unwrap() >= 80, hot);"
                    assert a.count(old) == 1
                    p.write_text(
                        a.replace(
                            old, "assert!((pool.take(slot).unwrap() >= 80) == hot);"
                        ),
                        newline="\n",
                    )
                else:
                    shutil.rmtree(fw)
                    fw.mkdir()
                    for f in FILES:
                        if Path(f).is_dir():
                            shutil.copytree(
                                f,
                                fw / f,
                                ignore=shutil.ignore_patterns("target", "__pycache__"),
                            )
                        else:
                            shutil.copyfile(f, fw / f)
            for arch in e.ARCHES:
                folder = OUT / case / arch
                image = folder / "monitor.elf"
                if not CHECK:
                    e.capture(fw, app, folder, arch, True, True)
                assert (folder / "system.toml").read_text() == Path(
                    "apps/edge/system.toml"
                ).read_text()
                e.drive(
                    None,
                    e.stack(image, arch),
                    1024 if arch == "arm" else 4096,
                    True,
                    True,
                    json.loads((folder / "uart.json").read_bytes()),
                )
                with image.open("rb") as f:
                    symbols = ELFFile(f).get_section_by_name(".symtab")
                    fmt = sum(
                        {
                            (s["st_value"], s["st_size"]): s["st_size"]
                            for s in symbols.iter_symbols()
                            if s["st_info"]["type"] == "STT_FUNC" and "3fmt" in s.name
                        }.values()
                    )
                w.writerow([case, arch, *measure(image, arch), fmt, sha(image)])
                print(case, arch, fmt, flush=True)
    if not CHECK:
        (OUT / "summary.csv").write_text(stream.getvalue(), newline="\n")
    assert (OUT / "summary.csv").read_text() == stream.getvalue()


if __name__ == "__main__":
    main()
