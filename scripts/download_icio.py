#!/usr/bin/env python3
"""Stage the original OECD 2026 extended ICIO downloads by period."""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import shutil
import sys
import tempfile
import zipfile
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request, urlopen

DATA_ROOT = Path("data/2026_extended")
PAGES = (
    "https://www.oecd.org/en/data/datasets/inter-country-input-output-tables.html",
    "https://www.oecd.org/fr/data/datasets/inter-country-input-output-tables.html",
)
RELEASE_TITLES = {"2026 release (extended icio)", "edition 2026 (version étendue)"}
PERIODS = ("1995-1999", "2000-2004", "2005-2009", "2010-2014", "2015-2019", "2020-2024")
FOLDERS = {period: period for period in PERIODS} | {
    "EconA": "2000-2004",
    "EconB": "2005-2009",
    "EconVB": "2010-2014",
    "EconZ": "2015-2019",
    "EconOther": "2020-2024",
    "Annex": "_metadata",
    "ReadMe": "_metadata",
}
LABELS = {label.casefold(): label for label in FOLDERS} | {"read me": "ReadMe"}
HEADINGS = {f"h{number}" for number in range(1, 7)}
MAX_PART_BYTES = 90 * 1024 * 1024
MANIFEST_FIELDS = ("label", "source_url", "filename", "size_bytes", "sha256", "repository_paths")


def normalized(text: str) -> str:
    return " ".join(text.split()).replace("–", "-").casefold()


def official_url(url: str) -> bool:
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    return (
        parsed.scheme == "https" and not parsed.username and not parsed.password
        and (host in {"oecd.org", "oe.cd"} or host.endswith(".oecd.org"))
    )


class ReleaseLinks(HTMLParser):
    def __init__(self, page_url: str):
        super().__init__()
        self.page_url = page_url
        self.release_heading = None
        self.finished = False
        self.heading = None
        self.heading_text = []
        self.anchor = None
        self.anchor_text = []
        self.links = {}

    def handle_starttag(self, tag, attrs):
        if tag in HEADINGS:
            self.heading = tag
            self.heading_text = []
        if tag == "a" and self.release_heading and not self.finished:
            self.anchor = dict(attrs).get("href")
            self.anchor_text = []

    def handle_data(self, text):
        if self.heading:
            self.heading_text.append(text)
        if self.anchor:
            self.anchor_text.append(text)

    def handle_endtag(self, tag):
        if tag == self.heading:
            if self.release_heading and tag <= self.release_heading:
                self.finished = True
            if normalized("".join(self.heading_text)) in RELEASE_TITLES and not self.finished:
                self.release_heading = tag
            self.heading = None
        if tag == "a" and self.anchor:
            label = LABELS.get(normalized("".join(self.anchor_text)))
            url = urljoin(self.page_url, self.anchor)
            if label and official_url(url):
                self.links.setdefault(label, url)
            self.anchor = None


def links_from_page(html: str, url: str) -> dict[str, str]:
    parser = ReleaseLinks(url)
    parser.feed(html)
    if missing := set(PERIODS) - parser.links.keys():
        raise ValueError(f"2026 extended ICIO links missing for {', '.join(sorted(missing))}")
    return parser.links


def access_error(error: HTTPError) -> str:
    details = [f"HTTP {error.code} {error.reason}"]
    for key in ("Server", "Content-Type", "CF-Mitigated", "X-Cache", "Retry-After", "Proxy-Status"):
        if value := error.headers.get(key):
            details.append(f"{key}={value}")
    if error.headers.get("WWW-Authenticate"):
        details.append("WWW-Authenticate was present")
    with error:
        preview = error.read(4096).decode("utf-8", errors="replace")
    if error.headers.get_content_type() == "text/html":
        preview = " | ".join(
            unescape(item) for item in re.findall(r"<(?:title|h1|h2)\b[^>]*>([^<]+)", preview, re.I)
        )
    preview = " ".join("".join(ch for ch in preview if ch.isprintable() or ch.isspace()).split())[:300]
    if preview:
        details.append(f"response: {preview}")
    return " | ".join(details)


def request(url: str):
    headers = {"User-Agent": "trade-data-lab/OECD_ICIO_2026", "Accept-Encoding": "identity"}
    if urlsplit(url).hostname == "webfs-sti.oecd.org":
        headers["Referer"] = PAGES[0]
        headers["Accept"] = "application/zip, application/octet-stream, */*;q=0.8"
    try:
        return urlopen(Request(url, headers=headers), timeout=60)
    except HTTPError as error:
        raise OSError(access_error(error)) from error


def get_links(args) -> dict[str, str]:
    if args.links:
        with args.links.open(encoding="utf-8-sig", newline="") as file:
            links = {row["label"].strip(): row["source_url"].strip() for row in csv.DictReader(file)}
        if not links or any(label not in FOLDERS or not official_url(url) for label, url in links.items()):
            raise ValueError("The link CSV must list known labels and their official OECD HTTPS links.")
        return links
    if args.html:
        return links_from_page(args.html.read_text(encoding="utf-8-sig"), PAGES[0])

    errors = []
    for page in PAGES:
        try:
            with request(page) as response:
                html = response.read().decode("utf-8", errors="replace")
            return links_from_page(html, page)
        except (OSError, ValueError) as error:
            errors.append(f"{page}: {error}")
    raise ValueError("Could not read OECD's published download links.\n" + "\n".join(errors))


