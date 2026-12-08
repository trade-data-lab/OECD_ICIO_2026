# OECD ICIO 2026 Extended · 2020–2024

This folder contains five annual CSVs supplied for the 2026 extended release. The ZIP was assembled from the supplied files with their contents intact and member names `2020.csv` through `2024.csv`. The file index records the supplied names, sizes and SHA-256 checksums. The source manifest records the assembled ZIP checksum and the order of its numbered parts. [File index](FILE_INDEX.csv) · [Source manifest](../SOURCE_MANIFEST.csv)

## Extract the CSVs

Run these commands from the root of a repository checkout.

```sh
python3 scripts/join_parts.py data/2026_extended/2020-2024/2020-2024_EXT_csv.zip.part001
python3 -m zipfile -e data/2026_extended/2020-2024/2020-2024_EXT_csv.zip icio-2020-2024
```

## Source

OECD (2026), *Inter-Country Input-Output tables, 2026 release (extended ICIO)*, [2020–2024 release](https://www.oecd.org/en/data/datasets/inter-country-input-output-tables.html).

[EconOther RData](../EconOther/) · [Release information and download history](../../../README.md)
