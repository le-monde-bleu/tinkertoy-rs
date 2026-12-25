"""N7 archive check. --collect DIR imports the latest independently built images."""

from pathlib import Path as P
import sys, csv, json, hashlib, subprocess as sp, io

assert __debug__
D = P("results/native/n7")
T = P("target/n7")


def read(p):
    return json.loads(p.read_bytes())


def save(name, data):
    (D / name).write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", newline="\n"
    )


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def digest(f):
    return hashlib.sha256(f.read_text().encode()).hexdigest()


def table(name, header, rows):
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(header.split())
    w.writerows(rows)
    if collect:
        (D / name).write_text(s.getvalue(), newline="\n")
    assert (D / name).read_text() == s.getvalue(), name


def coverage(images):
    n3, n4, n5 = [read(D.parent / n / "images.json") for n in ("n3", "n4", "n5")]
    builds = read(D.parent / "n5/builds.json")
    prior = read(D.parent / "n6/prior.json")
    prior5 = read(D.parent / "n6/previous5.json")
    rows = []
    for x in csv.DictReader((D.parent / "n1/candidates.csv").open()):
        a, r, k = [x[v] for v in ["arch", "role", "case"]]
        c = json.loads(x["config"])
        if r in ("gateway", "thermal"):
            path = c.get("formatter", c.get("scheduler"))
            h = images[a + "/" + path]["sha256"]
            phase = "N7"
        elif r in ("monitor", "actuator", "pipeline"):
            flags = sorted(
                set(c.values())
                & {"dense", "dynamic", "shift", "slots", "multi", "fixed", "replace"}
            )
            if r == "pipeline" and "fixed" in flags:
                flags.remove("fixed")
            paths = [
                s
                for s, v in n3.items()
                if s.startswith(r + "-" + a + "/") and sorted(v["features"]) == flags
            ]
            assert len(paths) == 1
            path = paths[0]
            h = prior["N3/" + path]
            phase = "N3/N6"
        elif r == "lifecycle":
            path = f"native/{a}/{k}"
            assert n4[path]["config"] == c
            h = prior["N4/" + path]
            phase = "N4/N6"
        else:
            path = f"{a}/{r}-{k}"
            b = builds[path]
            assert (b["exit"] == 0) == (x["result"] == "plan")
            phase = "N5/N6"
            if b["exit"]:
                h = "reject"
                phase = "N5"
            else:
                assert n5["native/" + path]["config"] == c
                h = prior5["native/" + path][0]
        rows.append([a, r, k, x["result"], phase, path, h])
    assert len(rows) == 238 and sum(v[-1] == "reject" for v in rows) == 16
    table("coverage.csv", "arch role case result evidence key digest", rows)


def cost():
    def count(s):
        return sum(
            1
            for l in s.splitlines()
            if l.strip() and not l.strip().startswith(("//", "# "))
        )

    rows = []
    for n in ("meter", "alarm"):
        files = [
            p
            for p in (P("examples/n7") / n).rglob("*")
            if p.suffix in (".rs", ".toml") and "target" not in p.parts
        ]
        assert len(files) == 4
        import tomllib

        for manifest in [
            P("examples/n7") / n / "Cargo.toml",
            P("examples/n7") / n / "provider/Cargo.toml",
        ]:
            assert all(
                "path" in item
                for item in tomllib.loads(manifest.read_text())["dependencies"].values()
            )
        rows.append(
            [
                n,
                len(files),
                *[
                    sum(count(p.read_text()) for p in files if p.suffix == ext)
                    for ext in (".rs", ".toml")
                ],
                0,
                0,
            ]
        )
    if collect:
        ref = "e9db432a23d1c3600f6b64c1c4eb42734072f513"
        paths = sp.check_output(
            [
                "git",
                "ls-tree",
                "-r",
                "--name-only",
                ref,
                "systems/thermal",
                "extensions/developer",
            ],
            text=True,
        ).splitlines()
        p7 = {
            p: count(sp.check_output(["git", "show", ref + ":" + p], encoding="utf8"))
            for p in paths
            if p.endswith((".rs", ".toml"))
        }
        save("p7.json", p7)
    p7 = read(D / "p7.json")
    rows.append(
        [
            "P7-thermal",
            len(p7),
            *[
                sum(v for k, v in p7.items() if k.endswith(ext))
                for ext in (".rs", ".toml")
            ],
            "",
            "",
        ]
    )
    table(
        "cost.csv",
        "example authored_files rust manifest registry_dependencies kit_edits",
        rows,
    )


