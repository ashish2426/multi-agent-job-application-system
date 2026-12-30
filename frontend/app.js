// AetherApply 3D Studio — Interactive 3D Engine & Full-Stack API Client

const state = {
  latestRun: null,
  statusInfo: null,
  applications: [],
  selectedTrackerId: null,
  pipelinePulseSpeed: 1,
};

const el = (id) => document.getElementById(id);

function showToast(message) {
  const toast = el("toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => toast.classList.add("hidden"), 3200);
}

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

// --- 1. Interactive 3D Parallax Cards ---
function initTiltCards() {
  document.querySelectorAll(".tilt-card").forEach((card) => {
    card.addEventListener("mousemove", (e) => {
      const r = card.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      card.style.transform = `perspective(1100px) rotateX(${(-y * 4.5).toFixed(2)}deg) rotateY(${(x * 5.5).toFixed(2)}deg)`;
    });
    card.addEventListener("mouseleave", () => {
      card.style.transform = "perspective(1100px) rotateX(0deg) rotateY(0deg)";
    });
  });
}

// --- 2. 60 FPS 3D Rotating Polyhedron + Orbiting Agent Constellation ---
function initHero3DCanvas() {
  const canvas = el("hero3dCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  function resize() {
    const dpr = window.devicePixelRatio || 1;
    canvas.width = canvas.clientWidth * dpr;
    canvas.height = canvas.clientHeight * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  resize();
  window.addEventListener("resize", resize);

  // Octahedral + inner core geometry
  const verts = [
    [0, -1.25, 0], [1.15, 0, 0], [0, 0, 1.15],
    [-1.15, 0, 0], [0, 0, -1.15], [0, 1.25, 0],
  ];
  const edges = [
    [0,1],[0,2],[0,3],[0,4],
    [5,1],[5,2],[5,3],[5,4],
    [1,2],[2,3],[3,4],[4,1],
  ];
  const orbiters = [
    { label: "R", color: "#8b5cf6", phase: 0, tilt: 0.25 },
    { label: "M", color: "#06b6d4", phase: Math.PI * 0.5, tilt: -0.25 },
    { label: "W", color: "#f97316", phase: Math.PI, tilt: 0.2 },
    { label: "V", color: "#10b981", phase: Math.PI * 1.5, tilt: -0.2 },
  ];

  // Depth particles
  const particles = Array.from({ length: 42 }, (_, i) => ({
    x: (Math.sin(i * 12.9898) * 43758.5453) % 1,
    y: (Math.cos(i * 78.233) * 19341.123) % 1,
    z: ((i % 7) + 1) * 0.22,
    hue: ["#8b5cf6", "#06b6d4", "#fb7185", "#10b981"][i % 4],
  }));

  let mouseX = 0;
  let mouseY = 0;
  const hero = el("heroStage");
  if (hero) {
    hero.addEventListener("mousemove", (e) => {
      const r = hero.getBoundingClientRect();
      mouseX = ((e.clientX - r.left) / r.width - 0.5) * 1.1;
      mouseY = ((e.clientY - r.top) / r.height - 0.5) * 0.6;
    });
  }

  let angle = 0;
  function rotate(p, ay, ax) {
    const x1 = p[0] * Math.cos(ay) - p[2] * Math.sin(ay);
    const z1 = p[0] * Math.sin(ay) + p[2] * Math.cos(ay);
    const y2 = p[1] * Math.cos(ax) - z1 * Math.sin(ax);
    const z2 = p[1] * Math.sin(ax) + z1 * Math.cos(ax);
    return [x1, y2, z2];
  }
  function project(p, w, h) {
    const scale = Math.min(w, h) * 0.31;
    const dist = 3.8;
    const f = dist / (dist - p[2]);
    return [w / 2 + p[0] * scale * f, h / 2 - 8 + p[1] * scale * f, f, p[2]];
  }

  function frame() {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    ctx.clearRect(0, 0, w, h);

    angle += 0.011 * state.pipelinePulseSpeed;
    const ay = angle + mouseX;
    const ax = 0.42 + mouseY * 0.5 + Math.sin(angle * 0.6) * 0.14;

    // Floating background particles
    particles.forEach((pt, idx) => {
      const px = ((Math.abs(pt.x) * w + Math.sin(angle * 0.5 + idx) * 14 + mouseX * 18 * pt.z) % w + w) % w;
      const py = ((Math.abs(pt.y) * h + Math.cos(angle * 0.4 + idx) * 10 + mouseY * 14 * pt.z) % h + h) % h;
      ctx.beginPath();
      ctx.arc(px, py, 1.3 + pt.z, 0, Math.PI * 2);
      ctx.fillStyle = pt.hue;
      ctx.globalAlpha = 0.42;
      ctx.fill();
    });
    ctx.globalAlpha = 1;

    // Central luminous aura
    const grad = ctx.createRadialGradient(w / 2, h / 2 - 8, 4, w / 2, h / 2 - 8, 72);
    grad.addColorStop(0, "rgba(6, 182, 212, 0.34)");
    grad.addColorStop(0.55, "rgba(139, 92, 246, 0.15)");
    grad.addColorStop(1, "rgba(6, 9, 19, 0)");
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(w / 2, h / 2 - 8, 72, 0, Math.PI * 2);
    ctx.fill();

    // Wireframe 3D core
    const proj = verts.map((v) => project(rotate(v, ay, ax), w, h));
    edges.forEach(([i, j], idx) => {
      const a = proj[i];
      const b = proj[j];
      const g = ctx.createLinearGradient(a[0], a[1], b[0], b[1]);
      g.addColorStop(0, idx % 2 === 0 ? "rgba(34, 211, 238, 0.85)" : "rgba(167, 139, 250, 0.85)");
      g.addColorStop(1, "rgba(251, 113, 133, 0.7)");
      ctx.beginPath();
      ctx.moveTo(a[0], a[1]);
      ctx.lineTo(b[0], b[1]);
      ctx.strokeStyle = g;
      ctx.lineWidth = 1.8;
      ctx.stroke();
    });

    // Orbiting 3D agent spheres
    const spheres = orbiters
      .map((o) => {
        const a = angle * 1.2 + o.phase;
        const p = rotate([Math.cos(a) * 1.65, Math.sin(a * 2) * o.tilt, Math.sin(a) * 1.65], 0.25, ax * 0.5);
        const pr = project(p, w, h);
        return { ...o, x: pr[0], y: pr[1], r: 10.5 * pr[2], z: pr[3] };
      })
      .sort((a, b) => a.z - b.z);

    spheres.forEach((s) => {
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r + 5, 0, Math.PI * 2);
      ctx.fillStyle = s.color + "33";
      ctx.fill();

      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
      ctx.fillStyle = s.color;
      ctx.fill();
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 1.6;
      ctx.stroke();

      ctx.fillStyle = "#ffffff";
      ctx.font = "700 10px Space Grotesk, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(s.label, s.x, s.y + 0.5);
    });

    requestAnimationFrame(frame);
  }
  frame();
}

// --- 3. Navigation & Subtabs ---
function switchTab(tabName) {
  document.querySelectorAll(".nav-pill").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });
}

