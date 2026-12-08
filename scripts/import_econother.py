#!/usr/bin/env python3
"""Import the known EconOther originals from the repository's upload draft."""

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath


FOLDER = Path(__file__).resolve().parents[1] / "data/2026_extended/EconOther"
INDEX = FOLDER / "FILE_INDEX.csv"
GIT_FILE_LIMIT = 100 * 1024 * 1024
PART_SIZE = 90 * 1024 * 1024
FIELDS = ("filename", "bytes", "sha256", "r_object", "dimensions", "numeric_values", "repo_parts")


def api_assets(repository: str, release_id: int) -> dict:
    command = ["gh", "api", f"repos/{repository}/releases/{release_id}/assets?per_page=100"]
    assets = json.loads(subprocess.check_output(command))
    return {asset["name"]: asset for asset in assets if asset["state"] == "uploaded"}


def download_asset(repository: str, asset: dict, path: Path) -> None:
    command = ["gh", "api", f"repos/{repository}/releases/assets/{int(asset['id'])}",
               "-H", "Accept: application/octet-stream"]
    with path.open("wb") as output:
        subprocess.run(command, stdout=output, check=True)
    if path.stat().st_size != asset["size"]:
        raise ValueError(f"The download size does not match {asset['name']}.")


def has_files(row: dict) -> bool:
    names = row["repo_parts"].split(" | ") if row["repo_parts"] else []
    if not names or any(Path(name).name != name for name in names):
        return False
    files = [FOLDER / name for name in names]
    return all(file.is_file() for file in files) and sum(file.stat().st_size for file in files) == int(row["bytes"])


def save_original(source: Path, row: dict) -> None:
    size = int(row["bytes"])
    with source.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    if source.stat().st_size != size or checksum != row["sha256"]:
        raise ValueError(f"{row['filename']} does not match the OECD file already supplied.")

    name = row["filename"]
    if size <= GIT_FILE_LIMIT:
        paths = [(source, FOLDER / name)]
    else:
        paths = []
        with source.open("rb") as stream:
            part_index = 1
            while block := stream.read(PART_SIZE):
                part = source.with_name(f"{name}.part{part_index:03d}")
                part.write_bytes(block)
                paths.append((part, FOLDER / part.name))
                part_index += 1

    for staged, destination in paths:
        if destination.exists():
            with staged.open("rb") as candidate, destination.open("rb") as current:
                if hashlib.file_digest(candidate, "sha256").digest() != hashlib.file_digest(current, "sha256").digest():
                    raise ValueError(f"{destination.name} already contains a different file.")

    for staged, destination in paths:
        if not destination.exists():
            shutil.move(staged, destination)
    row["repo_parts"] = " | ".join(destination.name for _, destination in paths)
    print(f"Verified and imported {name} ({size:,} bytes).", flush=True)


def unpack_selected(archive_path: Path, missing: dict, temp_dir: Path) -> None:
    with zipfile.ZipFile(archive_path) as archive:
        entries = {}
        for member in archive.infolist():
            name = PurePosixPath(member.filename).name
            if name not in missing or member.is_dir() or member.filename.startswith("__MACOSX/"):
                continue
            if name in entries:
                raise ValueError(f"The ZIP has more than one copy of {name}.")
            if member.file_size != int(missing[name]["bytes"]):
                raise ValueError(f"The ZIP contains an unexpected size for {name}.")
            entries[name] = member

        for name, member in entries.items():
            path = temp_dir / name
            with archive.open(member) as source, path.open("wb") as output:
                shutil.copyfileobj(source, output, length=1024 * 1024)
            save_original(path, missing[name])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-id", type=int, required=True)
    args = parser.parse_args()
    repository = os.environ["GITHUB_REPOSITORY"]

    if not INDEX.is_file():
        return
    with INDEX.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    missing = {row["filename"]: row for row in rows if not has_files(row)}
    if not missing:
        print("All indexed EconOther originals are already stored.")
        return

    assets = api_assets(repository, args.release_id)
    bundle = next((asset for name, asset in assets.items() if name.casefold() == "icio2026econother.zip"), None)
    if not bundle and not missing.keys() & assets.keys():
        print("No new EconOther RData files or ICIO2026econOTHER.zip in the upload draft.")
        return

    with tempfile.TemporaryDirectory(prefix="icio-econother-") as directory:
        temp_dir = Path(directory)
        for name in sorted(missing.keys() & assets.keys()):
            path = temp_dir / name
            download_asset(repository, assets[name], path)
            save_original(path, missing.pop(name))
            path.unlink(missing_ok=True)
        if bundle and missing:
            archive = temp_dir / "EconOther.zip"
            download_asset(repository, bundle, archive)
            unpack_selected(archive, missing, temp_dir)

    pending = INDEX.with_suffix(".tmp")
    with pending.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    pending.replace(INDEX)


if __name__ == "__main__":
    main()
