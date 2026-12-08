#!/usr/bin/env python3
"""Download OECD's 2026 extended ICIO files into period folders."""

from __future__ import annotations

import csv
import hashlib
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from email.message import Message
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

SOURCE_PAGE = "https://www.oecd.org/en/data/datasets/inter-country-input-output-tables.html"
DATA_ROOT = Path("data/2026_extended")
MAX_GIT_FILE_BYTES = 90 * 1024 * 1024
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.oecd.org/",
}
PERIOD_RE = re.compile(r"(19|20)\d{2}\s*[-–]\s*(19|20)\d{2}")
ECON_RE = re.compile(r"\bEcon(?:Other|VB|A|B|Z)\b", re.IGNORECASE)
ECON_PERIODS = {
    "econa": "2000-2004",
    "econb": "2005-2009",
    "econvb": "2010-2014",
    "econz": "2015-2019",
    "econother": "2020-2024",
}
PERIODS = {
    "1995-1999", "2000-2004", "2005-2009",
    "2010-2014", "2015-2019", "2020-2024",
}


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def safe_name(value: str) -> str:
    value = unquote(value)
    value = re.sub(r"[^A-Za-z0-9._-]+", "_", value)
    return value.strip("._") or "download"


def find_release_links(html: str) -> list[dict[str, str | None]]:
    soup = BeautifulSoup(html, "html.parser")
    heading = None
    for candidate in soup.find_all(re.compile(r"^h[1-6]$")):
        if clean_text(candidate.get_text(" ", strip=True)).casefold() == "2026 release (extended icio)":
            heading = candidate
            break
    if heading is None:
        raise RuntimeError("Could not find the OECD 2026 extended ICIO section.")

    links = []
    for element in heading.find_all_next(True):
        if element.name in {"h1", "h2", "h3"} and element is not heading:
            break
        if element.name != "a" or not element.get("href"):
            continue
        label = clean_text(
            element.get_text(" ", strip=True)
            or element.get("aria-label")
            or element.get("title")
            or ""
        )
        if not label:
            continue
        url = urljoin(SOURCE_PAGE, element["href"])
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith("oecd.org"):
            continue

        lower = label.casefold()
        period_match = PERIOD_RE.search(label)
        econ_match = ECON_RE.search(label)
        period = None
        category = "data"
        if lower.startswith("annex"):
            category = "metadata"
        elif lower.startswith("readme") or lower.startswith("read me"):
            category = "metadata"
        elif period_match:
            period = re.sub(r"\s+", "", period_match.group(0)).replace("–", "-")
        elif econ_match:
            period = ECON_PERIODS.get(econ_match.group(0).casefold())
        if period and period not in PERIODS:
            period = None
        if category == "data" and period is None:
            print(f"Skipping unclassified OECD link: {label} — {url}")
            continue
        links.append({"label": label, "url": url, "period": period, "category": category})

    unique = []
    seen = set()
    for link in links:
        if link["url"] not in seen:
            seen.add(link["url"])
            unique.append(link)
    if not unique:
        raise RuntimeError("No downloadable links were found in the OECD extended ICIO section.")
    return unique


def filename_from_response(response: requests.Response, url: str, label: str) -> str:
    disposition = response.headers.get("Content-Disposition", "")
    if disposition:
        message = Message()
        message["content-disposition"] = disposition
        filename = message.get_filename()
        if filename:
            return safe_name(filename)
    name = Path(unquote(urlparse(url).path)).name
    if not name or "." not in name:
        name = safe_name(label) + ".bin"
    return safe_name(name)


def download(url: str, label: str) -> tuple[Path, str]:
    with requests.get(url, headers=HEADERS, stream=True, timeout=(30, 300)) as response:
        response.raise_for_status()
        filename = filename_from_response(response, url, label)
        fd, temp_name = tempfile.mkstemp(prefix="icio-download-")
        os.close(fd)
        temp_path = Path(temp_name)
        first = True
        with temp_path.open("wb") as output:
            for block in response.iter_content(chunk_size=1024 * 1024):
                if not block:
                    continue
                if first:
                    first = False
                    if block.lstrip().lower().startswith((b"<!doctype html", b"<html")):
                        raise RuntimeError(f"OECD returned an HTML page instead of a file: {url}")
                output.write(block)
        if temp_path.stat().st_size == 0:
            temp_path.unlink(missing_ok=True)
            raise RuntimeError(f"OECD returned an empty file: {url}")
        return temp_path, filename


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def choose_destination(folder: Path, filename: str, label: str, digest: str) -> Path:
    destination = folder / filename
    if not destination.exists():
        return destination
    if sha256(destination) == digest:
        return destination
    prefix = safe_name(label)
    destination = folder / f"{prefix}__{filename}"
    index = 2
    while destination.exists() and sha256(destination) != digest:
        destination = folder / f"{prefix}_{index}__{filename}"
        index += 1
    return destination


def store_file(temp_path: Path, folder: Path, filename: str, label: str) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    original_digest = sha256(temp_path)
    if temp_path.stat().st_size <= MAX_GIT_FILE_BYTES:
        destination = choose_destination(folder, filename, label, original_digest)
        if not destination.exists():
            shutil.move(str(temp_path), destination)
        else:
            temp_path.unlink(missing_ok=True)
        return [destination]

    # GitHub rejects individual Git blobs at 100 MB. Split only oversized
    # downloads into exact binary pieces; join_parts.py reconstructs the source.
    part_paths = []
    with temp_path.open("rb") as source:
        part_number = 1
        while True:
            block = source.read(MAX_GIT_FILE_BYTES)
            if not block:
                break
            part_name = f"{filename}.part{part_number:03d}"
            part_digest = hashlib.sha256(block).hexdigest()
            destination = choose_destination(folder, part_name, label, part_digest)
            if not destination.exists():
                destination.write_bytes(block)
            part_paths.append(destination)
            part_number += 1
    temp_path.unlink(missing_ok=True)
    return part_paths


def main() -> int:
    response = requests.get(SOURCE_PAGE, headers=HEADERS, timeout=(30, 120))
    response.raise_for_status()
    links = find_release_links(response.text)
    DATA_ROOT.mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    for item in links:
        label = str(item["label"])
        url = str(item["url"])
        if item["category"] == "metadata":
            folder = DATA_ROOT / "_metadata"
        else:
            folder = DATA_ROOT / str(item["period"])
        print(f"Downloading {label}: {url}", flush=True)
        temp_path, filename = download(url, label)
        paths = store_file(temp_path, folder, filename, label)
        for path in paths:
            manifest_rows.append({
                "label": label,
                "period": item["period"] or "",
                "source_url": url,
                "local_path": path.as_posix(),
                "size_bytes": path.stat().st_size,
                "sha256": sha256(path),
                "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            })

    manifest = DATA_ROOT / "SOURCE_MANIFEST.csv"
    fields = ["label", "period", "source_url", "local_path", "size_bytes", "sha256", "retrieved_utc"]
    with manifest.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(manifest_rows)
    print(f"Saved {len(manifest_rows)} file item(s) from {len(links)} OECD link(s).")
    print(f"Manifest: {manifest}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Download failed: {error}", file=sys.stderr)
        raise
