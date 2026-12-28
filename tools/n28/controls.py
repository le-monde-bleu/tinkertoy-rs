"""Re-evaluate Q+ and all four logical resource architectures."""

import experiment28 as r
import subprocess as sp, sys, json
from pathlib import Path as P

assert __debug__


def check(argv, rc=0):
    p = sp.run(argv, capture_output=True, text=True, errors="replace")
    assert p.returncode == rc, (argv, p.stdout[-800:], p.stderr[-900:])
    return p.stdout


if __name__ == "__main__":
    r.tmp = P("target/control28").resolve()
    r.lab = r.tmp / "tools/n28/lab"
    r.copy()
    rows = {}
    for kind in ("host", "miri"):
        cmd = ["cargo"] + ([] if kind == "host" else ["+nightly-2025-02-01", "miri"])
        for mode in ("central", "a", "b", "c", "d"):
            args = ["test", "--frozen", "--lib", "--target-dir", str(r.tmp / "cache")]
            if mode == "central":
                args += ["--manifest-path", "tools/n28/central/Cargo.toml"]
            else:
                args += [
                    "--manifest-path",
                    str(r.lab / "Cargo.toml"),
                    "--no-default-features",
                    "--features",
                    mode,
                ]
            args += ["--", "--nocapture", "--test-threads=1"]
            if mode != "central":
                args += [
                    "--exact",
                    "conflict",
                    "retire",
                    "early",
                    "strong::common",
                    "strong::reconnect",
                ]
            s = check(cmd + args)
            lines = [l for l in s.splitlines() if l.startswith("test ") or l == "ok"]
            print(mode, kind, lines[-1], flush=True)
            rows[kind + "-" + mode] = lines
            r.record("controls28.json", rows)
    rows["ad"] = check(
        [sys.executable, "-B", "tools/resource-lab/check.py", "results/resource-lab"]
    ).splitlines()
    # Negative type checks against the actual channel, not a mock.
    main = r.lab / "src/lib.rs"
    code = """#![forbid(unsafe_code)]
use tinkertoy_rs::transfer::{Channel,Tagged};
pub fn call(){
 let mut b=[0];let mut c=Channel::<Tagged>::new(&mut b).unwrap();
 let mut w=c.submit().unwrap();
 ACTION
}
"""
    for name, action, msg in [
        ("ok", "c.give_back(w.stop()).unwrap();", None),
        ("unstopped", "c.give_back(w).unwrap();", "E0308"),
        ("late", "let t=w.stop();w.bytes()[0]=5;c.give_back(t).unwrap();", "E0382"),
    ]:
        main.write_text(code.replace("ACTION", action))
        p, t = r.execute(
            ["cargo", "check", "--frozen", "--lib", "--message-format=json"]
        )
        codes = [
            m["message"]["code"]["code"]
            for m in map(json.loads, p.stdout.splitlines())
            if m.get("message", {}).get("level") == "error" and m["message"].get("code")
        ]
        assert not msg and p.returncode == 0 or msg in codes and p.returncode == 101, (
            codes,
            p.stderr,
        )
        rows[name] = codes
    r.record("controls28.json", rows)
