"""Offline audit and regeneration of R27 figures. Does not invoke the emulator."""

import csv, hashlib, io, json, sys, statistics, math, re, gzip, struct
from pathlib import Path
from collections import Counter
from rebuild import PIN, OLD, ROOT, COMMANDS

sys.path.insert(0, "tools/paper")
import uart
import run23, measure26, edge24, matrix25, control25, size25
from measure import ELFFile

NEW = ROOT / "rebuild"


def rows(p):
    return list(csv.DictReader(p.read_text(encoding="utf8").splitlines()))


def put(name, value):
    path = ROOT / name
    if "--record" in sys.argv:
        path.write_text(value, encoding="utf8", newline="\n")
    assert path.read_text(encoding="utf8") == value, name


def table(name, values):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(values)
    put(name, buf.getvalue())


def digest(p):
    data = p.read_bytes()
    if p.suffix in (".cpp", ".md", ".html"):
        data = data.replace(b"\r\n", b"\n")
    elif p.suffix in (
        ".toml",
        ".rs",
        ".py",
        ".mjs",
        ".ld",
        ".csv",
        ".txt",
        ".json",
        ".lock",
    ):
        return run23.digest(p)
    return hashlib.sha256(data).hexdigest()


def verify_manifest(d):
    manifest = json.loads((d / "sha256.json").read_bytes())
    raw = {}
    for rel, expected in manifest.items():
        p = Path(rel)
        if p.is_relative_to(OLD):
            key = p.relative_to(OLD)
            p = d / key
            raw[key.as_posix()] = expected
        assert digest(p) == expected, p
    assert {
        p.relative_to(d).as_posix()
        for p in d.rglob("*")
        if p.is_file() and p != d / "sha256.json"
    } == set(raw)
    for path, h in json.loads((d / "regression/paper/tools.json").read_bytes()).items():
        assert digest(Path(path)) == h, path
    groups = sorted((d / "regression").glob("*-run.csv"))
    assert (
        len(groups) == 18 and [x["exit"] for p in groups for x in rows(p)] == ["0"] * 59
    )
    assert (
        d / "regression/baseline.txt"
    ).read_text().strip() == "e84dabaf85844590557836a9d4ded6a49cf4bb7a"
    for mode, count in [("all-features", 82), ("no-default-features", 83)]:
        text = (d / (mode + ".txt")).read_text()
        assert (
            sum(map(int, re.findall(r"ok. (\d+) passed", text))) == count
            and "FAILED" not in text
        )
    print(d, len(manifest), "verified entries")
    return raw


def sections(p):
    with p.open("rb") as f:
        elf = ELFFile(f)
        return {s.name: s.data_size for s in elf.iter_sections() if s["sh_flags"] & 2}


def loads(path):
    with path.open("rb") as f:
        elf = ELFFile(f)
        segs = [
            (s["p_vaddr"], s["p_paddr"], s["p_memsz"], s["p_flags"], s.data())
            for s in elf.iter_segments()
            if s["p_type"] == "PT_LOAD"
        ]
        assert segs, path
        code = (
            sum(
                {
                    (s["st_value"], s["st_size"]): s["st_size"]
                    for s in elf.get_section_by_name(".symtab").iter_symbols()
                    if s["st_info"]["type"] == "STT_FUNC"
                }.values()
            )
            if elf.get_section_by_name(".symtab")
            else ""
        )
        return segs, code


def normalize(segs):
    # Only the two equal-width worktree basenames and owned temporary build paths.
    return [
        (
            *meta,
            re.sub(
                rb"([/\\]target[/\\]tmp)[a-zA-Z0-9_]{8}([/\\])",
                rb"\g<1>00000000\2",
                b.replace(b"tinkertoy-rs-r0027", b"tinkertoy-rs-paper"),
            ),
        )
        for *meta, b in segs
    ]