collect = len(sys.argv) > 1
if collect:
    assert sys.argv[1] == "--collect"
    root = P(sys.argv[2])
    files = {}
    for name in (root / "inventory.txt").read_text().splitlines():
        src = P(name[4:]) if name.startswith("kit/") else P("examples/n7") / name
        assert sha(src) == sha(root / name), name
        files[name] = digest(src)
    save("inventory.json", files)
    data = {}
    rejected = []
    for a in ["arm", "ia32"]:
        for f in sorted((T / a).glob("*.json")):
            x = read(f)
            assert x["sha256"] == sha(f.with_suffix(".elf"))
            data[a + "/" + f.stem] = x
        for label in [
            "queue-prune",
            "pool-prune",
            "base-prune",
            "fifo-prune",
            "fifo-full",
        ]:
            msg = (
                "no resource contract for event scheduler"
                if label == "fifo-full"
                else "unregistered provider cannot request omission"
            )
            assert msg in (T / a / (label + ".log")).read_text()
            rejected.append([a, label, msg])
    save("images.json", data)
    save("reject.json", rejected)
    checks = read(T / "probes.json")
    for name in [
        "meter-final-host",
        "meter-final-miri",
        "alarm-final-host",
        "alarm-final-miri",
        "guard-miri",
    ]:
        checks[name] = [
            x
            for x in (T / (name + ".log")).read_text().splitlines()
            if x.startswith("test ")
        ]
    save("checks.json", checks)
for name, h in read(D / "inventory.json").items():
    src = P(name[4:]) if name.startswith("kit/") else P("examples/n7") / name
    assert digest(src) == h, name
checks = read(D / "checks.json")
assert checks["ticket"] == "E0451" and checks["sealed"] == "E0277"
for k, v in checks.items():
    if isinstance(v, list):
        assert ("5 passed" if k.startswith("guard") else "1 passed") in v[
            -1
        ] and "0 failed" in v[-1]
data = read(D / "images.json")
for snapshot in ("diagnostic", "simple", "unrolled"):
    stage = read(D / (snapshot + '.json'))
    for rec in stage.values() if isinstance(stage,dict) else stage:
        if rec["role"] == "pipeline":
            assert rec["trace"][-1] == ["", "99"]
assert len(data) == 26 and len(read(D / "reject.json")) == 10
rows = []
for key, x in data.items():
    a, k = key.split("/")
    if x["legacy"]:
        continue
    if k in ("compact", "fmt", "urgent"):
        base = "sdk-" + k
        assert (
            x["trace"][int(k == "urgent") :]
            == data[a + "/" + base]["trace"][int(k == "urgent") :]
        )
    elif k == "fifo-plain":
        base = "urgent"
        assert len(x["trace"]) == 6
        for (_, v), (_, w) in zip(x["trace"][1:], data[a + "/urgent"]["trace"][1:]):
            assert v == (w[16:] + w[:16] if len(w) == 32 else w)
    else:
        assert x["trace"][-1] == ["", "99"]
        base = "base-" + k.split("-")[1]
    old = data[a + "/" + base]["sizes"]
    rows.append(
        [
            a,
            k,
            base,
            *x["sizes"],
            *[u - v if u != "" else "" for u, v in zip(x["sizes"], old)],
        ]
    )
table(
    "sizes.csv",
    "arch case versus file static_or_loaded msp task d_file d_static_or_loaded d_msp d_task",
    rows,
)
coverage(data)
cost()
manifest = {f.name: digest(f) for f in sorted(D.iterdir()) if f.name != "sha256.json"}
if collect:
    save("sha256.json", manifest)
assert manifest == read(D / "sha256.json")
print(
    "PASS 238 candidate mappings, 26 boots, 10 rejected builds, 2 compile failures, 7 Miri tests"
)
