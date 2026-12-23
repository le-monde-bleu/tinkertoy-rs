"""R29 static audit. Run from repository root with Python 3.12."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

base = Path("results/paper/r28")
out = Path("results/paper/r29")
text = set(".rs .toml .json .csv .lock .txt .py .mjs .ld .md .asm .cpp".split())


def digest(p):
    data = p.read_bytes()
    if p.suffix in text:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def rows(p):
    with p.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def check(ok, msg):
    if not ok:
        raise SystemExit(msg)


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    manifest = base / "sha256.json"
    original = json.loads(manifest.read_text(encoding="utf8"))
    bad = [k for k, v in original.items()
           if not Path(k).is_file() or digest(Path(k)) != v]
    check(not bad, f"R28 mismatch: {bad}")
    points = out / "dependencies.csv"
    deps = rows(points)
    ids = [r["id"] for r in deps]
    expected = [f"{scene}{i:02}" for scene, n in zip("AQT", (9, 3, 5))
                for i in range(1, n + 1)]
    check(ids == expected, "operation coverage/order")
    draft = Path("docs/paper/R29.md").read_text(encoding="utf8")
    for name in ids:
        check(draft.count(f"| {name} |") == 1, f"draft row: {name}")
    sources = {}
    for row in deps:
        check(all(row.values()), row["id"])
        check(row["boundary"] in {"开放替换", "仅内置", "封闭", "可信底层"}, row["id"])
        for ref in row["anchors"].split(";"):
            file, span, key = ref.split("@")
            begin, end = map(int, span.split("-"))
            p = Path(file)
            lines = p.read_text(encoding="utf8").splitlines()
            check(1 <= begin <= end <= len(lines) and
                  key in "\n".join(lines[begin-1:end]), ref)
            sources[file] = digest(p)
    for scene in "AQT":
        group = [r for r in deps if r["id"].startswith(scene)]
        check(set(" ".join(r["properties"] for r in group).split())
              == {"S1", "S2", "S3"}, scene)
    model = rows(base / "regression/model/summary.csv")
    cases = sorted({r["case"] for r in model})
    check(len(model) == 2 * len(cases) and
          {(r["arch"], r["case"]) for r in model} ==
          {(a, c) for a in ("arm", "ia32") for c in cases}, "model matrix")
    check({"default", "linked", "buddy"} <= set(cases), "missing configuration")
    report = dict(baseline="f6d781f1f1552122b48c558978fe21cd7e596d28",
                  manifest=digest(manifest), entries=len(original),
                  environment=digest(base / "regression/paper/versions.json"),
                  dependencies=digest(points), operations=ids, sources=sources,
                  model_cases=cases, model_images=len(model))
    path = out / "audit.json"
    if args.record:
        path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                        encoding="utf8", newline="\n")
    check(report == json.loads(path.read_text(encoding="utf8")), "snapshot differs")
    print("R29 static audit PASS", len(original), len(deps), len(sources), len(model))


if __name__ == "__main__":
    run()