def inventory(a, b):
    assert set(a) - set(b) == {
        f"pilot/{arch}/{c}/time{i}/uart.json"
        for arch in ("arm", "ia32")
        for c in "BCDQE"
        for i in range(3)
    }
    assert not set(b) - set(a)
    res = [["path", "r26_sha256", "r27_sha256", "equal"]]
    changed = [["path", "section", "r26", "r27", "delta"]]
    tables = [["path", "rows", "changed_fields"]]
    loaded = [["path", "comparison", "r26_function_B", "r27_function_B"]]
    samples = [["arch", "case", "mode", "boot", "frames", "same_tx", "same_rx"]]
    for key in sorted(b):
        same = a[key] == b[key]
        res.append([key, a[key], b[key], int(same)])
        if key.endswith((".toml", "-run.csv")) or key in {
            "behavior.csv",
            "ablation.csv",
            "assembly.csv",
            "cost.csv",
            "probes.csv",
            "compilers.json",
            "regression/paper/versions.json",
            "regression/paper/tools.json",
            "regression/contracts15.csv",
            "regression/model.csv",
            "regression/identity/matrix.csv",
        }:
            assert same, key
        if key.endswith(".csv"):
            x, y = rows(OLD / key), rows(NEW / key)
            assert len(x) == len(y), key
            cols = sorted(
                {
                    col
                    for s, t in zip(x, y, strict=True)
                    for col in s
                    if s[col] != t[col]
                }
            )
            tables.append([key, len(x), " ".join(cols)])
        if key.endswith(".elf"):
            x, c1 = loads(OLD / key)
            y, c2 = loads(NEW / key)
            status = (
                "file"
                if same
                else (
                    "load"
                    if x == y
                    else "paths" if normalize(x) == normalize(y) else "different"
                )
            )
            loaded.append([key, status, c1, c2])
            if key.startswith("matched/"):
                assert status != "different", key
        if key.startswith("matched/") and key.endswith("/uart.json"):
            _, arch, c, run, _ = key.split("/")
            logs = [json.loads((p / key).read_bytes()) for p in [OLD, NEW]]
            flags = [
                int(all(x[k] == y[k] for x, y in zip(*logs, strict=True)))
                for k in ("tx", "rx")
            ]
            assert flags[0] and len(logs[0]) == 116
            samples.append([arch, c, run[:-1], run[-1], len(logs[0]), *flags])
        if not same and key.endswith(".elf"):
            x, y = sections(OLD / key), sections(NEW / key)
            for k in sorted(x.keys() | y.keys()):
                if x.get(k) != y.get(k):
                    changed.append(
                        [key, k, x.get(k, 0), y.get(k, 0), y.get(k, 0) - x.get(k, 0)]
                    )
    assert len(samples) == 61
    table("samples.csv", samples)
    table("load.csv", loaded)
    table("index.csv", res)
    table("sections.csv", changed)
    table("tables.csv", tables)
    print("identical", sum(r[-1] for r in res[1:]), "of", len(b))
    print(
        "ELFs",
        Counter(r[-1] for r in res[1:] if r[0].endswith(".elf")),
        "section deltas",
        len(changed) - 1,
    )


def replay(d):
    measure26.OUT = d / "matched"
    measure26.summary(False)
    edge24.OUT = d / "edge"
    matrix25.OUT = control25.OUT = d / "switch"
    size25.OUT = d / "size"
    edge24.CHECK = matrix25.CHECK = control25.CHECK = size25.CHECK = True
    edge24.main()
    matrix25.matrix()
    control25.main()
    size25.main()
    boots = json.loads((d / "historical/boots.json").read_bytes())
    assert len({tuple(r[:3]) for r in boots}) == len(boots) == 12
    assert all(r[3] == "pass" for r in boots if r[1] != "cpp" or r[2] == "gateway")
    rules = rows(d / "assembly.csv")
    assert len(rules) == 48
    for r in rules:
        legal = not (
            r["shared"] == "True"
            and int(r["buffers"]) > 1
            and r["protocol"] != "Tagged"
        )
        assert r["legal"] == str(legal) and r["accepted"] == str(
            legal or r["case"] == "F3"
        )
    assert len(rows(d / "behavior.csv")) == 7
    assert {(r["words"], r["exhaustion"]) for r in rows(d / "behavior.csv")} == {
        ("117649", "65535")
    }
    return sum(r[-1] == "pass" for r in boots if r[1:3] == ["cpp", "water"])


def series(d):
    result = {}
    for arch in ("arm", "ia32"):
        for c in "BCDQE":
            p = d / "matched" / arch / c
            rr = [
                r
                for r in rows(d / "matched/resources.csv")
                if r["arch"] == arch and r["case"] == c
            ]
            assert {r["boot"] for r in rr} == {"0", "1", "2"}
            data = [
                max(int(r[k]) for r in rr)
                for k in (
                    ["file", "static_or_loaded", "msp", "psp"]
                    if arch == "arm"
                    else ["file", "static_or_loaded"]
                )
            ]
            samples = []
            for i in range(3):
                log = json.loads((p / f"time{i}/uart.json").read_bytes())
                assert len(log) == 116
                samples.extend(
                    r["us"]
                    for r in log
                    if r["tx"].startswith("09") and len(r["rx"]) == 64
                )
            assert len(samples) == 12
            t = [
                statistics.median(samples),
                sorted(samples)[math.ceil(0.95 * len(samples)) - 1],
                max(samples),
            ]
            result[c, arch] = data, t
    return result