function initTabs() {
  document.querySelectorAll(".nav-pill").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  document.querySelectorAll(".subtab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".subtab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".draft-pane").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      el(`subtab-${btn.dataset.subtab}`).classList.add("active");
    });
  });
}

// --- 4. Agent Strip Visual States ---
function setAgentsRunning() {
  state.pipelinePulseSpeed = 2.6;
  ["research_agent", "matcher_agent", "writer_agent", "validator_agent"].forEach((step) => {
    const card = document.querySelector(`.agent-card[data-step="${step}"]`);
    const badge = el(`state-${step}`);
    card.classList.remove("completed");
    card.classList.add("active-pulse");
    badge.className = "agent-state running";
    badge.textContent = "Working...";
  });
}

function setAgentsCompleted(completedSteps) {
  state.pipelinePulseSpeed = 1;
  const set = new Set(completedSteps || []);
  ["research_agent", "matcher_agent", "writer_agent", "validator_agent"].forEach((step) => {
    const card = document.querySelector(`.agent-card[data-step="${step}"]`);
    const badge = el(`state-${step}`);
    card.classList.remove("active-pulse");
    if (set.has(step)) {
      card.classList.add("completed");
      badge.className = "agent-state done";
      badge.textContent = "Completed";
    } else {
      card.classList.remove("completed");
      badge.className = "agent-state";
      badge.textContent = "Ready";
    }
  });
}

