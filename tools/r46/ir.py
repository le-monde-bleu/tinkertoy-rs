"""Unpublished companion builds. Emit debug LTO IR and an ELF; compare PT_LOAD to the release."""

from pathlib import Path
import sys, subprocess as sp, shutil, tempfile, json, hashlib, io, csv

sys.path[:0] = ["sdk", "target/r44/.emu"]
import kit
from elftools.elf.elffile import ELFFile


def loads(raw):
    e = ELFFile(io.BytesIO(raw))
    return [
        (s["p_vaddr"], s["p_memsz"], s["p_flags"], s.data())
        for s in e.iter_segments()
        if s["p_type"] == "PT_LOAD"
    ]


def main():
    d = Path("target/ir46").resolve()
    d.mkdir(exist_ok=True)
    normal = sp.run
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "kit"
        kit.export(root)
        kit.ROOT = root
        kit.LIB = root / "src/foundation"
        kit.TARGETS = {
            k: (t, b, root / link.relative_to(Path.cwd()))
            for k, (t, b, link) in kit.TARGETS.items()
        }
        for row in csv.DictReader(
            Path("results/foundation/r44/samples.csv").read_text().splitlines()
        ):
            name = row["case"]
            arch = row["arch"]
            prefix = d / (arch + "-" + name)
            package = Path("downstream") / (
                name if name in ("hello", "dual") else "custom"
            )
            spec = kit.config(package)
            spec["features"] = {
                "first": ["pool", "first"],
                "standard": ["standard"],
                "pool": ["pool"],
            }.get(name, [])
            steps = []

            def record(args, *a, **kw):
                if args[0] == "rustc" and "--target" in args:
                    args = [*args, "-Cdebuginfo=2"]
                    if "--crate-type=bin" in args:
                        args.extend(
                            [
                                "--emit=llvm-ir="
                                + str(prefix.with_suffix(".ll"))
                                + ",link"
                            ]
                        )
                    steps.append(
                        [
                            str(v).replace(str(root), "$SDK").replace(str(d), "$IR")
                            for v in args
                        ]
                    )
                return normal(args, *a, **kw)

            sp.run = record
            try:
                raw = kit.candidate(package / "src/lib.rs", arch, **spec)
            finally:
                sp.run = normal
            release = kit.candidate(package / "src/lib.rs", arch, **spec)
            assert hashlib.sha256(release).hexdigest() == row["sha256"]
            same = loads(raw) == loads(release)
            info = dict(
                arch=arch,
                case=name,
                release=row["sha256"],
                same_load=same,
                commands=steps,
            )
            prefix.with_suffix(".json").write_text(
                json.dumps(info, indent=2) + "\n", newline="\n"
            )
            print(prefix.name, same, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
