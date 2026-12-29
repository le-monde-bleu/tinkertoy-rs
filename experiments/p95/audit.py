"""Check archived runs against prior traces and current P9.5 image measurements."""
import json
from pathlib import Path

root = Path(__file__).parent

def load(path):
    return json.loads(path.read_text(encoding="utf8"))

def traces(path, stage):
    raw = load(path)
    if stage == 2:
        assert raw["edges"]["tt-startup"] == []
    rows = raw["results"] if isinstance(raw, dict) else raw
    return [r for r in rows if r.get("variant", "p9") == "p9"]

after = load(root / "after.json")["images"]
seen = set()
for stage in (2, 7, 8, 9):
    prior = traces(root.parent / f"p{stage}" / "results.json", stage)
    now = traces(root / f"p{stage}.json", stage)
    assert len(prior) == len(now) == (6 if stage == 9 else 4)
    for a,b in zip(prior, now):
        fields = ("target","role","tx","fragments","normalized") if stage == 9 else ("target","mode" if stage == 2 else "bin","output")
        assert all(a[k] == b[k] for k in fields)
        if b.get("mode") == "boot":
            continue
        key = b["target"] + "/" + b.get("bin",b.get("role","p2"))
        assert after[key]["sha256"] == b["sha256"], key
        seen.add(key)
assert len(seen) == 16 and seen == set(after)
print("18 traces match, 16 measured ELFs identified")