// --- 5. API Calls & Data Hydration ---
async function refreshStatusAndLists() {
  const [statusRes, candRes, appsRes] = await Promise.all([
    fetch("/api/status"),
    fetch("/api/candidates"),
    fetch("/api/applications"),
  ]);
  const statusData = await statusRes.json();
  state.statusInfo = statusData;

  el("searchBadge").textContent =
    statusData.search_provider === "mock"
      ? "Search: Demo"
      : `Search: ${statusData.search_provider.toUpperCase()} Live`;
  el("llmBadge").textContent = statusData.llm_mock_mode
    ? "Writer: Smart Local"
    : `Writer: ${statusData.llm_model}`;
  el("navAppCount").textContent = String(statusData.total_applications || 0);
  el("optMaskPii").checked = Boolean(statusData.mask_pii_default);
  el("optForceMock").checked = Boolean(statusData.use_mock_default);

  // Saved candidates dropdown
  const candData = await candRes.json();
  const sel = el("savedCandidateSelect");
  const currentVal = sel.value;
  sel.innerHTML = '<option value="">New Candidate Profile</option>';
  (candData.candidates || []).forEach((c) => {
    const opt = document.createElement("option");
    opt.value = String(c.id);
    opt.textContent = `#${c.id} — ${c.full_name} (${c.masked_email})`;
    opt.dataset.candidate = JSON.stringify(c);
    sel.appendChild(opt);
  });
  sel.value = currentVal;

  // Tracker status filter & editor options
  const filterSel = el("trackerFilterSelect");
  if (filterSel.options.length <= 1) {
    (statusData.valid_statuses || []).forEach((stName) => {
      const o = document.createElement("option");
      o.value = stName;
      o.textContent = stName;
      filterSel.appendChild(o);
    });
  }
  const editSel = el("trackerEditStatus");
  if (editSel.options.length === 0) {
    (statusData.valid_statuses || []).forEach((stName) => {
      const o = document.createElement("option");
      o.value = stName;
      o.textContent = stName;
      editSel.appendChild(o);
    });
  }

  const appsData = await appsRes.json();
  renderTracker(appsData.applications || [], appsData.status_counts || {});
}

function fillSampleProfileAndRole() {
  el("savedCandidateSelect").value = "";
  el("candName").value = "Alex Rivera";
  el("candEmail").value = "alex.rivera@example.com";
  el("candHeadline").value = "Senior Python & AI Engineer";
  el("candYears").value = "5";
  el("candLocation").value = "Austin, TX";
  el("candSkills").value = "Python, LangGraph, LangChain, FastAPI, SQL, Docker, pytest";
  el("candResume").value =
    "Alex Rivera — Senior Python & AI Engineer with 5 years of production experience.\n" +
    "- Built multi-agent LLM orchestration systems using LangGraph, LangChain, and OpenAI.\n" +
    "- Designed FastAPI microservices backed by PostgreSQL and SQLite.\n" +
    "- Maintained automated pytest suites, Docker containers, and CI/CD pipelines.";

  el("jobCompany").value = "Stripe";
  el("jobTitle").value = "Senior AI Platform Engineer";
  el("jobLocation").value = "Remote";
  el("jobDescription").value =
    "Stripe is seeking a Senior AI Platform Engineer with 4+ years of Python experience.\n" +
    "- Architect reliable LLM agent workflows using LangGraph and LangChain.\n" +
    "- Build scalable APIs with FastAPI, SQL, and Docker.\n" +
    "- Preferred: automated testing with pytest.";

  showToast("Sample profile & role loaded! Ready to launch.");
}

