"""Independent customer kit and compile-fail probes. No workspace sources are edited."""

import sys, subprocess as sp, json, os, shutil, tempfile, hashlib
from pathlib import Path as P

sys.path.insert(0, "tools/n10")
from boot import board, sha, measure
import external as ext

assert __debug__
out = P("results/open-assembly/n24")
report = {}


def record(key, v):
    report[key] = v
    (out / "client.json").write_text(json.dumps(report, indent=2) + "\n", newline="\n")
    print(key, flush=True)


def command(p, args, error=None):
    proc = sp.run(
        args,
        cwd=p,
        env=dict(
            os.environ,
            CARGO_NET_OFFLINE="true",
            CARGO_INCREMENTAL="0",
            CARGO_TARGET_DIR=str(root / "cache"),
        ),
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        text=True,
        errors="replace",
    )
    if error:
        assert proc.returncode == 101 and error in proc.stdout, (
            args,
            proc.stdout[-1500:],
        )
        return [
            proc.returncode,
            error,
            next(l.strip() for l in proc.stdout.splitlines() if error in l),
        ]
    assert proc.returncode == 0, (args, proc.stdout[-1500:])
    return proc.stdout


def kit():
    for p in [
        "src",
        "assembly",
        "components/control",
        "components/fixed",
        "components/scan",
        "systems/common",
        "apps/pipeline",
        "examples/n15/sampler",
        "apps/sampler",
        "systems/staging",
        "platforms/arm/board",
        "platforms/ia32",
        "tools/n24/client",
        "tools/n24/node",
    ]:
        shutil.copytree(
            p,
            root / p,
            ignore=shutil.ignore_patterns("target", "cargo-home", "*.elf", ".git"),
        )
    shutil.copyfile("board.ld", root / "board.ld")
    (root / "Cargo.toml").write_text(
        P("Cargo.toml").read_text().split("[[example]]")[0]
    )
    for d in [root / "examples/n15", root / "tools/n24/node"]:
        shutil.copytree("examples/n15/.cargo", d / ".cargo")
    record(
        "kit",
        {
            f.relative_to(root).as_posix(): sha(f)
            for f in root.rglob("*")
            if f.is_file()
        },
    )


def cases():
    prefix = (
        "use tinkertoy_rs::{modules::*,interaction::*,request::Ring,transfer::*};\n"
    )
    tests = {
        "escape": (
            "E0597",
            "fn main(){let step;{let mut data=[0];step=<ChannelStage as Stage<Dynamic>>::bind(&mut data);}drop(step);}",
        ),
        "double": (
            "E0499",
            "fn main(){let mut data=[0];let a=<ChannelStage as Stage<Dynamic>>::bind(&mut data);let b=<ChannelStage as Stage<Dynamic>>::bind(&mut data);drop((a,b));}",
        ),
        "loan": (
            "E0599",
            "fn borrow(s:&mut impl control::Session){s.submit();} fn main(){}",
        ),
        "unbound": (
            "E0283",
            "fn main(){let _=Endpoint::<Tagged,Ring<Message>,true,2>::connect();}",
        ),
        "wrong_peer": (
            "E0277",
            "fn main(){let _=Endpoint::<OneShot,Ring<Message>,false,1>::connect::<CleanSession>();}",
        ),
        "false_peer": (
            "Sealed",
            "struct Fake;impl Compatible<Tagged> for Fake{} fn main(){}",
        ),
        "two_stages": (
            "E0119",
            "struct Twice;impl Stage<Dynamic> for Twice{type Storage=[u8;1]; fn bind(x:&mut Self::Storage)->impl Step{<ChannelStage as Stage<Dynamic>>::bind(x)}}",
        ),
    }
    tests["two_stages"] = (
        "E0119",
        tests["two_stages"][1]
        + "impl Stage<Dynamic> for Twice{type Storage=[u8;1];fn bind(x:&mut Self::Storage)->impl Step{<ChannelStage as Stage<Dynamic>>::bind(x)}}fn main(){}",
    )
    for name, (error, code) in tests.items():
        f = client / "src/bin" / (name + ".rs")
        f.parent.mkdir(exist_ok=True)
        f.write_text("#![forbid(unsafe_code)]\n" + prefix + code)
        record(
            name, command(client, ["cargo", "check", "--frozen", "--bin", name], error)
        )
    for features, error in [
        ("one-shot", "untagged protocol requires a peer declaration"),
        ("draining,one-shot,drain-peer", "conflicting protocol declarations"),
        ("drain-peer,single-peer", "conflicting peer declarations"),
        ("one-shot,drain-peer,one-buffer", "E0277"),
    ]:
        record(
            features,
            command(
                root / "examples/n15/sampler",
                [
                    "cargo",
                    "build",
                    "--frozen",
                    "--release",
                    "--target",
                    ext.targets["arm"],
                    "--features",
                    features,
                ],
                error,
            ),
        )
    # Two dependents separately opt in. Cargo unifies both flags on the same package.
    for name, feat in [("left", "closed-session"), ("right", "shift")]:
        d = root / name
        (d / "src").mkdir(parents=True)
        (d / "src/lib.rs").write_text("#![forbid(unsafe_code)]")
        (d / "Cargo.toml").write_text(
            f'[package]\nname="{name}"\nversion="0.0.0"\nedition="2021"\n[dependencies]\nrelation-client={{path="../tools/n24/client",features=["{feat}"]}}\n'
        )
    (root / "Cargo.toml").write_text(
        '[workspace]\nresolver="2"\nmembers=["left","right"]\nexclude=["tools/n24/client","tools/n24/node"]\n'
        + (root / "Cargo.toml").read_text()
    )
    command(root, ["cargo", "generate-lockfile", "--offline"])
    for name in ("left", "right"):
        command(root, ["cargo", "check", "--frozen", "-p", name])
    record(
        "unified",
        command(
            root,
            ["cargo", "check", "--frozen", "-p", "left", "-p", "right"],
            "closed sessions have no notification queue",
        ),
    )


with tempfile.TemporaryDirectory(dir=P.home(), prefix="outside24-") as name:
    root = P(name)
    assert not root.is_relative_to(P.cwd())
    kit()
    client = root / "tools/n24/client"
    for policy, flags in [("", []), ("dynamic-", ["--features", "dynamic"])]:
        for runner, cmd in [
            ("host", ["cargo"]),
            ("miri", ["cargo", "+nightly-2025-02-01", "miri"]),
        ]:
            log = command(
                client,
                cmd + ["test", "--lib", "--frozen", *flags, "--", "--test-threads=1"],
            )
            assert "4 passed; 0 failed" in log
            record(
                policy + runner,
                [l for l in log.splitlines() if l.startswith("test tests::")],
            )
        for arch, target in ext.targets.items():
            command(
                root / "tools/n24/node",
                ["cargo", "build", "--frozen", "--release", "--target", target, *flags],
            )
            d = P("target/n24pair-" + arch)
            d.mkdir(exist_ok=True)
            elf = d / "monitor.elf"
            shutil.copyfile(root / "cache" / target / "release/pair", elf)
            with (
                board.device(d.name, "monitor")
                if arch == "arm"
                else board.pc("pipeline", elf)
            ) as sock:
                sock.settimeout(25)
                rx = board.receive(sock, bytes([42, 42]))
            record(
                policy + arch, dict(sha=sha(elf), rx=rx.hex(), sizes=measure(elf, arch))
            )
    cases()
