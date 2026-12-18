"""Add one validation back at a time in a disposable R9 checkout."""

import io, os, tarfile, subprocess as sp, tempfile, zipfile, shutil
from pathlib import Path
from cost import REVS, OUT
from run import ROOT, FILES, tr

changes = {
    "scan": (
        "lifecycle",
        "controller",
        "Self::from_empty(stacks, fresh.consume())",
        "Self::assemble(stacks, fresh.consume())",
    ),
    "utf8": (
        "gateway",
        "wire",
        "        for part in [",
        "        core::str::from_utf8(host?).ok()?;\n        core::str::from_utf8(path?).ok()?;\n        for part in [",
    ),
    "bounds": (
        "actuator",
        "kernel",
        "for i in 1..N {\n            if i > self.len {\n                break;\n            }\n            self.ready[i - 1] = self.ready[i].take()",
        "for i in 0..self.len {\n            self.ready[i] = self.ready[i + 1].take()",
    ),
}


def main():
    out = OUT.resolve()
    out.mkdir(exist_ok=True)
    raw = sp.check_output(["git", "archive", REVS["R9"], *FILES])
    os.environ["PATH"] = (
        str(next((ROOT / "target").glob("xpack-qemu-*/bin")))
        + os.pathsep
        + os.environ["PATH"]
    )
    for name, (role, module, old, new) in changes.items():
        with tempfile.TemporaryDirectory(dir=ROOT / "target") as d:
            with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
                tar.extractall(d, filter="data")
            os.chdir(d)
            try:
                path = Path("src", module + ".rs")
                text = path.read_text(encoding="utf8")
                assert text.count(old) == 1
                path.write_text(text.replace(old, new), encoding="utf8", newline="\n")
                Path("target/rust").mkdir(parents=True)
                for file in [
                    "tools/trace_sp.rs",
                    "results/2026-12-18-ia32/summary.json",
                ]:
                    Path(file).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ROOT / file, file)
                tr.build()
                sp.run(
                    [
                        "cargo",
                        "rustc",
                        "--locked",
                        "--offline",
                        "--release",
                        "--target",
                        "thumbv7m-none-eabi",
                        "--example",
                        role,
                        "--",
                        "-C",
                        "link-arg=-Tboard.ld",
                    ],
                    check=True,
                )
                image = Path("target/rust", role + ".elf")
                shutil.copyfile(
                    Path("target/thumbv7m-none-eabi/release/examples", role), image
                )
                with zipfile.ZipFile(
                    out / (name + ".zip"), "w", zipfile.ZIP_DEFLATED
                ) as z:
                    z.write(image, role + ".elf")
                    for i in range(3):
                        folder = Path("target", str(i))
                        tr.run("rust", role, folder, True)
                        for f in ["meta.json", "changes.bin", "end.ram"]:
                            z.write(folder / f, f"{role}/{i}/{f}")
                        print(name, i, flush=True)
            finally:
                os.chdir(ROOT)


if __name__ == "__main__":
    main()
