const STATUS_ORDER = ["new", "shortlisted", "applied", "interview", "offer", "rejected", "skipped"];
const STATUS_LABELS = {
  new: "New",
  shortlisted: "Shortlisted",
  applied: "Applied",
  interview: "Interview",
  offer: "Offer",
  rejected: "Rejected",
  skipped: "Skipped",
};
const STATUS_OPTIONS = [
  ["shortlisted", "Shortlisted"],
  ["applied", "Applied"],
  ["interview", "Interview"],
  ["offer", "Offer"],
  ["rejected", "Rejected"],
  ["skipped", "Skipped"],
  ["new", "Reset to new"],
];

const ICON = {
  briefcase: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><path d="M3 12h18"/></svg>',
  target: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/></svg>',
  gauge: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M12 14l4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/></svg>',
  bookmark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>',
  send: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4z"/></svg>',
  chat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4z"/></svg>',
  arrow: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7"/><path d="M9 7h8v8"/></svg>',
  copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
  lock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>',
  globe: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 2.5 15.3 0 18M12 3c-2.5 2.7-2.5 15.3 0 18"/></svg>',
  calendar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4M16 3v4M3 11h18"/></svg>',
  star: '<svg viewBox="0 0 24 24" fill="currentColor" stroke="none"><path d="M12 3l2.1 5.2L19.5 9l-4 3.9.9 5.5L12 15.8 7.6 18.4l.9-5.5-4-3.9 5.4-.8z"/></svg>',
  searchOff: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3-3M8 8l6 6M14 8l-6 6"/></svg>',
};

const $ = (id) => document.getElementById(id);
const ESC_MAP = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ESC_MAP[char]);

const EMPTY = `
  <div class="empty">
    ${ICON.searchOff}
    <b>No roles match these filters</b>
    <span>Widen the score range, clear the search, or reset the filters.</span>
    <button class="btn" type="button" data-reset>Reset filters</button>
  </div>`;

let quick = "all";
let toastTimer = null;

function scoreClass(score) {
  return score >= 75 ? "high" : score >= 55 ? "mid" : "low";
}

function statusKey(status) {
  const value = String(status || "new");
  return STATUS_ORDER.includes(value) ? value : "new";
}

