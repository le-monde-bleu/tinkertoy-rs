"""Same external task bodies, different selectors. Root invocation."""

from pathlib import Path
import json, hashlib, tempfile, subprocess as sp
from clients import external, boot
import scenario_image

D = Path("tools/r42")
OUT = external.OUT


def negative(d):
    flags = [
        "rustc",
        "--edition=2021",
        "--target=thumbv7m-none-eabi",
        "--crate-type=rlib",
    ]
    sp.run(
        flags
        + [
            "--cfg",
            'feature="lm3s811"',
            "--crate-name=tt_foundation",
            "src/foundation/lib.rs",
            "--out-dir",
            d,
        ],
        check=True,
    )
    failures = {}
    for name, body, reason in [
        ("forge", "let _=TaskId(1,core::marker::PhantomData);", "E0423"),
        ("write_sp", "fn f(t:&mut Thread){t.sp=0;}", "E0609"),
        ("saved_frame", "let _:Option<tt_foundation::Contexts>=None;", "E0603"),
        ("raw_entry", "let _=Program::Threads([0usize,1]);", "E0308"),
        ("return_address", "fn f(t:&mut Thread){t.set_pc(0);}", "E0599"),
        (
            "stale",
            "fn bad(r:Ready<'_>)->TaskId<'static>{r.get(0).unwrap()}",
            "lifetime may not live long enough",
        ),
    ]:
        src = d / "reject.rs"
        src.write_text(
            "#![no_std]#![forbid(unsafe_code)]\nuse tt_foundation::*;fn main(){"
            + body
            + "}"
        )
        r = sp.run(
            flags
            + [
                "--emit=metadata",
                "--extern",
                f"tt_foundation={d}/libtt_foundation.rlib",
                src,
                "--out-dir",
                d,
            ],
            capture_output=True,
        )
        assert r.returncode and reason.encode() in r.stderr, (name, r.stderr[:480])
        failures[name] = reason
    (OUT / "context-rejections.json").write_text(
        json.dumps(failures, indent=2) + "\n", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        negative(d)
        for policy, order in [
            ("fifo", "A1 A2 B1 B2 B3"),
            ("priority", "A1 B1 B2 B3 A2"),
            ("tt_foundation::rotate", "A1 B1 A2 B2 B3"),
            ("queue", "A1 B1 A2 B2 B3"),
        ]:
            src = d / "policy.rs"
            src.write_text(
                (D / "policy.rs").read_text().replace("tt_foundation::rotate", policy),
                newline="\n",
            )
            for arch in ("arm", "ia32"):
                elf = d / f"policy{len(rows)}.elf"
                scenario_image.build(src, arch, elf)
                trace = boot(arch, elf).decode()
                assert trace == (order + " DONE").replace(" ", "\n") + "\n", trace
                rows.append(
                    dict(
                        arch=arch,
                        policy=policy,
                        trace=trace,
                        source=hashlib.sha256(src.read_bytes()).hexdigest(),
                        image=hashlib.sha256(elf.read_bytes()).hexdigest(),
                    )
                )
                print(arch, policy, trace.split(), flush=True)
    (OUT / "selection.json").write_text(json.dumps(rows, indent=2) + "\n", newline="\n")
