/**
 * SaveNYC API Client & Auth-Aware State Store
 * Connects directly to modular FastAPI routers (/api/*) and SSE (/api/events).
 */
window.SaveNYC = window.SaveNYC || {};

(function (ns) {
  const TOKEN_KEY = "savenyc_api_token";
  const USER_KEY = "savenyc_api_user";
  const MY_REPORTS_KEY = "savenyc_my_reports";
  let sseInstance = null;
  let sseHandlers = { onUpdate: null, onCritical: null };

  const CITIZEN_PROFILE = { id: 0, full_name: "Public Citizen", role: "citizen", title: "Citizen Emergency Portal" };

  ns.db = {
    role: "citizen",
    token: localStorage.getItem(TOKEN_KEY) || "",
    user: JSON.parse(localStorage.getItem(USER_KEY) || "null"),
    incidents: [],
    personnel: [],
    analytics: null,
    auditLogs: [],
    mapFeed: { incidents: [], personnel: [], dispatch_links: [] },
  };

  if (ns.db.user && ns.db.user.role && ns.db.token) {
    ns.db.role = ns.db.user.role;
  } else {
    ns.db.token = "";
    ns.db.user = null;
    ns.db.role = "citizen";
  }

  function clearSession() {
    ns.db.role = "citizen";
    ns.db.token = "";
    ns.db.user = null;
    ns.db.personnel = [];
    ns.db.analytics = null;
    ns.db.auditLogs = [];
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }

  function persistSession(res) {
    ns.db.token = res.access_token || res.token;
    ns.db.user = res.user;
    ns.db.role = res.user.role;
    localStorage.setItem(TOKEN_KEY, ns.db.token);
    localStorage.setItem(USER_KEY, JSON.stringify(res.user));
    reconnectSSE();
  }

  async function apiRequest(url, options = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    if (ns.db.token) {
      headers["Authorization"] = `Bearer ${ns.db.token}`;
    }
    const res = await fetch(url, Object.assign({}, options, { headers }));
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (res.status === 401 && ns.db.token) {
        clearSession();
        reconnectSSE();
      }
      const detail = Array.isArray(data.detail)
        ? data.detail.map((d) => d.msg).join("; ")
        : data.detail || data.error;
      throw new Error(detail || `Request failed (${res.status})`);
    }
    return data;
  }

  ns.getCurrentUser = function () {
    if (ns.db.user && ns.db.token && ns.db.role !== "citizen") {
      return ns.db.user;
    }
    if (ns.db.user && ns.db.token && ns.db.role === "citizen") {
      return ns.db.user;
    }
    return CITIZEN_PROFILE;
  };

  ns.isStaffAuthenticated = function () {
    return Boolean(ns.db.token && ns.db.user && ["coordinator", "reporter", "responder"].includes(ns.db.user.role));
  };

  ns.verifySession = async function () {
    if (!ns.db.token) {
      clearSession();
      return false;
    }
    try {
      const res = await apiRequest("/api/auth/me");
      ns.db.user = res.user;
      ns.db.role = res.user.role;
      localStorage.setItem(USER_KEY, JSON.stringify(res.user));
      return true;
    } catch (_) {
      clearSession();
      return false;
    }
  };

  ns.login = async function (username, password) {
    const res = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    persistSession(res);
    return res.user;
  };

  ns.register = async function (payload) {
    const res = await apiRequest("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    persistSession(res);
    return res.user;
  };

  ns.logout = async function () {
    if (ns.db.token) {
      try {
        await apiRequest("/api/auth/logout", { method: "POST" });
      } catch (_) {
        // Ignore if already expired
      }
    }
    clearSession();
    reconnectSSE();
  };

  ns.loginAsRole = async function (role) {
    if (role === "citizen") {
      await ns.logout();
      return CITIZEN_PROFILE;
    }
    return await ns.login(role, "pass123");
  };

  ns.getOAuthProviders = async function () {
    return await apiRequest("/api/auth/oauth/providers");
  };

  ns.completeOAuth = async function (payload) {
    const res = await apiRequest("/api/auth/oauth/complete", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    persistSession(res);
    return res.user;
  };

  ns.consumeTokenRedirect = async function (rawToken) {
    ns.db.token = rawToken;
    const valid = await ns.verifySession();
    if (valid) reconnectSSE();
    return valid;
  };

  ns.getMySubmissions = function () {
    try {
      return JSON.parse(localStorage.getItem(MY_REPORTS_KEY) || "[]");
    } catch (_) {
      return [];
    }
  };

  ns.recordMySubmission = function (complaintId) {
    const list = ns.getMySubmissions().filter((id) => id !== complaintId);
    list.unshift(complaintId);
    localStorage.setItem(MY_REPORTS_KEY, JSON.stringify(list.slice(0, 15)));
  };

  ns.fetchLiveMap = async function () {
    return await apiRequest("/api/map/live");
  };

  ns.uploadMedia = async function (file) {
    const formData = new FormData();
    formData.append("file", file);
    const headers = {};
    if (ns.db.token) {
      headers["Authorization"] = `Bearer ${ns.db.token}`;
    }
    const res = await fetch("/api/incidents/upload", { method: "POST", body: formData, headers });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || `Media upload failed (${res.status})`);
    }
    return data.media_url;
  };

  ns.syncAll = async function (filters = {}) {
    if (!ns.isStaffAuthenticated()) {
      const [pubRes, mapRes] = await Promise.all([
        apiRequest("/api/public/overview"),
        apiRequest("/api/map/live"),
      ]);
      ns.db.incidents = pubRes.incidents || [];
      ns.db.mapFeed = mapRes || { incidents: [], personnel: [], dispatch_links: [] };
      ns.db.personnel = [];
      ns.db.analytics = null;
      ns.db.auditLogs = [];
      return;
    }

    const params = new URLSearchParams();
    if (filters.q) params.set("q", filters.q);
    if (filters.type) params.set("type", filters.type);
    if (filters.severity) params.set("severity", filters.severity);
    if (filters.status) params.set("status", filters.status);
    if (filters.department) params.set("department", filters.department);
    if (filters.borough) params.set("borough", filters.borough);
    if (filters.timeframe) params.set("timeframe", filters.timeframe);
    if (filters.sort) params.set("sort", filters.sort);

    const anaParams = new URLSearchParams();
    if (filters.analyticsTimeframe) anaParams.set("timeframe", filters.analyticsTimeframe);

    const audParams = new URLSearchParams();
    if (filters.auditQ) audParams.set("q", filters.auditQ);
    if (filters.auditAction) audParams.set("action", filters.auditAction);

    const [incRes, perRes, anaRes, audRes, mapRes] = await Promise.all([
      apiRequest(`/api/incidents?${params.toString()}`),
      apiRequest("/api/personnel"),
      apiRequest(`/api/analytics?${anaParams.toString()}`),
      apiRequest(`/api/audit?${audParams.toString()}`),
      apiRequest("/api/map/live"),
    ]);

    ns.db.incidents = incRes.incidents || [];
    ns.db.personnel = perRes.personnel || [];
    ns.db.analytics = anaRes;
    ns.db.auditLogs = audRes.logs || [];
    ns.db.mapFeed = mapRes || { incidents: [], personnel: [], dispatch_links: [] };
  };

  ns.trackComplaint = async function (complaintId) {
    const res = await apiRequest(`/api/incidents/track/${encodeURIComponent(complaintId)}`);
    return res.incident;
  };

  ns.getIncidentDetail = async function (incId) {
    const res = await apiRequest(`/api/incidents/${incId}`);
    return res.incident;
  };

  ns.addIncident = async function (payload) {
    return await apiRequest("/api/incidents", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  };

  ns.updateIncidentDetails = async function (incId, payload) {
    return await apiRequest(`/api/incidents/${incId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  };

  ns.addIncidentNote = async function (incId, note) {
    return await apiRequest(`/api/incidents/${incId}/notes`, {
      method: "POST",
      body: JSON.stringify({ note }),
    });
  };

  ns.verifyAndTriage = async function (incId, severity, peopleAffected, verified = true) {
    return await apiRequest(`/api/incidents/${incId}/triage`, {
      method: "PATCH",
      body: JSON.stringify({ severity, people_affected: Number(peopleAffected), verified }),
    });
  };

  ns.assignPersonnel = async function (incId, personnelId, department) {
    return await apiRequest(`/api/incidents/${incId}/assign`, {
      method: "POST",
      body: JSON.stringify({ personnel_id: Number(personnelId), department }),
    });
  };

  ns.updateFieldStatus = async function (incId, nextStatus, note = "") {
    return await apiRequest(`/api/incidents/${incId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: nextStatus, note }),
    });
  };

  ns.mergeIncidents = async function (targetId, sourceId) {
    return await apiRequest(`/api/incidents/${targetId}/merge`, {
      method: "POST",
      body: JSON.stringify({ source_incident_id: Number(sourceId) }),
    });
  };

  ns.createPersonnel = async function (payload) {
    return await apiRequest("/api/personnel", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  };

  ns.updatePersonnelStatus = async function (personId, status) {
    return await apiRequest(`/api/personnel/${personId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
  };

  ns.resetDemoData = async function () {
    return await apiRequest("/api/admin/reset-demo", { method: "POST" });
  };

  function reconnectSSE() {
    if (!window.EventSource) return;
    if (sseInstance) {
      sseInstance.close();
      sseInstance = null;
    }
    const url = ns.db.token ? `/api/events?token=${encodeURIComponent(ns.db.token)}` : "/api/events";
    const es = new EventSource(url);
    es.addEventListener("critical_alert", (ev) => {
      try {
        const payload = JSON.parse(ev.data);
        if (sseHandlers.onCritical && payload.incident) sseHandlers.onCritical(payload.incident);
      } catch (_) {}
      if (sseHandlers.onUpdate) sseHandlers.onUpdate();
    });
    es.addEventListener("incident_update", () => {
      if (sseHandlers.onUpdate) sseHandlers.onUpdate();
    });
    sseInstance = es;
  }

  ns.initSSE = function (onUpdate, onCritical) {
    sseHandlers = { onUpdate, onCritical };
    reconnectSSE();
  };
})(window.SaveNYC);
