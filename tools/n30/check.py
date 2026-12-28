"""Check N30 from the archive without replacing any historical evidence."""

from pathlib import Path as P
import json, sys, io, gzip, hashlib, zipfile, collections, subprocess as sp
import meter
from setup import base, source

assert __debug__
sys.path[:0] = ["tools/n12", "tools/n10"]
import observe as obs
from measure import ELFFile

root = source.parent
out = root / "n30"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def local(p):
    return json.loads(p.read_bytes())


def emit(name, obj):
    path = out / (name + ".json")
    if "--record" in sys.argv:
        path.write_bytes((json.dumps(obj, indent=2, sort_keys=True) + "\n").encode())
    else:
        assert local(path) == obj, name


def sections(raw, a):
    e = ELFFile(io.BytesIO(gzip.decompress(raw)))
    parts = {
        s.name: [s["sh_addr"], s["sh_flags"], s.data_size, sha(s.data())]
        for s in e.iter_sections()
        if s["sh_flags"] & 2
    }
    if a == "arm":
        sizes = [
            sum(v[2] for v in parts.values() if v[0] < 65536),
            sum(
                v[2] for k, v in parts.items() if v[0] >= 0x20000000 and k != ".stacks"
            ),
        ]
    else:
        sizes = [
            sum(s[field] for s in e.iter_segments() if s["p_type"] == "PT_LOAD")
            for field in ("p_filesz", "p_memsz")
        ]
    return parts, sizes


def frames(row):
    return [[v["tx"], v["rx"]] if isinstance(v, dict) else v for v in row["frames"]]


def payload(row):
    # Only for cross-layout comparisons. The full replay also checks
    # the actual SPs and alarm return order within each image.
    if not isinstance(row["frames"][0], dict):
        if row["arch"] == "arm":
            addr = (0x20000010 + row["sizes"][1]).to_bytes(4, "little").hex()
            assert row["frames"][0] == ["", "57460000" + addr]
            return frames(row)[1:]
        return frames(row)
    msgs = []
    for f in row["frames"]:
        op = int(f["tx"][:2], 16)
        data = bytes.fromhex(f["rx"])
        if op == 7 and len(data) == 8 and data[3] >= 80:
            data = data[:4]
        if op == 9 and len(data) == 32:
            first = int("cooperative" in row["features"])
            data = b"".join(
                data[i * 4 : i * 4 + 4]
                for i in range(8)
                if i - first not in (1, 2, 5, 6)
            )
        msgs.append([f["path"], f["tx"], data.hex()])
    return msgs


def activity(read, key):
    d = json.loads(read(key + ".json"))
    body = gzip.decompress(read(key + ".gz"))
    assert obs.ar.replay(d["meta"], body) == d["active"]
    return [d["active"][k] for k in ("kernel", "user", "joint")]


