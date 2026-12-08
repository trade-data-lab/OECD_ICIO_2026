# OECD ICIO 2026 — Extended release

This repository is organized around the OECD 2026 extended Inter-Country Input-Output (ICIO) release for 1995–2024. The extended tables separately identify producer groups in China and Mexico.

[대시보드 열기](https://trade-data-lab.github.io/OECD_ICIO_2026/)

## Dashboard

The dashboard shows which periods have originals in the repository and which years have a parsed table. For each parsed year it lists the matrix dimensions and, where the relevant rows and industry columns are identifiable, OUT and VA totals in the original units.

After acquiring originals, the download workflow writes `assets/icio-summary.json`. For files added manually, use **Actions → Download OECD 2026 extended ICIO → Run workflow** and select the option to update the dashboard from repository files. You can also run `python3 scripts/build_dashboard_data.py` locally and commit the generated summary. The site reads published summaries from the GitHub branch so new summaries can appear after the data workflow pushes.

## Files by period

| Period folder | Additional download listed alongside it by OECD |
| --- | --- |
| [1995-1999](data/2026_extended/1995-1999/) | — |
| [2000-2004](data/2026_extended/2000-2004/) | EconA |
| [2005-2009](data/2026_extended/2005-2009/) | EconB |
| [2010-2014](data/2026_extended/2010-2014/) | EconVB |
| [2015-2019](data/2026_extended/2015-2019/) | EconZ |
| [2020-2024](data/2026_extended/2020-2024/) | [EconOther RData](data/2026_extended/EconOther/) |

[Annex and ReadMe](data/2026_extended/_metadata/) belong to the release as a whole.

The folders identify the files to collect. A folder's README does not indicate that the source file is present. When original files are saved, `data/2026_extended/SOURCE_MANIFEST.csv` records the source URL, byte size and SHA-256 checksum for each original. See [download history](https://github.com/trade-data-lab/OECD_ICIO_2026/actions/workflows/download-icio.yml) for the latest run.

## Acquisition

The workflow reads the links from the OECD release page. If the page is unavailable to the runner, `data/2026_extended/OECD_LINKS.csv` can supply confirmed links using the columns `label,source_url`. The downloader also accepts an official release page saved as HTML (`--html`) or a directory containing the browser downloads (`--local-dir`, with the page or link CSV).

The workflow uses public OECD file links and GitHub's built-in token to commit. No OECD API key is configured. Files above 90 MiB are stored in numbered parts. Run `python scripts/join_parts.py PATH_TO_FILE.part001` to reconstruct the original and compare its SHA-256 with the manifest.

## Upload original ZIP files downloaded in a browser

If OECD serves a browser challenge to the download workflow, download the extended ZIPs from the OECD release page. Attach the original files (for example, `2020-2024_EXT.zip`) to the **OECD ICIO 2026 확장판 원본 업로드** draft in [Releases](https://github.com/trade-data-lab/OECD_ICIO_2026/releases), then save the draft. Use **Actions → Import OECD ICIO browser downloads → Run workflow** to store the uploaded archives in their period folders and refresh the dashboard. The importer verifies archive integrity and records SHA-256 checksums.

The upload draft also accepts `ICIO2026econOTHER.zip` and the original EconOther `.RData` files. The [EconOther index](data/2026_extended/EconOther/FILE_INDEX.csv) records the sizes, array dimensions, SHA-256 checksums, and stored paths for the supplied set.

## Source

OECD (2026), *Inter-Country Input-Output tables, 2026 release (extended ICIO)*, [dataset page](https://www.oecd.org/en/data/datasets/inter-country-input-output-tables.html), accessed 8 December 2026. See the [OECD Terms and Conditions](https://www.oecd.org/en/about/terms-conditions.html).
