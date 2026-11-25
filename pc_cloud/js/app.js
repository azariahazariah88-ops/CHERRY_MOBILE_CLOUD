// ============================================================
// CHERRY SPC PC CLOUD — COMPLETE APPLICATION CONTROLLER
// Full feature parity with CHERRY_SPC.py + Live 2-Way Mobile Cloud Sync
// ============================================================

(function () {
  "use strict";

  const Core = window.CherryCore;
  const ADMIN_PASSKEY = "cherry@123";

  // ============================================================
  // GLOBAL APPLICATION STATE (Synced with Firebase + localStorage)
  // ============================================================
  const State = {
    currentView: "viewHome",
    activeSettingsTab: "tabComponentSetup",
    cloudConnected: false,
    user: loadJson("CHERRY_PC_AUTH_SESSION", null),
    auth: {
      organization: loadJson("CHERRY_PC_ORG", null),
      accounts: loadJson("CHERRY_PC_ACCOUNTS", {}),
      user_access: loadJson("CHERRY_PC_USER_ACCESS", {})
    },
    measurements: [],      // newest first
    fleet: {},             // { 'AG-01': { cnc, channels: { 'CH-01': { reading, drawing, status, time, date, ts, history: [] } } } }
    tolerances: loadJson("CHERRY_PC_TOLERANCES", {}),
    componentSetup: loadJson("CHERRY_PC_COMPONENT_SETUP", {}),
    idle: loadJson("CHERRY_PC_IDLE", { idleMinutes: 10, stations: {} }),
    stationStatus: loadJson("CHERRY_PC_STATION_STATUS", {}),
    shift: loadJson("CHERRY_PC_SHIFT", {
      preset: "3_shifts",
      shift1: { name: "Shift 1 (Morning)", start: "06:00", end: "14:00" },
      shift2: { name: "Shift 2 (Evening)", start: "14:00", end: "22:00" },
      shift3: { name: "Shift 3 (Night)", start: "22:00", end: "06:00" },
      handoverAlert: true,
      breaks: []
    }),
    pendingShift: null,
    calendar: loadJson("CHERRY_PC_CALENDAR", {
      working_days: { mon: true, tue: true, wed: true, thu: true, fri: true, sat: true, sun: false },
      holidays: [],
      plant_status_override: { is_closed: false, reason: "Normal Production" }
    }),
    airgauges: loadJson("CHERRY_PC_AIRGAUGES", {}),
    machines: loadJson("CHERRY_PC_MACHINES", {}),
    items: loadJson("CHERRY_PC_ITEMS", {}),
    processes: loadJson("CHERRY_PC_PROCESSES", {}),
    operators: loadJson("CHERRY_PC_OPERATORS", {}),
    customers: loadJson("CHERRY_PC_CUSTOMERS", {}),
    runChartPanels: loadJson("CHERRY_PC_RUNCHARTS", []),
    runChartFullscreen: { open: false, panelIdx: 0, ag: "", ch: "", start: 0, autoFollow: true, winSize: 15 },
    homeShiftFilter: "ALL",
    reportSpcOpen: false,
    reportSelectedIds: new Set(),
    usbRows: [],
    alerts: [],
    csFeatureType: "HOLE",
    csEditingKey: null,
    machEditingKey: null,
    itemEditingKey: null,
    opEditingKey: null,
    custEditingKey: null,
    uaEditingKey: null,
    reportSort: { field: "datetime", direction: "desc" },
    reportFiltered: []
  };

  window.CHERRY_PC_STATE = State;

  function loadJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      if (raw) return JSON.parse(raw);
    } catch (e) {}
    return fallback;
  }

  function saveJson(key, val) {
    try {
      localStorage.setItem(key, JSON.stringify(val));
    } catch (e) {}
  }

  function $(id) { return document.getElementById(id); }

  function showToast(msg, type) {
    const host = $("toastHost");
    if (!host) return;
    const el = document.createElement("div");
    el.className = "toast-item" + (type === "err" ? " is-err" : (type === "ok" ? " is-ok" : ""));
    el.textContent = msg;
    host.appendChild(el);
    setTimeout(() => { el.remove(); }, 3200);
  }
  window.showToast = showToast;

  // ============================================================
  // MOBILE CLOUD COMPATIBLE SHA-256 AUTH & KEY HELPERS
  // Matches mobile_cloud/app/src/main/assets/index.html verbatim
  // ============================================================
  function cherrySha256Hex(ascii) {
    function rightRotate(value, amount) {
      return (value >>> amount) | (value << (32 - amount));
    }
    var mathPow = Math.pow;
    var maxWord = mathPow(2, 32);
    var lengthProperty = "length";
    var i, j;
    var result = "";
    var words = [];
    var str = unescape(encodeURIComponent(String(ascii || "")));
    var asciiBitLength = str[lengthProperty] * 8;
    var hash = [];
    var k = [];
    var primeCounter = 0;
    var isComposite = {};
    for (var candidate = 2; primeCounter < 64; candidate++) {
      if (!isComposite[candidate]) {
        for (i = 0; i < 313; i += candidate) isComposite[i] = candidate;
        hash[primeCounter] = (mathPow(candidate, 0.5) * maxWord) | 0;
        k[primeCounter++] = (mathPow(candidate, 1 / 3) * maxWord) | 0;
      }
    }
    str += "\x80";
    while (str[lengthProperty] % 64 - 56) str += "\x00";
    for (i = 0; i < str[lengthProperty]; i++) {
      j = str.charCodeAt(i);
      words[i >> 2] |= j << ((3 - i) % 4) * 8;
    }
    words[words[lengthProperty]] = ((asciiBitLength / maxWord) | 0);
    words[words[lengthProperty]] = asciiBitLength;
    for (j = 0; j < words[lengthProperty];) {
      var w = words.slice(j, j += 16);
      var oldHash = hash;
      hash = hash.slice(0, 8);
      for (i = 0; i < 64; i++) {
        var w15 = w[i - 15], w2 = w[i - 2];
        var a = hash[0], e = hash[4];
        var temp1 = hash[7]
          + (rightRotate(e, 6) ^ rightRotate(e, 11) ^ rightRotate(e, 25))
          + ((e & hash[5]) ^ ((~e) & hash[6]))
          + k[i]
          + (w[i] = (i < 16) ? w[i] : (
            w[i - 16]
            + (rightRotate(w15, 7) ^ rightRotate(w15, 18) ^ (w15 >>> 3))
            + w[i - 7]
            + (rightRotate(w2, 17) ^ rightRotate(w2, 19) ^ (w2 >>> 10))
          ) | 0);
        var temp2 = (rightRotate(a, 2) ^ rightRotate(a, 13) ^ rightRotate(a, 22))
          + ((a & hash[1]) ^ (a & hash[2]) ^ (hash[1] & hash[2]));
        hash = [(temp1 + temp2) | 0].concat(hash);
        hash[4] = (hash[4] + temp1) | 0;
      }
      for (i = 0; i < 8; i++) hash[i] = (hash[i] + oldHash[i]) | 0;
    }
    for (i = 0; i < 8; i++) {
      for (j = 3; j + 1; j--) {
        var b = (hash[i] >> (j * 8)) & 255;
        result += ((b < 16) ? 0 : "") + b.toString(16);
      }
    }
    return result;
  }

  function normalizeAuthEmail(email) {
    return String(email || "").trim().toLowerCase();
  }

  function encodeFirebaseSafeKey(str) {
    return cherrySha256Hex(normalizeAuthEmail(str)).slice(0, 32);
  }
  window.encodeFirebaseSafeKey = encodeFirebaseSafeKey;

  function normalizeMobileNumber(mobile) {
    var digits = String(mobile || "").replace(/\D/g, "");
    if (!digits) return "";
    if (digits.length > 10) digits = digits.slice(-10);
    return digits;
  }

  function hashAuthPassword(email, password) {
    return cherrySha256Hex("CHERRY_SPC_V1::" + normalizeAuthEmail(email) + "::" + String(password || ""));
  }

  function findAccountByEmail(email) {
    const norm = normalizeAuthEmail(email);
    if (!norm) return null;
    const accounts = State.auth.accounts || {};
    const shaKey = encodeFirebaseSafeKey(norm);
    if (accounts[shaKey]) return accounts[shaKey];
    const legacyKey = norm.replace(/[^a-z0-9]/g, "_");
    if (accounts[legacyKey]) return accounts[legacyKey];
    const keys = Object.keys(accounts);
    for (let i = 0; i < keys.length; i++) {
      const a = accounts[keys[i]];
      if (a && normalizeAuthEmail(a.email) === norm) return a;
    }
    return null;
  }

  // ============================================================
  // RESOLVERS (Machine / Operator / Tolerance / Detected Stations)
  // ============================================================
  function resolveMachineName(rawId) {
    const k = String(rawId || "").trim();
    if (!k || k === "--") return "--";
    const entry = State.machines[k] || State.machines[k.padStart(2, "0")] || State.machines[String(parseInt(k, 10))];
    if (entry && entry.name) return entry.name;
    return `Machine ${k}`;
  }

  function resolveOperatorName(rawId) {
    const k = String(rawId || "").trim();
    if (!k || k === "--") return "--";
    const clean = k.replace(/^OP[-\s]*/i, "").trim();
    const ops = State.operators || {};
    let entry = ops[k] || ops[clean] || ops["OP-" + clean];
    if (!entry && /^\d+$/.test(clean)) {
      const numStr = String(parseInt(clean, 10));
      entry = ops[numStr] || ops[clean.padStart(2, "0")] || ops[clean.padStart(3, "0")];
    }
    if (!entry) {
      const cleanUpper = clean.toUpperCase();
      const matchKey = Object.keys(ops).find((opK) => {
        const item = ops[opK];
        const idStr = String((item && (item.id || item.code)) || opK).trim().toUpperCase();
        return idStr === cleanUpper || idStr.replace(/^OP[-\s]*/i, "") === cleanUpper;
      });
      if (matchKey) entry = ops[matchKey];
    }
    if (entry && entry.name) return entry.name;
    return k;
  }

  function getToleranceFor(ag, ch) {
    const agId = Core.formatAgId(ag);
    const chId = Core.formatChId(ch);
    const t = State.tolerances || {};
    const specific = t[`${agId}|${chId}`] || t[`${agId}_${chId}`];
    if (specific && specific.defined) return specific;
    if (t[agId] && t[agId].defined) return t[agId];
    if (t.GLOBAL && t.GLOBAL.defined) return t.GLOBAL;
    return null;
  }

  function classifyReading(readingVal, ag, ch, fallbackStatus) {
    const v = parseFloat(readingVal);
    if (isNaN(v)) return String(fallbackStatus || "ACCEPTED").toUpperCase();
    const tol = getToleranceFor(ag, ch);
    if (!tol || !tol.defined) return String(fallbackStatus || "ACCEPTED").toUpperCase();
    const usl = parseFloat(tol.usl);
    const lsl = parseFloat(tol.lsl);
    if (isNaN(usl) || isNaN(lsl) || usl <= lsl) return String(fallbackStatus || "ACCEPTED").toUpperCase();
    if (v >= lsl && v <= usl) return "ACCEPTED";
    const isShaft = String(tol.compType || "HOLE").toUpperCase() === "SHAFT";
    if (v < lsl) return isShaft ? "REJECTED" : "REWORK";
    return isShaft ? "REWORK" : "REJECTED";
  }

  function getDetectedStationMap() {
    const map = {};
    const ensure = (ag, ch, cnc) => {
      const a = Core.formatAgId(ag);
      const c = Core.formatChId(ch);
      if (!a || !c || /^(ALL|GLOBAL)$/i.test(a) || /^ALL$/i.test(c)) return;
      if (!map[a]) map[a] = { cnc: cnc || "--", channels: {} };
      if (cnc && cnc !== "--" && map[a].cnc === "--") map[a].cnc = cnc;
      if (!map[a].channels[c]) map[a].channels[c] = true;
    };
    Object.keys(State.fleet).forEach((ag) => {
      const f = State.fleet[ag];
      Object.keys(f.channels || {}).forEach((ch) => ensure(ag, ch, f.cnc));
    });
    Object.keys(State.tolerances || {}).forEach((k) => {
      if (k.includes("|")) {
        const [a, c] = k.split("|");
        ensure(a, c, "--");
      }
    });
    Object.keys(State.componentSetup || {}).forEach((k) => {
      if (k.includes("|")) {
        const [a, c] = k.split("|");
        ensure(a, c, "--");
      }
    });
    Object.keys((State.idle && State.idle.stations) || {}).forEach((k) => {
      if (k.includes("|")) {
        const [a, c] = k.split("|");
        ensure(a, c, "--");
      }
    });
    return map;
  }

  function getDetectedAgList() {
    return Object.keys(getDetectedStationMap()).sort((a, b) =>
      (parseInt(a.replace(/\D/g, ""), 10) || 0) - (parseInt(b.replace(/\D/g, ""), 10) || 0)
    );
  }

  function getDetectedChList(ag) {
    const map = getDetectedStationMap();
    if (!ag || !map[ag]) return [];
    return Object.keys(map[ag].channels).sort((a, b) =>
      (parseInt(a.replace(/\D/g, ""), 10) || 0) - (parseInt(b.replace(/\D/g, ""), 10) || 0)
    );
  }

  function getStationIdleLimit(ag, ch) {
    const key = `${Core.formatAgId(ag)}|${Core.formatChId(ch)}`;
    const stMap = (State.idle && State.idle.stations) || {};
    const raw = stMap[key] || stMap[key.replace("|", "_")];
    if (raw !== undefined && raw !== null) {
      const mins = typeof raw === "object" ? parseInt(raw.idleMinutes, 10) : parseInt(raw, 10);
      if (!isNaN(mins) && mins > 0) return { idleMinutes: mins, isCustom: true };
    }
    return { idleMinutes: parseInt(State.idle && State.idle.idleMinutes, 10) || 10, isCustom: false };
  }

  function getStationOpStatus(ag, ch) {
    const key = `${Core.formatAgId(ag)}|${Core.formatChId(ch)}`;
    const st = (State.stationStatus && (State.stationStatus[key] || State.stationStatus[key.replace("|", "_")])) || null;
    if (st && st.operational === false) {
      return { operational: false, reason: st.reason || "No Production", customNote: st.customNote || "" };
    }
    return { operational: true, reason: "", customNote: "" };
  }

  // ============================================================
  // FIREBASE LIVE SNAPSHOT HANDLERS
  // ============================================================
  window.onCloudConnectionChange = function (connected) {
    State.cloudConnected = !!connected;
    const pill = $("cloudStatusPill");
    const txt = $("cloudStatusText");
    if (pill && txt) {
      pill.classList.toggle("is-offline", !connected);
      txt.textContent = connected ? "Cloud Live" : "Offline / Local";
    }
    const ab = $("authCloudBadge");
    if (ab) {
      ab.textContent = connected ? "● Cloud Live · Firebase Connected" : "● Offline · Check Internet Connection";
      ab.style.color = connected ? "var(--emerald)" : "var(--cherry)";
    }
  };

  window.onCloudAuthSnapshot = function (authData) {
    if (!authData) return;
    if (authData.__authoritative) {
      State.auth.organization = authData.organization || null;
      State.auth.accounts = authData.accounts || {};
      State.auth.user_access = authData.user_access || {};
      saveJson("CHERRY_PC_ORG", State.auth.organization);
      saveJson("CHERRY_PC_ACCOUNTS", State.auth.accounts);
      saveJson("CHERRY_PC_USER_ACCESS", State.auth.user_access);

      // Authoritative revocation check: if current signed-in user no longer exists in cleared DB, lock session!
      if (State.user && State.user.email) {
        if (!findAccountByEmail(State.user.email)) {
          State.user = null;
          saveJson("CHERRY_PC_AUTH_SESSION", null);
          showAuthGate();
        }
      }
      renderUserAccessTable();
      updateHeaderUser();
    }
  };

  window.onCloudConfigSnapshot = function (cfg) {
    if (!cfg || typeof cfg !== "object") return;
    const restorePipeKeys = (obj) => {
      if (!obj || typeof obj !== "object") return {};
      const out = {};
      Object.keys(obj).forEach((k) => {
        const norm = k.replace(/^(AG-\d+)_(CH-\d+)$/, "$1|$2");
        out[norm] = obj[k];
      });
      return out;
    };
    const normalizeMasterDict = (obj, idField) => {
      if (!obj || typeof obj !== "object") return {};
      const out = {};
      Object.keys(obj).forEach((k) => {
        const v = obj[k];
        if (!v || typeof v !== "object") return;
        const desc = v.description !== undefined ? v.description : (v.desc || "");
        const codeOrId = v[idField] || v.code || v.id || k;
        out[k] = Object.assign({}, v, {
          id: v.id || codeOrId,
          code: v.code || codeOrId,
          desc,
          description: desc
        });
      });
      return out;
    };

    if (cfg.tolerances) { State.tolerances = restorePipeKeys(cfg.tolerances); saveJson("CHERRY_PC_TOLERANCES", State.tolerances); }
    if (cfg.component_setup) { State.componentSetup = restorePipeKeys(cfg.component_setup); saveJson("CHERRY_PC_COMPONENT_SETUP", State.componentSetup); }
    if (cfg.idle) {
      const idl = Object.assign({ idleMinutes: 10, stations: {} }, cfg.idle);
      idl.stations = restorePipeKeys(idl.stations || {});
      State.idle = idl;
      saveJson("CHERRY_PC_IDLE", State.idle);
    }
    if (cfg.station_status) { State.stationStatus = restorePipeKeys(cfg.station_status); saveJson("CHERRY_PC_STATION_STATUS", State.stationStatus); }
    if (cfg.shift) { State.shift = Object.assign({}, State.shift, cfg.shift); saveJson("CHERRY_PC_SHIFT", State.shift); }
    if (cfg.operators) { State.operators = normalizeMasterDict(cfg.operators, "id"); saveJson("CHERRY_PC_OPERATORS", State.operators); }
    if (cfg.machines) { State.machines = normalizeMasterDict(cfg.machines, "code"); saveJson("CHERRY_PC_MACHINES", State.machines); }
    if (cfg.items) { State.items = normalizeMasterDict(cfg.items, "code"); saveJson("CHERRY_PC_ITEMS", State.items); }
    if (cfg.processes) { State.processes = normalizeMasterDict(cfg.processes, "id"); saveJson("CHERRY_PC_PROCESSES", State.processes); }
    if (cfg.customers) { State.customers = normalizeMasterDict(cfg.customers, "code"); saveJson("CHERRY_PC_CUSTOMERS", State.customers); }
    if (cfg.airgauges) { State.airgauges = normalizeMasterDict(cfg.airgauges, "id"); saveJson("CHERRY_PC_AIRGAUGES", State.airgauges); }
    if (cfg.plant_calendar) {
      State.calendar = Object.assign({
        working_days: { mon: true, tue: true, wed: true, thu: true, fri: true, sat: true, sun: false },
        holidays: [],
        plant_status_override: { is_closed: false, reason: "Normal Production" }
      }, cfg.plant_calendar);
      saveJson("CHERRY_PC_CALENDAR", State.calendar);
    }

    reclassifyAllMeasurements();
    refreshAllVisibleViews();
  };

  window.onCloudMeasurementsSnapshot = function (rawMap) {
    const list = [];
    if (rawMap && typeof rawMap === "object") {
      Object.keys(rawMap).forEach((recId) => {
        const r = rawMap[recId];
        if (!r || typeof r !== "object") return;
        const ag = Core.formatAgId(r.airgauge_id || r.ag_id || r.gauge_id || 1);
        const ch = Core.formatChId(r.channel_no || r.ch_no || r.channel || 1);
        const reading = r.reading_val !== undefined ? Number(r.reading_val).toFixed(4) : (r.reading_str || r.reading || "0.0000");
        const drawing = r.drawing_val !== undefined ? Number(r.drawing_val).toFixed(4) : (r.drawing_str || r.drawing || "25.0000");
        const rawSt = String(r.status || "ACCEPTED").toUpperCase();
        const status = classifyReading(reading, ag, ch, rawSt);
        const date = r.date || Core.formatIsoToDmy(Core.getTodayIso(r.timestamp));
        const time = r.time || "00:00:00";
        const ts = Core.parseRecordMs(date, time, r.timestamp);

        const compCfg = State.componentSetup[`${ag}|${ch}`] || {};
        list.push({
          id: recId,
          agId: ag,
          chId: ch,
          reading,
          drawing,
          offset: r.offset_val !== undefined ? String(r.offset_val) : "0",
          status,
          machine_id: r.machine_id || r.cnc_id || compCfg.machine_id || "--",
          component_id: r.component_id || r.comp_id || "PART",
          item: r.item_name || compCfg.item_name || "",
          customer: r.customer_name || compCfg.customer_name || "",
          process: r.process_name || compCfg.process_name || "",
          user_id: r.user_id || r.operator || "--",
          date,
          dateIso: Core.parseDateStrToIso(date),
          time,
          ts,
          source: r.source || "CLOUD"
        });
      });
    }

    list.sort((a, b) => b.ts - a.ts);
    State.measurements = list;
    rebuildFleetFromMeasurements();
    rebuildAlerts();
    refreshAllVisibleViews();
  };

  function reclassifyAllMeasurements() {
    State.measurements.forEach((m) => {
      m.status = classifyReading(m.reading, m.agId, m.chId, m.status);
    });
    rebuildFleetFromMeasurements();
    rebuildAlerts();
  }

  function rebuildFleetFromMeasurements() {
    const fleet = {};
    // Walk oldest -> newest so history is chronological & latest is newest
    for (let i = State.measurements.length - 1; i >= 0; i--) {
      const m = State.measurements[i];
      if (!fleet[m.agId]) fleet[m.agId] = { cnc: m.machine_id || "--", channels: {} };
      if (m.machine_id && m.machine_id !== "--") fleet[m.agId].cnc = m.machine_id;
      if (!fleet[m.agId].channels[m.chId]) {
        fleet[m.agId].channels[m.chId] = { history: [] };
      }
      const chObj = fleet[m.agId].channels[m.chId];
      chObj.reading = m.reading;
      chObj.drawing = m.drawing;
      chObj.status = m.status;
      chObj.time = m.time;
      chObj.date = m.date;
      chObj.ts = m.ts;
      chObj.machine_id = m.machine_id;
      chObj.user_id = m.user_id;
      chObj.item = m.item;
      chObj.history.push({
        val: parseFloat(m.reading),
        reading: m.reading,
        drawing: m.drawing,
        offset: m.offset,
        status: m.status,
        time: m.time,
        date: m.date,
        machine_id: m.machine_id,
        user_id: m.user_id,
        component_id: m.component_id,
        item: m.item,
        ts: m.ts,
        idx: chObj.history.length + 1
      });
    }
    State.fleet = fleet;
  }

  function evaluateAllStationsStatus() {
    const nowMs = Date.now();
    const map = getDetectedStationMap();
    const results = [];
    let activeCount = 0;
    let idleCount = 0;
    let nonOpCount = 0;

    Object.keys(map).sort().forEach((ag) => {
      Object.keys(map[ag].channels).sort().forEach((ch) => {
        const chData = (State.fleet[ag] && State.fleet[ag].channels && State.fleet[ag].channels[ch]) || null;
        const opSt = getStationOpStatus(ag, ch);
        const lim = getStationIdleLimit(ag, ch);
        const evalSt = Core.evaluateStationIdle(chData ? chData.ts : null, nowMs, lim.idleMinutes, State.shift, !opSt.operational, State.calendar);

        if (!opSt.operational) nonOpCount++;
        else if (evalSt.isClosed) { /* Plant is closed / holiday: idle is muted */ }
        else if (evalSt.isIdle) idleCount++;
        else activeCount++;

        results.push({
          ag,
          ch,
          cnc: (chData && chData.machine_id) || map[ag].cnc || "--",
          chData,
          opSt,
          limitMins: lim.idleMinutes,
          isCustomLimit: lim.isCustom,
          evalSt
        });
      });
    });

    return { results, activeCount, idleCount, nonOpCount };
  }

  function rebuildAlerts() {
    const todayIso = Core.getTodayIso();
    const alerts = [];
    const { results } = evaluateAllStationsStatus();

    results.forEach((r) => {
      if (r.evalSt.isIdle) {
        alerts.push({
          type: "IDLE",
          ag: r.ag,
          ch: r.ch,
          title: `INACTIVE (${Core.formatDuration(r.evalSt.idleMs)})`,
          sub: `${resolveMachineName(r.cnc)} · Limit: ${r.limitMins}m · Last: ${r.chData ? r.chData.time : "--"}`
        });
      }
    });

    State.measurements.filter((m) => m.dateIso === todayIso && (m.status === "REJECTED" || m.status === "REWORK")).slice(0, 40).forEach((m) => {
      alerts.push({
        type: m.status,
        ag: m.agId,
        ch: m.chId,
        title: `${m.status} · ${m.reading} mm`,
        sub: `${resolveMachineName(m.machine_id)} · ${m.time} · Op: ${resolveOperatorName(m.user_id)}`
      });
    });

    State.alerts = alerts;
    const badge = $("headerAlertCount");
    if (badge) badge.textContent = String(alerts.length);
  }

  // ============================================================
  // AUTHENTICATION FLOW (Authoritative Cloud Check)
  // ============================================================
  function showAuthGate() {
    const ov = $("authOverlay");
    if (ov) ov.classList.add("active");
  }

  function hideAuthGate() {
    const ov = $("authOverlay");
    if (ov) ov.classList.remove("active");
    updateHeaderUser();
  }

  function setAuthError(msg) {
    const box = $("authErrorBox");
    if (!box) return;
    if (!msg) {
      box.classList.remove("show");
      box.textContent = "";
    } else {
      box.textContent = msg;
      box.classList.add("show");
    }
  }

  function updateHeaderUser() {
    const u = State.user;
    if (!u) return;
    const name = u.fullName || u.name || u.email || "Admin";
    const role = (u.role || "admin").toUpperCase();
    const initials = name.split(/\s+/).map((p) => p[0] || "").join("").slice(0, 2).toUpperCase() || "AD";
    if ($("headerUserInitials")) $("headerUserInitials").textContent = initials;
    if ($("headerUserName")) $("headerUserName").textContent = name;
    if ($("headerUserRole")) $("headerUserRole").textContent = role;
    if ($("logoutUserDesc")) $("logoutUserDesc").textContent = `Signed in as ${name} (${u.email}) · Role: ${role}`;
    if ($("homeOrgSubtitle")) {
      const orgName = (State.auth.organization && State.auth.organization.name) || "Cherry Precision Products";
      $("homeOrgSubtitle").textContent = `Organization: ${orgName}`;
    }
    // Role-based access control: Users cannot access Admin Settings
    const navSet = $("navSettingsBtn");
    if (navSet) navSet.style.display = (role === "ADMIN") ? "" : "none";
  }

  function setupAuthEvents() {
    const tabIn = $("authTabSignIn");
    const tabReg = $("authTabRegister");
    const formIn = $("authSignInForm");
    const formReg = $("authRegisterForm");
    const regRole = $("authRegRole");
    const regKeyGrp = $("authRegAdminKeyGroup");

    tabIn.addEventListener("click", () => {
      setAuthError("");
      tabIn.classList.add("active");
      tabReg.classList.remove("active");
      formIn.style.display = "";
      formReg.style.display = "none";
    });

    tabReg.addEventListener("click", () => {
      setAuthError("");
      tabReg.classList.add("active");
      tabIn.classList.remove("active");
      formIn.style.display = "none";
      formReg.style.display = "";
      if (State.auth.organization && State.auth.organization.name && !$("authRegOrg").value) {
        $("authRegOrg").value = State.auth.organization.name;
      }
    });

    regRole.addEventListener("change", () => {
      regKeyGrp.style.display = (regRole.value === "admin") ? "" : "none";
    });

    $("authForgotBtn").addEventListener("click", () => {
      showToast("Contact your Plant Admin or re-verify with Admin Passkey (cherry@123) in New Setup.", "ok");
    });

    formIn.addEventListener("submit", async (e) => {
      e.preventDefault();
      setAuthError("");
      const email = $("authLoginEmail").value.trim().toLowerCase();
      const pass = $("authLoginPass").value;
      if (!email || !pass) { setAuthError("Please enter both email and password."); return; }

      try {
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
          const fresh = await window.CHERRY_PC_CLOUD.auth.readAll();
          window.onCloudAuthSnapshot(fresh);
        }
      } catch (err) {
        setAuthError("Unable to verify account with Cloud Database. Check internet connection.");
        return;
      }

      const acc = findAccountByEmail(email);
      if (!acc) {
        setAuthError(`Account not found for "${email}". Use "New Setup / Register" if you are a new user.`);
        return;
      }
      const expectedHash = hashAuthPassword(email, pass);
      const passOk = acc.passwordHash
        ? (String(acc.passwordHash) === expectedHash)
        : (String(acc.password || "") === String(pass));
      if (!passOk) {
        setAuthError("Incorrect password. Please try again.");
        return;
      }

      State.user = {
        email: normalizeAuthEmail(acc.email || email),
        fullName: acc.fullName || acc.name || email,
        role: acc.role || "admin",
        mobile: normalizeMobileNumber(acc.mobile || "")
      };
      saveJson("CHERRY_PC_AUTH_SESSION", State.user);
      hideAuthGate();
      showToast(`Welcome back, ${State.user.fullName}!`, "ok");
      refreshAllVisibleViews();
    });

    formReg.addEventListener("submit", async (e) => {
      e.preventDefault();
      setAuthError("");
      const org = $("authRegOrg").value.trim();
      const role = $("authRegRole").value;
      const fullName = $("authRegName").value.trim();
      const mobile = normalizeMobileNumber($("authRegMobile").value);
      const email = normalizeAuthEmail($("authRegEmail").value);
      const pass = $("authRegPass").value;
      const adminKey = $("authRegAdminKey").value;

      if (!org || !fullName || !email || pass.length < 6) {
        setAuthError("Fill all fields (password must be at least 6 characters).");
        return;
      }
      if (mobile.length < 10) {
        setAuthError("Please enter a valid 10-digit mobile number.");
        return;
      }

      try {
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
          const fresh = await window.CHERRY_PC_CLOUD.auth.readAll();
          window.onCloudAuthSnapshot(fresh);
        }
      } catch (err) {}

      if (role === "admin") {
        if (adminKey !== ADMIN_PASSKEY) {
          setAuthError("Invalid Admin Passkey. Only authorized Admins can register.");
          return;
        }
      } else {
        if (!State.auth.user_access || !State.auth.user_access[mobile]) {
          setAuthError(`Mobile (${mobile}) is not authorized. Ask an Admin to add your mobile under Settings → User Access first.`);
          return;
        }
      }

      const key = encodeFirebaseSafeKey(email);
      const nowMs = Date.now();
      const acc = {
        email,
        passwordHash: hashAuthPassword(email, pass),
        role,
        fullName,
        mobile,
        orgName: org,
        orgAddress: (State.auth.organization && State.auth.organization.address) || "",
        createdAt: nowMs,
        updatedAt: nowMs
      };
      State.auth.accounts[key] = acc;
      if (!State.auth.organization) {
        State.auth.organization = { name: org, createdAt: nowMs };
      }
      saveJson("CHERRY_PC_ACCOUNTS", State.auth.accounts);
      saveJson("CHERRY_PC_ORG", State.auth.organization);

      if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
        await window.CHERRY_PC_CLOUD.auth.writeOrganization(State.auth.organization);
        await window.CHERRY_PC_CLOUD.auth.writeAccount(email, acc);
      }

      State.user = { email, fullName, role, mobile };
      saveJson("CHERRY_PC_AUTH_SESSION", State.user);
      hideAuthGate();
      showToast(`Cloud account created for ${fullName}!`, "ok");
      refreshAllVisibleViews();
    });
  }

  // ============================================================
  // NAVIGATION
  // ============================================================
  const VIEW_TITLES = {
    viewHome: ["Home Dashboard", "CHERRY PRECISION · PC CLOUD WORKSTATION"],
    viewSettings: ["Settings & Plant Masters", "COMPONENT SETTINGS · GENERAL SETTINGS"],
    viewRunChart: ["Live Run Chart Wall", "MULTI-GAUGE REAL-TIME SPC STREAMING CHARTS"],
    viewLiveData: ["Live Data Monitor", "REAL-TIME STATION CARDS & MEASUREMENT STREAM"],
    viewUsbData: ["USB Data Import", "PARSE CHERRY .TXT / .CSV FILES & SYNC TO CLOUD"],
    viewReports: ["Production Reports", "SHORTLIST DATA · INLINE SPC ANALYSIS · DETAILED MATH · CSV & PDF"],
    viewAnalysis: ["Production Reports", "SHORTLIST DATA · INLINE SPC ANALYSIS · DETAILED MATH · CSV & PDF"],
    viewAboutUs: ["About Cherry Precision Products", "COIMBATORE, TAMIL NADU · ESTABLISHED 2009"],
    viewLogout: ["Logout", "SESSION MANAGEMENT"]
  };

  function navigateTo(viewId, settingsSubTab) {
    if (viewId === "viewAnalysis") {
      State.reportSpcOpen = true;
      viewId = "viewReports";
    }
    if (viewId === "viewSettings" && State.user && String(State.user.role).toLowerCase() !== "admin") {
      showToast("Admin access required for Settings.", "err");
      return;
    }
    State.currentView = viewId;
    document.querySelectorAll(".page-view").forEach((el) => {
      el.classList.toggle("active", el.id === viewId);
    });
    document.querySelectorAll(".sidebar .nav-btn[data-nav]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-nav") === viewId);
    });
    const meta = VIEW_TITLES[viewId] || ["Cherry SPC", "PC CLOUD"];
    if ($("headerPageTitle")) $("headerPageTitle").textContent = meta[0];
    if ($("headerPageSub")) $("headerPageSub").textContent = meta[1];

    if (viewId === "viewSettings" && settingsSubTab) {
      switchSettingsTab(settingsSubTab);
    }
    refreshAllVisibleViews();
  }
  window.pcNavigateTo = navigateTo;

  const SETTINGS_CATEGORIES = {
    catComponent: ["tabComponentSetup", "tabMachineMaster", "tabItemMaster", "tabOperatorMaster", "tabCustomerMaster"],
    catGeneral: ["tabIdleTime", "tabShiftTime", "tabPlantCalendar", "tabIdleLog", "tabUserAccess"]
  };
  State.activeSettingsCategory = "catComponent";

  function switchSettingsCategory(catKey) {
    State.activeSettingsCategory = catKey;
    document.querySelectorAll(".settings-cat-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-scat") === catKey);
    });
    const subComp = $("subbarComponent");
    const subGen = $("subbarGeneral");
    if (subComp) subComp.style.display = (catKey === "catComponent") ? "flex" : "none";
    if (subGen) subGen.style.display = (catKey === "catGeneral") ? "flex" : "none";

    const tabsInCat = SETTINGS_CATEGORIES[catKey] || [];
    if (!tabsInCat.includes(State.activeSettingsTab)) {
      switchSettingsTab(tabsInCat[0]);
    } else {
      switchSettingsTab(State.activeSettingsTab);
    }
  }
  window.pcSwitchSettingsCategory = switchSettingsCategory;

  function switchSettingsTab(tabId) {
    let catKey = "catComponent";
    if (SETTINGS_CATEGORIES.catGeneral.includes(tabId)) {
      catKey = "catGeneral";
    }
    if (State.activeSettingsCategory !== catKey) {
      State.activeSettingsCategory = catKey;
      document.querySelectorAll(".settings-cat-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.getAttribute("data-scat") === catKey);
      });
      const subComp = $("subbarComponent");
      const subGen = $("subbarGeneral");
      if (subComp) subComp.style.display = (catKey === "catComponent") ? "flex" : "none";
      if (subGen) subGen.style.display = (catKey === "catGeneral") ? "flex" : "none";
    }

    State.activeSettingsTab = tabId;
    if (tabId === "tabShiftTime") {
      State.pendingShift = JSON.parse(JSON.stringify(State.shift || {}));
    }
    document.querySelectorAll(".settings-tab-pill").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-stab") === tabId);
    });
    document.querySelectorAll(".settings-subpane").forEach((p) => {
      p.classList.toggle("active", p.id === tabId);
    });
    renderSettingsActiveTab();
  }
  window.pcSwitchSettingsTab = switchSettingsTab;

  // ============================================================
  // PAGE 1: HOME RENDERER (Strictly Today's Active 1/2/3 Shifts)
  // ============================================================
  function renderHomeView() {
    const todayIso = Core.getTodayIso();
    const todayDmy = Core.formatIsoToDmy(todayIso);
    const shiftBuckets = Core.getTodayShiftBuckets(State.measurements, State.shift, todayIso);
    const todayRows = shiftBuckets.allRows;
    const total = todayRows.length;
    const acc = todayRows.filter((m) => m.status === "ACCEPTED").length;
    const rew = todayRows.filter((m) => m.status === "REWORK").length;
    const rej = todayRows.filter((m) => m.status === "REJECTED").length;
    const pct = (c) => total > 0 ? ((c / total) * 100).toFixed(1) + "%" : "0.0%";

    $("homeKpiTotal").textContent = String(total);
    $("homeKpiAccept").textContent = String(acc);
    $("homeKpiRework").textContent = String(rew);
    $("homeKpiReject").textContent = String(rej);
    $("homeKpiAcceptPct").textContent = `${pct(acc)} yield`;
    $("homeKpiReworkPct").textContent = pct(rew);
    $("homeKpiRejectPct").textContent = pct(rej);

    const { results, activeCount, idleCount } = evaluateAllStationsStatus();
    $("homeActiveCount").textContent = String(activeCount);
    $("homeIdleCount").textContent = String(idleCount);
    $("homeKpiFleetMeta").textContent = `${results.length} channel(s) · Last ${shiftBuckets.shiftCount} shift${shiftBuckets.shiftCount > 1 ? "s" : ""} today`;

    const calSt = Core.getPlantCalendarStatus(Date.now(), State.calendar);
    const shBadge = $("homeShiftBadge");
    if (calSt.isClosed) {
      if (shBadge) {
        shBadge.className = "badge badge-nonop";
        shBadge.style.background = "#475569";
        shBadge.style.color = "#FFF";
        shBadge.innerHTML = `⏸️ ${calSt.type === "weekly_off" ? "WEEKLY OFF" : (calSt.type === "holiday" ? "HOLIDAY" : "PLANT CLOSED")}`;
      }
      $("homeShiftName").textContent = calSt.reason;
      $("homeShiftWindow").textContent = "Inactivity Alarms Muted";
    } else {
      const sh = Core.getActiveShiftAt(Date.now(), State.shift);
      if (sh.active && sh.shift) {
        if (shBadge) {
          shBadge.className = "badge badge-accept";
          shBadge.style.background = "";
          shBadge.style.color = "";
          shBadge.innerHTML = `<span class="pulse-dot"></span> ACTIVE SHIFT`;
        }
        $("homeShiftName").textContent = sh.shift.name || "Active Shift";
        $("homeShiftWindow").textContent = `${sh.shift.start} – ${sh.shift.end}`;
      } else {
        if (shBadge) {
          shBadge.className = "badge badge-nonop";
          shBadge.style.background = "";
          shBadge.style.color = "";
          shBadge.textContent = "OFF-SHIFT";
        }
        $("homeShiftName").textContent = "Off-Shift Hours";
        $("homeShiftWindow").textContent = "Monitoring Paused";
      }
    }

    // Home Hero shows strictly today's configured shifts latest reading
    const latest = todayRows[0] || null;
    if (latest) {
      $("homeHeroAg").textContent = latest.agId;
      $("homeHeroCh").textContent = latest.chId;
      $("homeHeroReading").textContent = latest.reading;
      $("homeHeroDrawing").textContent = `${latest.drawing} mm`;
      $("homeHeroMachine").textContent = resolveMachineName(latest.machine_id);
      $("homeHeroOperator").textContent = resolveOperatorName(latest.user_id);
      $("homeHeroItem").textContent = latest.item || "--";
      $("homeHeroTime").textContent = `${latest.shiftName} · ${latest.date} · ${latest.time}`;
      const stEl = $("homeHeroStatus");
      stEl.textContent = latest.status;
      stEl.className = "badge " + (latest.status === "REJECTED" ? "badge-reject" : (latest.status === "REWORK" ? "badge-rework" : "badge-accept"));
    } else {
      $("homeHeroAg").textContent = "--";
      $("homeHeroCh").textContent = "--";
      $("homeHeroReading").textContent = "--.----";
      $("homeHeroDrawing").textContent = "--.---- mm";
      $("homeHeroMachine").textContent = "--";
      $("homeHeroOperator").textContent = "--";
      $("homeHeroItem").textContent = "--";
      $("homeHeroTime").textContent = `No data received today (${todayDmy})`;
      const stEl = $("homeHeroStatus");
      stEl.textContent = "NO DATA";
      stEl.className = "badge badge-nonop";
    }

    // Today's Shift-Wise Production Table (1 / 2 / 3 shifts based on shift preset)
    const validKeys = ["ALL"].concat(shiftBuckets.shifts.map((s) => s.key));
    if (!validKeys.includes(State.homeShiftFilter)) {
      State.homeShiftFilter = "ALL";
    }

    const subEl = $("homeShiftTableSub");
    if (subEl) {
      const nSh = shiftBuckets.shiftCount;
      subEl.textContent = `Today (${todayDmy}) · Last ${nSh} configured shift${nSh > 1 ? "s" : ""} · ${total} reading${total === 1 ? "" : "s"}`;
    }

    const tabsEl = $("homeShiftTabs");
    if (tabsEl) {
      const pills = [];
      if (shiftBuckets.shiftCount > 1) {
        pills.push(`<button type="button" class="home-shift-pill ${State.homeShiftFilter === "ALL" ? "active" : ""}" data-hshift="ALL">All ${shiftBuckets.shiftCount} Shifts</button>`);
      }
      shiftBuckets.shifts.forEach((s) => {
        const isAct = shiftBuckets.shiftCount === 1 ? true : (State.homeShiftFilter === s.key);
        pills.push(`<button type="button" class="home-shift-pill ${isAct ? "active" : ""}" data-hshift="${s.key}">${Core.escapeHtml(s.name)} (${Core.escapeHtml(s.start)}–${Core.escapeHtml(s.end)})</button>`);
      });
      tabsEl.innerHTML = pills.join("");
      tabsEl.querySelectorAll(".home-shift-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          State.homeShiftFilter = btn.getAttribute("data-hshift") || "ALL";
          renderHomeView();
        });
      });
    }

    const tbody = $("homeShiftTableBody");
    if (tbody) {
      let displayRows = todayRows;
      let activeShiftLabel = `today's ${shiftBuckets.shiftCount} shift${shiftBuckets.shiftCount > 1 ? "s" : ""}`;
      if (State.homeShiftFilter !== "ALL") {
        const found = shiftBuckets.shifts.find((s) => s.key === State.homeShiftFilter);
        if (found) {
          displayRows = found.rows;
          activeShiftLabel = `${found.name} (${found.start} – ${found.end})`;
        }
      }

      if (displayRows.length === 0) {
        tbody.innerHTML = `<tr><td colspan="11">
          <div class="home-empty-state">
            <div class="home-empty-state-title">No data received today</div>
            <div style="font-size:12px;">No measurements logged for ${Core.escapeHtml(activeShiftLabel)} on ${Core.escapeHtml(todayDmy)}.</div>
          </div>
        </td></tr>`;
      } else {
        tbody.innerHTML = displayRows.slice(0, 250).map((m) => {
          const dev = parseFloat(m.reading) - parseFloat(m.drawing);
          const devStr = isNaN(dev) ? "--" : ((dev >= 0 ? "+" : "") + dev.toFixed(4));
          const stCls = m.status === "REJECTED" ? "badge-reject" : (m.status === "REWORK" ? "badge-rework" : "badge-accept");
          return `<tr>
            <td><span class="badge badge-nonop" style="background:#F1F5F9; color:var(--text-700); border-color:var(--border-light);">${Core.escapeHtml(m.shiftName)}</span></td>
            <td class="mono">${Core.escapeHtml(m.time)}</td>
            <td><span class="badge badge-ag">${m.agId}</span></td>
            <td><span class="badge badge-ch">${m.chId}</span></td>
            <td class="mono" style="font-weight:800;">${m.reading}</td>
            <td class="mono">${m.drawing}</td>
            <td class="mono">${devStr}</td>
            <td><span class="badge ${stCls}">${m.status}</span></td>
            <td>${Core.escapeHtml(resolveMachineName(m.machine_id))}</td>
            <td>${Core.escapeHtml(resolveOperatorName(m.user_id))}</td>
            <td class="mono">${Core.escapeHtml(m.component_id || "--")}</td>
          </tr>`;
        }).join("");
      }
    }
  }

  

  // ============================================================
  // PAGE 2: LIVE DATA RENDERER (Fleet Cards + Table)
  // ============================================================
  function renderLiveDataView() {
    const { results } = evaluateAllStationsStatus();
    const grid = $("liveStationGrid");
    if (grid) {
      if (results.length === 0) {
        grid.innerHTML = `<div style="grid-column:1/-1; text-align:center; padding:24px; color:var(--text-400); font-weight:600;">Waiting for Air Gauge readings from Firebase Cloud...</div>`;
      } else {
        grid.innerHTML = results.map((r) => {
          const ch = r.chData || {};
          const stCls = !r.opSt.operational ? "is-nonop" : (r.evalSt.isIdle ? "is-idle" : "");
          const stPill = !r.opSt.operational
            ? `<span class="badge badge-nonop"><span style="display:inline-block; width:6px; height:6px; border-radius:50%; background:#D97706; margin-right:5px; vertical-align:middle;"></span>Non-Op · ${Core.escapeHtml(r.opSt.reason)}</span>`
            : (r.evalSt.isIdle
              ? `<span class="badge badge-idle">● Idle ${Core.formatDuration(r.evalSt.idleMs)}</span>`
              : `<span class="badge badge-accept">● Active</span>`);
          const rdBadgeCls = ch.status === "REJECTED" ? "badge-reject" : (ch.status === "REWORK" ? "badge-rework" : "badge-accept");
          return `<div class="station-card ${stCls}" data-inspect-ag="${r.ag}" data-inspect-ch="${r.ch}">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
              <div style="display:flex; gap:5px; align-items:center;">
                <span class="badge badge-ag">${r.ag}</span>
                <span class="badge badge-ch">${r.ch}</span>
              </div>
              ${stPill}
            </div>
            <div style="display:flex; justify-content:space-between; align-items:baseline;">
              <div class="mono" style="font-size:24px; font-weight:900;">${ch.reading || "--.----"} <span style="font-size:12px; color:var(--text-500);">mm</span></div>
              <span class="badge ${rdBadgeCls}">${ch.status || "--"}</span>
            </div>
            <div style="font-size:11.5px; color:var(--text-500); display:flex; justify-content:space-between;">
              <span>${Core.escapeHtml(resolveMachineName(r.cnc))}</span>
              <span class="mono">${ch.time || "--:--:--"}</span>
            </div>
          </div>`;
        }).join("");

        grid.querySelectorAll(".station-card").forEach((card) => {
          card.addEventListener("click", () => {
            const ag = card.getAttribute("data-inspect-ag");
            const ch = card.getAttribute("data-inspect-ch");
            openStationInAnalysis(ag, ch);
          });
        });
      }
    }

    // Populate Live AG filter
    const agSel = $("liveFilterAg");
    if (agSel) {
      const cur = agSel.value || "ALL";
      const ags = getDetectedAgList();
      const newHtml = `<option value="ALL">All Air Gauges</option>` + ags.map((a) => `<option value="${a}">${a}</option>`).join("");
      if (agSel.innerHTML !== newHtml) {
        agSel.innerHTML = newHtml;
        agSel.value = ags.includes(cur) ? cur : "ALL";
      }
      syncCustomSelect("liveFilterAg");
    }
    if ($("liveFilterStatus")) {
      syncCustomSelect("liveFilterStatus");
    }

    const fAg = agSel ? agSel.value : "ALL";
    const fSt = $("liveFilterStatus") ? $("liveFilterStatus").value : "ALL";
    const q = ($("liveSearchInput") ? $("liveSearchInput").value : "").trim().toLowerCase();

    const filtered = State.measurements.filter((m) => {
      if (fAg !== "ALL" && m.agId !== fAg) return false;
      if (fSt !== "ALL" && m.status !== fSt) return false;
      if (q) {
        const hay = `${m.agId} ${m.chId} ${m.reading} ${resolveMachineName(m.machine_id)} ${resolveOperatorName(m.user_id)} ${m.item} ${m.component_id}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    }).slice(0, 300);

    if ($("liveFeedMeta")) $("liveFeedMeta").textContent = `Showing ${filtered.length} of ${State.measurements.length} cloud readings`;
    const tbody = $("liveTableBody");
    if (tbody) {
      if (filtered.length === 0) {
        tbody.innerHTML = `<tr><td colspan="12" style="text-align:center; padding:24px; color:var(--text-400);">No measurements match the current filter.</td></tr>`;
      } else {
        tbody.innerHTML = filtered.map((m) => {
          const dev = (parseFloat(m.reading) - parseFloat(m.drawing));
          const devStr = isNaN(dev) ? "--" : ((dev >= 0 ? "+" : "") + dev.toFixed(4));
          const stCls = m.status === "REJECTED" ? "badge-reject" : (m.status === "REWORK" ? "badge-rework" : "badge-accept");
          const rowCls = m.status === "REJECTED" ? "live-row-reject" : (m.status === "REWORK" ? "live-row-rework" : "live-row-accept");
          return `<tr class="${rowCls}">
            <td class="mono" style="text-align:center;">${Core.escapeHtml(m.date)}</td>
            <td class="mono" style="text-align:center;">${Core.escapeHtml(m.time)}</td>
            <td style="text-align:center;"><span class="badge badge-ag">${m.agId}</span></td>
            <td style="text-align:center;"><span class="badge badge-ch">${m.chId}</span></td>
            <td class="mono" style="font-weight:800; text-align:right;">${m.reading}</td>
            <td class="mono" style="text-align:right;">${m.drawing}</td>
            <td class="mono" style="font-weight:700; text-align:right;">${devStr}</td>
            <td style="text-align:center;"><span class="badge ${stCls}">${m.status}</span></td>
            <td style="text-align:left; font-weight:600;">${Core.escapeHtml(resolveMachineName(m.machine_id))}</td>
            <td style="text-align:left;">${Core.escapeHtml(resolveOperatorName(m.user_id))}</td>
            <td style="text-align:left;">${Core.escapeHtml(m.item || "--")}</td>
            <td class="mono" style="text-align:left;">${Core.escapeHtml(m.component_id)}</td>
          </tr>`;
        }).join("");
      }
    }

    // Live Data summary footer update below the table
    let nAccept = 0, nRework = 0, nReject = 0;
    filtered.forEach((m) => {
      if (m.status === "ACCEPTED") nAccept++;
      else if (m.status === "REWORK") nRework++;
      else if (m.status === "REJECTED") nReject++;
    });
    if ($("liveFooterSummary")) {
      $("liveFooterSummary").textContent = `Showing ${filtered.length} of ${State.measurements.length} readings streamed from cloud`;
    }
    if ($("liveFooterAccept")) $("liveFooterAccept").textContent = `${nAccept} Accepted`;
    if ($("liveFooterRework")) $("liveFooterRework").textContent = `${nRework} Rework`;
    if ($("liveFooterReject")) $("liveFooterReject").textContent = `${nReject} Rejected`;
  }

  

  // ============================================================
  // PAGE 3: MULTI-PANEL TRICOLOR RUN CHART WALL + FULLSCREEN SPC
  // ============================================================
  function getAllDetectedStationPairs() {
    const pairs = [];
    const ags = getDetectedAgList();
    ags.forEach((ag) => {
      getDetectedChList(ag).forEach((ch) => pairs.push({ ag, ch }));
    });
    return pairs;
  }

  function getPanelVisibleSlice(fullHist, panelState, winSize) {
    const n = fullHist.length;
    const win = Math.max(4, winSize || 12);
    const maxStart = Math.max(0, n - win);
    if (panelState.autoFollow !== false) {
      panelState.start = maxStart;
      panelState.autoFollow = true;
    } else {
      panelState.start = Math.max(0, Math.min(maxStart, parseInt(panelState.start, 10) || 0));
      if (panelState.start >= maxStart) panelState.autoFollow = true;
    }
    const s = panelState.start;
    const e = Math.min(n, s + win);
    return { slice: fullHist.slice(s, e), start: s, end: e, total: n, maxStart, win };
  }

  function formatStatusColor(st) {
    const u = String(st || "ACCEPTED").toUpperCase();
    if (u === "REJECTED") return "var(--cherry)";
    if (u === "REWORK") return "var(--amber)";
    return "var(--emerald)";
  }

  const rcPanelScrollAnims = {};
  const rcFsScrollAnim = { id: null, curVal: 0 };

  function updateSliderFill(slider, curVal, maxVal) {
    if (!slider) return;
    const maxV = parseFloat(maxVal !== undefined ? maxVal : slider.max) || 0;
    const curV = parseFloat(curVal !== undefined ? curVal : slider.value) || 0;
    const pct = maxV > 0 ? Math.max(0, Math.min(100, (curV / maxV) * 100)) : 0;
    slider.style.setProperty("--slider-pct", pct.toFixed(1) + "%");
  }

  function renderRunChartView() {
    const wall = $("runChartWall");
    if (!wall) return;
    // Do not interrupt active slider drag or running smooth scroll animations during background refreshes
    if (document.activeElement && document.activeElement.classList && document.activeElement.classList.contains("rc-scroll-slider")) {
      return;
    }
    if (Object.keys(rcPanelScrollAnims).length > 0) {
      return;
    }

    const ags = getDetectedAgList();
    const allPairs = getAllDetectedStationPairs();

    // Always default to 2-column grid layout
    wall.classList.remove("is-single");

    if (!State.runChartPanels || State.runChartPanels.length === 0) {
      if (allPairs.length >= 2) {
        State.runChartPanels = [
          { ag: allPairs[0].ag, ch: allPairs[0].ch, start: 0, autoFollow: true },
          { ag: allPairs[1].ag, ch: allPairs[1].ch, start: 0, autoFollow: true }
        ];
      } else if (allPairs.length === 1) {
        State.runChartPanels = [{ ag: allPairs[0].ag, ch: allPairs[0].ch, start: 0, autoFollow: true }];
      } else {
        State.runChartPanels = [{ ag: "", ch: "", start: 0, autoFollow: true }];
      }
    }

    const WIN_SIZE = 12;

    wall.innerHTML = State.runChartPanels.map((panel, idx) => {
      const selAg = (panel.ag && ags.includes(panel.ag)) ? panel.ag : (ags[0] || "");
      const chs = selAg ? getDetectedChList(selAg) : [];
      const selCh = (panel.ch && chs.includes(panel.ch)) ? panel.ch : (chs[0] || "");
      panel.ag = selAg;
      panel.ch = selCh;
      if (panel.autoFollow === undefined) panel.autoFollow = true;

      const chObj = (selAg && selCh && State.fleet[selAg] && State.fleet[selAg].channels) ? State.fleet[selAg].channels[selCh] : null;
      const fullHist = (chObj && Array.isArray(chObj.history)) ? chObj.history : [];
      const winInfo = getPanelVisibleSlice(fullHist, panel, WIN_SIZE);
      const tol = (selAg && selCh) ? getToleranceFor(selAg, selCh) : null;
      const svg = Core.renderRunChartSvg(winInfo.slice, tol, 640, 245, { showValues: true });
      const latest = fullHist.length > 0 ? fullHist[fullHist.length - 1] : null;
      const allVals = fullHist.map((p) => p.val);
      const meanStr = allVals.length ? (allVals.reduce((a, b) => a + b, 0) / allVals.length).toFixed(4) : "--";
      const valColor = latest ? formatStatusColor(latest.status) : "var(--text-500)";
      const rangeText = winInfo.total > 0 ? `Pts ${winInfo.start + 1}–${winInfo.end} / ${winInfo.total}` : "0 pts";
      const sliderPct = winInfo.maxStart > 0 ? ((winInfo.start / winInfo.maxStart) * 100).toFixed(1) : "0";

      return `<div class="runchart-panel" data-panel-idx="${idx}">
        <div class="runchart-panel-head">
          <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
            <span style="font-size:11.5px; font-weight:800; color:var(--text-500);">#${idx + 1}</span>
            <select class="form-select rc-ag-sel" data-rc-idx="${idx}" style="width:105px; height:32px;">
              ${ags.length ? ags.map((a) => `<option value="${a}" ${a === selAg ? "selected" : ""}>${a}</option>`).join("") : `<option value="">No AG</option>`}
            </select>
            <select class="form-select rc-ch-sel" data-rc-idx="${idx}" style="width:96px; height:32px;">
              ${chs.length ? chs.map((c) => `<option value="${c}" ${c === selCh ? "selected" : ""}>${c}</option>`).join("") : `<option value="">No CH</option>`}
            </select>
          </div>
          <div style="display:flex; align-items:center; gap:6px;">
            <span class="mono" style="font-size:15px; font-weight:900; color:${valColor};">${latest ? latest.val.toFixed(4) + " mm" : "--.----"}</span>
            <button type="button" class="btn btn-sm rc-expand-btn" data-rc-idx="${idx}" title="Full Screen Run Chart, Cp/Cpk/Pp/Ppk & Readings Table">⛶ Full Screen</button>
            ${State.runChartPanels.length > 1 ? `<button type="button" class="btn btn-soft-danger btn-sm rc-remove-btn" data-rc-idx="${idx}" title="Close Chart">✕</button>` : ""}
          </div>
        </div>
        <div class="runchart-svg-box rc-wheel-zone" data-rc-idx="${idx}">${svg}</div>
        <div class="rc-scroll-bar">
          <button type="button" class="rc-nav-btn rc-prev-btn" data-rc-idx="${idx}" ${winInfo.start <= 0 ? "disabled" : ""} title="Scroll Older">◄</button>
          <input type="range" class="rc-scroll-slider" data-rc-idx="${idx}" min="0" max="${winInfo.maxStart}" step="0.05" value="${winInfo.start}" style="--slider-pct:${sliderPct}%;" ${winInfo.maxStart <= 0 ? "disabled" : ""} />
          <button type="button" class="rc-nav-btn rc-next-btn" data-rc-idx="${idx}" ${winInfo.start >= winInfo.maxStart ? "disabled" : ""} title="Scroll Newer">►</button>
          <button type="button" class="rc-live-pill ${panel.autoFollow ? "is-live" : ""}" data-rc-idx="${idx}" title="Jump to Latest Live Readings">Live</button>
          <span class="rc-range-lbl">${rangeText}</span>
        </div>
        <div class="runchart-stats-strip">
          <span>Total: <b>${fullHist.length}</b></span>
          <span>Mean: <b class="mono">${meanStr}</b></span>
          <span>Spec: <b class="mono">${tol && tol.defined ? `${tol.lsl} – ${tol.usl}` : "Auto Band"}</b></span>
          <span>Last: <b class="mono">${latest ? latest.time : "--"}</b></span>
        </div>
      </div>`;
    }).join("");

    saveJson("CHERRY_PC_RUNCHARTS", State.runChartPanels.map((p) => ({ ag: p.ag, ch: p.ch })));

    function updatePanelDisplayInPlace(idx, floatVal) {
      const p = State.runChartPanels[idx];
      if (!p) return;
      const panelEl = wall.querySelector(`.runchart-panel[data-panel-idx="${idx}"]`);
      if (!panelEl) return;

      const chObj = (p.ag && p.ch && State.fleet[p.ag] && State.fleet[p.ag].channels) ? State.fleet[p.ag].channels[p.ch] : null;
      const fullHist = (chObj && Array.isArray(chObj.history)) ? chObj.history : [];
      const wi = getPanelVisibleSlice(fullHist, p, WIN_SIZE);
      const tol = (p.ag && p.ch) ? getToleranceFor(p.ag, p.ch) : null;

      const box = panelEl.querySelector(".runchart-svg-box");
      if (box) {
        box.innerHTML = Core.renderRunChartSvg(wi.slice, tol, 640, 245, { showValues: true });
      }

      const slider = panelEl.querySelector(".rc-scroll-slider");
      if (slider) {
        const valToShow = (floatVal !== undefined) ? floatVal : wi.start;
        slider.max = String(wi.maxStart);
        slider.value = String(valToShow);
        slider.disabled = wi.maxStart <= 0;
        updateSliderFill(slider, valToShow, wi.maxStart);
      }

      const prevBtn = panelEl.querySelector(".rc-prev-btn");
      if (prevBtn) prevBtn.disabled = wi.start <= 0;

      const nextBtn = panelEl.querySelector(".rc-next-btn");
      if (nextBtn) nextBtn.disabled = wi.start >= wi.maxStart;

      const liveBtn = panelEl.querySelector(".rc-live-pill");
      if (liveBtn) liveBtn.classList.toggle("is-live", !!p.autoFollow);

      const lbl = panelEl.querySelector(".rc-range-lbl");
      if (lbl) lbl.textContent = wi.total > 0 ? `Pts ${wi.start + 1}–${wi.end} / ${wi.total}` : "0 pts";
    }

    function smoothScrollPanel(idx, targetStart, follow) {
      const p = State.runChartPanels[idx];
      if (!p) return;

      const chObj = (p.ag && p.ch && State.fleet[p.ag] && State.fleet[p.ag].channels) ? State.fleet[p.ag].channels[p.ch] : null;
      const fullHist = (chObj && Array.isArray(chObj.history)) ? chObj.history : [];
      const maxS = Math.max(0, fullHist.length - WIN_SIZE);
      const clampedTarget = Math.max(0, Math.min(maxS, targetStart));
      const currentStart = (p.curStart !== undefined && rcPanelScrollAnims[idx]) ? p.curStart : (p.start || 0);

      if (rcPanelScrollAnims[idx]) {
        cancelAnimationFrame(rcPanelScrollAnims[idx]);
        delete rcPanelScrollAnims[idx];
      }

      const panelEl = wall.querySelector(`.runchart-panel[data-panel-idx="${idx}"]`);
      if (panelEl) {
        const box = panelEl.querySelector(".runchart-svg-box");
        if (box) {
          box.classList.remove("rc-slide-left", "rc-slide-right");
          void box.offsetWidth;
          if (clampedTarget > currentStart) {
            box.classList.add("rc-slide-right");
          } else if (clampedTarget < currentStart) {
            box.classList.add("rc-slide-left");
          }
        }
      }

      const dist = Math.abs(clampedTarget - currentStart);
      if (dist === 0) {
        p.curStart = clampedTarget;
        p.start = clampedTarget;
        p.autoFollow = (clampedTarget >= maxS) && !!follow;
        updatePanelDisplayInPlace(idx, clampedTarget);
        return;
      }

      const duration = Math.min(260, Math.max(140, dist * 32));
      const startTime = performance.now();

      function animateStep(now) {
        const elapsed = now - startTime;
        const progress = Math.min(1, elapsed / duration);
        const ease = 1 - Math.pow(1 - progress, 3);
        const val = currentStart + (clampedTarget - currentStart) * ease;
        p.curStart = val;
        p.start = Math.round(val);
        p.autoFollow = (clampedTarget >= maxS) && !!follow;

        updatePanelDisplayInPlace(idx, val);

        if (progress < 1) {
          rcPanelScrollAnims[idx] = requestAnimationFrame(animateStep);
        } else {
          p.curStart = clampedTarget;
          p.start = clampedTarget;
          delete rcPanelScrollAnims[idx];
          updatePanelDisplayInPlace(idx, clampedTarget);
          if (panelEl) {
            const box = panelEl.querySelector(".runchart-svg-box");
            if (box) {
              setTimeout(() => box.classList.remove("rc-slide-left", "rc-slide-right"), 180);
            }
          }
        }
      }

      rcPanelScrollAnims[idx] = requestAnimationFrame(animateStep);
    }

    wall.querySelectorAll(".rc-scroll-slider").forEach((slider) => {
      updateSliderFill(slider);
      slider.addEventListener("input", () => {
        const i = parseInt(slider.getAttribute("data-rc-idx"), 10);
        const p = State.runChartPanels[i];
        if (!p) return;
        if (rcPanelScrollAnims[i]) {
          cancelAnimationFrame(rcPanelScrollAnims[i]);
          delete rcPanelScrollAnims[i];
        }
        const maxS = parseFloat(slider.max) || 0;
        const val = parseFloat(slider.value) || 0;
        p.curStart = val;
        p.start = Math.round(val);
        p.autoFollow = (val >= maxS);
        updatePanelDisplayInPlace(i, val);
      });
      slider.addEventListener("change", () => {
        const i = parseInt(slider.getAttribute("data-rc-idx"), 10);
        const p = State.runChartPanels[i];
        if (p) {
          p.curStart = p.start;
          updatePanelDisplayInPlace(i, p.start);
        }
      });
    });

    wall.querySelectorAll(".rc-ag-sel").forEach((sel) => {
      sel.addEventListener("change", () => {
        const i = parseInt(sel.getAttribute("data-rc-idx"), 10);
        State.runChartPanels[i].ag = sel.value;
        const chs = getDetectedChList(sel.value);
        State.runChartPanels[i].ch = chs[0] || "";
        State.runChartPanels[i].autoFollow = true;
        renderRunChartView();
      });
    });
    wall.querySelectorAll(".rc-ch-sel").forEach((sel) => {
      sel.addEventListener("change", () => {
        const i = parseInt(sel.getAttribute("data-rc-idx"), 10);
        State.runChartPanels[i].ch = sel.value;
        State.runChartPanels[i].autoFollow = true;
        renderRunChartView();
      });
    });
    wall.querySelectorAll(".rc-expand-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const i = parseInt(btn.getAttribute("data-rc-idx"), 10);
        openRunChartFullscreen(i);
      });
    });
    wall.querySelectorAll(".rc-remove-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const i = parseInt(btn.getAttribute("data-rc-idx"), 10);
        State.runChartPanels.splice(i, 1);
        renderRunChartView();
      });
    });
    wall.querySelectorAll(".rc-prev-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const i = parseInt(btn.getAttribute("data-rc-idx"), 10);
        const p = State.runChartPanels[i];
        const cur = (p.curStart !== undefined && rcPanelScrollAnims[i]) ? p.curStart : (p.start || 0);
        smoothScrollPanel(i, Math.round(cur) - 3, false);
      });
    });
    wall.querySelectorAll(".rc-next-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const i = parseInt(btn.getAttribute("data-rc-idx"), 10);
        const p = State.runChartPanels[i];
        const chObj = (p.ag && p.ch && State.fleet[p.ag] && State.fleet[p.ag].channels) ? State.fleet[p.ag].channels[p.ch] : null;
        const maxS = Math.max(0, (chObj && chObj.history ? chObj.history.length : 0) - WIN_SIZE);
        const cur = (p.curStart !== undefined && rcPanelScrollAnims[i]) ? p.curStart : (p.start || 0);
        const nextS = Math.min(maxS, Math.round(cur) + 3);
        smoothScrollPanel(i, nextS, nextS >= maxS);
      });
    });
    wall.querySelectorAll(".rc-live-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        const i = parseInt(btn.getAttribute("data-rc-idx"), 10);
        smoothScrollPanel(i, 999999, true);
      });
    });
    wall.querySelectorAll(".rc-wheel-zone").forEach((zone) => {
      zone.addEventListener("wheel", (e) => {
        const i = parseInt(zone.getAttribute("data-rc-idx"), 10);
        const p = State.runChartPanels[i];
        if (!p) return;
        const chObj = (p.ag && p.ch && State.fleet[p.ag] && State.fleet[p.ag].channels) ? State.fleet[p.ag].channels[p.ch] : null;
        const fullLen = (chObj && chObj.history) ? chObj.history.length : 0;
        const maxS = Math.max(0, fullLen - WIN_SIZE);
        if (maxS <= 0) return;
        e.preventDefault();
        const delta = (e.deltaY > 0 || e.deltaX > 0) ? 2 : -2;
        const cur = (p.curStart !== undefined && rcPanelScrollAnims[i]) ? p.curStart : (p.start || 0);
        const nextS = Math.max(0, Math.min(maxS, Math.round(cur) + delta));
        smoothScrollPanel(i, nextS, nextS >= maxS);
      }, { passive: false });
    });

    if (State.runChartFullscreen.open) {
      renderRunChartFullscreen();
    }
  }

  function openRunChartFullscreen(panelIdx) {
    const p = State.runChartPanels[panelIdx] || State.runChartPanels[0] || { ag: "", ch: "" };
    State.runChartFullscreen = {
      open: true,
      panelIdx,
      ag: p.ag || "",
      ch: p.ch || "",
      start: p.start || 0,
      autoFollow: p.autoFollow !== false,
      winSize: 15
    };
    const modal = $("runChartFullscreenModal");
    if (modal) modal.classList.add("active");
    renderRunChartFullscreen();
  }
  window.pcOpenRunChartFullscreen = openRunChartFullscreen;

  function closeRunChartFullscreen() {
    State.runChartFullscreen.open = false;
    const modal = $("runChartFullscreenModal");
    if (modal) modal.classList.remove("active");
  }

  function renderRunChartFullscreen() {
    const fs = State.runChartFullscreen;
    if (!fs || !fs.open) return;
    if (rcFsScrollAnim.id) return;

    const ags = getDetectedAgList();
    if (!fs.ag || !ags.includes(fs.ag)) fs.ag = ags[0] || "";
    const chs = fs.ag ? getDetectedChList(fs.ag) : [];
    if (!fs.ch || !chs.includes(fs.ch)) fs.ch = chs[0] || "";

    const agSel = $("rcFsAgSel");
    const chSel = $("rcFsChSel");
    if (agSel) {
      agSel.innerHTML = ags.length ? ags.map((a) => `<option value="${a}" ${a === fs.ag ? "selected" : ""}>${a}</option>`).join("") : `<option value="">No AG</option>`;
      agSel.value = fs.ag;
    }
    if (chSel) {
      chSel.innerHTML = chs.length ? chs.map((c) => `<option value="${c}" ${c === fs.ch ? "selected" : ""}>${c}</option>`).join("") : `<option value="">No CH</option>`;
      chSel.value = fs.ch;
    }
    if ($("rcFsAgBadge")) $("rcFsAgBadge").textContent = fs.ag || "--";
    if ($("rcFsChBadge")) $("rcFsChBadge").textContent = fs.ch || "--";

    const chObj = (fs.ag && fs.ch && State.fleet[fs.ag] && State.fleet[fs.ag].channels) ? State.fleet[fs.ag].channels[fs.ch] : null;
    const fullHist = (chObj && Array.isArray(chObj.history)) ? chObj.history : [];
    const wi = getPanelVisibleSlice(fullHist, fs, fs.winSize || 15);
    const tol = (fs.ag && fs.ch) ? getToleranceFor(fs.ag, fs.ch) : null;
    const latest = fullHist.length > 0 ? fullHist[fullHist.length - 1] : null;

    if ($("rcFsLatestVal")) {
      $("rcFsLatestVal").textContent = latest ? `${latest.val.toFixed(4)} mm` : "--.---- mm";
      $("rcFsLatestVal").style.color = latest ? formatStatusColor(latest.status) : "var(--text-500)";
    }
    if ($("rcFsStatusBadge")) {
      const st = latest ? latest.status : "NO DATA";
      $("rcFsStatusBadge").textContent = st;
      $("rcFsStatusBadge").className = "badge " + (st === "REJECTED" ? "badge-reject" : (st === "REWORK" ? "badge-rework" : (st === "ACCEPTED" ? "badge-accept" : "badge-nonop")));
    }
    if ($("rcFsStationMeta")) {
      const mach = latest ? resolveMachineName(latest.machine_id) : "--";
      const op = latest ? resolveOperatorName(latest.user_id) : "--";
      $("rcFsStationMeta").textContent = `Machine: ${mach} · Operator: ${op}`;
    }

    // 1) Render Full-Width Tricolor Run Chart SVG + Scrollbar
    if ($("rcFsSvgBox")) {
      $("rcFsSvgBox").innerHTML = Core.renderRunChartSvg(wi.slice, tol, 1180, 305, { showValues: true });
    }
    const slider = $("rcFsSlider");
    if (slider) {
      slider.max = String(wi.maxStart);
      if (document.activeElement !== slider) slider.value = String(wi.start);
      slider.disabled = wi.maxStart <= 0;
      updateSliderFill(slider, wi.start, wi.maxStart);
    }
    if ($("rcFsPrevBtn")) $("rcFsPrevBtn").disabled = wi.start <= 0;
    if ($("rcFsNextBtn")) $("rcFsNextBtn").disabled = wi.start >= wi.maxStart;
    if ($("rcFsLiveBtn")) $("rcFsLiveBtn").classList.toggle("is-live", fs.autoFollow);
    if ($("rcFsRangeLbl")) $("rcFsRangeLbl").textContent = wi.total > 0 ? `Pts ${wi.start + 1}–${wi.end} / ${wi.total}` : "0 / 0 pts";

    // 2) Compute & Render Cp, Cpk, Pp, Ppk directly below Run Chart
    const allVals = fullHist.map((p) => p.val);
    let usl = null, lsl = null, nom = null, specNote = "Configured Spec";
    if (tol && tol.defined) {
      usl = parseFloat(tol.usl);
      lsl = parseFloat(tol.lsl);
      nom = parseFloat(tol.nominal);
    } else if (fullHist.length > 0) {
      const drawVals = fullHist.map((p) => parseFloat(p.drawing)).filter((v) => !isNaN(v) && v > 0);
      const meanV = allVals.reduce((a, b) => a + b, 0) / allVals.length;
      nom = drawVals.length ? drawVals[drawVals.length - 1] : meanV;
      const maxDev = Math.max(...allVals.map((v) => Math.abs(v - nom)), 0.005);
      const halfBand = Math.max(0.015, maxDev * 1.15);
      usl = nom + halfBand;
      lsl = nom - halfBand;
      specNote = "Auto Band (Set tolerance in Settings)";
    }

    const spc = (allVals.length >= 2 && usl !== null && lsl !== null)
      ? Core.computeSpcStats(allVals, { defined: true, usl, lsl, nominal: nom }, Math.min(5, Math.max(2, Math.floor(allVals.length / 2))))
      : null;

    const fmtCap = (v) => (v !== null && v !== undefined && isFinite(v)) ? v.toFixed(2) : "--";
    const capColor = (v) => {
      if (v === null || v === undefined || !isFinite(v)) return "var(--text-500)";
      if (v >= 1.33) return "var(--emerald)";
      if (v >= 1.0) return "var(--amber)";
      return "var(--cherry)";
    };

    if ($("rcFsCp")) {
      $("rcFsCp").textContent = spc ? fmtCap(spc.cp) : "--";
      $("rcFsCp").style.color = spc ? capColor(spc.cp) : "var(--text-500)";
      $("rcFsCpSub").textContent = spc ? `σ(within) = ${spc.sigmaWithin.toFixed(5)} · ${specNote}` : "Need ≥ 2 readings";
    }
    if ($("rcFsCpk")) {
      $("rcFsCpk").textContent = spc ? fmtCap(spc.cpk) : "--";
      $("rcFsCpk").style.color = spc ? capColor(spc.cpk) : "var(--text-500)";
      $("rcFsCpkSub").textContent = spc ? `${spc.rating} (Cpl ${fmtCap(spc.cpkl)} / Cpu ${fmtCap(spc.cpku)})` : "Need ≥ 2 readings";
    }
    if ($("rcFsPp")) {
      $("rcFsPp").textContent = spc ? fmtCap(spc.pp) : "--";
      $("rcFsPp").style.color = spc ? capColor(spc.pp) : "var(--text-500)";
      $("rcFsPpSub").textContent = spc ? `σ(overall) = ${spc.sigmaOverall.toFixed(5)}` : "Need ≥ 2 readings";
    }
    if ($("rcFsPpk")) {
      $("rcFsPpk").textContent = spc ? fmtCap(spc.ppk) : "--";
      $("rcFsPpk").style.color = spc ? capColor(spc.ppk) : "var(--text-500)";
      $("rcFsPpkSub").textContent = spc ? `Ppl ${fmtCap(spc.ppkl)} / Ppu ${fmtCap(spc.ppku)}` : "Need ≥ 2 readings";
    }

    const accN = fullHist.filter((p) => p.status === "ACCEPTED").length;
    const rewN = fullHist.filter((p) => p.status === "REWORK").length;
    const rejN = fullHist.filter((p) => p.status === "REJECTED").length;
    const yieldStr = fullHist.length ? ((accN / fullHist.length) * 100).toFixed(1) + "%" : "0.0%";
    if ($("rcFsMetaStrip")) {
      $("rcFsMetaStrip").innerHTML = `
        <span>Sample Size (n): <b class="mono">${fullHist.length}</b></span>
        <span>Mean (X̄): <b class="mono">${spc ? spc.mean.toFixed(4) : (allVals.length ? allVals[0].toFixed(4) : "--")} mm</b></span>
        <span>Min / Max: <b class="mono">${allVals.length ? `${Math.min(...allVals).toFixed(4)} – ${Math.max(...allVals).toFixed(4)}` : "--"}</b></span>
        <span>Spec (LSL – USL): <b class="mono">${lsl !== null ? `${lsl.toFixed(4)} – ${usl.toFixed(4)}` : "--"}</b></span>
        <span>Accept / Rework / Reject: <b style="color:var(--emerald);">${accN}</b> / <b style="color:var(--amber);">${rewN}</b> / <b style="color:var(--cherry);">${rejN}</b> (${yieldStr})</span>
      `;
    }

    // 3A) CHERRY_SPC.py Transposed Reading Strip (S.No / Reading / Time / Date / Offset) synced to scrolled window
    const stripHost = $("rcFsStripHost");
    if (stripHost) {
      if (wi.slice.length === 0) {
        stripHost.innerHTML = `<div style="padding:18px; text-align:center; color:var(--text-400); font-size:12px;">No readings available for this station yet.</div>`;
      } else {
        const calcOff = (p) => {
          const d = parseFloat(p.val) - parseFloat(p.drawing);
          if (!isNaN(d)) return (d >= 0 ? "+" : "") + d.toFixed(4);
          return p.offset || "0";
        };
        stripHost.innerHTML = `<table class="rc-strip-table">
          <tr class="strip-head-row">
            <th class="strip-row-lbl" style="background:var(--cherry-dark); color:#FFFFFF;">S.No</th>
            ${wi.slice.map((p) => `<td class="mono">#${p.idx}</td>`).join("")}
          </tr>
          <tr>
            <th class="strip-row-lbl">Reading</th>
            ${wi.slice.map((p) => `<td class="mono" style="font-weight:800; color:${formatStatusColor(p.status)};">${p.val.toFixed(4)}</td>`).join("")}
          </tr>
          <tr>
            <th class="strip-row-lbl">Time</th>
            ${wi.slice.map((p) => `<td class="mono">${Core.escapeHtml(p.time || "--")}</td>`).join("")}
          </tr>
          <tr>
            <th class="strip-row-lbl">Date</th>
            ${wi.slice.map((p) => `<td class="mono">${Core.escapeHtml(p.date || "--")}</td>`).join("")}
          </tr>
          <tr>
            <th class="strip-row-lbl">Offset</th>
            ${wi.slice.map((p) => `<td class="mono">${Core.escapeHtml(calcOff(p))}</td>`).join("")}
          </tr>
        </table>`;
      }
    }

    // 3B) Full Reading Details Table below (newest first so latest is immediately visible)
    const detailBody = $("rcFsDetailTableBody");
    if ($("rcFsDetailSub")) {
      $("rcFsDetailSub").textContent = `${fs.ag} · ${fs.ch} — Showing ${fullHist.length} total reading(s) · Highlighted rows are currently visible in chart window (#${wi.start + 1}–#${wi.end})`;
    }
    if (detailBody) {
      if (fullHist.length === 0) {
        detailBody.innerHTML = `<tr><td colspan="11" style="text-align:center; padding:22px; color:var(--text-400);">No readings recorded for this station yet.</td></tr>`;
      } else {
        const reversed = fullHist.slice().reverse();
        detailBody.innerHTML = reversed.slice(0, 300).map((p) => {
          const inWin = (p.idx >= wi.start + 1 && p.idx <= wi.end);
          const dev = parseFloat(p.val) - parseFloat(p.drawing);
          const devStr = isNaN(dev) ? (p.offset || "--") : ((dev >= 0 ? "+" : "") + dev.toFixed(4));
          const stCls = p.status === "REJECTED" ? "badge-reject" : (p.status === "REWORK" ? "badge-rework" : "badge-accept");
          return `<tr style="${inWin ? "background:#FFF8F9;" : ""}">
            <td class="mono" style="font-weight:800;">#${p.idx}</td>
            <td class="mono">${Core.escapeHtml(p.date || "--")}</td>
            <td class="mono">${Core.escapeHtml(p.time || "--")}</td>
            <td class="mono" style="font-weight:800; color:${formatStatusColor(p.status)};">${p.val.toFixed(4)}</td>
            <td class="mono">${Core.escapeHtml(p.drawing || "--")}</td>
            <td class="mono">${Core.escapeHtml(devStr)}</td>
            <td><span class="badge ${stCls}">${Core.escapeHtml(p.status || "ACCEPTED")}</span></td>
            <td>${Core.escapeHtml(resolveMachineName(p.machine_id))}</td>
            <td>${Core.escapeHtml(resolveOperatorName(p.user_id))}</td>
            <td class="mono">${Core.escapeHtml(p.component_id || "--")}</td>
            <td>${Core.escapeHtml(p.item || "--")}</td>
          </tr>`;
        }).join("");
      }
    }
  }

  function updateFullscreenDisplayInPlace(floatVal) {
    const fs = State.runChartFullscreen;
    if (!fs || !fs.open) return;
    const chObj = (fs.ag && fs.ch && State.fleet[fs.ag] && State.fleet[fs.ag].channels) ? State.fleet[fs.ag].channels[fs.ch] : null;
    const fullHist = (chObj && Array.isArray(chObj.history)) ? chObj.history : [];
    const wi = getPanelVisibleSlice(fullHist, fs, fs.winSize || 15);
    const tol = (fs.ag && fs.ch) ? getToleranceFor(fs.ag, fs.ch) : null;

    if ($("rcFsSvgBox")) {
      $("rcFsSvgBox").innerHTML = Core.renderRunChartSvg(wi.slice, tol, 1180, 305, { showValues: true });
    }

    const slider = $("rcFsSlider");
    if (slider) {
      const valToShow = (floatVal !== undefined) ? floatVal : wi.start;
      slider.max = String(wi.maxStart);
      slider.value = String(valToShow);
      slider.disabled = wi.maxStart <= 0;
      updateSliderFill(slider, valToShow, wi.maxStart);
    }

    if ($("rcFsPrevBtn")) $("rcFsPrevBtn").disabled = wi.start <= 0;
    if ($("rcFsNextBtn")) $("rcFsNextBtn").disabled = wi.start >= wi.maxStart;
    if ($("rcFsLiveBtn")) $("rcFsLiveBtn").classList.toggle("is-live", !!fs.autoFollow);
    if ($("rcFsRangeLbl")) $("rcFsRangeLbl").textContent = wi.total > 0 ? `Pts ${wi.start + 1}–${wi.end} / ${wi.total}` : "0 / 0 pts";

    // Transposed reading strip
    const stripHost = $("rcFsStripHost");
    if (stripHost && wi.slice.length > 0) {
      const calcOff = (p) => {
        const d = parseFloat(p.val) - parseFloat(p.drawing);
        if (!isNaN(d)) return (d >= 0 ? "+" : "") + d.toFixed(4);
        return p.offset || "0";
      };
      stripHost.innerHTML = `<table class="rc-strip-table">
        <tr class="strip-head-row">
          <th class="strip-row-lbl" style="background:var(--cherry-dark); color:#FFFFFF;">S.No</th>
          ${wi.slice.map((p) => `<td class="mono">#${p.idx}</td>`).join("")}
        </tr>
        <tr>
          <th class="strip-row-lbl">Reading</th>
          ${wi.slice.map((p) => `<td class="mono" style="font-weight:800; color:${formatStatusColor(p.status)};">${p.val.toFixed(4)}</td>`).join("")}
        </tr>
        <tr>
          <th class="strip-row-lbl">Time</th>
          ${wi.slice.map((p) => `<td class="mono">${Core.escapeHtml(p.time || "--")}</td>`).join("")}
        </tr>
        <tr>
          <th class="strip-row-lbl">Date</th>
          ${wi.slice.map((p) => `<td class="mono">${Core.escapeHtml(p.date || "--")}</td>`).join("")}
        </tr>
        <tr>
          <th class="strip-row-lbl">Offset</th>
          ${wi.slice.map((p) => `<td class="mono">${Core.escapeHtml(calcOff(p))}</td>`).join("")}
        </tr>
      </table>`;
    }
  }

  function smoothScrollFullscreen(targetStart, follow) {
    const fs = State.runChartFullscreen;
    if (!fs || !fs.open) return;
    const chObj = (fs.ag && fs.ch && State.fleet[fs.ag] && State.fleet[fs.ag].channels) ? State.fleet[fs.ag].channels[fs.ch] : null;
    const fullHist = (chObj && Array.isArray(chObj.history)) ? chObj.history : [];
    const maxS = Math.max(0, fullHist.length - (fs.winSize || 15));
    const clampedTarget = Math.max(0, Math.min(maxS, targetStart));
    const currentStart = (rcFsScrollAnim.curVal !== undefined && rcFsScrollAnim.id) ? rcFsScrollAnim.curVal : (fs.start || 0);

    if (rcFsScrollAnim.id) {
      cancelAnimationFrame(rcFsScrollAnim.id);
      rcFsScrollAnim.id = null;
    }

    const box = $("rcFsSvgBox");
    if (box) {
      box.classList.remove("rc-slide-left", "rc-slide-right");
      void box.offsetWidth;
      if (clampedTarget > currentStart) {
        box.classList.add("rc-slide-right");
      } else if (clampedTarget < currentStart) {
        box.classList.add("rc-slide-left");
      }
    }

    const dist = Math.abs(clampedTarget - currentStart);
    if (dist === 0) {
      fs.start = clampedTarget;
      rcFsScrollAnim.curVal = clampedTarget;
      fs.autoFollow = (clampedTarget >= maxS) && !!follow;
      updateFullscreenDisplayInPlace(clampedTarget);
      return;
    }

    const duration = Math.min(260, Math.max(140, dist * 32));
    const startTime = performance.now();

    function animateFsStep(now) {
      const elapsed = now - startTime;
      const progress = Math.min(1, elapsed / duration);
      const ease = 1 - Math.pow(1 - progress, 3);
      const val = currentStart + (clampedTarget - currentStart) * ease;
      rcFsScrollAnim.curVal = val;
      fs.start = Math.round(val);
      fs.autoFollow = (clampedTarget >= maxS) && !!follow;

      updateFullscreenDisplayInPlace(val);

      if (progress < 1) {
        rcFsScrollAnim.id = requestAnimationFrame(animateFsStep);
      } else {
        fs.start = clampedTarget;
        rcFsScrollAnim.curVal = clampedTarget;
        rcFsScrollAnim.id = null;
        updateFullscreenDisplayInPlace(clampedTarget);
        if (box) {
          setTimeout(() => box.classList.remove("rc-slide-left", "rc-slide-right"), 180);
        }
      }
    }

    rcFsScrollAnim.id = requestAnimationFrame(animateFsStep);
  }

  // ============================================================
  // PAGE 4: USB DATA IMPORT & CLOUD UPLOAD (UsbDataPage)
  // ============================================================
  function renderUsbTable() {
    const tbody = $("usbTableBody");
    const hasRows = State.usbRows.length > 0;
    $("btnUsbAssignPopup").disabled = !hasRows;
    $("btnUsbUploadCloud").disabled = !hasRows;
    $("btnUsbClear").disabled = !hasRows;
    $("usbSummaryText").textContent = hasRows
      ? `Loaded ${State.usbRows.length} USB measurement row(s) ready to assign & sync to Cloud.`
      : "No USB file loaded yet.";

    if (!hasRows) {
      tbody.innerHTML = `<tr><td colspan="14" style="text-align:center; padding:24px; color:var(--text-400);">Upload Cherry USB .TXT or .CSV files above to preview parsed readings.</td></tr>`;
      return;
    }

    tbody.innerHTML = State.usbRows.slice(0, 500).map((r, i) => {
      const stCls = r.status === "REJECTED" ? "badge-reject" : (r.status === "REWORK" ? "badge-rework" : "badge-accept");
      return `<tr>
        <td class="mono">${i + 1}</td>
        <td class="mono">${Core.escapeHtml(r.date)}</td>
        <td class="mono">${Core.escapeHtml(r.time)}</td>
        <td><span class="badge badge-ag">${r.agId}</span></td>
        <td><span class="badge badge-ch">${r.chId}</span></td>
        <td class="mono" style="font-weight:800;">${r.reading}</td>
        <td class="mono">${r.drawing}</td>
        <td class="mono">${r.utl || "--"}</td>
        <td class="mono">${r.ltl || "--"}</td>
        <td><span class="badge ${stCls}">${r.status}</span></td>
        <td>${Core.escapeHtml(resolveMachineName(r.machine_id))}</td>
        <td>${Core.escapeHtml(resolveOperatorName(r.user_id))}</td>
        <td>${Core.escapeHtml(r.item || "--")}</td>
        <td>${Core.escapeHtml(r.customer || "--")}</td>
      </tr>`;
    }).join("");
  }

  function handleUsbFiles(fileList) {
    if (!fileList || fileList.length === 0) return;
    const files = Array.from(fileList);
    let totalAdded = 0;
    let remaining = files.length;

    files.forEach((file) => {
      const reader = new FileReader();
      reader.onload = () => {
        const parsed = Core.parseCherryUsbFile(file.name, reader.result);
        parsed.forEach((row) => {
          row.status = classifyReading(row.reading, row.agId, row.chId, row.status);
          State.usbRows.push(row);
        });
        totalAdded += parsed.length;
        remaining--;
        if (remaining === 0) {
          renderUsbTable();
          if (totalAdded > 0) {
            showToast(`Parsed ${totalAdded} reading(s) from ${files.length} USB file(s).`, "ok");
          } else {
            showToast("No valid Cherry packets (*...#) found in selected file(s).", "err");
          }
        }
      };
      reader.readAsText(file);
    });
  }

  function openUsbAssignModal() {
    const fill = (selId, dict, labelFn, emptyTxt) => {
      const sel = $(selId);
      if (!sel) return;
      sel.innerHTML = `<option value="">${emptyTxt}</option>` +
        Object.keys(dict || {}).map((k) => `<option value="${Core.escapeHtml(labelFn(dict[k], k))}">${Core.escapeHtml(labelFn(dict[k], k))}</option>`).join("");
    };
    fill("usbAssignItem", State.items, (v, k) => `${v.code || k} — ${v.name || ""}`, "-- Keep / None --");
    fill("usbAssignCustomer", State.customers, (v, k) => v.name || k, "-- Keep / None --");
    fill("usbAssignMachine", State.machines, (v, k) => v.code || k, "-- Keep Parsed Machine --");
    $("usbAssignModal").classList.add("active");
  }

  // ============================================================
  // PAGE 5: PRODUCTION REPORTS (ReportPage)
  // ============================================================
  function populateReportFilterDropdowns() {
    const custSel = $("repFilterCustomer");
    const opSel = $("repFilterOperator");
    const machSel = $("repFilterMachine");
    const itemSel = $("repFilterItem");

    if (custSel) {
      const curCust = custSel.value || "ALL";
      const custSet = new Set();
      Object.keys(State.customers || {}).forEach((k) => {
        const c = State.customers[k];
        const name = (c && (c.name || c.code || k)) || k;
        if (name && name !== "--") custSet.add(name);
      });
      (State.measurements || []).forEach((m) => {
        if (m.customer && m.customer !== "--") custSet.add(m.customer);
      });
      const custList = Array.from(custSet).sort((a, b) => a.localeCompare(b));
      custSel.innerHTML = `<option value="ALL">All Customers</option>` + custList.map((c) => `<option value="${Core.escapeHtml(c)}">${Core.escapeHtml(c)}</option>`).join("");
      custSel.value = custList.includes(curCust) ? curCust : "ALL";
    }

    if (opSel) {
      const curOp = opSel.value || "ALL";
      const opSet = new Set();
      Object.keys(State.operators || {}).forEach((k) => {
        const o = State.operators[k];
        const name = (o && (o.name || o.id || k)) || k;
        if (name && name !== "--") opSet.add(name);
      });
      (State.measurements || []).forEach((m) => {
        const opName = resolveOperatorName(m.user_id);
        if (opName && opName !== "--") opSet.add(opName);
        else if (m.user_id && m.user_id !== "--") opSet.add(m.user_id);
      });
      const opList = Array.from(opSet).sort((a, b) => a.localeCompare(b));
      opSel.innerHTML = `<option value="ALL">All Operators</option>` + opList.map((o) => `<option value="${Core.escapeHtml(o)}">${Core.escapeHtml(o)}</option>`).join("");
      opSel.value = opList.includes(curOp) ? curOp : "ALL";
    }

    if (machSel) {
      const curMach = machSel.value || "ALL";
      const machSet = new Set();
      Object.keys(State.machines || {}).forEach((k) => {
        const mObj = State.machines[k];
        const name = (mObj && (mObj.name || mObj.code || k)) || k;
        if (name && name !== "--") machSet.add(name);
      });
      (State.measurements || []).forEach((m) => {
        const mName = resolveMachineName(m.machine_id);
        if (mName && mName !== "--") machSet.add(mName);
        else if (m.machine_id && m.machine_id !== "--") machSet.add(m.machine_id);
      });
      const machList = Array.from(machSet).sort((a, b) => a.localeCompare(b));
      machSel.innerHTML = `<option value="ALL">All Machines</option>` + machList.map((m) => `<option value="${Core.escapeHtml(m)}">${Core.escapeHtml(m)}</option>`).join("");
      machSel.value = machList.includes(curMach) ? curMach : "ALL";
    }

    if (itemSel) {
      const curItem = itemSel.value || "ALL";
      const itemSet = new Set();
      Object.keys(State.items || {}).forEach((k) => {
        const it = State.items[k];
        const name = (it && (it.name || it.code || k)) || k;
        if (name && name !== "--") itemSet.add(name);
      });
      (State.measurements || []).forEach((m) => {
        if (m.item && m.item !== "--") itemSet.add(m.item);
      });
      const itemList = Array.from(itemSet).sort((a, b) => a.localeCompare(b));
      itemSel.innerHTML = `<option value="ALL">All Items</option>` + itemList.map((it) => `<option value="${Core.escapeHtml(it)}">${Core.escapeHtml(it)}</option>`).join("");
      itemSel.value = itemList.includes(curItem) ? curItem : "ALL";
    }
  }

  function updateReportSortHeadersUi() {
    const sortField = (State.reportSort && State.reportSort.field) || "datetime";
    const sortDir = (State.reportSort && State.reportSort.direction) || "desc";
    const select = $("repSortField");
    if (select) {
      const targetVal = `${sortField}_${sortDir}`;
      if (Array.from(select.options).some((o) => o.value === targetVal)) {
        select.value = targetVal;
      }
    }

    document.querySelectorAll(".rep-th-sortable").forEach((th) => {
      const f = th.getAttribute("data-sort");
      const icon = th.querySelector(".sort-icon");
      if (f === sortField) {
        th.classList.add("is-active-sort");
        if (icon) icon.textContent = sortDir === "asc" ? " ▲" : " ▼";
      } else {
        th.classList.remove("is-active-sort");
        if (icon) icon.textContent = " ⇅";
      }
    });
  }

  function getFilteredReportRows() {
    const fFromD = $("repFromDate").value;
    const fToD = $("repToDate").value;
    const fFromT = $("repFromTimeVal").value;
    const fToT = $("repToTimeVal").value;
    const fAg = $("repFilterAg").value || "ALL";
    const fCh = $("repFilterCh").value || "ALL";
    const fSt = $("repFilterStatus").value || "ALL";
    const fCust = ($("repFilterCustomer") && $("repFilterCustomer").value) || "ALL";
    const fOp = ($("repFilterOperator") && $("repFilterOperator").value) || "ALL";
    const fMach = ($("repFilterMachine") && $("repFilterMachine").value) || "ALL";
    const fItem = ($("repFilterItem") && $("repFilterItem").value) || "ALL";
    const q = ($("repSearchInput").value || "").trim().toLowerCase();

    const filtered = State.measurements.filter((m) => {
      if (fAg !== "ALL" && m.agId !== fAg) return false;
      if (fCh !== "ALL" && m.chId !== fCh) return false;
      if (fSt !== "ALL" && m.status !== fSt) return false;
      if (fFromD && m.dateIso && m.dateIso < fFromD) return false;
      if (fToD && m.dateIso && m.dateIso > fToD) return false;
      if (fFromT && m.time && m.time < fFromT) return false;
      if (fToT && m.time && m.time > fToT) return false;

      // Filter by Customer
      if (fCust !== "ALL" && String(m.customer || "").trim() !== fCust) return false;

      // Filter by Operator
      if (fOp !== "ALL") {
        const opName = resolveOperatorName(m.user_id);
        const rawOp = String(m.user_id || "").trim();
        if (opName !== fOp && rawOp !== fOp) return false;
      }

      // Filter by Machine
      if (fMach !== "ALL") {
        const machName = resolveMachineName(m.machine_id);
        const rawMach = String(m.machine_id || "").trim();
        if (machName !== fMach && rawMach !== fMach) return false;
      }

      // Filter by Item
      if (fItem !== "ALL" && String(m.item || "").trim() !== fItem) return false;

      if (q) {
        const hay = `${m.agId} ${m.chId} ${m.reading} ${resolveMachineName(m.machine_id)} ${resolveOperatorName(m.user_id)} ${m.item} ${m.customer} ${m.component_id}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    // Apply Sorting based on State.reportSort (Customer, Operator, Machine, Item, DateTime, Reading, Deviation, Status)
    const sortField = (State.reportSort && State.reportSort.field) || "datetime";
    const sortDir = (State.reportSort && State.reportSort.direction === "desc") ? -1 : 1;

    filtered.sort((a, b) => {
      if (sortField === "customer") {
        const va = String(a.customer || "").trim().toLowerCase();
        const vb = String(b.customer || "").trim().toLowerCase();
        return va.localeCompare(vb) * sortDir;
      }
      if (sortField === "operator") {
        const va = String(resolveOperatorName(a.user_id) || a.user_id || "").trim().toLowerCase();
        const vb = String(resolveOperatorName(b.user_id) || b.user_id || "").trim().toLowerCase();
        return va.localeCompare(vb) * sortDir;
      }
      if (sortField === "machine") {
        const va = String(resolveMachineName(a.machine_id) || a.machine_id || "").trim().toLowerCase();
        const vb = String(resolveMachineName(b.machine_id) || b.machine_id || "").trim().toLowerCase();
        return va.localeCompare(vb) * sortDir;
      }
      if (sortField === "item") {
        const va = String(a.item || "").trim().toLowerCase();
        const vb = String(b.item || "").trim().toLowerCase();
        return va.localeCompare(vb) * sortDir;
      }
      if (sortField === "reading") {
        const numA = parseFloat(a.reading) || 0;
        const numB = parseFloat(b.reading) || 0;
        return (numA - numB) * sortDir;
      }
      if (sortField === "deviation") {
        const devA = (parseFloat(a.reading) - parseFloat(a.drawing)) || 0;
        const devB = (parseFloat(b.reading) - parseFloat(b.drawing)) || 0;
        return (devA - devB) * sortDir;
      }
      if (sortField === "status") {
        const order = { ACCEPTED: 1, REWORK: 2, REJECTED: 3 };
        const stA = order[String(a.status || "").toUpperCase()] || 9;
        const stB = order[String(b.status || "").toUpperCase()] || 9;
        return (stA - stB) * sortDir;
      }
      // Default: datetime
      const dtA = (a.dateIso || a.date || "") + " " + (a.time || "");
      const dtB = (b.dateIso || b.date || "") + " " + (b.time || "");
      return dtA.localeCompare(dtB) * sortDir;
    });

    return filtered;
  }

  function getShortlistedSpcRows() {
    const filtered = (State.reportFiltered && State.reportFiltered.length > 0)
      ? State.reportFiltered
      : getFilteredReportRows();
    if (State.reportSelectedIds && State.reportSelectedIds.size > 0) {
      const picked = filtered.filter((r) => State.reportSelectedIds.has(r.id));
      if (picked.length > 0) return picked;
    }
    return filtered;
  }

  function updateReportSelectionUi() {
    const rows = State.reportFiltered || [];
    const visibleIds = new Set(rows.map((r) => r.id));
    // Prune stale selections not in current filter
    if (State.reportSelectedIds) {
      Array.from(State.reportSelectedIds).forEach((id) => {
        if (!visibleIds.has(id)) State.reportSelectedIds.delete(id);
      });
    }
    const selCount = State.reportSelectedIds ? State.reportSelectedIds.size : 0;
    const scopeAg = ($("repFilterAg") && $("repFilterAg").value !== "ALL") ? $("repFilterAg").value : "All Gauges";
    const scopeCh = ($("repFilterCh") && $("repFilterCh").value !== "ALL") ? $("repFilterCh").value : "All Channels";

    if ($("repActiveScopeNote")) {
      $("repActiveScopeNote").textContent = selCount > 0
        ? `${selCount} of ${rows.length} row(s) shortlisted via checkbox · Scope: ${scopeAg} · ${scopeCh}`
        : `${rows.length} shortlisted record(s) (${scopeAg} · ${scopeCh}) · Tick rows or click 📊 SPC Analysis to analyze all ${rows.length}`;
    }
    if ($("repClearSelBtn")) $("repClearSelBtn").style.display = selCount > 0 ? "" : "none";
    if ($("repInlineSpcBtn")) {
      const targetN = selCount > 0 ? selCount : rows.length;
      $("repInlineSpcBtn").textContent = State.reportSpcOpen
        ? `📊 Refresh SPC Analysis (${targetN} pts)`
        : `📊 Run SPC Analysis (${targetN} pts)`;
    }
    if ($("repSelectAllChk")) {
      const maxCheckable = Math.min(rows.length, 600);
      $("repSelectAllChk").checked = (maxCheckable > 0 && selCount >= maxCheckable);
      $("repSelectAllChk").indeterminate = (selCount > 0 && selCount < maxCheckable);
    }
  }

  function toggleReportSpc(open, scrollToSection) {
    State.reportSpcOpen = !!open;
    const pane = $("repSpcPane");
    if (pane) pane.classList.toggle("active", State.reportSpcOpen);
    if ($("repOpenSpcBtn")) {
      $("repOpenSpcBtn").textContent = State.reportSpcOpen ? "📊 Hide SPC Analysis" : "📊 SPC Analysis";
    }
    updateReportSelectionUi();
    if (State.reportSpcOpen) {
      runSpcAnalysis();
      if (scrollToSection && pane) {
        setTimeout(() => { pane.scrollIntoView({ behavior: "smooth", block: "start" }); }, 60);
      }
    }
  }
  window.pcToggleReportSpc = toggleReportSpc;

  function renderReportsView() {
    populateReportFilterDropdowns();
    updateReportSortHeadersUi();

    const agSel = $("repFilterAg");
    const chSel = $("repFilterCh");
    const curAg = agSel.value || "ALL";
    const ags = getDetectedAgList();
    agSel.innerHTML = `<option value="ALL">All Gauges</option>` + ags.map((a) => `<option value="${a}">${a}</option>`).join("");
    agSel.value = ags.includes(curAg) ? curAg : "ALL";

    const curCh = chSel.value || "ALL";
    const chs = agSel.value !== "ALL"
      ? getDetectedChList(agSel.value)
      : Array.from(new Set(ags.flatMap((a) => getDetectedChList(a)))).sort();
    chSel.innerHTML = `<option value="ALL">All Channels</option>` + chs.map((c) => `<option value="${c}">${c}</option>`).join("");
    chSel.value = chs.includes(curCh) ? curCh : "ALL";

    // Synchronize modern custom selects for all report filters
    ["repFilterAg", "repFilterCh", "repFilterStatus", "repFilterCustomer", "repFilterOperator", "repFilterMachine", "repFilterItem"].forEach((id) => {
      if ($(id)) syncCustomSelect(id);
    });

    const rows = getFilteredReportRows();
    State.reportFiltered = rows;

    $("repKpiTotal").textContent = String(rows.length);
    $("repKpiAccept").textContent = String(rows.filter((r) => r.status === "ACCEPTED").length);
    $("repKpiRework").textContent = String(rows.filter((r) => r.status === "REWORK").length);
    $("repKpiReject").textContent = String(rows.filter((r) => r.status === "REJECTED").length);

    const tbody = $("repTableBody");
    if (rows.length === 0) {
      tbody.innerHTML = `<tr><td colspan="14" style="text-align:center; padding:24px; color:var(--text-400);">No records match the selected filters.</td></tr>`;
    } else {
      tbody.innerHTML = rows.slice(0, 600).map((m, i) => {
        const dev = parseFloat(m.reading) - parseFloat(m.drawing);
        const devStr = isNaN(dev) ? "--" : ((dev >= 0 ? "+" : "") + dev.toFixed(4));
        const stUpper = String(m.status || "").toUpperCase();
        const rowCls = stUpper === "REJECTED" ? "rep-row-reject" : (stUpper === "REWORK" ? "rep-row-rework" : "rep-row-accept");
        const stCls = stUpper === "REJECTED" ? "badge-reject" : (stUpper === "REWORK" ? "badge-rework" : "badge-accept");
        const isChecked = State.reportSelectedIds && State.reportSelectedIds.has(m.id);
        return `<tr class="${rowCls} ${isChecked ? "is-selected" : ""}">
          <td style="text-align:center;"><input type="checkbox" class="rep-row-chk rep-item-chk" data-rid="${Core.escapeHtml(m.id)}" ${isChecked ? "checked" : ""} /></td>
          <td class="mono">${i + 1}</td>
          <td class="mono">${Core.escapeHtml(m.date)}</td>
          <td class="mono">${Core.escapeHtml(m.time)}</td>
          <td><span class="badge badge-ag">${m.agId}</span></td>
          <td><span class="badge badge-ch">${m.chId}</span></td>
          <td class="mono" style="font-weight:800;">${m.reading}</td>
          <td class="mono">${m.drawing}</td>
          <td class="mono">${devStr}</td>
          <td><span class="badge ${stCls}">${m.status}</span></td>
          <td>${Core.escapeHtml(resolveMachineName(m.machine_id))}</td>
          <td>${Core.escapeHtml(resolveOperatorName(m.user_id))}</td>
          <td>${Core.escapeHtml(m.item || "--")}</td>
          <td>${Core.escapeHtml(m.customer || "--")}</td>
        </tr>`;
      }).join("");

      tbody.querySelectorAll(".rep-item-chk").forEach((chk) => {
        chk.addEventListener("change", () => {
          const rid = chk.getAttribute("data-rid");
          if (chk.checked) State.reportSelectedIds.add(rid);
          else State.reportSelectedIds.delete(rid);
          const tr = chk.closest("tr");
          if (tr) tr.classList.toggle("is-selected", chk.checked);
          updateReportSelectionUi();
          if (State.reportSpcOpen) runSpcAnalysis();
        });
      });
    }

    updateReportSelectionUi();
    if ($("repSpcPane")) $("repSpcPane").classList.toggle("active", State.reportSpcOpen);
    if ($("repOpenSpcBtn")) {
      $("repOpenSpcBtn").textContent = State.reportSpcOpen ? "📊 Hide SPC Analysis" : "📊 SPC Analysis";
    }
    if (State.reportSpcOpen) {
      runSpcAnalysis();
    }
  }

  function exportRowsToCsv(rows, filename) {
    if (!rows || rows.length === 0) { showToast("No rows to export.", "err"); return; }
    const header = ["Date", "Time", "Air Gauge", "Channel", "Reading (mm)", "Drawing (mm)", "Deviation (mm)", "Status", "Machine", "Operator", "Item", "Customer", "Component ID"];
    const lines = [header.map((h) => `"${h}"`).join(",")];
    rows.forEach((m) => {
      const dev = (parseFloat(m.reading) - parseFloat(m.drawing));
      const vals = [m.date, m.time, m.agId, m.chId, m.reading, m.drawing, isNaN(dev) ? "" : dev.toFixed(4), m.status, resolveMachineName(m.machine_id), resolveOperatorName(m.user_id), m.item || "", m.customer || "", m.component_id || ""];
      lines.push(vals.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(","));
    });
    const blob = new Blob([lines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
    showToast(`Exported ${rows.length} rows to ${filename}`, "ok");
  }

  function printProductionReportPdf() {
    const rows = State.reportFiltered || [];
    const org = (State.auth.organization && State.auth.organization.name) || "Cherry Precision Products";
    const acc = rows.filter((r) => r.status === "ACCEPTED").length;
    const rew = rows.filter((r) => r.status === "REWORK").length;
    const rej = rows.filter((r) => r.status === "REJECTED").length;
    const area = $("printableReportArea");
    area.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #E11D48; padding-bottom:10px; margin-bottom:14px;">
        <img src="assets/cherry_full_logo.png" style="height:42px;" />
        <div style="text-align:right;">
          <h2 style="margin:0; font-size:18px;">PRODUCTION INSPECTION REPORT</h2>
          <div style="font-size:11px; color:#475569;">${Core.escapeHtml(org)} · Generated ${new Date().toLocaleString()}</div>
        </div>
      </div>
      <div style="display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-bottom:14px; font-size:12px;">
        <div style="border:1px solid #CBD5E1; padding:8px; border-radius:8px;"><b>Total:</b> ${rows.length}</div>
        <div style="border:1px solid #A7F3D0; padding:8px; border-radius:8px; color:#059669;"><b>Accepted:</b> ${acc}</div>
        <div style="border:1px solid #FDE68A; padding:8px; border-radius:8px; color:#D97706;"><b>Rework:</b> ${rew}</div>
        <div style="border:1px solid #FECDD3; padding:8px; border-radius:8px; color:#E11D48;"><b>Rejected:</b> ${rej}</div>
      </div>
      <table style="width:100%; border-collapse:collapse; font-size:10.5px;">
        <thead><tr style="background:#F1F5F9;">
          <th style="border:1px solid #CBD5E1; padding:5px;">#</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Date</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Time</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">AG / CH</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Reading</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Drawing</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Status</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Machine</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Operator</th>
        </tr></thead>
        <tbody>
          ${rows.slice(0, 400).map((m, i) => {
            const stUpper = String(m.status || "").toUpperCase();
            const bg = stUpper === "REJECTED" ? "#FEE2E2" : (stUpper === "REWORK" ? "#FFEDD5" : "#DCFCE7");
            const clr = stUpper === "REJECTED" ? "#7F1D1D" : (stUpper === "REWORK" ? "#7C2D12" : "#14532D");
            const bdr = stUpper === "REJECTED" ? "#FECACA" : (stUpper === "REWORK" ? "#FED7AA" : "#BBF7D0");
            return `<tr style="background:${bg}; color:${clr};">
              <td style="border:1px solid ${bdr}; padding:4px;">${i + 1}</td>
              <td style="border:1px solid ${bdr}; padding:4px;">${m.date}</td>
              <td style="border:1px solid ${bdr}; padding:4px;">${m.time}</td>
              <td style="border:1px solid ${bdr}; padding:4px;">${m.agId} · ${m.chId}</td>
              <td style="border:1px solid ${bdr}; padding:4px; font-weight:700;">${m.reading}</td>
              <td style="border:1px solid ${bdr}; padding:4px;">${m.drawing}</td>
              <td style="border:1px solid ${bdr}; padding:4px; font-weight:800;">${m.status}</td>
              <td style="border:1px solid ${bdr}; padding:4px;">${Core.escapeHtml(resolveMachineName(m.machine_id))}</td>
              <td style="border:1px solid ${bdr}; padding:4px;">${Core.escapeHtml(resolveOperatorName(m.user_id))}</td>
            </tr>`;
          }).join("")}
        </tbody>
      </table>`;
    window.print();
  }

  // ============================================================
  // INLINE SPC ANALYSIS & DETAILED MATHEMATICS INSIDE REPORT PAGE
  // (Never navigates away — expands directly on Report Page with
  //  Step-by-Step Math Formulas, 10-Col Subgroup Sheet, Control
  //  Limits, Cp/Cpk/Pp/Ppk, Histogram Calculations & Charts)
  // ============================================================
  function normalCdfApprox(z) {
    // Abramowitz & Stegun 7.1.26 erf approximation (max err 1.5e-7)
    const sign = z < 0 ? -1 : 1;
    const x = Math.abs(z) / Math.SQRT2;
    const t = 1 / (1 + 0.3275911 * x);
    const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
    return 0.5 * (1 + sign * y);
  }

  function openStationInAnalysis(ag, ch) {
    State.reportSpcOpen = true;
    State.reportSelectedIds.clear();
    navigateTo("viewReports");
    if (ag && $("repFilterAg")) $("repFilterAg").value = ag;
    renderReportsView();
    if (ch && $("repFilterCh")) $("repFilterCh").value = ch;
    if ($("spcNomInput")) $("spcNomInput").value = "";
    if ($("spcLslInput")) $("spcLslInput").value = "";
    if ($("spcUslInput")) $("spcUslInput").value = "";
    renderReportsView();
    toggleReportSpc(true, true);
  }

  function renderSpcMathBreakdown(spc, nums, tolMeta) {
    // Detailed SPC Mathematics removed as requested by user
  }

  function closeSpcChartExpand() {
    const modal = $("spcChartExpandModal");
    if (modal) modal.classList.remove("active");
    document.body.style.overflow = "";
  }

  function openSpcChartExpand(chartType) {
    const data = State.lastSpcResult;
    if (!data || !data.spc || !data.spc.valid) {
      showToast("Run SPC Analysis first before expanding chart.", "info");
      return;
    }

    const { spc, ag, ch, rows, nums, tolMeta } = data;
    const modal = $("spcChartExpandModal");
    const badgeEl = $("spcFsBadge");
    const titleEl = $("spcFsTitle");
    const subEl = $("spcFsSub");
    const metaEl = $("spcFsMetaLimits");
    const bodyEl = $("spcFsBody");
    if (!modal || !bodyEl) return;

    const fmt4 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(4) : "--";
    const fmt5 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(5) : "--";
    const fmt2 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(2) : "--";

    if (chartType === "xbar") {
      badgeEl.textContent = "EXPANDED VIEW · X-BAR";
      badgeEl.className = "badge badge-primary";
      titleEl.textContent = "X-Bar (Mean) Control Chart";
      subEl.textContent = `Station: ${ag} · Channel: ${ch} · Subgroup Size n=${spc.subgroupSize} · ${spc.numSubgroups} Subgroups (${spc.count} Readings)`;
      metaEl.textContent = `UCL: ${fmt4(spc.xbarUcl)} | CL (X̄̄): ${fmt4(spc.xDoubleBar)} | LCL: ${fmt4(spc.xbarLcl)}`;

      const chartSvg = Core.renderControlChartSvg(
        spc.subgroups.map((s) => s.xbar),
        spc.xbarUcl,
        spc.xDoubleBar,
        spc.xbarLcl,
        "X-Bar (Mean) Chart",
        1160,
        420
      );

      bodyEl.innerHTML = `
        <div class="spc-fs-chart-box">${chartSvg}</div>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:12px;">
          <div style="background:#FFF5F5; border:1px solid #FECDD3; border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--cherry-dark); margin-bottom:4px;">Upper Control Limit (UCL)</div>
            <div class="mono" style="font-size:18px; font-weight:900; color:var(--cherry-dark);">${fmt4(spc.xbarUcl)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">X̄̄ + A₂·R̄ (A₂ = ${spc.A2})</div>
          </div>
          <div style="background:#F0FDF4; border:1px solid #BBF7D0; border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--emerald); margin-bottom:4px;">Grand Mean (CL = X̄̄)</div>
            <div class="mono" style="font-size:18px; font-weight:900; color:var(--emerald);">${fmt4(spc.xDoubleBar)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">Average of ${spc.numSubgroups} Subgroup Means</div>
          </div>
          <div style="background:#FFF5F5; border:1px solid #FECDD3; border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--cherry-dark); margin-bottom:4px;">Lower Control Limit (LCL)</div>
            <div class="mono" style="font-size:18px; font-weight:900; color:var(--cherry-dark);">${fmt4(spc.xbarLcl)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">X̄̄ − A₂·R̄ (A₂ = ${spc.A2})</div>
          </div>
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--text-700); margin-bottom:4px;">Within-Subgroup Sigma (σ̂)</div>
            <div class="mono" style="font-size:18px; font-weight:900; color:var(--text-900);">${fmt5(spc.sigmaWithin)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">σ̂ = R̄ / d₂ (d₂ = ${spc.d2})</div>
          </div>
        </div>`;

    } else if (chartType === "r") {
      badgeEl.textContent = "EXPANDED VIEW · RANGE";
      badgeEl.className = "badge badge-primary";
      titleEl.textContent = "R (Range) Control Chart";
      subEl.textContent = `Station: ${ag} · Channel: ${ch} · Subgroup Size n=${spc.subgroupSize} · ${spc.numSubgroups} Subgroups (${spc.count} Readings)`;
      metaEl.textContent = `UCL: ${fmt4(spc.rUcl)} | CL (R̄): ${fmt4(spc.rBar)} | LCL: ${fmt4(spc.rLcl)}`;

      const chartSvg = Core.renderControlChartSvg(
        spc.subgroups.map((s) => s.range),
        spc.rUcl,
        spc.rBar,
        spc.rLcl,
        "R (Range) Chart",
        1160,
        420
      );

      bodyEl.innerHTML = `
        <div class="spc-fs-chart-box">${chartSvg}</div>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:12px;">
          <div style="background:#FFF5F5; border:1px solid #FECDD3; border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--cherry-dark); margin-bottom:4px;">Upper Range Limit (UCL_R)</div>
            <div class="mono" style="font-size:18px; font-weight:900; color:var(--cherry-dark);">${fmt4(spc.rUcl)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">D₄ × R̄ (D₄ = ${spc.D4})</div>
          </div>
          <div style="background:#EFF6FF; border:1px solid #BFDBFE; border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:#1D4ED8; margin-bottom:4px;">Average Range (CL = R̄)</div>
            <div class="mono" style="font-size:18px; font-weight:900; color:#1D4ED8;">${fmt4(spc.rBar)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">Mean Range across ${spc.numSubgroups} Subgroups</div>
          </div>
          <div style="background:#FFF5F5; border:1px solid #FECDD3; border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--cherry-dark); margin-bottom:4px;">Lower Range Limit (LCL_R)</div>
            <div class="mono" style="font-size:18px; font-weight:900; color:var(--cherry-dark);">${fmt4(spc.rLcl)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">D₃ × R̄ (D₃ = ${spc.D3})</div>
          </div>
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--text-700); margin-bottom:4px;">Range Spread (Rmax − Rmin)</div>
            <div class="mono" style="font-size:18px; font-weight:900; color:var(--text-900);">${(Math.max(...spc.subgroups.map(s => s.range)) - Math.min(...spc.subgroups.map(s => s.range))).toFixed(4)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">d₂ = ${spc.d2} · D₃ = ${spc.D3} · D₄ = ${spc.D4}</div>
          </div>
        </div>`;

    } else if (chartType === "histogram") {
      badgeEl.textContent = "EXPANDED VIEW · HISTOGRAM";
      badgeEl.className = "badge badge-primary";
      titleEl.textContent = "Capability Histogram & Frequency Distribution Table";
      subEl.textContent = `Station: ${ag} · Channel: ${ch} · Total Readings: ${spc.count} · Out of Spec: ${spc.outOfSpec} · Subgroup Size n=${spc.subgroupSize}`;
      metaEl.textContent = `Cp: ${fmt2(spc.cp)} | Cpk: ${fmt2(spc.cpk)} (${spc.rating})`;

      const histSvg = Core.renderHistogramSvg(spc, 1160, 360);

      let cumPct = 0;
      const rowsHtml = spc.bins.map((b) => {
        cumPct = Math.min(100, cumPct + b.pct);
        const barW = Math.max(2, Math.min(100, b.pct * 2.5));
        return `
          <tr>
            <td class="mono" style="font-weight:700; color:var(--text-900);">${b.start.toFixed(4)} – ${b.end.toFixed(4)}</td>
            <td class="mono" style="color:var(--text-700);">${b.mid.toFixed(4)}</td>
            <td class="mono" style="font-weight:900; font-size:13px; color:var(--text-900);">${b.count}</td>
            <td class="mono" style="font-weight:700;">${b.pct.toFixed(1)}%</td>
            <td class="mono" style="color:var(--text-600);">${cumPct.toFixed(1)}%</td>
            <td style="min-width:140px;">
              <div style="display:flex; align-items:center; gap:8px;">
                <div style="flex:1; background:#F1F5F9; border-radius:999px; height:8px; overflow:hidden;">
                  <div style="width:${barW}%; background:linear-gradient(90deg, #E11D48, #F43F5E); height:100%; border-radius:999px;"></div>
                </div>
                <span class="mono" style="font-size:10.5px; color:var(--text-500); width:32px;">${b.pct.toFixed(0)}%</span>
              </div>
            </td>
          </tr>`;
      }).join("");

      const procW = 6 * spc.sigmaWithin;
      const specW = spc.hasTol ? (spc.usl - spc.lsl) : null;
      const dCenter = spc.hasTol ? ((spc.usl + spc.lsl) / 2) : null;
      const numClasses = spc.bins.length;
      const classInt = numClasses > 0 ? (spc.bins[0].end - spc.bins[0].start) : null;
      const shiftD = dCenter !== null ? Math.abs(spc.mean - dCenter) : null;

      bodyEl.innerHTML = `
        <!-- TOP: HISTOGRAM GRAPH -->
        <div class="spc-fs-chart-box">${histSvg}</div>

        <!-- DIRECTLY BELOW: FREQUENCY DISTRIBUTION TABLE FULL WIDTH -->
        <div class="card" style="margin-bottom:0; border:1.5px solid var(--border-light); box-shadow:none; padding:16px 18px;">
          <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px; flex-wrap:wrap; gap:8px;">
            <div>
              <h4 style="margin:0; font-size:14px; font-weight:800; color:var(--text-900);">Frequency Distribution Table</h4>
              <div style="font-size:11px; color:var(--text-500); font-weight:600;">Full breakdown across ${numClasses} class intervals with relative and cumulative frequency share</div>
            </div>
            <span class="badge badge-nonop mono" style="font-size:11px;">Class Interval (h): ${fmt4(classInt)} mm</span>
          </div>
          <div class="table-wrap" style="max-height:340px; overflow-y:auto; border:1px solid var(--border-light); border-radius:10px;">
            <table class="data-table">
              <thead>
                <tr>
                  <th style="position:sticky; top:0; background:#F8FAFC; z-index:2;">Class Interval (mm)</th>
                  <th style="position:sticky; top:0; background:#F8FAFC; z-index:2;">Midpoint (mm)</th>
                  <th style="position:sticky; top:0; background:#F8FAFC; z-index:2;">Frequency (f)</th>
                  <th style="position:sticky; top:0; background:#F8FAFC; z-index:2;">% Share</th>
                  <th style="position:sticky; top:0; background:#F8FAFC; z-index:2;">Cumulative %</th>
                  <th style="position:sticky; top:0; background:#F8FAFC; z-index:2;">Distribution Profile</th>
                </tr>
              </thead>
              <tbody>${rowsHtml}</tbody>
            </table>
          </div>
        </div>

        <!-- QUICK SUMMARY CARDS -->
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:10px;">
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:10px 12px;">
            <div style="font-size:10.5px; color:var(--text-500); font-weight:700;">Process Width (6σ̂)</div>
            <div class="mono" style="font-size:15px; font-weight:900; color:var(--text-900);">${fmt4(procW)} mm</div>
          </div>
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:10px 12px;">
            <div style="font-size:10.5px; color:var(--text-500); font-weight:700;">Spec Width (S)</div>
            <div class="mono" style="font-size:15px; font-weight:900; color:var(--text-900);">${fmt4(specW)} mm</div>
          </div>
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:10px 12px;">
            <div style="font-size:10.5px; color:var(--text-500); font-weight:700;">Design Center (D)</div>
            <div class="mono" style="font-size:15px; font-weight:900; color:var(--text-900);">${fmt4(dCenter)} mm</div>
          </div>
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:10px 12px;">
            <div style="font-size:10.5px; color:var(--text-500); font-weight:700;">Shift |X̄ − D|</div>
            <div class="mono" style="font-size:15px; font-weight:900; color:var(--text-900);">${fmt4(shiftD)} mm</div>
          </div>
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:10px 12px;">
            <div style="font-size:10.5px; color:var(--text-500); font-weight:700;">Total Range (R)</div>
            <div class="mono" style="font-size:15px; font-weight:900; color:var(--text-900);">${fmt4(spc.totalRange)} mm</div>
          </div>
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:10px 12px;">
            <div style="font-size:10.5px; color:var(--text-500); font-weight:700;">Cp / Cpk</div>
            <div class="mono" style="font-size:15px; font-weight:900; color:var(--cherry-dark);">${fmt2(spc.cp)} / ${fmt2(spc.cpk)}</div>
          </div>
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:10px 12px;">
            <div style="font-size:10.5px; color:var(--text-500); font-weight:700;">Pp / Ppk</div>
            <div class="mono" style="font-size:15px; font-weight:900; color:#B45309;">${fmt2(spc.pp)} / ${fmt2(spc.ppk)}</div>
          </div>
        </div>`;

    } else if (chartType === "overall") {
      badgeEl.textContent = "EXPANDED VIEW · OVERALL DATA";
      badgeEl.className = "badge badge-primary";
      titleEl.textContent = "Overall Shortlisted Data Graph (Run Chart)";
      subEl.textContent = `All ${rows.length} shortlisted readings in sequence with Nominal, Tolerance & Control Bands`;
      metaEl.textContent = `Nominal: ${spc.hasTol ? fmt4(spc.nominal) : "--"} | LSL: ${spc.hasTol ? fmt4(spc.lsl) : "--"} | USL: ${spc.hasTol ? fmt4(spc.usl) : "--"}`;

      const pts = rows.map((r, i) => ({
        idx: i + 1,
        val: parseFloat(r.reading),
        status: r.status,
        date: r.date,
        time: r.time,
        reading: r.reading,
        drawing: r.drawing
      })).filter((p) => !isNaN(p.val));

      const tolObj = spc.hasTol ? spc : (getToleranceFor(ag, ch) || null);
      const chartSvg = Core.renderRunChartSvg(pts, tolObj, 1160, 440, { showValLabels: pts.length <= 60 });

      bodyEl.innerHTML = `
        <div class="spc-fs-chart-box">${chartSvg}</div>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:12px;">
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--text-600); margin-bottom:4px;">Shortlisted Readings</div>
            <div class="mono" style="font-size:20px; font-weight:900; color:var(--text-900);">${pts.length}</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">In-Spec: ${pts.length - spc.outOfSpec} · Out: ${spc.outOfSpec}</div>
          </div>
          <div style="background:#F0FDF4; border:1px solid #BBF7D0; border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--emerald); margin-bottom:4px;">Grand Mean (X̄)</div>
            <div class="mono" style="font-size:20px; font-weight:900; color:var(--emerald);">${fmt4(spc.mean)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">Across all shortlisted readings</div>
          </div>
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--text-600); margin-bottom:4px;">Minimum Reading</div>
            <div class="mono" style="font-size:20px; font-weight:900; color:var(--text-900);">${fmt4(spc.min)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">Lowest recorded value</div>
          </div>
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--text-600); margin-bottom:4px;">Maximum Reading</div>
            <div class="mono" style="font-size:20px; font-weight:900; color:var(--text-900);">${fmt4(spc.max)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">Highest recorded value</div>
          </div>
          <div style="background:#FFF5F5; border:1px solid #FECDD3; border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--cherry-dark); margin-bottom:4px;">Total Spread (Range)</div>
            <div class="mono" style="font-size:20px; font-weight:900; color:var(--cherry-dark);">${fmt4(spc.totalRange)} mm</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">Xmax − Xmin</div>
          </div>
        </div>`;
    }

    modal.classList.add("active");
    document.body.style.overflow = "hidden";
  }

  function runSpcAnalysis() {
    const sgSize = parseInt(($("spcSubgroupSel") && $("spcSubgroupSel").value) || "5", 10) || 5;
    const shortlistedRows = getShortlistedSpcRows();
    const rows = shortlistedRows.slice().reverse(); // chronological order for subgrouping
    const usingSelection = State.reportSelectedIds && State.reportSelectedIds.size > 0;

    const selAg = $("repFilterAg") ? $("repFilterAg").value : "ALL";
    const selCh = $("repFilterCh") ? $("repFilterCh").value : "ALL";
    const uniqueStations = Array.from(new Set(rows.map((r) => `${r.agId}|${r.chId}`)));
    let scopeAg = selAg !== "ALL" ? selAg : (uniqueStations.length === 1 ? uniqueStations[0].split("|")[0] : "ALL");
    let scopeCh = selCh !== "ALL" ? selCh : (uniqueStations.length === 1 ? uniqueStations[0].split("|")[1] : "ALL");

    // Resolve Tolerance: manual override -> station configured tolerance -> auto-derived from shortlisted readings
    let tol = (scopeAg !== "ALL" && scopeCh !== "ALL") ? getToleranceFor(scopeAg, scopeCh) : null;
    let isAutoTol = false;
    let tolMeta = "Configured Station Tolerance";
    const mNom = parseFloat($("spcNomInput") ? $("spcNomInput").value : "");
    const mLsl = parseFloat($("spcLslInput") ? $("spcLslInput").value : "");
    const mUsl = parseFloat($("spcUslInput") ? $("spcUslInput").value : "");

    const nums = rows.map((r) => parseFloat(r.reading)).filter((v) => !isNaN(v));

    if (!isNaN(mLsl) && !isNaN(mUsl) && mUsl > mLsl) {
      tol = { defined: true, nominal: !isNaN(mNom) ? mNom : (mLsl + mUsl) / 2, lsl: mLsl, usl: mUsl };
      tolMeta = "Manual Spec Override";
    } else if (tol && tol.defined) {
      if ($("spcNomInput") && !$("spcNomInput").value) $("spcNomInput").placeholder = String(tol.nominal);
      if ($("spcLslInput") && !$("spcLslInput").value) $("spcLslInput").placeholder = String(tol.lsl);
      if ($("spcUslInput") && !$("spcUslInput").value) $("spcUslInput").placeholder = String(tol.usl);
    } else if (nums.length >= 2) {
      const drawVals = rows.map((r) => parseFloat(r.drawing)).filter((v) => !isNaN(v) && v > 0);
      const meanV = nums.reduce((a, b) => a + b, 0) / nums.length;
      const nom = drawVals.length ? drawVals[drawVals.length - 1] : meanV;
      const maxDev = Math.max(...nums.map((v) => Math.abs(v - nom)), 0.005);
      const half = Math.max(0.015, maxDev * 1.15);
      tol = { defined: true, nominal: nom, lsl: nom - half, usl: nom + half };
      isAutoTol = true;
      tolMeta = "Auto-Derived Band";
    }

    const spc = Core.computeSpcStats(nums, tol, sgSize);
    State.lastSpcResult = { spc, ag: scopeAg, ch: scopeCh, rows, nums, isAutoTol, tolMeta };

    const setTxt = (id, val) => { const el = $(id); if (el) el.textContent = val; };
    const fmt4 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(4) : "--";
    const fmt2 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(2) : "--";

    renderSpcMathBreakdown(spc, nums, tolMeta);

    if (!spc.valid) {
      setTxt("spcRatingHeadline", spc.reason || "Need at least 2 shortlisted readings for SPC Analysis");
      setTxt("spcDatasetSummary", `${scopeAg} · ${scopeCh} · ${rows.length} reading(s)`);
      setTxt("spcHeroCpkBadge", "Cpk = --");
      setTxt("spcBadgeLtl", "LTL: --");
      setTxt("spcBadgeUtl", "UTL: --");
      ["spcClUclX", "spcClLclX", "spcClUclR", "spcClLclR", "spcClXbar", "spcClRbar",
       "spcCapSigma", "spcCapCpkl", "spcCapCpku", "spcCapCpk", "spcCapCp",
       "spcPerfStd", "spcPerfPpkl", "spcPerfPpku", "spcPerfPpk", "spcPerfPp",
       "spcHistP", "spcHistS", "spcHistRange", "spcHistD", "spcHistInt", "spcHistK", "spcHistMinMax", "spcHistN", "spcHistShift"
      ].forEach((id) => setTxt(id, "--"));
      if ($("spcMatrixHead")) $("spcMatrixHead").innerHTML = "";
      if ($("spcMatrixBody")) $("spcMatrixBody").innerHTML = `<tr><td style="padding:22px; color:var(--text-400);">Shortlist at least 2 readings above to generate the CHERRY_SPC subgroup sheet.</td></tr>`;
      if ($("spcXbarChartHost")) $("spcXbarChartHost").innerHTML = "";
      if ($("spcRChartHost")) $("spcRChartHost").innerHTML = "";
      if ($("spcHistChartHost")) $("spcHistChartHost").innerHTML = "";
      if ($("spcFreqBody")) $("spcFreqBody").innerHTML = "";
      if ($("spcOverallChartHost")) $("spcOverallChartHost").innerHTML = "";
      if ($("spcOverallChartSub")) $("spcOverallChartSub").textContent = "All shortlisted readings in sequence with Nominal & Tolerance limits";
      return;
    }

    const selNote = usingSelection ? "Selected Rows · " : "Shortlisted Filter · ";
    const mixedWarn = uniqueStations.length > 1 ? ` · ⚠️ ${uniqueStations.length} stations combined (filter AG/CH above for single station)` : "";
    setTxt("spcRatingHeadline", spc.rating);
    setTxt("spcDatasetSummary", `${selNote}${scopeAg} · ${scopeCh} · ${spc.count} readings (${spc.numSubgroups} subgroups × n=${spc.subgroupSize}, d2=${spc.d2})${mixedWarn}`);
    const heroBadge = $("spcHeroCpkBadge");
    if (heroBadge) {
      heroBadge.textContent = `Cpk = ${fmt2(spc.cpk)}`;
      heroBadge.className = "badge " + (spc.ratingTone === "emerald" ? "badge-accept" : (spc.ratingTone === "amber" ? "badge-rework" : "badge-reject"));
    }
    setTxt("spcBadgeLtl", `LTL: ${spc.hasTol ? fmt4(spc.lsl) : "--"}${isAutoTol ? " (Auto)" : ""}`);
    setTxt("spcBadgeUtl", `UTL: ${spc.hasTol ? fmt4(spc.usl) : "--"}${isAutoTol ? " (Auto)" : ""}`);

    // 1) CHERRY_SPC.py 10-Column Subgroup Sheet (S.No + C1..C10, X-Bar & R rows at bottom)
    const maxCols = Math.max(10, Math.min(20, spc.subgroups.length));
    const displaySubgroups = spc.subgroups.slice(-maxCols);
    const colCount = Math.max(10, displaySubgroups.length);
    if ($("spcMatrixSub")) {
      $("spcMatrixSub").textContent = `Showing ${displaySubgroups.length} subgroup(s) × n=${spc.subgroupSize} readings (with X̄ Mean & R Range rows)`;
    }
    if ($("spcMatrixHead")) {
      let hdr = `<tr><th>S.No</th>`;
      for (let c = 0; c < colCount; c++) {
        const sgIdx = (displaySubgroups[c] && displaySubgroups[c].index) ? displaySubgroups[c].index : (c + 1);
        hdr += `<th>C${sgIdx}</th>`;
      }
      hdr += `</tr>`;
      $("spcMatrixHead").innerHTML = hdr;
    }
    if ($("spcMatrixBody")) {
      let bodyHtml = "";
      for (let r = 0; r < spc.subgroupSize; r++) {
        bodyHtml += `<tr><td class="mat-sno mono">${r + 1}</td>`;
        for (let c = 0; c < colCount; c++) {
          const sg = displaySubgroups[c];
          const sgVals = sg ? (sg.values || sg.vals) : null;
          const v = (sgVals && sgVals[r] !== undefined) ? sgVals[r] : null;
          let cls = "";
          if (v !== null && spc.hasTol && (v < spc.lsl || v > spc.usl)) {
            cls = ` style="color:var(--cherry); font-weight:800; background:#FFF1F2;"`;
          }
          bodyHtml += `<td class="mono"${cls}>${v !== null ? v.toFixed(4) : ""}</td>`;
        }
        bodyHtml += `</tr>`;
      }
      bodyHtml += `<tr class="mat-avg-row"><td class="mat-sno">X̄</td>`;
      for (let c = 0; c < colCount; c++) {
        const sg = displaySubgroups[c];
        bodyHtml += `<td class="mono">${sg ? sg.xbar.toFixed(4) : ""}</td>`;
      }
      bodyHtml += `</tr>`;
      bodyHtml += `<tr class="mat-rng-row"><td class="mat-sno">R</td>`;
      for (let c = 0; c < colCount; c++) {
        const sg = displaySubgroups[c];
        bodyHtml += `<td class="mono">${sg ? sg.range.toFixed(4) : ""}</td>`;
      }
      bodyHtml += `</tr>`;
      $("spcMatrixBody").innerHTML = bodyHtml;
    }

    // 2) Right Card: Control Limits + Process Capability + Process Performance
    setTxt("spcClUclX", fmt4(spc.xbarUcl));
    setTxt("spcClLclX", fmt4(spc.xbarLcl));
    setTxt("spcClUclR", fmt4(spc.rUcl));
    setTxt("spcClLclR", fmt4(spc.rLcl));
    setTxt("spcClXbar", fmt4(spc.xDoubleBar));
    setTxt("spcClRbar", fmt4(spc.rBar));

    setTxt("spcCapSigma", fmt4(spc.sigmaWithin));
    setTxt("spcCapCpkl", fmt2(spc.cpkl));
    setTxt("spcCapCpku", fmt2(spc.cpku));
    setTxt("spcCapCpk", fmt2(spc.cpk));
    setTxt("spcCapCp", fmt2(spc.cp));

    setTxt("spcPerfStd", fmt4(spc.sigmaOverall));
    setTxt("spcPerfPpkl", fmt2(spc.ppkl));
    setTxt("spcPerfPpku", fmt2(spc.ppku));
    setTxt("spcPerfPpk", fmt2(spc.ppk));
    setTxt("spcPerfPp", fmt2(spc.pp));

    // 3) CHERRY_SPC.py Calculations for Histogram
    const procWidth = 6 * spc.sigmaWithin;
    const specWidth = spc.hasTol ? (spc.usl - spc.lsl) : null;
    const designCenter = spc.hasTol ? ((spc.usl + spc.lsl) / 2) : null;
    const numClasses = spc.bins.length;
    const classInterval = numClasses > 0 ? (spc.bins[0].end - spc.bins[0].start) : null;
    const shiftFromD = designCenter !== null ? Math.abs(spc.mean - designCenter) : null;

    setTxt("spcOosMeta", `Out of Spec: ${spc.outOfSpec} / ${spc.count}`);
    setTxt("spcHistP", fmt4(procWidth));
    setTxt("spcHistS", fmt4(specWidth));
    setTxt("spcHistRange", fmt4(spc.totalRange));
    setTxt("spcHistD", fmt4(designCenter));
    setTxt("spcHistInt", fmt4(classInterval));
    setTxt("spcHistK", String(numClasses));
    setTxt("spcHistMinMax", `${fmt4(spc.min)} – ${fmt4(spc.max)}`);
    setTxt("spcHistN", String(spc.count));
    setTxt("spcHistShift", fmt4(shiftFromD));

    // 4) X-Bar Chart, R-Chart, Capability Histogram & Frequency Distribution Table (with Cumulative %)
    setTxt("spcXbarLimits", `UCL ${fmt4(spc.xbarUcl)} · CL ${fmt4(spc.xDoubleBar)} · LCL ${fmt4(spc.xbarLcl)}`);
    setTxt("spcRLimits", `UCL ${fmt4(spc.rUcl)} · R̄ ${fmt4(spc.rBar)} · LCL ${fmt4(spc.rLcl)}`);

    $("spcXbarChartHost").innerHTML = Core.renderControlChartSvg(spc.subgroups.map((s) => s.xbar), spc.xbarUcl, spc.xDoubleBar, spc.xbarLcl, "X-Bar Chart");
    $("spcRChartHost").innerHTML = Core.renderControlChartSvg(spc.subgroups.map((s) => s.range), spc.rUcl, spc.rBar, spc.rLcl, "R Chart");
    $("spcHistChartHost").innerHTML = Core.renderHistogramSvg(spc);

    let cumPct = 0;
    $("spcFreqBody").innerHTML = spc.bins.map((b) => {
      cumPct = Math.min(100, cumPct + b.pct);
      return `<tr>
        <td class="mono">${b.start.toFixed(4)} – ${b.end.toFixed(4)}</td>
        <td class="mono">${b.mid.toFixed(4)}</td>
        <td class="mono" style="font-weight:800;">${b.count}</td>
        <td class="mono">${b.pct.toFixed(1)}%</td>
        <td class="mono">${cumPct.toFixed(1)}%</td>
      </tr>`;
    }).join("");

    // 5) Overall Shortlisted Data Run Chart (in sequence)
    if ($("spcOverallChartHost")) {
      const pts = rows.map((r, i) => ({
        idx: i + 1,
        val: parseFloat(r.reading),
        status: r.status,
        date: r.date,
        time: r.time,
        reading: r.reading,
        drawing: r.drawing
      })).filter((p) => !isNaN(p.val));

      $("spcOverallChartHost").innerHTML = Core.renderRunChartSvg(
        pts,
        spc.hasTol ? spc : tol,
        960,
        260,
        { showValLabels: pts.length <= 40 }
      );

      if ($("spcOverallChartSub")) {
        $("spcOverallChartSub").textContent = `${pts.length} readings shortlisted in sequence · Nominal: ${spc.hasTol ? fmt4(spc.nominal) : "--"} · LSL: ${spc.hasTol ? fmt4(spc.lsl) : "--"} · USL: ${spc.hasTol ? fmt4(spc.usl) : "--"}`;
      }
    }
  }

  function printSpcAnalysisPdf() {
    const data = State.lastSpcResult;
    if (!data || !data.spc || !data.spc.valid) { showToast("Run SPC Analysis first before printing PDF.", "err"); return; }
    const { spc, ag, ch } = data;
    const fmt2 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(2) : "--";
    const fmt4 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(4) : "--";
    const org = (State.auth.organization && State.auth.organization.name) || "Cherry Precision Products";

    $("printableReportArea").innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #E11D48; padding-bottom:10px; margin-bottom:12px;">
        <img src="assets/cherry_full_logo.png" style="height:40px;" />
        <div style="text-align:right;">
          <h2 style="margin:0; font-size:17px;">CHERRY SPC PROCESS CAPABILITY &amp; MATH REPORT</h2>
          <div style="font-size:11px; color:#475569;">${Core.escapeHtml(org)} · ${ag} · ${ch} · n=${spc.count} · ${new Date().toLocaleString()}</div>
        </div>
      </div>
      <div style="display:grid; grid-template-columns:repeat(4,1fr); gap:8px; margin-bottom:12px; font-size:11.5px;">
        <div style="border:1px solid #FECDD3; padding:8px; border-radius:8px;"><b>Cp / Cpk:</b> ${fmt2(spc.cp)} / <b>${fmt2(spc.cpk)}</b></div>
        <div style="border:1px solid #FDE68A; padding:8px; border-radius:8px;"><b>Pp / Ppk:</b> ${fmt2(spc.pp)} / <b>${fmt2(spc.ppk)}</b></div>
        <div style="border:1px solid #CBD5E1; padding:8px; border-radius:8px;"><b>X̄ / σ(W) / s:</b> ${fmt4(spc.mean)} / ${fmt4(spc.sigmaWithin)} / ${fmt4(spc.sigmaOverall)}</div>
        <div style="border:1px solid #CBD5E1; padding:8px; border-radius:8px;"><b>Rating:</b> ${Core.escapeHtml(spc.rating)}</div>
      </div>
      <div style="border:1px solid #CBD5E1; border-radius:8px; padding:6px; margin-top:10px;"><div style="font-size:11px; font-weight:800; margin-bottom:4px;">Overall Shortlisted Readings Trend</div>${$("spcOverallChartHost") ? $("spcOverallChartHost").innerHTML : ""}</div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:10px;">
        <div style="border:1px solid #CBD5E1; border-radius:8px; padding:6px;"><div style="font-size:11px; font-weight:800; margin-bottom:4px;">X-Bar Chart</div>${$("spcXbarChartHost").innerHTML}</div>
        <div style="border:1px solid #CBD5E1; border-radius:8px; padding:6px;"><div style="font-size:11px; font-weight:800; margin-bottom:4px;">R Chart</div>${$("spcRChartHost").innerHTML}</div>
      </div>
      <div style="border:1px solid #CBD5E1; border-radius:8px; padding:6px;"><div style="font-size:11px; font-weight:800; margin-bottom:4px;">Capability Histogram &amp; Normal Curve</div>${$("spcHistChartHost").innerHTML}</div>`;
    window.print();
  }

  // ============================================================
  // PAGE 7: SETTINGS & ALL PLANT MASTERS
  // ============================================================
  function renderSettingsActiveTab() {
    switch (State.activeSettingsTab) {
      case "tabComponentSetup": renderComponentSetupTab(); break;
      case "tabIdleTime": renderIdleTimeTab(); break;
      case "tabShiftTime": renderShiftTimeTab(); break;
      case "tabPlantCalendar": renderPlantCalendarTab(); break;
      case "tabIdleLog": renderIdleLogTab(); break;
      case "tabMachineMaster": renderMachineMasterTab(); break;
      case "tabItemMaster": renderItemMasterTab(); break;
      case "tabOperatorMaster": renderOperatorMasterTab(); break;
      case "tabCustomerMaster": renderCustomerMasterTab(); break;
      case "tabUserAccess": renderUserAccessTable(); break;
    }
  }

  // --- Modern Custom Select Dropdown Controller ---
  function syncCustomSelect(target) {
    const sel = typeof target === "string" ? $(target) : target;
    if (!sel || sel.tagName !== "SELECT") return;

    sel.style.display = "none";
    let wrap = sel.nextElementSibling;
    if (!wrap || !wrap.classList.contains("custom-select-wrap") || wrap.getAttribute("data-target-id") !== sel.id) {
      wrap = document.createElement("div");
      wrap.className = "custom-select-wrap";
      if (sel.id) wrap.setAttribute("data-target-id", sel.id);
      sel.insertAdjacentElement("afterend", wrap);
    }

    const curOpt = sel.options[sel.selectedIndex] || sel.options[0];
    const curVal = curOpt ? curOpt.value : "";
    const curText = curOpt ? curOpt.textContent : "";
    const isPlaceholder = !curVal || curText.startsWith("--");

    // Avoid DOM churn if neither options nor selection changed
    const optionsHash = Array.from(sel.options).map((o) => `${o.value}:${o.textContent}`).join("|");
    const wasOpen = wrap.classList.contains("is-open");
    if (wrap.querySelector(".csw-trigger") && sel.dataset.syncedVal === curVal && sel.dataset.syncedHash === optionsHash) {
      return;
    }
    sel.dataset.syncedVal = curVal;
    sel.dataset.syncedHash = optionsHash;

    // Format trigger display cleanly with badges & status styling
    const REASON_COLORS = {
      "No Production": "#D97706",
      "Service": "#2563EB",
      "Others": "#64748B"
    };
    const isReasonSelect = sel.classList.contains("idle-reason-sel") || (sel.id && sel.id.startsWith("reason_"));

    let triggerInnerHtml = "";
    if (curVal.startsWith("AG-")) {
      const showText = curText && curText.trim() !== curVal.trim();
      triggerInnerHtml = `
        <span class="badge badge-ag" style="font-size:11px; font-weight:800; padding:2px 7px; border-radius:6px; letter-spacing:0.5px;">${Core.escapeHtml(curVal)}</span>
        ${showText ? `<span class="csw-text">${Core.escapeHtml(curText)}</span>` : ""}
      `;
    } else if (curVal.startsWith("CH-")) {
      const showText = curText && curText.trim() !== curVal.trim();
      triggerInnerHtml = `
        <span class="badge badge-ch" style="font-size:11px; font-weight:800; padding:2px 7px; border-radius:6px; letter-spacing:0.5px;">${Core.escapeHtml(curVal)}</span>
        ${showText ? `<span class="csw-text">${Core.escapeHtml(curText)}</span>` : ""}
      `;
    } else if (curVal === "ACCEPTED") {
      triggerInnerHtml = `<span class="badge badge-accept" style="font-size:11px; font-weight:800; padding:3px 8px; border-radius:6px;">Accepted</span>`;
    } else if (curVal === "REWORK") {
      triggerInnerHtml = `<span class="badge badge-rework" style="font-size:11px; font-weight:800; padding:3px 8px; border-radius:6px;">Rework</span>`;
    } else if (curVal === "REJECTED") {
      triggerInnerHtml = `<span class="badge badge-reject" style="font-size:11px; font-weight:800; padding:3px 8px; border-radius:6px;">Rejected</span>`;
    } else if (curVal === "ALL" && sel.id === "liveFilterStatus") {
      triggerInnerHtml = `<span class="csw-text" style="font-weight:700; color:var(--text-800);">All Status</span>`;
    } else if (curVal === "ALL" && sel.id === "liveFilterAg") {
      triggerInnerHtml = `<span class="csw-text" style="font-weight:700; color:var(--text-800);">All Air Gauges</span>`;
    } else if (curVal === "ALL") {
      triggerInnerHtml = `<span class="csw-text" style="font-weight:700; color:var(--text-800);">${Core.escapeHtml(curText || "All")}</span>`;
    } else if (REASON_COLORS[curVal] || (isReasonSelect && curVal)) {
      const dotCol = REASON_COLORS[curVal] || "#64748B";
      triggerInnerHtml = `
        <span class="csw-reason-item">
          <span class="csw-reason-dot" style="background-color:${dotCol};"></span>
          <span class="csw-reason-name">${Core.escapeHtml(curVal)}</span>
        </span>
      `;
    } else {
      triggerInnerHtml = `<span class="csw-text ${isPlaceholder ? "is-placeholder" : ""}">${Core.escapeHtml(curText)}</span>`;
    }

    const triggerHtml = `
      <button type="button" class="csw-trigger" aria-haspopup="listbox" aria-expanded="${wasOpen ? "true" : "false"}">
        <div class="csw-trigger-content">
          ${triggerInnerHtml}
        </div>
        <span class="csw-arrow">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>
        </span>
      </button>
    `;

    let panelHtml = `<div class="csw-dropdown-panel" role="listbox">`;
    for (let i = 0; i < sel.options.length; i++) {
      const opt = sel.options[i];
      const val = opt.value;
      const txt = opt.textContent;
      const isSelected = (val === curVal);
      let optInnerHtml = "";

      if (val.startsWith("AG-")) {
        const showText = txt && txt.trim() !== val.trim();
        optInnerHtml = `
          <span class="badge badge-ag" style="font-size:11px; font-weight:800; padding:2px 7px; border-radius:6px; letter-spacing:0.5px;">${Core.escapeHtml(val)}</span>
          ${showText ? `<span class="csw-option-label" style="margin-left:6px;">${Core.escapeHtml(txt)}</span>` : ""}
        `;
      } else if (val.startsWith("CH-")) {
        const showText = txt && txt.trim() !== val.trim();
        optInnerHtml = `
          <span class="badge badge-ch" style="font-size:11px; font-weight:800; padding:2px 7px; border-radius:6px; letter-spacing:0.5px;">${Core.escapeHtml(val)}</span>
          ${showText ? `<span class="csw-option-label" style="margin-left:6px;">${Core.escapeHtml(txt)}</span>` : ""}
        `;
      } else if (val === "ACCEPTED") {
        optInnerHtml = `<span class="badge badge-accept" style="font-size:11px; font-weight:800; padding:3px 8px; border-radius:6px;">Accepted</span>`;
      } else if (val === "REWORK") {
        optInnerHtml = `<span class="badge badge-rework" style="font-size:11px; font-weight:800; padding:3px 8px; border-radius:6px;">Rework</span>`;
      } else if (val === "REJECTED") {
        optInnerHtml = `<span class="badge badge-reject" style="font-size:11px; font-weight:800; padding:3px 8px; border-radius:6px;">Rejected</span>`;
      } else if (val === "ALL") {
        optInnerHtml = `<span class="csw-option-label" style="font-weight:700; color:var(--text-900);">${Core.escapeHtml(txt || "All")}</span>`;
      } else if (REASON_COLORS[val] || (isReasonSelect && val)) {
        const dotCol = REASON_COLORS[val] || "#64748B";
        optInnerHtml = `
          <span class="csw-reason-item">
            <span class="csw-reason-dot" style="background-color:${dotCol};"></span>
            <span class="csw-reason-name">${Core.escapeHtml(txt || val)}</span>
          </span>
        `;
      } else {
        optInnerHtml = `<span class="csw-option-label ${!val || txt.startsWith("--") ? "is-placeholder" : ""}" style="font-weight:600;">${Core.escapeHtml(txt)}</span>`;
      }

      const checkIcon = isSelected
        ? `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#E11D48" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" style="flex-shrink:0; margin-left:auto;"><polyline points="20 6 9 17 4 12"/></svg>`
        : ``;

      panelHtml += `
        <div class="csw-option ${isSelected ? "is-selected" : ""}" data-val="${Core.escapeHtml(val)}">
          <div class="csw-option-left">
            ${optInnerHtml}
          </div>
          ${checkIcon}
        </div>
      `;
    }
    panelHtml += `</div>`;

    wrap.innerHTML = triggerHtml + panelHtml;
    if (wasOpen) wrap.classList.add("is-open");

    const btn = wrap.querySelector(".csw-trigger");
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const isOpenNow = wrap.classList.contains("is-open");
      document.querySelectorAll(".custom-select-wrap.is-open").forEach((w) => {
        if (w !== wrap) {
          w.classList.remove("is-open");
          const b = w.querySelector(".csw-trigger");
          if (b) b.setAttribute("aria-expanded", "false");
          const fg = w.closest(".form-group");
          if (fg) fg.style.zIndex = "";
          const fi = w.closest(".live-filter-item");
          if (fi) fi.style.zIndex = "";
          const ir = w.closest(".idle-reason-wrap");
          if (ir) ir.style.zIndex = "";
          const st = w.closest(".saved-station-item");
          if (st) st.style.zIndex = "";
          const ff = w.closest(".filter-field");
          if (ff) ff.style.zIndex = "";
        }
      });
      const fg = wrap.closest(".form-group");
      const fi = wrap.closest(".live-filter-item");
      const ir = wrap.closest(".idle-reason-wrap");
      const st = wrap.closest(".saved-station-item");
      const ff = wrap.closest(".filter-field");
      if (isOpenNow) {
        wrap.classList.remove("is-open");
        btn.setAttribute("aria-expanded", "false");
        if (fg) fg.style.zIndex = "";
        if (fi) fi.style.zIndex = "";
        if (ir) ir.style.zIndex = "";
        if (st) st.style.zIndex = "";
        if (ff) ff.style.zIndex = "";
      } else {
        wrap.classList.add("is-open");
        btn.setAttribute("aria-expanded", "true");
        if (fg) fg.style.zIndex = "1500";
        if (fi) fi.style.zIndex = "1600";
        if (ir) ir.style.zIndex = "1600";
        if (st) st.style.zIndex = "1500";
        if (ff) ff.style.zIndex = "1600";
        const selectedEl = wrap.querySelector(".csw-option.is-selected");
        if (selectedEl) selectedEl.scrollIntoView({ block: "nearest" });
      }
    });

    wrap.querySelectorAll(".csw-option").forEach((optEl) => {
      optEl.addEventListener("click", (e) => {
        e.stopPropagation();
        const v = optEl.getAttribute("data-val");
        sel.value = v;
        wrap.classList.remove("is-open");
        btn.setAttribute("aria-expanded", "false");
        const fg = wrap.closest(".form-group");
        if (fg) fg.style.zIndex = "";
        const fi = wrap.closest(".live-filter-item");
        if (fi) fi.style.zIndex = "";
        const ir = wrap.closest(".idle-reason-wrap");
        if (ir) ir.style.zIndex = "";
        const st = wrap.closest(".saved-station-item");
        if (st) st.style.zIndex = "";
        const ff = wrap.closest(".filter-field");
        if (ff) ff.style.zIndex = "";
        sel.dispatchEvent(new Event("change", { bubbles: true }));
        syncCustomSelect(sel);
      });
    });
  }

  function syncComponentSetupSelects() {
    ["csAgSelect", "csChSelect", "csItemSelect", "csCustomerSelect", "csMachineSelect"].forEach((id) => {
      if ($(id)) syncCustomSelect(id);
    });
  }

  function syncIdleTimeSelects() {
    ["idleAgSelect", "idleChSelect"].forEach((id) => {
      if ($(id)) syncCustomSelect(id);
    });
    const listEl = $("idleSavedStationsList");
    if (listEl) {
      listEl.querySelectorAll(".idle-reason-sel").forEach((sel) => {
        syncCustomSelect(sel);
      });
    }
  }

  function syncLiveDataSelects() {
    ["liveFilterAg", "liveFilterStatus"].forEach((id) => {
      if ($(id)) syncCustomSelect(id);
    });
  }

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".custom-select-wrap")) {
      document.querySelectorAll(".custom-select-wrap.is-open").forEach((w) => {
        w.classList.remove("is-open");
        const b = w.querySelector(".csw-trigger");
        if (b) b.setAttribute("aria-expanded", "false");
        const fg = w.closest(".form-group");
        if (fg) fg.style.zIndex = "";
        const fi = w.closest(".live-filter-item");
        if (fi) fi.style.zIndex = "";
        const ir = w.closest(".idle-reason-wrap");
        if (ir) ir.style.zIndex = "";
        const st = w.closest(".saved-station-item");
        if (st) st.style.zIndex = "";
        const ff = w.closest(".filter-field");
        if (ff) ff.style.zIndex = "";
      });
    }
  });

  // --- 7.1 Component Setup ---
  State.csEditingKey = null;

  function clearComponentSetupInputs() {
    State.csEditingKey = null;
    if ($("csNominal")) $("csNominal").value = "";
    if ($("csUpperTol")) $("csUpperTol").value = "";
    if ($("csLowerTol")) $("csLowerTol").value = "";
    if ($("csItemSelect")) $("csItemSelect").value = "";
    if ($("csCustomerSelect")) $("csCustomerSelect").value = "";
    if ($("csMachineSelect")) $("csMachineSelect").value = "";
    State.csFeatureType = "HOLE";
    if ($("csTypeHole")) $("csTypeHole").classList.add("active");
    if ($("csTypeShaft")) $("csTypeShaft").classList.remove("active");
    if ($("csSaveBtn")) $("csSaveBtn").textContent = "Save & Sync to Cloud";
    syncComponentSetupSelects();
  }

  function loadComponentSetupInputs(targetKey) {
    const key = targetKey || `${$("csAgSelect").value}|${$("csChSelect").value}`;
    if (!key || !key.includes("|")) return;
    const [ag, ch] = key.split("|");
    if (ag && $("csAgSelect")) $("csAgSelect").value = ag;
    if (ch && $("csChSelect")) $("csChSelect").value = ch;
    const t = State.tolerances[key] || {};
    const c = State.componentSetup[key] || {};
    if ($("csNominal")) $("csNominal").value = t.nominal || c.nominal || "";
    if ($("csUpperTol")) $("csUpperTol").value = (t.upperTol !== undefined && t.upperTol !== null) ? String(t.upperTol) : "";
    if ($("csLowerTol")) $("csLowerTol").value = (t.lowerTol !== undefined && t.lowerTol !== null) ? String(t.lowerTol) : "";
    State.csFeatureType = (t.compType || c.compType || "HOLE").toUpperCase();
    if ($("csTypeHole")) $("csTypeHole").classList.toggle("active", State.csFeatureType === "HOLE");
    if ($("csTypeShaft")) $("csTypeShaft").classList.toggle("active", State.csFeatureType === "SHAFT");
    if ($("csItemSelect")) $("csItemSelect").value = c.item_code || "";
    if ($("csCustomerSelect")) $("csCustomerSelect").value = c.customer_code || "";
    if ($("csMachineSelect")) $("csMachineSelect").value = c.machine_id || "";
    State.csEditingKey = key;
    if ($("csSaveBtn")) $("csSaveBtn").textContent = "Update & Sync to Cloud";
    syncComponentSetupSelects();
  }

  function renderComponentSetupTab() {
    const agSel = $("csAgSelect");
    const chSel = $("csChSelect");
    const ags = getDetectedAgList();
    const curAg = ags.includes(agSel.value) ? agSel.value : (ags[0] || "");
    agSel.innerHTML = ags.length
      ? ags.map((a) => `<option value="${a}" ${a === curAg ? "selected" : ""}>${a}</option>`).join("")
      : `<option value="">No Air Gauges Detected</option>`;
    agSel.value = curAg;

    const chs = curAg ? getDetectedChList(curAg) : [];
    const curCh = chs.includes(chSel.value) ? chSel.value : (chs[0] || "");
    chSel.innerHTML = chs.length
      ? chs.map((c) => `<option value="${c}" ${c === curCh ? "selected" : ""}>${c}</option>`).join("")
      : `<option value="">No Channels Detected</option>`;
    chSel.value = curCh;

    // Populate linked master dropdowns
    const fillMaster = (id, dict, fmt, ph) => {
      const el = $(id);
      if (!el) return;
      const prev = el.value;
      el.innerHTML = `<option value="">${ph}</option>` + Object.keys(dict || {}).map((k) => {
        const lbl = fmt(dict[k], k);
        return `<option value="${Core.escapeHtml(k)}">${Core.escapeHtml(lbl)}</option>`;
      }).join("");
      el.value = prev;
    };
    fillMaster("csItemSelect", State.items, (v, k) => `${v.code || k} — ${v.name || ""}`, "-- Select Item --");
    fillMaster("csCustomerSelect", State.customers, (v, k) => `${v.code || k} — ${v.name || ""}`, "-- Select Customer --");
    fillMaster("csMachineSelect", State.machines, (v, k) => `${v.code || k} — ${v.name || ""}`, "-- Select Machine --");

    syncComponentSetupSelects();

    if (State.csEditingKey) {
      loadComponentSetupInputs(State.csEditingKey);
    }

    // Render table
    const tbody = $("csTableBody");
    const keys = Array.from(new Set([
      ...Object.keys(State.tolerances || {}).filter((k) => k !== "GLOBAL" && State.tolerances[k] && State.tolerances[k].defined),
      ...Object.keys(State.componentSetup || {})
    ])).sort();

    if (keys.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:22px; color:var(--text-400);">No station tolerance specs saved yet. Select a detected Air Gauge &amp; Channel on the left to save.</td></tr>`;
      return;
    }

    tbody.innerHTML = keys.map((k) => {
      const t = State.tolerances[k] || {};
      const c = State.componentSetup[k] || {};
      const [ag, ch] = k.includes("|") ? k.split("|") : [k, "ALL"];
      const isEditing = State.csEditingKey === k;
      return `<tr class="${isEditing ? "row-editing" : ""}">
        <td style="white-space:nowrap;">
          <div class="cs-station-stack">
            <span class="badge-ag">${Core.escapeHtml(ag)}</span>
            <span class="badge-ch">${Core.escapeHtml(ch)}</span>
          </div>
        </td>
        <td><span class="cs-type-badge">${Core.escapeHtml((t.compType || c.compType || "HOLE").toUpperCase())}</span></td>
        <td class="mono" style="font-weight:700;">${Core.escapeHtml(t.nominal || c.nominal || "--")}</td>
        <td class="mono" style="white-space:nowrap;">
          <div class="cs-val-stack">
            <span class="val-top-green">${Core.escapeHtml(t.upperTol || "--")}</span>
            <span class="val-bot-red">${Core.escapeHtml(t.lowerTol || "--")}</span>
          </div>
        </td>
        <td class="mono" style="white-space:nowrap; font-weight:600;">
          <div class="cs-val-stack">
            <span class="val-limit"><span class="val-tag">HSL</span> ${Core.escapeHtml(t.usl || "--")}</span>
            <span class="val-limit"><span class="val-tag">LSL</span> ${Core.escapeHtml(t.lsl || "--")}</span>
          </div>
        </td>
        <td style="font-size:12px; color:var(--text-700);">${Core.escapeHtml(c.item_name || c.item_code || "--")}</td>
        <td style="font-size:12px; color:var(--text-700);">${Core.escapeHtml(c.customer_name || c.customer_code || "--")}</td>
        <td style="text-align:right; white-space:nowrap;">
          <div class="cs-actions-stack">
            <button type="button" class="cs-btn-edit ${isEditing ? "is-active" : ""}" data-k="${k}">
              <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
              ${isEditing ? "Editing" : "Edit"}
            </button>
            <button type="button" class="cs-btn-del" data-k="${k}">
              <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
              Del
            </button>
          </div>
        </td>
      </tr>`;
    }).join("");

    tbody.querySelectorAll(".cs-btn-edit").forEach((b) => {
      b.addEventListener("click", () => {
        const k = b.getAttribute("data-k");
        loadComponentSetupInputs(k);
        renderComponentSetupTab();
      });
    });
    tbody.querySelectorAll(".cs-btn-del").forEach((b) => {
      b.addEventListener("click", () => {
        const k = b.getAttribute("data-k");
        delete State.tolerances[k];
        delete State.componentSetup[k];
        if (State.csEditingKey === k) clearComponentSetupInputs();
        saveJson("CHERRY_PC_TOLERANCES", State.tolerances);
        saveJson("CHERRY_PC_COMPONENT_SETUP", State.componentSetup);
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
          window.CHERRY_PC_CLOUD.config.writeTolerances(State.tolerances);
          window.CHERRY_PC_CLOUD.config.writeComponentSetup(State.componentSetup);
        }
        reclassifyAllMeasurements();
        renderComponentSetupTab();
        showToast(`Removed spec for ${k.replace("|", " · ")}`, "ok");
      });
    });
  }

  // --- 7.2 Idle Time & Operational Status (Clean 4-Part Layout) ---
  function renderIdleTimeTab() {
    const { results, activeCount, idleCount, nonOpCount } = evaluateAllStationsStatus();
    $("idlePageActiveVal").textContent = String(activeCount);
    $("idlePageIdleVal").textContent = String(idleCount);

    const agSel = $("idleAgSelect");
    const chSel = $("idleChSelect");
    const ags = getDetectedAgList();
    const curAg = ags.includes(agSel.value) ? agSel.value : (ags[0] || "");
    agSel.innerHTML = ags.length
      ? ags.map((a) => `<option value="${a}" ${a === curAg ? "selected" : ""}>${a}</option>`).join("")
      : `<option value="">No Air Gauges Detected</option>`;
    agSel.value = curAg;

    const chs = curAg ? getDetectedChList(curAg) : [];
    const curCh = chs.includes(chSel.value) ? chSel.value : (chs[0] || "");
    chSel.innerHTML = chs.length
      ? chs.map((c) => `<option value="${c}" ${c === curCh ? "selected" : ""}>${c}</option>`).join("")
      : `<option value="">No Channels Detected</option>`;
    chSel.value = curCh;
    syncIdleTimeSelects();

    if (curAg && curCh) {
      const lim = getStationIdleLimit(curAg, curCh);
      $("idleMinsInput").value = String(lim.idleMinutes);
      document.querySelectorAll("[data-idlepreset]").forEach((p) => {
        p.classList.toggle("active", parseInt(p.getAttribute("data-idlepreset"), 10) === lim.idleMinutes);
      });
    }

    const badge = $("idleOpSummaryBadge");
    if (nonOpCount > 0) {
      badge.className = "badge badge-nonop";
      badge.textContent = `${nonOpCount} Non-Op CH`;
    } else {
      badge.className = "badge badge-accept";
      badge.textContent = "All Operational";
    }

    const listEl = $("idleSavedStationsList");
    if (results.length === 0) {
      listEl.innerHTML = `<div style="text-align:center; padding:18px; color:var(--text-400);">No detected stations yet.</div>`;
    } else {
      const STANDARD_REASONS = ["No Production", "Service", "Others"];
      listEl.innerHTML = results.map((r) => {
        const isNo = !r.opSt.operational;
        const curReason = r.opSt.reason || "No Production";
        const hasCustomVal = curReason && !STANDARD_REASONS.includes(curReason);
        const reasonOptions = [
          ...STANDARD_REASONS.map((opt) => `<option value="${opt}" ${curReason === opt ? "selected" : ""}>${opt}</option>`),
          ...(hasCustomVal ? [`<option value="${Core.escapeHtml(curReason)}" selected>${Core.escapeHtml(curReason)}</option>`] : [])
        ].join("");

        return `<div class="saved-station-item ${isNo ? "is-nonop" : ""}">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
            <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
              <span class="badge badge-ag">${r.ag}</span>
              <span class="badge badge-ch">${r.ch}</span>
              <span class="badge ${r.isCustomLimit ? "badge-reject" : "badge-accept"} mono">${r.limitMins}m</span>
              <span style="font-size:12px; color:var(--text-500); font-weight:600;">${Core.escapeHtml(resolveMachineName(r.cnc))}</span>
            </div>
            <div style="display:flex; gap:5px;">
              <button type="button" class="btn btn-sm idle-edit-row" data-ag="${r.ag}" data-ch="${r.ch}">Edit</button>
              ${r.isCustomLimit ? `<button type="button" class="btn btn-soft-danger btn-sm idle-del-row" data-ag="${r.ag}" data-ch="${r.ch}">Reset</button>` : ""}
            </div>
          </div>
          <div class="seg-switch">
            <button type="button" class="seg-btn is-op ${!isNo ? "active" : ""}" data-opset="op" data-ag="${r.ag}" data-ch="${r.ch}">Operational</button>
            <button type="button" class="seg-btn is-nonop ${isNo ? "active" : ""}" data-opset="nonop" data-ag="${r.ag}" data-ch="${r.ch}">Non-Operational</button>
          </div>
          ${isNo ? `
            <div class="idle-reason-row">
              <span class="idle-reason-lbl">Reason:</span>
              <div class="idle-reason-wrap">
                <select class="form-select idle-reason-sel" id="reason_${r.ag}_${r.ch}" data-ag="${r.ag}" data-ch="${r.ch}">
                  ${reasonOptions}
                </select>
              </div>
              ${curReason === "Others" ? `
                <div class="idle-note-box">
                  <input type="text" class="form-input idle-note-inp" data-ag="${r.ag}" data-ch="${r.ch}" value="${Core.escapeHtml(r.opSt.customNote || "")}" placeholder="Enter custom reason..." />
                  <button type="button" class="btn btn-primary btn-sm idle-note-save" data-ag="${r.ag}" data-ch="${r.ch}">Save</button>
                </div>
              ` : ""}
            </div>
          ` : ""}
        </div>`;
      }).join("");

      listEl.querySelectorAll(".idle-edit-row").forEach((b) => {
        b.addEventListener("click", () => {
          $("idleAgSelect").value = b.getAttribute("data-ag");
          renderIdleTimeTab();
          $("idleChSelect").value = b.getAttribute("data-ch");
          $("idleMinsInput").value = String(getStationIdleLimit(b.getAttribute("data-ag"), b.getAttribute("data-ch")).idleMinutes);
          $("idleMinsInput").focus();
        });
      });

      listEl.querySelectorAll(".idle-del-row").forEach((b) => {
        b.addEventListener("click", () => {
          const key = `${b.getAttribute("data-ag")}|${b.getAttribute("data-ch")}`;
          if (State.idle.stations) delete State.idle.stations[key];
          persistIdleConfig();
          showToast(`Reset ${key.replace("|", " · ")} to default idle limit.`, "ok");
        });
      });

      listEl.querySelectorAll("[data-opset]").forEach((b) => {
        b.addEventListener("click", () => {
          const ag = b.getAttribute("data-ag");
          const ch = b.getAttribute("data-ch");
          const isOp = b.getAttribute("data-opset") === "op";
          setStationOpStatus(ag, ch, isOp, isOp ? "" : "No Production", "");
        });
      });

      listEl.querySelectorAll(".idle-reason-sel").forEach((sel) => {
        syncCustomSelect(sel);
        sel.addEventListener("change", () => {
          const ag = sel.getAttribute("data-ag");
          const ch = sel.getAttribute("data-ch");
          const customNote = sel.value === "Others" ? (State.stationStatus[`${ag}|${ch}`] || {}).customNote || "" : "";
          setStationOpStatus(ag, ch, false, sel.value, customNote);
        });
      });

      listEl.querySelectorAll(".idle-note-save").forEach((btn) => {
        btn.addEventListener("click", () => {
          const ag = btn.getAttribute("data-ag");
          const ch = btn.getAttribute("data-ch");
          const inp = listEl.querySelector(`.idle-note-inp[data-ag="${ag}"][data-ch="${ch}"]`);
          const note = inp ? inp.value.trim() : "";
          setStationOpStatus(ag, ch, false, "Others", note);
          showToast(`Saved reason for ${ag} · ${ch}`, "ok");
        });
      });

      listEl.querySelectorAll(".idle-note-inp").forEach((inp) => {
        inp.addEventListener("keydown", (e) => {
          if (e.key === "Enter") {
            const ag = inp.getAttribute("data-ag");
            const ch = inp.getAttribute("data-ch");
            const btn = listEl.querySelector(`.idle-note-save[data-ag="${ag}"][data-ch="${ch}"]`);
            if (btn) btn.click();
          }
        });
      });
    }

    renderIdleLiveAlertsSection();
  }

  function renderIdleLiveAlertsSection() {
    const { results, activeCount, idleCount, nonOpCount } = evaluateAllStationsStatus();
    if ($("idlePageActiveVal")) $("idlePageActiveVal").textContent = String(activeCount);
    if ($("idlePageIdleVal")) $("idlePageIdleVal").textContent = String(idleCount);

    const badge = $("idleOpSummaryBadge");
    if (badge) {
      if (nonOpCount > 0) {
        badge.className = "badge badge-nonop";
        badge.textContent = `${nonOpCount} Non-Op CH`;
      } else {
        badge.className = "badge badge-accept";
        badge.textContent = "All Operational";
      }
    }

    const liveAlerts = results.filter((r) => r.evalSt.isIdle);
    const liveEl = $("idleLiveAlertsList");
    if (liveEl) {
      if (liveAlerts.length === 0) {
        liveEl.innerHTML = `<div style="padding:12px; background:var(--emerald-soft); border:1px solid var(--emerald-border); border-radius:10px; color:var(--emerald); font-weight:700; font-size:12.5px;">✓ All operational stations are currently active within their configured idle limits.</div>`;
      } else {
        liveEl.innerHTML = liveAlerts.map((r) => `
          <div style="display:flex; justify-content:space-between; align-items:center; padding:10px 14px; background:#FFFBEB; border:1px solid #FDE68A; border-left:4px solid #D97706; border-radius:10px;">
            <div>
              <span class="badge badge-ag">${r.ag}</span> <span class="badge badge-ch">${r.ch}</span>
              <b style="margin-left:8px; color:#B45309;">Inactive for ${Core.formatDuration(r.evalSt.idleMs)}</b>
              <span style="font-size:11.5px; color:var(--text-500); margin-left:6px;">(Limit: ${r.limitMins}m · Last: ${r.chData ? r.chData.time : "--"})</span>
            </div>
            <button type="button" class="btn btn-sm" onclick="pcNavigateTo('viewLiveData')">Inspect →</button>
          </div>`).join("");
      }
    }
  }

  function persistIdleConfig() {
    saveJson("CHERRY_PC_IDLE", State.idle);
    if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
      window.CHERRY_PC_CLOUD.config.writeIdle(State.idle);
    }
    rebuildAlerts();
    refreshAllVisibleViews();
  }

  function setStationOpStatus(ag, ch, operational, reason, customNote) {
    const key = `${Core.formatAgId(ag)}|${Core.formatChId(ch)}`;
    if (operational) {
      delete State.stationStatus[key];
    } else {
      State.stationStatus[key] = { operational: false, reason: reason || "No Production", customNote: customNote || "", updatedAt: Date.now() };
    }
    saveJson("CHERRY_PC_STATION_STATUS", State.stationStatus);
    if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
      window.CHERRY_PC_CLOUD.config.writeStationStatus(State.stationStatus);
    }
    rebuildAlerts();
    refreshAllVisibleViews();
  }

  // --- 7.3 Shift Time & Scheduled Breaks ---
  function renderShiftTimeTab() {
    if (!State.pendingShift) {
      State.pendingShift = JSON.parse(JSON.stringify(State.shift || {}));
    }
    const cfg = State.pendingShift;
    const mode = cfg.preset || "3_shifts";
    document.querySelectorAll(".shift-preset-btn").forEach((b) => {
      b.classList.toggle("btn-primary", b.getAttribute("data-shiftpreset") === mode);
    });

    const shifts = [
      { key: "shift1", label: "S1", data: cfg.shift1 || { name: "Shift 1 (Morning)", start: "06:00", end: "14:00" }, show: true },
      { key: "shift2", label: "S2", data: cfg.shift2 || { name: "Shift 2 (Evening)", start: "14:00", end: "22:00" }, show: mode !== "general" && mode !== "1_shift" },
      { key: "shift3", label: "S3", data: cfg.shift3 || { name: "Shift 3 (Night)", start: "22:00", end: "06:00" }, show: mode === "3_shifts" }
    ];

    $("shiftRowsContainer").innerHTML = shifts.filter((s) => s.show).map((s) => `
      <div style="border:1px solid var(--border-light); border-radius:12px; padding:12px; background:#F8FAFC;">
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:10px;">
          <span class="badge badge-ag">${s.label}</span>
          <input type="text" class="form-input shift-name-inp" data-skey="${s.key}" value="${Core.escapeHtml(s.data.name || s.label)}" style="height:34px;" />
        </div>
        <div class="form-row-2">
          <div>
            <span class="form-label">Start Time (24H)</span>
            <button type="button" class="btn shift-time-pick" data-skey="${s.key}" data-field="start" style="width:100%; justify-content:space-between; margin-top:4px; font-family:'JetBrains Mono',monospace;">
              <span>${Core.escapeHtml(s.data.start || "06:00")}</span><span>🕒</span>
            </button>
          </div>
          <div>
            <span class="form-label">End Time (24H)</span>
            <button type="button" class="btn shift-time-pick" data-skey="${s.key}" data-field="end" style="width:100%; justify-content:space-between; margin-top:4px; font-family:'JetBrains Mono',monospace;">
              <span>${Core.escapeHtml(s.data.end || "14:00")}</span><span>🕒</span>
            </button>
          </div>
        </div>
      </div>`).join("");

    $("shiftRowsContainer").querySelectorAll(".shift-name-inp").forEach((inp) => {
      inp.addEventListener("change", () => {
        const k = inp.getAttribute("data-skey");
        if (!State.pendingShift[k]) State.pendingShift[k] = { start: "06:00", end: "14:00" };
        State.pendingShift[k].name = inp.value.trim();
      });
    });

    $("shiftRowsContainer").querySelectorAll(".shift-time-pick").forEach((btn) => {
      btn.addEventListener("click", () => {
        const k = btn.getAttribute("data-skey");
        const f = btn.getAttribute("data-field");
        const curVal = (State.pendingShift[k] && State.pendingShift[k][f]) || "06:00";
        openPcTimePicker(`${k.toUpperCase()} · ${f.toUpperCase()} TIME`, curVal, false, false, (val) => {
          if (!State.pendingShift[k]) State.pendingShift[k] = { name: k, start: "06:00", end: "14:00" };
          State.pendingShift[k][f] = val;
          renderShiftTimeTab();
        });
      });
    });

    // Scheduled breaks list
    const breaks = Array.isArray(State.shift.breaks) ? State.shift.breaks : [];
    $("shiftBreaksBadge").textContent = `${breaks.length} ${breaks.length === 1 ? "Break" : "Breaks"}`;
    const bList = $("shiftBreaksList");
    if (breaks.length === 0) {
      bList.innerHTML = `<div style="text-align:center; padding:14px; color:var(--text-400); font-size:12px;">No scheduled breaks configured yet.</div>`;
    } else {
      bList.innerHTML = breaks.map((b, i) => `
        <div style="display:flex; justify-content:space-between; align-items:center; padding:9px 12px; border:1px solid var(--border-light); border-radius:10px; background:#FFFFFF;">
          <div>
            <b>${Core.escapeHtml(b.name || "Break")}</b>
            <span class="mono" style="margin-left:8px; color:var(--cherry); font-weight:700;">${Core.escapeHtml(b.start)} – ${Core.escapeHtml(b.end)}</span>
          </div>
          <button type="button" class="btn btn-soft-danger btn-sm brk-del-btn" data-bidx="${i}">Remove</button>
        </div>`).join("");
      bList.querySelectorAll(".brk-del-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          State.shift.breaks.splice(parseInt(btn.getAttribute("data-bidx"), 10), 1);
          if (State.pendingShift) State.pendingShift.breaks = State.shift.breaks;
          persistShiftConfig();
        });
      });
    }
  }

  function persistShiftConfig() {
    saveJson("CHERRY_PC_SHIFT", State.shift);
    if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
      window.CHERRY_PC_CLOUD.config.writeShift(State.shift);
    }
    rebuildAlerts();
    refreshAllVisibleViews();
  }

  function persistCalendarConfig() {
    saveJson("CHERRY_PC_CALENDAR", State.calendar);
    if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
      window.CHERRY_PC_CLOUD.config.writeCalendar(State.calendar);
    }
    rebuildAlerts();
    refreshAllVisibleViews();
  }

  function renderPlantCalendarTab() {
    const cal = State.calendar || {};
    const ov = cal.plant_status_override || { is_closed: false, reason: "Normal Production" };
    const wDays = cal.working_days || { mon: true, tue: true, wed: true, thu: true, fri: true, sat: true, sun: false };
    const holidays = Array.isArray(cal.holidays) ? cal.holidays : [];

    // Master status badge & buttons
    const badge = $("plantCalendarStatusBadge");
    const btnOpen = $("btnPlantStateOpen");
    const btnClosed = $("btnPlantStateClosed");
    const reasonWrap = $("plantCloseReasonWrap");
    const reasonInput = $("plantCloseReasonInput");

    if (ov.is_closed) {
      if (badge) {
        badge.className = "badge badge-nonop";
        badge.style.background = "#DC2626";
        badge.style.color = "#FFFFFF";
        badge.textContent = "Plant Closed";
      }
      if (btnOpen) { btnOpen.classList.remove("btn-primary"); btnOpen.style.background = ""; }
      if (btnClosed) { btnClosed.classList.add("btn-primary"); btnClosed.style.background = "#DC2626"; btnClosed.style.color = "#FFF"; }
      if (reasonWrap) reasonWrap.style.display = "block";
      if (reasonInput) reasonInput.value = ov.reason || "";
    } else {
      if (badge) {
        const calSt = Core.getPlantCalendarStatus(Date.now(), cal);
        if (calSt.isClosed) {
          badge.className = "badge badge-nonop";
          badge.style.background = "#475569";
          badge.style.color = "#FFFFFF";
          badge.textContent = calSt.reason;
        } else {
          badge.className = "badge badge-accept";
          badge.style.background = "";
          badge.style.color = "";
          badge.textContent = "Operational";
        }
      }
      if (btnOpen) { btnOpen.classList.add("btn-primary"); btnOpen.style.background = ""; }
      if (btnClosed) { btnClosed.classList.remove("btn-primary"); btnClosed.style.background = ""; btnClosed.style.color = ""; }
      if (reasonWrap) reasonWrap.style.display = "none";
    }

    // Working day checkboxes
    ["mon", "tue", "wed", "thu", "fri", "sat", "sun"].forEach((d) => {
      const chk = $("calDay_" + d);
      if (chk) chk.checked = (wDays[d] !== false);
    });

    // Holiday list
    const holBadge = $("holidayCountBadge");
    if (holBadge) holBadge.textContent = `${holidays.length} Holiday${holidays.length === 1 ? "" : "s"}`;
    const listEl = $("holidayListContainer");
    if (listEl) {
      if (holidays.length === 0) {
        listEl.innerHTML = `<div style="padding:14px; text-align:center; color:var(--text-400); font-size:12px; background:var(--bg-card-sub, #F8FAFC); border-radius:8px; border:1px dashed var(--border-color, #E2E8F0);">No declared holidays configured yet. Use quick presets or add custom dates above.</div>`;
      } else {
        const sortedHols = holidays.slice().sort((a,b) => (a.date || "").localeCompare(b.date || ""));
        listEl.innerHTML = sortedHols.map((h, sIdx) => {
          const isPast = (h.date < Core.getTodayIso());
          return `
            <div style="display:flex; justify-content:space-between; align-items:center; padding:9px 12px; background:var(--bg-card-sub, #F8FAFC); border:1px solid var(--border-color, #E2E8F0); border-radius:8px; opacity:${isPast ? 0.65 : 1};">
              <div style="display:flex; align-items:center; gap:10px;">
                <span class="mono" style="font-weight:700; font-size:12px; color:var(--text-800);">${h.date}</span>
                <span style="font-weight:600; font-size:12.5px; color:var(--text-700);">${Core.escapeHtml(h.name)}</span>
                ${isPast ? '<span style="font-size:10px; color:var(--text-400); font-weight:700;">(PAST)</span>' : ''}
              </div>
              <button type="button" class="btn btn-sm btn-danger-soft hol-del-btn" data-holid="${Core.escapeHtml(h.id)}" style="padding:3px 9px; font-size:11px;">Delete</button>
            </div>`;
        }).join("");

        listEl.querySelectorAll(".hol-del-btn").forEach((btn) => {
          btn.addEventListener("click", () => {
            const hid = btn.getAttribute("data-holid");
            const rIdx = holidays.findIndex((x) => x && x.id === hid);
            if (rIdx !== -1) {
              const removed = holidays.splice(rIdx, 1)[0];
              State.calendar.holidays = holidays;
              persistCalendarConfig();
              renderPlantCalendarTab();
              showToast(`Removed holiday "${removed.name}"`, "ok");
            }
          });
        });
      }
    }
  }

  // --- 7.4 Inactive Data Log ---
  function renderIdleLogTab() {
    const { results } = evaluateAllStationsStatus();
    const tbody = $("idleLogTableBody");
    if (results.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:22px; color:var(--text-400);">No detected stations yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = results.map((r) => {
      let stBadge = `<span class="badge badge-accept">Active</span>`;
      let durText = "0s";
      if (!r.opSt.operational) {
        stBadge = `<span class="badge badge-nonop">Non-Op (${Core.escapeHtml(r.opSt.reason)})</span>`;
        durText = "Paused";
      } else if (r.evalSt.isClosed) {
        stBadge = `<span class="badge badge-nonop" style="background:#475569; color:#FFF;">${Core.escapeHtml(r.evalSt.closeReason)}</span>`;
        durText = "Muted";
      } else if (r.evalSt.offShift) {
        stBadge = `<span class="badge badge-nonop">Off-Shift</span>`;
        durText = "Paused";
      } else if (r.evalSt.onBreak) {
        stBadge = `<span class="badge badge-rework">On Break (${Core.escapeHtml(r.evalSt.breakName)})</span>`;
        durText = "Excluded";
      } else if (r.evalSt.isIdle) {
        stBadge = `<span class="badge badge-idle">Inactive</span>`;
        durText = Core.formatDuration(r.evalSt.idleMs);
      }
      return `<tr>
        <td><span class="badge badge-ag">${r.ag}</span> <span class="badge badge-ch">${r.ch}</span></td>
        <td>${Core.escapeHtml(resolveMachineName(r.cnc))}</td>
        <td class="mono">${r.limitMins}m</td>
        <td>${stBadge}</td>
        <td class="mono">${r.chData ? `${r.chData.date} ${r.chData.time}` : "--"}</td>
        <td class="mono" style="font-weight:800;">${durText}</td>
        <td><button type="button" class="btn btn-sm" onclick="pcNavigateTo('viewLiveData')">Inspect</button></td>
      </tr>`;
    }).join("");
  }

  // --- 7.5–7.10 Plant Masters (Air Gauges, Machines, Items, Processes, Operators, Customers) ---
  function renderSimpleMaster(tbodyId, dict, cols, onEdit, onDelete, editingKey) {
    const tbody = $(tbodyId);
    if (!tbody) return;
    const keys = Object.keys(dict || {}).sort();
    if (keys.length === 0) {
      tbody.innerHTML = `<tr><td colspan="${cols.length + 1}" style="text-align:center; padding:20px; color:var(--text-400);">No entries saved yet. Add one on the left to sync to Cloud.</td></tr>`;
      return;
    }
    tbody.innerHTML = keys.map((k) => {
      const item = dict[k] || {};
      const isEditing = editingKey === k;
      return `<tr class="${isEditing ? "row-editing" : ""}">
        ${cols.map((fn) => `<td>${Core.escapeHtml(fn(item, k))}</td>`).join("")}
        <td style="white-space:nowrap; text-align:right;">
          <button type="button" class="btn btn-sm m-edit ${isEditing ? "btn-primary is-active" : ""}" data-k="${Core.escapeHtml(k)}">${isEditing ? "Editing" : "Edit"}</button>
          <button type="button" class="btn btn-soft-danger btn-sm m-del" data-k="${Core.escapeHtml(k)}">Del</button>
        </td>
      </tr>`;
    }).join("");
    tbody.querySelectorAll(".m-edit").forEach((b) => b.addEventListener("click", () => onEdit(b.getAttribute("data-k"), dict[b.getAttribute("data-k")])));
    tbody.querySelectorAll(".m-del").forEach((b) => b.addEventListener("click", () => onDelete(b.getAttribute("data-k"))));
  }

  function clearMachineInputs() {
    State.machEditingKey = null;
    if ($("machCode")) $("machCode").value = "";
    if ($("machName")) $("machName").value = "";
    if ($("machDesc")) $("machDesc").value = "";
    if ($("machSaveBtn")) $("machSaveBtn").textContent = "Save Machine to Cloud";
  }

  function renderMachineMasterTab() {
    renderSimpleMaster("machTableBody", State.machines, [(v, k) => v.code || v.id || k, (v) => v.name || "", (v) => v.description || v.desc || "--"],
      (k, v) => {
        State.machEditingKey = k;
        if ($("machCode")) $("machCode").value = v.code || v.id || k;
        if ($("machName")) $("machName").value = v.name || "";
        if ($("machDesc")) $("machDesc").value = v.description || v.desc || "";
        if ($("machSaveBtn")) $("machSaveBtn").textContent = "Update Machine in Cloud";
        renderMachineMasterTab();
      },
      (k) => {
        delete State.machines[k];
        if (State.machEditingKey === k) clearMachineInputs();
        saveJson("CHERRY_PC_MACHINES", State.machines);
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) window.CHERRY_PC_CLOUD.config.writeMachines(State.machines);
        renderMachineMasterTab();
        showToast(`Deleted machine ${k}`, "ok");
      },
      State.machEditingKey);
  }

  function clearItemInputs() {
    State.itemEditingKey = null;
    if ($("itemCode")) $("itemCode").value = "";
    if ($("itemName")) $("itemName").value = "";
    if ($("itemDrawing")) $("itemDrawing").value = "";
    if ($("itemRev")) $("itemRev").value = "";
    if ($("itemSaveBtn")) $("itemSaveBtn").textContent = "Save Item to Cloud";
  }

  function renderItemMasterTab() {
    renderSimpleMaster("itemTableBody", State.items, [(v, k) => v.code || v.id || k, (v) => v.name || "", (v) => v.drawing_no || "--", (v) => v.revision_no || "--"],
      (k, v) => {
        State.itemEditingKey = k;
        if ($("itemCode")) $("itemCode").value = v.code || v.id || k;
        if ($("itemName")) $("itemName").value = v.name || "";
        if ($("itemDrawing")) $("itemDrawing").value = v.drawing_no || "";
        if ($("itemRev")) $("itemRev").value = v.revision_no || "";
        if ($("itemSaveBtn")) $("itemSaveBtn").textContent = "Update Item in Cloud";
        renderItemMasterTab();
      },
      (k) => {
        delete State.items[k];
        if (State.itemEditingKey === k) clearItemInputs();
        saveJson("CHERRY_PC_ITEMS", State.items);
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) window.CHERRY_PC_CLOUD.config.writeItems(State.items);
        renderItemMasterTab();
        showToast(`Deleted item ${k}`, "ok");
      },
      State.itemEditingKey);
  }

  function clearOperatorInputs() {
    State.opEditingKey = null;
    if ($("opId")) $("opId").value = "";
    if ($("opName")) $("opName").value = "";
    if ($("opPhone")) $("opPhone").value = "";
    if ($("opDesc")) $("opDesc").value = "";
    if ($("opSaveBtn")) $("opSaveBtn").textContent = "Save Operator to Cloud";
  }

  function renderOperatorMasterTab() {
    renderSimpleMaster("opTableBody", State.operators, [(v, k) => v.id || v.code || k, (v) => v.name || "", (v) => v.phone || "--", (v) => v.description || v.desc || "--"],
      (k, v) => {
        State.opEditingKey = k;
        if ($("opId")) $("opId").value = v.id || v.code || k;
        if ($("opName")) $("opName").value = v.name || "";
        if ($("opPhone")) $("opPhone").value = v.phone || "";
        if ($("opDesc")) $("opDesc").value = v.description || v.desc || "";
        if ($("opSaveBtn")) $("opSaveBtn").textContent = "Update Operator in Cloud";
        renderOperatorMasterTab();
      },
      (k) => {
        delete State.operators[k];
        if (State.opEditingKey === k) clearOperatorInputs();
        saveJson("CHERRY_PC_OPERATORS", State.operators);
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) window.CHERRY_PC_CLOUD.config.writeOperators(State.operators);
        renderOperatorMasterTab();
        showToast(`Deleted operator ${k}`, "ok");
      },
      State.opEditingKey);
  }

  function clearCustomerInputs() {
    State.custEditingKey = null;
    if ($("custCode")) $("custCode").value = "";
    if ($("custName")) $("custName").value = "";
    if ($("custEmail")) $("custEmail").value = "";
    if ($("custPhone")) $("custPhone").value = "";
    if ($("custDesc")) $("custDesc").value = "";
    if ($("custSaveBtn")) $("custSaveBtn").textContent = "Save Customer to Cloud";
  }

  function renderCustomerMasterTab() {
    renderSimpleMaster("custTableBody", State.customers, [(v, k) => v.code || v.id || k, (v) => v.name || "", (v) => v.email || "--", (v) => v.phone || "--", (v) => v.description || v.desc || "--"],
      (k, v) => {
        State.custEditingKey = k;
        if ($("custCode")) $("custCode").value = v.code || v.id || k;
        if ($("custName")) $("custName").value = v.name || "";
        if ($("custEmail")) $("custEmail").value = v.email || "";
        if ($("custPhone")) $("custPhone").value = v.phone || "";
        if ($("custDesc")) $("custDesc").value = v.description || v.desc || "";
        if ($("custSaveBtn")) $("custSaveBtn").textContent = "Update Customer in Cloud";
        renderCustomerMasterTab();
      },
      (k) => {
        delete State.customers[k];
        if (State.custEditingKey === k) clearCustomerInputs();
        saveJson("CHERRY_PC_CUSTOMERS", State.customers);
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) window.CHERRY_PC_CLOUD.config.writeCustomers(State.customers);
        renderCustomerMasterTab();
        showToast(`Deleted customer ${k}`, "ok");
      },
      State.custEditingKey);
  }

  function clearUserAccessInputs() {
    State.uaEditingKey = null;
    if ($("uaMobile")) $("uaMobile").value = "";
    if ($("uaLabel")) $("uaLabel").value = "";
    if ($("uaAddBtn")) $("uaAddBtn").textContent = "Approve User Access";
  }

  function renderUserAccessTable() {
    const ua = State.auth.user_access || {};
    const keys = Object.keys(ua).sort();
    if ($("uaCountBadge")) $("uaCountBadge").textContent = `${keys.length} Approved`;
    const tbody = $("uaTableBody");
    if (!tbody) return;
    if (keys.length === 0) {
      tbody.innerHTML = `<tr><td colspan="3" style="text-align:center; padding:18px; color:var(--text-400);">No approved mobile users yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = keys.map((k) => {
      const entry = ua[k] || {};
      const isEditing = State.uaEditingKey === k;
      return `<tr class="${isEditing ? "row-editing" : ""}">
        <td class="mono" style="font-weight:700;">${Core.escapeHtml(entry.mobile || k)}</td>
        <td>${Core.escapeHtml(entry.label || entry.name || "Authorized User")}</td>
        <td style="white-space:nowrap; text-align:right;">
          <button type="button" class="btn btn-sm ua-edit ${isEditing ? "btn-primary is-active" : ""}" data-k="${Core.escapeHtml(k)}">${isEditing ? "Editing" : "Edit"}</button>
          <button type="button" class="btn btn-soft-danger btn-sm ua-del" data-k="${Core.escapeHtml(k)}">Remove</button>
        </td>
      </tr>`;
    }).join("");
    tbody.querySelectorAll(".ua-edit").forEach((b) => {
      b.addEventListener("click", () => {
        const k = b.getAttribute("data-k");
        const entry = ua[k] || {};
        State.uaEditingKey = k;
        if ($("uaMobile")) $("uaMobile").value = entry.mobile || k;
        if ($("uaLabel")) $("uaLabel").value = entry.label || entry.name || "";
        if ($("uaAddBtn")) $("uaAddBtn").textContent = "Update User Access";
        renderUserAccessTable();
      });
    });
    tbody.querySelectorAll(".ua-del").forEach((b) => {
      b.addEventListener("click", () => {
        const k = b.getAttribute("data-k");
        delete State.auth.user_access[k];
        if (State.uaEditingKey === k) clearUserAccessInputs();
        saveJson("CHERRY_PC_USER_ACCESS", State.auth.user_access);
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
          window.CHERRY_PC_CLOUD.auth.removeUserAccess(k);
        }
        renderUserAccessTable();
        showToast(`Removed access for ${k}`, "ok");
      });
    });
  }

  // ============================================================
  // PURE 24-HOUR TIME PICKER MODAL CONTROLLER
  // ============================================================
  const TimePicker = { h: 8, m: 30, s: 0, includeSec: true, allowClear: true, onApply: null };

  function syncTimePickerDom() {
    const hh = String(TimePicker.h).padStart(2, "0");
    const mm = String(TimePicker.m).padStart(2, "0");
    const ss = String(TimePicker.s).padStart(2, "0");
    $("pcTimeH").value = hh;
    $("pcTimeM").value = mm;
    $("pcTimeS").value = ss;
    $("pcTimePreview").textContent = TimePicker.includeSec ? `${hh}:${mm}:${ss}` : `${hh}:${mm}`;
  }

  function openPcTimePicker(eyebrow, initVal, includeSec, allowClear, onApply) {
    TimePicker.includeSec = includeSec !== false;
    TimePicker.allowClear = allowClear !== false;
    TimePicker.onApply = onApply;
    const parts = String(initVal || "08:30:00").split(":");
    TimePicker.h = Math.max(0, Math.min(23, parseInt(parts[0], 10) || 0));
    TimePicker.m = Math.max(0, Math.min(59, parseInt(parts[1], 10) || 0));
    TimePicker.s = parts.length >= 3 ? Math.max(0, Math.min(59, parseInt(parts[2], 10) || 0)) : 0;

    $("pcTimeEyebrow").textContent = eyebrow || "SELECT TIME";
    $("pcTimeSteppers").classList.toggle("no-sec", !TimePicker.includeSec);
    $("pcTimeClearBtn").textContent = TimePicker.allowClear ? "Clear" : "Cancel";
    syncTimePickerDom();
    $("pcTimeModal").classList.add("active");
  }

  function setupTimePickerModal() {
    const close = () => $("pcTimeModal").classList.remove("active");
    $("pcTimeCloseBtn").addEventListener("click", close);
    $("pcTimeClearBtn").addEventListener("click", () => {
      if (TimePicker.allowClear && TimePicker.onApply) TimePicker.onApply("");
      close();
    });
    $("pcTimeApplyBtn").addEventListener("click", () => {
      const hh = String(TimePicker.h).padStart(2, "0");
      const mm = String(TimePicker.m).padStart(2, "0");
      const ss = String(TimePicker.s).padStart(2, "0");
      const out = TimePicker.includeSec ? `${hh}:${mm}:${ss}` : `${hh}:${mm}`;
      if (TimePicker.onApply) TimePicker.onApply(out);
      close();
    });
    document.querySelectorAll("[data-ts]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const f = btn.getAttribute("data-ts");
        const d = parseInt(btn.getAttribute("data-d"), 10) || 0;
        if (f === "h") TimePicker.h = (TimePicker.h + d + 24) % 24;
        if (f === "m") TimePicker.m = (TimePicker.m + d + 60) % 60;
        if (f === "s") TimePicker.s = (TimePicker.s + d + 60) % 60;
        syncTimePickerDom();
      });
    });
    const bindNum = (id, key, max) => {
      const fn = (e) => {
        const v = parseInt(e.target.value, 10);
        if (!isNaN(v)) { TimePicker[key] = Math.max(0, Math.min(max, v)); syncTimePickerDom(); }
      };
      $(id).addEventListener("input", fn);
      $(id).addEventListener("change", fn);
    };
    bindNum("pcTimeH", "h", 23);
    bindNum("pcTimeM", "m", 59);
    bindNum("pcTimeS", "s", 59);
    document.querySelectorAll("[data-tq]").forEach((chip) => {
      chip.addEventListener("click", () => {
        const v = chip.getAttribute("data-tq");
        if (v === "NOW") {
          const dt = new Date();
          TimePicker.h = dt.getHours();
          TimePicker.m = dt.getMinutes();
          TimePicker.s = dt.getSeconds();
        } else {
          const [hh, mm, ss] = v.split(":");
          TimePicker.h = parseInt(hh, 10) || 0;
          TimePicker.m = parseInt(mm, 10) || 0;
          TimePicker.s = parseInt(ss, 10) || 0;
        }
        syncTimePickerDom();
      });
    });
  }

  // ============================================================
  // MODERN CHERRY DATE PICKER MODAL (Glass calendar controller)
  // ============================================================
  const PC_MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
  ];
  const PC_MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  const DatePicker = {
    eyebrow: "FROM DATE",
    viewYear: 2026,
    viewMonth: 10,
    selectedIso: "",
    onApply: null
  };

  function syncReportDatePickerLabels() {
    const fVal = $("repFromDate") ? String($("repFromDate").value || "").trim() : "";
    const tVal = $("repToDate") ? String($("repToDate").value || "").trim() : "";
    if ($("lblRepFromDate")) {
      if (fVal && /^\d{4}-\d{2}-\d{2}$/.test(fVal)) {
        const p = fVal.split("-");
        $("lblRepFromDate").textContent = `${p[2]}-${p[1]}-${p[0]}`;
        $("lblRepFromDate").style.color = "var(--text-900)";
        $("lblRepFromDate").style.fontWeight = "700";
      } else {
        $("lblRepFromDate").textContent = "All Dates";
        $("lblRepFromDate").style.color = "var(--text-600)";
        $("lblRepFromDate").style.fontWeight = "600";
      }
    }
    if ($("lblRepToDate")) {
      if (tVal && /^\d{4}-\d{2}-\d{2}$/.test(tVal)) {
        const p = tVal.split("-");
        $("lblRepToDate").textContent = `${p[2]}-${p[1]}-${p[0]}`;
        $("lblRepToDate").style.color = "var(--text-900)";
        $("lblRepToDate").style.fontWeight = "700";
      } else {
        $("lblRepToDate").textContent = "All Dates";
        $("lblRepToDate").style.color = "var(--text-600)";
        $("lblRepToDate").style.fontWeight = "600";
      }
    }
  }

  function renderPcCalendarGrid() {
    if ($("pcCalMonthYearLabel")) {
      $("pcCalMonthYearLabel").textContent = `${PC_MONTH_NAMES[DatePicker.viewMonth] || ""} ${DatePicker.viewYear}`;
    }
    if ($("pcCalYearVal")) {
      $("pcCalYearVal").textContent = String(DatePicker.viewYear);
    }

    const mGrid = $("pcCalMonthsGrid");
    if (mGrid) {
      mGrid.innerHTML = PC_MONTH_SHORT.map((mn, idx) =>
        `<button type="button" class="pc-cal-m-btn ${idx === DatePicker.viewMonth ? "active" : ""}" data-pcmonth="${idx}">${mn}</button>`
      ).join("");
      mGrid.querySelectorAll("[data-pcmonth]").forEach((btn) => {
        btn.addEventListener("click", () => {
          DatePicker.viewMonth = parseInt(btn.getAttribute("data-pcmonth"), 10) || 0;
          if ($("pcCalYmPanel")) $("pcCalYmPanel").style.display = "none";
          renderPcCalendarGrid();
        });
      });
    }

    const grid = $("pcCalGrid");
    if (!grid) return;

    const todayIso = Core.getTodayIso();
    const dataIsoSet = new Set((State.measurements || []).map((m) => m.dateIso).filter(Boolean));

    const firstDay = new Date(DatePicker.viewYear, DatePicker.viewMonth, 1);
    const startDow = firstDay.getDay();
    const daysInMonth = new Date(DatePicker.viewYear, DatePicker.viewMonth + 1, 0).getDate();
    const prevMonthDays = new Date(DatePicker.viewYear, DatePicker.viewMonth, 0).getDate();

    const cells = [];
    for (let p = startDow - 1; p >= 0; p--) {
      const pd = prevMonthDays - p;
      const pmDt = new Date(DatePicker.viewYear, DatePicker.viewMonth - 1, pd);
      const pIso = `${pmDt.getFullYear()}-${String(pmDt.getMonth() + 1).padStart(2, "0")}-${String(pd).padStart(2, "0")}`;
      cells.push({ day: pd, iso: pIso, other: true });
    }
    for (let d = 1; d <= daysInMonth; d++) {
      const cIso = `${DatePicker.viewYear}-${String(DatePicker.viewMonth + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      cells.push({ day: d, iso: cIso, other: false });
    }
    const rem = (7 - (cells.length % 7)) % 7;
    for (let n = 1; n <= rem; n++) {
      const nmDt = new Date(DatePicker.viewYear, DatePicker.viewMonth + 1, n);
      const nIso = `${nmDt.getFullYear()}-${String(nmDt.getMonth() + 1).padStart(2, "0")}-${String(n).padStart(2, "0")}`;
      cells.push({ day: n, iso: nIso, other: true });
    }

    grid.innerHTML = cells.map((c) => {
      let cls = "pc-cal-day";
      if (c.other) cls += " is-other-month";
      if (c.iso === todayIso) cls += " is-today";
      if (c.iso === DatePicker.selectedIso) cls += " is-selected";
      const dotHtml = dataIsoSet.has(c.iso) ? `<span class="cal-data-dot"></span>` : "";
      return `<button type="button" class="${cls}" data-pcdate="${c.iso}"><span>${c.day}</span>${dotHtml}</button>`;
    }).join("");

    grid.querySelectorAll("[data-pcdate]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pickedIso = btn.getAttribute("data-pcdate");
        DatePicker.selectedIso = pickedIso;
        const parts = pickedIso.split("-");
        DatePicker.viewYear = parseInt(parts[0], 10);
        DatePicker.viewMonth = parseInt(parts[1], 10) - 1;
        renderPcCalendarGrid();
      });
    });
  }

  function openPcDatePicker(eyebrow, initVal, onApply) {
    DatePicker.eyebrow = eyebrow || "SELECT DATE";
    DatePicker.onApply = onApply;
    const curVal = String(initVal || "").trim();
    const nowDt = new Date();
    if (/^\d{4}-\d{2}-\d{2}$/.test(curVal)) {
      const p = curVal.split("-");
      DatePicker.viewYear = parseInt(p[0], 10);
      DatePicker.viewMonth = parseInt(p[1], 10) - 1;
      DatePicker.selectedIso = curVal;
    } else {
      DatePicker.viewYear = nowDt.getFullYear();
      DatePicker.viewMonth = nowDt.getMonth();
      DatePicker.selectedIso = curVal ? curVal : "";
    }
    if ($("pcDateEyebrow")) $("pcDateEyebrow").textContent = DatePicker.eyebrow;
    if ($("pcCalYmPanel")) $("pcCalYmPanel").style.display = "none";
    renderPcCalendarGrid();
    if ($("pcDateModal")) $("pcDateModal").classList.add("active");
  }

  function setupDatePickerModal() {
    const modal = $("pcDateModal");
    if (!modal) return;
    const close = () => modal.classList.remove("active");
    if ($("pcDateCloseBtn")) $("pcDateCloseBtn").addEventListener("click", close);
    modal.addEventListener("click", (e) => {
      if (e.target === modal) close();
    });
    if ($("pcDateClearBtn")) {
      $("pcDateClearBtn").addEventListener("click", () => {
        if (DatePicker.onApply) DatePicker.onApply("");
        close();
      });
    }
    if ($("pcDateApplyBtn")) {
      $("pcDateApplyBtn").addEventListener("click", () => {
        if (DatePicker.onApply) DatePicker.onApply(DatePicker.selectedIso);
        close();
      });
    }
    if ($("pcDateTodayBtn")) {
      $("pcDateTodayBtn").addEventListener("click", () => {
        const today = Core.getTodayIso();
        DatePicker.selectedIso = today;
        const p = today.split("-");
        DatePicker.viewYear = parseInt(p[0], 10);
        DatePicker.viewMonth = parseInt(p[1], 10) - 1;
        renderPcCalendarGrid();
      });
    }
    if ($("pcCalPrevBtn")) {
      $("pcCalPrevBtn").addEventListener("click", () => {
        DatePicker.viewMonth--;
        if (DatePicker.viewMonth < 0) { DatePicker.viewMonth = 11; DatePicker.viewYear--; }
        renderPcCalendarGrid();
      });
    }
    if ($("pcCalNextBtn")) {
      $("pcCalNextBtn").addEventListener("click", () => {
        DatePicker.viewMonth++;
        if (DatePicker.viewMonth > 11) { DatePicker.viewMonth = 0; DatePicker.viewYear++; }
        renderPcCalendarGrid();
      });
    }
    if ($("pcCalMonthYearBtn")) {
      $("pcCalMonthYearBtn").addEventListener("click", () => {
        const ym = $("pcCalYmPanel");
        if (ym) ym.style.display = (ym.style.display === "none" || !ym.style.display) ? "block" : "none";
      });
    }
    if ($("pcCalYearPrevBtn")) {
      $("pcCalYearPrevBtn").addEventListener("click", () => {
        DatePicker.viewYear--;
        renderPcCalendarGrid();
      });
    }
    if ($("pcCalYearNextBtn")) {
      $("pcCalYearNextBtn").addEventListener("click", () => {
        DatePicker.viewYear++;
        renderPcCalendarGrid();
      });
    }
    document.querySelectorAll("[data-pcdatequick]").forEach((chip) => {
      chip.addEventListener("click", () => {
        const q = chip.getAttribute("data-pcdatequick");
        const dt = new Date();
        if (q === "yesterday") dt.setDate(dt.getDate() - 1);
        else if (q === "7d") dt.setDate(dt.getDate() - 7);
        else if (q === "30d") dt.setDate(dt.getDate() - 30);
        const iso = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
        DatePicker.selectedIso = iso;
        DatePicker.viewYear = dt.getFullYear();
        DatePicker.viewMonth = dt.getMonth();
        renderPcCalendarGrid();
      });
    });
  }

  // ============================================================
  // ALERT NOTIFICATION CENTER DRAWER
  // ============================================================
  function renderAlertDrawer() {
    const host = $("alertListHost");
    if (!host) return;
    if (State.alerts.length === 0) {
      host.innerHTML = `<div style="text-align:center; padding:36px 16px; color:var(--text-400); font-weight:600;">✓ No active Reject, Rework or Inactive alerts.</div>`;
      return;
    }
    host.innerHTML = State.alerts.map((a) => {
      const cls = a.type === "IDLE" ? "badge-idle" : (a.type === "REJECTED" ? "badge-reject" : "badge-rework");
      return `<div style="border:1px solid var(--border-light); border-radius:12px; padding:10px 12px; background:#FFFFFF;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
          <div><span class="badge badge-ag">${a.ag}</span> <span class="badge badge-ch">${a.ch}</span></div>
          <span class="badge ${cls}">${Core.escapeHtml(a.title)}</span>
        </div>
        <div style="font-size:11.5px; color:var(--text-500); font-weight:600;">${Core.escapeHtml(a.sub)}</div>
      </div>`;
    }).join("");
  }

  function refreshAllVisibleViews() {
    if (State.currentView === "viewHome") renderHomeView();
    if (State.currentView === "viewLiveData") renderLiveDataView();
    if (State.currentView === "viewRunChart") renderRunChartView();
    if (State.currentView === "viewUsbData") renderUsbTable();
    if (State.currentView === "viewReports") renderReportsView();
    if (State.currentView === "viewAnalysis") runSpcAnalysis();
    if (State.currentView === "viewSettings") renderSettingsActiveTab();
    if (State.runChartFullscreen && State.runChartFullscreen.open) renderRunChartFullscreen();
  }

  // ============================================================
  // EVENT WIRING & INITIALIZATION
  // ============================================================
  function wireAllEvents() {
    // Sidebar toggle & nav
    $("sidebarToggleBtn").addEventListener("click", () => $("appSidebar").classList.toggle("collapsed"));
    document.querySelectorAll("[data-nav]").forEach((btn) => {
      btn.addEventListener("click", () => navigateTo(btn.getAttribute("data-nav"), btn.getAttribute("data-stab")));
    });
    document.querySelectorAll(".settings-cat-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchSettingsCategory(btn.getAttribute("data-scat")));
    });
    document.querySelectorAll(".settings-tab-pill").forEach((btn) => {
      btn.addEventListener("click", () => switchSettingsTab(btn.getAttribute("data-stab")));
    });
    document.querySelectorAll("[data-stab-jump]").forEach((btn) => {
      btn.addEventListener("click", () => switchSettingsTab(btn.getAttribute("data-stab-jump")));
    });

    // Live Data filters & export
    ["liveFilterAg", "liveFilterStatus"].forEach((id) => $(id).addEventListener("change", renderLiveDataView));
    $("liveSearchInput").addEventListener("input", renderLiveDataView);
    $("liveExportCsvBtn").addEventListener("click", () => exportRowsToCsv(State.measurements, `Cherry_Live_Data_${Core.getTodayIso()}.csv`));

    // Run Chart controls (2-col grid default + scrollback + fullscreen inspection)
    $("btnAddRunChart").addEventListener("click", () => {
      const pairs = getAllDetectedStationPairs();
      const nextPair = pairs[State.runChartPanels.length % Math.max(1, pairs.length)] || { ag: "", ch: "" };
      State.runChartPanels.push({ ag: nextPair.ag, ch: nextPair.ch, start: 0, autoFollow: true });
      renderRunChartView();
    });

    // Full-Screen Run Chart Inspection Modal controls
    $("rcFsCloseBtn").addEventListener("click", closeRunChartFullscreen);
    $("runChartFullscreenModal").addEventListener("click", (e) => {
      if (e.target === $("runChartFullscreenModal")) closeRunChartFullscreen();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && State.runChartFullscreen && State.runChartFullscreen.open) {
        closeRunChartFullscreen();
      }
    });
    $("rcFsAgSel").addEventListener("change", () => {
      State.runChartFullscreen.ag = $("rcFsAgSel").value;
      const chs = getDetectedChList(State.runChartFullscreen.ag);
      State.runChartFullscreen.ch = chs[0] || "";
      State.runChartFullscreen.autoFollow = true;
      renderRunChartFullscreen();
    });
    $("rcFsChSel").addEventListener("change", () => {
      State.runChartFullscreen.ch = $("rcFsChSel").value;
      State.runChartFullscreen.autoFollow = true;
      renderRunChartFullscreen();
    });
    $("rcFsPrevBtn").addEventListener("click", () => {
      const fs = State.runChartFullscreen;
      const cur = (rcFsScrollAnim.curVal !== undefined && rcFsScrollAnim.id) ? rcFsScrollAnim.curVal : (fs.start || 0);
      smoothScrollFullscreen(Math.round(cur) - 3, false);
    });
    $("rcFsNextBtn").addEventListener("click", () => {
      const fs = State.runChartFullscreen;
      const maxS = parseFloat($("rcFsSlider").max) || 0;
      const cur = (rcFsScrollAnim.curVal !== undefined && rcFsScrollAnim.id) ? rcFsScrollAnim.curVal : (fs.start || 0);
      const nextS = Math.min(maxS, Math.round(cur) + 3);
      smoothScrollFullscreen(nextS, nextS >= maxS);
    });
    $("rcFsLiveBtn").addEventListener("click", () => {
      smoothScrollFullscreen(999999, true);
    });
    $("rcFsSlider").addEventListener("input", () => {
      const fs = State.runChartFullscreen;
      if (rcFsScrollAnim.id) {
        cancelAnimationFrame(rcFsScrollAnim.id);
        rcFsScrollAnim.id = null;
      }
      const maxS = parseFloat($("rcFsSlider").max) || 0;
      const val = parseFloat($("rcFsSlider").value) || 0;
      rcFsScrollAnim.curVal = val;
      fs.start = Math.round(val);
      fs.autoFollow = (val >= maxS);
      updateFullscreenDisplayInPlace(val);
    });
    $("rcFsSlider").addEventListener("change", () => {
      const fs = State.runChartFullscreen;
      if (fs) {
        rcFsScrollAnim.curVal = fs.start;
        renderRunChartFullscreen();
      }
    });
    $("rcFsSvgBox").addEventListener("wheel", (e) => {
      const fs = State.runChartFullscreen;
      const maxS = parseFloat($("rcFsSlider").max) || 0;
      if (maxS <= 0) return;
      e.preventDefault();
      const delta = (e.deltaY > 0 || e.deltaX > 0) ? 2 : -2;
      const cur = (rcFsScrollAnim.curVal !== undefined && rcFsScrollAnim.id) ? rcFsScrollAnim.curVal : (fs.start || 0);
      const nextS = Math.max(0, Math.min(maxS, Math.round(cur) + delta));
      smoothScrollFullscreen(nextS, nextS >= maxS);
    }, { passive: false });

    // USB Data dropzone & actions
    const drop = $("usbDropZone");
    const fileInp = $("usbFileInput");
    drop.addEventListener("click", () => fileInp.click());
    drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("drag-over"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("drag-over"));
    drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("drag-over"); handleUsbFiles(e.dataTransfer.files); });
    fileInp.addEventListener("change", (e) => { handleUsbFiles(e.target.files); fileInp.value = ""; });

    $("btnUsbAssignPopup").addEventListener("click", openUsbAssignModal);
    $("usbAssignCloseBtn").addEventListener("click", () => $("usbAssignModal").classList.remove("active"));
    $("usbAssignCancelBtn").addEventListener("click", () => $("usbAssignModal").classList.remove("active"));
    $("usbAssignConfirmBtn").addEventListener("click", () => {
      const item = $("usbAssignItem") ? $("usbAssignItem").value : "";
      const cust = $("usbAssignCustomer") ? $("usbAssignCustomer").value : "";
      const mach = $("usbAssignMachine") ? $("usbAssignMachine").value : "";
      State.usbRows.forEach((r) => {
        if (item) r.item = item;
        if (cust) r.customer = cust;
        if (mach) r.machine_id = mach;
      });
      $("usbAssignModal").classList.remove("active");
      renderUsbTable();
      showToast("Metadata applied to loaded USB rows.", "ok");
    });

    $("btnUsbClear").addEventListener("click", () => { State.usbRows = []; renderUsbTable(); });
    $("btnUsbUploadCloud").addEventListener("click", async () => {
      if (State.usbRows.length === 0) return;
      if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
        $("btnUsbUploadCloud").disabled = true;
        $("btnUsbUploadCloud").textContent = "Uploading to Cloud...";
        try {
          const n = await window.CHERRY_PC_CLOUD.measurements.pushBatch(State.usbRows);
          showToast(`Uploaded & synced ${n} USB measurement(s) to Cloud!`, "ok");
          State.usbRows = [];
          renderUsbTable();
        } catch (err) {
          showToast("Cloud upload error: " + (err.message || err), "err");
        } finally {
          $("btnUsbUploadCloud").textContent = "Upload & Sync to Cloud";
          renderUsbTable();
        }
      } else {
        // Offline local merge fallback
        State.usbRows.forEach((r, idx) => {
          State.measurements.unshift(Object.assign({ id: `LOCAL_${Date.now()}_${idx}`, dateIso: Core.parseDateStrToIso(r.date), ts: Core.parseRecordMs(r.date, r.time) }, r));
        });
        rebuildFleetFromMeasurements();
        State.usbRows = [];
        renderUsbTable();
        showToast("Imported locally (offline mode).", "ok");
      }
    });

    // Reports controls
    ["repFromDate", "repToDate", "repFilterAg", "repFilterCh", "repFilterStatus", "repFilterCustomer", "repFilterOperator", "repFilterMachine", "repFilterItem"].forEach((id) => {
      const el = $(id);
      if (el) el.addEventListener("change", renderReportsView);
    });
    if ($("btnRepFromDate")) {
      $("btnRepFromDate").addEventListener("click", () => {
        openPcDatePicker("REPORT · FROM DATE", $("repFromDate").value, (iso) => {
          $("repFromDate").value = iso;
          syncReportDatePickerLabels();
          renderReportsView();
        });
      });
    }
    if ($("btnRepToDate")) {
      $("btnRepToDate").addEventListener("click", () => {
        openPcDatePicker("REPORT · TO DATE", $("repToDate").value, (iso) => {
          $("repToDate").value = iso;
          syncReportDatePickerLabels();
          renderReportsView();
        });
      });
    }
    if ($("repSortField")) {
      $("repSortField").addEventListener("change", (e) => {
        const val = e.target.value || "datetime_desc";
        const parts = val.split("_");
        State.reportSort.field = parts[0] || "datetime";
        State.reportSort.direction = parts[1] || "desc";
        renderReportsView();
      });
    }
    document.querySelectorAll(".rep-th-sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const f = th.getAttribute("data-sort");
        if (!f) return;
        if (State.reportSort.field === f) {
          State.reportSort.direction = (State.reportSort.direction === "asc") ? "desc" : "asc";
        } else {
          State.reportSort.field = f;
          State.reportSort.direction = (f === "datetime" || f === "status") ? "desc" : "asc";
        }
        renderReportsView();
      });
    });
    $("repSearchInput").addEventListener("input", renderReportsView);
    $("btnRepFromTime").addEventListener("click", () => {
      openPcTimePicker("REPORT · FROM TIME", $("repFromTimeVal").value || "00:00:00", true, true, (v) => {
        $("repFromTimeVal").value = v;
        $("lblRepFromTime").textContent = v || "00:00:00";
        renderReportsView();
      });
    });
    $("btnRepToTime").addEventListener("click", () => {
      openPcTimePicker("REPORT · TO TIME", $("repToTimeVal").value || "23:59:59", true, true, (v) => {
        $("repToTimeVal").value = v;
        $("lblRepToTime").textContent = v || "23:59:59";
        renderReportsView();
      });
    });
    $("repResetFiltersBtn").addEventListener("click", () => {
      $("repFromDate").value = ""; $("repToDate").value = "";
      syncReportDatePickerLabels();
      $("repFromTimeVal").value = ""; $("lblRepFromTime").textContent = "00:00:00";
      $("repToTimeVal").value = ""; $("lblRepToTime").textContent = "23:59:59";
      $("repFilterAg").value = "ALL"; $("repFilterCh").value = "ALL"; $("repFilterStatus").value = "ALL";
      if ($("repFilterCustomer")) $("repFilterCustomer").value = "ALL";
      if ($("repFilterOperator")) $("repFilterOperator").value = "ALL";
      if ($("repFilterMachine")) $("repFilterMachine").value = "ALL";
      if ($("repFilterItem")) $("repFilterItem").value = "ALL";
      State.reportSort = { field: "datetime", direction: "desc" };
      if ($("repSortField")) $("repSortField").value = "datetime_desc";
      $("repSearchInput").value = "";
      renderReportsView();
    });
    $("repExportCsvBtn").addEventListener("click", () => exportRowsToCsv(getShortlistedSpcRows(), `Cherry_Production_Report_${Core.getTodayIso()}.csv`));
    $("repPrintPdfBtn").addEventListener("click", printProductionReportPdf);
    $("repOpenSpcBtn").addEventListener("click", () => {
      toggleReportSpc(!State.reportSpcOpen, !State.reportSpcOpen);
    });
    $("repInlineSpcBtn").addEventListener("click", () => {
      toggleReportSpc(true, true);
    });
    $("spcHideBtn").addEventListener("click", () => toggleReportSpc(false, false));
    $("repClearSelBtn").addEventListener("click", () => {
      State.reportSelectedIds.clear();
      renderReportsView();
    });
    $("repSelectAllChk").addEventListener("change", (e) => {
      const rows = (State.reportFiltered || []).slice(0, 600);
      if (e.target.checked) rows.forEach((r) => State.reportSelectedIds.add(r.id));
      else State.reportSelectedIds.clear();
      renderReportsView();
    });

    // Inline SPC Analysis controls (right inside Report Page)
    $("spcSubgroupSel").addEventListener("change", runSpcAnalysis);
    $("spcRunBtn").addEventListener("click", runSpcAnalysis);
    $("spcPrintPdfBtn").addEventListener("click", printSpcAnalysisPdf);

    // SPC Chart Full-Screen Expand triggers
    document.querySelectorAll(".spc-expand-trigger").forEach((btn) => {
      btn.addEventListener("click", () => {
        openSpcChartExpand(btn.getAttribute("data-spc-chart"));
      });
    });
    if ($("spcFsCloseBtn")) {
      $("spcFsCloseBtn").addEventListener("click", closeSpcChartExpand);
    }
    if ($("spcChartExpandModal")) {
      $("spcChartExpandModal").addEventListener("click", (e) => {
        if (e.target === $("spcChartExpandModal")) closeSpcChartExpand();
      });
    }
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && $("spcChartExpandModal") && $("spcChartExpandModal").classList.contains("active")) {
        closeSpcChartExpand();
      }
    });

    // Component Setup controls
    $("csAgSelect").addEventListener("change", () => {
      clearComponentSetupInputs();
      renderComponentSetupTab();
    });
    $("csChSelect").addEventListener("change", () => {
      clearComponentSetupInputs();
      renderComponentSetupTab();
    });
    $("csTypeHole").addEventListener("click", () => { State.csFeatureType = "HOLE"; $("csTypeHole").classList.add("active"); $("csTypeShaft").classList.remove("active"); });
    $("csTypeShaft").addEventListener("click", () => { State.csFeatureType = "SHAFT"; $("csTypeShaft").classList.add("active"); $("csTypeHole").classList.remove("active"); });
    $("csResetBtn").addEventListener("click", () => {
      clearComponentSetupInputs();
      renderComponentSetupTab();
      showToast("Inputs reset", "info");
    });
    $("csSaveBtn").addEventListener("click", () => {
      const ag = $("csAgSelect").value;
      const ch = $("csChSelect").value;
      if (!ag || !ch) { showToast("Wait for an Air Gauge & Channel to be detected first.", "err"); return; }
      const nom = parseFloat($("csNominal").value);
      const uRaw = parseFloat(String($("csUpperTol").value).replace(/^\+/, "").trim());
      const lRaw = parseFloat(String($("csLowerTol").value).trim());
      if (isNaN(nom) || isNaN(uRaw) || isNaN(lRaw)) { showToast("Enter valid Nominal, Lower Tol and Upper Tol numbers.", "err"); return; }
      const usl = uRaw > nom / 2 ? uRaw : (nom + Math.abs(uRaw));
      const lsl = lRaw > nom / 2 ? lRaw : (nom - Math.abs(lRaw));
      if (usl <= lsl) { showToast("Upper tolerance must be greater than Lower tolerance.", "err"); return; }

      const key = `${ag}|${ch}`;
      const oldKey = State.csEditingKey;
      if (oldKey && oldKey !== key) {
        delete State.tolerances[oldKey];
        delete State.componentSetup[oldKey];
      }
      State.tolerances[key] = {
        nominal: nom.toFixed(4),
        upperTol: (uRaw >= 0 ? "+" : "") + uRaw.toFixed(4),
        lowerTol: "-" + Math.abs(lRaw).toFixed(4),
        usl: usl.toFixed(4),
        lsl: lsl.toFixed(4),
        compType: State.csFeatureType,
        defined: true
      };
      const itemCode = $("csItemSelect") ? $("csItemSelect").value : "";
      const custCode = $("csCustomerSelect") ? $("csCustomerSelect").value : "";
      const machId = $("csMachineSelect") ? $("csMachineSelect").value : "";
      State.componentSetup[key] = {
        airgauge_id: ag,
        channel: ch,
        nominal: nom.toFixed(4),
        utl: usl.toFixed(4),
        ltl: lsl.toFixed(4),
        compType: State.csFeatureType,
        item_code: itemCode,
        item_name: itemCode && State.items[itemCode] ? State.items[itemCode].name : "",
        customer_code: custCode,
        customer_name: custCode && State.customers[custCode] ? State.customers[custCode].name : "",
        machine_id: machId
      };
      saveJson("CHERRY_PC_TOLERANCES", State.tolerances);
      saveJson("CHERRY_PC_COMPONENT_SETUP", State.componentSetup);
      if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
        window.CHERRY_PC_CLOUD.config.writeTolerances(State.tolerances);
        window.CHERRY_PC_CLOUD.config.writeComponentSetup(State.componentSetup);
      }
      reclassifyAllMeasurements();
      clearComponentSetupInputs();
      renderComponentSetupTab();
      showToast(`Saved & synced ${ag} · ${ch} tolerances to Cloud!`, "ok");
    });

    // Idle Time controls
    $("idleAgSelect").addEventListener("change", renderIdleTimeTab);
    $("idleChSelect").addEventListener("change", () => {
      const ag = $("idleAgSelect").value, ch = $("idleChSelect").value;
      if (ag && ch) $("idleMinsInput").value = String(getStationIdleLimit(ag, ch).idleMinutes);
      syncIdleTimeSelects();
    });
    document.querySelectorAll("[data-idlepreset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        $("idleMinsInput").value = btn.getAttribute("data-idlepreset");
        document.querySelectorAll("[data-idlepreset]").forEach((b) => b.classList.toggle("active", b === btn));
      });
    });
    $("idleSaveLimitBtn").addEventListener("click", () => {
      const ag = $("idleAgSelect").value, ch = $("idleChSelect").value;
      const mins = Math.max(1, Math.min(180, parseInt($("idleMinsInput").value, 10) || 10));
      if (!ag || !ch) { showToast("Select a detected Air Gauge and Channel.", "err"); return; }
      if (!State.idle.stations) State.idle.stations = {};
      State.idle.stations[`${ag}|${ch}`] = { idleMinutes: mins };
      persistIdleConfig();
      showToast(`Saved ${ag} · ${ch} idle limit: ${mins}m`, "ok");
    });

    // Shift Time & Breaks controls
    document.querySelectorAll(".shift-preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const p = btn.getAttribute("data-shiftpreset");
        if (!State.pendingShift) {
          State.pendingShift = JSON.parse(JSON.stringify(State.shift || {}));
        }
        State.pendingShift.preset = p;
        if (p === "3_shifts") {
          State.pendingShift.shift1 = { name: "Shift 1 (Morning)", start: "06:00", end: "14:00" };
          State.pendingShift.shift2 = { name: "Shift 2 (Evening)", start: "14:00", end: "22:00" };
          State.pendingShift.shift3 = { name: "Shift 3 (Night)", start: "22:00", end: "06:00" };
        } else if (p === "2_shifts") {
          State.pendingShift.shift1 = { name: "Shift 1 (Day)", start: "08:00", end: "20:00" };
          State.pendingShift.shift2 = { name: "Shift 2 (Night)", start: "20:00", end: "08:00" };
          State.pendingShift.shift3 = { name: "Shift 3 (Inactive)", start: "00:00", end: "00:00" };
        } else {
          State.pendingShift.shift1 = { name: "General Shift", start: "08:30", end: "17:30" };
          State.pendingShift.shift2 = { name: "Shift 2 (Inactive)", start: "00:00", end: "00:00" };
          State.pendingShift.shift3 = { name: "Shift 3 (Inactive)", start: "00:00", end: "00:00" };
        }
        renderShiftTimeTab();
      });
    });
    $("saveShiftBtn").addEventListener("click", () => {
      if (State.pendingShift) {
        State.shift = JSON.parse(JSON.stringify(State.pendingShift));
      }
      persistShiftConfig();
      renderShiftTimeTab();
      showToast("Shift timings saved to Cloud!", "ok");
    });
    $("btnBrkStart").addEventListener("click", () => openPcTimePicker("BREAK · START TIME", $("brkStartVal").value, false, false, (v) => { $("brkStartVal").value = v; $("lblBrkStart").textContent = v; }));
    $("btnBrkEnd").addEventListener("click", () => openPcTimePicker("BREAK · END TIME", $("brkEndVal").value, false, false, (v) => { $("brkEndVal").value = v; $("lblBrkEnd").textContent = v; }));
    document.querySelectorAll("[data-brkpreset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [n, s, e] = btn.getAttribute("data-brkpreset").split("|");
        $("brkNameInput").value = n;
        $("brkStartVal").value = s; $("lblBrkStart").textContent = s;
        $("brkEndVal").value = e; $("lblBrkEnd").textContent = e;
      });
    });
    $("addBreakBtn").addEventListener("click", () => {
      const name = $("brkNameInput").value.trim() || "Break";
      const start = $("brkStartVal").value;
      const end = $("brkEndVal").value;
      if (!start || !end || start === end) { showToast("Select valid Start and End times.", "err"); return; }
      if (!Array.isArray(State.shift.breaks)) State.shift.breaks = [];
      State.shift.breaks.push({ id: `brk_${Date.now()}`, name, start, end });
      if (State.pendingShift) State.pendingShift.breaks = State.shift.breaks;
      $("brkNameInput").value = "";
      persistShiftConfig();
      showToast(`Added scheduled break "${name}" (${start} – ${end})`, "ok");
    });

    // Plant Calendar & Holidays Controls
    if ($("btnPlantStateOpen")) {
      $("btnPlantStateOpen").addEventListener("click", () => {
        if (!State.calendar) State.calendar = {};
        State.calendar.plant_status_override = { is_closed: false, reason: "Normal Production" };
        persistCalendarConfig();
        renderPlantCalendarTab();
        showToast("Plant Operational State set to Normal Production!", "ok");
      });
    }
    if ($("btnPlantStateClosed")) {
      $("btnPlantStateClosed").addEventListener("click", () => {
        if (!State.calendar) State.calendar = {};
        const reasonInput = $("plantCloseReasonInput");
        const reason = (reasonInput && reasonInput.value.trim()) || "Plant Closed by Admin";
        State.calendar.plant_status_override = { is_closed: true, reason: reason };
        persistCalendarConfig();
        renderPlantCalendarTab();
        showToast(`Plant marked CLOSED: ${reason}`, "warn");
      });
    }
    if ($("presetMonSat")) {
      $("presetMonSat").addEventListener("click", () => {
        if (!State.calendar) State.calendar = {};
        State.calendar.working_days = { mon: true, tue: true, wed: true, thu: true, fri: true, sat: true, sun: false };
        renderPlantCalendarTab();
      });
    }
    if ($("presetMonFri")) {
      $("presetMonFri").addEventListener("click", () => {
        if (!State.calendar) State.calendar = {};
        State.calendar.working_days = { mon: true, tue: true, wed: true, thu: true, fri: false, sat: false, sun: false };
        renderPlantCalendarTab();
      });
    }
    if ($("presetAllDays")) {
      $("presetAllDays").addEventListener("click", () => {
        if (!State.calendar) State.calendar = {};
        State.calendar.working_days = { mon: true, tue: true, wed: true, thu: true, fri: true, sat: true, sun: true };
        renderPlantCalendarTab();
      });
    }
    document.querySelectorAll("[data-holpreset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [name, date] = btn.getAttribute("data-holpreset").split("|");
        if ($("holidayNameInput")) $("holidayNameInput").value = name;
        if ($("holidayDateInput")) $("holidayDateInput").value = date;
      });
    });
    if ($("addHolidayBtn")) {
      $("addHolidayBtn").addEventListener("click", () => {
        const date = $("holidayDateInput").value;
        const name = ($("holidayNameInput").value || "").trim() || "Declared Holiday";
        if (!date) { showToast("Select a valid holiday date.", "err"); return; }
        if (!State.calendar) State.calendar = {};
        if (!Array.isArray(State.calendar.holidays)) State.calendar.holidays = [];
        if (State.calendar.holidays.some((h) => h && h.date === date)) {
          showToast(`A holiday on ${date} already exists.`, "err");
          return;
        }
        State.calendar.holidays.push({ id: `hol_${Date.now()}`, date, name });
        if ($("holidayNameInput")) $("holidayNameInput").value = "";
        persistCalendarConfig();
        renderPlantCalendarTab();
        showToast(`Added holiday: ${name} (${date})`, "ok");
      });
    }
    if ($("saveCalendarBtn")) {
      $("saveCalendarBtn").addEventListener("click", () => {
        if (!State.calendar) State.calendar = {};
        const wDays = {};
        ["mon", "tue", "wed", "thu", "fri", "sat", "sun"].forEach((d) => {
          const chk = $("calDay_" + d);
          wDays[d] = chk ? chk.checked : (d !== "sun");
        });
        State.calendar.working_days = wDays;
        const reasonInput = $("plantCloseReasonInput");
        if (State.calendar.plant_status_override && State.calendar.plant_status_override.is_closed) {
          State.calendar.plant_status_override.reason = (reasonInput && reasonInput.value.trim()) || "Plant Closed by Admin";
        }
        persistCalendarConfig();
        renderPlantCalendarTab();
        showToast("Plant Operating Calendar saved to Cloud!", "ok");
      });
    }

    $("idleLogRefreshBtn").addEventListener("click", renderIdleLogTab);

    // Master Save Buttons
    $("machSaveBtn").addEventListener("click", () => {
      const code = $("machCode").value.trim();
      const name = $("machName").value.trim();
      const desc = $("machDesc").value.trim();
      if (!code || !name) { showToast("Enter Machine Code and Name.", "err"); return; }
      const oldKey = State.machEditingKey;
      if (oldKey && oldKey !== code && State.machines[oldKey]) {
        delete State.machines[oldKey];
      }
      State.machines[code] = { id: code, code, name, desc, description: desc };
      saveJson("CHERRY_PC_MACHINES", State.machines);
      if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) window.CHERRY_PC_CLOUD.config.writeMachines(State.machines);
      clearMachineInputs();
      renderMachineMasterTab();
      showToast(oldKey ? `Updated Machine ${code} in Cloud!` : `Saved Machine ${code} to Cloud!`, "ok");
    });
    if ($("machResetBtn")) {
      $("machResetBtn").addEventListener("click", () => {
        clearMachineInputs();
        renderMachineMasterTab();
        showToast("Machine inputs reset", "info");
      });
    }

    $("itemSaveBtn").addEventListener("click", () => {
      const code = $("itemCode").value.trim();
      const name = $("itemName").value.trim();
      if (!code || !name) { showToast("Enter Item Code and Name.", "err"); return; }
      const oldKey = State.itemEditingKey;
      if (oldKey && oldKey !== code && State.items[oldKey]) {
        delete State.items[oldKey];
      }
      State.items[code] = { id: code, code, name, drawing_no: $("itemDrawing").value.trim(), revision_no: $("itemRev").value.trim() };
      saveJson("CHERRY_PC_ITEMS", State.items);
      if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) window.CHERRY_PC_CLOUD.config.writeItems(State.items);
      clearItemInputs();
      renderItemMasterTab();
      showToast(oldKey ? `Updated Item ${code} in Cloud!` : `Saved Item ${code} to Cloud!`, "ok");
    });
    if ($("itemResetBtn")) {
      $("itemResetBtn").addEventListener("click", () => {
        clearItemInputs();
        renderItemMasterTab();
        showToast("Item inputs reset", "info");
      });
    }

    $("opSaveBtn").addEventListener("click", () => {
      const id = $("opId").value.trim();
      const name = $("opName").value.trim();
      const desc = $("opDesc").value.trim();
      if (!id || !name) { showToast("Enter Operator ID and Name.", "err"); return; }
      const oldKey = State.opEditingKey;
      if (oldKey && oldKey !== id && State.operators[oldKey]) {
        delete State.operators[oldKey];
      }
      State.operators[id] = { id, code: id, name, phone: $("opPhone").value.trim(), desc, description: desc };
      saveJson("CHERRY_PC_OPERATORS", State.operators);
      if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) window.CHERRY_PC_CLOUD.config.writeOperators(State.operators);
      clearOperatorInputs();
      renderOperatorMasterTab();
      showToast(oldKey ? `Updated Operator ${id} in Cloud!` : `Saved Operator ${id} to Cloud!`, "ok");
    });
    if ($("opResetBtn")) {
      $("opResetBtn").addEventListener("click", () => {
        clearOperatorInputs();
        renderOperatorMasterTab();
        showToast("Operator inputs reset", "info");
      });
    }

    $("custSaveBtn").addEventListener("click", () => {
      const code = $("custCode").value.trim();
      const name = $("custName").value.trim();
      const desc = $("custDesc").value.trim();
      if (!code || !name) { showToast("Enter Customer Code and Name.", "err"); return; }
      const oldKey = State.custEditingKey;
      if (oldKey && oldKey !== code && State.customers[oldKey]) {
        delete State.customers[oldKey];
      }
      State.customers[code] = { id: code, code, name, email: $("custEmail").value.trim(), phone: $("custPhone").value.trim(), desc, description: desc };
      saveJson("CHERRY_PC_CUSTOMERS", State.customers);
      if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) window.CHERRY_PC_CLOUD.config.writeCustomers(State.customers);
      clearCustomerInputs();
      renderCustomerMasterTab();
      showToast(oldKey ? `Updated Customer ${code} in Cloud!` : `Saved Customer ${code} to Cloud!`, "ok");
    });
    if ($("custResetBtn")) {
      $("custResetBtn").addEventListener("click", () => {
        clearCustomerInputs();
        renderCustomerMasterTab();
        showToast("Customer inputs reset", "info");
      });
    }

    // Click cloud status pill to force immediate live refresh
    if ($("cloudStatusPill")) {
      $("cloudStatusPill").style.cursor = "pointer";
      $("cloudStatusPill").title = "Click to sync live data from Cloud now";
      $("cloudStatusPill").addEventListener("click", () => {
        if (window.CHERRY_PC_CLOUD && typeof window.CHERRY_PC_CLOUD.refreshNow === "function") {
          window.CHERRY_PC_CLOUD.refreshNow();
          showToast("Refreshing live Cloud data...", "ok");
        }
      });
    }

    $("uaAddBtn").addEventListener("click", () => {
      const mob = $("uaMobile").value.replace(/\D/g, "");
      if (mob.length < 10) { showToast("Enter a valid 10-digit mobile number.", "err"); return; }
      const oldKey = State.uaEditingKey;
      if (oldKey && oldKey !== mob && State.auth.user_access[oldKey]) {
        delete State.auth.user_access[oldKey];
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
          window.CHERRY_PC_CLOUD.auth.removeUserAccess(oldKey);
        }
      }
      const entry = { mobile: mob, label: $("uaLabel").value.trim() || "Authorized User", approvedAt: Date.now() };
      State.auth.user_access[mob] = entry;
      saveJson("CHERRY_PC_USER_ACCESS", State.auth.user_access);
      if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
        window.CHERRY_PC_CLOUD.auth.writeUserAccess(mob, entry);
      }
      clearUserAccessInputs();
      renderUserAccessTable();
      showToast(oldKey ? `Updated mobile ${mob}` : `Approved mobile ${mob}`, "ok");
    });
    if ($("uaResetBtn")) {
      $("uaResetBtn").addEventListener("click", () => {
        clearUserAccessInputs();
        renderUserAccessTable();
        showToast("User access inputs reset", "info");
      });
    }

    // Alert drawer
    $("openAlertsBtn").addEventListener("click", () => { renderAlertDrawer(); $("alertDrawerOverlay").classList.add("active"); });
    $("alertCloseBtn").addEventListener("click", () => $("alertDrawerOverlay").classList.remove("active"));
    $("alertDrawerOverlay").addEventListener("click", (e) => { if (e.target === $("alertDrawerOverlay")) $("alertDrawerOverlay").classList.remove("active"); });
    $("alertClearBtn").addEventListener("click", () => { State.alerts = []; $("headerAlertCount").textContent = "0"; renderAlertDrawer(); });

    // Logout page
    $("logoutCancelBtn").addEventListener("click", () => navigateTo("viewHome"));
    $("logoutConfirmBtn").addEventListener("click", () => {
      State.user = null;
      saveJson("CHERRY_PC_AUTH_SESSION", null);
      showAuthGate();
      showToast("Signed out cleanly.", "ok");
    });
  }

  // ============================================================
  // BOOTSTRAP
  // ============================================================
  function startClockAndIdleTicker() {
    const tick = () => {
      const now = new Date();
      const clk = $("headerClock");
      if (clk) {
        clk.textContent = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}:${String(now.getSeconds()).padStart(2, "0")}`;
      }
      rebuildAlerts();
      if (State.currentView === "viewHome") renderHomeView();
      else if (State.currentView === "viewLiveData") renderLiveDataView();
      else if (State.currentView === "viewSettings" && State.activeSettingsTab === "tabIdleTime") {
        renderIdleLiveAlertsSection();
      } else if (State.currentView === "viewSettings" && State.activeSettingsTab === "tabIdleLog") {
        renderIdleLogTab();
      }
    };
    tick();
    setInterval(tick, 1000);
  }

  function init() {
    setupAuthEvents();
    setupTimePickerModal();
    setupDatePickerModal();
    wireAllEvents();
    startClockAndIdleTicker();

    // Smooth splash completion
    setTimeout(() => { if ($("splashBarFill")) $("splashBarFill").style.width = "85%"; }, 150);
    setTimeout(() => {
      if ($("splashBarFill")) $("splashBarFill").style.width = "100%";
      if ($("pcSplash")) $("pcSplash").classList.add("hidden");
      if (!State.user) showAuthGate();
      else hideAuthGate();
      refreshAllVisibleViews();
    }, 550);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