async function handleResumeFile(file) {
  if (!file) return;
  el("uploadStatusText").textContent = `Parsing ${file.name}...`;
  const formData = new FormData();
  formData.append("file", file);

  const resp = await fetch("/api/upload-resume", { method: "POST", body: formData });
  const data = await resp.json();
  if (!resp.ok) {
    el("uploadStatusText").textContent = data.error || "Upload failed";
    showToast(data.error || "Could not parse resume");
    return;
  }

  el("candResume").value = data.text;
  if (data.detected_skills && data.detected_skills.length > 0) {
    el("candSkills").value = data.detected_skills.join(", ");
  }
  el("uploadStatusText").textContent = `Loaded ${data.filename} (${data.page_count} page(s))`;
  showToast(`Extracted ${data.detected_skills.length} skills from ${data.filename}`);
}

async function runPipeline() {
  const btn = el("runPipelineBtn");
  const label = el("runBtnLabel");
  const feedback = el("runFeedback");
  feedback.classList.add("hidden");

  btn.disabled = true;
  label.textContent = "Preparing your application...";
  setAgentsRunning();

  const selectedOpt = el("savedCandidateSelect").selectedOptions[0];
  let savedId = null;
  if (selectedOpt && selectedOpt.dataset.candidate) {
    const parsed = JSON.parse(selectedOpt.dataset.candidate);
    if (el("candResume").value.trim() === parsed.resume_text.trim()) {
      savedId = parsed.id;
    }
  }

  const payload = {
    candidate: {
      id: savedId,
      full_name: el("candName").value,
      email: el("candEmail").value,
      headline: el("candHeadline").value,
      years_experience: parseFloat(el("candYears").value || "0"),
      location: el("candLocation").value,
      skills: el("candSkills").value,
      resume_text: el("candResume").value,
    },
    job_target: {
      company_name: el("jobCompany").value,
      job_title: el("jobTitle").value,
      job_url: el("jobUrl").value,
      location: el("jobLocation").value,
      job_description: el("jobDescription").value,
    },
    options: {
      force_mock: el("optForceMock").checked,
      mask_pii: el("optMaskPii").checked,
      tone: el("optTone").value,
      max_revisions: parseInt(el("optRevisions").value, 10),
    },
  };

  try {
    const resp = await fetch("/api/pipeline/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();

    if (!resp.ok) {
      setAgentsCompleted(data.completed_steps || []);
      feedback.className = "feedback-box err";
      feedback.textContent = data.error || "Pipeline execution failed.";
      feedback.classList.remove("hidden");
      showToast("Please check required fields or error details.");
      return;
    }

    state.latestRun = data;
    setAgentsCompleted(data.completed_steps);
    renderMatchAndResearch(data.research_report, data.match_result);
    renderDraftsAndAudit(data.generated_documents, data.validation_result);
    await refreshStatusAndLists();

    feedback.className = "feedback-box ok";
    feedback.textContent =
      `Done! Match Score: ${data.match_result.compatibility_score}% • ` +
      `Fact Check: ${data.validation_result.is_valid ? "Verified" : "Needs Review"} • ` +
      `Saved as Application #${data.application ? data.application.id : "N/A"}.`;
    feedback.classList.remove("hidden");
    showToast("Your application package is ready! Check Match & Drafts tabs.");
  } catch (err) {
    setAgentsCompleted([]);
    feedback.className = "feedback-box err";
    feedback.textContent = `Connection error: ${err.message}`;
    feedback.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    label.textContent = "Generate My Application";
  }
}

// --- 6. Render Match & Research ---
function renderMatchAndResearch(report, match) {
  el("matchEmptyState").classList.add("hidden");
  el("matchContent").classList.remove("hidden");

  const score = Number(match.compatibility_score || 0);
  const circ = 2 * Math.PI * 64;
  el("scoreDialArc").style.strokeDashoffset = String(circ * (1 - Math.max(0, Math.min(100, score)) / 100));
  el("scoreValue").textContent = `${score.toFixed(1)}%`;
  el("scoreReadiness").textContent = match.readiness_level;
  el("matchRoleHeading").textContent = `${report.job_title} @ ${report.company_name}`;
  el("matchSummaryText").textContent = match.summary;
  el("matchFormulaText").textContent = match.score_breakdown.formula_explanation;

  const b = match.score_breakdown;
  const barSpecs = [
    ["Required Skills (55%)", b.required_skills_score, "linear-gradient(90deg, #8b5cf6, #6366f1)"],
    ["Preferred Skills (15%)", b.preferred_skills_score, "linear-gradient(90deg, #06b6d4, #14b8a6)"],
    ["Experience Alignment (15%)", b.experience_alignment_score, "linear-gradient(90deg, #10b981, #34d399)"],
    ["Domain Keyword Overlap (15%)", b.domain_keyword_score, "linear-gradient(90deg, #f97316, #fb7185)"],
  ];
  el("breakdownBars").innerHTML = barSpecs
    .map(
      ([lbl, val, bg]) => `
      <div>
        <div class="b-row-head"><span>${escapeHtml(lbl)}</span><strong>${val.toFixed(1)}%</strong></div>
        <div class="b-track"><div class="b-fill" style="width:${val}%; background:${bg};"></div></div>
      </div>`
    )
    .join("");

  el("matchedSkillsPills").innerHTML = (match.matching_skills || []).length
    ? match.matching_skills.map((s) => `<span class="pill pill-match">${escapeHtml(s)}</span>`).join("")
    : '<span class="muted-copy">No direct matches detected.</span>';

  el("missingSkillsPills").innerHTML = (match.missing_skills || []).length
    ? match.missing_skills.map((s) => `<span class="pill pill-miss">${escapeHtml(s)}</span>`).join("")
    : '<span class="muted-copy">All required skills covered.</span>';

  el("strengthsList").innerHTML = (match.strengths || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("");
  el("gapsList").innerHTML = (match.gaps_and_recommendations || []).map((g) => `<li>${escapeHtml(g)}</li>`).join("");

  el("companySummaryText").textContent = report.company_summary;
  el("roleSummaryText").textContent = report.role_summary;
  el("applyDetailsText").textContent = report.application_details;

  const tbody = el("skillEvidenceTable").querySelector("tbody");
  tbody.innerHTML = (match.skill_details || [])
    .map(
      (d) => `
      <tr>
        <td><strong>${escapeHtml(d.skill)}</strong></td>
        <td>${escapeHtml(d.category)}</td>
        <td>${d.matched ? '<span class="pill pill-match">Matched</span>' : '<span class="pill pill-miss">Missing</span>'}</td>
        <td class="muted-copy">${escapeHtml(d.evidence_excerpt || "—")}</td>
      </tr>`
    )
    .join("");

  el("citationsList").innerHTML = (report.citations || []).length
    ? report.citations
        .map(
          (c, i) => `
          <div class="cite-card">
            <div>
              <a href="${escapeHtml(c.url)}" target="_blank" rel="noopener noreferrer">${i + 1}. ${escapeHtml(c.title)}</a>
              <span class="cite-type">${escapeHtml(c.source_type)}</span>
            </div>
            <div class="cite-snippet">${escapeHtml(c.snippet || "")}</div>
          </div>`
        )
        .join("")
    : '<p class="muted-copy">No citations recorded.</p>';
}

// --- 7. Render Drafts & Audit ---
function renderDraftsAndAudit(docs, validation) {
  el("draftsEmptyState").classList.add("hidden");
  el("draftsContent").classList.remove("hidden");

  const banner = el("validationBanner");
  banner.className = `glass-panel validation-banner ${validation.is_valid ? "pass" : "warn"}`;
  banner.innerHTML = `
    <div>
      <span class="panel-kicker ${validation.is_valid ? "kicker-emerald" : "kicker-violet"}">
        ${validation.is_valid ? "VERIFIED AGAINST YOUR RESUME" : "NEEDS YOUR REVIEW"}
      </span>
      <h3>${escapeHtml(validation.summary)}</h3>
      <p class="muted-copy">${escapeHtml(docs.auto_submit_disabled_notice)}</p>
    </div>
    <div style="text-align:right;">
      <div style="font-family:'Space Grotesk',sans-serif; font-size:1.75rem; font-weight:700;">${validation.confidence_score.toFixed(1)}%</div>
      <div class="muted-copy">Confidence Score</div>
    </div>
  `;

  el("coverLetterOut").value = docs.cover_letter || "";
  el("outreachEmailOut").value = docs.recruiter_outreach_email || "";
  el("linkedinNoteOut").value = docs.linkedin_connection_note || "";
  el("talkingPointsList").innerHTML = (docs.key_talking_points || [])
    .map((pt) => `<li>${escapeHtml(pt)}</li>`)
    .join("");

  const alerts = [];
  if ((validation.unsupported_claims || []).length > 0) {
    alerts.push(`<div class="feedback-box err">Unsupported claims flagged: ${validation.unsupported_claims.map((c) => escapeHtml(c.claim)).join("; ")}</div>`);
  }
  if ((validation.citation_issues || []).length > 0) {
    alerts.push(`<div class="feedback-box err">Citation issues: ${validation.citation_issues.map(escapeHtml).join("; ")}</div>`);
  }
  if ((validation.pii_leak_warnings || []).length > 0) {
    alerts.push(`<div class="feedback-box err">PII warnings: ${validation.pii_leak_warnings.map(escapeHtml).join("; ")}</div>`);
  }
  el("auditAlerts").innerHTML = alerts.join("");

  const claimsBody = el("claimsAuditTable").querySelector("tbody");
  const allClaims = [...(validation.verified_claims || []), ...(validation.unsupported_claims || [])];
  claimsBody.innerHTML = allClaims
    .map(
      (c) => `
      <tr>
        <td>${escapeHtml(c.claim)}</td>
        <td>${c.status === "verified" ? '<span class="pill pill-match">Verified</span>' : '<span class="pill pill-miss">Unsupported</span>'}</td>
        <td class="muted-copy">${escapeHtml(c.supporting_evidence || c.note || c.source_reference)}</td>
      </tr>`
    )
    .join("");
}

// --- 8. Render & Manage SQLite Tracker ---
function renderTracker(apps, counts) {
  state.applications = apps;
  const total = Object.values(counts).reduce((acc, v) => acc + v, 0);
  el("kpiTotal").textContent = String(total);
  el("kpiValidated").textContent = String(counts["Validated"] || 0);
  el("kpiApplied").textContent = String(counts["Applied (Manual)"] || 0);
  el("kpiInterviewing").textContent = String(counts["Interviewing"] || 0);

  const tbody = el("trackerTable").querySelector("tbody");
  if (!apps.length) {
    tbody.innerHTML = '<tr><td colspan="8" class="muted-copy">No saved applications found.</td></tr>';
    el("trackerEditor").classList.add("hidden");
    return;
  }

  tbody.innerHTML = apps
    .map(
      (app) => `
      <tr>
        <td>#${app.id}</td>
        <td><strong>${escapeHtml(app.company_name)}</strong></td>
        <td>${escapeHtml(app.job_title)}</td>
        <td>${escapeHtml(app.candidate_name)}</td>
        <td>${Number(app.compatibility_score).toFixed(1)}%</td>
        <td>${app.validation_passed ? '<span class="pill pill-match">PASS</span>' : '<span class="pill pill-miss">REVIEW</span>'}</td>
        <td>${escapeHtml(app.status)}</td>
        <td><button type="button" class="btn btn-glass btn-sm select-app-btn" data-id="${app.id}">Manage</button></td>
      </tr>`
    )
    .join("");

  tbody.querySelectorAll(".select-app-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const appId = parseInt(btn.dataset.id, 10);
      const selected = state.applications.find((a) => a.id === appId);
      if (!selected) return;
      state.selectedTrackerId = appId;
      el("trackerEditorTitle").textContent = `Manage #${selected.id} — ${selected.company_name} (${selected.job_title})`;
      el("trackerEditStatus").value = selected.status;
      el("trackerEditNotes").value = selected.notes || "";
      el("trackerEditor").classList.remove("hidden");
    });
  });
}

