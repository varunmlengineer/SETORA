"""Create .env from .env.example with a freshly generated JWT secret and demo password.

    python scripts/setup_env.py

Safe to run again: an existing .env is left untouched.
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    target, template = ROOT / ".env", ROOT / ".env.example"
    if target.exists():
        print(f"{target} already exists; leaving it as it is.")
        return 0
    demo_password = secrets.token_urlsafe(9) + "7a"
    lines = []
    for line in template.read_text().splitlines():
        if line.startswith("JWT_SECRET="):
            line = f"JWT_SECRET={secrets.token_urlsafe(48)}"
        elif line.startswith("SEED_DEMO_PASSWORD="):
            line = f"SEED_DEMO_PASSWORD={demo_password}"
        lines.append(line)
    target.write_text("\n".join(lines) + "\n")
    print(f"Created {target}")
    print(f"Demo account password (also in .env as SEED_DEMO_PASSWORD): {demo_password}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
