"""Reuse the P3 external Cargo fixture and its diagnostic checks."""
import json
from pathlib import Path
import runpy
import tempfile

root = Path(__file__).resolve().parents[2]
verify = runpy.run_path(str(root / "experiments/p3/check.py"))["verify"]


def probes(test, cargo):
    source = (root / "composition/tests/dispatch.rs").read_text(encoding="utf8")
    test.write_text(source, encoding="utf8")
    cargo("test", "--test", "value")
    entry = "Binding::route(NOTIFY, C::wake)"
    assert source.count(entry) == 1
    cases = {
        "missing": (source.replace(entry + ",", ""), "E0080", "missing required service"),
        "reserved": (source.replace(entry, "Binding::route(7, C::wake)"), "E0080", "reserved service"),
        "duplicate": (source.replace(entry, entry + ", " + entry), "E0080", "duplicate service"),
        "wake": (source + """
tt_modules::schedule_profile!(NoWake { Block => tt_modules::scheduler::assembly::Standard });
type Limited = Pair<tt_modules::scheduler::assembly::Assembler<S, NoWake>>;
const INVALID: Routine<Limited> = Limited::wake;
""", "E0277", "Wake"),
    }
    results = {}
    for name, (text, code, reason) in cases.items():
        test.write_text(text, encoding="utf8")
        results[name] = cargo("test", "--no-run", "--test", "value", error=(code, reason))
    return results


with tempfile.TemporaryDirectory(prefix="tt-p7-", dir=Path.home()) as tmp:
    print(json.dumps(verify(Path(tmp).resolve() / "field", probes), indent=2))