// --- 9. Bootstrap ---
document.addEventListener("DOMContentLoaded", async () => {
  initTiltCards();
  initHero3DCanvas();
  initTabs();

  el("fillDemoBtn").addEventListener("click", fillSampleProfileAndRole);
  el("heroQuickDemoBtn").addEventListener("click", () => {
    fillSampleProfileAndRole();
    switchTab("studio");
    el("runPipelineBtn").scrollIntoView({ behavior: "smooth", block: "center" });
  });
  el("heroGoStudioBtn").addEventListener("click", () => {
    switchTab("studio");
    el("candName").scrollIntoView({ behavior: "smooth", block: "center" });
  });

  // Saved candidate autofill
  el("savedCandidateSelect").addEventListener("change", (e) => {
    const opt = e.target.selectedOptions[0];
    if (!opt || !opt.dataset.candidate) return;
    const c = JSON.parse(opt.dataset.candidate);
    el("candName").value = c.full_name || "";
    el("candEmail").value = c.email || "";
    el("candHeadline").value = c.headline || "";
    el("candYears").value = String(c.years_experience ?? 0);
    el("candLocation").value = c.location || "";
    el("candSkills").value = (c.skills || []).join(", ");
    el("candResume").value = c.resume_text || "";
    showToast(`Loaded profile for ${c.full_name}`);
  });

  // Drag-and-drop resume upload
  const dropzone = el("resumeDropzone");
  const fileInput = el("resumeFileInput");
  dropzone.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", (e) => handleResumeFile(e.target.files[0]));
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    handleResumeFile(e.dataTransfer.files[0]);
  });

  el("runPipelineBtn").addEventListener("click", runPipeline);

  // Copy & download helpers
  el("copyCoverBtn").addEventListener("click", async () => {
    await navigator.clipboard.writeText(el("coverLetterOut").value);
    showToast("Cover letter copied to clipboard!");
  });
  el("copyEmailBtn").addEventListener("click", async () => {
    await navigator.clipboard.writeText(el("outreachEmailOut").value);
    showToast("Recruiter email copied to clipboard!");
  });
  el("copyLinkedinBtn").addEventListener("click", async () => {
    await navigator.clipboard.writeText(el("linkedinNoteOut").value);
    showToast("LinkedIn note copied to clipboard!");
  });
  el("downloadCoverBtn").addEventListener("click", () => {
    const blob = new Blob([el("coverLetterOut").value], { type: "text/plain" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "cover_letter.txt";
    a.click();
    URL.revokeObjectURL(a.href);
  });

  // Tracker actions
  el("trackerFilterSelect").addEventListener("change", async (e) => {
    const q = encodeURIComponent(e.target.value);
    const resp = await fetch(`/api/applications?status=${q}`);
    const data = await resp.json();
    renderTracker(data.applications || [], data.status_counts || {});
  });

  el("saveTrackerBtn").addEventListener("click", async () => {
    if (!state.selectedTrackerId) return;
    const resp = await fetch(`/api/applications/${state.selectedTrackerId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        status: el("trackerEditStatus").value,
        notes: el("trackerEditNotes").value,
      }),
    });
    if (resp.ok) {
      showToast("Application status updated!");
      await refreshStatusAndLists();
    }
  });

  el("inspectTrackerBtn").addEventListener("click", async () => {
    if (!state.selectedTrackerId) return;
    const resp = await fetch(`/api/applications/${state.selectedTrackerId}`);
    const data = await resp.json();
    if (!resp.ok) return;
    const app = data.application;
    const report = data.research_report || {
      company_name: app.company_name,
      job_title: app.job_title,
      company_summary: `${app.company_name} saved application record.`,
      role_summary: `${app.job_title} role record.`,
      application_details: "Loaded from saved applications.",
      citations: [],
    };
    renderMatchAndResearch(report, app.match_result);
    renderDraftsAndAudit(app.generated_documents, app.validation_result);
    switchTab("match");
    showToast(`Loaded #${app.id} (${app.company_name}) into viewer`);
  });

  el("deleteTrackerBtn").addEventListener("click", async () => {
    if (!state.selectedTrackerId) return;
    const resp = await fetch(`/api/applications/${state.selectedTrackerId}`, { method: "DELETE" });
    if (resp.ok) {
      state.selectedTrackerId = null;
      el("trackerEditor").classList.add("hidden");
      showToast("Application deleted.");
      await refreshStatusAndLists();
    }
  });

  await refreshStatusAndLists();
});
