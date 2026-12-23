from pathlib import Path
import sys, json, shutil, tarfile

sys.path.insert(0, "tools/release27")
from rebuild import requirements

w = Path.cwd()
src = Path(sys.argv[1]).resolve()
for name in (".emu", "target/ia32/node_modules"):
    shutil.copytree(src / name, w / name, ignore=shutil.ignore_patterns("__pycache__"))
for name in ("seabios.bin", "package-lock.json", "package.json"):
    p = Path("target/ia32") / name
    shutil.copyfile(src / p, w / p)
(w / "target/ref").mkdir()
fixed = json.loads((w / "results/paper/r27/inputs.json").read_bytes())
import hashlib

for path in (src / "target/ref").glob("*.tar"):
    p = path.relative_to(src)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == fixed[p.as_posix()]
    shutil.copyfile(path, w / p)
    with tarfile.open(w / p) as t:
        t.extractall(w / p.with_suffix(""), filter="data")
inputs = requirements(w)
assert inputs == fixed
(w / "target/pins36.json").write_text(
    json.dumps(inputs, sort_keys=True, indent=2) + "\n"
)
print(len(inputs), "pins pass")
