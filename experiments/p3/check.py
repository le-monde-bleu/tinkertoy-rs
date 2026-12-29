"""Exercise an external Cargo consumer. This test driver is not a build dependency."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time

if not __debug__:
    raise RuntimeError("run without -O")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify(out, extra=None):
    assert not out.is_relative_to(ROOT)
    shutil.copytree(HERE / "downstream", out, ignore=shutil.ignore_patterns("target"))
    manifest = out / "Cargo.toml"
    manifest.write_text(manifest.read_text().replace("../../../", ROOT.as_posix() + "/"),
                        encoding="utf8")
    (out / ".cargo").mkdir()
    shutil.copyfile(ROOT / ".cargo/config.toml", out / ".cargo/config.toml")
    (out / "tests").mkdir()
    env = dict(os.environ, CARGO_TARGET_DIR=str(out / "target"), CARGO_INCREMENTAL="0")

    def cargo(*args, error=None):
        proc = subprocess.run(["cargo", *args, "--frozen", "--message-format=json"],
                              env=env, cwd=out, encoding="utf8", capture_output=True)
        msgs = [json.loads(l) for l in proc.stdout.splitlines() if l.startswith("{")]
        errors = [m["message"] for m in msgs if m["reason"] == "compiler-message"
                  and m["message"]["level"] == "error"]
        if error:
            code, clue = error
            for d in errors:
                if (proc.returncode and (d.get("code") or {}).get("code") == code
                        and clue in d["rendered"]):
                    return dict(code=code, diagnostic=clue)
        elif proc.returncode == 0:
            return
        raise RuntimeError((error, proc.stderr, [e["rendered"] for e in errors]))

    client = out / "src/client.rs"
    config = out / "src/lib.rs"
    check = out / "tests/value.rs"
    original = config.read_text()
    entry = "Binding::new::<Calibration>(32)"
    assert original.count(entry) == 1
    result = {"client_sha256": digest(client), "providers": {}, "rejections": {}}
    for name, binding, expected in [
        ("loopback", "Binding::new::<tt_modules::services::Loopback>(32)", 0x1234),
        ("local", entry, 0x123b),
    ]:
        config.write_text(original.replace(entry, binding), encoding="utf8")
        check.write_text("#[test] fn value() { assert_eq!(field_node::local(), %d); }\n"
                         % expected, encoding="utf8")
        cargo("test", "--test", "value")
        result["providers"][name] = expected

    result["images"] = {}
    for target in ["thumbv7m-none-eabi", "i686-unknown-linux-gnu"]:
        cargo("build", "--release", "--features", "boot", "--bin", "field", "--target", target)
        data = (out / "target" / target / "release/field").read_bytes()
        assert data[:4] == b"\x7fELF"
        assert int.from_bytes(data[18:20], "little") == (40 if target.startswith("thumb") else 3)
        result["images"][target] = {"elf_bytes": len(data), "entry": int.from_bytes(data[24:28], "little")}

    for name, replacement, error in [
        ("provider", "Binding::new::<()>(32)", ("E0277", "(): Service")),
        ("duplicate", entry + ", " + entry, ("E0080", "duplicate service")),
        ("reserved", "Binding::new::<Calibration>(7)", ("E0080", "reserved service")),
        ("unbound", "Binding::new::<Calibration>(33)", ("E0080", "missing required service")),
    ]:
        config.write_text(original.replace(entry, replacement), encoding="utf8")
        result["rejections"][name] = cargo("test", "--no-run", "--test", "value", error=error)
    if extra:
        config.write_text(original, encoding="utf8")
        result["extension"] = extra(check, cargo)
    assert digest(client) == result["client_sha256"]
    return result


if __name__ == "__main__":
    # Keep Cargo fingerprint paths below the legacy Windows path limit.
    tmp = tempfile.TemporaryDirectory(prefix="tt-p3-", dir=Path.home())
    try:
        report = verify(Path(tmp.name).resolve() / "field")
    finally:
        # Windows can briefly retain Cargo fingerprint files after the build.
        for attempt in range(5):
            try:
                tmp.cleanup()
                break
            except OSError as err:
                if attempt == 4 or getattr(err, "winerror", None) not in (5, 32, 145):
                    raise
                time.sleep(0.2 * (attempt + 1))
    print(json.dumps(report, indent=2))
