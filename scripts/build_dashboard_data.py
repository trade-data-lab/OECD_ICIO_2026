#!/usr/bin/env python3
"""Generate the dashboard summary from the repository's extended ICIO files."""

from __future__ import annotations

import csv
import io
import json
import math
import re
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from download_icio import DATA_ROOT, FOLDERS, PERIODS, official_url

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets/icio-summary.json"
YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
INDUSTRY_COLUMN = re.compile(r"[A-Z][A-Z0-9]{2,4}_[A-Z]?\d[A-Z0-9]*")


def read_index(path: Path) -> dict[str, dict[str, str]]:
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        return {row["label"]: row for row in csv.DictReader(file)}


def original_paths(row: dict[str, str], label: str) -> list[Path]:
    if not row:
        return []
    parent = ROOT / DATA_ROOT / FOLDERS[label]
    paths = [ROOT / path for path in row["repository_paths"].split(" | ")]
    expected_size = int(row["size_bytes"])
    if expected_size <= 0 or any(
        path.parent != parent or not path.is_file() or path.is_symlink() for path in paths
    ):
        return []
    return paths if sum(path.stat().st_size for path in paths) == expected_size else []


def data_year(filename: str, years: set[int]) -> int | None:
    if "_SML" in filename.upper():
        return None
    matches = years.intersection(int(year) for year in YEAR.findall(Path(filename).stem))
    return next(iter(matches)) if len(matches) == 1 else None


def total(row: list[str], industry_columns: list[int]) -> float | None:
    if not industry_columns:
        return None
    try:
        value = math.fsum(float(row[column]) for column in industry_columns)
    except (ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def summarize_year(binary, year: int) -> dict:
    with io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader, [])
        if len(header) < 2:
            raise ValueError("no ICIO column header was found")
        industries = [
            index for index, name in enumerate(header)
            if index and INDUSTRY_COLUMN.fullmatch(name.strip().upper())
        ]
        row_count = 0
        values = {}
        for row in reader:
            if not row or not row[0].strip():
                continue
            if len(row) != len(header):
                raise ValueError("a row has a different size than the header")
            row_count += 1
            code = row[0].strip().upper()
            if code in {"OUT", "VA"}:
                values[code] = total(row, industries) if code not in values else None
        if row_count == 0:
            raise ValueError("the table has no data rows")
    return {
        "year": year, "rows": row_count, "columns": len(header) - 1,
        "output": values.get("OUT"), "value_added": values.get("VA"),
    }


def summarize_archive(path: Path, years: set[int], records: dict[int, dict]) -> None:
    with zipfile.ZipFile(path) as archive:
        for member in archive.infolist():
            if member.is_dir() or Path(member.filename).suffix.lower() != ".csv":
                continue
            filename = Path(member.filename).name
            year = data_year(filename, years)
            if year is None or year in records or filename.startswith("."):
                continue
            try:
                records[year] = summarize_year(archive.open(member), year)
            except (OSError, UnicodeError, ValueError, csv.Error, zipfile.BadZipFile) as error:
                print(f"{path.name}/{filename}: {error}")


def add_source(paths: list[Path], filename: str, years: set[int], records: dict[int, dict]) -> bool:
    try:
        if filename.lower().endswith(".csv"):
            year = data_year(filename, years)
            if year is None or len(paths) != 1:
                return False
            if year not in records:
                records[year] = summarize_year(paths[0].open("rb"), year)
        elif len(paths) == 1:
            summarize_archive(paths[0], years, records)
        else:
            with tempfile.TemporaryDirectory(prefix="icio-summary-") as temp_dir:
                joined = Path(temp_dir) / "period.zip"
                with joined.open("wb") as output:
                    for path in paths:
                        with path.open("rb") as part:
                            shutil.copyfileobj(part, output, length=1024 * 1024)
                summarize_archive(joined, years, records)
    except (OSError, UnicodeError, ValueError, csv.Error, zipfile.BadZipFile) as error:
        print(f"{filename}: {error}")
        return False
    return True


def summarize_period(period: str, manifest: dict, links: dict) -> dict:
    years = set(range(int(period[:4]), int(period[5:]) + 1))
    records = {}
    original = manifest.get(period, {})
    paths = original_paths(original, period)
    stored = False
    if paths:
        stored = add_source(paths, original["filename"], years, records)

    period_dir = ROOT / DATA_ROOT / period
    for path in sorted(period_dir.iterdir()) if period_dir.is_dir() else []:
        if path in paths or not path.is_file() or path.is_symlink():
            continue
        if path.suffix.lower() == ".csv" and data_year(path.name, years) is not None:
            stored = add_source([path], path.name, years, records) or stored
        elif path.suffix.lower() == ".zip" and period in path.name and "_EXT" in path.name.upper():
            stored = add_source([path], path.name, years, records) or stored

    supplement = next((label for label, parent in FOLDERS.items() if parent == period and label != period), None)
    source_url = original.get("source_url") or links.get(period, {}).get("source_url", "")
    return {
        "period": period,
        "stored": stored,
        "source_url": source_url if official_url(source_url) else None,
        "years": [records[year] for year in sorted(records)],
        "supplement": {"label": supplement, "stored": bool(original_paths(manifest.get(supplement, {}), supplement))}
        if supplement else None,
    }


def summarize_econ_other() -> dict | None:
    folder = ROOT / DATA_ROOT / "EconOther"
    index = folder / "FILE_INDEX.csv"
    if not index.is_file():
        return None

    with index.open(encoding="utf-8-sig", newline="") as file:
        entries = list(csv.DictReader(file))

    stored = 0
    for row in entries:
        names = row["repo_parts"].split(" | ") if row["repo_parts"] else []
        if not names or any(Path(name).name != name for name in names):
            continue
        files = [folder / name for name in names]
        if all(path.is_file() for path in files) and sum(path.stat().st_size for path in files) == int(row["bytes"]):
            stored += 1

    return {"provided_files": len(entries), "stored_files": stored}


def main() -> None:
    manifest = read_index(ROOT / DATA_ROOT / "SOURCE_MANIFEST.csv")
    links = read_index(ROOT / DATA_ROOT / "OECD_LINKS.csv")
    summary = {
        "periods": [summarize_period(period, manifest, links) for period in PERIODS],
        "documentation": {
            label: bool(original_paths(manifest.get(label, {}), label)) for label in ("Annex", "ReadMe")
        },
    }

    if econ_other := summarize_econ_other():
        summary["econ_other"] = econ_other

    if OUTPUT.is_file():
        previous = json.loads(OUTPUT.read_text(encoding="utf-8"))
        previous.pop("generated_at", None)
        if previous == summary:
            print("Dashboard summary is current.")
            return

    summary["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Dashboard summary written to {OUTPUT.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
