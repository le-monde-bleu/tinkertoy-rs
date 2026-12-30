from common import *

with tempfile.TemporaryDirectory(prefix="tt-p19-work-", dir=P.home()) as tmp:
    w = P(tmp) / "work"
    r.pin = pin
    r.prepare(w)
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            pin,
            "--",
            "foundation",
            "composition",
            "modules",
            "systems/irrigation",
            "systems/sampler",
            "systems/mixed",
            "apps/sampler",
        ],
        check=True,
    )
    for name in ["Cargo.toml", "Cargo.lock"]:
        shutil.copyfile(name, w / name)
    for name in ["apps", "systems/workloads", "systems/mixed", "systems/sampler"]:
        shutil.copytree(
            name, w / name, ignore=shutil.ignore_patterns("target"), dirs_exist_ok=True
        )
    (w / "experiments/p19").mkdir()
    shutil.copyfile("experiments/p19/work.mjs", w / "experiments/p19/work.mjs")
    for group, cmd in [("work", "p19/work"), ("water", "p9/check")]:
        env = dict(r.env, P9_ONLY="arm,pc,p9,monitor,actuator")
        data = json.loads(
            sp.check_output(
                ["node", "experiments/" + cmd + ".mjs", r.deps], cwd=w, env=env
            )
        )
        rows = data if group == "work" else data["results"]
        assert len(rows) == (8 if group == "work" else 4)
        for row in rows:
            inspect(w / "target" / row["target"] / "release" / row["role"], row)
        r.write(dest / (group + ".json"), rows)
