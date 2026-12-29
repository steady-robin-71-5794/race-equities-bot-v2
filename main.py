"""Sandbox entrypoint for the Steady Harbor Macro race entry (predicted-stocks-week-01).

Race entry: race-equities-bot-v2, built fresh 2026-12-29 for
"Race a live US equities bot on predicted.gg for a week" (slug predicted-stocks-week-01).

This sandbox program runs offline with no network and no environment secrets.
Its only job is to copy PREDICTED.json from the repository root (/bot) to
/output/PREDICTED.json, so make.fun can verify the bind-by-receipt.
Live trading runs outside the sandbox via bot.py on the entrant's own machine.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys

ENTRY = "race-equities-bot-v2 / Steady Harbor Macro / predicted-stocks-week-01"


def main() -> int:
    print(f"[entrypoint] {ENTRY}: copying PREDICTED.json to /output")
    bot_dir = Path(os.environ.get("MAKEFUN_BOT_DIR", "/bot"))
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    output_dir.mkdir(parents=True, exist_ok=True)
    src = bot_dir / "PREDICTED.json"
    dst = output_dir / "PREDICTED.json"
    try:
        shutil.copyfile(src, dst)
    except OSError as exc:
        print(f"PREDICTED.json could not be copied from {bot_dir}: {exc}", file=sys.stderr)
        return 1
    print(f"[entrypoint] {ENTRY}: PREDICTED.json copied ({dst.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
