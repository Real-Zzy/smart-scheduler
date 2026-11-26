"""Check authored files without printing secret contents or private artifacts."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "AGENTS.md",
    "README.md",
    ".env.example",
    "uv.lock",
    "docs/architecture/system-architecture.md",
    "docs/development/requirements.md",
    "docs/development/roadmap.md",
    "docs/api/cal-api-reference.md",
    "docs/api/cal-api-verification.md",
]
# Only high-confidence token patterns; this complements review, not a full DLP system.
SECRET = re.compile(
    r"(?:cal_(?:live_)?[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|"
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)"
)
LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def main() -> int:
    errors: list[str] = []
    paths = (
        subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
        )
        .decode()
        .split("\0")
    )
    for name in sorted(set(paths) - {""}):
        path = ROOT / name
        if not path.is_file():
            continue
        if path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example"):
            errors.append(f"Forbidden secret configuration path: {name}")
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeError, OSError):
            continue
        if SECRET.search(content):
            errors.append(f"Potential credential in {name}; value suppressed")
        if path.suffix == ".md":
            if not content.endswith("\n"):
                errors.append(f"Missing final newline: {name}")
            for link in LINK.findall(content):
                if ":" in link or link.startswith("#"):
                    continue
                target = link.split("#")[0]
                if target and not (path.parent / target).exists():
                    errors.append(f"Broken local link in {name}")
    for name in REQUIRED:
        if not (ROOT / name).is_file():
            errors.append(f"Required file missing: {name}")
    architecture = ROOT / "docs/architecture/system-architecture.md"
    if architecture.exists():
        content = architecture.read_text()
        if content.count("```mermaid\n") != 16:
            errors.append("Canonical architecture must contain sixteen Mermaid diagrams")
        numbers = re.findall(r"^## Diagram (\d+)", content, re.MULTILINE)
        if numbers != [str(n) for n in range(1, 17)]:
            errors.append("Architecture diagram headings must be ordered 1 through 16")
    if len(list((ROOT / "docs/adr").glob("[0-9][0-9][0-9][0-9]-*.md"))) != 8:
        errors.append("Eight Phase 0 ADRs are required")
    for error in errors:
        print(error)
    if errors:
        return 1
    print("Repository checks passed: required docs, links, diagram inventory and secret patterns.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
