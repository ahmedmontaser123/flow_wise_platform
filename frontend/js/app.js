import { api, ApiError } from "./api.js";
import { auth } from "./auth.js";
import { API_BASE_URL, PAGE_SIZE } from "./config.js";
import {
  buildPostingPayload,
  handlePostingEditorClick,
  renderPostingForm,
} from "./posting-form.js";
import { initSkillsAutocomplete } from "./skills-autocomplete.js";

const app = document.querySelector("#app");
const toastRegion = document.querySelector("#toast-region");
const state = {
  user: null,
  route: "overview",
  jobs: { offset: 0, status: "", jobTitleId: "", mine: false },
  titles: { offset: 0, search: "" },
  team: { offset: 0, status: "", search: "" },
  applicants: {
    jobId: "",
    offset: 0,
    status: "",
    minScore: "",
    maxScore: "",
    recommendation: "",
    experienceLevel: "",
    skills: [],
    educationDegree: "",
    educationField: "",
    sort: "ats_desc",
    explicitIds: new Set(),
    excludedIds: new Set(),
    allMatching: false,
    filterSignature: "",
  },
};
let modalGeneration = 0;
const cache = new Map();
const APPLICATION_STATUSES = [
  "not_received", "received", "screened", "shortlisted",
  "interview", "offer", "hired", "rejected",
];

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function safeExternalUrl(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch {
    return null;
  }
}

function applicationUrl(jobId) {
  const id = String(jobId ?? "");
  if (!/^\d+$/.test(id)) {
    throw new Error("This posting does not have a valid job ID.");
  }

  return new URL(`/apply.html?job_id=${id}`, window.location.origin).href;
}

async function copyApplicationLink(jobId) {
  const link = applicationUrl(jobId);
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(link);
      showToast("Application link copied.");
      return;
    } catch {
      // Fall back for browsers that deny clipboard access.
    }
  }

  const input = document.createElement("textarea");
  input.value = link;
  input.setAttribute("readonly", "");
  input.style.position = "fixed";
  input.style.left = "-9999px";
  document.body.append(input);
  let copied = false;
  try {
    input.select();
    copied = document.execCommand("copy");
  } finally {
    input.remove();
  }
  if (!copied) throw new Error(`Could not copy the link. Copy it manually: ${link}`);
  showToast("Application link copied.");
}

function dateLabel(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(date);
}

