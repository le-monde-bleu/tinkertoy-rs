"""One-factor builds against the Safe Rust baseline, in a private target folder."""

import io
import tarfile
import json
import shutil
import subprocess as sp
import sys
import tempfile
from pathlib import Path

from measure import ELFFile, layout

base = "514cd33f71547ddd0695f52873d47badb975d1af"
out = Path("results/2026-12-18-opt/variants.json")


def original(file):
    return sp.check_output(["git", "show", base + ":" + file]).decode()


def run(root, *cmd):
    sp.run(cmd, cwd=root, check=True)


def sizes(image):
    with image.open("rb") as f:
        elf = ELFFile(f)
        return [
            sum(s[k] for s in elf.iter_segments() if s["p_type"] == "PT_LOAD")
            for k in ("p_filesz", "p_memsz")
        ]


def build(root):
    # The historical ablation must not pick up later firmware changes.
    revision = "9dd8b9dcccd0cad04a28a85f6ff10c52e7159ea3"
    archive = sp.check_output(["git", "archive", revision, "src", "examples", "ia32"])
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        frozen = {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}
    for name, data in frozen.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(data)
    for file in (
        "Cargo.toml",
        "Cargo.lock",
        "board.ld",
        "tools/ia32.py",
        "tools/build.py",
    ):
        (root / file).parent.mkdir(exist_ok=True)
        shutil.copyfile(file, root / file)
    # Reuse the two verified build prerequisites. --build never runs v86.
    for name in ("seabios.bin", "node_modules/v86/build/v86.wasm"):
        file = Path("target/ia32") / name
        (root / file).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, root / file)

    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

    result = {}
    board = "examples/board/mod.rs"
    old = original(board)
    new = frozen[board].decode()
    single = new[
        new.index("    // valid() already") : new.index(
            "    let slot = (sp - bottom())"
        )
    ]
    assert (
        "if COUNT == 1" in single and old.count("    let slot = (sp - bottom())") == 1
    )
    for key, source in [
        ("baseline", old),
        (
            "single_only",
            old.replace(
                "    let slot = (sp - bottom())",
                single + "    let slot = (sp - bottom())",
            ),
        ),
        ("checks_only", new.replace(single, "")),
        ("both", new),
    ]:
        (root / board).write_text(source)
        run(root, sys.executable, "tools/build.py")
        info = result[key] = {}
        for role in ("actuator", "gateway"):
            image = root / "target/rust" / (role + ".elf")
            with image.open("rb") as f:
                e = ELFFile(f)
                sym = e.get_section_by_name(".symtab").get_symbol_by_name("handle")[0]
                text = e.get_section_by_name(".text")
                i = (sym["st_value"] & ~1) - text["sh_addr"]
                ins = Cs(CS_ARCH_ARM, CS_MODE_THUMB).disasm(text.data()[i : i + 16], 0)
                info[role] = dict(
                    flash=layout(image)[0],
                    handle=sym["st_size"],
                    entry=[x.mnemonic + " " + x.op_str for x in list(ins)[:4]],
                )

    for key, use_checks, inline in [
        ("baseline", False, False),
        ("inline_only", False, True),
        ("checks_only", True, False),
        ("both", True, True),
    ]:
        for name in (
            "apps",
            "app_events",
            "app_gateway",
            "app_lifecycle",
            "pc",
            "policies",
        ):
            file = "ia32/" + name + ".rs"
            (root / file).write_text(
                frozen[file].decode() if use_checks else original(file)
            )
        file = "src/task.rs"
        (root / file).write_text(frozen[file].decode() if inline else original(file))
        run(root, sys.executable, "tools/ia32.py", "--build")
        result.setdefault(key, {})["ia32"] = {
            p.stem: sizes(p) for p in sorted((root / "target/ia32").glob("*.elf"))
        }
    return result


if __name__ == "__main__":
    # Use a nine-character directory like safecheck. Longer absolute paths
    # changed some IA-32 PT_LOAD sizes by up to 16 bytes in this toolchain.
    with tempfile.TemporaryDirectory(dir="target", prefix="o") as tmp:
        data = build(Path(tmp))
    if "--write" in sys.argv:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=2) + "\n")
    assert json.loads(out.read_text()) == data
