"""Relate fresh R36 and native images. Never compare absolute stack addresses."""

from audit import *


def normalized(r, t):
    if r == "edge":
        out = []
        for item in t:
            rx = item["rx"]
            w = [rx[i : i + 8] for i in range(0, len(rx), 8)]
            if len(w) == 2 and int(w[0][-2:], 16) >= 80:
                w[1] = "origin"
            if len(w) == 8:
                for i in (1, 2, 5, 6):
                    w[i] = "sp"
            out.append((item["path"], item["tx"], w))
        return out
    if r == "sampler":
        return t[1:] if not t[0][0] else t
    if (
        r in ("monitor", "actuator", "thermal", "pipeline")
        and not t[0][0]
        and len(t[0][1]) == 16
    ):
        return [["", t[0][1][:8]]] + t[1:]
    return t


def activity():
    rows = []
    for name, v in load(D / "active.json").items():
        raw = gzip.decompress((D / (name + ".bin.gz")).read_bytes())
        assert active_report.replay(v["meta"], raw) == v["active"]
        last = start = 0
        samples = []
        for count, _, pc, sp, msp, psp, mode in struct.iter_unpack("<Q6I", raw[:-8]):
            if mode != last:
                if last == 11:
                    samples.append(count - start)
                last, start = mode, count
        rows.append(
            dict(
                image=name,
                joint=v["active"]["joint"],
                irq=v["reserved"]["irq"],
                tasks=v["reserved"]["tasks"],
                svc=len(samples),
                svc_insns=sum(samples),
                total=v["meta"]["instructions"],
            )
        )
    table("active.csv", rows)


def attribution():
    rows = []
    for (
        role
    ) in "edge lifecycle pipeline monitor actuator gateway sampler thermal".split():
        baseline, _ = reference(
            "ia32", role, "full" if role == "lifecycle" else "default"
        )
        for env, p in [
            ("A", baseline),
            ("B", B / "ia32" / (role + ".elf")),
            ("C", P("target/n8/matched/i686-unknown-linux-gnu/release") / role),
        ]:
            with p.open("rb") as stream:
                data = board.ELFFile(stream).get_section_by_name(".rodata").data()
            rows.append(
                dict(
                    role=role,
                    environment=env,
                    rodata=len(data),
                    windows_prefix=data.count(b"Users"),
                    src_prefix=data.count(b"/src/"),
                    sha256=sha(p),
                )
            )
    table("paths.csv", rows)


def resources():
    hist = A / "results/native/n1"
    traces = load(hist / "traces.json")
    win = load(D / "windows-default.json")
    refs = {}
    rows = []
    for a in ["arm", "ia32"]:
        for phase in ["default", "checked"]:
            for k, b in load(D / f"{phase}-{a}.json").items():
                r = k.split("-")[0]
                m = b["mode"]
                p, h = reference(a, r, m)
                assert sha(p) == h
                old = describe(p, a)
                if r != "fmt":
                    key = f"{r}/{a}/{m}"
                    x = traces[key]
                    assert normalized(r, x) == normalized(r, b["trace"]), (a, k)
                    v = next(
                        i
                        for i in csv.DictReader((hist / "baseline.csv").open())
                        if i["sha256"] == h
                    )
                    size = [
                        int(v["flash_or_filesz"]),
                        int(v["static_or_memsz"]),
                        v["kernel_peak"],
                        v["max_user_peak"],
                    ]
                else:
                    size = load(p.with_suffix(".json"))["sizes"]
                    assert b["trace"] == traces[f"gateway/{a}/default"]
                if a == "arm":
                    _, _, irq, users = layout(p)
                    old["reserved"] = dict(
                        irq=irq[1] - irq[0],
                        tasks=sum(y - x for x, y in users),
                        region=old["sections"].get(".stacks"),
                    )
                refs[a + "/" + k] = dict(old, sha256=h, sizes=size)
                w = win.get(a + "/" + k)
                delta = [
                    int(y) - int(x) if x != "" else "" for x, y in zip(size, b["sizes"])
                ]
                ds = {
                    s: b["sections"].get(s, 0) - old["sections"].get(s, 0)
                    for s in [".text", ".rodata", ".data", ".bss", ".stacks"]
                }
                rows.append(
                    dict(
                        arch=a,
                        case=k,
                        baseline=m,
                        A=size[0],
                        B=b["sizes"][0],
                        C=w["sizes"][0] if w else "",
                        A_ram=size[1],
                        B_ram=b["sizes"][1],
                        C_ram=w["sizes"][1] if w else "",
                        delta=delta[0],
                        delta_ram=delta[1],
                        delta_msp=delta[2],
                        delta_task=delta[3],
                        **ds,
                    )
                )
                print(
                    a,
                    k,
                    *delta,
                    "win",
                    w["sizes"][0] if w else "",
                    ds[".text"],
                    ds[".rodata"],
                )
    save(D / "references.json", refs)
    table("resources.csv", rows)
    for name in ["baseline.csv", "traces.json"]:
        shutil.copyfile(hist / name, D / name)


activity()
resources()

attribution()
