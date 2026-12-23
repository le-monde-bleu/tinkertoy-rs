"""Remove one edge in memory. Never link the weakened decision."""

from unittest.mock import patch
from matrix34 import ROOT, table, compose, m, Path, sys, tempfile
import resource_contracts as rc


def run(record):
    original = rc.resolve
    rows = []
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        app = Path(tmp).resolve() / "client"
        compose.create("lifecycle", app)
        for gate, rule, shape in [
            ("ready", "ordered", "fifo_peers"),
            ("book", "disjoint", "fixed_slots"),
        ]:
            for leaf in ("observed_pair", gate + "_history", shape):
                cfg = m.config(
                    dict(queue="linked", allocator="buddy")
                    if leaf == "observed_pair"
                    else {}
                )
                (app / "system.toml").write_text(m.manifest(cfg))

                def evaluate(remove):
                    def hook(rules, facts):
                        assert leaf in rules[rule]
                        if leaf == shape:
                            assert facts[leaf]
                            facts[leaf] = False  # only at evaluator boundary
                        assert not facts[leaf]
                        if remove:
                            rules[rule].remove(leaf)
                        return original(rules, facts)

                    w = [gate] if leaf.endswith("_history") else []
                    with patch.object(rc, "resolve", hook):
                        return set(
                            compose.checked_plan(app, "arm", "auto", withdraw=w)[
                                "contracts"
                            ]["guards"]
                        )

                before, after = evaluate(False), evaluate(True)
                assert before - after == {gate} and after < before
                rows.append(
                    [
                        rule,
                        leaf,
                        "injected" if leaf == shape else "sdk",
                        "+".join(sorted(before)),
                        "+".join(sorted(after)) or "none",
                        gate,
                    ]
                )
    table(
        ROOT / "rule_ablation.csv",
        "rule removed input baseline weakened omitted",
        rows,
        record,
    )


if __name__ == "__main__":
    assert __debug__
    run("--record" in sys.argv)
