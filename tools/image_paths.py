"""Keep checkout paths out of IA-32 panic locations, preserving module names."""

from pathlib import Path


def remap():
    # rustc uses the last matching prefix. Use a stable, distinct prefix for each crate.
    root = Path.cwd()
    flags = [f"--remap-path-prefix={root}=."]
    for folder in [
        Path("src"),
        Path("interfaces/src"),
        Path("foundation/src"),
        *sorted(Path("components").glob("*/src")),
    ]:
        if folder.is_dir():
            label = "src" if folder == Path("src") else folder.parent.name
            for prefix in [folder, root / folder]:
                flags.append(f"--remap-path-prefix={prefix}={label}")
    return flags
