"use strict";

const repository = "https://github.com/trade-data-lab/OECD_ICIO_2026";
const folder = `${repository}/tree/main/data/2026_extended`;
const latestSummary = "https://raw.githubusercontent.com/trade-data-lab/OECD_ICIO_2026/main/assets/icio-summary.json";
const number = new Intl.NumberFormat("ko-KR", { maximumFractionDigits: 2 });
const seoulTime = new Intl.DateTimeFormat("ko-KR", {
  dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Seoul",
});
const byId = (id) => document.getElementById(id);
let dashboard;
let selectedPeriod = null;

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function link(label, href) {
  const anchor = node("a", label);
  anchor.href = href;
  return anchor;
}

function yearRange(period) {
  return period.replace("-", "–");
}

function oecdLink(url) {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    const host = parsed.hostname;
    return parsed.protocol === "https:" &&
      (host === "oecd.org" || host.endsWith(".oecd.org") || host === "oe.cd") ? parsed.href : null;
  } catch {
    return null;
  }
}

function showStatistics() {
  if (!dashboard) return;
  const scope = selectedPeriod
    ? dashboard.periods.filter((item) => item.period === selectedPeriod)
    : dashboard.periods;
  const years = scope.flatMap((item) => item.years).sort((left, right) => left.year - right.year);

  byId("statistics-scope").textContent = selectedPeriod
    ? yearRange(selectedPeriod)
    : "전체 기간 · 1995–2024";
  byId("reset-period").hidden = !selectedPeriod;
  for (const button of byId("period-selector").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.period === selectedPeriod));
  }

  byId("statistics-empty").hidden = years.length > 0;
  byId("statistics-table").hidden = years.length === 0;
  byId("method-note").hidden = years.length === 0;
  if (!years.length) {
    byId("statistics-empty-title").textContent = "이 범위에서 집계된 원표가 없습니다.";
    byId("statistics-empty-copy").textContent = scope.some((item) => item.stored)
      ? "원본 파일이 있습니다. 연도별 CSV에서 통계를 읽을 수 있는지 확인해야 합니다."
      : "원본 파일이 저장되면 연도별 표를 집계해 이곳에 표시합니다.";
    return;
  }
  byId("statistics-rows").replaceChildren(...years.map((record) => {
    const row = node("tr");
    const title = node("th", String(record.year));
    title.scope = "row";
    row.append(title);
    for (const value of [record.rows, record.columns, record.output, record.value_added]) {
      row.append(node("td", Number.isFinite(value) ? number.format(value) : "—", "number"));
    }
    return row;
  }));
}

function renderSummary(summary) {
  if (dashboard && Date.parse(summary.generated_at) <= Date.parse(dashboard.generated_at)) return;
  dashboard = summary;
  const saved = summary.periods.filter((item) => item.stored).length;
  const years = summary.periods.reduce((count, item) => count + item.years.length, 0);
  const status = byId("load-status");
  status.dataset.state = saved > 0 ? "available" : "empty";
  status.textContent = saved === 0
    ? "기간별 원표는 아직 저장되지 않았습니다. 연도별 통계는 원표를 확보한 뒤 표시합니다."
    : `저장소에서 ${saved}개 기간의 원표를 확인했고, ${years}개 연도의 통계를 집계했습니다.`;
  if (summary.econ_other?.stored_files) {
    status.textContent += ` EconOther RData는 ${summary.econ_other.stored_files}개 저장되어 있습니다.`;
  }
  byId("stored-periods").textContent = saved;
  byId("observed-years").textContent = years;
  const timestamp = byId("summary-time");
  timestamp.dateTime = summary.generated_at;
  timestamp.textContent = `${seoulTime.format(new Date(summary.generated_at))} (한국 시간)`;

  const selector = byId("period-selector");
  const rows = byId("period-rows");
  const cards = [];
  const entries = [];
  for (const item of summary.periods) {
    const caption = yearRange(item.period);
    const button = node("button", undefined, "period");
    button.type = "button";
    button.dataset.period = item.period;
    button.setAttribute("aria-controls", "statistics");
    const progress = node("progress");
    progress.max = 5;
    progress.value = item.years.length;
    progress.setAttribute("aria-label", `${caption}년 통계 집계 범위`);
    button.append(node("strong", caption), node("span", `${item.years.length} / 5년 집계`), progress);
    button.addEventListener("click", () => {
      selectedPeriod = selectedPeriod === item.period ? null : item.period;
      showStatistics();
    });
    cards.push(button);

    const row = node("tr");
    const rowLabel = node("th", caption);
    rowLabel.scope = "row";
    const storage = node("td");
    const badge = node("span", item.stored ? "저장됨" : "미저장", "badge");
    badge.dataset.stored = String(item.stored);
    storage.append(badge);
    const related = item.supplement
      ? `${item.supplement.label} · ${item.supplement.stored ? "저장됨" : "미저장"}` : "—";
    const files = node("td", undefined, "links");
    files.append(link("GitHub 폴더 ↗", `${folder}/${item.period}`));
    const source = oecdLink(item.source_url);
    if (source) {
      const label = new URL(source).pathname.toLowerCase().endsWith(".zip") ? "OECD ZIP ↗" : "OECD 배포 페이지 ↗";
      files.append(link(label, source));
    }
    const supplemental = node("td", related);
    if (item.supplement?.label === "EconOther" && summary.econ_other) {
      const { stored_files, provided_files } = summary.econ_other;
      supplemental.replaceChildren(link(`EconOther · ${stored_files}/${provided_files}개`, `${folder}/EconOther`));
    }
    row.append(rowLabel, storage, node("td", `${item.years.length} / 5년`), supplemental, files);
    entries.push(row);
  }
  selector.replaceChildren(...cards);
  rows.replaceChildren(...entries);
  const docs = byId("metadata-status");
  docs.textContent = `부록(Annex) ${summary.documentation.Annex ? "저장됨" : "미저장"} · 설명서(ReadMe) ${summary.documentation.ReadMe ? "저장됨" : "미저장"} · `;
  docs.append(link("문서 폴더 ↗", `${folder}/_metadata`));
  showStatistics();
}

async function loadSummary(url) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 6000);
  try {
    const response = await fetch(url, { cache: "no-store", signal: controller.signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const summary = await response.json();
    if (!Array.isArray(summary.periods) || summary.periods.length !== 6 ||
        !Number.isFinite(Date.parse(summary.generated_at)) || !summary.documentation) {
      throw new Error("Invalid dashboard summary");
    }
    renderSummary(summary);
  } finally {
    window.clearTimeout(timeout);
  }
}

byId("reset-period").addEventListener("click", () => {
  selectedPeriod = null;
  showStatistics();
  byId("statistics-title").focus();
});

Promise.allSettled([loadSummary("./assets/icio-summary.json"), loadSummary(latestSummary)])
  .then(() => {
    if (dashboard) return;
    byId("load-status").textContent = "집계를 불러오지 못했습니다. 새로고침하거나 GitHub 저장소에서 원본 상태를 확인해 주세요.";
    byId("period-rows").firstElementChild.firstElementChild.textContent = "집계 데이터를 읽을 수 없습니다.";
    byId("metadata-status").textContent = "문서 저장 여부를 확인할 수 없습니다.";
    byId("statistics-empty-title").textContent = "통계를 불러오지 못했습니다.";
    byId("statistics-empty-copy").textContent = "GitHub 저장소에서 원본을 확인할 수 있습니다.";
  });
