"""P1 evidence only. Neither firmware nor Cargo invokes this file."""
from pathlib import Path
import hashlib
import io
import json
import os
import runpy
import subprocess
import tempfile
import zipfile

if not __debug__:
    raise RuntimeError("Run without -O")
ROOT = Path(__file__).resolve().parents[2]
BASE = "b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92"
TARGETS = ("thumbv7m-none-eabi", "i686-unknown-linux-gnu")
PACKAGES = {"tt-modules": "modules", "tt-smoke": "systems/smoke"}


def run(*args, cwd=ROOT):
    return subprocess.check_output(args, cwd=cwd)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lf(data):
    return data.replace(b"\r\n", b"\n")


def baseline(tmp):
    # Only read pinned Git objects. Do not use a mutable historical checkout.
    def read(path):
        return run("git", "show", BASE + ":" + path)

    def scope(n):
        return json.loads(read(f"results/open-assembly/n{n}/scope.json"))

    root = "results/open-assembly/n30/"
    manifest = json.loads(read(root + "manifest.json"))
    for path, digest in manifest.items():
        raw = read(path)
        assert sha(lf(raw) if path.startswith("tools/") else raw) == digest, path
        if path.endswith(".zip"):
            archive = raw
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        prefix = "results/open-assembly/n29/"
        files = json.loads(z.read(prefix + "manifest.json"))["files"]
        for path, digest in files.items():
            raw = z.read(path) if path.startswith(prefix) else lf(read(path))
            assert sha(raw) == digest, path
        env = json.loads(z.read("environment.json"))
        start = json.loads(z.read("start30.json"))

    prior = scope(20)
    extended = set(scope(21)["sources"])
    framework = extended & (set(prior["inputs"]) | {
        "components/bounded.rs", "systems/common/node.rs", "systems/common/session.rs"
    })
    scopes = dict(extended=extended, framework=framework, foundation=set(prior["foundation_rust"]))
    script = tmp / "scope.py"
    script.write_bytes(read("tools/n21/scope.py"))
    metrics = runpy.run_path(str(script))["metrics"]
    # Split on the exact LF test boundary before counting the foundation.
    archive = run("git", "archive", "--format=zip", BASE, "--", *sorted(extended))
    expected = scope(30)
    sizes = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for name, paths in scopes.items():
            sizes[name] = metrics({p: lf(z.read(p)) for p in paths})
            assert sizes[name] == expected[name]["n30"], name
    return dict(base=BASE, archive_sha256=manifest[root + "rebuild.zip"],
                outer_entries=len(manifest), inner_entries=len(files),
                historical_rebuild=start, historical_tools=env, metrics=sizes,
                build_inputs={p: sha(lf(read(p))) for p in (
                    "board.ld", "platforms/ia32/link.ld", "assembly/link.rs",
                    "examples/n15/.cargo/config.toml", "examples/n15/gateway/Cargo.toml")})


def workspace(tmp):
    # Validate the actual resolved graph, then build only the listed files in isolation.
    args = ("cargo", "metadata", "--format-version=1", "--frozen")
    graph = json.loads(run(*args))
    packages = {p["id"]: p["name"] for p in graph["packages"]}
    assert set(graph["workspace_members"]) == set(packages)
    assert sorted(packages.values()) == sorted(PACKAGES)
    edges = {packages[n["id"]]: [packages[d] for d in n["dependencies"]]
             for n in graph["resolve"]["nodes"]}
    assert edges == {"tt-smoke": ["tt-modules"], "tt-modules": []}
    for p in graph["packages"]:
        assert Path(p["manifest_path"]).resolve() == ROOT / PACKAGES[p["name"]] / "Cargo.toml"
        assert [t["kind"] for t in p["targets"]] == [["lib"]]
    files = ["Cargo.toml", "Cargo.lock", "modules/Cargo.toml", "modules/src/lib.rs",
             "modules/src/services.rs", "systems/smoke/Cargo.toml", "systems/smoke/src/lib.rs"]
    build = tmp / "workspace"
    inputs = {}
    for path in files:
        dst = build / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        data = lf((ROOT / path).read_bytes())
        dst.write_bytes(data)
        inputs[path] = sha(data)
    os.environ["CARGO_TARGET_DIR"] = str(tmp / "artifacts")
    os.environ["CARGO_INCREMENTAL"] = "0"
    for target in TARGETS:
        run("cargo", "build", "--workspace", "--release", "--frozen", "--target", target, cwd=build)
    run("cargo", "test", "--workspace", "--lib", "--frozen", cwd=build)
    return dict(graph=edges, inputs=inputs, library_targets=list(TARGETS),
                rustc=run("rustc", "-Vv").decode().splitlines(), cargo=run("cargo", "-V").decode().strip())


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="tt-p1-") as path:
        tmp = Path(path)
        result = dict(n30=baseline(tmp), p1=workspace(tmp))
    report = Path(__file__).with_name("baseline.json")
    if report.exists():
        assert json.loads(report.read_bytes()) == result, "P1 receipt mismatch"
    else:
        report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf8")
    print("PASS N30 archive, scope, P1 graph, isolated builds and host tests")
