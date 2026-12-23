"""Replay downstream evidence independently of the build directory."""

import csv, hashlib, json, os
from develop17 import SDK_PRIOR, SDK_STAGE, OUT, ROLES, ROOT, table
from board17 import BASE, layout, report, message
from verify16 import Replay, exercise


def read(name):
    return list(csv.DictReader((OUT / name).read_text().splitlines()))


def main():
    if not __debug__:
        raise RuntimeError("assertions required")
    for name, digest in json.loads((OUT / "source.json").read_bytes()).items():
        data = (ROOT / name).read_bytes()
        assert digest in {
            hashlib.sha256(v).hexdigest() for v in (data, data.replace(b"\r\n", b"\n"))
        }, name
    edits = {r["task"]: r for r in read("edits.csv")}
    for task in ROLES:
        assert edits[task]["changed"] == "0"
    for task in ROLES[:3]:
        assert edits[task + "-alt"]["fields"] == "1"
    assert edits["peak"]["keys"] == "backend pool" and edits["bitmap"]["changed"] == "1"
    diagnostics = read("negative.csv")
    assert len(diagnostics) == 7 and "E0277" in diagnostics[-1]["message"]
    entries = read("images.csv") + read("cargo.csv")
    assert len(entries) == 21
    traces = {}
    sizes = {}
    for r in entries:
        version, name = r["build"], r["task"]
        image = OUT / version / (name + ".elf")
        s = report(image)
        assert r["sha256"] == s["sha256"] and [
            int(r[k]) for k in ("flash", "static_ram", "msp")
        ] == [s["flash"], s["static_ram"], s["kernel"]]
        assert list(map(int, r["users"].split())) == s["users"]
        trace = json.loads(image.with_suffix(".json").read_bytes())
        if name != "gateway":
            assert trace.pop(0) == [
                "rx",
                message(int(name == "actuator"), BASE + layout(image)[3][0][0]).hex(),
            ]
        if name == "sampler":
            replay = Replay(trace)
            exercise(replay, "Tagged", True, 2)
            assert not replay.items
        if name.startswith("peak"):
            assert [
                bytes.fromhex(v)[3]
                for t, v in trace
                if t == "rx" and bytes.fromhex(v)[0] in (16, 17)
            ] == [42, 7, 42, 19, 97, 19]
        traces[version, name] = trace
        sizes[version, name] = s
    for task in ROLES:
        for v in ["sdk-package", "sdk-cargo16", "sdk-cargo17"] + (
            [] if task == "sampler" else ["sdk-variant"]
        ):
            assert traces[v, task] == traces["sdk-baseline", task]
    assert traces["sdk-custom", "peak-slots"] == traces["sdk-custom", "peak"]
    variants = []
    old = SDK_PRIOR / "uart/matrix.csv"
    new = OUT.parent / "uart/matrix.csv"
    for x, y in zip(
        csv.DictReader(old.read_text().splitlines()),
        csv.DictReader(new.read_text().splitlines()),
        strict=True,
    ):
        keys = [
            "queue",
            "protocol",
            "shared",
            "buffers",
            "decision",
            "reason",
            "commands",
        ]
        assert all(x[k] == y[k] for k in keys)
        if x["decision"] == "allow":
            variants.append(
                [x[k] for k in keys[:4]]
                + [
                    int(y[k]) - int(x[k])
                    for k in ("flash", "static_ram", "msp", "task")
                ]
            )
    assert len(variants) == 20
    table(
        "uart-delta.csv",
        "queue,protocol,shared,buffers,flash_delta,static_delta,msp_delta,task_delta",
        variants,
    )
    diff = []
    for task in ROLES:
        a, b, c = [
            sizes[v, task] for v in ["sdk-cargo16", "sdk-cargo17", "sdk-package"]
        ]
        for key in ["flash", "static_ram", "kernel", "task_max"]:
            x, y, z = [
                max(r["users"]) if key == "task_max" else r[key] for r in (a, b, c)
            ]
            diff.append([task, key, x, y, z, y - x, z - y, z - x])
    table(
        "delta.csv",
        (
            "task,metric,r34,r35_legacy,r35_app,legacy_delta,app_delta,total_delta"
            if os.getenv("ROUTE_R35")
            else "task,metric,r33,r34_legacy,r34_app,legacy_delta,app_delta,total_delta"
            if os.getenv("ROUTE_R34")
            else "task,metric,r32,r33_legacy,r33_app,legacy_delta,app_delta,total_delta"
            if os.getenv("ROUTE_R33")
            else "task,metric,r31,r32_legacy,r32_app,legacy_delta,app_delta,total_delta"
            if os.getenv("ROUTE_R32")
            else "task,metric,r30,r31_legacy,r31_app,legacy_delta,app_delta,total_delta"
            if os.getenv("ROUTE_R31")
            else "task,metric,r28,r30_legacy,r30_app,legacy_delta,app_delta,total_delta"
            if os.getenv("ROUTE_R30")
            else "task,metric,r27,r28_legacy,r28_app,legacy_delta,app_delta,total_delta"
            if os.getenv("ROUTE_R28")
            else (
                "task,metric,r25,r26_legacy,r26_app,legacy_delta,app_delta,total_delta"
                if os.getenv("ROUTE_R26")
                else (
                    "task,metric,r24,r25_legacy,r25_app,legacy_delta,app_delta,total_delta"
                    if os.getenv("ROUTE_R25")
                    else (
                        "task,metric,r23,r24_legacy,r24_app,legacy_delta,app_delta,total_delta"
                        if os.getenv("ROUTE_R24")
                        else (
                            "task,metric,r21,r23_legacy,r23_app,legacy_delta,app_delta,total_delta"
                            if os.getenv("ROUTE_R23")
                            else f"task,metric,r{SDK_STAGE-1},r{SDK_STAGE}_legacy,r{SDK_STAGE}_app,legacy_delta,app_delta,total_delta"
                        )
                    )
                )
            )
        ),
        diff,
    )
    print(
        "R17 SDK PASS: 21 ARM runs, matching traces, measured edits and seven diagnostics"
    )


if __name__ == "__main__":
    main()
