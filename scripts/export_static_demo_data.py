#!/usr/bin/env python3
"""Export sanitized static snapshots from the live MEKOSUN backend into frontend/public/demo_data/."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "frontend" / "public" / "demo_data"
BASE_URL = "http://127.0.0.1:8088"

ENDPOINTS = {
    "status.json": "/api/status",
    "eval_report_full.json": "/api/eval-report?source=full",
    "eval_report_live.json": "/api/eval-report?source=live",
    "selflearning.json": "/api/selflearning?refresh=0",
}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for filename, endpoint in ENDPOINTS.items():
        url = f"{BASE_URL}{endpoint}"
        with opener.open(url, timeout=45) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        out_path = OUT_DIR / filename
        out_path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
        print(f"Wrote {out_path.relative_to(ROOT)} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
