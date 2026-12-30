"""Check source boundaries without adding framework or build dependencies."""

import json
import re
import subprocess as sp
import tempfile
from pathlib import Path

root = Path("modules/src").resolve()
# Compile each module with only the preceding dependencies available.
edges = {
    "memory": [],
    "syscall": [],
    "dispatcher": ["syscall"],
    "task": ["memory", "syscall"],
    "scheduler": ["task"],
    "execution": ["scheduler", "task"],
    "services": ["dispatcher", "scheduler", "task", "syscall"],
}
assert set(re.findall(r"pub mod (\w+);", (root / "lib.rs").read_text())) == set(edges)
graph = json.loads(
    sp.check_output(["cargo", "metadata", "--format-version=1", "--frozen"])
)
for p in graph["packages"]:
    if p["name"] in ("tt-startup", "tt-modules", "tt-composition") or p[
        "name"
    ].startswith("demo-"):
        normal = {d["name"]: d["optional"] for d in p["dependencies"] if not d["kind"]}
        expected = {}
        if p["name"] == "tt-composition":
            expected["tt-modules"] = False
            if "machine" in p["features"]:
                assert p["features"]["machine"] == ["dep:tt-startup"]
                expected["tt-startup"] = True
        assert normal == expected, (p["name"], normal)


def closure(name, path=()):
    assert name not in path, path
    return {name}.union(*(closure(d, path + (name,)) for d in edges[name]))


def declaration(name):
    p = root / (name + ".rs")
    if not p.exists():
        p = root / name / "mod.rs"
    return f'#[path="{p.as_posix()}"] pub mod {name};\n'


def probe(body, failure=None):
    r = sp.run(
        ["rustc", "--edition=2021", "--crate-type=rlib", "--crate-name=check", "-"],
        input="#![no_std]\n#![forbid(unsafe_code)]\n" + body,
        encoding='utf8',
        capture_output=True,
        cwd=tmp,
    )
    if failure:
        assert r.returncode and all(x in r.stderr for x in failure), r.stderr
    else:
        assert not r.returncode, r.stderr


with tempfile.TemporaryDirectory(prefix="tt-edges-") as tmp:
    for name in edges:
        probe("".join(map(declaration, sorted(closure(name)))))
        print(name, "OK")
    # task is required for the lifecycle contract. Reject concrete imports.
    for file in (root / "services").rglob("*.rs"):
        code = re.sub(r"//.*", "", file.read_text())
        assert not re.search(r"\bController\b|task::\s*\*", code), file
    prefix = (
        declaration("syscall")
        + """
use syscall::*;
struct Port;
impl Catalog<Port> for Port {
    const IDS:[bool;256]={let mut ids=[false;256];ids[32]=true;ids};
}
struct Read;
impl Operation for Read {
    const ID:u8=32;
    type Reply=u8;
    fn encode(self)->u32 {0}
    fn decode(_:u32)->Option<Self>{Some(Read)}
}
impl Provides<Port,Read> for Port {}
pub fn run(){let _=Client::<Port,_,Port>::new(|_,_|0).request(Read);}
"""
    )
    probe(prefix)
    probe(
        prefix.replace("ids[32]=true", "ids[32]=false"),
        ("E0080", "missing typed service"),
    )
    probe(
        prefix.replace("impl Provides<Port,Read> for Port {}", ""),
        ("E0599", "Provides"),
    )
    probe(
        prefix.replace("32;", "4;").replace("ids[32]", "ids[4]"),
        ("E0080", "missing typed service"),
    )
    print("direct client OK, absent ID / missing witness / reserved ID rejected")
