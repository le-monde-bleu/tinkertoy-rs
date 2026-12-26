"""Compile the foundation before installing any caller. No root crate, applications or router."""

from pathlib import Path as P
import hashlib, json, shutil, sys, tempfile, subprocess as sp

sys.path.insert(0, "tools/n10")
from boot import board, measure, sha
from external import targets, env, rust

assert __debug__
out = P("results/open-assembly/n21")
out.mkdir(exist_ok=True, parents=True)
files = """assembly/Cargo.toml assembly/src/lib.rs assembly/port.rs assembly/arm.rs assembly/ia32.rs
assembly/link.rs board.ld platforms/arm/board/switch.s platforms/ia32/boot.s platforms/ia32/pc.rs platforms/ia32/link.ld""".split()


def copy(p):
    f = d / p
    f.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(p, f)


def cargo(cwd, *args, reason=None, host=False):
    tool = (
        ["cargo", "+nightly-2025-02-01", "miri"]
        if args[0] == "miri"
        else [str(rust / "cargo.exe")]
    )
    if args[0] == "miri":
        args = args[1:]
    r = sp.run(
        tool + list(args),
        cwd=cwd,
        env=None if host else env,
        capture_output=True,
        text=True,
        errors="replace",
    )
    if reason:
        assert r.returncode == 101 and reason in r.stderr, (args, r.stderr[-1300:])
        return dict(exit=r.returncode, diagnostic=reason)
    assert not r.returncode, (args, r.stderr[-1600:])
    return r.stdout


results = {}
with tempfile.TemporaryDirectory(prefix="tt-foundation-", dir=P.home()) as tmp:
    d = P(tmp)
    for file in files:
        copy(file)
    lib = d / "assembly"
    assert not (d / "src").exists() and not (lib / "entry.rs").exists()
    cargo(lib, "generate-lockfile", "--offline")
    graph = json.loads(cargo(lib, "metadata", "--format-version", "1", "--frozen"))
    (package,) = graph["packages"]
    assert package["name"] == "tt-startup" and not package["dependencies"]
    results["inputs"] = {k: sha(d / k) for k in files}
    for a, t in targets.items():
        # Same board flags as downstream builds, with no consumer present.
        cfg = P("examples/n20/.cargo/config.toml").read_text()
        (lib / ".cargo").mkdir(exist_ok=True)
        (lib / ".cargo/config.toml").write_text(cfg)
        cargo(lib, "build", "--frozen", "--lib", "--release", "--target", t)
        rlib = lib / "target" / t / "release/libtt_startup.rlib"
        results[a] = dict(rlib=sha(rlib), bytes=rlib.stat().st_size)
        print("independent", a, flush=True)
    for mode in ("host", "miri"):
        log = cargo(
            lib,
            *(["miri"] if mode == "miri" else []),
            "test",
            "--frozen",
            "--lib",
            host=True
        )
        tests = [
            s.split()[1]
            for s in log.splitlines()
            if s.startswith("test ") and s.endswith(" ... ok")
        ]
        assert sorted(tests) == [
            "tests::checked_handoff",
            "tests::geometry",
            "tests::nesting",
            "tests::reuse",
        ], log
        results[mode] = sorted(tests)
        print(mode, tests, flush=True)
    for name in ("Cargo.toml", "Cargo.lock", ".cargo/config.toml", "src/main.rs"):
        copy("examples/n20/" + name)
    client = d / "examples/n20"
    graph = json.loads(cargo(client, "metadata", "--format-version", "1", "--frozen"))
    results["graph"] = {
        p["name"]: [dep["name"] for dep in p["dependencies"]] for p in graph["packages"]
    }
    assert results["graph"] == {"isolated-image": ["tt-startup"], "tt-startup": []}
    for a, t in targets.items():
        opts = ["build", "--frozen", "--release", "--target", t]
        for case, flags, expected in [
            ("switch", [], b"MW2W3."),
            ("local", ["--features", "local"], b"M34."),
        ]:
            cargo(client, *opts, *flags)
            work = P("target") / ("n20-" + a + "-" + case)
            work.mkdir(exist_ok=True, parents=True)
            image = work / "monitor.elf"
            shutil.copyfile(client / "target" / t / "release/isolated-image", image)
            with image.open("rb") as f:
                elf = board.ELFFile(f)
                names = [
                    s.name for s in elf.get_section_by_name(".symtab").iter_symbols()
                ]
                assert not any("__rust_alloc" in n or "__rg_alloc" in n for n in names)
                assert set(
                    ["boot", "handle"] if a == "arm" else ["setup", "route"]
                ) <= set(names)
                sections = {
                    s.name: s.data_size
                    for s in elf.iter_sections()
                    if s["sh_flags"] & 2
                }
            with (
                board.device(work.name, "monitor")
                if a == "arm"
                else board.pc("pipeline", image)
            ) as sock:
                sock.settimeout(30)
                serial = board.receive(sock, expected)
            results[a][case] = dict(
                serial=serial.decode(), sha=sha(image), sections=sections
            )
            print(a, case, serial, flush=True)
        path = client / "src/main.rs"
        source = path.read_text()
        for case, code, reason in [
            ("private", "fn bad(io:Device){ let _=io.pair; }", "E0616"),
            (
                "raw",
                "fn bad(){ unsafe { core::ptr::read_volatile(&1); } }",
                "usage of an `unsafe` block",
            ),
            ("unknown", "use tt_dispatch::Router;", "E0432"),
        ]:
            path.write_text(source + "\n" + code + "\n")
            results[a][case] = cargo(client, *opts, reason=reason)
        path.write_text(source)
    assert results["inputs"] == {k: sha(d / k) for k in files}
(out / "isolation.json").write_text(
    json.dumps(results, indent=2, sort_keys=True) + "\n", newline="\n"
)
print("PASS isolated foundation, two injected policies on both ports")