function humanize(value) {
  return String(value ?? "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function statusBadge(value) {
  const status = String(value ?? "").toLowerCase();
  return `<span class="badge badge-${escapeHtml(status)}">${escapeHtml(humanize(status) || "Unknown")}</span>`;
}

function finalScoreColorClass(score) {
  if (
    score === null
    || score === undefined
    || score === ""
    || typeof score === "boolean"
  ) return "score-unavailable";
  const value = Number(score);
  if (!Number.isFinite(value)) return "score-unavailable";
  if (value < 50) return "score-red";
  if (value <= 70) return "score-yellow";
  if (value <= 85) return "score-light-green";
  return "score-dark-green";
}

function inactiveApplicantFilter(value) {
  const normalized = String(value ?? "").trim();
  return !normalized || normalized.toLowerCase() === "all" ? "" : normalized;
}

function applicantFilterSignature(jobId) {
  const applicant = state.applicants;
  return JSON.stringify({
    jobId: String(jobId),
    status: inactiveApplicantFilter(applicant.status),
    minScore: inactiveApplicantFilter(applicant.minScore),
    maxScore: inactiveApplicantFilter(applicant.maxScore),
    recommendation: inactiveApplicantFilter(applicant.recommendation),
    experienceLevel: inactiveApplicantFilter(applicant.experienceLevel),
    skills: applicant.skills
      .map(inactiveApplicantFilter)
      .filter(Boolean)
      .sort(),
    educationDegree: inactiveApplicantFilter(applicant.educationDegree),
    educationField: inactiveApplicantFilter(applicant.educationField),
  });
}

function clearApplicantSelection() {
  state.applicants.explicitIds.clear();
  state.applicants.excludedIds.clear();
  state.applicants.allMatching = false;
  state.applicants.filterSignature = "";
}

function resetApplicantFilters(jobId = state.applicants.jobId) {
  clearApplicantSelection();
  state.applicants.jobId = jobId;
  state.applicants.status = "";
  state.applicants.minScore = "";
  state.applicants.maxScore = "";
  state.applicants.recommendation = "";
  state.applicants.experienceLevel = "";
  state.applicants.skills = [];
  state.applicants.educationDegree = "";
  state.applicants.educationField = "";
  state.applicants.offset = 0;
}

function applicantIsSelected(applicationId, matchingTotal) {
  const applicant = state.applicants;
  if (applicant.allMatching) {
    return !applicant.excludedIds.has(Number(applicationId));
  }
  return applicant.explicitIds.has(Number(applicationId));
}

function selectedApplicantCount(matchingTotal) {
  const applicant = state.applicants;
  if (applicant.allMatching) {
    return Math.max(0, matchingTotal - applicant.excludedIds.size);
  }
  return applicant.explicitIds.size;
}

function showToast(message, type = "success") {
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  toastRegion.append(toast);
  window.setTimeout(() => toast.remove(), 4800);
}

function errorText(error) {
  if (error instanceof ApiError) {
    const prefix = error.status === 403 ? "Access denied: " : "";
    return `${prefix}${error.message}`;
  }
  return error instanceof Error ? error.message : "Something went wrong.";
}

function showPageError(error) {
  return `<section class="panel error-panel">
    <div class="error-mark">!</div>
    <div><h2>Could not load this page</h2><p>${escapeHtml(errorText(error))}</p>
    <button class="button button-secondary" data-action="reload-page">Try again</button></div>
  </section>`;
}

function queryString(values) {
  const params = new URLSearchParams();
  const append = (key, value) => {
    if (value !== "" && value !== null && value !== undefined && value !== false) {
      params.append(key, String(value));
    }
  };
  Object.entries(values).forEach(([key, value]) => {
    if (Array.isArray(value)) {
      value.forEach((item) => append(key, item));
    } else {
      append(key, value);
    }
  });
  const query = params.toString();
  return query ? `?${query}` : "";
}

async function loadAllPages(path, filters = {}) {
  const items = [];
  let offset = 0;
  const limit = 100;
  let total = Infinity;
  while (offset < total) {
    const response = await api.get(`${path}${queryString({ ...filters, limit, offset })}`);
    if (!response || !Array.isArray(response.items)) {
      throw new Error("The API returned an unexpected paginated response.");
    }
    items.push(...response.items);
    total = Number(response.total) || 0;
    if (response.items.length === 0) break;
    offset += response.items.length;
  }
  return items;
}

async function cached(key, loader, ttl = 30000) {
  const previous = cache.get(key);
  if (previous && Date.now() - previous.time < ttl) return previous.value;
  const value = await loader();
  cache.set(key, { time: Date.now(), value });
  return value;
}

function clearCache() {
  cache.clear();
}

function pageControls(page, kind, query = {}) {
  const total = Number(page.total) || 0;
  const limit = Number(page.limit) || PAGE_SIZE;
  const offset = Number(page.offset) || 0;
  const current = total === 0 ? 0 : Math.floor(offset / limit) + 1;
  const pages = Math.ceil(total / limit);
  return `<div class="pagination">
    <span>${total ? `${offset + 1}–${Math.min(offset + limit, total)} of ${total}` : "0 results"}</span>
    <div class="pagination-actions">
      <button class="button button-small button-secondary" data-action="page" data-kind="${kind}" data-offset="${Math.max(0, offset - limit)}" ${offset <= 0 ? "disabled" : ""}>Previous</button>
      <span class="page-count">${pages ? `${current} / ${pages}` : "0 / 0"}</span>
      <button class="button button-small button-secondary" data-action="page" data-kind="${kind}" data-offset="${offset + limit}" ${offset + limit >= total ? "disabled" : ""}>Next</button>
    </div>
  </div>`;
}

function pageNav() {
  const admin = state.user?.role === "admin";
  const links = [
    { key: "overview", label: "Overview", icon: "◫" },
    { key: "jobs", label: "Job postings", icon: "▤" },
    { key: "titles", label: "Job titles", icon: "⌘" },
    { key: "applicants", label: "Applicants", icon: "◎" },
    ...(admin ? [
      { key: "team", label: "Team management", icon: "♧" },
      { key: "company", label: "Company profile", icon: "⌂" },
    ] : []),
    { key: "settings", label: "Account settings", icon: "⚙" },
  ];
  return links.map(({ key, label, icon }) => `
    <button class="nav-link ${state.route === key ? "active" : ""}" data-nav="${key}">
      <span class="nav-icon" aria-hidden="true">${icon}</span><span>${label}</span>
    </button>`).join("");
}

function renderShell(title, content) {
  closeModal();
  app.innerHTML = `<div class="app-shell">
    <aside class="sidebar" id="sidebar">
      <a class="brand" href="#/overview" aria-label="FlowWise home">
        <span class="brand-mark">F</span><span>flowwise<span class="brand-sub">HR workspace</span></span>
      </a>
      <div class="workspace-label">WORKSPACE</div>
      <nav class="side-nav" aria-label="Main navigation">${pageNav()}</nav>
      <div class="sidebar-bottom">
        <div class="sidebar-help"><span class="help-icon">?</span><div><strong>Need a hand?</strong><small>Explore the API docs</small></div>
          <a href="${escapeHtml(API_BASE_URL)}/docs" target="_blank" rel="noreferrer" aria-label="Open API documentation">↗</a></div>
        <div class="profile-mini">
          <span class="avatar">${escapeHtml((state.user?.full_name || "H").trim().charAt(0).toUpperCase())}</span>
          <span class="profile-copy"><strong>${escapeHtml(state.user?.full_name)}</strong><small>${escapeHtml(humanize(state.user?.role))}</small></span>
          <button class="icon-button" data-action="logout" title="Sign out" aria-label="Sign out">↪</button>
        </div>
      </div>
    </aside>
    <div class="main-column">
      <header class="topbar">
        <button class="icon-button menu-button" data-action="toggle-menu" aria-label="Toggle menu">☰</button>
        <div class="breadcrumb"><span>Workspace</span><span class="crumb-separator">/</span><strong>${escapeHtml(title)}</strong></div>
        <div class="topbar-right">
          <span class="role-pill">${escapeHtml(humanize(state.user?.role))}</span>
          <span class="topbar-date">${new Intl.DateTimeFormat(undefined, { dateStyle: "full" }).format(new Date())}</span>
        </div>
      </header>
      <main class="page-content" id="page-content">${content}</main>
    </div>
    <dialog id="modal" class="modal"></dialog>
  </div>`;
  document.querySelector("#modal")?.addEventListener("cancel", () => {
    modalGeneration += 1;
  });
}

function loadingSkeleton() {
  return `<div class="skeleton-page" aria-label="Loading page">
    <div class="skeleton-heading"><span class="skeleton skeleton-line"></span><span class="skeleton skeleton-line short"></span></div>
    <div class="skeleton-grid">${Array.from({ length: 4 }, () => `<div class="skeleton-card"><span class="skeleton skeleton-line short"></span></div>`).join("")}</div>
    <div class="dashboard-grid"><div class="skeleton-panel"></div><div class="skeleton-panel"></div></div>
  </div>`;
}

function pageHeading(eyebrow, title, description, actions = "") {
  return `<div class="page-heading">
    <div><div class="eyebrow">${escapeHtml(eyebrow)}</div><h1>${escapeHtml(title)}</h1><p>${escapeHtml(description)}</p></div>
    <div class="heading-actions">${actions}</div>
  </div>`;
}

function openModal(
  title,
  content,
  wide = false,
  modalClass = "",
  requestGeneration = null,
) {
  if (requestGeneration !== null) {
    if (requestGeneration !== modalGeneration) return;
  } else {
    modalGeneration += 1;
  }

  const [modal, ...duplicates] = document.querySelectorAll("dialog#modal");
  if (!modal) return;
  duplicates.forEach((duplicate) => {
    if (duplicate.open) duplicate.close();
    duplicate.remove();
  });
  if (modal.open) modal.close();
  modal.className = `modal ${wide ? "modal-wide" : ""} ${modalClass}`.trim();
  modal.innerHTML = `<div class="modal-header"><div><span class="eyebrow">FLOWWISE HR</span><h2>${escapeHtml(title)}</h2></div>
    <button class="icon-button" data-action="close-modal" aria-label="Close dialog">×</button></div>
    <div class="modal-body">${content}</div>`;
  modal.showModal();
}

function closeModal() {
  modalGeneration += 1;
  document.querySelectorAll("dialog#modal").forEach((modal, index) => {
    if (modal.open) modal.close();
    if (index > 0) modal.remove();
  });
}

function addPostingSkill(input, kind, value = input.value) {
  const name = String(value ?? "").trim();
  const container = document.querySelector(`#${kind}-skills`);
  if (!name || !container) return false;

  const normalizedName = name.toLocaleLowerCase();
  const isDuplicate = Array.from(container.querySelectorAll(".skill-chip"))
    .some((chip) => (chip.dataset.skillName || "").trim().toLocaleLowerCase() === normalizedName);
  if (isDuplicate) return false;

  container.insertAdjacentHTML(
    "beforeend",
    `<span class="skill-chip ${kind}-skill-chip" data-skill-name="${escapeHtml(name)}"><span>${escapeHtml(name)}</span><button type="button" data-action="remove-${kind}-skill" aria-label="Remove ${escapeHtml(name)}">×</button></span>`,
  );
  input.value = "";
  return true;
}

function optionList(values, selected = "", labeler = (value) => value, includeBlank = true) {
  const blank = includeBlank ? `<option value="">Select…</option>` : "";
  return blank + values.map((value) => `<option value="${escapeHtml(value)}" ${String(value) === String(selected) ? "selected" : ""}>${escapeHtml(labeler(value))}</option>`).join("");
}

function authPage(mode) {
  const registering = mode === "register";
  app.innerHTML = `<main class="auth-layout">
    <section class="auth-art">
      <a class="brand brand-light" href="#/login"><span class="brand-mark">F</span><span>flowwise<span class="brand-sub">HR workspace</span></span></a>
      <div class="auth-art-content"><span class="art-tag">RECRUITMENT, IN FOCUS</span>
        <h1>Build teams<br>that move you<br><em>forward.</em></h1>
        <p>One calm, considered workspace for every step of your hiring journey.</p>
        <div class="art-orbit orbit-one"></div><div class="art-orbit orbit-two"></div>
        <div class="art-stat"><span class="stat-dot"></span><span>Everything hiring, in one place</span><span class="stat-arrow">↗</span></div>
      </div>
      <div class="auth-footer">FLOWWISE · HR MANAGEMENT</div>
    </section>
    <section class="auth-panel">
      <div class="auth-form-wrap">
        <div class="auth-mobile-brand"><span class="brand-mark">F</span> flowwise</div>
        <div class="eyebrow">${registering ? "GET STARTED" : "WELCOME BACK"}</div>
        <h2>${registering ? "Create your workspace" : "Sign in to FlowWise"}</h2>
        <p class="auth-intro">${registering ? "Register your company and HR admin account." : "Enter your details to access your HR workspace."}</p>
        <form id="auth-form" data-form="${registering ? "register" : "login"}" novalidate>
          ${registering ? `<div class="form-section-label">COMPANY DETAILS</div>
            <label class="field"><span>Company name <b>*</b></span><input name="company_name" required minlength="2" maxlength="150" autocomplete="organization" placeholder="Acme Inc."></label>
            <div class="field-row">
              <label class="field"><span>Company email</span><input name="company_email" type="email" autocomplete="email" placeholder="hello@company.com"></label>
              <label class="field"><span>Phone</span><input name="company_phone" maxlength="20" placeholder="+1 555 000 0000"></label>
            </div>
            <label class="field"><span>Address</span><input name="company_address" maxlength="255" autocomplete="street-address" placeholder="Company address"></label>
            <label class="field"><span>Description</span><textarea name="company_description" rows="2" placeholder="What does your company do?"></textarea></label>
            <div class="form-section-label">ADMIN ACCOUNT</div>
            <label class="field"><span>Full name <b>*</b></span><input name="full_name" required minlength="3" maxlength="100" autocomplete="name" placeholder="Your name"></label>` : ""}
          <label class="field"><span>Email address <b>*</b></span><input name="email" type="email" required autocomplete="email" placeholder="you@company.com"></label>
          <label class="field"><span>Password <b>*</b></span><input name="password" type="password" required minlength="8" maxlength="72" autocomplete="${registering ? "new-password" : "current-password"}" placeholder="${registering ? "At least 8 characters, including a number" : "Enter your password"}"></label>
          ${registering ? `<p class="field-hint">Use 8–72 characters, including at least one letter and one number. Do not start or end with a space.</p>` : ""}
          <button class="button button-primary button-full" type="submit">${registering ? "Create company account" : "Sign in"} <span>→</span></button>
        </form>
        <p class="auth-switch">${registering ? "Already registered?" : "New to FlowWise?"}
          <a href="#/${registering ? "login" : "register"}">${registering ? "Sign in" : "Register your company"}</a>
        </p>
        <p class="auth-privacy">Your account is secured using your FlowWise API session.</p>
      </div>
    </section>
  </main>`;
}

async function render() {
  const hashRoute = location.hash.replace(/^#\/?/, "");
  const requestedRoute = hashRoute.split("?")[0] || "overview";
  if (!auth.isAuthenticated()) {
    state.user = null;
    authPage(requestedRoute === "register" ? "register" : "login");
    return;
  }

  if (!state.user) {
    app.innerHTML = `<main class="loading-screen"><span class="spinner"></span><p>Verifying your session…</p></main>`;
    try {
      state.user = await api.get("/api/v1/hr/auth/me");
    } catch (error) {
      auth.clear();
      authPage("login");
      if (!(error instanceof ApiError) || error.status !== 401) showToast(errorText(error), "error");
      return;
    }
  }

  const validRoutes = ["overview", "jobs", "titles", "applicants", "settings"];
  if (state.user.role === "admin") validRoutes.push("team", "company");
  state.route = validRoutes.includes(requestedRoute) ? requestedRoute : "overview";
  if (state.route !== requestedRoute) {
    location.hash = `/${state.route}`;
    return;
  }

  const titles = {
    overview: "Overview",
    jobs: "Job postings",
    titles: "Job titles",
    applicants: "Applicants",
    team: "Team management",
    company: "Company profile",
    settings: "Account settings",
  };
  renderShell(titles[state.route], loadingSkeleton());
  try {
    let content;
    switch (state.route) {
      case "overview": content = await renderDashboard(); break;
      case "jobs": content = await renderJobs(); break;
      case "titles": content = await renderTitles(); break;
      case "applicants": content = await renderApplicants(); break;
      case "team": content = await renderTeam(); break;
      case "company": content = await renderCompany(); break;
      case "settings": content = renderSettings(); break;
      default: content = "";
    }
    const main = document.querySelector("#page-content");
    if (main) main.innerHTML = content;
  } catch (error) {
    const main = document.querySelector("#page-content");
    if (main) main.innerHTML = showPageError(error);
  }
}

async function dashboardData(force = false) {
  if (force) clearCache();
  const admin = state.user.role === "admin";
  const postingsPath = admin ? "/api/v1/hr/admin/postings" : "/api/v1/hr/postings";
  const postings = await cached(`dashboard-postings-${state.user.company_id}`, () => loadAllPages(postingsPath));
  const applicantsByJob = new Map();
  let cursor = 0;
  const workers = Array.from({ length: Math.min(4, postings.length) }, async () => {
    while (cursor < postings.length) {
      const index = cursor++;
      const job = postings[index];
      const path = admin
        ? `/api/v1/hr/admin/postings/${job.id}/applicants`
        : `/api/v1/hr/postings/${job.id}/applicants`;
      const rows = await cached(
        `dashboard-applicants-${job.id}`,
        () => loadAllPages(path),
        30000,
      );
      applicantsByJob.set(job.id, rows);
    }
  });
  await Promise.all(workers);
  return { postings, applicantsByJob };
}

async function renderDashboard(force = false) {
  const { postings, applicantsByJob } = await dashboardData(force);
  const jobCounts = { drafted: 0, published: 0, closed: 0 };
  const appCounts = Object.fromEntries(APPLICATION_STATUSES.map((status) => [status, 0]));
  const applicants = [];
  let totalApplicantsFromPostings = 0;
  postings.forEach((job) => {
    if (Object.hasOwn(jobCounts, job.status)) jobCounts[job.status] += 1;
    totalApplicantsFromPostings += Number(job.applicants_count) || 0;
    (applicantsByJob.get(job.id) || []).forEach((item) => {
      if (Object.hasOwn(appCounts, item.status)) appCounts[item.status] += 1;
      applicants.push(item);
    });
  });
  const statusTotal = Object.values(appCounts).reduce((sum, count) => sum + count, 0);
  const recentJobs = [...postings].sort((a, b) => new Date(b.created_at) - new Date(a.created_at)).slice(0, 5);
  const recentApplicants = [...applicants].sort((a, b) => new Date(b.applied_at) - new Date(a.applied_at)).slice(0, 5);
  const jobBar = (label, key, color) => `<div class="chart-row"><div class="chart-label"><span>${escapeHtml(label)}</span><strong>${jobCounts[key]}</strong></div><div class="chart-track"><span class="${color}" style="width:${postings.length ? Math.max(2, jobCounts[key] / postings.length * 100) : 0}%"></span></div></div>`;
  const appBar = APPLICATION_STATUSES.map((status) => {
    const percentage = statusTotal ? appCounts[status] / statusTotal * 100 : 0;
    return `<div class="chart-row"><div class="chart-label"><span>${escapeHtml(humanize(status))}</span><strong>${appCounts[status]}</strong></div><div class="chart-track"><span class="bar-app" style="width:${percentage ? Math.max(2, percentage) : 0}%"></span></div></div>`;
  }).join("");
  return `${pageHeading("RECRUITMENT AT A GLANCE", "Good to see you, " + (state.user.full_name.split(" ")[0] || "there"), "Here’s what’s happening across your hiring pipeline today.",
    `<button class="button button-secondary" data-action="refresh-dashboard"><span class="refresh-icon">↻</span> Refresh data</button>`)}
    <section class="kpi-grid">
      <article class="kpi-card"><div class="kpi-top"><span>Total postings</span><span class="kpi-icon icon-blue">▤</span></div><strong class="kpi-value">${postings.length}</strong><small>Across all statuses</small></article>
      <article class="kpi-card"><div class="kpi-top"><span>Published</span><span class="kpi-icon icon-green">↗</span></div><strong class="kpi-value">${jobCounts.published}</strong><small>Currently accepting applicants</small></article>
      <article class="kpi-card"><div class="kpi-top"><span>Draft postings</span><span class="kpi-icon icon-purple">✎</span></div><strong class="kpi-value">${jobCounts.drafted}</strong><small>Not published yet</small></article>
      <article class="kpi-card"><div class="kpi-top"><span>Total applicants</span><span class="kpi-icon icon-amber">◎</span></div><strong class="kpi-value">${totalApplicantsFromPostings}</strong><small>${statusTotal} application records loaded</small></article>
    </section>
    ${statusTotal !== totalApplicantsFromPostings ? `<div class="notice notice-info">Applicant status breakdown reflects ${statusTotal} applicant records returned by the API; posting counts report ${totalApplicantsFromPostings} total.</div>` : ""}
    <section class="dashboard-grid">
      <article class="panel chart-panel"><div class="panel-heading"><div><h2>Postings by status</h2><p>All company postings, across every API page</p></div><a href="#/jobs">View postings <span>→</span></a></div>
        <div class="chart-list">${jobBar("Published", "published", "bar-green")}${jobBar("Drafted", "drafted", "bar-purple")}${jobBar("Closed", "closed", "bar-gray")}</div>
      </article>
      <article class="panel chart-panel"><div class="panel-heading"><div><h2>Applicant pipeline</h2><p>Applications grouped by current status</p></div><a href="#/applicants">Review applicants <span>→</span></a></div>
        <div class="chart-list app-chart-list">${appBar}</div>
      </article>
    </section>
    <section class="dashboard-grid lower-grid">
      <article class="panel"><div class="panel-heading"><div><h2>Recent postings</h2><p>Latest openings created</p></div><a href="#/jobs">All postings <span>→</span></a></div>
        ${recentJobs.length ? `<div class="compact-list">${recentJobs.map((job) => `<button class="compact-row" data-action="view-job" data-id="${job.id}">
          <span class="list-avatar avatar-blue">▤</span><span class="compact-copy"><strong>${escapeHtml(job.title)}</strong><small>${escapeHtml(job.location || "Location not specified")} · ${dateLabel(job.created_at)}</small></span>${statusBadge(job.status)}<span class="row-arrow">›</span></button>`).join("")}</div>` : `<div class="empty-state compact-empty"><span class="empty-icon">▤</span><h3>No postings yet</h3><p>Create a job posting to get started.</p><button class="button button-primary button-small" data-action="create-posting">Create posting</button></div>`}
      </article>
      <article class="panel"><div class="panel-heading"><div><h2>Recent applicants</h2><p>Latest applications received</p></div><a href="#/applicants">All applicants <span>→</span></a></div>
        ${recentApplicants.length ? `<div class="compact-list">${recentApplicants.map((item) => `<button class="compact-row" data-action="view-applicant" data-id="${item.application_id}">
          <span class="list-avatar avatar-purple">${escapeHtml((item.candidate.full_name || "?").charAt(0).toUpperCase())}</span><span class="compact-copy"><strong>${escapeHtml(item.candidate.full_name)}</strong><small>${escapeHtml(item.candidate.email)} · ${dateLabel(item.applied_at)}</small></span>${statusBadge(item.status)}<span class="row-arrow">›</span></button>`).join("")}</div>` : `<div class="empty-state compact-empty"><span class="empty-icon">◎</span><h3>No applicants yet</h3><p>Applicant activity will appear here when applications arrive.</p></div>`}
      </article>
    </section>
    <div class="dashboard-footnote">Statistics are calculated from the live HR posting and applicant endpoints. No analytics endpoint or sample data is used.</div>`;
}

async function fetchPage(path, filters, offset) {
  return api.get(`${path}${queryString({ ...filters, limit: PAGE_SIZE, offset })}`);
}

function tableEmpty(columns, title, description, action = "") {
  return `<tr><td colspan="${columns}"><div class="empty-state table-empty"><span class="empty-icon">⌕</span><h3>${escapeHtml(title)}</h3><p>${escapeHtml(description)}</p>${action}</div></td></tr>`;
}

async function renderJobs() {
  const admin = state.user.role === "admin";
  const listPath = admin ? "/api/v1/hr/admin/postings" : "/api/v1/hr/postings";
  const jobFilters = {
    status: state.jobs.status,
    job_title_id: state.jobs.jobTitleId,
    ...(admin
      ? (state.jobs.mine ? { created_by: state.user.id } : {})
      : { mine: state.jobs.mine }),
  };
  const [page, titles] = await Promise.all([
    fetchPage(listPath, jobFilters, state.jobs.offset),
    cached(`job-title-options-${state.user.company_id}`, () => loadAllPages("/api/v1/hr/job-titles")),
  ]);
  const titleNames = new Map(titles.map((title) => [title.id, title.name]));
  const actions = `<button class="button button-primary" data-action="create-posting"><span>＋</span> New posting</button>`;
  const rows = page.items.length ? page.items.map((job) => `<tr>
    <td><div class="table-primary">${escapeHtml(job.title)}</div><div class="table-secondary">#${job.id} · ${escapeHtml(titleNames.get(job.job_title_id) || "No linked title")}</div></td>
    <td>${escapeHtml(job.location || "—")}</td><td>${escapeHtml(job.employment_type || "—")}</td>
    <td>${statusBadge(job.status)}</td><td><span class="count-pill">${Number(job.applicants_count) || 0}</span></td>
    <td>${dateLabel(job.updated_at)}</td><td><div class="table-actions">
      <button class="button button-small button-secondary" data-action="view-job" data-id="${job.id}">Details</button>
      <button class="button button-small button-danger" data-action="delete-posting" data-id="${job.id}" data-title="${escapeHtml(job.title)}">Delete</button>
      ${job.status === "published" ? `<button class="button button-small button-secondary" data-action="copy-application-link" data-id="${job.id}">Copy application link</button>` : ""}
      ${job.status !== "closed" ? `<button class="icon-button" data-action="edit-posting" data-id="${job.id}" title="Edit posting" aria-label="Edit posting">✎</button>` : ""}
      <button class="icon-button" data-action="view-job-applicants" data-id="${job.id}" title="View applicants" aria-label="View applicants">◎</button>
    </div></td></tr>`).join("") : tableEmpty(7, "No postings found", "Try changing the filters or create a new job posting.", `<button class="button button-primary button-small" data-action="create-posting">Create a posting</button>`);
  return `${pageHeading("HIRING", "Job postings", "Create, publish, and manage your company's job openings.", actions)}
    <section class="panel table-panel">
      <div class="filter-bar">
        <select id="job-status-filter" class="select-control" aria-label="Filter by status"><option value="">All statuses</option>${optionList(["drafted", "published", "closed"], state.jobs.status, humanize, false)}</select>
        <select id="job-title-id-filter" class="select-control" aria-label="Filter by job title"><option value="">All job titles</option>${titles.map((title) => `<option value="${title.id}" ${String(title.id) === String(state.jobs.jobTitleId) ? "selected" : ""}>${escapeHtml(title.name)}</option>`).join("")}</select>
        <label class="check-filter"><input id="job-mine-filter" type="checkbox" ${state.jobs.mine ? "checked" : ""}> My postings</label>
        <button class="button button-secondary button-small" data-action="filter-jobs">Apply filters</button>
      </div>
      <div class="table-scroll"><table><thead><tr><th>POSTING</th><th>LOCATION</th><th>TYPE</th><th>STATUS</th><th>APPLICANTS</th><th>UPDATED</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>
      ${pageControls(page, "jobs")}
    </section>
  `;
}

async function renderTitles() {
  const page = await fetchPage("/api/v1/hr/job-titles", { search: state.titles.search }, state.titles.offset);
  const rows = page.items.length ? page.items.map((title) => `<tr>
    <td><div class="table-primary">${escapeHtml(title.name)}</div><div class="table-secondary">${escapeHtml(title.description || "No description")}</div></td>
    <td>${escapeHtml(title.department || "—")}</td><td>${dateLabel(title.updated_at)}</td>
    <td><div class="table-actions"><button class="icon-button" data-action="edit-title" data-id="${title.id}" title="Edit title" aria-label="Edit title">✎</button>
      <button class="icon-button danger-icon" data-action="delete-title" data-id="${title.id}" title="Delete title" aria-label="Delete title">⌫</button></div></td>
    </tr>`).join("") : tableEmpty(4, "No job titles yet", "Create job titles so postings can be organized consistently.", `<button class="button button-primary button-small" data-action="create-title">Add a job title</button>`);
  return `${pageHeading("HIRING SETUP", "Job titles", "Maintain the title catalog used by your job postings.",
    `<button class="button button-primary" data-action="create-title"><span>＋</span> Add job title</button>`)}
    <section class="panel table-panel">
      <div class="filter-bar">
        <label class="search-field"><span>⌕</span><input id="title-search" type="search" value="${escapeHtml(state.titles.search)}" placeholder="Search titles or departments"></label>
        <button class="button button-secondary button-small" data-action="filter-titles">Search</button>
      </div>
      <div class="table-scroll"><table><thead><tr><th>JOB TITLE</th><th>DEPARTMENT</th><th>UPDATED</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>
      ${pageControls(page, "titles")}
    </section>
    <p class="page-note">Titles used by a posting cannot be deleted. The API will return the exact reason if deletion is blocked.</p>`;
}

async function renderTeam() {
  const page = await fetchPage("/api/v1/hr/admin/members", {
    status: state.team.status,
    search: state.team.search,
  }, state.team.offset);
  const rows = page.items.length ? page.items.map((member) => `<tr>
    <td><div class="person-cell"><span class="avatar avatar-purple">${escapeHtml((member.full_name || "?").charAt(0).toUpperCase())}</span><span><strong>${escapeHtml(member.full_name)}</strong><small>${escapeHtml(member.email)}</small></span></div></td>
    <td>${statusBadge(member.status)}</td><td>${dateLabel(member.created_at)}</td>
    <td><div class="table-actions">
      ${member.status !== "active" ? `<button class="icon-button" data-action="edit-member" data-id="${member.id}" title="Edit member" aria-label="Edit member">✎</button>` : `<button class="icon-button" data-action="edit-member" data-id="${member.id}" title="Edit member" aria-label="Edit member">✎</button>`}
      ${member.status !== "active" ? `<button class="button button-small button-primary" data-action="active-member" data-id="${member.id}">Activate</button>`: ""}
      ${member.status === "active" ? `<button class="button button-small button-secondary" data-action="disable-member" data-id="${member.id}">Disable</button>` : ""}
      <button class="icon-button danger-icon" data-action="delete-member" data-id="${member.id}" title="Delete member" aria-label="Delete member">⌫</button>
    </div></td></tr>`).join("") : tableEmpty(4, "No team members found", "Add an HR member or adjust your search filters.", `<button class="button button-primary button-small" data-action="create-member">Invite a member</button>`);
  return `${pageHeading("PEOPLE", "Team management", "Invite and manage the HR members in your company.",
    `<button class="button button-primary" data-action="create-member"><span>＋</span> Add member</button>`)}
    <section class="panel table-panel">
      <div class="filter-bar">
        <label class="search-field"><span>⌕</span><input id="member-search" type="search" value="${escapeHtml(state.team.search)}" placeholder="Search by name or email"></label>
        <select id="member-status-filter" class="select-control" aria-label="Filter members by status"><option value="">All statuses</option>${optionList(["pending", "active", "declined", "disabled"], state.team.status, humanize, false)}</select>
        <button class="button button-secondary button-small" data-action="filter-team">Apply filters</button>
      </div>
      <div class="table-scroll"><table><thead><tr><th>MEMBER</th><th>STATUS</th><th>JOINED</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>
      ${pageControls(page, "team")}
    </section>
    <p class="page-note">Pending members cannot sign in until approved. Disable accounts that own postings; deleting those accounts would also delete their postings.</p>`;
}

async function renderCompany() {
  const company = await api.get("/api/v1/hr/admin/company");
  return `${pageHeading("COMPANY SETTINGS", "Company profile", "Keep your company information up to date.")}
    <section class="panel form-panel">
      <div class="panel-heading"><div><h2>Company information</h2><p>These details are associated with your FlowWise workspace.</p></div><span class="company-id">COMPANY #${company.id}</span></div>
      <form data-form="company" class="form-grid">
        <label class="field field-span"><span>Company name <b>*</b></span><input name="company_name" required minlength="2" maxlength="150" value="${escapeHtml(company.company_name)}"></label>
        <label class="field field-span"><span>Description</span><textarea name="description" rows="4">${escapeHtml(company.description || "")}</textarea></label>
        <label class="field"><span>Email</span><input name="email" type="email" value="${escapeHtml(company.email || "")}"></label>
        <label class="field"><span>Phone</span><input name="phone" maxlength="20" value="${escapeHtml(company.phone || "")}"></label>
        <label class="field field-span"><span>Address</span><input name="address" maxlength="255" value="${escapeHtml(company.address || "")}"></label>
        <div class="form-actions field-span"><button class="button button-primary" type="submit">Save changes</button></div>
      </form>
    </section>`;
}

function renderSettings() {
  return `${pageHeading("YOUR ACCOUNT", "Account settings", "Update your password and review your current account details.")}
    <div class="settings-grid">
      <section class="panel form-panel">
        <div class="panel-heading"><div><h2>Profile</h2><p>Your current authenticated identity.</p></div><span class="avatar avatar-blue">${escapeHtml((state.user.full_name || "?").charAt(0).toUpperCase())}</span></div>
        <dl class="profile-details"><div><dt>Full name</dt><dd>${escapeHtml(state.user.full_name)}</dd></div><div><dt>Email</dt><dd>${escapeHtml(state.user.email)}</dd></div><div><dt>Role</dt><dd>${statusBadge(state.user.role)}</dd></div><div><dt>Account ID</dt><dd>#${state.user.id}</dd></div></dl>
      </section>
      <section class="panel form-panel">
        <div class="panel-heading"><div><h2>Change password</h2><p>Changing your password signs out other active sessions.</p></div></div>
        <form data-form="password" class="stacked-form">
          <label class="field"><span>Current password <b>*</b></span><input name="current_password" type="password" required autocomplete="current-password"></label>
          <label class="field"><span>New password <b>*</b></span><input name="new_password" type="password" required minlength="8" maxlength="72" autocomplete="new-password"></label>
          <p class="field-hint">At least 8 characters, with a letter and a number; no leading or trailing spaces.</p>
          <button class="button button-primary" type="submit">Update password</button>
        </form>
      </section>
    </div>`;
}

async function renderApplicants() {
  const admin = state.user.role === "admin";
  const postingsPath = admin ? "/api/v1/hr/admin/postings" : "/api/v1/hr/postings";
  const [jobs, titles] = await Promise.all([
    cached(`applicant-job-list-${state.user.company_id}`, () => loadAllPages(postingsPath)),
    cached(`applicant-title-list-${state.user.company_id}`, () => loadAllPages("/api/v1/hr/job-titles")),
  ]);
  const titleNames = new Map(titles.map((title) => [title.id, title.name]));
  const selectedJob = jobs.find((job) => String(job.id) === String(state.applicants.jobId));
  const jobOptions = jobs.map((job) => `<option value="${job.id}" ${String(job.id) === String(state.applicants.jobId) ? "selected" : ""}>${escapeHtml(job.title)} · #${job.id}</option>`).join("");
  let list = `<div class="empty-state"><span class="empty-icon">◎</span><h3>Select a posting</h3><p>Choose a job posting above to review its applicants.</p></div>`;
  if (selectedJob) {
    const listPath = admin
      ? `/api/v1/hr/admin/postings/${selectedJob.id}/applicants`
      : `/api/v1/hr/postings/${selectedJob.id}/applicants`;
    const optionsPath = admin
      ? `/api/v1/hr/admin/postings/${selectedJob.id}/applicant-filter-options`
      : `/api/v1/hr/postings/${selectedJob.id}/applicant-filter-options`;
    const [page, options] = await Promise.all([
      fetchPage(listPath, {
        status: state.applicants.status,
        min_score: state.applicants.minScore,
        max_score: state.applicants.maxScore,
        recommendation: state.applicants.recommendation,
        experience_level: state.applicants.experienceLevel,
        skills: state.applicants.skills,
        education_degree: state.applicants.educationDegree,
        education_field: state.applicants.educationField,
        sort: state.applicants.sort,
      }, state.applicants.offset),
      api.get(optionsPath),
    ]);

    const signature = applicantFilterSignature(selectedJob.id);
    if (state.applicants.allMatching && state.applicants.filterSignature !== signature) {
      clearApplicantSelection();
    }

    const skillOptions = (options.skills || []).map((skill) =>
      `<label class="check-filter"><input type="checkbox" name="applicant-skills" value="${escapeHtml(skill)}" ${state.applicants.skills.includes(skill) ? "checked" : ""}> ${escapeHtml(skill)}</label>`
    ).join("");
    const experienceOptions = ["Entry Level", "Mid Level", "Senior Level", "Director Level", "Executive Level"];
    const degreeOptions = options.education_degrees || [];
    const fieldOptions = options.education_fields || [];
    const recommendationLabels = {
      strong_match: "Strong Match",
      potential_match: "Potential Match",
      weak_match: "Weak Match",
    };

    const rows = page.items.length ? page.items.map((item) => {
      const id = item.application_id;
      const candidate = item.candidate || {};
      const candidateName = candidate.full_name || "Candidate information unavailable";
      const candidateEmail = candidate.email || "Not provided";
      const selected = applicantIsSelected(id, Number(page.total) || 0);
      const scoreNumber = item.ats_score === null
        || item.ats_score === undefined
        || item.ats_score === ""
        ? null
        : Number(item.ats_score);
      const score = scoreNumber === null
        ? `<span class="ats-pending">Pending</span>`
        : Number.isFinite(scoreNumber)
          ? `<strong class="ats-score ${finalScoreColorClass(scoreNumber)}">${escapeHtml(scoreNumber.toFixed(1))}</strong>`
          : `<span class="ats-pending">Unavailable</span>`;
      return `<tr class="${selected ? "selected-row" : ""}">
      <td><input type="checkbox" class="applicant-checkbox" data-action="toggle-applicant" data-id="${id}" ${selected ? "checked" : ""} aria-label="Select applicant ${escapeHtml(candidateName)}"></td>
      <td><div class="person-cell"><span class="avatar avatar-blue">${escapeHtml(candidateName.charAt(0).toUpperCase())}</span><span><strong>${escapeHtml(candidateName)}</strong><small>${escapeHtml(candidateEmail)}</small></span></div></td>
      <td>${score}</td>
      <td>${item.ats_recommendation ? escapeHtml(recommendationLabels[item.ats_recommendation] || item.ats_recommendation) : "—"}</td>
      <td>${statusBadge(item.status)}</td><td>${dateLabel(item.applied_at)}</td>
      <td><button class="button button-small button-secondary" data-action="view-applicant" data-id="${id}">View details</button></td></tr>`;
    }).join("") : tableEmpty(7, "No applicants match", "Try changing the filters or clear all filters.", `<button class="button button-secondary button-small" data-action="clear-applicant-filters">Clear all filters</button>`);

    const selectedCount = selectedApplicantCount(Number(page.total) || 0);
    const sortLabel = state.applicants.sort;
    list = `<section class="panel table-panel">
      <div class="panel-heading"><div><h2>${escapeHtml(selectedJob.title)}</h2><p>${escapeHtml(titleNames.get(selectedJob.job_title_id) || "Job posting")} · ${Number(selectedJob.applicants_count) || 0} applicants total</p></div>${statusBadge(selectedJob.status)}</div>
      <div class="applicant-toolbar">
        <div class="filter-bar applicant-filter-bar">
          <select id="applicant-sort" class="select-control" aria-label="Sort applicants">
            <option value="ats_desc" ${sortLabel === "ats_desc" ? "selected" : ""}>ATS score: highest first</option>
            <option value="ats_asc" ${sortLabel === "ats_asc" ? "selected" : ""}>ATS score: lowest first</option>
            <option value="applied_desc" ${sortLabel === "applied_desc" ? "selected" : ""}>Applied: newest first</option>
            <option value="applied_asc" ${sortLabel === "applied_asc" ? "selected" : ""}>Applied: oldest first</option>
          </select>
          <select id="applicant-status-filter" class="select-control" aria-label="Filter by application status"><option value="">All applicant statuses</option>${optionList(APPLICATION_STATUSES, state.applicants.status, humanize, false)}</select>
          <select id="applicant-recommendation-filter" class="select-control" aria-label="Filter by LLM recommendation"><option value="">All recommendations</option>${optionList(["strong_match", "potential_match", "weak_match"], state.applicants.recommendation, (value) => recommendationLabels[value], false)}</select>
          <select id="applicant-experience-filter" class="select-control" aria-label="Filter by experience level"><option value="">All experience levels</option>${optionList(experienceOptions, state.applicants.experienceLevel, (value) => value, false)}</select>
          <input id="applicant-min-score" class="select-control applicant-score-input" type="number" min="0" max="100" step="any" value="${escapeHtml(state.applicants.minScore)}" placeholder="Min score" aria-label="Minimum ATS score">
          <input id="applicant-max-score" class="select-control applicant-score-input" type="number" min="0" max="100" step="any" value="${escapeHtml(state.applicants.maxScore)}" placeholder="Max score" aria-label="Maximum ATS score">
          <select id="applicant-degree-filter" class="select-control" aria-label="Filter by education degree"><option value="">All degrees</option>${optionList(degreeOptions, state.applicants.educationDegree, (value) => value, false)}</select>
          <select id="applicant-field-filter" class="select-control" aria-label="Filter by education field"><option value="">All fields of study</option>${optionList(fieldOptions, state.applicants.educationField, (value) => value, false)}</select>
        </div>
        ${skillOptions ? `<div class="applicant-skills-filter"><span>Skills (OR)</span>${skillOptions}</div>` : ""}
        <div class="applicant-selection-bar">
          <span><strong>${selectedCount}</strong> selected</span>
          <button class="button button-secondary button-small" data-action="select-all-applicants">Select all matching candidates</button>
          <button class="button button-secondary button-small" data-action="deselect-all-applicants">Deselect all</button>
          <span class="matching-count">${Number(page.total) || 0} matching applicants</span>
          <div class="applicant-filter-actions">
            <button class="button button-primary button-small" data-action="filter-applicants">Apply filters</button>
            <button class="button button-secondary button-small" data-action="clear-applicant-filters">Clear all</button>
          </div>
        </div>
      </div>
      <div class="table-scroll"><table><thead><tr><th><span class="selection-column">SELECT</span></th><th>CANDIDATE</th><th>ATS SCORE</th><th>LLM RECOMMENDATION</th><th>STATUS</th><th>APPLIED</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>
      ${pageControls(page, "applicants")}
    </section>`;
  }
  return `${pageHeading("CANDIDATE REVIEW", "Applicants", "Review candidates and move applications through your hiring pipeline.")}
    <section class="panel applicant-selector">
      <label class="field"><span>Select a job posting</span><select id="applicant-job-filter" class="select-control"><option value="">Choose a posting…</option>${jobOptions}</select></label>
      ${selectedJob ? `<div class="selector-summary"><span class="selector-label">POSTING STATUS</span>${statusBadge(selectedJob.status)}<span class="selector-label selector-app-count">${Number(selectedJob.applicants_count) || 0} total applicants</span></div>` : ""}
    </section>
    ${list}
    <p class="page-note">CV server paths are intentionally not exposed as download links; this API does not provide a CV download endpoint.</p>`;
}

function makeModalForm(fields, values = {}, submitLabel = "Save changes", formName = "") {
  const controls = fields.map((field) => {
    const value = values[field.name] ?? "";
    const required = field.required ? "required" : "";
    const maxlength = field.maxlength ? `maxlength="${field.maxlength}"` : "";
    if (field.type === "select") {
      return `<label class="field"><span>${escapeHtml(field.label)}${field.required ? " <b>*</b>" : ""}</span><select name="${field.name}" ${required}>${optionList(field.options, value, field.labeler, field.required ? false : true)}</select></label>`;
    }
    if (field.type === "textarea") {
      return `<label class="field field-span"><span>${escapeHtml(field.label)}${field.required ? " <b>*</b>" : ""}</span><textarea name="${field.name}" rows="${field.rows || 3}" ${required} ${maxlength}>${escapeHtml(value)}</textarea></label>`;
    }
    return `<label class="field"><span>${escapeHtml(field.label)}${field.required ? " <b>*</b>" : ""}</span><input name="${field.name}" type="${field.type || "text"}" value="${escapeHtml(value)}" ${required} ${maxlength} ${field.minlength ? `minlength="${field.minlength}"` : ""} ${field.autocomplete ? `autocomplete="${field.autocomplete}"` : ""} ${field.placeholder ? `placeholder="${escapeHtml(field.placeholder)}"` : ""}></label>`;
  }).join("");
  return `<form data-form="${formName}" class="form-grid modal-form">${controls}
    <div class="form-actions field-span"><button type="button" class="button button-secondary" data-action="close-modal">Cancel</button><button type="submit" class="button button-primary">${escapeHtml(submitLabel)}</button></div>
  </form>`;
}

async function openMemberForm(memberId = null) {
  let member = {};
  if (memberId) member = await api.get(`/api/v1/hr/admin/members/${memberId}`);
  const fields = [
    { name: "full_name", label: "Full name", required: true, minlength: 3, maxlength: 100 },
    { name: "email", label: "Email address", type: "email", required: true, autocomplete: "email" },
    { name: "password", label: memberId ? "New password (optional)" : "Temporary password", type: "password", required: !memberId, minlength: 8, maxlength: 72, autocomplete: "new-password" },
  ];
  openModal(memberId ? "Edit team member" : "Add a team member", `${memberId ? `<div class="notice notice-info">Resetting a member’s password invalidates their existing sessions.</div>` : `<div class="notice notice-info">New members start as pending and must be approved before they can sign in.</div>`}${makeModalForm(fields, member, memberId ? "Save member" : "Create member", memberId ? `edit-member:${memberId}` : "create-member")}`);
}

async function openTitleForm(titleId = null) {
  const title = titleId ? await api.get(`/api/v1/hr/job-titles/${titleId}`) : {};
  const fields = [
    { name: "name", label: "Title name", required: true, minlength: 2, maxlength: 150 },
    { name: "department", label: "Department", maxlength: 100 },
    { name: "description", label: "Description", type: "textarea" },
  ];
  openModal(titleId ? "Edit job title" : "Add a job title", makeModalForm(fields, title, titleId ? "Save title" : "Create title", titleId ? `edit-title:${titleId}` : "create-title"));
}

async function openPostingForm(jobId = null) {
  const [job, titles] = await Promise.all([
    jobId ? api.get(`/api/v1/hr/postings/${jobId}`) : Promise.resolve({}),
    cached(`posting-title-options-${state.user.company_id}`, () => loadAllPages("/api/v1/hr/job-titles")),
  ]);
  if (!titles.length) {
    showToast("Create a job title before creating a posting.", "error");
    navigate("titles");
    return;
  }
  openModal(jobId ? "Edit job posting" : "Create a job posting",
    `${jobId && job.status === "closed" ? `<div class="notice notice-warning">Closed postings cannot be edited until they are opened again.</div>` : ""}
    ${renderPostingForm(job, titles, jobId)}`, true);

  for (const kind of ["required", "preferred"]) {
    const input = document.querySelector(`#${kind}-skill-input`);
    if (input) {
      initSkillsAutocomplete(input, {
        onAdd: (skill) => addPostingSkill(input, kind, skill),
      });
    }
  }
}

function renderMatchingRequirementDetails(job) {
  const schema = job.schema_definition && typeof job.schema_definition === "object"
    ? job.schema_definition
    : {};
  const sections = [];
  if (schema.responsibilities) {
    sections.push(`<div class="detail-span"><dt>Responsibilities</dt><dd class="description-copy">${escapeHtml(schema.responsibilities)}</dd></div>`);
  }
  if (schema.requirements) {
    sections.push(`<div class="detail-span"><dt>Additional requirements</dt><dd class="description-copy">${escapeHtml(schema.requirements)}</dd></div>`);
  }
  if (schema.experience_years && typeof schema.experience_years === "object") {
    const years = schema.experience_years;
    const range = years.max === null || years.max === undefined
      ? `${years.min ?? 0}+ years`
      : `${years.min ?? 0}-${years.max} years`;
    sections.push(`<div><dt>Experience years</dt><dd>${escapeHtml(range)} (${years.required === false ? "Preferred" : "Required"})</dd></div>`);
  }
  if (Array.isArray(schema.education) && schema.education.length) {
    const entries = schema.education.map((item) => {
      const degree = Array.isArray(item.degree) ? item.degree : ["Education", true];
      const fields = Array.isArray(item.field_of_study) ? item.field_of_study.join(", ") : "";
      return `<li>${escapeHtml(degree[0])} (${degree[1] === false ? "Preferred" : "Required"})${fields ? ` - ${escapeHtml(fields)}` : ""}</li>`;
    }).join("");
    sections.push(`<div class="detail-span"><dt>Education</dt><dd><ul class="requirement-list">${entries}</ul></dd></div>`);
  }
  if (Array.isArray(schema.skills) && schema.skills.length) {
    const entries = schema.skills.map((skill) => {
      const name = Array.isArray(skill) ? skill[0] : skill;
      const required = Array.isArray(skill) ? skill[1] !== false : true;
      return `<li>${escapeHtml(name)} (${required ? "Required" : "Preferred"})</li>`;
    }).join("");
    sections.push(`<div class="detail-span"><dt>Skills</dt><dd><ul class="requirement-list">${entries}</ul></dd></div>`);
  }
  if (!sections.length) {
    sections.push(`<div class="detail-span"><dt>Criteria</dt><dd>No matching criteria added.</dd></div>`);
  }
  sections.push(`<div><dt>Matching weight</dt><dd>${escapeHtml(job.weight ?? "—")}</dd></div>`);
  return `<section class="matching-requirements"><h4>Matching requirements</h4><dl class="detail-grid">${sections.join("")}</dl></section>`;
}

async function openJobDetails(jobId) {
  const detailsPath = state.user.role === "admin"
    ? `/api/v1/hr/admin/postings/${jobId}`
    : `/api/v1/hr/postings/${jobId}`;
  const job = await api.get(detailsPath);
  const titles = await cached(`posting-title-options-${state.user.company_id}`, () => loadAllPages("/api/v1/hr/job-titles"));
  const titleName = titles.find((title) => title.id === job.job_title_id)?.name || "—";
  openModal("Posting details", `<div class="job-detail-head"><div><span class="eyebrow">POSTING #${job.id}</span><h3>${escapeHtml(job.title)}</h3></div>${statusBadge(job.status)}</div>
    <dl class="detail-grid"><div><dt>Job title</dt><dd>${escapeHtml(titleName)}</dd></div><div><dt>Location</dt><dd>${escapeHtml(job.location || "Not specified")}</dd></div>
    <div><dt>Employment type</dt><dd>${escapeHtml(job.employment_type)}</dd></div><div><dt>Experience level</dt><dd>${escapeHtml(job.experience_level || "Not specified")}</dd></div>
    <div><dt>Applicants</dt><dd>${Number(job.applicants_count) || 0}</dd></div><div><dt>Created</dt><dd>${dateLabel(job.created_at)}</dd></div>
    <div class="detail-span"><dt>Description</dt><dd class="description-copy">${escapeHtml(job.description)}</dd></div></dl>
    ${renderMatchingRequirementDetails(job)}
    <div class="modal-actions">
      ${job.status === "published" ? `<button class="button button-secondary" data-action="copy-application-link" data-id="${job.id}">Copy application link</button>` : ""}
      <button class="button button-secondary" data-action="view-job-applicants" data-id="${job.id}">View applicants</button>
      ${job.status !== "closed" ? `<button class="button button-secondary" data-action="edit-posting" data-id="${job.id}">Edit</button>` : ""}
      ${job.status === "drafted" ? `<button class="button button-primary" data-action="open-posting" data-id="${job.id}">Publish posting</button>` : ""}
      ${job.status === "published" ? `<button class="button button-danger" data-action="close-posting" data-id="${job.id}">Close posting</button>` : ""}
      <button class="button button-danger" data-action="delete-posting" data-id="${job.id}" data-title="${escapeHtml(job.title)}">Delete posting</button>
    </div>`);
}

function openDeletePostingConfirmation(jobId, jobTitle) {
  closeModal();
  openModal("Delete job posting?", `<p class="modal-copy">Delete <strong>${escapeHtml(jobTitle)}</strong>? This removes the posting and its requirement settings. Existing applications and candidate records are preserved; a posting with applications cannot be deleted.</p>
    <div class="modal-actions">
      <button class="button button-secondary" data-action="close-modal">Cancel</button>
      <button class="button button-danger" data-action="confirm-delete-posting" data-id="${escapeHtml(jobId)}" data-title="${escapeHtml(jobTitle)}">Delete posting</button>
    </div>`);
}

async function openApplicantDetails(applicationId) {
  const requestGeneration = ++modalGeneration;
  const path = state.user.role === "admin"
    ? `/api/v1/hr/admin/applicants/${applicationId}`
    : `/api/v1/hr/applicants/${applicationId}`;
  const item = await api.get(path);
  if (requestGeneration !== modalGeneration) return;
  const allowed = Array.isArray(item.allowed_next_statuses) ? item.allowed_next_statuses : [];
  const timeline = APPLICATION_STATUSES.map((status) => {
    const currentIndex = APPLICATION_STATUSES.indexOf(item.status);
    const statusIndex = APPLICATION_STATUSES.indexOf(status);
    const reached = status === "rejected"
      ? item.status === "rejected"
      : statusIndex >= 0 && currentIndex >= statusIndex && item.status !== "rejected";
    return `<div class="pipeline-step ${reached ? "reached" : ""} ${item.status === status ? "current" : ""}"><span></span><small>${escapeHtml(humanize(status))}</small></div>`;
  }).join("");
  const snapshot = item.candidate_snapshot;
  const snapshotAvailable = item.snapshot_status === "available" && snapshot !== null && snapshot !== undefined;
  const snapshotName = snapshotAvailable ? snapshot.full_name : null;
  const snapshotEmail = snapshotAvailable ? snapshot.email : null;
  const snapshotNotice = snapshotAvailable
    ? ""
    : `<div class="notice notice-info">This is a legacy application with no historical candidate snapshot. Current candidate profile values are not shown as submitted values.</div>`;
  const education = snapshotAvailable && Array.isArray(snapshot.education) ? snapshot.education : [];
  const skills = snapshotAvailable && Array.isArray(snapshot.skills) ? snapshot.skills : [];
  const languages = snapshotAvailable && Array.isArray(snapshot.languages) ? snapshot.languages : [];
  const portfolio = snapshotAvailable && Array.isArray(snapshot.portfolio) ? snapshot.portfolio : [];
  const experience = snapshotAvailable
    ? [snapshot.experience_level, snapshot.experience_years === null ? null : `${snapshot.experience_years} years`]
        .filter((value) => value !== null && value !== undefined && value !== "")
        .join(" · ")
    : "";
  const atsScore = item.ats_score === null || item.ats_score === undefined
    ? null
    : item.ats_score;
  const scoreNumber = atsScore === null || atsScore === ""
    ? null
    : Number(atsScore);
  const scoreColorClass = finalScoreColorClass(atsScore);
  const recommendationLabels = {
    strong_match: "Strong Match",
    potential_match: "Potential Match",
    weak_match: "Weak Match",
  };
  const atsStatus = item.ats_evaluation_status;
  let atsReport;
  if (atsStatus === "pending") {
    atsReport = `<div class="ats-evaluation-state"><span class="eyebrow">ATS EVALUATION</span><h3>ATS Evaluation Pending</h3></div>`;
  } else if (atsStatus === "unavailable") {
    atsReport = `<div class="ats-evaluation-state"><span class="eyebrow">ATS EVALUATION</span><h3>ATS Evaluation Unavailable</h3></div>`;
  } else {
    const summaryText = (value) => value && String(value).trim()
      ? escapeHtml(value)
      : "Not provided";
    const listText = (values) => Array.isArray(values) && values.length
      ? `<ul>${values.map((value) => `<li>${escapeHtml(value)}</li>`).join("")}</ul>`
      : "No items provided.";
    atsReport = `<section class="ats-evaluation-report">
      <div class="ats-evaluation-head">
        <div><span class="eyebrow">ATS EVALUATION</span><h3>Candidate evaluation</h3></div>
        <div class="ats-final-score"><span>Final ATS Score</span><strong class="ats-final-score-value ${scoreColorClass}">${scoreNumber === null || !Number.isFinite(scoreNumber) ? "Not available" : escapeHtml(scoreNumber.toFixed(1))}</strong></div>
      </div>
      <div class="ats-recommendation"><span>LLM Recommendation</span><strong>${escapeHtml(recommendationLabels[item.llm_recommendation] || "Not provided")}</strong></div>
      <div class="ats-assessments">
        <article><h4>Requirements Assessment Summary</h4><p>${summaryText(item.requirements_assessment_summary)}</p></article>
        <article><h4>Responsibilities Assessment Summary</h4><p>${summaryText(item.responsibilities_assessment_summary)}</p></article>
        <article><h4>Job Description Assessment Summary</h4><p>${summaryText(item.job_description_assessment_summary)}</p></article>
      </div>
      <div class="ats-strengths-weaknesses">
        <article><h4 class="strengths-title">Strengths</h4>${listText(item.llm_strengths)}</article>
        <article><h4 class="weaknesses-title">Weaknesses</h4>${listText(item.llm_weaknesses)}</article>
      </div>
    </section>`;
  }
  openModal("Applicant details", `<div class="applicant-profile">
      <span class="avatar avatar-large avatar-purple">${escapeHtml((snapshotName || "?").charAt(0).toUpperCase())}</span>
      <div><span class="eyebrow">APPLICATION #${item.application_id} · JOB #${item.job_id}</span><h3>${snapshotAvailable ? escapeHtml(snapshotName) : "Historical candidate details unavailable"}</h3><p>${escapeHtml(item.job_title)}</p></div>${statusBadge(item.status)}
    </div>
    ${snapshotNotice}
    ${atsReport}
    <div class="pipeline-wrap"><div class="section-label">APPLICATION PIPELINE</div><div class="pipeline">${timeline}</div></div>
    <div class="detail-grid applicant-detail-grid"><div><dt>Submitted name</dt><dd>${snapshotAvailable ? escapeHtml(snapshotName) : "Not available for legacy application"}</dd></div>
      <div><dt>Submitted email</dt><dd>${snapshotAvailable ? `<a href="mailto:${escapeHtml(snapshotEmail)}">${escapeHtml(snapshotEmail)}</a>` : "Not available for legacy application"}</dd></div>
      <div><dt>Submitted phone</dt><dd>${snapshotAvailable ? escapeHtml(snapshot.phone || "—") : "Not available for legacy application"}</dd></div>
      <div><dt>Submitted location</dt><dd>${snapshotAvailable ? escapeHtml(snapshot.location || "—") : "Not available for legacy application"}</dd></div>
      <div><dt>Education</dt><dd>${snapshotAvailable ? (education.length
        ? `<ul>${education.map((entry) => `<li>${escapeHtml(entry.degree)} · ${escapeHtml(entry.University)} · ${escapeHtml(entry.field_of_study)} · ${escapeHtml(entry.graduation_year)}</li>`).join("")}</ul>`
        : "—") : "Not available for legacy application"}</dd></div>
      <div><dt>Experience</dt><dd>${snapshotAvailable ? escapeHtml(experience || "—") : "Not available for legacy application"}</dd></div>
      <div><dt>Skills</dt><dd>${snapshotAvailable ? (skills.length ? `<ul>${skills.map((skill) => `<li>${escapeHtml(skill)}</li>`).join("")}</ul>` : "—") : "Not available for legacy application"}</dd></div>
      <div><dt>Languages</dt><dd>${snapshotAvailable ? (languages.length
        ? `<ul>${languages.map((entry) => `<li>${escapeHtml(entry.language)} · ${escapeHtml(entry.proficiency)}</li>`).join("")}</ul>`
        : "—") : "Not available for legacy application"}</dd></div>
      <div><dt>Portfolio</dt><dd>${snapshotAvailable ? (portfolio.length
        ? `<ul>${portfolio.map((link) => `<li>${escapeHtml(link)}</li>`).join("")}</ul>`
        : "—") : "Not available for legacy application"}</dd></div>
      <div class="detail-span"><dt>Professional summary</dt><dd>${snapshotAvailable ? escapeHtml(snapshot.summary || "—") : "Not available for legacy application"}</dd></div>
      <div><dt>Applied</dt><dd>${dateLabel(item.applied_at)}</dd></div>
    </div>
    <div class="notice notice-info">The API does not provide a CV download endpoint. The server file path is not exposed here.</div>
    ${allowed.length ? `<form data-form="applicant-status:${item.application_id}" class="status-update-form"><label class="field"><span>Move to an allowed status</span><select name="status" required>${optionList(allowed, "", humanize, true)}</select></label><button class="button button-primary" type="submit">Update status</button></form>` : `<div class="notice notice-info">This application is in a final status and has no available transitions.</div>`}`,
    true,
    "applicant-details-modal",
    requestGeneration,
  );
}

function openMemberStatusAction(action, memberId) {
  const labels = {
    "active-member": ["Active member?", "This will activate their account and allow them to sign in.", "Active"],
    "disable-member": ["Disable member?", "This will disable their account and invalidate their sessions.", "Disable"],
    "delete-member": ["Delete member?", "This action cannot be undone. If the member owns postings, the backend will block deletion; disable the account instead.", "Delete member"],
  };
  const [title, description, confirmLabel] = labels[action];
  openModal(title, `<p class="modal-copy">${escapeHtml(description)}</p><div class="modal-actions">
    <button class="button button-secondary" data-action="close-modal">Cancel</button>
    <button class="button ${action === "delete-member" ||  action === "disable-member" ? "button-danger" : "button-primary"}" data-action="confirm-member-action" data-operation="${action}" data-id="${memberId}">${confirmLabel}</button></div>`);
}

async function submitForm(form) {
  if (!form.reportValidity()) return;
  const submitButton = form.querySelector('[type="submit"]');
  if (submitButton) submitButton.disabled = true;
  const data = new FormData(form);
  const values = Object.fromEntries(data.entries());
  const formType = form.dataset.form;
  try {
    if (formType === "login") {
      const token = await api.login("/api/v1/hr/auth/login", {
        username: values.email.trim(),
        password: values.password,
      });
      auth.save(token);
      state.user = await api.get("/api/v1/hr/auth/me");
      location.hash = "/overview";
      showToast("Welcome back.");
      return;
    }
    if (formType === "register") {
      const password = values.password;
      validatePassword(password);
      const body = {
        company: {
          company_name: values.company_name.trim(),
          description: optionalValue(values.company_description),
          address: optionalValue(values.company_address),
          phone: optionalValue(values.company_phone),
          email: optionalValue(values.company_email),
        },
        admin: {
          full_name: values.full_name.trim(),
          email: values.email.trim(),
          password,
        },
      };
      const token = await api.register("/api/v1/hr/auth/register-admin", body);
      auth.save(token);
      state.user = await api.get("/api/v1/hr/auth/me");
      location.hash = "/overview";
      showToast("Your company workspace is ready.");
      return;
    }
    if (formType === "company") {
      await api.patch("/api/v1/hr/admin/company", {
        company_name: values.company_name.trim(),
        description: optionalValue(values.description),
        address: optionalValue(values.address),
        phone: optionalValue(values.phone),
        email: optionalValue(values.email),
      });
      showToast("Company profile saved.");
      await render();
      return;
    }
    if (formType === "password") {
      validatePassword(values.new_password);
      const token = await api.post("/api/v1/hr/auth/change-password", {
        current_password: values.current_password,
        new_password: values.new_password,
      });
      auth.save(token);
      showToast("Password updated. Your other sessions have been signed out.");
      await render();
      return;
    }
    if (formType === "create-member" || formType.startsWith("edit-member:")) {
      validatePassword(values.password, formType === "create-member");
      const payload = {
        full_name: values.full_name.trim(),
        email: values.email.trim(),
      };
      if (values.password) payload.password = values.password;
      if (formType === "create-member") {
        await api.post("/api/v1/hr/admin/members", payload);
        showToast("Member created in pending status.");
      } else {
        const id = formType.split(":")[1];
        await api.patch(`/api/v1/hr/admin/members/${id}`, payload);
        showToast("Member details updated.");
      }
      closeModal();
      clearCache();
      await render();
      return;
    }
    if (formType === "create-title" || formType.startsWith("edit-title:")) {
      const payload = {
        name: values.name.trim(),
        department: optionalValue(values.department),
        description: optionalValue(values.description),
      };
      if (formType === "create-title") {
        await api.post("/api/v1/hr/job-titles", payload);
        showToast("Job title created.");
      } else {
        const id = formType.split(":")[1];
        await api.patch(`/api/v1/hr/job-titles/${id}`, payload);
        showToast("Job title updated.");
      }
      closeModal();
      clearCache();
      await render();
      return;
    }
    if (formType === "create-posting" || formType.startsWith("edit-posting:")) {
      const isUpdate = formType.startsWith("edit-posting:");
      const payload = buildPostingPayload(form, isUpdate);
      if (formType === "create-posting") {
        await api.post("/api/v1/hr/postings", payload);
        showToast("Draft posting created.");
      } else {
        const id = formType.split(":")[1];
        await api.patch(`/api/v1/hr/postings/${id}`, payload);
        showToast("Posting updated.");
      }
      closeModal();
      clearCache();
      await render();
      return;
    }
    if (formType.startsWith("applicant-status:")) {
      const id = formType.split(":")[1];
      await api.patch(`/api/v1/hr/applicants/${id}/status`, { status: values.status });
      showToast("Applicant status updated.");
      clearCache();
      await openApplicantDetails(id);
      return;
    }
    throw new Error("Unsupported form action.");
  } catch (error) {
    showToast(errorText(error), "error");
  } finally {
    if (submitButton?.isConnected) submitButton.disabled = false;
  }
}

function optionalValue(value) {
  const normalized = String(value ?? "").trim();
  return normalized ? normalized : null;
}

function validatePassword(password, required = true) {
  if (!password && !required) return;
  const bytes = new TextEncoder().encode(password).length;
  if (bytes < 8) throw new Error("Password must be at least 8 characters.");
  if (bytes > 72) throw new Error("Password must be at most 72 bytes.");
  if (password.trim() !== password) throw new Error("Password must not start or end with spaces.");
  if (!/\p{L}/u.test(password) || !/\d/u.test(password)) {
    throw new Error("Password must contain at least one letter and one number.");
  }
}

async function handleClick(event) {
  const button = event.target.closest("button");
  if (!button) return;
  if (handlePostingEditorClick(button)) return;
  if (button.dataset.nav) {
    navigate(button.dataset.nav);
    return;
  }
  const action = button.dataset.action;
  if (!action) return;
  if (action !== "toggle-menu" && action !== "page") button.disabled = true;
  try {
    switch (action) {
      case "logout":
        auth.clear();
        state.user = null;
        location.hash = "/login";
        render();
        break;
      case "toggle-menu":
        document.querySelector("#sidebar")?.classList.toggle("sidebar-open");
        break;
      case "close-modal":
        closeModal();
        break;
      case "reload-page":
        clearCache();
        await render();
        break;
      case "refresh-dashboard":
        document.querySelector("#page-content").innerHTML = `<div class="loading-inline"><span class="spinner"></span> Refreshing live data…</div>`;
        document.querySelector("#page-content").innerHTML = await renderDashboard(true);
        showToast("Dashboard refreshed from the API.");
        break;
      case "filter-jobs":
        state.jobs.status = document.querySelector("#job-status-filter")?.value || "";
        state.jobs.jobTitleId = document.querySelector("#job-title-id-filter")?.value || "";
        state.jobs.mine = Boolean(document.querySelector("#job-mine-filter")?.checked);
        state.jobs.offset = 0;
        await render();
        break;
      case "filter-titles":
        state.titles.search = document.querySelector("#title-search")?.value.trim() || "";
        state.titles.offset = 0;
        clearCache();
        await render();
        break;
      case "filter-team":
        state.team.search = document.querySelector("#member-search")?.value.trim() || "";
        state.team.status = document.querySelector("#member-status-filter")?.value || "";
        state.team.offset = 0;
        await render();
        break;
      case "filter-applicants":
        {
          const minScore = inactiveApplicantFilter(document.querySelector("#applicant-min-score")?.value);
          const maxScore = inactiveApplicantFilter(document.querySelector("#applicant-max-score")?.value);
          const minValue = minScore === "" ? null : Number(minScore);
          const maxValue = maxScore === "" ? null : Number(maxScore);
          if (
            (minValue !== null && (!Number.isFinite(minValue) || minValue < 0 || minValue > 100))
            || (maxValue !== null && (!Number.isFinite(maxValue) || maxValue < 0 || maxValue > 100))
            || (minValue !== null && maxValue !== null && minValue > maxValue)
          ) {
            showToast("Enter a valid ATS score range from 0 to 100.", "error");
            break;
          }
          const nextStatus = inactiveApplicantFilter(document.querySelector("#applicant-status-filter")?.value);
          const nextRecommendation = inactiveApplicantFilter(document.querySelector("#applicant-recommendation-filter")?.value);
          const nextExperience = inactiveApplicantFilter(document.querySelector("#applicant-experience-filter")?.value);
          const nextDegree = inactiveApplicantFilter(document.querySelector("#applicant-degree-filter")?.value);
          const nextField = inactiveApplicantFilter(document.querySelector("#applicant-field-filter")?.value);
          const nextSkills = Array.from(
            document.querySelectorAll('input[name="applicant-skills"]:checked')
          ).map((input) => inactiveApplicantFilter(input.value)).filter(Boolean);
          const membershipChanged =
            minScore !== state.applicants.minScore
            || maxScore !== state.applicants.maxScore
            || nextStatus !== state.applicants.status
            || nextRecommendation !== state.applicants.recommendation
            || nextExperience !== state.applicants.experienceLevel
            || nextDegree !== state.applicants.educationDegree
            || nextField !== state.applicants.educationField
            || JSON.stringify([...nextSkills].sort()) !== JSON.stringify([...state.applicants.skills].sort());
          if (membershipChanged) clearApplicantSelection();
          state.applicants.status = nextStatus;
          state.applicants.minScore = minScore;
          state.applicants.maxScore = maxScore;
          state.applicants.recommendation = nextRecommendation;
          state.applicants.experienceLevel = nextExperience;
          state.applicants.educationDegree = nextDegree;
          state.applicants.educationField = nextField;
          state.applicants.skills = nextSkills;
          state.applicants.sort = document.querySelector("#applicant-sort")?.value || "ats_desc";
        }
        state.applicants.offset = 0;
        await render();
        break;
      case "page":
        state[actionPageState(button.dataset.kind)].offset = Number(button.dataset.offset);
        await render();
        break;
      case "create-member":
        await openMemberForm();
        break;
      case "edit-member":
        await openMemberForm(button.dataset.id);
        break;
      case "active-member":
      case "disable-member":
      case "delete-member":
        openMemberStatusAction(action, button.dataset.id);
        break;
      case "confirm-member-action":
        await runMemberAction(button.dataset.operation, button.dataset.id);
        break;
      case "create-title":
        await openTitleForm();
        break;
      case "edit-title":
        await openTitleForm(button.dataset.id);
        break;
      case "delete-title":
        if (window.confirm("Delete this job title? A title used by a posting cannot be deleted.")) {
          await api.delete(`/api/v1/hr/job-titles/${button.dataset.id}`);
          showToast("Job title deleted.");
          clearCache();
          await render();
        }
        break;
      case "create-posting":
        await openPostingForm();
        break;
      case "edit-posting":
        closeModal();
        await openPostingForm(button.dataset.id);
        break;
      case "delete-posting":
        openDeletePostingConfirmation(button.dataset.id, button.dataset.title || "this posting");
        break;
      case "confirm-delete-posting": {
        const originalLabel = button.textContent;
        button.textContent = "Deleting...";
        button.setAttribute("aria-busy", "true");
        try {
          await api.delete(`/api/v1/hr/postings/${encodeURIComponent(button.dataset.id)}`);
          closeModal();
          clearCache();
          state.jobs.offset = 0;
          showToast(`Posting "${button.dataset.title}" deleted.`);
          await render();
        } finally {
          if (button.isConnected) {
            button.textContent = originalLabel;
            button.removeAttribute("aria-busy");
          }
        }
        break;
      }
      case "view-job":
        await openJobDetails(button.dataset.id);
        break;
      case "copy-application-link":
        await copyApplicationLink(button.dataset.id);
        break;
      case "view-job-applicants":
        resetApplicantFilters(button.dataset.id);
        closeModal();
        navigate("applicants");
        break;
      case "open-posting":
        if (window.confirm("Publish this posting now?")) {
          await api.post(`/api/v1/hr/postings/${button.dataset.id}/open`);
          showToast("Posting published.");
          closeModal();
          clearCache();
          await render();
        }
        break;
      case "close-posting":
        if (window.confirm("Close this published posting?")) {
          await api.post(`/api/v1/hr/postings/${button.dataset.id}/close`);
          showToast("Posting closed.");
          closeModal();
          clearCache();
          await render();
        }
        break;
      case "view-applicant":
        await openApplicantDetails(button.dataset.id);
        break;
      case "toggle-applicant": {
        const id = Number(button.dataset.id);
        if (!Number.isInteger(id)) break;
        if (state.applicants.allMatching) {
          if (button.checked) state.applicants.excludedIds.delete(id);
          else state.applicants.excludedIds.add(id);
        } else if (button.checked) {
          state.applicants.explicitIds.add(id);
        } else {
          state.applicants.explicitIds.delete(id);
        }
        await render();
        break;
      }
      case "select-all-applicants": {
        const signature = applicantFilterSignature(state.applicants.jobId);
        if (
          state.applicants.allMatching
          && state.applicants.filterSignature === signature
        ) break;
        state.applicants.allMatching = true;
        state.applicants.filterSignature = signature;
        state.applicants.explicitIds.clear();
        state.applicants.excludedIds.clear();
        await render();
        break;
      }
      case "deselect-all-applicants":
        clearApplicantSelection();
        await render();
        break;
      case "clear-applicant-filters":
        resetApplicantFilters();
        await render();
        break;
      default:
        break;
    }
  } catch (error) {
    let message = errorText(error);
    if (action === "delete-title" && error instanceof ApiError && error.status === 409) {
      message += " This title may already be assigned to a posting.";
    }
    if (action === "confirm-delete-posting" && error instanceof ApiError && error.status === 409) {
      message += " The posting and its application history were left unchanged.";
    }
    if (action === "confirm-member-action" && error instanceof ApiError && error.status === 409) {
      message += " If this member owns postings, disable the account instead.";
    }
    showToast(message, "error");
  } finally {
    if (button.isConnected) button.disabled = false;
  }
}

function actionPageState(kind) {
  const mapping = { jobs: "jobs", titles: "titles", team: "team", applicants: "applicants" };
  return mapping[kind] || "jobs";
}

async function runMemberAction(operation, memberId) {
  const routes = {
    "active-member": ["POST", `/api/v1/hr/admin/members/${memberId}/active`],
    "disable-member": ["POST", `/api/v1/hr/admin/members/${memberId}/disable`],
    "delete-member": ["DELETE", `/api/v1/hr/admin/members/${memberId}`],
  };

  const route = routes[operation];

  if (!route) {
    throw new Error(`Unsupported member action: ${operation}`);
  }

  const [method, path] = route;

  if (method === "POST") await api.post(path);
  else await api.delete(path);

  closeModal();
  clearCache();
  showToast(operation === "delete-member" ? "Member deleted." : "Member status updated.");
  await render();
}

function navigate(route) {
  const target = `/${route}`;
  if (location.hash === `#${target}`) {
    state.route = route;
    render();
  } else {
    location.hash = target;
  }
}

document.addEventListener("click", (event) => {
  handleClick(event);
});

document.addEventListener("submit", (event) => {
  const form = event.target.closest("form[data-form]");
  if (!form) return;
  event.preventDefault();
  if (!form.reportValidity()) return;
  submitForm(form);
});

document.addEventListener("change", (event) => {
  if (event.target.matches(".applicant-checkbox")) {
    const id = Number(event.target.dataset.id);
    if (!Number.isInteger(id)) return;
    if (state.applicants.allMatching) {
      if (event.target.checked) {
        state.applicants.excludedIds.delete(id);
      } else {
        state.applicants.excludedIds.add(id);
      }
    } else if (event.target.checked) {
      state.applicants.explicitIds.add(id);
    } else {
      state.applicants.explicitIds.delete(id);
    }
    render();
    return;
  }
  if (event.target.id === "applicant-job-filter") {
    resetApplicantFilters(event.target.value);
    render();
    return;
  }
  if (event.target.id === "applicant-sort") {
    state.applicants.sort = event.target.value || "ats_desc";
    state.applicants.offset = 0;
    render();
  }
});

window.addEventListener("hashchange", render);
window.addEventListener("flowwise:session-expired", () => {
  state.user = null;
  if (!location.hash.includes("login")) location.hash = "/login";
  authPage("login");
  showToast("Your session expired. Please sign in again.", "error");
});

if (!location.hash) location.hash = auth.isAuthenticated() ? "/overview" : "/login";
else render();
