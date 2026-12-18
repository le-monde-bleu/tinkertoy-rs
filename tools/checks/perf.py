"""Reconstruct exception residence (guest instructions) from compressed traces."""

import csv, json, statistics as st, sys, zipfile
from cost import OUT
from report import binary, sample, RECORD, replay
from run import OUT as ARCH, ALL
from isolate import changes


def episodes(z, role, i):
    path = f"{role}/{i}/"
    raw = z.read(path + "changes.bin")
    meta = json.loads(z.read(path + "meta.json"))
    first = replay(meta, raw)["first"]
    spans = {11: [], 22: [], 15: []}
    prev = begin = None
    for seq, _, _, _, _, _, x in RECORD.iter_unpack(raw[:-8]):
        if seq < first or x == prev:
            continue
        if prev in spans:
            spans[prev].append(seq - begin)
        prev, begin = x, seq
    row = {"first": first}
    for kind, key in [(11, "svc"), (22, "uart"), (15, "tick")]:
        xs = sorted(spans[kind])
        row[key + "_n"] = len(xs)
        if xs:
            row[key + "_median"] = st.median(xs)
            row[key + "_p95"] = xs[(95 * len(xs) - 1) // 100]
            row[key + "_max"] = max(xs)
            row[key + "_sum"] = sum(xs)
    return row


def tick_control():
    import io, capstone as cs
    from report import ELFFile

    lines = []
    for stage in ("R0", "R1", "R3", "R6", "R7", "R7b", "R9"):
        with zipfile.ZipFile(ARCH / (stage + "-arm.zip")) as z:
            ep = episodes(z, "monitor", 0)
            lines.append(
                f"{stage} tick median {ep['tick_median']} p95 {ep['tick_p95']}"
            )
            if stage not in ("R0", "R9"):
                continue
            elf = ELFFile(io.BytesIO(z.read("monitor.elf")))
            t = elf.get_section_by_name(".text")
            dis = cs.Cs(cs.CS_ARCH_ARM, cs.CS_MODE_THUMB | cs.CS_MODE_MCLASS)
            for a, n in (
                [(0x1002, 28), (0x1082, 4)]
                if stage == "R0"
                else [(0xFCC, 28), (0x1050, 6)]
            ):
                offset = a - t["sh_addr"]
                for addr, _, op, v in dis.disasm_lite(t.data()[offset : offset + n], a):
                    lines.append(f"{addr:#06x} {op} {v}")
    path = OUT / "tick.txt"
    text = "\n".join(lines) + "\n"
    if "--write" in sys.argv:
        path.write_text(text)
    assert path.read_text() == text


def main():
    tick_control()
    rows = []
    for stage in ["R0", "R9", *changes]:
        extra = stage in changes
        with zipfile.ZipFile(
            OUT / (stage + ".zip") if extra else ARCH / (stage + "-arm.zip")
        ) as z:
            assert z.testzip() is None
            for role in [changes[stage][0]] if extra else ALL:
                data, _ = binary(z.read(role + ".elf"))
                for i in range(3):
                    r = sample(z, role, i, data["sha256"])
                    ep = episodes(z, role, i)
                    assert (
                        ep["svc_sum"] <= r["svc"] and ep.get("uart_sum", 0) <= r["irq"]
                    )
                    rows.append(
                        dict(stage=stage, role=role, trial=i, **data, **r, **ep)
                    )
                print(
                    stage,
                    role,
                    *[
                        st.median(x.get(k, 0) for x in rows[-3:])
                        for k in [
                            "rom",
                            "sites",
                            "kernel",
                            "first",
                            "instructions",
                            "svc_n",
                            "svc_median",
                            "svc_p95",
                            "svc_sum",
                            "uart_n",
                            "uart_median",
                            "uart_p95",
                            "uart_sum",
                            "tick_n",
                        ]
                    ],
                )
    file = OUT / "episodes.csv"
    if "--write" in sys.argv:
        with file.open("w", newline="") as f:
            w = csv.DictWriter(
                f, fieldnames=list(dict.fromkeys(k for row in rows for k in row))
            )
            w.writeheader()
            w.writerows(rows)
    with file.open() as f:
        reader = csv.DictReader(f)
        assert list(reader) == [
            {k: str(r.get(k, "")) for k in reader.fieldnames} for r in rows
        ]


if __name__ == "__main__":
    main()