def report(z):
    prefix = source.as_posix() + "/"
    assert len(set(z.namelist())) == len(z.namelist())

    def read(k):
        return z.read(prefix + k)

    def get(k):
        return json.loads(read(k + ".json"))

    assert json.loads(z.read("start30.json"))["base"] == base
    for k in ("replay", "record"):
        assert z.read(k + "30.log").strip().endswith(b"PASS N29 full replay")
    reasons = {
        "one-shot,single-peer": "overlapping clients require wire tags",
        "closed-session,shift": "closed sessions have no notification queue",
        "one-shot": "untagged protocol requires a peer declaration",
        "draining,single-peer,private": "Compatible<Draining>",
    }
    recipes = {}
    for line in z.read("doc30.txt").decode().splitlines():
        arch, case, code = line.split()
        name, features = case.split(":")
        log = z.read(f"recipes/doc30-{arch}-{name}-{features}.log").decode()
        if features in reasons:
            assert code == "101" and reasons[features] in log and "error" in log
        else:
            assert code == "0" and "Finished" in log
        recipes[arch + "/" + case] = int(code)
    assert len(recipes) == 22 and sum(v == 101 for v in recipes.values()) == 8
    emit("recipes", recipes)
    files = get("manifest")["files"]
    assert {n for n in z.namelist() if n.startswith(prefix)} == {
        n for n in files if n.startswith(prefix)
    } | {prefix + "manifest.json"}
    for n, h in files.items():
        b = (
            z.read(n)
            if n.startswith(prefix)
            else P(n).read_bytes().replace(b"\r\n", b"\n")
        )
        assert sha(b) == h, n
    for v in ("n22", "n29"):
        for n, h in local(root / v / "manifest.json")["files"].items():
            if n.startswith("results/"):
                assert sha(P(n).read_bytes()) == h, n
    assert len(get("jobs")) == 47 and all(r["exit"] == 0 for r in get("jobs").values())
    assert sum(get("miri-total").values()) == 396
    assert get("scope") == local(source / "scope.json")
    print("PASS archive", len(files), flush=True)
    summary = {}
    for key in ("framework", "extended", "foundation"):
        summary[key] = {
            v: local(root / v / "scope.json")[key]["after"] for v in ("n22", "n29")
        }
        summary[key]["n30"] = get("scope")[key]["after"]
    emit("scope", summary)
    rows = {}
    for a in ("arm", "ia32"):
        for f in sorted((source / ("defaults-" + a)).glob("*.json")):
            role = local(f)["role"]
            k = a + "/" + role
            row = rows[k] = {}
            for v in ("n22", "n29", "n30"):
                fetch = read if v == "n30" else lambda p: (root / v / p).read_bytes()
                rec = json.loads(fetch(f.parent.name + "/" + f.name))
                assert frames(rec) == frames(local(f)), (v, k)
                name = (
                    "ir/"
                    + ("22" if v == "n22" else "29")
                    + "-"
                    + a
                    + "-"
                    + role
                    + ".elf.gz"
                )
                elf = fetch(name)
                sec, size = sections(elf, a)
                assert rec["sizes"][:2] == size and rec["sections"] == {
                    s: x[2] for s, x in sec.items()
                }, (v, k, size, rec["sizes"])
                if role in ("gateway", "lifecycle") and v in ("n29", "n30"):
                    suffix = "old" if v == "n29" else "elf"
                    control = z.read(f"eol/{a}-{role}.{suffix}.gz")
                    assert sections(control, a) == (sec, size), (k, v)
                item = row[v] = dict(sizes=rec["sizes"], loaded=sec)
                if a == "arm":
                    item["activity"] = activity(fetch, "activity/" + f.stem)
            for v in ("n22", "n29"):
                old = row[v]["loaded"]
                new = row["n30"]["loaded"]
                row["changed_from_" + v] = sorted(
                    s for s in old.keys() | new.keys() if old.get(s) != new.get(s)
                )
    assert len(rows) == 16
    emit("defaults", rows)
    print("PASS 16 defaults, sections, responses and ARM activity", flush=True)
    series = {}
    for k, v in get("series").items():
        a, stem = k.split("/")
        for light in ["explicit", "light"]:
            if light not in v:
                continue
            d = (
                a
                if light == "explicit"
                else ("inline-" if stem.startswith("pipeline") else "close-") + a
            )
            path = d + "/" + stem
            now = get(path)
            prev = local(source / (path + ".json"))
            assert (
                frames(now) == frames(prev)
                and now["features"] == prev["features"]
                and now["sizes"] == v[light]["after"]
            ), path
            item = {"n29": prev["sizes"], "n30": now["sizes"]}
            if light == "explicit":
                orig = local(root / "n22" / (path + ".json"))
                assert frames(orig) == frames(now) and orig["sizes"] == v["n22"], path
                item["n22"] = orig["sizes"]
            else:
                regular = get(k)
                assert payload(regular) == payload(now), path
                item["against_explicit"] = [
                    b - a if isinstance(b, int) else None
                    for a, b in zip(regular["sizes"], now["sizes"])
                ]
            series[path] = item
    assert len(series) == 302
    emit("matrix", series)
    print("PASS 222 explicit and 80 light recipes", flush=True)
    info = {}
    for name in meter.names:
        pairs, elf = meter.inputs(name, read)
        values = [
            meter.score(pairs, gzip.decompress(z.read(f"meter/{name}-{i}.gz")))
            for i in range(3)
        ]
        info[name] = dict(
            sha=sha(elf),
            operations=len(pairs) if pairs[0][0] else 1,
            rejections=sum(rx.startswith("ff") for _, rx in pairs),
            counts=values,
            totals=list(map(sum, values)),
        )
    emit("instructions", info)
    print("PASS 30 task-mode traces")
    selected = {}
    for key in [
        "matched/arm",
        "matched/inline-arm",
        "alarm/queue-12",
        "alarm/close-12",
        "mixed/arm-plain",
        "mixed/arm-log",
    ]:
        selected[key] = activity(read, key)
    emit("active", selected)
    print("PASS paired stack traces")


if __name__ == "__main__":
    with zipfile.ZipFile(out / "rebuild.zip") as z:
        report(z)
    inputs = [
        out / "rebuild.zip",
        *sorted(out.glob("*.json")),
        *sorted(P("tools/n30").glob("*.py")),
        *sorted(P("tools/n30").glob("*.ps1")),
    ]
    emit(
        "manifest",
        {
            p.as_posix(): sha(
                p.read_bytes()
                if p.suffix not in (".py", ".ps1")
                else p.read_bytes().replace(b"\r\n", b"\n")
            )
            for p in inputs
            if p.name != "manifest.json"
        },
    )
    print("PASS N30")
