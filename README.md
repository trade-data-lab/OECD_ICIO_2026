# OECD ICIO 2026 — Extended release

This repository stores the OECD 2026 extended Inter-Country Input-Output (ICIO) release, grouped by the five-year periods published by OECD.

## Source

- OECD dataset page: https://www.oecd.org/en/data/datasets/inter-country-input-output-tables.html
- Coverage: 1995–2024, grouped as 1995–1999, 2000–2004, 2005–2009, 2010–2014, 2015–2019, and 2020–2024.

## Repository layout

```
data/2026_extended/
├── _metadata/       # OECD Annex and ReadMe
├── 1995-1999/
├── 2000-2004/
├── 2005-2009/
├── 2010-2014/
├── 2015-2019/
├── 2020-2024/
└── SOURCE_MANIFEST.csv
```

The GitHub Actions workflow reads the OECD page's 2026 extended ICIO links, downloads the source files, records source URLs and SHA-256 checksums, and commits them. Source filenames and formats are preserved. If an individual source file exceeds GitHub's 100 MB file limit, it is stored as exact binary parts and can be reassembled with `python scripts/join_parts.py`.

## Access requirements

The OECD files are linked from the public dataset page; no OECD API key is used. The workflow uses GitHub's repository-provided `GITHUB_TOKEN` to commit downloaded files.

## Citation

OECD, *Inter-Country Input-Output tables (ICIO), 2026 release (extended ICIO)*. Accessed 8 December 2026. https://www.oecd.org/en/data/datasets/inter-country-input-output-tables.html
