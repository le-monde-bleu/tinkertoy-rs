"""Reuse N21's complete test drivers without writing to the baseline archive."""

from pathlib import Path as P

dest = P("target/n22run")
dest.mkdir(parents=True, exist_ok=True)
for f in P("tools/n21").glob("*.py"):
    s = (
        f.read_text(encoding="utf8")
        .replace("21-", "22-")
        .replace("n21", "n22")
        .replace("x21", "x22")
        .replace("bind21", "bind22")
        .replace("N21", "N22")
    )
    if f.stem == "review":
        s = s.replace("n20/review", "n21/review")
    if f.stem == "verify":
        for item in ["station-comparison", "applications", "defaults", "scope"]:
            s = s.replace(f'emit("{item}.json"', f'emit("since-n20-{item}.json"')
        s = s.replace(
            "dict(base=base, files=paths)",
            'dict(base="83ddeb829e265b6dd4a7ca15ca0c95c09c734ac4", files=paths)',
        )

        s = s.replace("tools/n22/commands.json", "tools/n21/commands.json").replace(
            'emit("comparison.json"', 'emit("since-n20.json"'
        )
    if f.stem == "apps":
        needle = 'shutil.copyfile(path / target / "release/node", image)'
        assert s.count(needle) == 1
        s = s.replace(
            needle, needle + '\n        shutil.copyfile(image,work/(out.stem+".elf"))'
        )
    (dest / f.name).write_text(s, encoding="utf8", newline="\n")
jobs = (
    P("tools/n21/commands.json")
    .read_text()
    .replace("tools/n21/", "target/n22run/")
    .replace("target/n22run/host", "tools/n21/host")
    .replace("results/open-assembly/n21", "results/open-assembly/n22")
    .replace("N21-unified", "N22-unified")
)
(dest / "jobs.json").write_text(jobs)
for n in ("", "stations", "review", "full", "replay", "controls"):
    (P("results/open-assembly/n22") / n).mkdir(parents=True, exist_ok=True)
