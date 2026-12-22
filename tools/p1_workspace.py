"""Exercise each component alone and a downstream app without the root facade."""

import json
from pathlib import Path
import subprocess as sp
import tempfile

edges = {
    "foundation": [],
    "interfaces": [],
    "memory": ["foundation"],
    "scheduler": ["interfaces"],
    "event": ["interfaces"],
    "task": ["interfaces", "memory", "scheduler"],
    "execution": ["interfaces", "scheduler", "task"],
    "services": ["protocol"],
    "api": [],
    "protocol": [],
    "monitor": ["api", "protocol"],
    "actuator": ["api", "protocol"],
    "gateway": ["api", "protocol"],
    "lifecycle": ["api"],
}
targets = ["thumbv7m-none-eabi", "i686-unknown-linux-gnu"]
locks = ["--offline", "--locked"]


def check():
    metadata = json.loads(
        sp.check_output(["cargo", "metadata", "--format-version", "1", *locks])
    )
    members = {
        p["name"]: p
        for p in metadata["packages"]
        if p["id"] in metadata["workspace_members"]
    }
    expected = {"tt-" + name for name in edges}
    assert set(members) == expected | {"tinkertoy-rs"}
    for name, p in members.items():
        dependencies = {d["name"] for d in p["dependencies"]}
        if name == "tinkertoy-rs":
            assert dependencies == expected - {
                "tt-foundation",
                "tt-interfaces",
                "tt-protocol",
            }
            assert {d["name"] for d in p["dependencies"] if d["kind"] == "dev"} == {
                "tt-api",
                "tt-monitor",
                "tt-actuator",
                "tt-gateway",
                "tt-lifecycle",
            }
        else:
            assert dependencies == {"tt-" + n for n in edges[name[3:]]}, name
        code = Path(p["manifest_path"]).parent.joinpath("src/lib.rs").read_text()
        assert "#![no_std]" in code and "#![forbid(unsafe_code)]" in code
    for target in targets:
        for name in sorted(expected):
            sp.run(
                [
                    "cargo",
                    "check",
                    *locks,
                    "-p",
                    name,
                    "--target",
                    target,
                    "--no-default-features",
                ],
                check=True,
            )
    print("PASS 15 packages, 28 standalone checks")
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        client = Path(tmp)
        deps = ""
        for name in ["tt-memory", "tt-scheduler", "tt-task"]:
            folder = Path(members[name]["manifest_path"]).parent
            deps += f"{name} = {{ path = {json.dumps(folder.as_posix(), ensure_ascii=False)} }}\n"
        (client / "Cargo.toml").write_text(
            '[workspace]\n[package]\nname="independent-client"\nversion="0.1.0"\nedition="2021"\n[dependencies]\n'
            + deps,
            encoding="utf8",
        )
        (client / "src").mkdir()
        (client / "src/lib.rs").write_text(
            """#![no_std]
#![forbid(unsafe_code)]
use tt_task::controller::Controller;
use tt_memory::memory::{Allocator, Constant, FreeList};
use tt_scheduler::scheduler::{assembly::*, Multi, RoundRobin};
tt_scheduler::schedule_profile!(Routes {Create=>Higher, Terminate=>Standard});
type Engine = Multi<2,1,true,RoundRobin,Fifo<2>>;
type Tasks = Controller<FreeList<2>,Constant<8>,2,1,true,Assembler<Engine,Routes>,()>;
pub fn cycle() {
    let fresh = Engine::fresh(2, RoundRobin, Fifo::default()).profile();
    let mut tasks = Tasks::from_fresh(Allocator::new(FreeList::new(128)),fresh);
    for _ in 0..6 {
        assert_eq!(tasks.create(64,0,|b|Some(b.offset()+32)),Ok(0));
        tasks.terminate().unwrap();
        assert_eq!(tasks.current(),None);
    }
}
#[test]
fn reuse(){cycle()}
"""
        )
        sp.run(["cargo", "test", "--offline", "--lib"], cwd=client, check=True)
        for target in targets:
            sp.run(
                ["cargo", "build", "--release", *locks, "--target", target],
                cwd=client,
                check=True,
            )
        assert "tinkertoy-rs" not in (client / "Cargo.lock").read_text()
    print(
        "PASS downstream composition without tinkertoy-rs on host, Cortex-M3 and IA-32"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    check()
