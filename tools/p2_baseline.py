"""Build P1 with the P2 IA-32 driver. Change no Rust, assembly or linker inputs."""

import io, shutil, subprocess as sp, sys, tempfile, zipfile
from pathlib import Path
from p2 import BASE, OUT


def main(p7=None):
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        root = Path(tmp)
        files = [
            "board.ld",
            "firmware.ld",
            "Cargo.toml",
            "Cargo.lock",
            "components",
            "foundation",
            "interfaces",
            "src",
            "ia32",
            "tools",
            "examples",
            "tests",
        ]
        with zipfile.ZipFile(
            io.BytesIO(
                sp.check_output(["git", "archive", "--format=zip", BASE, *files])
            )
        ) as z:
            z.extractall(root)
        for dep in [".emu", "target/ia32/node_modules"]:
            shutil.copytree(dep, root / dep)
        shutil.copyfile("target/ia32/seabios.bin", root / "target/ia32/seabios.bin")
        # Keep the historical build independent of later application packages.
        rev = "4472a4dc5c0f346b370779cc369096288bbf60bc"
        (root / "tools/ia32_abi.py").write_bytes(
            sp.check_output(["git", "show", rev + ":tools/ia32_abi.py"])
        )
        driver = (
            sp.check_output(["git", "show", rev + ":tools/ia32.py"])
            .decode("utf8")
            .replace("boards/pc/link.ld", "ia32/link.ld")
        )
        (root / "tools/ia32.py").write_text(driver, encoding="utf8")
        sp.run([sys.executable, "tools/ia32.py"], cwd=root, check=True)
        if p7:
            import p1
            for dep in Path("target").glob("xpack-qemu-*"):
                shutil.copytree(dep, root / dep)
            (root / p1.AFTER).mkdir(parents=True)
            for cmd in ["build.py", "build.py --fmt", "build.py --stack-exp",
                        "round12/arm.py --p1 --write", "board.py rust 1000",
                        "board.py fmt 1000 gateway"]:
                p1.run("tools/" + cmd, root)
            for group in ("rust", "fmt", "stack-exp"):
                source = root / "target" / group
                for f in source.iterdir():
                    if f.suffix in (".elf", ".ram") or f.name == "times.json":
                        (p7 / group).mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(f, p7 / group / f.name)
            shutil.copytree(root / p1.AFTER, p7 / "lifecycle", dirs_exist_ok=True)
        dest = p7 / "ia32" if p7 else OUT / "p1-lto"
        dest.mkdir(exist_ok=True, parents=True)
        for p in (root / "target/ia32").glob("*.elf"):
            shutil.copyfile(p, dest / p.name)
        shutil.copyfile(root / "target/ia32/policies.json", dest / "policies.json")


if __name__ == "__main__":
    main()
