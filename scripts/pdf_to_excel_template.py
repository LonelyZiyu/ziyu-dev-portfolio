#!/usr/bin/env python3
"""
Reusable PDF / Text Invoice & Table Extractor -> Clean CSV/Excel CLI Template.
可复用接单脚手架 #2：用于快速交付「PDF/账单/文本表格提取并导出干净 CSV/Excel」类海外急单。
Supports optional pdfplumber/openpyxl when installed, with clean zero-dependency text/CSV fallback.
"""

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any


def parse_text_records(text: str) -> list[dict[str, Any]]:
    """Extract common structured key-value / tabular rows from raw PDF or text dumps."""
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]
    records: list[dict[str, Any]] = []

    # Try detecting delimited rows (tab, pipe, or multi-space columns)
    row_pattern = re.compile(r"^(?P<date>\d{4}[-/]\d{2}[-/]\d{2})\s+(?P<desc>.+?)\s+(?P<amount>[$€£¥]?\s*-?\d[\d,]*\.?\d*)$")
    for ln in lines:
        m = row_pattern.match(ln)
        if m:
            amt = re.sub(r"[^0-9.-]", "", m.group("amount"))
            records.append({
                "date": m.group("date"),
                "description": m.group("desc").strip(),
                "amount": round(float(amt), 2) if amt else 0.0,
            })
    if records:
        return records

    # Fallback: key: value pairs
    kv: dict[str, Any] = {}
    for ln in lines:
        if ":" in ln:
            k, v = ln.split(":", 1)
            k_clean = re.sub(r"[^a-zA-Z0-9_ ]+", "", k).strip().lower().replace(" ", "_")
            if k_clean and v.strip():
                kv[k_clean] = v.strip()
    return [kv] if kv else [{"line_number": i + 1, "content": ln} for i, ln in enumerate(lines)]


def extract_from_pdf(pdf_path: Path) -> list[dict[str, Any]]:
    try:
        import pdfplumber  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "pdfplumber is not installed. Run `uv pip install pdfplumber` or `pip install pdfplumber`."
        ) from exc

    all_rows: list[dict[str, Any]] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables() or []
            if tables:
                for table in tables:
                    clean_tbl = [[(c or "").strip() for c in row] for row in table if any(c and c.strip() for c in row)]
                    if len(clean_tbl) < 2:
                        continue
                    headers = [h or f"col_{idx+1}" for idx, h in enumerate(clean_tbl[0])]
                    for data_row in clean_tbl[1:]:
                        item = {"page": page_num}
                        for h, val in zip(headers, data_row):
                            item[h] = re.sub(r"\s+", " ", val).strip()
                        all_rows.append(item)
            else:
                text = page.extract_text() or ""
                for rec in parse_text_records(text):
                    rec["page"] = page_num
                    all_rows.append(rec)
    return all_rows


def write_output(rows: list[dict[str, Any]], output_path: Path) -> None:
    if not rows:
        raise ValueError("No structured records extracted.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    headers: list[str] = []
    for r in rows:
        for k in r.keys():
            if k not in headers:
                headers.append(k)

    suffix = output_path.suffix.lower()
    if suffix == ".json":
        output_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    elif suffix == ".xlsx":
        try:
            import openpyxl  # type: ignore
        except ImportError as exc:
            raise RuntimeError("openpyxl is required for .xlsx output (`pip install openpyxl`).") from exc
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(headers)
        for r in rows:
            ws.append([r.get(h, "") for h in headers])
        wb.save(output_path)
    else:
        with output_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract tables/records from PDF or text into CSV/Excel/JSON.")
    parser.add_argument("input", type=Path, help="Input .pdf or .txt file")
    parser.add_argument("output", type=Path, help="Output .csv, .xlsx, or .json file")
    args = parser.parse_args()

    if args.input.suffix.lower() == ".pdf":
        rows = extract_from_pdf(args.input)
    else:
        rows = parse_text_records(args.input.read_text(encoding="utf-8", errors="ignore"))

    write_output(rows, args.output)
    print(json.dumps({"input": str(args.input), "output": str(args.output), "records_extracted": len(rows)}, indent=2))


if __name__ == "__main__":
    main()
