"""Check the public checkout using only the Python standard library."""
import csv
import re
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
PRIVATE_DIRS = {".venv", "runtime", "uploads", "node_modules", "__pycache__"}


def main():
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    names = tracked.decode("utf-8").strip("\0").split("\0")
    errors = []
    for name in names:
        path = ROOT / name
        if PRIVATE_DIRS.intersection(Path(name).parts) or path.name == ".env":
            errors.append(f"Unexpected runtime file: {name}")
        if path.suffix == ".md":
            for target in LINK.findall(path.read_text(encoding="utf-8-sig")):
                if not target.startswith(("https://", "http://", "mailto:")) and not (path.parent / target).exists():
                    errors.append(f"Broken link: {name} -> {target}")
        if path.suffix in {".docx", ".xlsx", ".pptx"}:
            with ZipFile(path) as package:
                if package.testzip() or any("/externalLinks/" in part for part in package.namelist()):
                    errors.append(f"Inspect document: {name}")
    with (ROOT / "qa/recognition_ground_truth.csv").open(encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            if not (ROOT / "samples" / row["file"]).is_file():
                errors.append(f"Missing demo label: {row['file']}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Checked {len(names)} tracked files, documentation links and demo packages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
