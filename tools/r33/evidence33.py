"""Host and Miri replay for the two independent migration oracles."""

import sys, subprocess as sp, tempfile
from pathlib import Path

root = Path("results/paper/r33")
suites = [
    ("components/resource-guards", "migration", "guards", "guardfinal", 8),
    ("tools/r33/stack", "stack", "stack", "stackmiri", 1),
]


def run(record, imported):
    for path, name, native, miri, count in suites:
        for tag, log in [("host", native), ("miri", miri)]:
            result = root / (name + "-" + tag + ".txt")
            if record:
                if imported:
                    text = Path("target/" + log + "33.log").read_text(encoding="utf8")
                else:
                    cmd = ["cargo"] + (
                        ["+nightly-2025-02-01", "miri"] if tag == "miri" else []
                    )
                    text = sp.check_output(
                        cmd
                        + [
                            "test",
                            "--locked",
                            "--offline",
                            "--manifest-path",
                            path + "/Cargo.toml",
                            "--target-dir",
                            "target/guards33",
                            "--test",
                            name,
                            "--",
                            "--test-threads=1",
                            "--nocapture",
                        ],
                        text=True,
                    )
                result.write_text(
                    text[text.index(f"running {count} test") :].strip() + "\n",
                    newline="\n",
                )
            text = result.read_text()
            assert (
                f"{count} passed; 0 failed; 0 ignored; 0 measured; 0 filtered out"
                in text
            )
            if name == "migration":
                for key in (
                    "q1_boundary",
                    "q2_stale",
                    "t1_overlap",
                    "t2_free_list",
                    "t2_buddy",
                    "t2_foreign",
                    "t2_quarantine",
                ):
                    assert f"test {key} ... ok" in text
                assert (
                    "depth=2 words=81 backends=4"
                    if tag == "miri"
                    else "depth=5 words=59049 backends=4"
                ) in text
            else:
                assert (
                    "depth=2 words=49 providers=2"
                    if tag == "miri"
                    else "depth=6 words=117649 providers=2"
                ) in text
    print("Migration host and Miri PASS")


def compile_fail(record=True):
    entries = ["case,expected,observed"]
    # Compile a valid control first so a missing dependency cannot count as rejection.
    base = Path("components/resource-guards").resolve().as_posix()
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        t = Path(tmp)
        (t / "src").mkdir()
        (t / "Cargo.toml").write_text(
            f'[package]\nname="binding-test"\nversion="0.1.0"\nedition="2021"\n[dependencies]\ntt-resource-guards={{path="{base}"}}\ntinkertoy-rs={{path="../.."}}\n',
            encoding="utf8",
        )
        for label, body, code in [
            ("valid", "let _=x.slot(); let _=b.put(v);", ""),
            ("forge", "let _=x.token;", "E0616"),
            ("twice", "let _=b.put(v);let _=b.put(v);", "E0382"),
        ]:
            (t / "src/lib.rs").write_text(
                "use tt_resource_guards::Instance;use tinkertoy_rs::memory::{Book,Block};pub fn test(x:Instance,b:&mut impl Book,v:Block){"
                + body
                + "}"
            )
            r = sp.run(
                ["cargo", "check", "--offline"],
                cwd=t,
                text=True,
                capture_output=True,
                encoding="utf8",
            )
            assert (r.returncode == 0) == (not code) and code in r.stderr, r.stderr
            print(label, code or "ok")
            entries.append(f"{label},{code or 'ok'},{code or 'ok'}")
    report = root / "compile.csv"
    expected = "\n".join(entries) + "\n"
    if record:
        report.write_text(expected, newline="\n")
    assert report.read_text() == expected


if __name__ == "__main__":
    assert __debug__
    run(True, "--import" in sys.argv)
    compile_fail()
