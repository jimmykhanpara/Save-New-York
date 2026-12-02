/**
 * Light-Mode NYC Live API Map (CartoDB Positron + Offline Fallback)
 * Shows residential/incident locations with user names, live response progress,
 * allocated rescue team names, and active dispatch lines via GET /api/map/live.
 */
(function (ns) {
  const mapInstances = {};
  const markerLayers = {};
  const tileLayers = {};

  function createTileLayerForTheme(theme) {
    if (theme === "dark") {
      const darkBase = L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        { attribution: "&copy; Esri Dark Gray", maxZoom: 16 }
      );
      const darkLabels = L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
        { maxZoom: 16 }
      );
      return L.layerGroup([darkBase, darkLabels]);
    }
    const osmLayer = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    });
    osmLayer.on("tileerror", () => {
      osmLayer.setUrl("https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}");
    });
    return osmLayer;
  }

  ns.setMapTheme = function (theme) {
    Object.keys(mapInstances).forEach((id) => {
      const map = mapInstances[id];
      if (!map) return;
      if (tileLayers[id]) {
        map.removeLayer(tileLayers[id]);
      }
      tileLayers[id] = createTileLayerForTheme(theme);
      tileLayers[id].addTo(map);
    });
  };

  const SEV_COLORS = {
    Critical: "#dc2626",
    High: "#d97706",
    Medium: "#ca8a04",
    Low: "#2563eb",
  };

  function getProgressPct(status) {
    if (status === "Reported") return 15;
    if (status === "Under Review") return 35;
    if (["Dispatched", "Assigned", "Accepted", "En Route"].includes(status)) return 60;
    if (["On Scene", "In Progress", "Rescue in Progress"].includes(status)) return 85;
    if (status === "Resolved") return 100;
    return 15;
  }

  function renderLeafletInto(containerId, feed, invalidate = false, focusCid = null) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const incidents = feed.incidents || [];
    const personnel = feed.personnel || [];
    const dispatchLinks = feed.dispatch_links || [];

    if (!window.L) {
      container.innerHTML = `
        <div style="padding:20px; height:100%; overflow:auto; display:flex; flex-direction:column; gap:10px;">
          <p class="muted"><strong>Live API Map Summary</strong> (${incidents.length} active emergencies · ${personnel.length} units)</p>
          <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(240px, 1fr)); gap:10px;">
            ${incidents
              .map(
                (i) => `
              <div style="background:var(--surface); border:1px solid var(--border); border-radius:8px; padding:10px; font-size:0.78rem;">
                <div><span class="dot dot-${i.severity.toLowerCase()}"></span><strong>${ns.escapeHtml(i.complaint_id)} · ${ns.escapeHtml(i.title)}</strong></div>
                <div class="muted" style="margin-top:4px;">Reported By: <strong>${ns.escapeHtml(i.reporter_name || "Citizen Report")}</strong></div>
                <div class="muted">Location: ${ns.escapeHtml(i.location_text)}, ${ns.escapeHtml(i.borough)}</div>
                <div class="muted">Progress: <strong>${ns.escapeHtml(i.status)}</strong> (${getProgressPct(i.status)}%)</div>
                <div class="muted">Assigned Team: <strong>${ns.escapeHtml(i.assigned_unit_name || "Waiting for Team Assignment")}</strong></div>
              </div>`
              )
              .join("")}
          </div>
        </div>
      `;
      return;
    }

    if (!mapInstances[containerId]) {
      const m = L.map(containerId, { minZoom: 10 }).setView([40.7306, -73.9352], 11);
      const currentTheme = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
      tileLayers[containerId] = createTileLayerForTheme(currentTheme);
      tileLayers[containerId].addTo(m);
      mapInstances[containerId] = m;
      markerLayers[containerId] = L.layerGroup().addTo(m);
    }

    const map = mapInstances[containerId];
    const layer = markerLayers[containerId];
    if (invalidate) setTimeout(() => map.invalidateSize(), 120);
    layer.clearLayers();

    // Draw dispatch lines linking Allocated Team -> Incident / Residential Location
    dispatchLinks.forEach((link) => {
      L.polyline([link.from, link.to], {
        color: "#1d4ed8",
        weight: 2.5,
        dashArray: "6, 6",
        opacity: 0.78,
      })
        .bindTooltip(`${link.unit_name} → ${link.complaint_id} (${link.status})`, { sticky: true })
        .addTo(layer);
    });

    // Draw Incidents / Residential Pins with User Name, Progress, Red Alert Symbol (Critical) & Allocated Team
    incidents.forEach((inc) => {
      const pct = getProgressPct(inc.status);
      const teamText = inc.assigned_unit_name
        ? `${ns.escapeHtml(inc.assigned_unit_name)} (${ns.escapeHtml(inc.assigned_department || "")})`
        : "Awaiting Team Allocation";
      const residentName = ns.escapeHtml(inc.reporter_name || "Citizen Report");
      const isCritical = inc.severity === "Critical" && inc.status !== "Resolved";

      let marker;
      if (isCritical) {
        const alertIcon = L.divIcon({
          className: "map-critical-icon",
          iconSize: [28, 28],
          iconAnchor: [14, 14],
          html: `<div class="map-critical-badge" title="Critical Red Alert">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
              <line x1="12" y1="9" x2="12" y2="13"/>
              <line x1="12" y1="17" x2="12.01" y2="17"/>
            </svg>
          </div>`,
        });
        marker = L.marker([inc.lat, inc.lng], { icon: alertIcon });
      } else {
        marker = L.circleMarker([inc.lat, inc.lng], {
          radius: 8,
          color: "#ffffff",
          weight: 2.5,
          fillColor: SEV_COLORS[inc.severity] || "#2563eb",
          fillOpacity: 0.95,
        });
      }

      marker.bindTooltip(`${isCritical ? "ALERT · " : ""}${residentName} · ${inc.complaint_id}`, {
        direction: "top",
        offset: [0, -10],
        className: "map-team-tooltip",
      });

      marker.bindPopup(
        `<div style="min-width:215px; font-size:0.8rem; line-height:1.45;">
          ${isCritical ? `<span style="display:inline-block; margin-bottom:4px; padding:1px 7px; border-radius:999px; background:#dc2626; color:#fff; font-size:0.68rem; font-weight:700;">CRITICAL RED ALERT</span><br/>` : ""}
          <strong>${ns.escapeHtml(inc.complaint_id)} · ${ns.escapeHtml(inc.title)}</strong><br/>
          <span style="color:var(--text-secondary);"><strong>Reported By:</strong> ${residentName}</span><br/>
          <span style="color:var(--text-secondary);"><strong>Location:</strong> ${ns.escapeHtml(inc.location_text)}, ${ns.escapeHtml(inc.borough)}</span><br/>
          <span style="color:var(--primary);"><strong>Assigned Team:</strong> ${teamText}</span><br/>
          <div class="map-popup-progress"><div class="map-popup-progress-bar" style="width:${pct}%"></div></div>
          <span><strong>Progress:</strong> ${ns.escapeHtml(inc.status)} (${pct}%) · Wait ${inc.waiting_minutes}m</span>
        </div>`
      );

      if (containerId === "nyc-map" && ns.isStaffAuthenticated && ns.isStaffAuthenticated()) {
        marker.on("click", () => ns.openIncidentDetail(inc.id));
      }
      marker.addTo(layer);

      if (focusCid && inc.complaint_id === focusCid) {
        map.setView([inc.lat, inc.lng], 13);
        marker.openPopup();
      }
    });

    // Draw Allocated & Available Rescue Teams with Team Name Badges
    personnel.forEach((p) => {
      const marker = L.circleMarker([p.lat, p.lng], {
        radius: 6,
        color: "#ffffff",
        weight: 2,
        fillColor: p.status === "Available" ? "#16a34a" : "#1d4ed8",
        fillOpacity: 0.95,
      });
      marker.bindTooltip(p.name, {
        permanent: true,
        direction: "right",
        offset: [6, 0],
        className: "map-team-tooltip",
      });
      marker.bindPopup(
        `<strong>${ns.escapeHtml(p.name)}</strong><br/>` +
          `${ns.escapeHtml(p.department)} · ${ns.escapeHtml(p.status)}<br/>` +
          `${ns.escapeHtml(p.borough)}${p.radio_channel ? ` · Radio ${ns.escapeHtml(p.radio_channel)}` : ""}`
      );
      marker.addTo(layer);
    });
  }

  ns.renderMap = function (invalidate = false, focusCid = null) {
    const feed = ns.db.mapFeed || { incidents: [], personnel: [], dispatch_links: [] };
    renderLeafletInto("nyc-map", feed, invalidate, focusCid);
    renderLeafletInto("citizen-map", feed, invalidate, focusCid);
  };

  ns.focusMapOnComplaint = async function (complaintId) {
    try {
      ns.db.mapFeed = await ns.fetchLiveMap();
    } catch (_) {}
    ns.renderMap(true, complaintId);
    const citizenMapEl = document.getElementById("citizen-map");
    if (citizenMapEl) citizenMapEl.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  function renderBarChart(containerId, dataMap) {
    const el = document.getElementById(containerId);
    if (!el) return;
    const entries = Object.entries(dataMap || {}).sort((a, b) => b[1] - a[1]);
    const maxVal = Math.max(1, ...entries.map(([, v]) => v));
    el.innerHTML = entries.length
      ? entries
          .map(
            ([label, count]) => `
        <div class="bar-row">
          <span>${ns.escapeHtml(label)}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${Math.round((count / maxVal) * 100)}%"></div></div>
          <strong class="score-num">${count}</strong>
        </div>`
          )
          .join("")
      : `<p class="muted">No recorded incidents in this timeframe.</p>`;
  }

  ns.renderAnalytics = function (analytics, auditLogs) {
    if (!analytics) return;
    const s = analytics.summary;

    const kpiEl = document.getElementById("analytics-kpis");
    if (kpiEl) {
      kpiEl.innerHTML = `
        <div class="metric-cell"><span>Total Incidents</span><strong>${s.total_incidents}</strong></div>
        <div class="metric-cell"><span>Critical Active</span><strong style="color:var(--critical);">${s.critical_active}</strong></div>
        <div class="metric-cell"><span>Avg Dispatch / Resolve</span><strong>${s.avg_dispatch_mins}m / ${s.avg_resolve_mins}m</strong></div>
        <div class="metric-cell"><span>Resolved</span><strong style="color:var(--success);">${s.resolved_incidents}</strong></div>
      `;
    }

    renderBarChart("chart-type", analytics.by_type);
    renderBarChart("chart-borough", analytics.by_borough);
    renderBarChart("chart-severity", analytics.by_severity);
    renderBarChart("chart-department", analytics.by_department);

    const auditBody = document.getElementById("audit-tbody");
    if (auditBody) {
      auditBody.innerHTML = (auditLogs || []).length
        ? auditLogs
            .map(
              (l) => `
          <tr>
            <td><span class="mono-id">${ns.formatDateTime ? ns.formatDateTime(l.created_at) : l.created_at}</span></td>
            <td><span class="mono-id">${ns.escapeHtml(l.complaint_id)}</span></td>
            <td><strong>${ns.escapeHtml(l.actor_name)}</strong></td>
            <td><span class="pill pill-neutral">${ns.escapeHtml(l.action)}</span></td>
            <td>${ns.escapeHtml(l.details)}</td>
          </tr>`
            )
            .join("")
        : `<tr><td colspan="5" class="muted" style="text-align:center; padding:24px;">No matching audit records.</td></tr>`;
    }
  };
})(window.SaveNYC);
