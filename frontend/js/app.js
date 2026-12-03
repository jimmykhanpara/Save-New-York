/**
 * Save New York — Main UI Controller (Connected to Modular FastAPI + SQLAlchemy Backend)
 */
(function (ns) {
  let activeTab = "citizen";
  let trackedComplaintId = "CMP-2026-001";

  const STATUS_DISPLAY = {
    Reported: "Report Received",
    Verified: "Verified by Command",
    "Under Review": "Verified by Command",
    Dispatched: "Team Assigned",
    Accepted: "Confirmed by Team",
    "En Route": "On the Way",
    "On Scene": "Arrived at Location",
    "In Progress": "Rescue in Progress",
    Resolved: "Resolved",
    Merged: "Merged",
  };
  function displayStatus(raw) {
    return STATUS_DISPLAY[raw] || raw;
  }

  function statusPillClass(raw) {
    if (raw === "Resolved") return "pill-status-resolved";
    if (raw === "Reported" || !raw) return "pill-status-pending";
    return "pill-status-ongoing";
  }

  const ROLE_DISPLAY = {
    citizen: "Public Citizen",
    coordinator: "Command Coordinator",
    reporter: "Field Observer",
    responder: "Rescue Officer",
  };
  function displayRole(raw) {
    return ROLE_DISPLAY[raw] || raw;
  }

  const ICONS = {
    citizen: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>`,
    board: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/></svg>`,
    personnel: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>`,
    duty: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>`,
    map: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6"/><line x1="8" y1="2" x2="8" y2="18"/><line x1="16" y1="6" x2="16" y2="22"/></svg>`,
    analytics: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>`,
    audit: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>`,
  };

  const NAV_BY_ROLE = {
    citizen: [
      { id: "citizen", title: "Report & Track", desc: "Submit an emergency report, receive a Complaint ID, and follow live rescue progress." },
    ],
    coordinator: [
      { id: "board", title: "Emergency Queue", desc: "Verify incoming reports, review AI priority scores, and assign rescue teams." },
      { id: "personnel", title: "Rescue Teams & Officers", desc: "Live availability, equipment, and radio channels across NYC agencies." },
      { id: "map", title: "Live NYC Map", desc: "Citywide view of active emergencies, resident pins, and rescue team routes." },
      { id: "analytics", title: "Response Analytics", desc: "Incident trends, category distribution, and average dispatch metrics." },
      { id: "audit", title: "Activity Log", desc: "Chronological record of actions taken across the platform." },
      { id: "citizen", title: "Citizen Portal", desc: "Preview the public emergency reporting and tracking portal." },
    ],
    reporter: [
      { id: "board", title: "Verified Field Queue", desc: "Submit verified field observations and update live casualty counts." },
      { id: "map", title: "Live NYC Map", desc: "View active emergencies and rescue teams across NYC boroughs." },
      { id: "citizen", title: "Citizen Portal", desc: "Preview the public emergency reporting portal." },
    ],
    responder: [
      { id: "duty", title: "My Rescue Missions", desc: "Confirm assigned emergencies and update live rescue progress from the field." },
      { id: "map", title: "Live NYC Map", desc: "Emergency locations, resident pins, and team route overview." },
      { id: "citizen", title: "Citizen Portal", desc: "Preview the public emergency reporting portal." },
    ],
  };

  ns.escapeHtml = function (str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  };

  ns.toast = function (message, kind = "") {
    const container = document.getElementById("toast-container");
    const el = document.createElement("div");
    const inferredKind =
      kind ||
      (/alert|critical|error|invalid|fail|denied|conflict|not found|requires/i.test(message)
        ? "alert"
        : /signed in|submitted|approved|dispatched|resolved|updated|saved|reset|registered|merged/i.test(message)
          ? "success"
          : "");
    el.className = `toast${inferredKind ? ` toast-${inferredKind}` : ""}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.classList.add("toast-leaving");
      setTimeout(() => el.remove(), 260);
    }, 3800);
  };

  ns.formatDateTime = function (iso) {
    if (!iso) return "Pending";
    const d = new Date(iso);
    return d.toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  };

  function formatDuration(mins) {
    if (mins < 60) return `${mins}m`;
    return `${Math.floor(mins / 60)}h ${mins % 60}m`;
  }

  function getCitizenStepIndex(status) {
    if (status === "Reported") return 0;
    if (status === "Under Review") return 1;
    if (["Dispatched", "Assigned", "Accepted", "En Route"].includes(status)) return 2;
    if (["In Progress", "On Scene", "Rescue in Progress"].includes(status)) return 3;
    if (status === "Resolved") return 4;
    return 0;
  }

  ns.showCriticalAlert = function (inc) {
    const banner = document.getElementById("critical-banner");
    document.getElementById("critical-banner-text").textContent = `${inc.complaint_id} · ${inc.title} (${inc.borough})`;
    banner.classList.remove("hidden");
    ns.toast(`Critical Escalation: ${inc.title}`);
  };

  function closeMobileSidebar() {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebar-backdrop").classList.add("hidden");
  }

  function closeDrawer() {
    document.getElementById("inspector-drawer").classList.remove("open");
    document.getElementById("inspector-drawer").setAttribute("aria-hidden", "true");
    document.getElementById("drawer-backdrop").classList.add("hidden");
  }

  function switchTab(tabId, renderMapNow = true) {
    activeTab = tabId;
    const role = ns.getCurrentUser().role;
    const navItems = NAV_BY_ROLE[role] || NAV_BY_ROLE.citizen;
    const meta = navItems.find((n) => n.id === tabId) || navItems[0];
    activeTab = meta.id;

    document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === meta.id));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${meta.id}`));
    document.getElementById("page-title").textContent = meta.title;
    document.getElementById("page-desc").textContent = meta.desc;

    document.getElementById("citizen-sos-btn")?.classList.toggle("hidden", meta.id !== "citizen");

    if (renderMapNow && (meta.id === "map" || meta.id === "citizen") && ns.renderMap) ns.renderMap(true);
    closeMobileSidebar();
  }

  function renderSidebarNav() {
    const user = ns.getCurrentUser();
    const isAuthenticated = Boolean(ns.db.token && ns.db.user);
    const items = NAV_BY_ROLE[user.role] || NAV_BY_ROLE.citizen;
    if (!items.some((i) => i.id === activeTab)) activeTab = items[0].id;

    const navEl = document.getElementById("sidebar-nav");
    navEl.innerHTML = items
      .map(
        (item) => `
      <button class="nav-item ${item.id === activeTab ? "active" : ""}" data-tab="${item.id}">
        ${ICONS[item.id] || ""}
        <span>${ns.escapeHtml(item.title)}</span>
      </button>`
      )
      .join("");

    navEl.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    const roleTitle = user.title || "Citizen Portal";
    document.getElementById("sidebar-mode-sub").textContent = roleTitle;
    document.getElementById("active-workspace-name").textContent = roleTitle;
    document.getElementById("simulate-alert-btn").classList.toggle("hidden", user.role !== "coordinator");
    document.getElementById("open-add-unit-btn")?.classList.toggle("hidden", user.role !== "coordinator");
    document.getElementById("logout-btn").classList.toggle("hidden", !isAuthenticated);

    if (!isAuthenticated) {
      document.getElementById("user-avatar").textContent = "IN";
      document.getElementById("user-display").textContent = "Sign in to Save New York";
      document.getElementById("user-role-label").textContent = "Staff & Citizen Access";
    } else {
      const initials = user.full_name
        .split(" ")
        .filter(Boolean)
        .map((p) => p[0])
        .join("")
        .slice(0, 2)
        .toUpperCase();
      document.getElementById("user-avatar").textContent = initials || "US";
      document.getElementById("user-display").textContent = user.full_name;
      document.getElementById("user-role-label").textContent = `${displayRole(user.role)} · Switch account`;
    }
  }

  let refreshPromise = null;
  let refreshQueued = false;

  async function runRefresh() {
    renderSidebarNav();
    switchTab(activeTab, false);

    const filters = {
      q: document.getElementById("filter-search").value.trim(),
      type: document.getElementById("filter-type").value,
      severity: document.getElementById("filter-severity").value,
      status: document.getElementById("filter-status").value,
      department: document.getElementById("filter-department").value,
      borough: document.getElementById("filter-borough").value,
      timeframe: document.getElementById("filter-timeframe").value,
      sort: document.getElementById("filter-sort").value,
      analyticsTimeframe: document.getElementById("analytics-timeframe")?.value || "all",
      auditQ: document.getElementById("audit-search")?.value.trim() || "",
      auditAction: document.getElementById("audit-action-filter")?.value || "",
    };

    try {
      await ns.syncAll(filters);
    } catch (err) {
      ns.toast(err.message);
      renderSidebarNav();
      switchTab(activeTab, false);
      return;
    }

    const portalTask = renderCitizenPortal();
    if (ns.renderMap) ns.renderMap(activeTab === "map" || activeTab === "citizen");
    if (ns.isStaffAuthenticated()) {
      if (ns.db.analytics) renderBoardKPIs(ns.db.analytics.summary);
      renderTable(ns.db.incidents);
      renderPersonnel();
      renderDutyView();
      if (ns.renderAnalytics && ns.db.analytics) ns.renderAnalytics(ns.db.analytics, ns.db.auditLogs);
    }
    await portalTask;
  }

  ns.refreshUI = async function () {
    if (refreshPromise) {
      refreshQueued = true;
      return refreshPromise;
    }
    refreshPromise = (async () => {
      do {
        refreshQueued = false;
        await runRefresh();
      } while (refreshQueued);
    })().finally(() => {
      refreshPromise = null;
    });
    return refreshPromise;
  };

  async function renderCitizenPortal() {
    const resultEl = document.getElementById("tracker-result");
    let target = null;
    try {
      target = await ns.trackComplaint(trackedComplaintId);
    } catch (_) {
      target = null;
    }

    if (!target) {
      resultEl.innerHTML = `<p class="muted">No complaint found for ID <strong>${ns.escapeHtml(trackedComplaintId)}</strong>.</p>`;
    } else {
      const stepIdx = getCitizenStepIndex(target.status);
      const steps = [
        { label: "1. Report Received", sub: ns.formatDateTime(target.reported_at) },
        { label: "2. Verified by Command", sub: target.verified_at ? ns.formatDateTime(target.verified_at) : "Pending" },
        { label: "3. Team Assigned", sub: target.dispatched_at ? ns.formatDateTime(target.dispatched_at) : "Pending" },
        { label: "4. Rescue in Progress", sub: target.on_scene_at ? ns.formatDateTime(target.on_scene_at) : "Pending" },
        { label: "5. Resolved", sub: target.resolved_at ? ns.formatDateTime(target.resolved_at) : "Pending" },
      ];

      resultEl.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; padding-top:8px; border-top:1px solid var(--border);">
          <div>
            <span class="mono-id">${ns.escapeHtml(target.complaint_id)}</span>
            <strong style="display:block; font-size:1rem;">${ns.escapeHtml(target.title)}</strong>
            <span class="muted">${ns.escapeHtml(target.location_text)}, ${ns.escapeHtml(target.borough)}</span>
          </div>
          <span class="pill pill-${target.severity.toLowerCase()}">${ns.escapeHtml(target.severity)}</span>
        </div>

        <div class="h-stepper">
          ${steps
            .map((s, idx) => {
              const cls =
                target.status === "Resolved" || idx < stepIdx
                  ? "done"
                  : idx === stepIdx
                    ? `current ${target.status === "Reported" ? "is-pending" : "is-ongoing"}`
                    : "";
              return `<div class="h-step ${cls}"><span class="h-step-title">${s.label}</span><span class="h-step-sub">${s.sub}</span></div>`;
            })
            .join("")}
        </div>

        <div class="tracker-split">
          <div class="info-box">
            <h4>Assigned Authority &amp; Contact</h4>
            <p class="muted" style="line-height:1.65;">
              <strong>Handling Authority:</strong> ${ns.escapeHtml(target.verifying_authority || "Pending Coordinator Review")}<br/>
              <strong>Department:</strong> ${ns.escapeHtml(target.assigned_department || "Awaiting assignment")}<br/>
              <strong>Official Dispatch Contact:</strong> ${ns.escapeHtml(target.official_contact || "Baxter Ops · (212) 555-0100")}
            </p>
            ${target.status === "Resolved" ? `<p style="margin:8px 0 0; font-size:0.82rem; color:var(--success);"><strong>Resolution:</strong> ${ns.escapeHtml(target.resolution_notes)}</p>` : ""}
          </div>
          <div class="info-box">
            <h4>Response Timestamps</h4>
            <div class="meta-grid">
              <div class="meta-cell"><span>Report Submitted</span><strong>${ns.formatDateTime(target.reported_at)}</strong></div>
              <div class="meta-cell"><span>Team Assigned <small class="meta-hint">(by Command)</small></span><strong>${ns.formatDateTime(target.dispatched_at)}</strong></div>
              <div class="meta-cell"><span>Confirmed by Team</span><strong>${ns.formatDateTime(target.accepted_at)}</strong></div>
              <div class="meta-cell"><span>Team Arrived</span><strong>${ns.formatDateTime(target.on_scene_at)}</strong></div>
              <div class="meta-cell"><span>Resolved</span><strong>${ns.formatDateTime(target.resolved_at)}</strong></div>
              <div class="meta-cell"><span>${target.status === "Resolved" ? "Total Response Time" : "Waiting Time"}</span><strong>${formatDuration(target.waiting_minutes)}</strong></div>
            </div>
          </div>
        </div>
      `;
    }

    const tbody = document.getElementById("public-overview-tbody");
    tbody.innerHTML = ns.db.incidents
      .map(
        (i) => `
      <tr data-track-id="${ns.escapeHtml(i.complaint_id)}">
        <td><span class="mono-id">${ns.escapeHtml(i.complaint_id)}</span></td>
        <td><span class="inc-title">${ns.escapeHtml(i.title)}</span><span class="inc-sub">${ns.escapeHtml(i.incident_type)}</span></td>
        <td>${ns.escapeHtml(i.borough)}</td>
        <td><span class="pill pill-${i.severity.toLowerCase()}">${ns.escapeHtml(i.severity)}</span></td>
        <td><span class="pill ${statusPillClass(i.status)}">${displayStatus(i.status)}</span></td>
        <td><span class="muted">${ns.formatDateTime(i.reported_at)}</span></td>
      </tr>`
      )
      .join("");

    tbody.querySelectorAll("[data-track-id]").forEach((row) => {
      row.addEventListener("click", () => {
        trackedComplaintId = row.dataset.trackId;
        document.getElementById("track-input").value = trackedComplaintId;
        renderCitizenPortal();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });

    renderRecentlyAdded();
  }

  function renderRecentlyAdded() {
    const grid = document.getElementById("recent-reports-grid");
    if (!grid) return;
    const myIds = ns.getMySubmissions ? ns.getMySubmissions() : [];
    const sorted = [...(ns.db.incidents || [])]
      .sort((a, b) => new Date(b.reported_at).getTime() - new Date(a.reported_at).getTime())
      .slice(0, 6);

    if (!sorted.length) {
      grid.innerHTML = `<p class="muted">No recently added reports yet. Use the red alert button to submit one.</p>`;
      return;
    }

    grid.innerHTML = sorted
      .map((inc) => {
        const isMine = myIds.includes(inc.complaint_id);
        const teamBadge = inc.assigned_unit_name
          ? `<span class="inc-sub"><strong>Assigned Team:</strong> ${ns.escapeHtml(inc.assigned_unit_name)}</span>`
          : `<span class="inc-sub">Waiting for team assignment</span>`;
        return `
          <article class="recent-card ${isMine ? "is-mine" : ""}">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
              <span class="mono-id">${ns.escapeHtml(inc.complaint_id)}</span>
              <div style="display:flex; align-items:center; gap:6px;">
                ${isMine ? `<span class="badge-you">Your Report</span>` : ""}
                <span class="pill pill-${inc.severity.toLowerCase()}">${ns.escapeHtml(inc.severity)}</span>
              </div>
            </div>
            <strong style="font-size:0.9rem;">${ns.escapeHtml(inc.title)}</strong>
            <span class="inc-sub"><strong>Reported By:</strong> ${ns.escapeHtml(inc.reporter_name || "Citizen Report")} · ${ns.escapeHtml(inc.location_text)}, ${ns.escapeHtml(inc.borough)}</span>
            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
              <span class="pill ${statusPillClass(inc.status)}">${displayStatus(inc.status)}</span>
              ${teamBadge}
            </div>
            <div style="display:flex; gap:6px; margin-top:4px;">
              <button type="button" class="btn btn-secondary btn-sm recent-track-btn" data-cid="${ns.escapeHtml(inc.complaint_id)}">Track Live</button>
              <button type="button" class="btn btn-ghost btn-sm recent-map-btn" data-cid="${ns.escapeHtml(inc.complaint_id)}">Show on Map</button>
            </div>
          </article>
        `;
      })
      .join("");

    grid.querySelectorAll(".recent-track-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        trackedComplaintId = btn.dataset.cid;
        document.getElementById("track-input").value = trackedComplaintId;
        renderCitizenPortal();
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });

    grid.querySelectorAll(".recent-map-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (ns.focusMapOnComplaint) ns.focusMapOnComplaint(btn.dataset.cid);
      });
    });
  }

  function renderBoardKPIs(s) {
    document.getElementById("board-kpis").innerHTML = `
      <div class="metric-cell"><span>Active Emergencies</span><strong>${s.active_incidents}</strong></div>
      <div class="metric-cell"><span>Critical Alerts</span><strong style="color:var(--critical);">${s.critical_active}</strong></div>
      <div class="metric-cell"><span>Available Teams</span><strong>${s.personnel.available}</strong></div>
      <div class="metric-cell"><span>Avg Assignment Time</span><strong>${s.avg_dispatch_mins}m</strong></div>
    `;
  }

  function renderTable(incidents) {
    const tbody = document.getElementById("incident-tbody");
    if (!incidents.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="muted" style="text-align:center; padding:32px;">No incidents match the selected filters.</td></tr>`;
      return;
    }
    tbody.innerHTML = incidents
      .map((inc) => {
        const waitWarn = inc.status !== "Resolved" && inc.waiting_minutes >= 15 && (inc.severity === "Critical" || inc.severity === "High");
        const unit = inc.assigned_unit
          ? `<span class="inc-title" style="font-size:0.8rem;">${ns.escapeHtml(inc.assigned_unit.name)}</span><span class="inc-sub">${ns.escapeHtml(inc.assigned_department)} · ${inc.assigned_unit.team_size} crew</span>`
          : `<span class="muted">Unassigned</span>`;

        return `
          <tr data-open-incident="${inc.id}">
            <td><span class="mono-id">${ns.escapeHtml(inc.complaint_id)}</span></td>
            <td>
              <span class="inc-title">${ns.escapeHtml(inc.title)}</span>
              <span class="inc-sub">${ns.escapeHtml(inc.incident_type)} · ${ns.escapeHtml(inc.location_text)}, ${ns.escapeHtml(inc.borough)}</span>
            </td>
            <td>
              <span class="inc-title" style="font-size:0.79rem;">${ns.formatDateTime(inc.reported_at)}</span>
              <span class="inc-sub ${waitWarn ? "wait-warn" : ""}">Wait: ${formatDuration(inc.waiting_minutes)}</span>
            </td>
            <td><span class="pill pill-${inc.severity.toLowerCase()}">${ns.escapeHtml(inc.severity)}</span></td>
            <td><span class="score-num">${inc.priority_score}</span></td>
            <td><span class="pill ${statusPillClass(inc.status)}">${displayStatus(inc.status)}</span></td>
            <td>${unit}</td>
          </tr>
        `;
      })
      .join("");

    tbody.querySelectorAll("[data-open-incident]").forEach((row) => {
      row.addEventListener("click", () => ns.openIncidentDetail(Number(row.dataset.openIncident)));
    });
  }

  function renderPersonnel() {
    if (!ns.db.analytics) return;
    const p = ns.db.analytics.summary.personnel;
    const role = ns.getCurrentUser().role;
    const canManage = role === "coordinator" || role === "responder";

    document.getElementById("personnel-kpis").innerHTML = `
      <div class="metric-cell"><span>Available Now</span><strong>${p.available}</strong></div>
      <div class="metric-cell"><span>On Active Rescue</span><strong>${p.on_operation}</strong></div>
      <div class="metric-cell"><span>Assigned / On the Way</span><strong>${p.en_route}</strong></div>
      <div class="metric-cell"><span>Off Duty / On Leave</span><strong>${p.on_leave}</strong></div>
    `;

    const tbody = document.getElementById("personnel-tbody");
    tbody.innerHTML = ns.db.personnel
      .map((person) => {
        const inc = person.active_incident_id ? ns.db.incidents.find((i) => i.id === person.active_incident_id) : null;
        const pillCls = person.status === "Available" ? "pill-success" : person.status === "On Leave" ? "pill-neutral" : "pill-high";
        const statuses = ["Available", "Assigned", "En Route", "On Scene", "On Operation", "On Leave"];
        const actionCell = canManage
          ? `<select class="inline-select personnel-status-select" data-person-id="${person.id}" aria-label="Change status for ${ns.escapeHtml(person.name)}">
              ${statuses.map((st) => `<option value="${st}" ${st === person.status ? "selected" : ""}>${st}</option>`).join("")}
            </select>`
          : `<span class="muted">View only</span>`;

        return `
          <tr>
            <td><strong>${ns.escapeHtml(person.name)}</strong><span class="inc-sub">${ns.escapeHtml(person.role_type)}</span></td>
            <td>${ns.escapeHtml(person.department)}</td>
            <td><span class="inc-title" style="font-size:0.8rem;">${person.team_size} Personnel</span><span class="inc-sub">${ns.escapeHtml(person.vehicle)}</span></td>
            <td><span class="mono-id">${ns.escapeHtml(person.radio_channel)}</span></td>
            <td>${ns.escapeHtml(person.borough)}</td>
            <td><span class="pill ${pillCls}">${ns.escapeHtml(person.status)}</span></td>
            <td>${inc ? `${ns.escapeHtml(inc.complaint_id)} · ${ns.escapeHtml(inc.title)}` : `<span class="muted">None</span>`}</td>
            <td>${actionCell}</td>
          </tr>
        `;
      })
      .join("");

    tbody.querySelectorAll(".personnel-status-select").forEach((sel) => {
      sel.addEventListener("change", async () => {
        const personId = Number(sel.dataset.personId);
        try {
          await ns.updatePersonnelStatus(personId, sel.value);
          ns.toast(`Unit readiness updated to ${sel.value}.`);
          await ns.refreshUI();
        } catch (err) {
          ns.toast(err.message);
          await ns.refreshUI();
        }
      });
    });
  }

  function renderDutyView() {
    const unitBar = document.getElementById("duty-unit-bar");
    const container = document.getElementById("duty-list");
    const user = ns.getCurrentUser();

    if (unitBar) {
      const myUnit = user.personnel_id ? ns.db.personnel.find((p) => p.id === user.personnel_id) : null;
      if (myUnit) {
        const nextToggle = myUnit.status === "Available" ? "On Leave" : myUnit.status === "On Leave" ? "Available" : null;
        unitBar.innerHTML = `
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
            <div>
              <strong>${ns.escapeHtml(myUnit.name)}</strong> · <span class="muted">${ns.escapeHtml(myUnit.department)} · ${ns.escapeHtml(myUnit.vehicle)} · Radio <code>${ns.escapeHtml(myUnit.radio_channel)}</code></span>
            </div>
            <div style="display:flex; align-items:center; gap:10px;">
              <span class="pill ${myUnit.status === "Available" ? "pill-success" : "pill-high"}">${ns.escapeHtml(myUnit.status)}</span>
              ${nextToggle ? `<button class="btn btn-secondary btn-sm" id="toggle-my-unit-btn" data-next="${nextToggle}">Mark ${nextToggle}</button>` : ""}
            </div>
          </div>`;
        document.getElementById("toggle-my-unit-btn")?.addEventListener("click", async (e) => {
          try {
            await ns.updatePersonnelStatus(myUnit.id, e.currentTarget.dataset.next);
            ns.toast(`Unit status changed to ${e.currentTarget.dataset.next}.`);
            await ns.refreshUI();
          } catch (err) {
            ns.toast(err.message);
          }
        });
      } else {
        unitBar.innerHTML = `<p class="muted">Active assignments across all NYC field units. Select any mission step to update live dispatch state.</p>`;
      }
    }

    const active = ns.db.incidents
      .filter((i) => i.status !== "Resolved" && i.assigned_personnel_id)
      .sort((a, b) => {
        const aMine = user.personnel_id && a.assigned_personnel_id === user.personnel_id ? 1 : 0;
        const bMine = user.personnel_id && b.assigned_personnel_id === user.personnel_id ? 1 : 0;
        return bMine - aMine || b.priority_score - a.priority_score;
      });

    if (!active.length) {
      container.innerHTML = `<div class="card panel"><p class="muted">No active field assignments right now.</p></div>`;
      return;
    }

    const chain = ["Dispatched", "Accepted", "En Route", "On Scene", "In Progress", "Resolved"];
    container.innerHTML = active
      .map((inc) => {
        const curIdx = chain.indexOf(inc.status);
        const unit = inc.assigned_unit;
        const isMyUnit = user.personnel_id && inc.assigned_personnel_id === user.personnel_id;
        return `
          <article class="duty-card">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
              <span class="mono-id">${ns.escapeHtml(inc.complaint_id)} · Wait: ${formatDuration(inc.waiting_minutes)}${isMyUnit ? " · YOUR UNIT" : ""}</span>
              <span class="pill pill-${inc.severity.toLowerCase()}">${ns.escapeHtml(inc.severity)}</span>
            </div>
            <div>
              <strong style="font-size:0.96rem;">${ns.escapeHtml(inc.title)}</strong>
              <p class="muted">${ns.escapeHtml(inc.location_text)}, ${ns.escapeHtml(inc.borough)}</p>
            </div>
            <div class="meta-grid">
              <div class="meta-cell"><span>Team &amp; Radio</span><strong>${unit ? `${ns.escapeHtml(unit.name)} (${unit.radio_channel})` : "Unassigned"}</strong></div>
              <div class="meta-cell"><span>Team Assigned</span><strong>${ns.formatDateTime(inc.dispatched_at)}</strong></div>
              <div class="meta-cell"><span>Confirmed by Team</span><strong>${ns.formatDateTime(inc.accepted_at)}</strong></div>
            </div>
            <p style="margin:0; font-size:0.84rem; color:var(--text-secondary);">${ns.escapeHtml(inc.description)}</p>
            <div class="status-chain">
              ${chain
                .map((st, idx) => {
                  const isCurrent = st === inc.status;
                  const isNext = idx === curIdx + 1;
                  const btnCls = st === "Resolved" ? "btn-resolved" : isCurrent ? "btn-ongoing" : isNext ? "btn-secondary" : "btn-ghost";
                  return `<button class="btn btn-sm ${btnCls} duty-step-btn" data-id="${inc.id}" data-status="${st}">${displayStatus(st)}</button>`;
                })
                .join("")}
            </div>
            <div style="display:flex; gap:8px;">
              <input class="duty-note-input" data-id="${inc.id}" placeholder="Field update / completion note..." style="flex:1; padding:6px 10px; border:1px solid var(--border); border-radius:6px; font-size:0.82rem;" />
              <button class="btn btn-secondary btn-sm duty-add-note-btn" data-id="${inc.id}">Log Note</button>
              <button class="btn btn-secondary btn-sm" data-open-incident="${inc.id}">Inspect</button>
            </div>
          </article>
        `;
      })
      .join("");

    container.querySelectorAll(".duty-step-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.dataset.id);
        const noteInput = container.querySelector(`.duty-note-input[data-id="${id}"]`);
        try {
          await ns.updateFieldStatus(id, btn.dataset.status, noteInput ? noteInput.value.trim() : "");
          ns.toast(`Field status updated to ${displayStatus(btn.dataset.status)}.`);
          await ns.refreshUI();
        } catch (err) {
          ns.toast(err.message);
        }
      });
    });

    container.querySelectorAll(".duty-add-note-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.dataset.id);
        const noteInput = container.querySelector(`.duty-note-input[data-id="${id}"]`);
        const text = noteInput ? noteInput.value.trim() : "";
        if (!text) {
          ns.toast("Enter a field note first.");
          return;
        }
        try {
          await ns.addIncidentNote(id, text);
          ns.toast("Field note saved to incident timeline.");
          await ns.refreshUI();
        } catch (err) {
          ns.toast(err.message);
        }
      });
    });

    container.querySelectorAll("[data-open-incident]").forEach((btn) => {
      btn.addEventListener("click", () => ns.openIncidentDetail(Number(btn.dataset.openIncident)));
    });
  }

  ns.openIncidentDetail = async function (incId) {
    let inc;
    try {
      inc = await ns.getIncidentDetail(incId);
    } catch (err) {
      ns.toast(err.message);
      return;
    }

    const drawer = document.getElementById("inspector-drawer");
    const body = document.getElementById("detail-body");
    document.getElementById("detail-id").textContent = `${inc.complaint_id} · ${inc.incident_type} · ${inc.source_type}`;
    document.getElementById("detail-title").textContent = inc.title;

    const role = ns.getCurrentUser().role;
    const isCoord = role === "coordinator";
    const isReporter = role === "reporter";
    const isResponder = role === "responder";
    const ai = inc.ai_assessment;
    const dups = inc.potential_duplicates || [];
    const unit = inc.assigned_unit;

    const timestampsHtml = `
      <div class="meta-grid">
        <div class="meta-cell"><span>Report Submitted</span><strong>${ns.formatDateTime(inc.reported_at)}</strong></div>
        <div class="meta-cell"><span>Team Assigned <small class="meta-hint">(Command)</small></span><strong>${ns.formatDateTime(inc.dispatched_at)}</strong></div>
        <div class="meta-cell"><span>Confirmed by Team</span><strong>${ns.formatDateTime(inc.accepted_at)}</strong></div>
        <div class="meta-cell"><span>Team Arrived</span><strong>${ns.formatDateTime(inc.on_scene_at)}</strong></div>
        <div class="meta-cell"><span>Resolved</span><strong>${ns.formatDateTime(inc.resolved_at)}</strong></div>
        <div class="meta-cell"><span>${inc.status === "Resolved" ? "Total Response Time" : "Waiting Time"}</span><strong>${formatDuration(inc.waiting_minutes)}</strong></div>
      </div>
    `;

    const authorityHtml = `
      <div class="info-box">
        <h4>Authority &amp; Rescue Team</h4>
        <p class="muted" style="line-height:1.65;">
          <strong>Reporter:</strong> ${ns.escapeHtml(inc.reporter_name)} (${ns.escapeHtml(inc.source_type)})<br/>
          <strong>Handling Authority:</strong> ${ns.escapeHtml(inc.verifying_authority || "Pending Coordinator Review")}<br/>
          <strong>Department:</strong> ${ns.escapeHtml(inc.assigned_department || "Unassigned")}<br/>
          <strong>Rescue Unit:</strong> ${unit ? `${ns.escapeHtml(unit.name)} · ${unit.team_size} crew · ${ns.escapeHtml(unit.vehicle)} · ${ns.escapeHtml(unit.radio_channel)}` : "No unit assigned"}<br/>
          <strong>Dispatch Contact:</strong> ${ns.escapeHtml(inc.official_contact || "Baxter Ops · (212) 555-0100")}
        </p>
      </div>
    `;

    const aiBox = isCoord
      ? `
      <div class="ai-box">
        <div class="ai-header">
          <strong style="font-size:0.82rem; color:var(--primary);">AI Threat Assessment (Rule-Scored)</strong>
          <span class="pill pill-${ai.suggestedSeverity.toLowerCase()}">${ai.suggestedSeverity} · ${ai.score}/100</span>
        </div>
        <ul class="ai-recs">${ai.recommendations.map((r) => `<li>${ns.escapeHtml(r)}</li>`).join("")}</ul>
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
          <span class="muted">Coordinator approves final decision.</span>
          <button class="btn btn-secondary btn-sm" id="approve-ai-btn">Approve ${ai.suggestedSeverity}</button>
        </div>
      </div>`
      : "";

    const availableUnits = ns.db.personnel.filter((p) => p.status === "Available" || p.id === inc.assigned_personnel_id);
    const busyUnits = ns.db.personnel.filter((p) => p.status !== "Available" && p.id !== inc.assigned_personnel_id);
    const selectedUnit = availableUnits.find((u) => u.id === inc.assigned_personnel_id) || availableUnits[0] || null;
    const initialDept = inc.assigned_department || (selectedUnit ? selectedUnit.department : "Fire");
    const coordControls =
      isCoord && inc.status !== "Resolved"
        ? `
        <div class="info-box">
          <h4>Triage &amp; Dispatch</h4>
          <div class="form-grid">
            <div class="form-group">
              <label>Severity</label>
              <select id="triage-sev">
                ${["Critical", "High", "Medium", "Low"].map((s) => `<option value="${s}" ${s === inc.severity ? "selected" : ""}>${s}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label>People Affected</label>
              <input id="triage-people" type="number" min="1" value="${inc.people_affected}" />
            </div>
          </div>
          <div class="modal-actions" style="margin-top:8px;">
            <button class="btn ${inc.status === "Reported" ? "btn-pending" : "btn-secondary"} btn-sm" id="save-triage-btn">${inc.status === "Reported" ? "Approve & Verify" : "Verify & Save"}</button>
          </div>
          <div class="form-grid" style="margin-top:12px; padding-top:12px; border-top:1px solid var(--border);">
            <div class="form-group">
              <label>Department</label>
              <select id="assign-dept">
                ${["Fire", "Medical", "Police", "Disaster Response"].map((d) => `<option value="${d}" ${d === initialDept ? "selected" : ""}>${d}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label>Available Unit</label>
              <select id="assign-unit">
                ${availableUnits.length
                  ? availableUnits.map((u) => `<option value="${u.id}" data-dept="${ns.escapeHtml(u.department)}" ${selectedUnit && u.id === selectedUnit.id ? "selected" : ""}>${ns.escapeHtml(u.name)} (${ns.escapeHtml(u.department)})</option>`).join("")
                  : `<option value="">No available units</option>`}
                ${busyUnits.length
                  ? `<optgroup label="Currently Busy / Off Duty">${busyUnits.map((u) => `<option value="" disabled>${ns.escapeHtml(u.name)} — ${ns.escapeHtml(u.status)}</option>`).join("")}</optgroup>`
                  : ""}
              </select>
            </div>
          </div>
          <div class="modal-actions" style="margin-top:8px;">
            <button class="btn btn-primary btn-sm" id="assign-unit-btn" ${availableUnits.length ? "" : "disabled"}>Assign &amp; Dispatch</button>
          </div>
        </div>`
        : "";

    const reporterEditBox =
      (isReporter || isCoord) && inc.status !== "Resolved"
        ? `
        <div class="info-box">
          <h4>Update Field Situation Report</h4>
          <div class="form-grid">
            <div class="form-group">
              <label>People Affected</label>
              <input id="edit-affected" type="number" min="1" value="${inc.people_affected}" />
            </div>
            <div class="form-group">
              <label>Potential Injuries</label>
              <input id="edit-injuries" type="number" min="0" value="${inc.potential_injuries || 0}" />
            </div>
            <div class="form-group full">
              <label>Field Situation Description</label>
              <textarea id="edit-desc" rows="2">${ns.escapeHtml(inc.description)}</textarea>
            </div>
          </div>
          <div class="modal-actions" style="margin-top:8px;">
            <button class="btn btn-secondary btn-sm" id="save-field-edit-btn">Save Field Update</button>
          </div>
        </div>`
        : "";

    const responderControls =
      (isResponder || isCoord) && inc.assigned_personnel_id && inc.status !== "Resolved"
        ? `
        <div class="info-box">
          <h4>Field Dispatch Progress</h4>
          <div style="display:flex; flex-wrap:wrap; gap:6px; margin-bottom:8px;">
            ${["Accepted", "En Route", "On Scene", "In Progress", "Resolved"]
              .map((st) => `<button class="btn btn-sm ${st === "Resolved" ? "btn-resolved" : st === inc.status ? "btn-ongoing" : "btn-secondary"} drawer-status-btn" data-status="${st}">${displayStatus(st)}</button>`)
              .join("")}
          </div>
          <div style="display:flex; gap:8px;">
            <input id="drawer-ops-note" placeholder="Add field update or resolution note..." style="flex:1; padding:6px 10px; border:1px solid var(--border); border-radius:6px; font-size:0.82rem;" />
            <button class="btn btn-secondary btn-sm" id="drawer-post-note-btn">Post Note</button>
          </div>
        </div>`
        : "";

    const dupSection =
      isCoord && dups.length && inc.status !== "Resolved"
        ? `
        <div class="info-box" style="background:var(--medium-bg); border-color:#fde68a;">
          <h4>Potential Duplicates (${dups.length})</h4>
          ${dups
            .map(
              (d) => `
            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-top:6px;">
              <span style="font-size:0.82rem;">${ns.escapeHtml(d.complaint_id)} · ${ns.escapeHtml(d.title)} (${d.distance_km}km)</span>
              <button class="btn btn-secondary btn-sm merge-btn" data-source="${d.id}">Merge</button>
            </div>`
            )
            .join("")}
        </div>`
        : "";

    const logsHtml = (inc.logs || [])
      .map((l) => `<li class="log-item"><strong>${ns.escapeHtml(l.action)}</strong> · ${ns.escapeHtml(l.actor_name)} — ${ns.escapeHtml(l.details)} <span class="muted">(${ns.formatDateTime(l.created_at)})</span></li>`)
      .join("");

    const mediaHtml = inc.media_url
      ? inc.media_url.match(/\.(mp4|webm|mov)$/i)
        ? `<video class="media-preview" controls src="${ns.escapeHtml(inc.media_url)}"></video>`
        : `<img class="media-preview" alt="Submitted emergency evidence" src="${ns.escapeHtml(inc.media_url)}" />`
      : "";

    body.innerHTML = `
      <div style="display:flex; flex-wrap:wrap; gap:8px; align-items:center;">
        <span class="pill pill-${inc.severity.toLowerCase()}">${ns.escapeHtml(inc.severity)}</span>
        <span class="pill ${statusPillClass(inc.status)}">${displayStatus(inc.status)}</span>
        <span class="pill pill-neutral">Score: <strong class="score-num">${inc.priority_score}</strong></span>
      </div>
      <p style="margin:0; font-size:0.86rem; color:var(--text-secondary);">${ns.escapeHtml(inc.description)}</p>
      <p class="muted">${ns.escapeHtml(inc.location_text)}, ${ns.escapeHtml(inc.borough)} · ${inc.people_affected} affected · ${inc.potential_injuries || 0} potential injuries</p>
      ${mediaHtml}
      ${timestampsHtml}
      ${authorityHtml}
      ${aiBox}
      ${coordControls}
      ${reporterEditBox}
      ${responderControls}
      ${dupSection}
      <div>
        <h4 style="margin:0 0 8px; font-size:0.82rem;">Incident Timeline &amp; Logs</h4>
        <ul class="log-list">${logsHtml}</ul>
      </div>
    `;

    drawer.classList.add("open");
    drawer.setAttribute("aria-hidden", "false");
    document.getElementById("drawer-backdrop").classList.remove("hidden");

    document.getElementById("approve-ai-btn")?.addEventListener("click", async () => {
      try {
        await ns.verifyAndTriage(incId, ai.suggestedSeverity, inc.people_affected, true);
        ns.toast(`Approved AI severity (${ai.suggestedSeverity}).`);
        closeDrawer();
        await ns.refreshUI();
      } catch (err) {
        ns.toast(err.message);
      }
    });

    document.getElementById("save-triage-btn")?.addEventListener("click", async () => {
      try {
        await ns.verifyAndTriage(incId, document.getElementById("triage-sev").value, document.getElementById("triage-people").value, true);
        ns.toast("Incident verified and triaged.");
        closeDrawer();
        await ns.refreshUI();
      } catch (err) {
        ns.toast(err.message);
      }
    });

    document.getElementById("assign-unit")?.addEventListener("change", (e) => {
      const opt = e.target.selectedOptions[0];
      const unitDept = opt?.dataset?.dept;
      const deptSelect = document.getElementById("assign-dept");
      if (unitDept && deptSelect) deptSelect.value = unitDept;
    });

    document.getElementById("assign-unit-btn")?.addEventListener("click", async () => {
      const unitId = Number(document.getElementById("assign-unit").value);
      if (!unitId) {
        ns.toast("Select an available rescue unit first.");
        return;
      }
      const dept = document.getElementById("assign-dept").value;
      try {
        await ns.assignPersonnel(incId, unitId, dept);
        ns.toast("Commander / unit dispatched.");
        closeDrawer();
        await ns.refreshUI();
      } catch (err) {
        ns.toast(err.message);
      }
    });

    document.getElementById("save-field-edit-btn")?.addEventListener("click", async () => {
      try {
        await ns.updateIncidentDetails(incId, {
          people_affected: Number(document.getElementById("edit-affected").value),
          potential_injuries: Number(document.getElementById("edit-injuries").value),
          description: document.getElementById("edit-desc").value,
        });
        ns.toast("Field situation updated.");
        await ns.openIncidentDetail(incId);
        await ns.refreshUI();
      } catch (err) {
        ns.toast(err.message);
      }
    });

    document.querySelectorAll(".drawer-status-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const note = document.getElementById("drawer-ops-note")?.value.trim() || "";
        try {
          await ns.updateFieldStatus(incId, btn.dataset.status, note);
          ns.toast(`Status updated to ${displayStatus(btn.dataset.status)}.`);
          await ns.openIncidentDetail(incId);
          await ns.refreshUI();
        } catch (err) {
          ns.toast(err.message);
        }
      });
    });

    document.getElementById("drawer-post-note-btn")?.addEventListener("click", async () => {
      const note = document.getElementById("drawer-ops-note")?.value.trim() || "";
      if (!note) {
        ns.toast("Enter a note first.");
        return;
      }
      try {
        await ns.addIncidentNote(incId, note);
        ns.toast("Note added to timeline.");
        await ns.openIncidentDetail(incId);
        await ns.refreshUI();
      } catch (err) {
        ns.toast(err.message);
      }
    });

    document.querySelectorAll(".merge-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await ns.mergeIncidents(incId, Number(btn.dataset.source));
          ns.toast("Duplicate report merged.");
          closeDrawer();
          await ns.refreshUI();
        } catch (err) {
          ns.toast(err.message);
        }
      });
    });
  };

  function setAuthError(msg) {
    const el = document.getElementById("auth-error");
    if (!msg) {
      el.textContent = "";
      el.classList.add("hidden");
    } else {
      el.textContent = msg;
      el.classList.remove("hidden");
    }
  }

  function syncRegPinVisibility() {
    const role = document.getElementById("reg-role")?.value || "citizen";
    const pinGroup = document.getElementById("reg-pin-group");
    const pinInput = document.getElementById("reg-pin");
    const needsPin = role !== "citizen";
    if (pinGroup) pinGroup.classList.toggle("hidden", !needsPin);
    if (pinInput) {
      pinInput.required = needsPin;
      if (!needsPin) pinInput.value = "";
    }
  }

  const EYE_OPEN_SVG = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/></svg>`;
  const EYE_OFF_SVG = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17.94 17.94A10.94 10.94 0 0 1 12 19c-7 0-11-7-11-7a21.8 21.8 0 0 1 5.06-5.94"/><path d="M9.9 4.24A10.94 10.94 0 0 1 12 4c7 0 11 7 11 7a21.77 21.77 0 0 1-2.16 3.19"/><line x1="1" y1="1" x2="23" y2="23"/></svg>`;

  function setPwToggleState(btn, input, isVisible) {
    input.type = isVisible ? "text" : "password";
    btn.innerHTML = isVisible ? EYE_OFF_SVG : EYE_OPEN_SVG;
    btn.setAttribute("aria-pressed", String(isVisible));
    const kind = input.id.includes("pin") ? "PIN" : "password";
    btn.setAttribute("aria-label", isVisible ? `Hide ${kind}` : `Show ${kind}`);
  }

  function resetPasswordVisibility() {
    document.querySelectorAll("[data-toggle-pw]").forEach((btn) => {
      const input = document.getElementById(btn.dataset.togglePw);
      if (input) setPwToggleState(btn, input, false);
    });
  }

  function switchAuthTab(tabName) {
    setAuthError("");
    resetPasswordVisibility();
    document.querySelectorAll(".auth-tab").forEach((b) => b.classList.toggle("active", b.dataset.authTab === tabName));
    const loginForm = document.getElementById("login-form");
    const regForm = document.getElementById("register-form");
    const oauthForm = document.getElementById("oauth-connect-form");
    oauthForm?.classList.add("hidden");
    loginForm.classList.toggle("hidden", tabName !== "signin");
    regForm.classList.toggle("hidden", tabName !== "register");
    if (tabName === "register") syncRegPinVisibility();
    const activeForm = tabName === "signin" ? loginForm : regForm;
    activeForm.classList.remove("auth-tab-enter");
    void activeForm.offsetWidth;
    activeForm.classList.add("auth-tab-enter");
  }

  async function completeAuthSuccess(user) {
    resetPasswordVisibility();
    document.getElementById("auth-dialog").close();
    const items = NAV_BY_ROLE[user.role] || NAV_BY_ROLE.citizen;
    activeTab = items[0].id;
    ns.toast(`Signed in as ${user.full_name} (${displayRole(user.role)})`);
    await ns.refreshUI();
  }

  function applyTheme(theme) {
    const isDark = theme === "dark";
    document.documentElement.setAttribute("data-theme", isDark ? "dark" : "light");
    const btn = document.getElementById("theme-toggle-btn");
    const svg = document.getElementById("theme-icon-svg");
    if (btn) btn.title = isDark ? "Switch to light mode" : "Switch to dark mode";
    if (svg) {
      svg.innerHTML = isDark
        ? `<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>`
        : `<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>`;
    }
    requestAnimationFrame(() => {
      if (ns.setMapTheme) ns.setMapTheme(isDark ? "dark" : "light");
    });
  }

  document.addEventListener("DOMContentLoaded", async () => {
    const savedTheme = localStorage.getItem("savenyc_theme") || "light";
    applyTheme(savedTheme);
    document.getElementById("theme-toggle-btn")?.addEventListener("click", () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      localStorage.setItem("savenyc_theme", next);
      applyTheme(next);
    });

    document.getElementById("mobile-menu-btn").addEventListener("click", () => {
      document.getElementById("sidebar").classList.toggle("open");
      document.getElementById("sidebar-backdrop").classList.toggle("hidden");
    });
    document.getElementById("sidebar-backdrop").addEventListener("click", closeMobileSidebar);

    document.getElementById("close-drawer-btn").addEventListener("click", closeDrawer);
    document.getElementById("drawer-backdrop").addEventListener("click", closeDrawer);

    document.getElementById("clear-filters-btn").addEventListener("click", () => {
      ["filter-search", "filter-type", "filter-severity", "filter-status", "filter-department", "filter-borough", "filter-timeframe"].forEach(
        (id) => (document.getElementById(id).value = "")
      );
      document.getElementById("filter-sort").value = "priority";
      ns.refreshUI();
    });

    ["filter-search", "filter-type", "filter-severity", "filter-status", "filter-department", "filter-borough", "filter-timeframe", "filter-sort", "analytics-timeframe", "audit-search", "audit-action-filter"].forEach((id) => {
      document.getElementById(id)?.addEventListener("input", () => ns.refreshUI());
    });

    document.getElementById("track-form").addEventListener("submit", (e) => {
      e.preventDefault();
      trackedComplaintId = document.getElementById("track-input").value.trim();
      renderCitizenPortal();
    });

    document.querySelectorAll(".link-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        trackedComplaintId = btn.dataset.track;
        document.getElementById("track-input").value = trackedComplaintId;
        renderCitizenPortal();
      });
    });

    document.querySelectorAll(".close-dialog").forEach((btn) => {
      btn.addEventListener("click", () => document.getElementById(btn.dataset.close).close());
    });

    document.querySelectorAll(".auth-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchAuthTab(btn.dataset.authTab));
    });

    document.querySelectorAll("[data-toggle-pw]").forEach((btn) => {
      const input = document.getElementById(btn.dataset.togglePw);
      if (!input) return;
      setPwToggleState(btn, input, false);
      btn.addEventListener("click", () => {
        const nextVisible = input.type === "password";
        setPwToggleState(btn, input, nextVisible);
      });
    });

    let oauthProvidersState = { google: false, apple: false, demo_oauth_enabled: true };

    document.getElementById("auth-btn").addEventListener("click", async () => {
      switchAuthTab("signin");
      document.getElementById("auth-dialog").showModal();
      try {
        const res = await ns.getOAuthProviders();
        oauthProvidersState = Object.assign(
          { google: false, apple: false, demo_oauth_enabled: true },
          res.providers || {},
          { demo_oauth_enabled: Boolean(res.demo_oauth_enabled) }
        );
      } catch (_) {}
    });

    document.getElementById("login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      setAuthError("");
      try {
        const username = document.getElementById("login-username").value.trim();
        const password = document.getElementById("login-password").value;
        const rolePin = document.getElementById("login-pin")?.value.trim() || null;
        const user = await ns.login(username, password, rolePin);
        document.getElementById("login-form").reset();
        await completeAuthSuccess(user);
      } catch (err) {
        setAuthError(err.message);
      }
    });

    document.getElementById("reg-role")?.addEventListener("change", syncRegPinVisibility);
    document.getElementById("reg-role")?.addEventListener("input", syncRegPinVisibility);
    syncRegPinVisibility();

    document.getElementById("register-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      setAuthError("");
      try {
        const role = document.getElementById("reg-role").value;
        const payload = {
          full_name: document.getElementById("reg-fullname").value.trim(),
          username: document.getElementById("reg-username").value.trim(),
          email: document.getElementById("reg-email").value.trim() || null,
          password: document.getElementById("reg-password").value,
          role,
        };
        if (role !== "citizen") {
          payload.role_pin = document.getElementById("reg-pin")?.value.trim() || "";
        }
        const user = await ns.register(payload);
        document.getElementById("register-form").reset();
        syncRegPinVisibility();
        await completeAuthSuccess(user);
      } catch (err) {
        setAuthError(err.message);
      }
    });

    document.getElementById("logout-btn").addEventListener("click", async () => {
      await ns.logout();
      activeTab = "citizen";
      ns.toast("Signed out to Citizen Portal.");
      await ns.refreshUI();
    });

    document.querySelectorAll(".oauth-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        setAuthError("");
        const provider = btn.dataset.provider;
        if (oauthProvidersState[provider]) {
          window.location.href = `/api/auth/oauth/${provider}/login`;
          return;
        }
        const label = provider === "apple" ? "Apple" : "Google";
        document.getElementById("oauth-provider-val").value = provider;
        document.getElementById("oauth-panel-title").textContent = `Continue with ${label}`;
        document.getElementById("oauth-panel-sub").textContent = `Enter your ${label} account details to authorize and sign in as a Public Citizen.`;
        document.getElementById("oauth-email").placeholder = provider === "apple" ? "name@icloud.com" : "name@gmail.com";
        document.getElementById("login-form").classList.add("hidden");
        document.getElementById("register-form").classList.add("hidden");
        const oauthForm = document.getElementById("oauth-connect-form");
        oauthForm.classList.remove("hidden", "auth-tab-enter");
        void oauthForm.offsetWidth;
        oauthForm.classList.add("auth-tab-enter");
      });
    });

    document.getElementById("oauth-cancel-btn")?.addEventListener("click", () => {
      switchAuthTab("signin");
    });

    document.getElementById("oauth-connect-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      setAuthError("");
      try {
        const user = await ns.completeOAuth({
          provider: document.getElementById("oauth-provider-val").value,
          full_name: document.getElementById("oauth-fullname").value.trim(),
          email: document.getElementById("oauth-email").value.trim(),
        });
        document.getElementById("oauth-connect-form").reset();
        await completeAuthSuccess(user);
      } catch (err) {
        setAuthError(err.message);
      }
    });

    document.getElementById("open-add-unit-btn")?.addEventListener("click", () => {
      document.getElementById("add-unit-dialog").showModal();
    });

    document.getElementById("add-unit-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await ns.createPersonnel({
          name: document.getElementById("unit-name").value.trim(),
          department: document.getElementById("unit-dept").value,
          role_type: document.getElementById("unit-role").value,
          team_size: Number(document.getElementById("unit-size").value),
          borough: document.getElementById("unit-borough").value,
          radio_channel: document.getElementById("unit-radio").value.trim(),
          vehicle: document.getElementById("unit-vehicle").value.trim(),
        });
        document.getElementById("add-unit-form").reset();
        document.getElementById("add-unit-dialog").close();
        ns.toast("New rescue unit registered.");
        await ns.refreshUI();
      } catch (err) {
        ns.toast(err.message);
      }
    });

    function openReportModal() {
      const user = ns.getCurrentUser();
      const nameInput = document.getElementById("rep-name");
      if (nameInput && !nameInput.value.trim() && user && user.id !== 0) {
        nameInput.value = user.full_name;
      }
      document.getElementById("gps-status").textContent = "";
      document.getElementById("report-dialog").showModal();
    }

    document.getElementById("open-report-btn").addEventListener("click", openReportModal);
    document.getElementById("citizen-sos-btn")?.addEventListener("click", openReportModal);

    document.getElementById("detect-location-btn")?.addEventListener("click", () => {
      const gpsStatus = document.getElementById("gps-status");
      if (!navigator.geolocation) {
        gpsStatus.textContent = "Geolocation is not supported by your browser. Enter address manually.";
        return;
      }
      gpsStatus.textContent = "Detecting GPS coordinates...";
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const lat = Number(pos.coords.latitude.toFixed(5));
          const lng = Number(pos.coords.longitude.toFixed(5));
          document.getElementById("rep-lat").value = lat;
          document.getElementById("rep-lng").value = lng;
          const locInput = document.getElementById("rep-location");
          if (!locInput.value.trim()) {
            locInput.value = `GPS Pin (${lat}, ${lng})`;
          }
          gpsStatus.textContent = `Detected coordinates: ${lat}, ${lng} (you may refine the street address above).`;
        },
        () => {
          gpsStatus.textContent = "Location permission denied or unavailable. Please type your residential/street address.";
        },
        { timeout: 6000 }
      );
    });

    document.getElementById("report-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        let mediaUrl = null;
        const fileInput = document.getElementById("rep-media");
        if (fileInput?.files?.length) {
          mediaUrl = await ns.uploadMedia(fileInput.files[0]);
        }
        const latRaw = document.getElementById("rep-lat")?.value;
        const lngRaw = document.getElementById("rep-lng")?.value;
        const chosenSev = document.getElementById("rep-severity")?.value || "Medium";
        const reporterName = document.getElementById("rep-name")?.value.trim() || null;

        const res = await ns.addIncident({
          reporter_name: reporterName,
          title: document.getElementById("rep-title").value,
          incident_type: document.getElementById("rep-type").value,
          severity: chosenSev,
          borough: document.getElementById("rep-borough").value,
          people_affected: Number(document.getElementById("rep-people").value),
          potential_injuries: Number(document.getElementById("rep-injuries").value),
          structural_danger: document.getElementById("rep-structural").checked,
          location_text: document.getElementById("rep-location").value,
          description: document.getElementById("rep-desc").value,
          lat: latRaw ? Number(latRaw) : null,
          lng: lngRaw ? Number(lngRaw) : null,
          media_url: mediaUrl,
        });
        document.getElementById("report-form").reset();
        document.getElementById("rep-lat").value = "";
        document.getElementById("rep-lng").value = "";
        document.getElementById("report-dialog").close();

        trackedComplaintId = res.incident.complaint_id;
        ns.recordMySubmission(trackedComplaintId);
        document.getElementById("track-input").value = trackedComplaintId;
        const dupMsg = res.potential_duplicates?.length
          ? ` (${res.potential_duplicates.length} similar nearby report(s) flagged)`
          : "";
        ns.toast(`Submitted. Complaint ID: ${res.incident.complaint_id}${dupMsg}`);
        await ns.refreshUI();
      } catch (err) {
        ns.toast(err.message);
      }
    });

    document.getElementById("simulate-alert-btn").addEventListener("click", async () => {
      try {
        const res = await ns.addIncident({
          title: "Times Square Power Substation Surge",
          incident_type: "Explosion",
          severity: "Critical",
          borough: "Manhattan",
          people_affected: 50,
          potential_injuries: 12,
          structural_danger: true,
          location_text: "W 44th St & Broadway",
          description: "Arc flash and transformer fire; pedestrians evacuating.",
        });
        ns.showCriticalAlert(res.incident);
        await ns.refreshUI();
      } catch (err) {
        ns.toast(err.message);
      }
    });

    document.getElementById("dismiss-banner-btn").addEventListener("click", () => {
      document.getElementById("critical-banner").classList.add("hidden");
    });

    document.getElementById("reset-demo-btn").addEventListener("click", async () => {
      setAuthError("");
      try {
        await ns.resetDemoData();
        document.getElementById("auth-dialog").close();
        ns.toast("Database reset to initial NYC emergency baseline.");
        await ns.refreshUI();
      } catch (err) {
        setAuthError(err.message);
      }
    });

    // Check if returning from Google/Apple OAuth redirect callback
    if (window.location.hash.startsWith("#oauth_token=")) {
      const redirectedToken = window.location.hash.slice("#oauth_token=".length).trim();
      history.replaceState(null, "", window.location.pathname + window.location.search);
      if (redirectedToken) {
        await ns.consumeTokenRedirect(redirectedToken);
      }
    }

    // Start initial data load immediately in parallel with session check when a token exists
    if (ns.db.token) {
      await ns.verifySession();
    }
    await ns.refreshUI();
    ns.initSSE(() => ns.refreshUI(), (inc) => ns.showCriticalAlert(inc));
  });
})(window.SaveNYC);
