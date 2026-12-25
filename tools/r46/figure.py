"""Deterministic plot; every bar is a within-workload R36 to R46 percentage."""

from metrics import O, read


def figure():
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="400" viewBox="0 0 900 400">',
        '<rect width="900" height="400" fill="#f8fafc"/>',
        '<g font-family="Segoe UI, sans-serif" fill="#142a43">',
        '<text x="28" y="38" font-size="23" font-weight="bold">ARM Cortex-M3   /   R46 relative to R36</text>',
        '<text x="28" y="64" font-size="14">Same application and protocol  ·  QEMU LM3S811  ·  Percentage change</text>',
    ]
    pairs = read(O / "paired.csv")
    stats = read(O / "statistics.csv")
    colors = ["#2a718b", "#cf742f", "#4b7961"]
    for i, role in enumerate(["monitor", "actuator", "gateway"]):
        p = next(r for r in pairs if r["arch"] == "arm" and r["role"] == role)

        def metric(k):
            return float(
                next(r for r in stats if r["role"] == role and r["metric"] == k)[
                    "paired_median_pct"
                ]
            )

        vals = (
            100 * int(p["delta_file"]) / int(p["r36_file"]),
            metric("joint"),
            metric("instructions"),
        )
        y = 100 + i * 86
        lines.append(f'<text x="28" y="{y+28}" font-size="17">{role.title()}</text>')
        for j, v in enumerate(vals):
            yy = y + j * 21
            assert 0 <= v < 70
            lines.append(
                f'<rect x="145" y="{yy}" width="{v*10:.2f}" height="14" fill="{colors[j]}"/>'
            )
            lines.append(
                f'<text x="{152+10*v:.2f}" y="{yy+12}" font-size="13">+{v:.1f}%</text>'
            )
    for i, label in enumerate(
        ["Flash bytes", "Joint stack peak", "Guest instructions"]
    ):
        x = 28 + 216 * i
        lines.append(
            f'<rect x="{x}" y="357" width="15" height="15" fill="{colors[i]}"/><text x="{x+23}" y="370" font-size="15">{label}</text>'
        )
    lines += [
        '<text x="670" y="370" font-size="14">30 pairs, excluding warm-up</text>',
        "</g></svg>",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    (O / "arm.svg").write_text(figure(), encoding="utf8", newline="\n")
