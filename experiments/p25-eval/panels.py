"""Event-window validation and static tables added to the offline dashboard."""

from pathlib import Path as P
import json, hashlib, sys, csv, statistics as st

assert __debug__
out = P(sys.argv[1])


def load(k):
    return json.loads((out / (k + ".json")).read_bytes())


def table(title, heads, rows, caption):
    return (
        "<section><h2>"
        + title
        + '</h2><div style="overflow:auto"><table style="width:100%;text-align:left;line-height:1.8;font-variant-numeric:tabular-nums"><tr>'
        + "".join("<th>" + x + "</th>" for x in heads)
        + "</tr>"
        + "".join(
            "<tr>" + "".join("<td>" + str(x) + "</td>" for x in r) + "</tr>"
            for r in rows
        )
        + "</table></div><p>"
        + caption
        + "</p></section>"
    )


labels = ["cpp", "rust", "freertos", "zephyr"]
names = ["Tinkertoy C++", "P25", "FreeRTOS", "Zephyr"]
layout = load("layout")
eventrows = []
for role in ("monitor", "actuator"):
    log = load("events-" + role)
    assert (
        log["source"]
        == hashlib.sha256(P("experiments/phase1/uart.rs").read_bytes()).hexdigest()
    )
    assert log["qemu"] == load("guest")["qemu"]
    blocks = log["blocks"]
    assert log["warm"] == 2 and len(blocks) == 16
    for j in range(4):
        assert [b["system"] for b in blocks if b["index"] == j] == labels[j:] + labels[
            :j
        ]
    for label in labels:
        groups = []
        points = []
        for b in blocks:
            if b["system"] != label:
                continue
            assert (
                b["sha256"]
                == layout[("p9" if label == "rust" else label) + "-" + role]["sha256"]
            )
            assert len(b["raw"]) == 22 and all(
                0 < a < end < c < d for a, end, c, d in b["raw"]
            )
            points.extend(b["raw"][2:])
            groups.append([d - a + 1 for a, _, _, d in b["raw"][2:]])
        values = sum(groups, [])
        assert len(values) == 80
        eventrows.append(
            [
                role,
                label,
                len(values),
                st.median(values),
                sorted(values)[75],
                min(values),
                max(values),
                *map(st.median, groups),
                st.median(b - a + 1 for a, b, c, d in points),
                st.median(c - b for a, b, c, d in points),
                st.median(d - c for a, b, c, d in points),
            ]
        )
with (out / "event-windows.csv").open("w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        "role system n median p95 min max block0 block1 block2 block3 rx_median middle_median tx_median".split()
    )
    w.writerows(eventrows)
a = load("assembly")["independent"]
items = [
    ["C++", "cpp-monitor", "cpp-actuator", "cpp-gateway"],
    ["P25 逐字", "monitor", "actuator", "word"],
    ["P25 批量", "monitor", "actuator", "batch"],
]
panels = table(
    "独立组装 · 内核定制行",
    ["版本", "Monitor", "Actuator", "Gateway", "三台合计"],
    [[n, a[x], a[y], a[z], a[x] + a[y] + a[z]] for n, x, y, z in items],
    '每台独立计入共享实现。RTOS 的任务和中断接线另计，详见 <a href="../README.md">实验报告</a>。',
)
panels += table(
    "事件路径 · 客体指令数",
    ["系统", "Monitor 中位", "Monitor P95", "Actuator 中位", "Actuator P95"],
    [[n, *eventrows[i][3:5], *eventrows[i + 4][3:5]] for i, n in enumerate(names)],
    '每格依据四次启动各 20 个事件。Monitor 包含周期等待区间，Actuator 走缺水告警，两种窗口不可互相比较。<a href="event-windows.csv">分组数据</a>',
)
page = out / "index.html"
s = page.read_text(encoding="utf8")
assert s.count("<script>") == 1
page.write_text(
    s.replace("<script>", panels + "<script>"), encoding="utf8", newline="\n"
)
