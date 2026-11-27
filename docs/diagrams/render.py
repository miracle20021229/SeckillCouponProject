#!/usr/bin/env python3
"""Export every architecture and README Mermaid block marked with `<!-- diagram: name -->` to name.png."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MMDC = ["npx", "-y", "@mermaid-js/mermaid-cli@11.17.1"]
OUT = Path(__file__).resolve().parent
SOURCES = (OUT.parent / "architecture.md", OUT.parents[1] / "README.md")
PATTERN = re.compile(r"<!-- diagram: ([\w-]+) -->\s*```mermaid\n(.*?)```", re.S)

blocks = [block for path in SOURCES for block in PATTERN.findall(path.read_text(encoding="utf-8"))]
only = set(sys.argv[1:])
with tempfile.TemporaryDirectory() as tmp:
    for name, source in blocks:
        if only and name not in only:
            continue
        src = Path(tmp) / f"{name}.mmd"
        src.write_text(source, encoding="utf-8")
        subprocess.run([*MMDC, "-i", str(src), "-o", str(OUT / f"{name}.png"), "-b", "white", "-s", "2"], check=True)
        print(f"rendered {name}")