def figures(a, b):
    report = Path("docs/paper/R26.md").read_text(encoding="utf8")
    data = [
        [
            "case",
            "stage",
            "flash",
            "static",
            "msp",
            "psp",
            "filesz",
            "memsz",
            "arm_n",
            "arm_median",
            "arm_p95",
            "arm_max",
            "ia32_n",
            "ia32_median",
            "ia32_p95",
            "ia32_max",
        ]
    ]
    for c in "BCDQE":
        for stage, obj in [("R26", a), ("R27", b)]:
            arm, ta = obj[c, "arm"]
            pc, tp = obj[c, "ia32"]
            data.append([c, stage, *arm, *pc, 12, *ta, 12, *tp])
            if stage == "R26":
                # The frozen report combined P95 and maximum in one column per ISA.
                assert ta[1] == ta[2] and tp[1] == tp[2]
                for values in (arm + pc, ta[:2] + tp[:2]):
                    assert (
                        "| " + c + " | " + " | ".join(f"{v:g}" for v in values) + " |"
                        in report
                    ), (c, values)
    table("figures.csv", data)
    html = """<!doctype html><html lang="zh"><meta charset="utf-8"><title>R27 · 双平台复建</title>
<style>body{max-width:980px;margin:40px auto;padding:0 24px;font:16px/1.6 system-ui;color:#16324c}h2{margin:34px 0 10px}section{display:grid;grid-template-columns:1fr 1fr;gap:24px}article{break-inside:avoid}div{display:grid;grid-template-columns:68px 1fr 64px;align-items:center;gap:6px}i{background:#9fb4c5;height:11px}i.new{background:#007862}a{color:#006656}small{color:#465d70}@media(max-width:720px){section{display:block}} </style>
<h1>EdgeControl 双平台复建</h1>
<p>B 为 C++ 服务，C 为基础 Rust 服务，D 为集中状态机，Q 为集中状态机加 FIFO，E 为契约版。灰色表示 R26，绿色表示 R27。各图从零开始，点击行名打开该组原始记录。</p>
<p><a href="figures.csv">图表数据</a> · <a href="index.csv">样本摘要</a> · <a href="rebuild/matched/time.csv">完整分位数</a></p><section>"""
    for col, name in [
        (2, "ARM Flash · B"),
        (5, "ARM 任务栈水位 · B"),
        (6, "IA-32 文件 · B"),
        (7, "IA-32 装载 · B"),
        (9, "ARM 告警往返中位数 · μs"),
        (13, "IA-32 告警往返中位数 · μs"),
    ]:
        top = max(r[col] for r in data[1:])
        html += f"<article><h2>{name}</h2>"
        for r in data[1:]:
            new = r[1] == "R27"
            folder = "rebuild" if new else "../r26"
            arch = "arm" if col in (2, 5, 9) else "ia32"
            src = "time0/uart.json" if col in (9, 13) else "monitor.elf"
            html += f"""<div><a href="{folder}/matched/{arch}/{r[0]}/{src}">{r[0]} {r[1]}</a><i class="{'new' if new else 'old'}" style="width:{100*r[col]/top:.3f}%"></i><b>{r[col]:g}</b></div>"""
        html += "</article>"
    put(
        "figures.html",
        html
        + "</section><p>每组告警样本来自三轮串行冷启动，每轮四次。行名链接第一轮输入输出或镜像。时间包含主机调度和仿真，不能用作实时期限。</p></html>\n",
    )


def main():
    assert __debug__ and sys.argv[1:] in ([], ["--record"])
    commands = json.loads((ROOT / "commands.json").read_bytes())
    assert commands == dict(
        source=PIN,
        groups={
            k: dict(commands=["python " + s for s in v], exit=0)
            for k, v in COMMANDS.items()
        },
    )
    put("uart.csv", uart.check(ROOT / "uart"))
    for v in ("cpp", "cpp-uart-idle"):
        assert (ROOT / "uart" / (v + ".elf")).read_bytes() == (
            NEW / "historical" / v / "actuator.elf"
        ).read_bytes()
    inventory(verify_manifest(OLD), verify_manifest(NEW))
    print("strict A successful boots", replay(OLD), replay(NEW))
    figures(series(OLD), series(NEW))
    files = [
        *Path("tools/release27").glob("*.py"),
        *[p for p in ROOT.iterdir() if p.is_file() and p.name != "audit.json"],
        *[p for p in (ROOT / "uart").rglob("*") if p.is_file()],
        Path("tools/uart_trials.py"),
        NEW / "sha256.json",
        OLD / "sha256.json",
    ]
    put(
        "audit.json",
        json.dumps({p.as_posix(): digest(p) for p in files}, sort_keys=True, indent=2)
        + "\n",
    )
    print("R27 PASS")


if __name__ == "__main__":
    main()
