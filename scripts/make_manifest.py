#!/usr/bin/env python3
"""Tạo lại docs/FILE_MANIFEST_SHA256.csv cho mọi tệp được theo dõi (bỏ .git, reproduction/runs, cache, ảnh kiểm tra production và dữ liệu cập nhật hằng ngày do CI tự ghi)."""
from pathlib import Path
import csv, hashlib

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", "__pycache__", ".ipynb_checkpoints", ".venv", "venv"}
OUT = ROOT / "docs" / "FILE_MANIFEST_SHA256.csv"

def files():
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if not p.is_file() or any(part in SKIP for part in rel.parts) or rel.as_posix().startswith(("reproduction/runs/", "web/docs/evidence/", "web/cloudflare/public/data/", "web/live/.cache/")) \
                or (rel.as_posix().startswith("web/live/") and rel.suffix != ".py"):
            continue
        if rel == OUT.relative_to(ROOT):
            continue  # the manifest cannot contain its own hash
        yield rel

def main():
    rows = [(r.as_posix(), (ROOT / r).stat().st_size, hashlib.sha256((ROOT / r).read_bytes()).hexdigest()) for r in files()]
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["relative_path", "size_bytes", "sha256"]); w.writerows(rows)
    print(f"{OUT.relative_to(ROOT)}: {len(rows)} tệp")

if __name__ == "__main__":
    main()
