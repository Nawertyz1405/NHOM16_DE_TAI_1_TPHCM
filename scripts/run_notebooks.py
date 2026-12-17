#!/usr/bin/env python3
"""Chạy lại các notebook A-D và lưu bản notebook đã thực thi riêng theo từng lượt."""
from __future__ import annotations

import argparse
import datetime as dt
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback
import zipfile
import nbformat
from nbconvert.preprocessors import ExecutePreprocessor

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = {"A": "Phan_A.ipynb", "B": "Phan_B.ipynb",
             "C": "Phan_C.ipynb", "D": "Phan_D.ipynb"}

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Tái lập thực nghiệm bằng cách thực thi notebook A-D."
    )
    parser.add_argument("--part", choices=["A", "B", "C", "D", "all"],
                        default="all", help="Phần cần chạy; mặc định chạy A-D.")
    parser.add_argument("--timeout", type=int, default=7200,
                        help="Thời gian tối đa cho mỗi cell (giây), mặc định 7200.")
    parser.add_argument("--check-only", action="store_true",
                        help="Chỉ kiểm tra điều kiện chạy, không thực thi notebook.")
    args = parser.parse_args()

    # Luôn kiểm tra tính toàn vẹn cơ bản trước khi chạy.
    subprocess.run([sys.executable, str(ROOT / "scripts" / "verify_repository.py")],
                   cwd=ROOT, check=True)

    try:
        import nbconvert  # noqa: F401
        import nbformat   # noqa: F401
    except ImportError:
        print("THIẾU jupyter/nbconvert. Cài bằng: python -m pip install -r docs/requirements.txt")
        return 2

    selected = list(NOTEBOOKS) if args.part == "all" else [args.part]
    missing = [name for name in selected
               if not (ROOT / "notebooks" / NOTEBOOKS[name]).is_file()]
    if missing:
        print("THIẾU NOTEBOOK:", ", ".join(missing))
        return 2

    # Phần D cần OpenAQ API key. Không ghi khóa vào file/log.
    if "D" in selected and not os.environ.get("OPENAQ_API_KEY", "").strip():
        print("THIẾU OPENAQ_API_KEY.")
        print("Linux/macOS: export OPENAQ_API_KEY='...'; sau đó chạy lại.")
        print("PowerShell: $env:OPENAQ_API_KEY='...'")
        print("Không dán khóa vào notebook, README hoặc Git.")
        return 2

    run_id = dt.datetime.now().strftime("%Y%m%d_%H%M%S") + f"_{os.getpid()}"  # unique even when parts run in parallel
    run_dir = ROOT / "reproduction" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    print(f"\nThư mục lưu kết quả lượt chạy: {run_dir.relative_to(ROOT)}")

    # Mỗi notebook chạy trong thư mục riêng để không ghi đè kết quả nghiệm thu
    # hoặc kết quả của notebook khác.
    for part in selected:
        work = run_dir / f"part_{part}"
        executed = work / "executed_notebooks"
        work.mkdir(parents=True, exist_ok=True)
        executed.mkdir(parents=True, exist_ok=True)

        if part == "D":
            # Notebook D tìm hai tệp này ở thư mục làm việc hiện tại.
            rice = ROOT / "data" / "raw" / "rice_grid_HCM.npz"
            firms = ROOT / "data" / "raw" / "FIRMS_DIEM_NHIET_GOC_CO_TOA_DO.csv"
            if not rice.is_file():
                print(f"THIẾU dữ liệu bắt buộc cho D: {rice}")
                return 2
            if not firms.is_file():
                print(f"THIẾU cache FIRMS: {firms}")
                print("Cần bổ sung FIRMS_DIEM_NHIET_GOC_CO_TOA_DO.csv; không tự tải FIRMS để tránh gọi API ngoài ý muốn.")
                return 2
            shutil.copy2(rice, work / "rice_grid_HCM.npz")
            cache = ROOT / "data" / "raw" / "FIRMS_CACHE_GON.zip"
            if cache.is_file():
                shutil.copy2(cache, work / cache.name)
            shutil.copy2(firms, work / "FIRMS_DIEM_NHIET_GOC_CO_TOA_DO.csv")
            supplemental = ROOT / "data" / "raw" / "FIRMS_BO_SUNG.csv"
            if supplemental.is_file():
                shutil.copy2(supplemental, work / "FIRMS_BO_SUNG.csv")

            for name in ("NHAT_KY_TAI_THANH_CONG.csv", "NHAT_KY_BO_SUNG.csv"):
                src = ROOT / "data" / "raw" / name
                if not src.is_file():
                    print(f"Thiếu nhật ký FIRMS: {name}")
                    return 2
                shutil.copy2(src, work / name)

        notebook = ROOT / "notebooks" / NOTEBOOKS[part]
        print(f"\n{'=' * 68}\nBẮT ĐẦU PHẦN {part}: {notebook.name}\n{'=' * 68}")
        if args.check_only:
            print(f"CHECK-ONLY: notebook sẽ chạy trong {work}")
            continue

        log_path = work / "execution.log"
        output_path = executed / f"{notebook.stem}_EXECUTED.ipynb"
        try:
            with log_path.open("w", encoding="utf-8") as log:
                log.write(f"Notebook: {notebook.name}\nWorking directory: {work}\n")
                nb = nbformat.read(notebook, as_version=4)
                # Chỉ điều chỉnh thao tác giao diện trong bản sao thực thi.
                for cell in nb.cells:
                    if cell.cell_type != "code":
                        continue
                    if "# NẠP 2 FILE TỪ GOOGLE DRIVE" in cell.source:
                        cell.source = "import os, time, shutil\n_RUN_START=time.time()\nassert os.path.isfile('rice_grid_HCM.npz')\nassert os.path.isfile('FIRMS_DIEM_NHIET_GOC_CO_TOA_DO.csv')"
                    if part == "D" and "#@title D4.8" in cell.source:
                        cell.source = cell.source.replace("Tu_dong_cap_nhat_moi_gio = True", "Tu_dong_cap_nhat_moi_gio = False")
                    if "files.download(_zip)" in cell.source:
                        cell.source = cell.source.replace("from google.colab import files; files.download(_zip)", "print('ZIP đã lưu:', _zip)")
                kernel = nb.metadata.get("kernelspec", {}).get("name", "python3")
                executor = ExecutePreprocessor(timeout=args.timeout, kernel_name=kernel)
                executed_nb, _ = executor.preprocess(nb, {"metadata": {"path": str(work)}})
                nbformat.write(executed_nb, output_path)
        except Exception:
            with log_path.open("a", encoding="utf-8") as log:
                log.write(traceback.format_exc().replace(os.environ.get("OPENAQ_API_KEY") or "__NO_SECRET__", "[REDACTED]"))
            print(f"PHẦN {part} THẤT BẠI. Xem log: {log_path.relative_to(ROOT)}")
            print("Notebook đầu ra không được xem là kết quả chạy thành công.")
            return 1
        print(f"PHẦN {part}: EXECUTION PASS")
        print(f"Notebook đã chạy: {output_path.relative_to(ROOT)}")
        print(f"Nhật ký: {log_path.relative_to(ROOT)}")

    if args.check_only:
        print("\nCHECK PASS: đủ điều kiện sơ bộ; chưa chạy thí nghiệm.")
    else:
        print("\nREPRODUCTION PASS: tất cả notebook được chọn đã thực thi thành công.")
        print("Đối chiếu các tệp CSV/hình sinh ra trong thư mục reproduction/runs.")
        print("Lưu ý: kết quả D có thể thay đổi theo dữ liệu OpenAQ tại thời điểm truy xuất.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
