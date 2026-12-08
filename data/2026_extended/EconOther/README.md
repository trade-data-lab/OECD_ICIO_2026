# OECD ICIO 2026 Extended · EconOther

OECD가 2026 Extended ICIO 배포 페이지에서 `EconOther`로 표시한 보조 자료입니다. 파일 이름과 RData 내용은 제공받은 그대로 보존합니다.

[파일 목록과 SHA-256](FILE_INDEX.csv)에서 전체 제공 목록, 파일 크기, R 객체 이름, 배열의 차원과 값 개수, 저장 경로를 확인할 수 있습니다. `repo_parts`가 비어 있으면 원본이 저장소에 아직 들어오지 않은 상태입니다.

이 자료는 기간별 ZIP과 별도로 관리합니다. RData의 첫 번째 축에는 30개 위치가 있으며, 5년짜리 기간별 ZIP의 저장 또는 통계 집계 여부는 [대시보드](https://trade-data-lab.github.io/OECD_ICIO_2026/)에서 따로 표시합니다.

GitHub의 파일 크기 한도를 넘는 원본은 `.part001`, `.part002`로 나누어 저장합니다. 저장소 루트에서 `python scripts/join_parts.py PATH_TO_FILE.part001`를 실행하면 원래 파일을 복원할 수 있습니다. 복원 후 SHA-256을 목록과 비교하세요.

[OECD 원출처](https://www.oecd.org/en/data/datasets/inter-country-input-output-tables.html) · [OECD 이용약관](https://www.oecd.org/en/about/terms-conditions.html)