function prettySource(source) {
  const raw = String(source || "").trim();
  if (!raw) return "Direct";
  const tail = raw.includes(":") ? raw.split(":").pop() : raw;
  return tail.replace(/[-_]/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
}

function initials(value) {
  const words = String(value || "").trim().split(/\s+/).filter(Boolean);
  if (!words.length) return "?";
  return words.slice(0, 2).map((word) => word[0]).join("").toUpperCase().slice(0, 2);
}

function hueFor(value) {
  const text = String(value || "");
  let hash = 0;
  for (let index = 0; index < text.length; index += 1) {
    hash = (hash * 31 + text.charCodeAt(index)) % 360;
  }
  return hash;
}

function shortDate(value) {
  const raw = String(value || "");
  if (!raw) return "";
  const date = new Date(raw.includes("T") ? raw : `${raw}T00:00:00`);
  if (Number.isNaN(date.getTime())) return raw;
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

function b64url(text) {
  const bytes = new TextEncoder().encode(text);
  let binary = "";
  bytes.forEach((byte) => { binary += String.fromCharCode(byte); });
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function trackIssueUrl(job, status) {
  const payload = {
    fingerprint: job.fingerprint,
    status,
    company: job.company,
    title: job.title,
    url: job.url,
    location: job.location,
    source: job.source,
    posted_date: job.posted_date,
    score: job.score,
  };
  const body = `Tracking update from the job dashboard.\n\n<!-- track:${b64url(JSON.stringify(payload))} -->\n`;
  const title = `Track ${status}: ${job.company} - ${job.title}`.slice(0, 200);
  return `https://github.com/${REPO_SLUG}/issues/new?title=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`;
}

function renderKpis() {
  const total = Number(STATS.total_jobs) || 0;
  const counts = STATS.status_counts || {};
  const pct = (value) => total ? Math.max(0, Math.min(100, Math.round((100 * (Number(value) || 0)) / total))) : 0;
  const items = [
    { label: "Roles tracked", value: total, hint: "baseline + live", icon: ICON.briefcase, tone: "blue", bar: 100, foot: "synced" },
    { label: "Strong matches", value: STATS.high_matches || 0, hint: "score 70+", icon: ICON.target, tone: "violet", bar: pct(STATS.high_matches), foot: `${pct(STATS.high_matches)}%` },
    { label: "Avg match", value: STATS.avg_score ?? 0, hint: "out of 100", icon: ICON.gauge, tone: "cyan", bar: pct(STATS.avg_score), foot: `${Math.round(Number(STATS.avg_score) || 0)}%` },
    { label: "Shortlisted", value: counts.shortlisted || 0, hint: "ready to review", icon: ICON.bookmark, tone: "amber", bar: pct(counts.shortlisted), foot: `${pct(counts.shortlisted)}%` },
    { label: "Applications", value: STATS.applied || 0, hint: "submitted", icon: ICON.send, tone: "green", bar: pct(STATS.applied), foot: `${pct(STATS.applied)}%` },
    { label: "Interviews", value: STATS.interviews || 0, hint: "incl. offers", icon: ICON.chat, tone: "rose", bar: pct(STATS.interviews), foot: `${pct(STATS.interviews)}%` },
  ];
  $("kpis").innerHTML = items.map((item) => `
    <div class="kpi tone-${item.tone}">
      <div class="kpi-head">
        <span class="kpi-icon">${item.icon}</span>
        <span class="kpi-label">${esc(item.label)}</span>
      </div>
      <div class="kpi-value">${esc(item.value)}</div>
      <div class="kpi-bar"><i style="--pct:${item.bar}"></i></div>
      <div class="kpi-foot"><span>${esc(item.hint)}</span><b>${esc(item.foot)}</b></div>
    </div>`).join("");
}

function renderPipeline() {
  const counts = STATS.status_counts || {};
  const total = Number(STATS.total_jobs) || 0;
  const pct = (value) => total ? Math.round((100 * (Number(value) || 0)) / total) : 0;
  const stages = [
    { label: "Discovered", value: total, sub: `${total} scored`, tone: "blue" },
    { label: "Shortlisted", value: counts.shortlisted || 0, sub: `${pct(counts.shortlisted)}% of pool`, tone: "violet" },
    { label: "Applied", value: STATS.applied || 0, sub: "submitted", tone: "cyan" },
    { label: "Interviews", value: STATS.interviews || 0, sub: "incl. offers", tone: "green" },
  ];
  $("stages").innerHTML = stages.map((stage) => `
    <div class="stage tone-${stage.tone}">
      <span>${esc(stage.label)}</span>
      <strong>${esc(stage.value)}</strong>
      <small>${esc(stage.sub)}</small>
    </div>`).join("");

  const active = STATUS_ORDER.filter((status) => (counts[status] || 0) > 0);
  $("mixbar").innerHTML = active.length
    ? active.map((status) => `<i class="mix-${status}" style="flex:${counts[status]}" title="${esc(STATUS_LABELS[status])}: ${counts[status]}"></i>`).join("")
    : '<i class="mix-new" style="flex:1"></i>';

  $("legend").innerHTML = STATUS_ORDER.map((status) => `
    <span class="legend-item"><i class="mix-${status}"></i>${esc(STATUS_LABELS[status])}<b>${counts[status] || 0}</b></span>`).join("");
}

function renderLinks() {
  $("links").innerHTML = LINKS.map((link, index) => `
    <a class="link" href="${esc(link.url)}" target="_blank" rel="noopener noreferrer">
      <span class="link-mark" style="--hue:${(index * 47 + 195) % 360}">${esc(initials(link.name))}</span>
      <span>${esc(link.name)}</span>
      <svg class="link-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7"/><path d="M9 7h8v8"/></svg>
    </a>`).join("");
}

function populateSources() {
  const sources = [...new Set(JOBS.map((job) => job.source).filter(Boolean))]
    .sort((left, right) => prettySource(left).localeCompare(prettySource(right)));
  $("source").innerHTML = '<option value="">All sources</option>' + sources
    .map((source) => `<option value="${esc(source)}">${esc(prettySource(source))}</option>`)
    .join("");
}

function jobCard(job) {
  const status = statusKey(job.status);
  const score = Math.max(0, Math.min(100, Number(job.score) || 0));
  const reasons = (job.reasons || []).filter(Boolean).slice(0, 3);
  const gaps = (job.missing || []).filter(Boolean);
  const company = job.company || "Company not listed";
  const command = job.fingerprint
    ? `python run.py mark --fingerprint ${job.fingerprint} applied`
    : (job.id ? `python run.py mark ${job.id} applied` : "");

  const reasonsHtml = reasons.length
    ? `<ul class="reasons">${reasons.map((reason) => `<li>${esc(reason)}</li>`).join("")}</ul>`
    : "";
  const gapsHtml = gaps.length
    ? `<div class="gaps" title="Missing: ${esc(gaps.join(", "))}">
        <span class="gap-label">Gaps</span>
        ${gaps.slice(0, 4).map((gap) => `<span class="gap-chip">${esc(gap)}</span>`).join("")}
        ${gaps.length > 4 ? `<span class="gap-more">+${gaps.length - 4}</span>` : ""}
      </div>`
    : "";

  const sourceTag = job.source
    ? `<span class="tag" title="Source: ${esc(job.source)}">${ICON.globe}${esc(prettySource(job.source))}</span>`
    : "";
  const postedTag = job.posted_date
    ? `<span class="tag" title="Posted date">${ICON.calendar}${esc(shortDate(job.posted_date))}</span>`
    : "";
  const salaryTag = job.salary ? `<span class="tag">${esc(job.salary)}</span>` : "";
  const topTag = score >= 85 ? `<span class="tag top" title="Top match in this workspace">${ICON.star} Top match</span>` : "";
  const packTag = job.has_pack
    ? `<span class="tag pack" title="Tailored pack generated and stored in the encrypted artifact">${ICON.lock} Pack ready</span>`
    : "";
  const baselineTag = job.baseline
    ? '<span class="tag" title="Committed baseline snapshot, refreshed daily">Snapshot</span>'
    : "";
  const trackedTag = job.tracked_only
    ? '<span class="tag" title="Tracking entry without a current live listing">Tracked</span>'
    : "";

  const trackControls = (REPO_SLUG && job.fingerprint)
    ? `<div class="track">
        <select class="status-select" aria-label="New status for ${esc(job.title)} at ${esc(company)}">
          <option value="">Set status...</option>
          ${STATUS_OPTIONS.map(([value, label]) => `<option value="${value}">${label}</option>`).join("")}
        </select>
        <button class="btn track-btn" type="button" data-track="${esc(job.fingerprint)}" disabled title="Choose a status first">Update on GitHub &#8599;</button>
      </div>`
    : "";

  const openButton = job.url
    ? `<a class="btn primary" href="${esc(job.url)}" target="_blank" rel="noopener noreferrer">View role ${ICON.arrow}</a>`
    : "";
  const copyButton = command
    ? `<button class="icon-btn copy-btn" type="button" data-cmd="${esc(command)}" title="Copy: ${esc(command)}" aria-label="Copy local tracking command">${ICON.copy}</button>`
    : "";

  return `
  <article class="job s-${status}">
    <div class="job-head">
      <div class="score-ring ${scoreClass(score)}" style="--score:${score}" role="img" aria-label="Match score ${score} out of 100" title="Match score ${score} out of 100"><span>${esc(score)}</span></div>
      <div class="job-main">
        <div class="job-title-line">
          <h3 title="${esc(job.title)}">${esc(job.title)}</h3>
          <span class="status status-${status}">${esc(STATUS_LABELS[status])}</span>
        </div>
        <div class="job-sub">
          <span class="avatar" style="--hue:${hueFor(company)}">${esc(initials(company))}</span>
          <b>${esc(company)}</b>
          <span class="sep">&middot;</span>
          <span>${esc(job.location || "Location not listed")}</span>
        </div>
      </div>
    </div>
    <div class="tags">${topTag}${sourceTag}${postedTag}${salaryTag}${packTag}${baselineTag}${trackedTag}</div>
    ${reasonsHtml}
    ${gapsHtml}
    <div class="job-footer">
      ${openButton}
      ${trackControls}
      ${copyButton}
    </div>
  </article>`;
}

function render() {
  const query = $("q").value.trim().toLowerCase();
  const minScore = Number($("minScore").value) || 0;
  const status = $("status").value;
  const source = $("source").value;
  const sort = $("sort").value;

  const rows = JOBS.filter((job) => {
    const score = Number(job.score) || 0;
    if (score < minScore) return false;
    if (status && job.status !== status) return false;
    if (source && job.source !== source) return false;
    if (quick === "packs" && !job.has_pack) return false;
    if (query && !`${job.title} ${job.company} ${job.location} ${job.source}`.toLowerCase().includes(query)) return false;
    return true;
  });

  if (sort === "posted") {
    rows.sort((left, right) => String(right.posted_date || "").localeCompare(String(left.posted_date || "")));
  } else if (sort === "company") {
    rows.sort((left, right) => String(left.company || "").localeCompare(String(right.company || "")));
  } else {
    rows.sort((left, right) => (Number(right.score) || 0) - (Number(left.score) || 0)
      || String(right.posted_date || "").localeCompare(String(left.posted_date || "")));
  }

  $("count").textContent = `${rows.length} of ${JOBS.length} roles`;
  $("jobs").innerHTML = rows.length ? rows.map(jobCard).join("") : EMPTY;
}

function setQuickUI(name) {
  document.querySelectorAll("[data-quick]").forEach((button) => {
    const active = button.dataset.quick === name;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });
}

function applyQuick(name) {
  quick = name;
  const minScore = $("minScore");
  if (name === "strong") {
    minScore.value = 75;
    $("minScoreVal").textContent = "75+";
    $("status").value = "";
  } else if (name === "shortlisted") {
    minScore.value = 0;
    $("minScoreVal").textContent = "0+";
    $("status").value = "shortlisted";
  } else if (name === "packs") {
    minScore.value = 0;
    $("minScoreVal").textContent = "0+";
    $("status").value = "";
  } else {
    minScore.value = 0;
    $("minScoreVal").textContent = "0+";
    $("status").value = "";
  }
  setQuickUI(name);
  render();
}

function clearQuick() {
  if (quick !== "all") {
    quick = "all";
    setQuickUI("all");
  }
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (error) {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    let copied = false;
    try { copied = document.execCommand("copy"); } catch (fallbackError) { copied = false; }
    area.remove();
    return copied;
  }
}

function toast(message, duration = 2200) {
  const element = $("toast");
  element.textContent = message;
  element.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => element.classList.remove("show"), duration);
}

function applyTheme(theme) {
  const next = theme === "light" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("ja-theme", next); } catch (error) {}
  const button = $("themeToggle");
  const isLight = next === "light";
  button.setAttribute("aria-label", isLight ? "Switch to dark theme" : "Switch to light theme");
  button.setAttribute("aria-pressed", isLight ? "true" : "false");
}

$("themeToggle").addEventListener("click", () => {
  applyTheme(document.documentElement.dataset.theme === "light" ? "dark" : "light");
});

$("quick").addEventListener("click", (event) => {
  const button = event.target.closest("[data-quick]");
  if (button) applyQuick(button.dataset.quick);
});

const queryInput = $("q");
queryInput.addEventListener("input", () => {
  $("clearQ").hidden = !queryInput.value;
  clearQuick();
  render();
});

$("clearQ").addEventListener("click", () => {
  queryInput.value = "";
  $("clearQ").hidden = true;
  clearQuick();
  render();
  queryInput.focus();
});

$("minScore").addEventListener("input", () => {
  $("minScoreVal").textContent = `${$("minScore").value}+`;
  clearQuick();
  render();
});

$("status").addEventListener("change", () => { clearQuick(); render(); });
$("source").addEventListener("change", () => { clearQuick(); render(); });
$("sort").addEventListener("change", render);

$("jobs").addEventListener("change", (event) => {
  const select = event.target.closest(".status-select");
  if (!select) return;
  const card = select.closest(".job");
  const button = card ? card.querySelector(".track-btn") : null;
  if (button) {
    button.disabled = !select.value;
    button.title = select.value ? "Opens a pre-filled GitHub issue" : "Choose a status first";
  }
});

$("jobs").addEventListener("click", async (event) => {
  const trackButton = event.target.closest("[data-track]");
  if (trackButton) {
    const card = trackButton.closest(".job");
    const select = card ? card.querySelector(".status-select") : null;
    const status = select ? select.value : "";
    if (!status) {
      if (select) select.focus();
      return;
    }
    const job = JOBS.find((item) => item.fingerprint === trackButton.dataset.track);
    if (job) window.open(trackIssueUrl(job, status), "_blank", "noopener");
    return;
  }

  const copyButton = event.target.closest("[data-cmd]");
  if (copyButton) {
    const command = copyButton.dataset.cmd;
    const copied = await copyText(command);
    toast(copied ? "Local tracking command copied." : `Copy failed. Command:\n${command}`, copied ? 2200 : 6000);
    return;
  }

  const resetButton = event.target.closest("[data-reset]");
  if (resetButton) {
    queryInput.value = "";
    $("clearQ").hidden = true;
    $("minScore").value = 0;
    $("minScoreVal").textContent = "0+";
    $("status").value = "";
    $("source").value = "";
    $("sort").value = "score";
    quick = "all";
    setQuickUI("all");
    render();
    queryInput.focus();
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey) return;
  const tag = (document.activeElement && document.activeElement.tagName) || "";
  if (/^(INPUT|SELECT|TEXTAREA)$/.test(tag)) return;
  event.preventDefault();
  queryInput.focus();
});

populateSources();
renderKpis();
renderPipeline();
renderLinks();
setQuickUI("all");
applyTheme(document.documentElement.dataset.theme === "light" ? "light" : "dark");
render();
