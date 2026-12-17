#!/usr/bin/env python3
"""Kiểm tra tính đầy đủ của repository, không chạy lại thí nghiệm."""
from pathlib import Path
import json, csv, sys

ROOT = Path(__file__).resolve().parents[1]
required = [
    "README.md",
    "notebooks/Phan_A.ipynb", "notebooks/Phan_B.ipynb",
    "notebooks/Phan_C.ipynb", "notebooks/Phan_D.ipynb",
    "docs/DATASHEET_TPHCM.md", "docs/MODEL_CARD_PM25.md",
    "docs/PHAM_VI_NGHIEN_CUU.txt", "docs/MOI_TRUONG.json",
    "results/part_D/D5/D5_07_TONG_HOP_5_KHOI_MEAN_SD.csv",
    "results/part_D/D5/D5_02_KIEM_TOAN_RO_RI.csv",
    "results/part_D/KIEM_TRA/KET_QUA_KIEM_THU_TRUNG_THUC.csv",
]
errors = []
for rel in required:
    if not (ROOT / rel).is_file():
        errors.append(f"Thiếu tệp: {rel}")

for name in ["Phan_A", "Phan_B", "Phan_C", "Phan_D"]:
    p = ROOT / "notebooks" / f"{name}.ipynb"
    if p.exists():
        try:
            nb = json.loads(p.read_text(encoding="utf-8"))
            if "cells" not in nb:
                errors.append(f"Notebook không có cells: {p.name}")
        except Exception as e:
            errors.append(f"Notebook JSON lỗi {p.name}: {e}")

# Đối chiếu SHA-256 với docs/FILE_MANIFEST_SHA256.csv (phát hiện tệp bị sửa sau khi công bố).
import hashlib
manifest = ROOT / "docs" / "FILE_MANIFEST_SHA256.csv"
if manifest.is_file():
    with manifest.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            p = ROOT / row["relative_path"]
            if not p.is_file():
                errors.append(f"Manifest: thiếu {row['relative_path']}")
            elif hashlib.sha256(p.read_bytes()).hexdigest() != row["sha256"]:
                errors.append(f"Manifest: SHA-256 khác {row['relative_path']}")

for rel in [
    "results/part_D/D5/D5_07_TONG_HOP_5_KHOI_MEAN_SD.csv",
    "results/part_D/D5/D5_02_KIEM_TOAN_RO_RI.csv",
]:
    p = ROOT / rel
    if p.exists():
        try:
            with p.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            if len(rows) < 2:
                errors.append(f"CSV không có dữ liệu: {rel}")
        except Exception as e:
            errors.append(f"CSV không đọc được {rel}: {e}")

if errors:
    print("VERIFY: FAIL")
    print("\n".join("- " + x for x in errors))
    sys.exit(1)

print("VERIFY: PASS")
print(f"Repository: {ROOT}")
print(f"Required checks: {len(required)}")
print("Lưu ý: kiểm tra này xác nhận cấu trúc/tính đọc được, không xác nhận độ đúng khoa học hoặc chạy lại notebook.")
