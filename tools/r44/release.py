"""Build in a temporary directory. Only copy an admitted B image to the destination."""

import argparse, json, sys, tempfile
from pathlib import Path
from certificate import REVIEW, publish
import scenario_image

sys.path.insert(0, "tools/r38")
import image


def candidate(key):
    arch, mode = key.split("-")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "candidate.elf"
        if mode in ("thread", "event"):
            image.build(Path("tools/r38/clients", mode + ".rs"), arch, out)
        else:
            src = Path(tmp) / "policy.rs"
            policy = "tt_foundation::rotate" if mode == "rotate" else mode
            src.write_text(
                Path("tools/r44/policy.rs")
                .read_text()
                .replace("tt_foundation::rotate", policy),
                newline="\n",
            )
            scenario_image.build(src, arch, out)
        return out.read_bytes()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=REVIEW)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limits", type=json.loads, default={})
    args = parser.parse_args()
    print(
        json.dumps(
            publish(candidate(args.profile), args.profile, args.output, args.limits),
            indent=2,
        )
    )
