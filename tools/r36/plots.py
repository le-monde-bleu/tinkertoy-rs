"""Four reproducible charts. Rendering and data verification are separate steps."""

import sys, io, hashlib, json, csv
from pathlib import Path
from rebuild import OUT
import matplotlib as mpl

mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib import font_manager as fm

font = next(
    (
        n
        for n in ("Microsoft YaHei", "Noto Sans CJK SC", "SimHei")
        if n in {f.name for f in fm.fontManager.ttflist}
    ),
    None,
)
assert font, "Install a CJK font first"
mpl.rcParams.update(
    {
        "font.family": font,
        "font.size": 11,
        "text.color": "#132b40",
        "axes.unicode_minus": False,
    }
)
ink = "#16344d"
teal = "#087e78"
coral = "#c85530"
pale = "#6d8298"


def read(p):
    return list(csv.DictReader((OUT / p).read_text(encoding="utf8").splitlines()))


def get(records, key, **query):
    (item,) = [r for r in records if all(r[k] == v for k, v in query.items())]
    return float(item[key])


def render(record):
    pages = {}

    def panel(name, title, note, labels, charts, colors):
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.65), dpi=155)
        fig.subplots_adjust(
            left=0.126, right=0.974, top=0.735, bottom=0.125, wspace=0.49
        )
        fig.text(0.036, 0.898, title, fontsize=17, weight="bold")
        fig.text(0.036, 0.816, note, fontsize=10.5, color="#435e76")
        for ax, (head, values) in zip(axes, charts):
            assert len(values) == len(labels)
            pos = list(range(len(labels)))
            ax.barh(pos, values, height=0.52, color=colors)
            ax.set_yticks(pos, labels)
            ax.invert_yaxis()
            limit = max(values)
            ax.set_xlim(0, limit * 1.27)
            ax.set_title(head, fontsize=11, loc="left", pad=9, color=ink)
            ax.spines[:].set_visible(False)
            ax.grid(axis="x", color="#e4ebee")
            ax.set_axisbelow(True)
            ax.tick_params(axis="both", length=0, pad=6, colors=ink)
            ax.tick_params(axis="x", labelsize=9, colors=pale)
            ax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(5))
            for i, v in enumerate(values):
                ax.text(
                    v + limit * 0.025, i, f"{v:g}", va="center", fontsize=10, color=ink
                )
        buf = io.BytesIO()
        fig.savefig(buf, format="png", metadata={"Software": "R36"})
        plt.close(fig)
        f = OUT / (name + ".png")
        if record:
            f.write_bytes(buf.getvalue())
        assert f.read_bytes() == buf.getvalue(), name
        pages[name] = [labels, charts]

    res = read("resources.csv")
    panel(
        "edge",
        "01    双通道闭环的资源占用",
        "ARM  •  双客户端、抢占、Ring、Slots。栈为三次跟踪中的最大水位。",
        ["Q  集中管理", "T  类型状态", "E  通道", "P  专用原型"],
        [
            (label, [get(res, k, arch="arm", case=c) for c in "QTEP"])
            for label, k in [("Flash（B）", "file"), ("任务栈水位（B）", "task")]
        ],
        [ink, pale, coral, teal],
    )
    ops = read("operations.csv")
    panel(
        "ready",
        "02    就绪队列检查的执行代价",
        "ARM  •  每项 96 次调用的指令数中位数，包含独立探针入口。",
        ["Lazy", "Lazy + 检查", "Linked", "Linked + 检查"],
        [
            (
                label,
                [
                    get(ops, "median", arch="arm", op=op, system=q, mode=g)
                    for q in ("lazy", "linked")
                    for g in ("0", "1")
                ],
            )
            for label, op in [("入队（条）", "push"), ("读取队首（条）", "top")]
        ],
        [ink, teal, ink, teal],
    )
    panel(
        "stack",
        "03    创建与回收的执行代价",
        "ARM  •  Lazy、FreeList、自退出。每个处理例程回放 6 次，包含调度与帧处理。",
        ["无额外检查", "仅队列", "仅分配器", "双检查"],
        [
            (
                label,
                [
                    get(ops, "median", arch="arm", op=op, system=q, mode=g)
                    for q, g in [
                        ("default", "auto"),
                        ("no-ready", "auto"),
                        ("no-book", "auto"),
                        ("default", "full"),
                    ]
                ],
            )
            for label, op in [("创建（条）", "create"), ("退出与回收（条）", "reclaim")]
        ],
        [ink, pale, teal, coral],
    )
    vals = read("validation.csv")
    panel(
        "reuse",
        "04    变更范围决定局部复核收益",
        "六类变更  •  精确手写与契约选择的输入量一致。时间包含选择和执行，未计编译。",
        ["队列", "缓冲池", "两者同时", "容量", "OneShot", "Draining"],
        [
            ("相对全量减少的输入（%）", [float(r["saved_pct"]) for r in vals]),
            ("契约复核中位数（ms）", [round(float(r["contract_ms"]), 2) for r in vals]),
        ],
        [teal, teal, coral, teal, teal, teal],
    )
    f = OUT / "plots.json"
    index = dict(font=font, matplotlib=mpl.__version__, pages=pages)
    if record:
        f.write_text(
            json.dumps(index, ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )
    assert json.loads(f.read_bytes()) == json.loads(json.dumps(index))
    print("Four charts PASS")


if __name__ == "__main__":
    assert __debug__
    render("--record" in sys.argv)
