"""Run static station tests. Timed cases run in the isolated client."""

import sys, json

sys.path.insert(0, "tools/n18")
import station as s

assert __debug__
s.out = s.P("results/open-assembly/n21/stations")
s.out.mkdir(parents=True, exist_ok=True)

s.reject["bad-stack"] = "invalid stack geometry"
a = sys.argv[1]
for case in sys.argv[2:] or list(s.cases) + [
    k for k, n in s.wide.items() if a == "ia32" or n <= 10
] + [k for k in s.reject if a == "arm" or k != "too-large"]:
    row = s.run(a, case)
    (s.out / f"{a}-{case}.json").write_text(
        json.dumps(row, indent=2) + "\n", newline="\n"
    )
    print(a, case, row.get("reason", row.get("sections")), flush=True)
