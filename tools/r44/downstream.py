"""Rebuild in a fresh external SDK with no root workspace, Git metadata or application adapters."""

from pathlib import Path
import sys, json, os, subprocess as sp, hashlib, shutil, tempfile
from audit44 import OUT, table
from clients import boot
from elftools.elf.elffile import ELFFile
import io


def require(ok, why):
    if not ok:
        raise ValueError(why)


def snapshot(root):
    return {
        p.relative_to(root)
        .as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n"))
        .hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file() and "downstream" not in p.parts
    }


def main(root):
    env = dict(
        os.environ,
        PYTHONPATH=str(Path("target/r44/.emu").resolve()),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
    )
    require(not root.is_relative_to(Path.cwd()), "requires external directory")
    sp.run(
        [sys.executable, "-B", "sdk/compose.py", "foundation", "export", root],
        check=True,
    )
    before = snapshot(root)
    require(
        not (root / "Cargo.toml").exists() and not (root / "src/lib.rs").exists(),
        "workspace leaked",
    )
    shutil.copytree(
        "downstream", root / "downstream", ignore=shutil.ignore_patterns("target")
    )
    rows = []
    counts = []
    evidence = {}
    denied = []
    cargo_checks = []

    def invoke(pkg, arch, out, error=None):
        r = sp.run(
            [sys.executable, "-B", "sdk/kit.py", pkg, "--platform", arch, "-o", out],
            cwd=root,
            env=env,
            text=True,
            encoding="utf8",
            capture_output=True,
        )
        if error:
            require(
                r.returncode != 0 and error in r.stderr and not out.exists(),
                r.stderr[-1200:],
            )
            denied.append([arch, error])
            return
        require(r.returncode == 0, r.stderr[-1200:])
        return json.loads(r.stdout)

    for name, limit in [("hello", 10), ("dual", 30), ("custom", 100)]:
        pkg = root / "downstream" / name
        source = pkg / "src/lib.rs"
        sp.run(
            ["rustfmt", "--edition", "2021", "--check", source], check=True, cwd=root
        )
        body = source.read_text()
        require(
            list(pkg.rglob("*.rs")) == [source]
            and "#![no_std]" in body
            and "#![forbid(unsafe_code)]" in body,
            "source inventory",
        )
        loc = lambda s: sum(
            bool(l.strip()) and not l.lstrip().startswith("//") for l in s.splitlines()
        )
        require(loc(body) <= limit, "line target")
        config = pkg / "system.toml"
        base = config.read_text()
        counts.append(
            [
                name,
                limit,
                loc(body),
                loc((pkg / "Cargo.toml").read_text()),
                loc(base),
                0,
            ]
        )
        for label, features in [(name, [])] + (
            [
                ("standard", ["standard"]),
                ("pool", ["pool"]),
                ("first", ["pool", "first"]),
            ]
            if name == "custom"
            else []
        ):
            config.write_text(base.replace("[]", json.dumps(features)), newline="\n")
            for arch in ("arm", "ia32"):
                key = arch + "-" + label
                out = pkg / (key + ".elf")
                # Verify the independent developer manifest too. The trusted
                # image builder never delegates linking to the client package.
                target, board = (
                    ("thumbv7m-none-eabi", "lm3s811")
                    if arch == "arm"
                    else ("i686-unknown-linux-gnu", "ia32")
                )
                flags = ["tt-foundation/" + board, *features]
                if name == "custom":
                    flags.append("tt-foundation/timer")
                if name == "hello":
                    flags.append("tt-foundation/event-only")
                sp.run(
                    [
                        "cargo",
                        "check",
                        "--offline",
                        "--target",
                        target,
                        "--features",
                        ",".join(flags),
                    ],
                    cwd=pkg,
                    env=env,
                    check=True,
                )
                cargo_checks.append([key, target, flags])
                cert = invoke(pkg, arch, out)
                raw = out.read_bytes()
                require(hashlib.sha256(raw).hexdigest() == cert["sha256"], "artifact")
                trace = boot(arch, out).decode()
                expected = {
                    "hello": "Hello World!",
                    "dual": "A1 B1 A2 B2",
                    "custom": "A1 TICK A2 B1 B2",
                    "standard": "A1 TICK B1 A2 B2",
                    "pool": "A1 HIGH TICK A2 B1 B2",
                    "first": "A1 LOW TICK A2 B1 B2",
                }[label]
                require(
                    trace
                    == (expected if label == "hello" else expected.replace(" ", "\n"))
                    + "\nDONE\n",
                    trace,
                )
                e = ELFFile(io.BytesIO(raw))
                symbols = {
                    s.name: s["st_size"]
                    for s in e.get_section_by_name(".symtab").iter_symbols()
                }
                for part, expected_present in {
                    "wait_tick": name == "custom",
                    "client6choose": label in ("custom", "pool", "first"),
                    "memory6sample": label in ("pool", "first"),
                    "__rust_alloc": False,
                    "kmalloc": False,
                    "tinkertoy_rs": False,
                    "tt_check": True,
                    "TT_WINDOW": True,
                }.items():
                    require(
                        any(part in k for k in symbols) == expected_present,
                        key + " " + part,
                    )
                (space,) = [v for k, v in symbols.items() if "runtime5SPACE" in k]
                sections = [s for s in e.iter_sections() if s["sh_flags"] & 2]
                rows.append(
                    [
                        arch,
                        label,
                        " ".join(trace.split()),
                        sum(
                            s["sh_size"]
                            for s in sections
                            if s["sh_type"] != "SHT_NOBITS"
                        ),
                        sum(s["sh_size"] for s in sections if s["sh_flags"] & 1),
                        space,
                        cert["sha256"],
                    ]
                )
                evidence[key] = dict(
                    certificate=cert, trace=trace, symbols=sorted(symbols)
                )
                print(rows[-1], flush=True)
        if name == "custom":
            for arch in ("arm", "ia32"):
                reject = pkg / "denied.elf"
                for edit, reason in [
                    (base + "guard = false\n", "mandatory"),
                    (base + "grants = false\n", "mandatory"),
                    (base.replace("[]", '["first"]'), "placement requires pool"),
                    (base.replace("true", "false"), "wait_tick"),
                ]:
                    config.write_text(edit)
                    invoke(pkg, arch, reject, reason)
                config.write_text(base)
                for suffix, reason in [
                    (
                        "\nfn bad(){unsafe{core::hint::unreachable_unchecked()}}",
                        "unsafe",
                    ),
                    ("\nfn changed() {}", "client not reviewed"),
                ]:
                    source.write_text(body + suffix)
                    invoke(pkg, arch, reject, reason)
                source.write_text(body)
    require(before == snapshot(root), "SDK mutated")
    table("samples.csv", "arch case trace initialized writable slots sha256", rows)
    table("lines.csv", "package limit rust cargo system build_rs", counts)
    (OUT / "downstream.json").write_text(
        json.dumps(
            dict(sdk=before, denied=denied, images=evidence, cargo_checks=cargo_checks),
            indent=2,
        )
        + "\n",
        newline="\n",
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        main(Path(d) / "kit")
