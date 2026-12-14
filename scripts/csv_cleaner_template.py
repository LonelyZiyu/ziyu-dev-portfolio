#!/usr/bin/env python3
"""
Reusable CSV/TSV Data Cleaner & Normalizer CLI Template.
快速复用的接单脚本脚手架：用于处理客户发来的脏 CSV/表格数据（去重、去空格、统一邮箱/金额/日期格式、输出干净 CSV/JSON + 清洗报告）。
"""

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any


def clean_value(key: str, val: str) -> Any:
    text = re.sub(r"\s+", " ", (val or "").strip())
    k = key.lower()
    if "email" in k:
        return text.lower()
    if any(word in k for word in ("amount", "price", "cost", "total", "usd")):
        num = re.sub(r"[^0-9.-]", "", text)
        try:
            return round(float(num), 2) if num else 0.0
        except ValueError:
            return text
    return text


def clean_csv_file(input_path: Path, output_path: Path, dedupe: bool = True) -> dict:
    with input_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError("Input CSV has no header row.")
        clean_headers = [h.strip() for h in reader.fieldnames if h and h.strip()]

        seen = set()
        rows = []
        total = 0
        duplicates = 0
        empty_rows = 0

        for raw_row in reader:
            total += 1
            row = {h: clean_value(h, raw_row.get(orig_h, "")) for h, orig_h in zip(clean_headers, reader.fieldnames) if orig_h and orig_h.strip()}
            if not any(str(v).strip() for v in row.values()):
                empty_rows += 1
                continue
            row_sig = tuple((k, str(row[k])) for k in clean_headers)
            if dedupe and row_sig in seen:
                duplicates += 1
                continue
            seen.add(row_sig)
            rows.append(row)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.suffix.lower() == ".json":
        output_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    else:
        with output_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=clean_headers)
            writer.writeheader()
            writer.writerows(rows)

    return {
        "input_rows": total,
        "output_rows": len(rows),
        "duplicates_removed": duplicates,
        "empty_rows_removed": empty_rows,
        "output_file": str(output_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean and normalize messy CSV files.")
    parser.add_argument("input", type=Path, help="Path to messy input CSV")
    parser.add_argument("output", type=Path, help="Path to cleaned output (.csv or .json)")
    parser.add_argument("--no-dedupe", action="store_true", help="Keep duplicate rows")
    args = parser.parse_args()

    stats = clean_csv_file(args.input, args.output, dedupe=not args.no_dedupe)
    print(json.dumps(stats, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
