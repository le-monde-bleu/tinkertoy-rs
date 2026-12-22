"""Build with only the selected application, recipe and locked dependencies."""

import shutil
import subprocess as sp
import sys
import tempfile
import tomllib
from pathlib import Path

if not __debug__:
    raise SystemExit("assertions required")

Path("target").mkdir(exist_ok=True)
roles = {"monitor", "actuator", "gateway", "lifecycle"}
for role in (["thermal"] if sys.argv[1:] == ["--thermal"] else sorted(roles)):
    recipe = Path("systems", role)
    packages = {
        p["name"] for p in tomllib.loads((recipe / "Cargo.lock").read_text())["package"]
    }
    downstream = role == "thermal"
    if downstream:
        assert {"tt-urgent", "tt-temperature"} <= packages
        assert not packages & {"tt-" + r for r in roles}
    else:
        assert packages & {"tt-" + r for r in roles} == {"tt-" + role}
    assert "tinkertoy-rs" not in packages
    assert ("tt-event" in packages) == (role in {"monitor", "actuator", "thermal"})
    assert ("tt-execution" in packages) == (role != "lifecycle")
    with tempfile.TemporaryDirectory(dir="target") as temp:
        root = Path(temp)
        for folder in [
            recipe,
            "systems/common",
            "boards",
            "platforms",
            "foundation",
            "interfaces",
            "api",
            "protocol",
            "extensions/developer" if downstream else "applications/" + role,
            *(p for p in Path("components").iterdir() if "tt-" + p.name in packages),
        ]:
            shutil.copytree(
                folder, root / folder, ignore=shutil.ignore_patterns("target")
            )
        if "tt-compact" in packages:
            shutil.copytree(
                "extensions/compact",
                root / "extensions/compact",
                ignore=shutil.ignore_patterns("target"),
            )
        for path in [
            *([] if downstream else ["bindings/" + role + ".rs"]),
            "tools/system_build.py",
            "tools/image_paths.py",
        ]:
            (root / path).parent.mkdir(exist_ok=True)
            shutil.copyfile(path, root / path)
        assert not (root / "Cargo.toml").exists()
        if downstream:
            assert not (root / "applications").exists() and not (root / "bindings").exists()
        sp.run([sys.executable, "tools/system_build.py", role], cwd=root, check=True)
        if downstream:
            for target, group in [("thumbv7m-none-eabi", "thermal"), ("i686-unknown-linux-gnu", "ia32")]:
                binary = root / "target/systems" / target / "release" / role
                folder = Path("results/architecture-p7/client", group)
                shutil.copyfile(binary, folder / "isolated.elf")
                from p7_client import verify_isolated
                verify_isolated(folder)
        print(
            "PASS isolated", role, "ARM + IA-32", len(packages), "packages", flush=True
        )
