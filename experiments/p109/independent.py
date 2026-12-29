"""Build each application from just its manifest and source outside the repository."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

results = {}
for name in ("monitor", "actuator", "gateway"):
    app = Path("apps") / name
    with tempfile.TemporaryDirectory(dir=Path.home(), prefix="p109-") as tmp:
        shutil.copyfile(app / "Cargo.toml", Path(tmp) / "Cargo.toml")
        shutil.copytree(app / "src", Path(tmp) / "src")

        def cargo(*args):
            return subprocess.check_output(["cargo", *args], cwd=tmp)

        cargo("test", "--offline", "--lib")
        graph = json.loads(cargo("metadata", "--frozen", "--format-version=1"))
        (package,) = graph["packages"]
        assert package["name"] == "demo-" + name and not package["dependencies"]
        assert Path(graph["workspace_root"]).resolve() == Path(tmp).resolve()
        targets = ["thumbv7m-none-eabi", "i686-unknown-linux-gnu"]
        for target in targets:
            cargo("build", "--release", "--frozen", "--target", target)
        results[name] = dict(dependencies=[], host_tests="passed", built=targets)
print(json.dumps(results, indent=2))
