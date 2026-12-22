"""Run the P5 downstream controls with an independent P7 output directory."""

from p5_variants import main
from pathlib import Path
OUT = Path("results/architecture-p7")

if __name__ == "__main__":
    main(OUT)