def original_name(name: str) -> str:
    name = Path(unquote(name).replace("\\", "/")).name.strip()
    if not name or name in {".", "..", "README.md", "SOURCE_MANIFEST.csv"} or name.startswith("."):
        raise ValueError("The source did not provide a usable filename.")
    return name


def download(url: str, target: Path, local_dir: Path | None, local_filename: str | None = None) -> str:
    if local_dir:
        filename = original_name(local_filename or urlsplit(url).path)
        shutil.copyfile(local_dir / filename, target)
        return filename
    with request(url) as response:
        if response.headers.get_content_type() in {"text/html", "application/xhtml+xml"}:
            raise ValueError("OECD returned a webpage instead of a download.")
        filename = original_name(response.headers.get_filename() or urlsplit(response.geturl()).path)
        with target.open("wb") as output:
            shutil.copyfileobj(response, output, length=1024 * 1024)
        length = response.headers.get("Content-Length")
        if length and target.stat().st_size != int(length):
            raise ValueError("The download size does not match OECD's response.")
    return filename


def save_archive(
    label: str, url: str, folder: Path, local_dir: Path | None, local_filename: str | None = None
) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".icio-", dir=folder) as temp_dir:
        stage = Path(temp_dir)
        raw = stage / "download"
        print(f"Reading {label} from {url}", flush=True)
        filename = download(url, raw, local_dir, local_filename)
        size = raw.stat().st_size
        if not size:
            raise ValueError(f"{filename} is empty")
        if label in PERIODS or filename.lower().endswith((".zip", ".xlsx")):
            with zipfile.ZipFile(raw) as archive:
                if not archive.namelist() or archive.testzip() is not None:
                    raise ValueError(f"{filename} failed ZIP integrity verification")
                if local_filename:
                    start, end = map(int, label.split("-"))
                    years = set(range(start, end + 1))
                    members = (Path(name).stem for name in archive.namelist()
                               if Path(name).suffix.lower() in {".csv", ".zip"}
                               and not name.startswith("__MACOSX/")
                               and "_SML" not in name.upper())
                    found = {int(year) for name in members
                             for year in re.findall(r"(?<!\d)(?:19|20)\d{2}(?!\d)", name)} & years
                    if found != years:
                        missing = ", ".join(map(str, sorted(years - found)))
                        raise ValueError(f"{filename} does not contain files for {missing}")
        elif filename.lower().endswith(".pdf"):
            with raw.open("rb") as source:
                if source.read(5) != b"%PDF-":
                    raise ValueError(f"{filename} is not a PDF")
        with raw.open("rb") as source:
            checksum = hashlib.file_digest(source, "sha256").hexdigest()

        if size <= MAX_PART_BYTES:
            files = [(raw, folder / filename)]
        else:
            files = []
            with raw.open("rb") as source:
                part_number = 1
                while content := source.read(MAX_PART_BYTES):
                    part = stage / f"{filename}.part{part_number:03d}"
                    part.write_bytes(content)
                    files.append((part, folder / part.name))
                    part_number += 1

        for staged, destination in files:
            if destination.exists():
                with staged.open("rb") as candidate, destination.open("rb") as previous:
                    if hashlib.file_digest(candidate, "sha256").digest() != hashlib.file_digest(previous, "sha256").digest():
                        raise ValueError(f"{destination} already holds a different file")
        for staged, destination in files:
            if not destination.exists():
                staged.replace(destination)

        print(f"Saved {label}, {size:,} bytes, SHA-256 {checksum}", flush=True)
        return dict(label=label, source_url=url, filename=filename, size_bytes=size, sha256=checksum,
                    repository_paths=" | ".join(dst.as_posix() for _, dst in files))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--html", type=Path, help="OECD release page saved as HTML")
    source.add_argument("--links", type=Path, help="CSV with label and source_url columns")
    source.add_argument("--uploaded-period", choices=PERIODS, help="Import one original extended archive from a browser download")
    parser.add_argument("--local-dir", type=Path, help="Use source files already downloaded from OECD")
    args = parser.parse_args()

    local_filename = None
    if args.uploaded_period:
        if not args.local_dir:
            parser.error("--uploaded-period requires --local-dir")
        period = args.uploaded_period
        local_filename = f"{period}_EXT.zip"
        url = PAGES[0]
        source_index = DATA_ROOT / "OECD_LINKS.csv"
        if source_index.is_file():
            with source_index.open(encoding="utf-8-sig", newline="") as file:
                for row in csv.DictReader(file):
                    if row["label"] == period and official_url(row["source_url"]):
                        url = row["source_url"]
                        break
        links = {period: url}
    else:
        links = get_links(args)
    manifest = DATA_ROOT / "SOURCE_MANIFEST.csv"
    rows = {}
    if manifest.exists():
        with manifest.open(encoding="utf-8", newline="") as file:
            rows = {row["label"]: row for row in csv.DictReader(file)}
    errors = []
    for label, url in links.items():
        try:
            rows[label] = save_archive(label, url, DATA_ROOT / FOLDERS[label], args.local_dir, local_filename)
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            errors.append(f"{label}: {error}")
    if rows:
        DATA_ROOT.mkdir(parents=True, exist_ok=True)
        pending = manifest.with_suffix(".tmp")
        with pending.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=MANIFEST_FIELDS)
            writer.writeheader()
            writer.writerows(rows[label] for label in FOLDERS if label in rows)
        pending.replace(manifest)

    required = links if args.uploaded_period else FOLDERS
    if missing := required.keys() - rows.keys():
        errors.append(f"Files still missing: {', '.join(sorted(missing))}")
    for error in errors:
        print(error, file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)
