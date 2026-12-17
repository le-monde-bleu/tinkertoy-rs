"""Build the original ARM kernels from pinned Git trees. Run from project root."""

from pathlib import Path
import subprocess as sp


pins = {
    "Kernel-Moisture": "74094b9b6563e9ecf1314f5107fd6a575af22367",
    "Kernel-Actuator": "e1cfe22e68e9c7d54e6a49e8f83f5c69641f318d",
    "Kernel-Gateway": "9fd3f730039201cdaec994689cd6cc39cce0e3c1",
    "EmulationController": "f7c94e73fba1a6d77f8d99c85d038907e40dcb7d",
}
root = Path("target/ref")
root.mkdir(parents=True, exist_ok=True)


def export(name, sha):
    repo = Path("target/upstream") / name
    if not repo.exists():
        sp.run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "https://github.com/0xTinkertoy/" + name + ".git",
                repo,
            ],
            check=True,
        )
    git = ["git", "-C", repo]
    if sp.run(git + ["cat-file", "-e", sha], stderr=sp.DEVNULL).returncode:
        sp.run(git + ["fetch", "--depth", "1", "origin", sha], check=True)
    dest = root / name
    dest.mkdir(exist_ok=True)
    archive = root / (name + ".tar")
    sp.run(git + ["archive", "-o", archive.resolve(), sha], check=True)
    sp.run(["tar", "-xf", archive, "-C", dest], check=True)
    return git


for name, sha in pins.items():
    git = export(name, sha)
    if name.startswith("Kernel"):
        tree = sp.check_output(git + ["ls-tree", sha + ":Dependencies"], text=True)
        if "deps" in globals():
            assert deps == tree
        deps = tree
for line in deps.splitlines():
    _, _, sha, name = line.split()
    export(name, sha)
print(deps, flush=True)
