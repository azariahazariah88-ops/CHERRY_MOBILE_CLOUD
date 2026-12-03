// ============================================================
// CHERRY SPC PC CLOUD — COMPLETE APPLICATION CONTROLLER
// Full feature parity with CHERRY_SPC.py + Live 2-Way Mobile Cloud Sync
// ============================================================

(function () {
  "use strict";

  const Core = window.CherryCore;
  const ADMIN_PASSKEY = "cherry@admin";

  const naturalCollator = (typeof Intl !== "undefined" && Intl.Collator)
    ? new Intl.Collator(undefined, { numeric: true, sensitivity: "base" })
    : null;

  function compareNatural(a, b) {
    const sa = String(a ?? "").trim();
    const sb = String(b ?? "").trim();
    const cmp = naturalCollator
      ? naturalCollator.compare(sa, sb)
      : sa.localeCompare(sb, undefined, { numeric: true, sensitivity: "base" });
    return cmp !== 0 ? cmp : (sa < sb ? -1 : (sa > sb ? 1 : 0));
  }

  function sortMasterKeys(dict, labelFn) {
    const src = dict || {};
    return Object.keys(src).sort((ka, kb) => {
      const va = src[ka] || {};
      const vb = src[kb] || {};
      const cmp = compareNatural(va.code || va.id || ka, vb.code || vb.id || kb);
      if (cmp !== 0) return cmp;
      if (typeof labelFn === "function") {
        const lCmp = compareNatural(labelFn(va, ka), labelFn(vb, kb));
        if (lCmp !== 0) return lCmp;
      }
      return compareNatural(ka, kb);
    });
  }

  function getDefaultIdleConfig() {
    return { idleMinutes: 10, stations: {}, operationalGrace: {} };
  }

  function getDefaultShiftConfig() {
    return {
      preset: "3_shifts",
      shift1: { name: "Shift 1 (Morning)", start: "06:00", end: "14:00" },
      shift2: { name: "Shift 2 (Evening)", start: "14:00", end: "22:00" },
      shift3: { name: "Shift 3 (Night)", start: "22:00", end: "06:00" },
      handoverAlert: true,
      breaks: []
    };
  }

  function getDefaultCalendarConfig() {
    return {
      working_days: { mon: true, tue: true, wed: true, thu: true, fri: true, sat: true, sun: false },
      holidays: [],
      plant_status_override: { is_closed: false, reason: "Normal Production" }
    };
  }

  function clearLegacyCloudLocalStorage() {
    const keys = [
      "CHERRY_PC_ORG",
      "CHERRY_PC_ACCOUNTS",
      "CHERRY_PC_USER_ACCESS",
      "CHERRY_PC_TOLERANCES",
      "CHERRY_PC_COMPONENT_SETUP",
      "CHERRY_PC_IDLE",
      "CHERRY_PC_STATION_STATUS",
      "CHERRY_PC_SHIFT",
      "CHERRY_PC_CALENDAR",
      "CHERRY_PC_AIRGAUGES",
      "CHERRY_PC_MACHINES",
      "CHERRY_PC_ITEMS",
      "CHERRY_PC_PROCESSES",
      "CHERRY_PC_OPERATORS",
      "CHERRY_PC_CUSTOMERS",
      "CHERRY_PC_RUNCHARTS"
    ];
    keys.forEach((k) => {
      try { localStorage.removeItem(k); } catch (e) {}
    });
  }
  clearLegacyCloudLocalStorage();

  // ============================================================
  // GLOBAL APPLICATION STATE (100% Firebase Cloud Authoritative)
  // ============================================================
  const State = {
    currentView: "viewHome",
    activeSettingsTab: "tabItemMaster",
    cloudConnected: false,
    user: loadJson("CHERRY_PC_AUTH_SESSION", null),
    auth: {
      organization: null,
      accounts: {},
      user_access: {}
    },
    measurements: [],      // newest first
    fleet: {},             // { 'AG-01': { cnc, channels: { 'CH-01': { reading, drawing, status, time, date, ts, history: [] } } } }
    tolerances: {},
    componentSetup: {},
    idle: getDefaultIdleConfig(),
    idleLogs: {},
    idleLogFiltered: [],
    idleLogStationSummary: [],
    idleLogPreset: "today",
    idleLogLastCloudSyncMs: 0,
    stationStatus: {},
    stationActivityMap: {},
    recordLiveArrivalMs: {},
    shift: getDefaultShiftConfig(),
    pendingShift: null,
    calendar: getDefaultCalendarConfig(),
    airgauges: {},
    machines: {},
    items: {},
    processes: {},
    operators: {},
    customers: {},
    runChartPanels: [],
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

  function formatOffsetDisplay(rawOffset) {
    if (rawOffset === undefined || rawOffset === null || rawOffset === "") return "+00";
    const s = String(rawOffset).trim();
    const num = parseInt(s, 10);
    if (isNaN(num)) return s || "+00";
    const sign = (num < 0 || (num === 0 && s.charAt(0) === "-")) ? "-" : "+";
    return sign + String(Math.abs(num)).padStart(2, "0");
  }

  function findEntryByAgChDrawing(dict, ag, ch, drawingVal, onlyDefined) {
    if (!dict || typeof dict !== "object") return null;
    const isOk = (e) => e && typeof e === "object" && (!onlyDefined || e.defined);
    const agId = Core.formatAgId(ag);
    const chId = Core.formatChId(ch);
    const nomNum = (drawingVal !== undefined && drawingVal !== null && String(drawingVal).trim() !== "")
      ? parseFloat(drawingVal)
      : NaN;

    if (!isNaN(nomNum)) {
      const exactKey = `${agId}|${chId}|${nomNum.toFixed(4)}`;
      if (isOk(dict[exactKey])) return dict[exactKey];
      const keys = Object.keys(dict);
      for (let i = 0; i < keys.length; i++) {
        const k = keys[i];
        if (!k.startsWith(`${agId}|${chId}|`)) continue;
        const entry = dict[k];
        if (!isOk(entry)) continue;
        const eNom = parseFloat(entry.nominal !== undefined ? entry.nominal : k.split("|")[2]);
        if (!isNaN(eNom) && Math.abs(eNom - nomNum) < 0.0002) return entry;
      }
      const leg = dict[`${agId}|${chId}`] || dict[`${agId}_${chId}`];
      if (isOk(leg)) {
        const legNom = parseFloat(leg.nominal);
        if (isNaN(legNom) || Math.abs(legNom - nomNum) < 0.0002) return leg;
      }
      return null;
    }

    const leg = dict[`${agId}|${chId}`] || dict[`${agId}_${chId}`];
    if (isOk(leg)) return leg;
    const prefixKeys = Object.keys(dict).filter((k) => k.startsWith(`${agId}|${chId}|`) && isOk(dict[k]));
    if (prefixKeys.length > 0) return dict[prefixKeys[prefixKeys.length - 1]];
    return null;
  }

  function getComponentSetupFor(ag, ch, drawingVal) {
    return findEntryByAgChDrawing(State.componentSetup, ag, ch, drawingVal, false);
  }

  function getToleranceFor(ag, ch, drawingVal) {
    const t = State.tolerances || {};
    const specific = findEntryByAgChDrawing(t, ag, ch, drawingVal, true);
    if (specific) return specific;
    const agId = Core.formatAgId(ag);
    if (t[agId] && t[agId].defined) {
      const nomNum = parseFloat(drawingVal);
      const agNom = parseFloat(t[agId].nominal);
      if (isNaN(nomNum) || isNaN(agNom) || Math.abs(agNom - nomNum) < 0.0002) return t[agId];
    }
    if (t.GLOBAL && t.GLOBAL.defined) return t.GLOBAL;
    return null;
  }

  function classifyReading(readingVal, ag, ch, fallbackStatus, drawingVal) {
    const v = parseFloat(readingVal);
    if (isNaN(v)) return String(fallbackStatus || "ACCEPTED").toUpperCase();
    const tol = getToleranceFor(ag, ch, drawingVal);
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
    const addKeyDict = (dict) => {
      Object.keys(dict || {}).forEach((k) => {
        if (k.includes("|")) {
          const parts = k.split("|");
          ensure(parts[0], parts[1], "--");
        }
      });
    };
    addKeyDict(State.tolerances);
    addKeyDict(State.componentSetup);
    addKeyDict(State.idle && State.idle.stations);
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

  function getStationGraceMs(ag, ch) {
    const agId = Core.formatAgId(ag);
    const chId = Core.formatChId(ch);
    const key = `${agId}|${chId}`;
    const gMap = (State.idle && State.idle.operationalGrace) || {};
    return Math.max(Number(gMap[key] || 0), Number(gMap[`${agId}|${chId}`.replace("|", "_")] || 0), Number(gMap[`${agId}|ALL`] || 0), 0);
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
      clearLegacyCloudLocalStorage();

      // Authoritative revocation & PC Admin-only check
      if (State.user && State.user.email) {
        const syncedAcc = findAccountByEmail(State.user.email);
        if (!syncedAcc || String(syncedAcc.role || State.user.role || "").toLowerCase() !== "admin") {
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
    const safeCfg = (cfg && typeof cfg === "object") ? cfg : {};
    const restorePipeKeys = (obj) => {
      if (!obj || typeof obj !== "object") return {};
      const out = {};
      Object.keys(obj).forEach((k) => {
        const norm = String(k).replace(/^(AG-\d+)[_|](CH-\d+)(?:[_|](\d+(?:[_.]\d+)?))?$/i, (all, a, c, numRaw) => {
          if (numRaw !== undefined) {
            const n = parseFloat(String(numRaw).replace("_", "."));
            if (!isNaN(n)) return `${a.toUpperCase()}|${c.toUpperCase()}|${n.toFixed(4)}`;
          }
          return `${a.toUpperCase()}|${c.toUpperCase()}`;
        });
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

    clearLegacyCloudLocalStorage();

    State.tolerances = (safeCfg.tolerances && typeof safeCfg.tolerances === "object")
      ? restorePipeKeys(safeCfg.tolerances)
      : {};
    State.componentSetup = (safeCfg.component_setup && typeof safeCfg.component_setup === "object")
      ? restorePipeKeys(safeCfg.component_setup)
      : {};

    if (safeCfg.idle && typeof safeCfg.idle === "object") {
      const idl = Object.assign(getDefaultIdleConfig(), safeCfg.idle);
      idl.stations = restorePipeKeys(idl.stations || {});
      idl.operationalGrace = restorePipeKeys(idl.operationalGrace || {});
      State.idle = idl;
    } else {
      State.idle = getDefaultIdleConfig();
    }

    State.stationStatus = (safeCfg.station_status && typeof safeCfg.station_status === "object")
      ? restorePipeKeys(safeCfg.station_status)
      : {};

    const prevShiftSig = JSON.stringify(State.shift || {});
    if (safeCfg.shift && typeof safeCfg.shift === "object") {
      const nextShift = Object.assign(getDefaultShiftConfig(), safeCfg.shift);
      if (Array.isArray(safeCfg.shift.breaks)) {
        nextShift.breaks = safeCfg.shift.breaks.filter(Boolean);
      } else if (safeCfg.shift.breaks && typeof safeCfg.shift.breaks === "object") {
        nextShift.breaks = Object.values(safeCfg.shift.breaks).filter(Boolean);
      } else {
        nextShift.breaks = [];
      }
      State.shift = nextShift;
    } else {
      State.shift = getDefaultShiftConfig();
    }
    if (JSON.stringify(State.shift || {}) !== prevShiftSig) {
      State.pendingShift = null;
    }

    State.operators = (safeCfg.operators && typeof safeCfg.operators === "object") ? normalizeMasterDict(safeCfg.operators, "id") : {};
    State.machines = (safeCfg.machines && typeof safeCfg.machines === "object") ? normalizeMasterDict(safeCfg.machines, "code") : {};
    State.items = (safeCfg.items && typeof safeCfg.items === "object") ? normalizeMasterDict(safeCfg.items, "code") : {};
    State.processes = (safeCfg.processes && typeof safeCfg.processes === "object") ? normalizeMasterDict(safeCfg.processes, "id") : {};
    State.customers = (safeCfg.customers && typeof safeCfg.customers === "object") ? normalizeMasterDict(safeCfg.customers, "code") : {};
    State.airgauges = (safeCfg.airgauges && typeof safeCfg.airgauges === "object") ? normalizeMasterDict(safeCfg.airgauges, "id") : {};

    if (safeCfg.plant_calendar && typeof safeCfg.plant_calendar === "object") {
      const nextCal = Object.assign(getDefaultCalendarConfig(), safeCfg.plant_calendar);
      if (Array.isArray(safeCfg.plant_calendar.holidays)) {
        nextCal.holidays = safeCfg.plant_calendar.holidays.filter(Boolean);
      } else if (safeCfg.plant_calendar.holidays && typeof safeCfg.plant_calendar.holidays === "object") {
        nextCal.holidays = Object.values(safeCfg.plant_calendar.holidays).filter(Boolean);
      } else {
        nextCal.holidays = [];
      }
      State.calendar = nextCal;
    } else {
      State.calendar = getDefaultCalendarConfig();
    }

    const rawRc = safeCfg.run_charts;
    const rcList = Array.isArray(rawRc)
      ? rawRc.filter(Boolean)
      : (rawRc && typeof rawRc === "object" ? Object.values(rawRc).filter(Boolean) : []);
    if (rcList.length > 0) {
      const prevPanels = Array.isArray(State.runChartPanels) ? State.runChartPanels : [];
      State.runChartPanels = rcList.map((p, idx) => {
        const prev = prevPanels[idx];
        const keepUi = prev && prev.ag === (p.ag || "") && prev.ch === (p.ch || "");
        return {
          ag: p.ag || "",
          ch: p.ch || "",
          start: keepUi ? prev.start : 0,
          autoFollow: keepUi ? prev.autoFollow : true
        };
      });
    } else {
      State.runChartPanels = [];
    }

    if (safeCfg.station_activity && typeof safeCfg.station_activity === "object") {
      const cloudAct = restorePipeKeys(safeCfg.station_activity);
      const mergedAct = Object.assign({}, State.stationActivityMap || {});
      Object.keys(cloudAct).forEach((k) => {
        const ts = Number(cloudAct[k] || 0);
        if (ts > (mergedAct[k] || 0)) mergedAct[k] = ts;
      });
      State.stationActivityMap = mergedAct;
    } else if (Object.keys(safeCfg).length === 0) {
      State.stationActivityMap = {};
      State.recordLiveArrivalMs = {};
    }

    if (safeCfg.idle_logs && typeof safeCfg.idle_logs === "object") {
      const nextLogs = {};
      Object.keys(safeCfg.idle_logs).forEach((dIso) => {
        if (/^\d{4}-\d{2}-\d{2}$/.test(dIso) && safeCfg.idle_logs[dIso] && typeof safeCfg.idle_logs[dIso] === "object") {
          nextLogs[dIso] = safeCfg.idle_logs[dIso];
        }
      });
      State.idleLogs = nextLogs;
    } else if (Object.keys(safeCfg).length === 0) {
      State.idleLogs = {};
    }

    reclassifyAllMeasurements();
    refreshAllVisibleViews();
  };

  let _lastCloudActSyncMs = 0;
  let _cloudActSyncTimer = null;
  function syncStationActivityToCloud(force) {
    if (!window.CHERRY_PC_CLOUD || !window.CHERRY_PC_CLOUD.isFirebase || !window.CHERRY_PC_CLOUD.config.writeStationActivity) return;
    const now = Date.now();
    const doWrite = () => {
      _lastCloudActivityFlush();
    };
    const _lastCloudActivityFlush = () => {
      _lastCloudActSyncMs = Date.now();
      _cloudActSyncTimer = null;
      window.CHERRY_PC_CLOUD.config.writeStationActivity(State.stationActivityMap || {});
    };
    if (force || (now - _lastCloudActSyncMs >= 2000)) {
      if (_cloudActSyncTimer) { clearTimeout(_cloudActSyncTimer); _cloudActSyncTimer = null; }
      doWrite();
    } else if (!_cloudActSyncTimer) {
      _cloudActSyncTimer = setTimeout(doWrite, 2000 - (now - _lastCloudActSyncMs));
    }
  }

  window.onCloudLatestReadingLive = function (payload, arrivedAt) {
    if (!payload || typeof payload !== "object") return;
    const ag = Core.formatAgId(payload.airgauge_id || payload.ag_id || payload.gauge_id || 1);
    const ch = Core.formatChId(payload.channel_no || payload.ch_no || payload.channel || 1);
    const key = `${ag}|${ch}`;
    const ts = arrivedAt || Date.now();
    if (!State.stationActivityMap) State.stationActivityMap = {};
    State.stationActivityMap[key] = Math.max(State.stationActivityMap[key] || 0, ts);
    syncStationActivityToCloud(false);
    rebuildAlerts();
    refreshAllVisibleViews();
  };

  window.onCloudMeasurementsSnapshot = function (rawMap, liveInfo) {
    const list = [];
    const byRec = (liveInfo && liveInfo.byRecordId) || {};
    const nowMs = Date.now();
    let hadLiveArrival = false;

    if (!rawMap || typeof rawMap !== "object" || Object.keys(rawMap).length === 0) {
      State.stationActivityMap = {};
      State.recordLiveArrivalMs = {};
    } else {
      if (!State.stationActivityMap) State.stationActivityMap = {};
      if (!State.recordLiveArrivalMs) State.recordLiveArrivalMs = {};
      Object.keys(rawMap).forEach((recId) => {
        const r = rawMap[recId];
        if (!r || typeof r !== "object") return;
        const ag = Core.formatAgId(r.airgauge_id || r.ag_id || r.gauge_id || 1);
        const ch = Core.formatChId(r.channel_no || r.ch_no || r.channel || 1);
        const stKey = `${ag}|${ch}`;
        const reading = r.reading_val !== undefined ? Number(r.reading_val).toFixed(4) : (r.reading_str || r.reading || "0.0000");
        const drawing = r.drawing_val !== undefined ? Number(r.drawing_val).toFixed(4) : (r.drawing_str || r.drawing || "25.0000");
        const rawSt = String(r.status || "ACCEPTED").toUpperCase();
        const status = classifyReading(reading, ag, ch, rawSt, drawing);
        const date = r.date || Core.formatIsoToDmy(Core.getTodayIso(r.timestamp));
        const time = r.time || "00:00:00";
        const parsedMs = Core.parseRecordMs(date, time, r.timestamp);

        const src = String(r.source || "").toUpperCase();
        const isUsbImport = (src === "USB_PC" || src === "USB_TXT");
        const rawCloudTs = (!isUsbImport && r.timestamp !== undefined && r.timestamp !== null) ? Number(r.timestamp) : 0;
        const cloudTs = (rawCloudTs > 1577836800000 && rawCloudTs <= nowMs + 60000) ? rawCloudTs : 0;
        const liveTs = byRec[recId] || State.recordLiveArrivalMs[recId] || 0;
        if (byRec[recId]) {
          State.recordLiveArrivalMs[recId] = byRec[recId];
          State.stationActivityMap[stKey] = Math.max(State.stationActivityMap[stKey] || 0, byRec[recId]);
          hadLiveArrival = true;
        }
        const ts = Math.max(parsedMs, cloudTs, liveTs);

        const rawMachine = r.machine_id || r.cnc_id || "";
        const rawItem = r.item_name || "";
        const rawCustomer = r.customer_name || "";
        const rawProcess = r.process_name || "";
        const compCfg = getComponentSetupFor(ag, ch, drawing) || {};
        list.push({
          id: recId,
          agId: ag,
          chId: ch,
          reading,
          drawing,
          offset: r.offset_val !== undefined ? String(r.offset_val) : "0",
          rawStatus: rawSt,
          status,
          rawMachine,
          rawItem,
          rawCustomer,
          rawProcess,
          machine_id: rawMachine || compCfg.machine_id || "--",
          component_id: r.component_id || r.comp_id || "PART",
          item: rawItem || compCfg.item_name || "",
          customer: rawCustomer || compCfg.customer_name || "",
          process: rawProcess || compCfg.process_name || "",
          user_id: r.user_id || r.operator || "--",
          date,
          dateIso: Core.parseDateStrToIso(date),
          time,
          ts,
          source: r.source || "CLOUD"
        });
      });
    }

    if (hadLiveArrival) {
      syncStationActivityToCloud(false);
    }

    list.sort((a, b) => b.ts - a.ts);
    State.measurements = list;
    rebuildFleetFromMeasurements();
    rebuildAlerts();
    refreshAllVisibleViews();
  };

  function reclassifyAllMeasurements() {
    State.measurements.forEach((m) => {
      const compCfg = getComponentSetupFor(m.agId, m.chId, m.drawing) || {};
      m.machine_id = m.rawMachine || compCfg.machine_id || m.machine_id || "--";
      m.item = m.rawItem || compCfg.item_name || m.item || "";
      m.customer = m.rawCustomer || compCfg.customer_name || m.customer || "";
      m.process = m.rawProcess || compCfg.process_name || m.process || "";
      m.status = classifyReading(m.reading, m.agId, m.chId, m.rawStatus || m.status, m.drawing);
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
        const stKey = `${ag}|${ch}`;
        const opSt = getStationOpStatus(ag, ch);
        const lim = getStationIdleLimit(ag, ch);
        const graceMs = getStationGraceMs(ag, ch);
        const lastActivityTs = Math.max(chData ? (chData.ts || 0) : 0, (State.stationActivityMap && State.stationActivityMap[stKey]) || 0);
        const evalSt = Core.evaluateStationIdle(lastActivityTs || null, nowMs, lim.idleMinutes, State.shift, !opSt.operational, State.calendar, graceMs);

        if (!opSt.operational) nonOpCount++;
        else if (evalSt.isClosed || evalSt.offShift || evalSt.onBreak) { /* Muted during Holiday, Off-Shift, or Break */ }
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
      if (r.evalSt.isIdle && !r.evalSt.nonOp && !r.evalSt.isClosed && !r.evalSt.offShift && !r.evalSt.onBreak) {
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
      const orgName = (State.auth.organization && (State.auth.organization.companyName || State.auth.organization.name)) || "Cherry Precision Products";
      $("homeOrgSubtitle").textContent = `Organization: ${orgName}`;
    }
    // PC Cloud Workstation is strictly Admin-only (Settings & General Settings always available)
    const navSet = $("navSettingsBtn");
    const navGen = $("navGeneralSettingsBtn");
    if (navSet) navSet.style.display = (role === "ADMIN") ? "" : "none";
    if (navGen) navGen.style.display = (role === "ADMIN") ? "" : "none";
  }

  function setupAuthEvents() {
    const tabIn = $("authTabSignIn");
    const tabReg = $("authTabRegister");
    const formIn = $("authSignInForm");
    const formReg = $("authRegisterForm");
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
      if (State.auth.organization && (State.auth.organization.companyName || State.auth.organization.name) && !$("authRegOrg").value) {
        $("authRegOrg").value = State.auth.organization.companyName || State.auth.organization.name;
      }
    });

    if (regKeyGrp) regKeyGrp.style.display = "";

    const EYE_OPEN_SVG = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>`;
    const EYE_OFF_SVG = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>`;
    document.querySelectorAll(".pw-eye-btn[data-eye-target]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const inp = $(btn.getAttribute("data-eye-target"));
        if (!inp) return;
        const show = inp.type === "password";
        inp.type = show ? "text" : "password";
        btn.innerHTML = show ? EYE_OFF_SVG : EYE_OPEN_SVG;
        btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
      });
    });

    $("authForgotBtn").addEventListener("click", () => {
      showToast("Contact your Plant Admin or re-verify with Admin Passkey (cherry@admin) in New Setup.", "ok");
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

      const accRole = String(acc.role || "admin").toLowerCase();
      if (accRole !== "admin") {
        setAuthError("PC Cloud Workstation is for Admin accounts only. Please use Cherry Mobile Cloud for User access.");
        return;
      }

      State.user = {
        email: normalizeAuthEmail(acc.email || email),
        fullName: acc.fullName || acc.name || email,
        role: "admin",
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
      const role = "admin";
      const fullName = $("authRegName").value.trim();
      const mobile = normalizeMobileNumber($("authRegMobile").value);
      const email = normalizeAuthEmail($("authRegEmail").value);
      const pass = $("authRegPass").value;
      const confirmPass = $("authRegConfirmPass") ? $("authRegConfirmPass").value : "";
      const adminKey = $("authRegAdminKey").value;

      if (!org || !fullName || !email || !pass || !confirmPass) {
        setAuthError("Please fill all required fields.");
        return;
      }
      const hasUpper = /[A-Z]/.test(pass);
      const hasLower = /[a-z]/.test(pass);
      const hasDigit = /[0-9]/.test(pass);
      const hasSpecial = /[^A-Za-z0-9]/.test(pass);
      if (pass.length < 4 || !hasUpper || !hasLower || !hasDigit || !hasSpecial) {
        setAuthError("Password must be at least 4 characters and include 1 uppercase, 1 lowercase, 1 number, and 1 special character.");
        return;
      }
      if (pass !== confirmPass) {
        setAuthError("Password and Confirm Password do not match.");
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

      if (adminKey !== ADMIN_PASSKEY) {
        setAuthError("Invalid Admin Passkey. Only authorized Admins can register on PC Cloud.");
        return;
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
        State.auth.organization = { name: org, companyName: org, createdAt: nowMs };
      }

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
    viewHome: ["Home Dashboard", "CHERRY PRECISION · PC CLOUD ADMIN WORKSTATION"],
    viewSettings: ["Settings · Component & Masters", "COMPONENT SETUP · MACHINE · ITEM · OPERATOR · CUSTOMER MASTERS"],
    viewGeneralSettings: ["General Settings", "IDLE TIME · SHIFT & BREAKS · CALENDAR · INACTIVE LOG · USER ACCESS"],
    viewRunChart: ["Live Run Chart Wall", "MULTI-GAUGE REAL-TIME SPC STREAMING CHARTS"],
    viewLiveData: ["Live Data Monitor", "REAL-TIME STATION CARDS & MEASUREMENT STREAM"],
    viewUsbData: ["USB Data Import", "PARSE CHERRY .TXT / .CSV FILES & SYNC TO CLOUD"],
    viewReports: ["Production Reports", "SHORTLIST DATA · INLINE SPC ANALYSIS · DETAILED MATH · CSV & PDF"],
    viewAnalysis: ["Production Reports", "SHORTLIST DATA · INLINE SPC ANALYSIS · DETAILED MATH · CSV & PDF"],
    viewAboutUs: ["About Cherry Precision Products", "COIMBATORE, TAMIL NADU · ESTABLISHED 2009"],
    viewLogout: ["Logout", "SESSION MANAGEMENT"]
  };

  function syncSettingsNavHighlight(catKey) {
    const activeNav = (catKey === "catGeneral") ? "viewGeneralSettings" : "viewSettings";
    document.querySelectorAll(".sidebar .nav-btn[data-nav]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-nav") === activeNav);
    });
    const meta = VIEW_TITLES[activeNav] || VIEW_TITLES.viewSettings;
    if ($("headerPageTitle")) $("headerPageTitle").textContent = meta[0];
    if ($("headerPageSub")) $("headerPageSub").textContent = meta[1];
  }

  function navigateTo(viewId, settingsSubTab) {
    if (viewId === "viewAnalysis") {
      State.reportSpcOpen = true;
      viewId = "viewReports";
    }
    const isSettingsRoute = (viewId === "viewSettings" || viewId === "viewGeneralSettings");
    if (isSettingsRoute && State.user && String(State.user.role).toLowerCase() !== "admin") {
      showToast("Admin access required for Settings.", "err");
      return;
    }
    const navKey = viewId;
    const domViewId = (viewId === "viewGeneralSettings") ? "viewSettings" : viewId;
    State.currentView = domViewId;
    document.querySelectorAll(".page-view").forEach((el) => {
      el.classList.toggle("active", el.id === domViewId);
    });
    document.querySelectorAll(".sidebar .nav-btn[data-nav]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-nav") === navKey);
    });
    const meta = VIEW_TITLES[navKey] || ["Cherry SPC", "PC CLOUD"];
    if ($("headerPageTitle")) $("headerPageTitle").textContent = meta[0];
    if ($("headerPageSub")) $("headerPageSub").textContent = meta[1];

    if (viewId === "viewGeneralSettings") {
      if (settingsSubTab) {
        switchSettingsTab(settingsSubTab);
      } else {
        switchSettingsCategory("catGeneral");
      }
    } else if (viewId === "viewSettings") {
      if (settingsSubTab) {
        switchSettingsTab(settingsSubTab);
      } else {
        switchSettingsCategory("catComponent");
      }
    }
    refreshAllVisibleViews();
  }
  window.pcNavigateTo = navigateTo;

  const SETTINGS_CATEGORIES = {
    catComponent: ["tabItemMaster", "tabCustomerMaster", "tabMachineMaster", "tabOperatorMaster", "tabComponentSetup"],
    catGeneral: ["tabIdleTime", "tabIdleLog", "tabShiftTime", "tabPlantCalendar", "tabUserAccess"]
  };
  State.activeSettingsCategory = "catComponent";

  function switchSettingsCategory(catKey) {
    State.activeSettingsCategory = catKey;
    const subComp = $("subbarComponent");
    const subGen = $("subbarGeneral");
    if (subComp) subComp.style.display = (catKey === "catComponent") ? "flex" : "none";
    if (subGen) subGen.style.display = (catKey === "catGeneral") ? "flex" : "none";

    if (State.currentView === "viewSettings") {
      syncSettingsNavHighlight(catKey);
    }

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
      const subComp = $("subbarComponent");
      const subGen = $("subbarGeneral");
      if (subComp) subComp.style.display = (catKey === "catComponent") ? "flex" : "none";
      if (subGen) subGen.style.display = (catKey === "catGeneral") ? "flex" : "none";
    }
    if (State.currentView === "viewSettings") {
      syncSettingsNavHighlight(catKey);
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
    $("homeKpiFleetMeta").textContent = shiftBuckets.mode === "rolling_3_shifts"
      ? `${results.length} channel(s) · Rolling 3 shifts`
      : `${results.length} channel(s) · Full date (${todayDmy})`;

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
      const brk = Core.getActiveBreakAt(Date.now(), State.shift);
      if (brk.onBreak && brk.breakItem) {
        if (shBadge) {
          shBadge.className = "badge badge-rework";
          shBadge.style.background = "";
          shBadge.style.color = "";
          shBadge.textContent = "⏸️ ON BREAK";
        }
        $("homeShiftName").textContent = brk.breakItem.name || "Scheduled Break";
        $("homeShiftWindow").textContent = `${brk.breakItem.start} – ${brk.breakItem.end} · Idle Muted`;
      } else if (sh.active && sh.shift) {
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
      const offStr = formatOffsetDisplay(latest.offset !== undefined ? latest.offset : latest.offset_val);
      const offNum = parseInt(offStr, 10);
      const offEl = $("homeHeroOffset");
      if (offEl) {
        offEl.textContent = offStr;
        offEl.style.color = offNum > 0 ? "#D97706" : (offNum < 0 ? "#2563EB" : "#059669");
      }
      $("homeHeroMachine").textContent = resolveMachineName(latest.machine_id);
      $("homeHeroOperator").textContent = resolveOperatorName(latest.user_id);
      $("homeHeroItem").textContent = latest.item || "--";
      $("homeHeroTime").textContent = `${latest.shiftName} · ${latest.date} · ${latest.time}`;
      const stEl = $("homeHeroStatus");
      stEl.textContent = latest.status;
      const heroCls = latest.status === "REJECTED" ? "st-rejected" : (latest.status === "REWORK" ? "st-rework" : "st-accepted");
      stEl.className = "badge " + (latest.status === "REJECTED" ? "badge-reject" : (latest.status === "REWORK" ? "badge-rework" : "badge-accept"));
      const heroCard = $("homeHeroCard");
      if (heroCard) heroCard.className = `hero-reading-card ${heroCls}`;
    } else {
      $("homeHeroAg").textContent = "--";
      $("homeHeroCh").textContent = "--";
      $("homeHeroReading").textContent = "--.----";
      $("homeHeroDrawing").textContent = "--.---- mm";
      const offEl = $("homeHeroOffset");
      if (offEl) {
        offEl.textContent = "+00";
        offEl.style.color = "";
      }
      $("homeHeroMachine").textContent = "--";
      $("homeHeroOperator").textContent = "--";
      $("homeHeroItem").textContent = "--";
      $("homeHeroTime").textContent = `No data received today (${todayDmy})`;
      const stEl = $("homeHeroStatus");
      stEl.textContent = "NO DATA";
      stEl.className = "badge badge-nonop";
      const heroCard = $("homeHeroCard");
      if (heroCard) heroCard.className = "hero-reading-card";
    }

    // Today's Shift-Wise Production Table (1 / 2 / 3 shifts based on shift preset)
    const validKeys = ["ALL"].concat(shiftBuckets.shifts.map((s) => s.key));
    if (!validKeys.includes(State.homeShiftFilter)) {
      State.homeShiftFilter = "ALL";
    }

    const subEl = $("homeShiftTableSub");
    if (subEl) {
      if (shiftBuckets.mode === "rolling_3_shifts") {
        const names = shiftBuckets.shifts.map((s) => s.pillLabel).join(" · ");
        subEl.textContent = `${names} · ${total} reading${total === 1 ? "" : "s"}`;
      } else {
        subEl.textContent = `Full Date (${todayDmy}) · ${total} reading${total === 1 ? "" : "s"}`;
      }
    }

    const tabsEl = $("homeShiftTabs");
    if (tabsEl) {
      const pills = [];
      if (shiftBuckets.isGeneral) {
        const gs = shiftBuckets.shifts[0];
        const gsWin = gs ? `${gs.start}–${gs.end}` : "Full Date";
        pills.push(`<button type="button" class="home-shift-pill active" data-hshift="ALL">Full Date (${Core.escapeHtml(todayDmy)}) · GS (${Core.escapeHtml(gsWin)})</button>`);
      } else {
        const allLabel = shiftBuckets.mode === "rolling_3_shifts" ? "All 3 Shifts" : `Full Date (${todayDmy})`;
        pills.push(`<button type="button" class="home-shift-pill ${State.homeShiftFilter === "ALL" ? "active" : ""}" data-hshift="ALL">${Core.escapeHtml(allLabel)}</button>`);
        shiftBuckets.shifts.forEach((s) => {
          const isAct = State.homeShiftFilter === s.key;
          pills.push(`<button type="button" class="home-shift-pill ${isAct ? "active" : ""}" data-hshift="${s.key}">${Core.escapeHtml(s.pillLabel || `${s.name} (${s.start}–${s.end})`)}</button>`);
        });
      }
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
      let activeShiftLabel = shiftBuckets.mode === "rolling_3_shifts"
        ? "the last 3 shifts"
        : `date ${todayDmy}`;
      if (State.homeShiftFilter !== "ALL") {
        const found = shiftBuckets.shifts.find((s) => s.key === State.homeShiftFilter);
        if (found) {
          displayRows = found.rows;
          activeShiftLabel = found.pillLabel || `${found.name} (${found.start} – ${found.end})`;
        }
      }

      if (displayRows.length === 0) {
        tbody.innerHTML = `<tr><td colspan="12">
          <div class="home-empty-state">
            <div class="home-empty-state-title">No data received</div>
            <div style="font-size:12px;">No measurements logged for ${Core.escapeHtml(activeShiftLabel)}.</div>
          </div>
        </td></tr>`;
      } else {
        tbody.innerHTML = displayRows.map((m, idx) => {
          const offStr = formatOffsetDisplay(m.offset !== undefined ? m.offset : m.offset_val);
          const stCls = m.status === "REJECTED" ? "badge-reject" : (m.status === "REWORK" ? "badge-rework" : "badge-accept");
          const rowCls = m.status === "REJECTED" ? "live-row-reject" : (m.status === "REWORK" ? "live-row-rework" : "live-row-accept");
          const shiftTag = m.shiftCode || (shiftBuckets.isGeneral ? "GS" : `S${(m.shiftIdx !== undefined ? m.shiftIdx : 0) + 1}`);
          const timeDisplay = m.isPrevDay && m.date ? `${m.date.slice(0, 5)} · ${m.time}` : m.time;
          return `<tr class="${rowCls}">
            <td class="mono" style="text-align:center; font-weight:700;">${idx + 1}</td>
            <td><span class="badge badge-nonop" title="${Core.escapeHtml((m.isPrevDay ? "Yesterday · " : "") + (m.shiftName || shiftTag))}" style="background:#F1F5F9; color:var(--text-700); border-color:var(--border-light); min-width:34px; justify-content:center; font-weight:800;">${Core.escapeHtml(shiftTag)}</span></td>
            <td class="mono" title="${Core.escapeHtml(m.date || "")}">${Core.escapeHtml(timeDisplay)}</td>
            <td><span class="badge badge-ag">${m.agId}</span></td>
            <td><span class="badge badge-ch">${m.chId}</span></td>
            <td class="mono" style="font-weight:800;">${m.reading}</td>
            <td class="mono">${m.drawing}</td>
            <td class="mono" style="font-weight:700;">${Core.escapeHtml(offStr)}</td>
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

    const todayIso = Core.getTodayIso();
    const todayDmy = Core.formatIsoToDmy(todayIso);
    const shiftBuckets = Core.getTodayShiftBuckets(State.measurements, State.shift, todayIso);
    const baseRows = shiftBuckets.allRows;
    const scopeLabel = shiftBuckets.mode === "rolling_3_shifts"
      ? `Rolling 3 shifts (${shiftBuckets.shifts.map((s) => s.code).join(" · ")})`
      : `Full date (${todayDmy})`;

    const filtered = baseRows.filter((m) => {
      if (fAg !== "ALL" && m.agId !== fAg) return false;
      if (fSt !== "ALL" && m.status !== fSt) return false;
      if (q) {
        const hay = `${m.agId} ${m.chId} ${m.reading} ${resolveMachineName(m.machine_id)} ${resolveOperatorName(m.user_id)} ${m.item} ${m.component_id}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    State.liveFilteredRows = filtered;

    if ($("liveFeedMeta")) $("liveFeedMeta").textContent = `Showing ${filtered.length} of ${baseRows.length} readings · ${scopeLabel}`;
    const tbody = $("liveTableBody");
    if (tbody) {
      if (filtered.length === 0) {
        tbody.innerHTML = `<tr><td colspan="13" style="text-align:center; padding:24px; color:var(--text-400);">No measurements match the current ${Core.escapeHtml(scopeLabel.toLowerCase())} filter.</td></tr>`;
      } else {
        tbody.innerHTML = filtered.map((m, idx) => {
          const offStr = formatOffsetDisplay(m.offset !== undefined ? m.offset : m.offset_val);
          const stCls = m.status === "REJECTED" ? "badge-reject" : (m.status === "REWORK" ? "badge-rework" : "badge-accept");
          const rowCls = m.status === "REJECTED" ? "live-row-reject" : (m.status === "REWORK" ? "live-row-rework" : "live-row-accept");
          const shInfo = m.shiftCode ? { code: m.shiftCode, name: m.shiftName, window: m.shiftWindow } : Core.resolveShiftForTime(m.time, State.shift);
          const shTitle = (m.isPrevDay ? "Yesterday · " : "") + shInfo.name + (shInfo.window ? ` (${shInfo.window})` : "");
          return `<tr class="${rowCls}">
            <td class="mono" style="text-align:center; font-weight:700;">${idx + 1}</td>
            <td class="mono" style="text-align:center;">${Core.escapeHtml(m.date)}</td>
            <td class="mono" style="text-align:center;"><div style="display:inline-flex; align-items:center; justify-content:center; gap:5px;"><span>${Core.escapeHtml(m.time)}</span><span class="badge badge-nonop" title="${Core.escapeHtml(shTitle)}" style="background:#F1F5F9; color:var(--text-700); border-color:var(--border-light); padding:1px 6px; font-size:10px; font-weight:800;">${Core.escapeHtml(shInfo.code)}</span></div></td>
            <td style="text-align:center;"><span class="badge badge-ag">${m.agId}</span></td>
            <td style="text-align:center;"><span class="badge badge-ch">${m.chId}</span></td>
            <td class="mono" style="font-weight:800; text-align:right;">${m.reading}</td>
            <td class="mono" style="text-align:right;">${m.drawing}</td>
            <td class="mono" style="font-weight:700; text-align:right;">${Core.escapeHtml(offStr)}</td>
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
      $("liveFooterSummary").textContent = `Showing ${filtered.length} of ${baseRows.length} readings · ${scopeLabel}`;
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

  function wiFirstDrawing(slice) {
    if (!Array.isArray(slice) || slice.length === 0) return undefined;
    const last = slice[slice.length - 1];
    return last ? last.drawing : undefined;
  }

  function persistRunChartPanels() {
    const clean = (State.runChartPanels || []).map((p) => ({ ag: p.ag || "", ch: p.ch || "" }));
    if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase && window.CHERRY_PC_CLOUD.config.writeRunCharts) {
      window.CHERRY_PC_CLOUD.config.writeRunCharts(clean);
    }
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
    if (wall.querySelector(".custom-select-wrap.is-open")) {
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
      const latest = fullHist.length > 0 ? fullHist[fullHist.length - 1] : null;
      const refDrawing = latest ? latest.drawing : (wiFirstDrawing(winInfo.slice));
      const tol = (selAg && selCh) ? getToleranceFor(selAg, selCh, refDrawing) : null;
      const svg = Core.renderRunChartSvg(winInfo.slice, tol, 640, 245, { showValues: true });
      const allVals = fullHist.map((p) => p.val);
      const meanStr = allVals.length ? (allVals.reduce((a, b) => a + b, 0) / allVals.length).toFixed(4) : "--";
      const valColor = latest ? formatStatusColor(latest.status) : "var(--text-500)";
      const rangeText = winInfo.total > 0 ? `Pts ${winInfo.start + 1}–${winInfo.end} / ${winInfo.total}` : "0 pts";
      const sliderPct = winInfo.maxStart > 0 ? ((winInfo.start / winInfo.maxStart) * 100).toFixed(1) : "0";

      return `<div class="runchart-panel" data-panel-idx="${idx}">
        <div class="runchart-panel-head">
          <div class="rc-head-selects" style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
            <span style="font-size:11.5px; font-weight:800; color:var(--text-500);">#${idx + 1}</span>
            <select id="rcAgSel_${idx}" class="form-select rc-ag-sel" data-rc-idx="${idx}" style="width:105px; height:32px;">
              ${ags.length ? ags.map((a) => `<option value="${a}" ${a === selAg ? "selected" : ""}>${a}</option>`).join("") : `<option value="">No AG</option>`}
            </select>
            <select id="rcChSel_${idx}" class="form-select rc-ch-sel" data-rc-idx="${idx}" style="width:96px; height:32px;">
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

    function updatePanelDisplayInPlace(idx, floatVal) {
      const p = State.runChartPanels[idx];
      if (!p) return;
      const panelEl = wall.querySelector(`.runchart-panel[data-panel-idx="${idx}"]`);
      if (!panelEl) return;

      const chObj = (p.ag && p.ch && State.fleet[p.ag] && State.fleet[p.ag].channels) ? State.fleet[p.ag].channels[p.ch] : null;
      const fullHist = (chObj && Array.isArray(chObj.history)) ? chObj.history : [];
      const wi = getPanelVisibleSlice(fullHist, p, WIN_SIZE);
      const latest = fullHist.length > 0 ? fullHist[fullHist.length - 1] : null;
      const refDrawing = wiFirstDrawing(wi.slice) || (latest ? latest.drawing : undefined);
      const tol = (p.ag && p.ch) ? getToleranceFor(p.ag, p.ch, refDrawing) : null;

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
        persistRunChartPanels();
        renderRunChartView();
      });
    });
    wall.querySelectorAll(".rc-ch-sel").forEach((sel) => {
      sel.addEventListener("change", () => {
        const i = parseInt(sel.getAttribute("data-rc-idx"), 10);
        State.runChartPanels[i].ch = sel.value;
        State.runChartPanels[i].autoFollow = true;
        persistRunChartPanels();
        renderRunChartView();
      });
    });
    wall.querySelectorAll(".rc-ag-sel, .rc-ch-sel").forEach((sel) => syncCustomSelect(sel));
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
        persistRunChartPanels();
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
      syncCustomSelect(agSel);
    }
    if (chSel) {
      chSel.innerHTML = chs.length ? chs.map((c) => `<option value="${c}" ${c === fs.ch ? "selected" : ""}>${c}</option>`).join("") : `<option value="">No CH</option>`;
      chSel.value = fs.ch;
      syncCustomSelect(chSel);
    }
    if ($("rcFsAgBadge")) $("rcFsAgBadge").textContent = fs.ag || "--";
    if ($("rcFsChBadge")) $("rcFsChBadge").textContent = fs.ch || "--";

    const chObj = (fs.ag && fs.ch && State.fleet[fs.ag] && State.fleet[fs.ag].channels) ? State.fleet[fs.ag].channels[fs.ch] : null;
    const fullHist = (chObj && Array.isArray(chObj.history)) ? chObj.history : [];
    const wi = getPanelVisibleSlice(fullHist, fs, fs.winSize || 15);
    const latest = fullHist.length > 0 ? fullHist[fullHist.length - 1] : null;
    const refDrawing = (wi.slice && wi.slice.length > 0 ? wi.slice[wi.slice.length - 1].drawing : undefined) || (latest ? latest.drawing : undefined);
    const tol = (fs.ag && fs.ch) ? getToleranceFor(fs.ag, fs.ch, refDrawing) : null;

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
        const calcOff = (p) => formatOffsetDisplay(p.offset);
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
          const offStr = formatOffsetDisplay(p.offset);
          const stCls = p.status === "REJECTED" ? "badge-reject" : (p.status === "REWORK" ? "badge-rework" : "badge-accept");
          return `<tr style="${inWin ? "background:#FFF8F9;" : ""}">
            <td class="mono" style="font-weight:800;">#${p.idx}</td>
            <td class="mono">${Core.escapeHtml(p.date || "--")}</td>
            <td class="mono">${Core.escapeHtml(p.time || "--")}</td>
            <td class="mono" style="font-weight:800; color:${formatStatusColor(p.status)};">${p.val.toFixed(4)}</td>
            <td class="mono">${Core.escapeHtml(p.drawing || "--")}</td>
            <td class="mono" style="font-weight:700;">${Core.escapeHtml(offStr)}</td>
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
    const latest = fullHist.length > 0 ? fullHist[fullHist.length - 1] : null;
    const refDrawing = (wi.slice && wi.slice.length > 0 ? wi.slice[wi.slice.length - 1].drawing : undefined) || (latest ? latest.drawing : undefined);
    const tol = (fs.ag && fs.ch) ? getToleranceFor(fs.ag, fs.ch, refDrawing) : null;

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
      const calcOff = (p) => formatOffsetDisplay(p.offset);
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
        sortMasterKeys(dict, labelFn).map((k) => `<option value="${Core.escapeHtml(labelFn(dict[k], k))}">${Core.escapeHtml(labelFn(dict[k], k))}</option>`).join("");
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
      const custList = Array.from(custSet).sort(compareNatural);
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
      const opList = Array.from(opSet).sort(compareNatural);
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
      const machList = Array.from(machSet).sort(compareNatural);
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
      const itemList = Array.from(itemSet).sort(compareNatural);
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
      if (sortField === "offset" || sortField === "deviation") {
        const offA = parseFloat(a.offset) || 0;
        const offB = parseFloat(b.offset) || 0;
        return (offA - offB) * sortDir;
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

  function updateReportSpcToggleButtons() {
    const openLbl = $("repOpenSpcBtnLbl");
    const openText = State.reportSpcOpen ? "Hide SPC Analysis" : "SPC Analysis";
    if (openLbl) openLbl.textContent = openText;
    else if ($("repOpenSpcBtn")) $("repOpenSpcBtn").textContent = openText;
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
        : `${rows.length} shortlisted record(s) (${scopeAg} · ${scopeCh}) · Tick rows or click SPC Analysis to analyze all ${rows.length}`;
    }
    if ($("repClearSelBtn")) $("repClearSelBtn").style.display = selCount > 0 ? "" : "none";
    if ($("repDeleteBtnLbl")) {
      $("repDeleteBtnLbl").textContent = selCount > 0 ? `Delete Selected (${selCount})` : "Delete Selected";
    }
    if ($("repInlineSpcBtn")) {
      const targetN = selCount > 0 ? selCount : rows.length;
      const inlineText = State.reportSpcOpen
        ? `Refresh SPC Analysis (${targetN} pts)`
        : `Run SPC Analysis (${targetN} pts)`;
      const inlineLbl = $("repInlineSpcBtnLbl");
      if (inlineLbl) inlineLbl.textContent = inlineText;
      else $("repInlineSpcBtn").textContent = inlineText;
    }
    if ($("repSelectAllChk")) {
      const maxCheckable = rows.length;
      $("repSelectAllChk").checked = (maxCheckable > 0 && selCount >= maxCheckable);
      $("repSelectAllChk").indeterminate = (selCount > 0 && selCount < maxCheckable);
    }
  }

  function toggleReportSpc(open, scrollToSection) {
    State.reportSpcOpen = !!open;
    const pane = $("repSpcPane");
    if (pane) pane.classList.toggle("active", State.reportSpcOpen);
    updateReportSpcToggleButtons();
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
    ["repFilterAg", "repFilterCh", "repFilterStatus", "repFilterCustomer", "repFilterOperator", "repFilterMachine", "repFilterItem", "spcSubgroupSel"].forEach((id) => {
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
      tbody.innerHTML = rows.map((m, i) => {
        const offStr = formatOffsetDisplay(m.offset !== undefined ? m.offset : m.offset_val);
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
          <td class="mono" style="font-weight:700;">${Core.escapeHtml(offStr)}</td>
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
    updateReportSpcToggleButtons();
    if (State.reportSpcOpen) {
      runSpcAnalysis();
    }
  }

  function exportRowsToCsv(rows, filename) {
    if (!rows || rows.length === 0) { showToast("No rows to export.", "err"); return; }
    const header = ["Date", "Time", "Air Gauge", "Channel", "Reading (mm)", "Drawing (mm)", "Offset", "Status", "Machine", "Operator", "Item", "Customer", "Component ID"];
    const lines = [header.map((h) => `"${h}"`).join(",")];
    // Preserve exact 4-decimal strings, leading zeros, and +/- signs when opened in Excel
    const excelExact = (val) => {
      const s = String(val === undefined || val === null ? "" : val).trim();
      if (!s) return "";
      return `="${s.replace(/"/g, '""')}"`;
    };
    const fmtMm = (val) => {
      const n = parseFloat(val);
      return (!isNaN(n) && isFinite(n)) ? n.toFixed(4) : String(val || "");
    };
    rows.forEach((m) => {
      const offStr = formatOffsetDisplay(m.offset !== undefined ? m.offset : m.offset_val);
      const rdStr = fmtMm(m.reading);
      const drStr = fmtMm(m.drawing);
      const compStr = m.component_id || "";
      const vals = [
        m.date,
        m.time,
        m.agId,
        m.chId,
        excelExact(rdStr),
        excelExact(drStr),
        excelExact(offStr),
        m.status,
        resolveMachineName(m.machine_id),
        resolveOperatorName(m.user_id),
        m.item || "",
        m.customer || "",
        compStr ? excelExact(compStr) : ""
      ];
      lines.push(vals.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(","));
    });
    const blob = new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
    showToast(`Exported ${rows.length} rows to ${filename}`, "ok");
  }

  function getReportFilterMeta(rows) {
    const fFrom = ($("repFromDate") && $("repFromDate").value) ? Core.formatIsoToDmy($("repFromDate").value) : "Earliest";
    const fTo = ($("repToDate") && $("repToDate").value) ? Core.formatIsoToDmy($("repToDate").value) : "Latest";
    const tFrom = ($("repFromTimeVal") && $("repFromTimeVal").value) || "00:00:00";
    const tTo = ($("repToTimeVal") && $("repToTimeVal").value) || "23:59:59";
    const selAg = ($("repFilterAg") && $("repFilterAg").value) || "ALL";
    const selCh = ($("repFilterCh") && $("repFilterCh").value) || "ALL";
    const selStatus = ($("repFilterStatus") && $("repFilterStatus").value) || "ALL";
    const selCust = ($("repFilterCustomer") && $("repFilterCustomer").value) || "ALL";
    const selOp = ($("repFilterOperator") && $("repFilterOperator").value) || "ALL";
    const selMach = ($("repFilterMachine") && $("repFilterMachine").value) || "ALL";
    const selItem = ($("repFilterItem") && $("repFilterItem").value) || "ALL";

    const list = Array.isArray(rows) ? rows : [];
    const uniq = (arr) => Array.from(new Set(arr.filter((v) => v && v !== "--")));
    const machList = uniq(list.map((r) => resolveMachineName(r.machine_id)));
    const opList = uniq(list.map((r) => resolveOperatorName(r.user_id)));
    const itemList = uniq(list.map((r) => r.item));
    const custList = uniq(list.map((r) => r.customer));

    return {
      dateRange: `${fFrom} → ${fTo}`,
      timeRange: `${tFrom} → ${tTo}`,
      station: `${selAg === "ALL" ? "All Gauges" : selAg} · ${selCh === "ALL" ? "All Channels" : selCh}`,
      status: selStatus === "ALL" ? "All Statuses" : selStatus,
      customer: selCust !== "ALL" ? selCust : (custList.length === 1 ? custList[0] : (custList.length > 1 ? `Multiple (${custList.length})` : "All")),
      operator: selOp !== "ALL" ? selOp : (opList.length === 1 ? opList[0] : (opList.length > 1 ? `Multiple (${opList.length})` : "All")),
      machine: selMach !== "ALL" ? selMach : (machList.length === 1 ? machList[0] : (machList.length > 1 ? `Multiple (${machList.length})` : "All")),
      item: selItem !== "ALL" ? selItem : (itemList.length === 1 ? itemList[0] : (itemList.length > 1 ? `Multiple (${itemList.length})` : "All")),
      isSelection: !!(State.reportSelectedIds && State.reportSelectedIds.size > 0)
    };
  }

  function buildPdfSignOffHtml(footerLeft) {
    return `
      <div class="pc-pdf-sign-off">
        <div class="pc-pdf-sign-box">
          <div class="pc-pdf-sign-title">Inspected By (Operator)</div>
          <div class="pc-pdf-sign-line">Signature &amp; ID / Date</div>
        </div>
        <div class="pc-pdf-sign-box">
          <div class="pc-pdf-sign-title">Verified By (QA Metrologist)</div>
          <div class="pc-pdf-sign-line">Signature &amp; Quality Stamp</div>
        </div>
        <div class="pc-pdf-sign-box">
          <div class="pc-pdf-sign-title">Approved By (Plant Supervisor)</div>
          <div class="pc-pdf-sign-line">Authorization Signature</div>
        </div>
      </div>
      <div class="pc-pdf-footer">
        <span>${Core.escapeHtml(footerLeft || "Cherry SPC Metrology Audit Engine · ISO 9001 / IATF 16949 Quality Record")}</span>
        <span>Cherry Precision Products</span>
      </div>`;
  }

  function printProductionReportPdf() {
    const rows = getShortlistedSpcRows();
    if (!rows || rows.length === 0) { showToast("No records match the selected filters to export.", "err"); return; }
    const org = (State.auth.organization && State.auth.organization.name) || "Cherry Precision Products";
    const total = rows.length;
    const acc = rows.filter((r) => r.status === "ACCEPTED").length;
    const rew = rows.filter((r) => r.status === "REWORK").length;
    const rej = rows.filter((r) => r.status === "REJECTED").length;
    const pct = (n) => ((n / Math.max(1, total)) * 100).toFixed(1) + "%";
    const meta = getReportFilterMeta(rows);
    const refId = `CSPC-REP-${Date.now().toString(36).toUpperCase()}`;

    // Include quick SPC summary strip when >= 2 readings
    const nums = rows.slice().reverse().map((r) => parseFloat(r.reading)).filter((v) => !isNaN(v));
    let spcStripHtml = "";
    if (nums.length >= 2) {
      const uniqueSt = Array.from(new Set(rows.map((r) => `${r.agId}|${r.chId}`)));
      const refDraw = rows[0] ? rows[0].drawing : undefined;
      const tol = uniqueSt.length === 1 ? getToleranceFor(uniqueSt[0].split("|")[0], uniqueSt[0].split("|")[1], refDraw) : null;
      const quickSpc = Core.computeSpcStats(nums, tol, 5);
      if (quickSpc.valid) {
        const f2 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(2) : "--";
        const f4 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(4) : "--";
        spcStripHtml = `
          <div class="pc-pdf-math-strip">
            <div class="pc-pdf-math-cell"><span>Grand Mean (X̄)</span><b>${f4(quickSpc.mean)} mm</b></div>
            <div class="pc-pdf-math-cell"><span>Min / Max</span><b>${f4(quickSpc.min)} – ${f4(quickSpc.max)}</b></div>
            <div class="pc-pdf-math-cell"><span>Total Range</span><b>${f4(quickSpc.totalRange)} mm</b></div>
            <div class="pc-pdf-math-cell"><span>Cp / Cpk</span><b>${f2(quickSpc.cp)} / ${f2(quickSpc.cpk)}</b></div>
            <div class="pc-pdf-math-cell"><span>Pp / Ppk</span><b>${f2(quickSpc.pp)} / ${f2(quickSpc.ppk)}</b></div>
            <div class="pc-pdf-math-cell"><span>Capability</span><b>${Core.escapeHtml(quickSpc.rating)}</b></div>
          </div>`;
      }
    }

    const area = $("printableReportArea");
    area.innerHTML = `
      <div class="pc-pdf-header">
        <div class="pc-pdf-title-block">
          <img src="assets/cherry_full_logo.png" style="height:42px; display:block;" />
          <h1>CHERRY SPC QUALITY INSPECTION REPORT</h1>
          <p>Statistical Process Control · Multi-Channel Air Gauge Production Audit</p>
        </div>
        <div class="pc-pdf-meta-box">
          <div>Organization: <b>${Core.escapeHtml(org)}</b></div>
          <div>Generated: <b>${new Date().toLocaleString()}</b></div>
          <div>Ref ID: <b>${refId}</b> · Standard: <b>ISO 9001 / IATF 16949</b></div>
        </div>
      </div>

      <div class="pc-pdf-filter-strip">
        <div>Dates: <b>${Core.escapeHtml(meta.dateRange)}</b></div>
        <div>Time: <b>${Core.escapeHtml(meta.timeRange)}</b></div>
        <div>Station: <b>${Core.escapeHtml(meta.station)}</b></div>
        <div>Status: <b>${Core.escapeHtml(meta.status)}</b></div>
        <div>Item: <b>${Core.escapeHtml(meta.item)}</b></div>
        <div>Machine: <b>${Core.escapeHtml(meta.machine)}</b></div>
        <div>Operator: <b>${Core.escapeHtml(meta.operator)}</b></div>
        <div>Customer: <b>${Core.escapeHtml(meta.customer)}</b></div>
        <div>Samples: <b>${total}${meta.isSelection ? " (Tick Selected)" : ""}</b></div>
      </div>

      <div class="pc-pdf-tol-grid">
        <div class="pc-pdf-tol-box is-nom"><span class="pc-pdf-tol-lbl">Total Samples</span><span class="pc-pdf-tol-val">${total}</span></div>
        <div class="pc-pdf-tol-box is-span" style="background:#F0FDF4 !important;"><span class="pc-pdf-tol-lbl" style="color:#059669;">Accepted</span><span class="pc-pdf-tol-val" style="color:#059669;">${acc} (${pct(acc)})</span></div>
        <div class="pc-pdf-tol-box" style="border-left:3.5px solid #D97706; background:#FFFBEB !important;"><span class="pc-pdf-tol-lbl" style="color:#D97706;">Rework</span><span class="pc-pdf-tol-val" style="color:#D97706;">${rew} (${pct(rew)})</span></div>
        <div class="pc-pdf-tol-box is-ltl" style="background:#FEF2F2 !important;"><span class="pc-pdf-tol-lbl" style="color:#DC2626;">Rejected</span><span class="pc-pdf-tol-val" style="color:#DC2626;">${rej} (${pct(rej)})</span></div>
      </div>

      ${spcStripHtml}

      <table class="pc-pdf-matrix-table" style="font-size:7.6pt; text-align:left;">
        <thead><tr>
          <th>#</th>
          <th>Date</th>
          <th>Time</th>
          <th>AG / CH</th>
          <th>Reading (mm)</th>
          <th>Drawing (mm)</th>
          <th>Offset</th>
          <th>Status</th>
          <th>Machine</th>
          <th>Operator</th>
          <th>Item</th>
          <th>Customer</th>
        </tr></thead>
        <tbody>
          ${rows.map((m, i) => {
            const offStr = formatOffsetDisplay(m.offset !== undefined ? m.offset : m.offset_val);
            const stUpper = String(m.status || "").toUpperCase();
            const pillBg = stUpper === "REJECTED" ? "#FEE2E2" : (stUpper === "REWORK" ? "#FEF3C7" : "#DCFCE7");
            const pillClr = stUpper === "REJECTED" ? "#B91C1C" : (stUpper === "REWORK" ? "#B45309" : "#15803D");
            return `<tr>
              <td class="is-sno">${i + 1}</td>
              <td>${Core.escapeHtml(m.date)}</td>
              <td>${Core.escapeHtml(m.time)}</td>
              <td><b>${m.agId} · ${m.chId}</b></td>
              <td style="font-weight:800;">${m.reading}</td>
              <td>${m.drawing}</td>
              <td style="font-weight:700;">${Core.escapeHtml(offStr)}</td>
              <td><span style="display:inline-block; padding:1.5px 6px; border-radius:4px; background:${pillBg} !important; color:${pillClr} !important; font-weight:800; font-size:6.8pt;">${m.status}</span></td>
              <td>${Core.escapeHtml(resolveMachineName(m.machine_id))}</td>
              <td>${Core.escapeHtml(resolveOperatorName(m.user_id))}</td>
              <td>${Core.escapeHtml(m.item || "--")}</td>
              <td>${Core.escapeHtml(m.customer || "--")}</td>
            </tr>`;
          }).join("")}
        </tbody>
      </table>
      ${buildPdfSignOffHtml("Cherry SPC Metrology Audit Engine · Formal Production Quality Inspection Record")}`;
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
      const WIN_SIZE = 20;
      const allPts = rows.map((r, i) => ({
        idx: i + 1,
        val: parseFloat(r.reading),
        status: r.status,
        date: r.date,
        time: r.time,
        reading: r.reading,
        drawing: r.drawing
      })).filter((p) => !isNaN(p.val));

      const totalPts = allPts.length;
      const maxStart = Math.max(0, totalPts - WIN_SIZE);
      let startIdx = maxStart;

      badgeEl.textContent = "EXPANDED VIEW · OVERALL DATA";
      badgeEl.className = "badge badge-primary";
      titleEl.textContent = "Overall Shortlisted Data Graph (Run Chart)";
      subEl.textContent = `${totalPts} shortlisted readings in sequence · Showing ${Math.min(WIN_SIZE, totalPts)} points per window (Nominal, Tolerance & Control Bands)`;
      metaEl.textContent = `Nominal: ${spc.hasTol ? fmt4(spc.nominal) : "--"} | LSL: ${spc.hasTol ? fmt4(spc.lsl) : "--"} | USL: ${spc.hasTol ? fmt4(spc.usl) : "--"}`;

      const refDraw = allPts.length ? allPts[allPts.length - 1].drawing : undefined;
      const tolObj = spc.hasTol ? spc : (getToleranceFor(ag, ch, refDraw) || null);

      bodyEl.innerHTML = `
        <div class="spc-fs-chart-box" id="spcOverallFsSvgBox" style="cursor:ew-resize;" title="Scroll horizontally across shortlisted points (20 pts / view)"></div>
        <div class="rc-scroll-bar" style="margin-top:-6px;">
          <button type="button" class="rc-nav-btn" id="spcOverallFsPrevBtn" title="Scroll Older (◄)">◄</button>
          <input type="range" class="rc-scroll-slider" id="spcOverallFsSlider" min="0" max="${maxStart}" step="1" value="${startIdx}" ${maxStart <= 0 ? "disabled" : ""} />
          <button type="button" class="rc-nav-btn" id="spcOverallFsNextBtn" title="Scroll Newer (►)">►</button>
          <button type="button" class="rc-live-pill ${startIdx >= maxStart ? "is-live" : ""}" id="spcOverallFsLatestBtn" title="Jump to Latest 20 Points" ${maxStart <= 0 ? "disabled" : ""}>Latest</button>
          <span class="rc-range-lbl" id="spcOverallFsRangeLbl">0 / 0 pts</span>
        </div>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:12px;">
          <div style="background:#F8FAFC; border:1px solid var(--border-light); border-radius:10px; padding:12px 14px;">
            <div style="font-size:11px; font-weight:700; color:var(--text-600); margin-bottom:4px;">Shortlisted Readings</div>
            <div class="mono" style="font-size:20px; font-weight:900; color:var(--text-900);">${totalPts}</div>
            <div style="font-size:10.5px; color:var(--text-500); margin-top:2px;">In-Spec: ${totalPts - spc.outOfSpec} · Out: ${spc.outOfSpec}</div>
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

      const renderOverallWindow = (nextStart) => {
        startIdx = Math.max(0, Math.min(maxStart, Math.round(nextStart)));
        const slice = totalPts <= WIN_SIZE ? allPts : allPts.slice(startIdx, startIdx + WIN_SIZE);
        const endIdx = startIdx + slice.length;
        const svgBox = $("spcOverallFsSvgBox");
        if (svgBox) {
          svgBox.innerHTML = Core.renderRunChartSvg(slice, tolObj, 1160, 440, { showValues: true });
        }
        const slider = $("spcOverallFsSlider");
        if (slider) {
          slider.value = String(startIdx);
          updateSliderFill(slider, startIdx, maxStart);
        }
        if ($("spcOverallFsPrevBtn")) $("spcOverallFsPrevBtn").disabled = startIdx <= 0;
        if ($("spcOverallFsNextBtn")) $("spcOverallFsNextBtn").disabled = startIdx >= maxStart;
        if ($("spcOverallFsLatestBtn")) $("spcOverallFsLatestBtn").classList.toggle("is-live", startIdx >= maxStart);
        if ($("spcOverallFsRangeLbl")) {
          $("spcOverallFsRangeLbl").textContent = totalPts > 0 ? `Pts ${startIdx + 1}–${endIdx} / ${totalPts}` : "0 / 0 pts";
        }
      };

      renderOverallWindow(startIdx);

      const overallSlider = $("spcOverallFsSlider");
      if (overallSlider) {
        overallSlider.addEventListener("input", () => renderOverallWindow(parseInt(overallSlider.value, 10) || 0));
      }
      if ($("spcOverallFsPrevBtn")) {
        $("spcOverallFsPrevBtn").addEventListener("click", () => renderOverallWindow(startIdx - 10));
      }
      if ($("spcOverallFsNextBtn")) {
        $("spcOverallFsNextBtn").addEventListener("click", () => renderOverallWindow(startIdx + 10));
      }
      if ($("spcOverallFsLatestBtn")) {
        $("spcOverallFsLatestBtn").addEventListener("click", () => renderOverallWindow(maxStart));
      }
      if ($("spcOverallFsSvgBox")) {
        $("spcOverallFsSvgBox").addEventListener("wheel", (e) => {
          if (maxStart <= 0) return;
          e.preventDefault();
          const delta = (e.deltaY > 0 || e.deltaX > 0) ? 4 : -4;
          renderOverallWindow(startIdx + delta);
        }, { passive: false });
      }
    }

    modal.classList.add("active");
    document.body.style.overflow = "hidden";
  }

  function runSpcAnalysis() {
    if ($("spcSubgroupSel")) syncCustomSelect("spcSubgroupSel");
    const sgSize = parseInt(($("spcSubgroupSel") && $("spcSubgroupSel").value) || "5", 10) || 5;
    const shortlistedRows = getShortlistedSpcRows();
    const rows = shortlistedRows.slice().reverse(); // chronological order for subgrouping
    const usingSelection = State.reportSelectedIds && State.reportSelectedIds.size > 0;

    const selAg = $("repFilterAg") ? $("repFilterAg").value : "ALL";
    const selCh = $("repFilterCh") ? $("repFilterCh").value : "ALL";
    const uniqueStations = Array.from(new Set(rows.map((r) => `${r.agId}|${r.chId}`)));
    let scopeAg = selAg !== "ALL" ? selAg : (uniqueStations.length === 1 ? uniqueStations[0].split("|")[0] : "ALL");
    let scopeCh = selCh !== "ALL" ? selCh : (uniqueStations.length === 1 ? uniqueStations[0].split("|")[1] : "ALL");

    // Resolve Tolerance: manual override -> station+drawing configured tolerance -> auto-derived from shortlisted readings
    const uniqueDrawings = Array.from(new Set(rows.map((r) => parseFloat(r.drawing)).filter((v) => !isNaN(v)).map((v) => v.toFixed(4))));
    const refSpcDraw = uniqueDrawings.length === 1 ? uniqueDrawings[0] : (rows.length ? rows[rows.length - 1].drawing : undefined);
    let tol = (scopeAg !== "ALL" && scopeCh !== "ALL") ? getToleranceFor(scopeAg, scopeCh, refSpcDraw) : null;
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
    const { spc, ag, ch, rows, isAutoTol, tolMeta } = data;
    const fmt2 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(2) : "--";
    const fmt4 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(4) : "--";
    const fmt5 = (v) => (v !== null && v !== undefined && isFinite(v)) ? Number(v).toFixed(5) : "--";
    const org = (State.auth.organization && State.auth.organization.name) || "Cherry Precision Products";
    const meta = getReportFilterMeta(rows);
    const refId = `CSPC-SPC-${Date.now().toString(36).toUpperCase()}`;

    const acc = (rows || []).filter((r) => r.status === "ACCEPTED").length;
    const rew = (rows || []).filter((r) => r.status === "REWORK").length;
    const rej = (rows || []).filter((r) => r.status === "REJECTED").length;
    const totalN = Math.max(1, spc.count || (rows ? rows.length : 1));
    const oosPct = ((spc.outOfSpec / totalN) * 100).toFixed(2);

    // Estimated long-term PPM using normal CDF when tolerance & std dev are valid
    let estPpmText = "--";
    if (spc.hasTol && spc.sigmaOverall > 1e-9) {
      const pLow = normalCdfApprox((spc.lsl - spc.mean) / spc.sigmaOverall);
      const pHigh = 1 - normalCdfApprox((spc.usl - spc.mean) / spc.sigmaOverall);
      const estPpm = Math.max(0, Math.round((pLow + pHigh) * 1000000));
      estPpmText = `${estPpm.toLocaleString()} PPM`;
    }

    const procWidth = 6 * spc.sigmaWithin;
    const specWidth = spc.hasTol ? (spc.usl - spc.lsl) : null;
    const designCenter = spc.hasTol ? ((spc.usl + spc.lsl) / 2) : null;
    const shiftFromD = designCenter !== null ? Math.abs(spc.mean - designCenter) : null;
    const numClasses = spc.bins ? spc.bins.length : 0;
    const classInterval = numClasses > 0 ? (spc.bins[0].end - spc.bins[0].start) : null;

    // Capability verdict narrative
    let bannerDesc = `Out of Spec: ${spc.outOfSpec} / ${spc.count} (${oosPct}%) · Cp = ${fmt2(spc.cp)} · Pp = ${fmt2(spc.pp)} · Ppk = ${fmt2(spc.ppk)}`;
    if (spc.cpk !== null && isFinite(spc.cpk)) {
      if (spc.cpk >= 1.67) bannerDesc = `Process meets Six Sigma capability benchmark (Cpk ≥ 1.67) · ` + bannerDesc;
      else if (spc.cpk >= 1.33) bannerDesc = `Process is statistically capable and centered within tolerances (Cpk ≥ 1.33) · ` + bannerDesc;
      else if (spc.cpk >= 1.00) bannerDesc = `Process marginally capable — close monitoring & centering adjustment advised (1.00 ≤ Cpk < 1.33) · ` + bannerDesc;
      else bannerDesc = `Process variation or off-centering exceeds specification limits (Cpk < 1.00) — immediate corrective action required · ` + bannerDesc;
    }

    // Re-render full-width crisp vector SVGs so labels never squeeze in portrait A4 print
    const runPts = (rows || []).map((r, i) => ({
      idx: i + 1,
      val: parseFloat(r.reading),
      status: r.status,
      date: r.date,
      time: r.time,
      reading: r.reading,
      drawing: r.drawing
    })).filter((p) => !isNaN(p.val));
    const svgRun = Core.renderRunChartSvg(runPts, spc.hasTol ? spc : null, 860, 220, { showValues: runPts.length <= 16 });
    const svgXbar = Core.renderControlChartSvg(spc.subgroups.map((s) => s.xbar), spc.xbarUcl, spc.xDoubleBar, spc.xbarLcl, "X-Bar Chart", 860, 220);
    const svgR = Core.renderControlChartSvg(spc.subgroups.map((s) => s.range), spc.rUcl, spc.rBar, spc.rLcl, "R Chart", 860, 220);
    const svgHist = Core.renderHistogramSvg(spc, 860, 230);

    // Subgroup Matrix Tables (chunked into clean groups of 10 columns per block)
    const subgroupChunksHtml = (() => {
      if (!spc.subgroups || spc.subgroups.length === 0) return "";
      const chunks = [];
      for (let startIdx = 0; startIdx < spc.subgroups.length; startIdx += 10) {
        const chunk = spc.subgroups.slice(startIdx, startIdx + 10);
        const hdr = chunk.map((s) => `<th>C${s.index}</th>`).join("");
        let rowsHtml = "";
        for (let r = 0; r < spc.subgroupSize; r++) {
          const cells = chunk.map((sg) => {
            const v = (sg.values && sg.values[r] !== undefined) ? sg.values[r] : null;
            const isOos = (v !== null && spc.hasTol && (v < spc.lsl || v > spc.usl));
            return `<td class="${isOos ? "is-oos" : ""}">${v !== null ? v.toFixed(4) : ""}</td>`;
          }).join("");
          rowsHtml += `<tr><td class="is-sno">${r + 1}</td>${cells}</tr>`;
        }
        const xbarCells = chunk.map((sg) => `<td>${sg.xbar.toFixed(4)}</td>`).join("");
        const rCells = chunk.map((sg) => `<td>${sg.range.toFixed(4)}</td>`).join("");
        chunks.push(`
          <table class="pc-pdf-matrix-table">
            <thead><tr><th>S.No</th>${hdr}</tr></thead>
            <tbody>
              ${rowsHtml}
              <tr class="is-stat"><td class="is-sno">X̄ Mean</td>${xbarCells}</tr>
              <tr class="is-stat"><td class="is-sno">R Range</td>${rCells}</tr>
            </tbody>
          </table>`);
      }
      return chunks.join("");
    })();

    // Frequency Distribution Rows (with Cumulative %)
    let cumPct = 0;
    const freqRowsHtml = (spc.bins || []).map((b, idx) => {
      cumPct = Math.min(100, cumPct + b.pct);
      return `<tr>
        <td class="is-sno">${idx + 1}</td>
        <td>${b.start.toFixed(4)} – ${b.end.toFixed(4)}</td>
        <td>${b.mid.toFixed(4)}</td>
        <td><b>${b.count}</b></td>
        <td>${b.pct.toFixed(1)}%</td>
        <td>${cumPct.toFixed(1)}%</td>
      </tr>`;
    }).join("");

    const tolSuffix = isAutoTol ? " (Auto)" : "";
    const bannerToneCls = spc.ratingTone === "emerald" ? "tone-emerald" : (spc.ratingTone === "cherry" ? "tone-cherry" : "tone-amber");

    $("printableReportArea").innerHTML = `
      <div class="pc-pdf-header">
        <div class="pc-pdf-title-block">
          <img src="assets/cherry_full_logo.png" style="height:42px; display:block;" />
          <h1>CHERRY SPC ANALYSIS &amp; PROCESS CAPABILITY REPORT</h1>
          <p>Statistical Process Control · Cp / Cpk / Pp / Ppk · Control Charts &amp; Distribution Audit</p>
        </div>
        <div class="pc-pdf-meta-box">
          <div>Organization: <b>${Core.escapeHtml(org)}</b></div>
          <div>Generated: <b>${new Date().toLocaleString()}</b></div>
          <div>Ref ID: <b>${refId}</b> · Standard: <b>ISO 9001 / IATF 16949 SPC Audit</b></div>
        </div>
      </div>

      <div class="pc-pdf-filter-strip">
        <div>Dates: <b>${Core.escapeHtml(meta.dateRange)}</b></div>
        <div>Time: <b>${Core.escapeHtml(meta.timeRange)}</b></div>
        <div>Station: <b>${Core.escapeHtml(ag)} (${Core.escapeHtml(ch)})</b></div>
        <div>Item: <b>${Core.escapeHtml(meta.item)}</b></div>
        <div>Machine: <b>${Core.escapeHtml(meta.machine)}</b></div>
        <div>Operator: <b>${Core.escapeHtml(meta.operator)}</b></div>
        <div>Customer: <b>${Core.escapeHtml(meta.customer)}</b></div>
        <div>Dataset: <b>n=${spc.count} (${spc.numSubgroups} × ${spc.subgroupSize}, d2=${spc.d2}, A2=${spc.A2}, D3=${spc.D3}, D4=${spc.D4})</b></div>
        <div>Tolerance Source: <b>${Core.escapeHtml(tolMeta || "Configured")}${tolSuffix}</b></div>
      </div>

      <div class="pc-pdf-banner ${bannerToneCls}">
        <div>
          <div class="pc-pdf-banner-head">RESULT: ${Core.escapeHtml(spc.rating)}</div>
          <div class="pc-pdf-banner-desc">${Core.escapeHtml(bannerDesc)}</div>
        </div>
        <div class="pc-pdf-cpk-pill">Cpk = ${fmt2(spc.cpk)}</div>
      </div>

      <div class="pc-pdf-tol-grid">
        <div class="pc-pdf-tol-box is-ltl">
          <span class="pc-pdf-tol-lbl">Low Spec Limit (LSL / LTL)</span>
          <span class="pc-pdf-tol-val">${spc.hasTol ? fmt4(spc.lsl) + " mm" : "Not Set"}${tolSuffix}</span>
        </div>
        <div class="pc-pdf-tol-box is-utl">
          <span class="pc-pdf-tol-lbl">High Spec Limit (USL / UTL)</span>
          <span class="pc-pdf-tol-val">${spc.hasTol ? fmt4(spc.usl) + " mm" : "Not Set"}${tolSuffix}</span>
        </div>
        <div class="pc-pdf-tol-box is-nom">
          <span class="pc-pdf-tol-lbl">Drawing Nominal</span>
          <span class="pc-pdf-tol-val">${spc.hasTol ? fmt4(spc.nominal) + " mm" : "--"}</span>
        </div>
        <div class="pc-pdf-tol-box is-span">
          <span class="pc-pdf-tol-lbl">Tolerance Span (Δ = USL − LSL)</span>
          <span class="pc-pdf-tol-val">${spc.hasTol ? fmt4(spc.span) + " mm" : "--"}</span>
        </div>
      </div>

      <div class="pc-pdf-kpis-grid">
        <div class="pc-pdf-kpi-card is-cap">
          <div class="pc-pdf-kpi-head"><span>Process Capability</span><span>Within-Batch</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Cpk (Capability Index)</span><span class="pc-pdf-kpi-val" style="color:#BE123C;">${fmt2(spc.cpk)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Cp (Potential Capability)</span><span class="pc-pdf-kpi-val">${fmt2(spc.cp)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Cpk Lower (Cpkl)</span><span class="pc-pdf-kpi-val">${fmt2(spc.cpkl)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Cpk Upper (Cpku)</span><span class="pc-pdf-kpi-val">${fmt2(spc.cpku)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Within Sigma σ(w) = R̄/d₂</span><span class="pc-pdf-kpi-val">${fmt5(spc.sigmaWithin)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Process Width (P = 6σ)</span><span class="pc-pdf-kpi-val">${fmt4(procWidth)} mm</span></div>
        </div>
        <div class="pc-pdf-kpi-card is-perf">
          <div class="pc-pdf-kpi-head"><span>Process Performance</span><span>Long-Term</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Ppk (Performance Index)</span><span class="pc-pdf-kpi-val" style="color:#B45309;">${fmt2(spc.ppk)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Pp (Potential Performance)</span><span class="pc-pdf-kpi-val">${fmt2(spc.pp)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Ppk Lower (Ppkl)</span><span class="pc-pdf-kpi-val">${fmt2(spc.ppkl)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Ppk Upper (Ppku)</span><span class="pc-pdf-kpi-val">${fmt2(spc.ppku)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Overall Std Dev (s)</span><span class="pc-pdf-kpi-val">${fmt5(spc.sigmaOverall)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Actual Out-of-Spec / Est. PPM</span><span class="pc-pdf-kpi-val">${spc.outOfSpec} (${oosPct}%) · ${estPpmText}</span></div>
        </div>
        <div class="pc-pdf-kpi-card is-lim">
          <div class="pc-pdf-kpi-head"><span>SPC Control Limits</span><span>n=${spc.subgroupSize} · ${spc.numSubgroups} Subgrps</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Grand Mean (X̄̄)</span><span class="pc-pdf-kpi-val">${fmt4(spc.xDoubleBar)} mm</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">UCL (X̄) / LCL (X̄)</span><span class="pc-pdf-kpi-val">${fmt4(spc.xbarUcl)} / ${fmt4(spc.xbarLcl)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Range Mean (R̄)</span><span class="pc-pdf-kpi-val">${fmt4(spc.rBar)} mm</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">UCL (R) / LCL (R)</span><span class="pc-pdf-kpi-val">${fmt4(spc.rUcl)} / ${fmt4(spc.rLcl)}</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Min – Max (Spread R)</span><span class="pc-pdf-kpi-val">${fmt4(spc.min)} – ${fmt4(spc.max)} (${fmt4(spc.totalRange)})</span></div>
          <div class="pc-pdf-kpi-row"><span class="pc-pdf-kpi-lbl">Design Center (D) / Shift |X̄−D|</span><span class="pc-pdf-kpi-val">${fmt4(designCenter)} / ${fmt4(shiftFromD)}</span></div>
        </div>
      </div>

      <div class="pc-pdf-math-strip">
        <div class="pc-pdf-math-cell"><span>Spec Width (S)</span><b>${fmt4(specWidth)} mm</b></div>
        <div class="pc-pdf-math-cell"><span>Process Width (6σ)</span><b>${fmt4(procWidth)} mm</b></div>
        <div class="pc-pdf-math-cell"><span>Histogram Classes (k)</span><b>${numClasses} (w=${fmt4(classInterval)})</b></div>
        <div class="pc-pdf-math-cell"><span>Accepted Yield</span><b style="color:#059669;">${acc} (${((acc / totalN) * 100).toFixed(1)}%)</b></div>
        <div class="pc-pdf-math-cell"><span>Rework Count</span><b style="color:#D97706;">${rew}</b></div>
        <div class="pc-pdf-math-cell"><span>Reject Count</span><b style="color:#DC2626;">${rej}</b></div>
      </div>

      <div class="pc-pdf-section-title pc-pdf-page-break">Statistical Process Control &amp; Distribution Charts</div>

      <div class="pc-pdf-chart-card">
        <div class="pc-pdf-chart-head">
          <div class="pc-pdf-chart-title">1. X-Bar (Mean) Control Chart (S1–S${spc.numSubgroups})</div>
          <div class="pc-pdf-chart-legend">
            <span style="color:#E11D48;">UCL: ${fmt4(spc.xbarUcl)}</span>
            <span style="color:#059669;">CL (X̄̄): ${fmt4(spc.xDoubleBar)}</span>
            <span style="color:#E11D48;">LCL: ${fmt4(spc.xbarLcl)}</span>
          </div>
        </div>
        <div class="pc-pdf-svg-wrap">${svgXbar}</div>
      </div>

      <div class="pc-pdf-chart-card">
        <div class="pc-pdf-chart-head">
          <div class="pc-pdf-chart-title">2. R (Range) Control Chart (S1–S${spc.numSubgroups})</div>
          <div class="pc-pdf-chart-legend">
            <span style="color:#E11D48;">UCL (R): ${fmt4(spc.rUcl)}</span>
            <span style="color:#059669;">R̄: ${fmt4(spc.rBar)}</span>
            <span style="color:#E11D48;">LCL (R): ${fmt4(spc.rLcl)}</span>
          </div>
        </div>
        <div class="pc-pdf-svg-wrap">${svgR}</div>
      </div>

      <div class="pc-pdf-chart-card">
        <div class="pc-pdf-chart-head">
          <div class="pc-pdf-chart-title">3. Capability Histogram &amp; Normal Distribution Bell Curve</div>
          <div class="pc-pdf-chart-legend">
            <span style="color:#D97706;">LSL: ${spc.hasTol ? fmt4(spc.lsl) : "--"}</span>
            <span style="color:#059669;">NOM: ${spc.hasTol ? fmt4(spc.nominal) : "--"}</span>
            <span style="color:#E11D48;">USL: ${spc.hasTol ? fmt4(spc.usl) : "--"}</span>
            <span style="color:#0F172A;">Gaussian Fit (μ=${fmt4(spc.mean)}, s=${fmt5(spc.sigmaOverall)})</span>
          </div>
        </div>
        <div class="pc-pdf-svg-wrap">${svgHist}</div>
      </div>

      <div class="pc-pdf-chart-card">
        <div class="pc-pdf-chart-head">
          <div class="pc-pdf-chart-title">4. Overall Shortlisted Readings Run Chart (${runPts.length} Points in Sequence)</div>
          <div class="pc-pdf-chart-legend">
            <span style="color:#059669;">● Accepted (${acc})</span>
            <span style="color:#D97706;">● Rework (${rew})</span>
            <span style="color:#DC2626;">● Rejected (${rej})</span>
            <span>LSL: ${spc.hasTol ? fmt4(spc.lsl) : "--"} · Nom: ${spc.hasTol ? fmt4(spc.nominal) : "--"} · USL: ${spc.hasTol ? fmt4(spc.usl) : "--"}</span>
          </div>
        </div>
        <div class="pc-pdf-svg-wrap">${svgRun}</div>
      </div>

      <div class="pc-pdf-section-title pc-pdf-page-break">Data Collection Sheet (${spc.numSubgroups} Subgroups × n=${spc.subgroupSize} · Red Highlights = Out of Spec)</div>
      ${subgroupChunksHtml || `<div style="font-size:8pt; color:#64748B; margin-bottom:8px;">No complete subgroups formed.</div>`}

      <div class="pc-pdf-section-title">Frequency Distribution &amp; Histogram Class Intervals</div>
      <table class="pc-pdf-matrix-table">
        <thead>
          <tr><th>Class #</th><th>Interval Range (mm)</th><th>Midpoint</th><th>Frequency</th><th>Relative %</th><th>Cumulative %</th></tr>
        </thead>
        <tbody>${freqRowsHtml}</tbody>
      </table>

      ${buildPdfSignOffHtml("Cherry SPC Metrology Audit Engine · Statistical Process Control & Process Capability Report")}`;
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
    const parts = key.split("|");
    const ag = parts[0] || "";
    const ch = parts[1] || "";
    const keyNom = parts[2] || "";
    if (ag && $("csAgSelect")) $("csAgSelect").value = ag;
    if (ch && $("csChSelect")) $("csChSelect").value = ch;
    const t = State.tolerances[key] || {};
    const c = State.componentSetup[key] || {};
    if ($("csNominal")) $("csNominal").value = t.nominal || c.nominal || keyNom || "";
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
      el.innerHTML = `<option value="">${ph}</option>` + sortMasterKeys(dict, fmt).map((k) => {
        const lbl = fmt(dict[k], k);
        return `<option value="${Core.escapeHtml(k)}">${Core.escapeHtml(lbl)}</option>`;
      }).join("");
      el.value = prev;
    };
    fillMaster("csItemSelect", State.items, (v, k) => `${v.code || k} — ${v.name || ""}`, "-- Select Item --");
    fillMaster("csCustomerSelect", State.customers, (v, k) => `${v.code || k} — ${v.name || ""}`, "-- Select Customer --");
    fillMaster("csMachineSelect", State.machines, (v, k) => `${v.code || k} — ${v.name || ""}`, "-- Select Machine --");

    syncComponentSetupSelects();

    // Detect any unconfigured (AG, CH, Drawing Nominal) values arriving from Cloud
    const detStrip = $("csDetectedDrawingsStrip");
    if (detStrip) {
      const missingPairs = [];
      const seenMissing = new Set();
      (State.measurements || []).forEach((m) => {
        if (!m || !m.agId || !m.chId || !m.drawing) return;
        const nom = parseFloat(m.drawing);
        if (isNaN(nom) || nom <= 0) return;
        const nomStr = nom.toFixed(4);
        const mk = `${m.agId}|${m.chId}|${nomStr}`;
        if (seenMissing.has(mk)) return;
        seenMissing.add(mk);
        if (!findEntryByAgChDrawing(State.tolerances, m.agId, m.chId, nomStr, true)) {
          missingPairs.push({ ag: m.agId, ch: m.chId, nomStr });
        }
      });
      if (missingPairs.length > 0) {
        detStrip.style.display = "block";
        detStrip.innerHTML = `<div style="padding:10px 12px; background:#FFFBEB; border:1px solid #FDE68A; border-radius:10px; display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap;">
          <div style="font-size:12px; font-weight:700; color:#92400E;">New Drawing Value(s) Detected without Tolerance Setup:</div>
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            ${missingPairs.slice(0, 8).map((mp) => `<button type="button" class="btn btn-sm cs-quick-cfg-btn" data-qag="${Core.escapeHtml(mp.ag)}" data-qch="${Core.escapeHtml(mp.ch)}" data-qnom="${Core.escapeHtml(mp.nomStr)}" style="background:#FFFFFF; border-color:#F59E0B; color:#B45309; font-weight:700;">+ ${Core.escapeHtml(mp.ag)} · ${Core.escapeHtml(mp.ch)} · ${Core.escapeHtml(mp.nomStr)} mm</button>`).join("")}
          </div>
        </div>`;
        detStrip.querySelectorAll(".cs-quick-cfg-btn").forEach((btn) => {
          btn.addEventListener("click", () => {
            clearComponentSetupInputs();
            if ($("csAgSelect")) $("csAgSelect").value = btn.getAttribute("data-qag");
            renderComponentSetupTab();
            if ($("csChSelect")) $("csChSelect").value = btn.getAttribute("data-qch");
            if ($("csNominal")) $("csNominal").value = btn.getAttribute("data-qnom");
            syncComponentSetupSelects();
            if ($("csLowerTol")) $("csLowerTol").focus();
          });
        });
      } else {
        detStrip.style.display = "none";
        detStrip.innerHTML = "";
      }
    }

    // Render table
    const tbody = $("csTableBody");
    const keys = Array.from(new Set([
      ...Object.keys(State.tolerances || {}).filter((k) => k !== "GLOBAL" && State.tolerances[k] && State.tolerances[k].defined),
      ...Object.keys(State.componentSetup || {})
    ])).sort();

    if (keys.length === 0) {
      tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:22px; color:var(--text-400);">No station tolerance specs saved yet. Select a detected Air Gauge &amp; Channel on the left to save.</td></tr>`;
      return;
    }

    tbody.innerHTML = keys.map((k) => {
      const t = State.tolerances[k] || {};
      const c = State.componentSetup[k] || {};
      const parts = k.includes("|") ? k.split("|") : [k, "ALL"];
      const ag = parts[0] || k;
      const ch = parts[1] || "ALL";
      const machTxt = c.machine_id ? resolveMachineName(c.machine_id) : "--";
      const isEditing = State.csEditingKey === k;
      return `<tr class="${isEditing ? "row-editing" : ""}">
        <td style="white-space:nowrap;">
          <div class="cs-station-stack">
            <span class="badge-ag">${Core.escapeHtml(ag)}</span>
            <span class="badge-ch">${Core.escapeHtml(ch)}</span>
          </div>
        </td>
        <td><span class="cs-type-badge">${Core.escapeHtml((t.compType || c.compType || "HOLE").toUpperCase())}</span></td>
        <td class="mono" style="font-weight:700;">${Core.escapeHtml(t.nominal || c.nominal || parts[2] || "--")}</td>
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
        <td style="font-size:12px; color:var(--text-700);">${Core.escapeHtml(machTxt)}</td>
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
  function syncIdlePresetChips(minsVal) {
    const num = parseInt(minsVal, 10);
    document.querySelectorAll("[data-idlepreset]").forEach((p) => {
      p.classList.toggle("active", parseInt(p.getAttribute("data-idlepreset"), 10) === num);
    });
  }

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
          <div class="idle-st-main">
            <div class="idle-st-info">
              <span class="badge badge-ag">${r.ag}</span>
              <span class="badge badge-ch">${r.ch}</span>
              <span class="idle-st-machine">${Core.escapeHtml(resolveMachineName(r.cnc))}</span>
              <span class="badge ${r.isCustomLimit ? "badge-reject" : "badge-accept"} mono">${r.limitMins}m</span>
              <span class="badge mono" data-idle-timer="${r.ag}|${r.ch}" style="background:#F1F5F9; color:#334155; border-color:#CBD5E1;">0m 00s</span>
            </div>
            <div class="idle-st-controls">
              <div class="seg-switch is-idle-compact">
                <button type="button" class="seg-btn is-op ${!isNo ? "active" : ""}" data-opset="op" data-ag="${r.ag}" data-ch="${r.ch}">Operational</button>
                <button type="button" class="seg-btn is-nonop ${isNo ? "active" : ""}" data-opset="nonop" data-ag="${r.ag}" data-ch="${r.ch}">Non-Operational</button>
              </div>
              <button type="button" class="btn btn-sm idle-edit-row" data-ag="${r.ag}" data-ch="${r.ch}">Edit</button>
              ${r.isCustomLimit ? `<button type="button" class="btn btn-soft-danger btn-sm idle-del-row" data-ag="${r.ag}" data-ch="${r.ch}">Reset</button>` : ""}
            </div>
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
          const ag = b.getAttribute("data-ag");
          const ch = b.getAttribute("data-ch");
          $("idleAgSelect").value = ag;
          renderIdleTimeTab();
          $("idleChSelect").value = ch;
          const mins = getStationIdleLimit(ag, ch).idleMinutes;
          $("idleMinsInput").value = String(mins);
          syncIdlePresetChips(mins);
          syncIdleTimeSelects();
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

  function formatTimerMmSs(ms) {
    const totalSec = Math.max(0, Math.floor((ms || 0) / 1000));
    const m = Math.floor(totalSec / 60);
    const s = totalSec % 60;
    return `${m}m ${String(s).padStart(2, "0")}s`;
  }

  function renderIdleLiveAlertsSection() {
    const { results, activeCount, idleCount, nonOpCount } = evaluateAllStationsStatus();
    if ($("idlePageActiveVal")) $("idlePageActiveVal").textContent = String(activeCount);
    if ($("idlePageIdleVal")) $("idlePageIdleVal").textContent = String(idleCount);

    results.forEach((r) => {
      const tEl = document.querySelector(`[data-idle-timer="${r.ag}|${r.ch}"]`);
      if (!tEl) return;
      if (!r.opSt.operational) {
        tEl.textContent = "Non-Op · Paused";
        tEl.style.background = "#EEF2FF"; tEl.style.color = "#4338CA"; tEl.style.borderColor = "#C7D2FE";
      } else if (r.evalSt.isClosed) {
        tEl.textContent = "Holiday/Closed · Muted";
        tEl.style.background = "#F1F5F9"; tEl.style.color = "#475569"; tEl.style.borderColor = "#CBD5E1";
      } else if (r.evalSt.onBreak) {
        tEl.textContent = "On Break · 0m 00s";
        tEl.style.background = "#FFFBEB"; tEl.style.color = "#B45309"; tEl.style.borderColor = "#FDE68A";
      } else if (r.evalSt.offShift) {
        tEl.textContent = "Off-Shift · Muted";
        tEl.style.background = "#F1F5F9"; tEl.style.color = "#475569"; tEl.style.borderColor = "#CBD5E1";
      } else if (r.evalSt.isIdle) {
        tEl.textContent = `Idle ${formatTimerMmSs(r.evalSt.idleMs)}`;
        tEl.style.background = "#FEF2F2"; tEl.style.color = "#DC2626"; tEl.style.borderColor = "#FECACA";
      } else {
        tEl.textContent = `${formatTimerMmSs(r.evalSt.rawElapsedMs || 0)} / ${r.limitMins}m`;
        tEl.style.background = "#ECFDF5"; tEl.style.color = "#059669"; tEl.style.borderColor = "#A7F3D0";
      }
    });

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

    const liveAlerts = results.filter((r) => r.evalSt.isIdle && !r.evalSt.nonOp && !r.evalSt.isClosed && !r.evalSt.offShift && !r.evalSt.onBreak);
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
    if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
      window.CHERRY_PC_CLOUD.config.writeIdle(State.idle);
    }
    rebuildTodayIdleLogsInCloud();
    rebuildAlerts();
    refreshAllVisibleViews();
  }

  function setStationOpStatus(ag, ch, operational, reason, customNote) {
    const key = `${Core.formatAgId(ag)}|${Core.formatChId(ch)}`;
    const wasNonOp = !!(State.stationStatus && State.stationStatus[key] && State.stationStatus[key].operational === false);
    if (!State.idle) State.idle = { idleMinutes: 10, stations: {}, operationalGrace: {} };
    if (!State.idle.operationalGrace) State.idle.operationalGrace = {};
    if (operational) {
      delete State.stationStatus[key];
      // Reset idle timer cleanly to 0m 0s only when returning from Non-Operational
      if (wasNonOp) {
        State.idle.operationalGrace[key] = Date.now();
      }
    } else {
      delete State.idle.operationalGrace[key];
      State.stationStatus[key] = { operational: false, reason: reason || "No Production", customNote: customNote || "", updatedAt: Date.now() };
    }
    if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
      window.CHERRY_PC_CLOUD.config.writeIdle(State.idle);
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
              <span>${Core.escapeHtml(s.data.start || "06:00")}</span><svg class="rep-btn-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" style="color:var(--text-400);"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>
            </button>
          </div>
          <div>
            <span class="form-label">End Time (24H)</span>
            <button type="button" class="btn shift-time-pick" data-skey="${s.key}" data-field="end" style="width:100%; justify-content:space-between; margin-top:4px; font-family:'JetBrains Mono',monospace;">
              <span>${Core.escapeHtml(s.data.end || "14:00")}</span><svg class="rep-btn-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" style="color:var(--text-400);"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>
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
    if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
      window.CHERRY_PC_CLOUD.config.writeShift(State.shift);
    }
    rebuildTodayIdleLogsInCloud();
    rebuildAlerts();
    refreshAllVisibleViews();
  }

  function persistCalendarConfig() {
    if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
      window.CHERRY_PC_CLOUD.config.writeCalendar(State.calendar);
    }
    rebuildTodayIdleLogsInCloud();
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
    const workingDaysWrap = $("plantWorkingDaysWrap");
    const saveCalBtn = $("saveCalendarBtn");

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
      if (reasonInput && document.activeElement !== reasonInput) reasonInput.value = ov.reason || "";
      const closeDateInput = $("plantCloseDateInput");
      if (closeDateInput && !closeDateInput.value) {
        closeDateInput.value = Core.getTodayIso();
      }
      if (workingDaysWrap) workingDaysWrap.style.display = "none";
      if (saveCalBtn) saveCalBtn.style.display = "none";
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
      if (workingDaysWrap) workingDaysWrap.style.display = "block";
      if (saveCalBtn) saveCalBtn.style.display = "";
    }
    syncCalendarDatePickerLabels();

    // Working day checkboxes & active preset pill highlight
    ["mon", "tue", "wed", "thu", "fri", "sat", "sun"].forEach((d) => {
      const chk = $("calDay_" + d);
      if (chk) chk.checked = (wDays[d] !== false);
    });
    const isDayOn = (d) => wDays[d] !== false;
    const isMonFri = isDayOn("mon") && isDayOn("tue") && isDayOn("wed") && isDayOn("thu") && isDayOn("fri") && !isDayOn("sat") && !isDayOn("sun");
    const isMonSat = isDayOn("mon") && isDayOn("tue") && isDayOn("wed") && isDayOn("thu") && isDayOn("fri") && isDayOn("sat") && !isDayOn("sun");
    const isAll7 = isDayOn("mon") && isDayOn("tue") && isDayOn("wed") && isDayOn("thu") && isDayOn("fri") && isDayOn("sat") && isDayOn("sun");
    if ($("presetMonFri")) $("presetMonFri").classList.toggle("is-active", isMonFri);
    if ($("presetMonSat")) $("presetMonSat").classList.toggle("is-active", isMonSat);
    if ($("presetAllDays")) $("presetAllDays").classList.toggle("is-active", isAll7);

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

  // --- 7.4 Inactive Data Log (Historical + Live Inactivity Report & Cloud Storage) ---
  function getIdleStationConfigs() {
    const map = getDetectedStationMap();
    const list = [];
    Object.keys(map).sort(compareNatural).forEach((ag) => {
      Object.keys(map[ag].channels).sort(compareNatural).forEach((ch) => {
        const chData = (State.fleet[ag] && State.fleet[ag].channels && State.fleet[ag].channels[ch]) || null;
        const opSt = getStationOpStatus(ag, ch);
        const lim = getStationIdleLimit(ag, ch);
        list.push({
          ag,
          ch,
          cnc: (chData && chData.machine_id) || map[ag].cnc || "--",
          limitMins: lim.idleMinutes,
          operational: opSt.operational,
          reason: opSt.reason,
          graceMs: getStationGraceMs(ag, ch)
        });
      });
    });
    return list;
  }

  function syncIdleLogPresetButtons() {
    document.querySelectorAll("[data-idlelogpreset]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.getAttribute("data-idlelogpreset") === State.idleLogPreset);
    });
  }

  function applyIdleLogPreset(preset) {
    const todayIso = Core.getTodayIso();
    State.idleLogPreset = preset || "today";
    syncIdleLogPresetButtons();

    let fromIso = todayIso;
    let toIso = todayIso;
    if (preset === "yesterday") {
      const dt = new Date();
      dt.setDate(dt.getDate() - 1);
      fromIso = Core.getTodayIso(dt.getTime());
      toIso = fromIso;
    } else if (preset === "7d") {
      const dt = new Date();
      dt.setDate(dt.getDate() - 6);
      fromIso = Core.getTodayIso(dt.getTime());
      toIso = todayIso;
    } else if (preset === "all") {
      const allDates = new Set([todayIso]);
      (State.measurements || []).forEach((m) => { if (m && m.dateIso) allDates.add(m.dateIso); });
      Object.keys(State.idleLogs || {}).forEach((d) => { if (/^\d{4}-\d{2}-\d{2}$/.test(d)) allDates.add(d); });
      const sorted = Array.from(allDates).sort();
      fromIso = sorted[0] || todayIso;
      toIso = todayIso;
    }
    if ($("idleLogFromDate")) $("idleLogFromDate").value = fromIso;
    if ($("idleLogToDate")) $("idleLogToDate").value = toIso;
    syncIdleLogDatePickerLabels();
  }

  function buildIdleLogDayPayload(events) {
    const byDate = {};
    (events || []).forEach((ev) => {
      if (!ev || !ev.dateIso || !ev.durationMs || ev.durationMs < 1000) return;
      if (!byDate[ev.dateIso]) byDate[ev.dateIso] = {};
      const key = `${ev.ag}_${ev.ch}_${ev.idleStartMs}`.replace(/[.$#\[\]\/|]/g, "_");
      byDate[ev.dateIso][key] = {
        ag: ev.ag,
        ch: ev.ch,
        cnc: ev.cnc || "--",
        sh: ev.shiftCode || "S1",
        shn: ev.shiftName || "Shift",
        lim: ev.limitMins || 10,
        lm: ev.lastActivityMs || ev.idleStartMs,
        tr: ev.triggerType || "Last Reading",
        st: ev.idleStartMs,
        en: ev.idleEndMs,
        dur: ev.durationMs,
        er: ev.isLive ? "Live Snapshot" : (ev.endReason || "Resumed")
      };
    });
    return byDate;
  }

  function rebuildTodayIdleLogsInCloud() {
    const nowMs = Date.now();
    const todayIso = Core.getTodayIso(nowMs);
    if (!State.idleLogs) State.idleLogs = {};
    delete State.idleLogs[todayIso];
    const rep = Core.computeHistoricalIdleReport({
      fromIso: todayIso,
      toIso: todayIso,
      measurements: State.measurements,
      stationList: getIdleStationConfigs(),
      shiftCfg: State.shift,
      calendarCfg: State.calendar,
      storedLogsByDate: State.idleLogs,
      nowMs
    });
    const grouped = buildIdleLogDayPayload(rep.events);
    const todayPayload = grouped[todayIso] || null;
    if (todayPayload) {
      State.idleLogs[todayIso] = todayPayload;
    }
    if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase && window.CHERRY_PC_CLOUD.config.writeIdleLogDay) {
      window.CHERRY_PC_CLOUD.config.writeIdleLogDay(todayIso, todayPayload);
    }
    State.idleLogLastCloudSyncMs = nowMs;
  }

  function syncIdleLogsToCloud(forceManual) {
    const nowMs = Date.now();
    if (!forceManual && (nowMs - (State.idleLogLastCloudSyncMs || 0)) < 45000) return 0;

    // Reconstruct across recent 30 days / available measurements so yesterday & past days also persist
    const todayIso = Core.getTodayIso(nowMs);
    const dt30 = new Date(nowMs);
    dt30.setDate(dt30.getDate() - 30);
    const minIso = Core.getTodayIso(dt30.getTime());

    const rep = Core.computeHistoricalIdleReport({
      fromIso: minIso,
      toIso: todayIso,
      measurements: State.measurements,
      stationList: getIdleStationConfigs(),
      shiftCfg: State.shift,
      calendarCfg: State.calendar,
      storedLogsByDate: State.idleLogs,
      nowMs
    });

    const grouped = buildIdleLogDayPayload(rep.events);
    let writtenDays = 0;

    Object.keys(grouped).forEach((dIso) => {
      const existing = (State.idleLogs && State.idleLogs[dIso]) ? State.idleLogs[dIso] : {};
      if (dIso === todayIso) {
        const nextToday = grouped[dIso] || {};
        const prevKeys = Object.keys(existing);
        const nextKeys = Object.keys(nextToday);
        let todayChanged = prevKeys.length !== nextKeys.length;
        if (!todayChanged) {
          todayChanged = nextKeys.some((ek) => {
            const p = existing[ek];
            const n = nextToday[ek];
            if (!p || !n) return true;
            const prevCompleted = p.er && p.er !== "Live Snapshot" && p.er !== "Ongoing (Live)";
            const nextCompleted = n.er && n.er !== "Live Snapshot" && n.er !== "Ongoing (Live)";
            return (p.er !== n.er && (!prevCompleted || nextCompleted))
              || Math.abs((n.dur || 0) - (p.dur || 0)) >= (forceManual ? 1000 : 30000);
          });
        }
        if (todayChanged) {
          State.idleLogs[dIso] = nextToday;
          if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase && window.CHERRY_PC_CLOUD.config.writeIdleLogDay) {
            window.CHERRY_PC_CLOUD.config.writeIdleLogDay(dIso, nextToday);
          }
          writtenDays++;
        }
        return;
      }

      const mergedDay = Object.assign({}, existing);
      let changed = false;

      Object.keys(grouped[dIso]).forEach((ek) => {
        const nextRec = grouped[dIso][ek];
        const prevRec = existing[ek];
        // Write only if new event, ended cleanly, or duration grew by >= 30s
        if (!prevRec) {
          mergedDay[ek] = nextRec;
          changed = true;
        } else {
          const prevCompleted = prevRec.er && prevRec.er !== "Live Snapshot" && prevRec.er !== "Ongoing (Live)";
          const nextCompleted = nextRec.er && nextRec.er !== "Live Snapshot" && nextRec.er !== "Ongoing (Live)";
          const grewEnough = (nextRec.dur - (prevRec.dur || 0)) >= 30000;
          if ((!prevCompleted && nextCompleted) || (nextRec.dur > (prevRec.dur || 0) && (forceManual || grewEnough))) {
            mergedDay[ek] = nextRec;
            changed = true;
          }
        }
      });

      if (changed) {
        State.idleLogs[dIso] = mergedDay;
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase && window.CHERRY_PC_CLOUD.config.writeIdleLogDay) {
          window.CHERRY_PC_CLOUD.config.writeIdleLogDay(dIso, mergedDay);
        }
        writtenDays++;
      }
    });

    if (writtenDays > 0 || forceManual) {
      State.idleLogLastCloudSyncMs = nowMs;
      const badge = $("idleLogCloudSyncBadge");
      if (badge) {
        badge.textContent = `Cloud Synced · ${Core.formatTimeHms(nowMs)}`;
        badge.className = "badge badge-accept";
      }
    }
    return writtenDays;
  }

  function renderIdleLogTab(liveTickOnly) {
    const nowMs = Date.now();
    const todayIso = Core.getTodayIso(nowMs);
    const fromEl = $("idleLogFromDate");
    const toEl = $("idleLogToDate");
    if (State.idleLogPreset === "today") {
      if (fromEl && fromEl.value !== todayIso) fromEl.value = todayIso;
      if (toEl && toEl.value !== todayIso) toEl.value = todayIso;
    } else {
      if (fromEl && !fromEl.value) fromEl.value = todayIso;
      if (toEl && !toEl.value) toEl.value = todayIso;
    }
    if (!liveTickOnly) syncIdleLogDatePickerLabels();

    const agSel = $("idleLogFilterAg");
    const chSel = $("idleLogFilterCh");
    const shSel = $("idleLogFilterShift");
    const stSel = $("idleLogFilterStatus");

    const stationConfigs = getIdleStationConfigs();
    const agSet = new Set(stationConfigs.map((s) => s.ag));
    const chSet = new Set();
    Object.values(State.idleLogs || {}).forEach((dayBucket) => {
      Object.values(dayBucket || {}).forEach((ev) => {
        if (ev && ev.ag) agSet.add(Core.formatAgId(ev.ag));
        if (ev && ev.ch) chSet.add(Core.formatChId(ev.ch));
      });
    });

    const ags = Array.from(agSet).sort(compareNatural);
    const curAg = (agSel && agSel.value) || "ALL";
    if (agSel) {
      const nextSig = ags.join("|");
      if (!liveTickOnly || agSel.getAttribute("data-optsig") !== nextSig) {
        agSel.setAttribute("data-optsig", nextSig);
        agSel.innerHTML = `<option value="ALL">All Gauges</option>` + ags.map((a) => `<option value="${a}">${a}</option>`).join("");
        agSel.value = ags.includes(curAg) ? curAg : "ALL";
        syncCustomSelect("idleLogFilterAg");
      }
    }

    const activeAg = (agSel && agSel.value) || "ALL";
    stationConfigs.forEach((s) => {
      if (activeAg === "ALL" || s.ag === activeAg) chSet.add(s.ch);
    });
    const chs = Array.from(chSet).sort(compareNatural);
    const curCh = (chSel && chSel.value) || "ALL";
    if (chSel) {
      const nextSig = chs.join("|");
      if (!liveTickOnly || chSel.getAttribute("data-optsig") !== nextSig) {
        chSel.setAttribute("data-optsig", nextSig);
        chSel.innerHTML = `<option value="ALL">All Channels</option>` + chs.map((c) => `<option value="${c}">${c}</option>`).join("");
        chSel.value = chs.includes(curCh) ? curCh : "ALL";
        syncCustomSelect("idleLogFilterCh");
      }
    }

    const activeShifts = Core.getActiveShifts(State.shift);
    const isGenShift = activeShifts.length <= 1 || !!(State.shift && (State.shift.preset === "general" || State.shift.preset === "1_shift"));
    const shiftCodes = isGenShift ? ["GS"] : activeShifts.map((_, i) => `S${i + 1}`);
    if (shSel) {
      const nextSig = shiftCodes.join("|");
      const curSh = shSel.value || "ALL";
      if (!liveTickOnly || shSel.getAttribute("data-optsig") !== nextSig) {
        shSel.setAttribute("data-optsig", nextSig);
        shSel.innerHTML = `<option value="ALL">All Shifts</option>` + activeShifts.map((sh, i) => {
          const code = isGenShift ? "GS" : `S${i + 1}`;
          return `<option value="${code}">${code} (${Core.escapeHtml(sh.start)}–${Core.escapeHtml(sh.end)})</option>`;
        }).join("");
        shSel.value = shiftCodes.includes(curSh) ? curSh : "ALL";
        syncCustomSelect("idleLogFilterShift");
      }
    }
    if (stSel && !liveTickOnly) syncCustomSelect("idleLogFilterStatus");

    const fromIso = (fromEl && fromEl.value) || todayIso;
    const toIso = (toEl && toEl.value) || todayIso;
    const fAg = (agSel && agSel.value) || "ALL";
    const fCh = (chSel && chSel.value) || "ALL";
    const fShift = (shSel && shSel.value) || "ALL";
    const fStatus = (stSel && stSel.value) || "ALL";

    const report = Core.computeHistoricalIdleReport({
      fromIso,
      toIso,
      measurements: State.measurements,
      stationList: stationConfigs,
      shiftCfg: State.shift,
      calendarCfg: State.calendar,
      storedLogsByDate: State.idleLogs,
      nowMs
    });

    const filteredEvents = report.events.filter((ev) => {
      if (fAg !== "ALL" && ev.ag !== fAg) return false;
      if (fCh !== "ALL" && ev.ch !== fCh) return false;
      if (fShift !== "ALL" && ev.shiftCode !== fShift) return false;
      if (fStatus === "LIVE" && !ev.isLive) return false;
      if (fStatus === "COMPLETED" && ev.isLive) return false;
      return true;
    });

    State.idleLogFiltered = filteredEvents;

    // Summary metrics
    let totalMs = 0;
    let liveCount = 0;
    let completedCount = 0;
    let longestEv = null;
    const agUnits = new Set();
    const stUnits = new Set();
    const byStationMap = {};

    const liveEvalMap = {};
    const { results: liveResults } = evaluateAllStationsStatus();
    liveResults.forEach((r) => { liveEvalMap[`${r.ag}|${r.ch}`] = r; });

    filteredEvents.forEach((ev) => {
      totalMs += ev.durationMs;
      if (ev.isLive) liveCount++; else completedCount++;
      agUnits.add(ev.ag);
      stUnits.add(`${ev.ag}|${ev.ch}`);
      if (!longestEv || ev.durationMs > longestEv.durationMs) longestEv = ev;

      const sk = `${ev.ag}|${ev.ch}`;
      if (!byStationMap[sk]) {
        byStationMap[sk] = {
          ag: ev.ag,
          ch: ev.ch,
          cnc: ev.cnc || "--",
          limitMins: ev.limitMins,
          stops: 0,
          totalMs: 0,
          longestMs: 0,
          firstStartMs: ev.idleStartMs,
          lastEndMs: ev.idleEndMs,
          hasLive: false
        };
      }
      const st = byStationMap[sk];
      st.stops += 1;
      st.totalMs += ev.durationMs;
      if (ev.durationMs > st.longestMs) st.longestMs = ev.durationMs;
      if (ev.idleStartMs < st.firstStartMs) st.firstStartMs = ev.idleStartMs;
      if (ev.idleEndMs > st.lastEndMs) st.lastEndMs = ev.idleEndMs;
      if (ev.isLive) st.hasLive = true;
    });

    const stationSummary = Object.values(byStationMap).sort((a, b) => {
      if (b.totalMs !== a.totalMs) return b.totalMs - a.totalMs;
      return compareNatural(`${a.ag}|${a.ch}`, `${b.ag}|${b.ch}`);
    });
    State.idleLogStationSummary = stationSummary;

    const avgMs = filteredEvents.length > 0 ? Math.round(totalMs / filteredEvents.length) : 0;
    if ($("idleLogKpiTotalTime")) $("idleLogKpiTotalTime").textContent = Core.formatDurationFull(totalMs);
    if ($("idleLogKpiTotalSub")) {
      $("idleLogKpiTotalSub").textContent = filteredEvents.length > 0
        ? `Avg ${Core.formatDurationFull(avgMs)} / stop`
        : "No inactivity in selected range";
    }
    if ($("idleLogKpiAgCh")) $("idleLogKpiAgCh").textContent = `${agUnits.size} AG · ${stUnits.size} CH`;
    if ($("idleLogKpiAgChSub")) $("idleLogKpiAgChSub").textContent = `${liveCount} station(s) live inactive now`;
    if ($("idleLogKpiEvents")) $("idleLogKpiEvents").textContent = String(filteredEvents.length);
    if ($("idleLogKpiEventsSub")) $("idleLogKpiEventsSub").textContent = `${completedCount} completed · ${liveCount} ongoing`;
    if ($("idleLogKpiLongest")) $("idleLogKpiLongest").textContent = longestEv ? Core.formatDurationFull(longestEv.durationMs) : "0s";
    if ($("idleLogKpiLongestSub")) {
      $("idleLogKpiLongestSub").textContent = longestEv
        ? `${longestEv.ag} · ${longestEv.ch} (${longestEv.date} · ${longestEv.shiftCode})`
        : "--";
    }

    const rangeText = report.fromIso === report.toIso
      ? (report.fromIso === todayIso ? `Today (${Core.formatIsoToDmy(report.fromIso)})` : Core.formatIsoToDmy(report.fromIso))
      : `${Core.formatIsoToDmy(report.fromIso)} → ${Core.formatIsoToDmy(report.toIso)}`;
    if ($("idleLogRangeBadge")) $("idleLogRangeBadge").textContent = rangeText;

    // Render Station-Wise Summary Table
    const stBody = $("idleLogStationSummaryBody");
    if (stBody) {
      if (stationSummary.length === 0) {
        stBody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:20px; color:var(--text-400);">No station inactivity recorded for ${Core.escapeHtml(rangeText)}.</td></tr>`;
      } else {
        const multiDay = report.fromIso !== report.toIso;
        stBody.innerHTML = stationSummary.map((st) => {
          const lr = liveEvalMap[`${st.ag}|${st.ch}`];
          let liveBadge = `<span class="badge badge-accept">Active</span>`;
          if (lr) {
            if (!lr.opSt.operational) liveBadge = `<span class="badge badge-nonop">Non-Op</span>`;
            else if (lr.evalSt.isClosed) liveBadge = `<span class="badge badge-nonop">Closed</span>`;
            else if (lr.evalSt.offShift) liveBadge = `<span class="badge badge-nonop">Off-Shift</span>`;
            else if (lr.evalSt.onBreak) liveBadge = `<span class="badge badge-rework">On Break</span>`;
            else if (lr.evalSt.isIdle) liveBadge = `<span class="badge badge-idle">Live Idle ${Core.formatDuration(lr.evalSt.idleMs)}</span>`;
          }
          const fStr = multiDay ? `${Core.formatIsoToDmy(Core.getTodayIso(st.firstStartMs)).slice(0, 5)} ${Core.formatTimeHms(st.firstStartMs)}` : Core.formatTimeHms(st.firstStartMs);
          const lStr = st.hasLive ? `Live (${Core.formatTimeHms(st.lastEndMs)})` : (multiDay ? `${Core.formatIsoToDmy(Core.getTodayIso(st.lastEndMs)).slice(0, 5)} ${Core.formatTimeHms(st.lastEndMs)}` : Core.formatTimeHms(st.lastEndMs));
          const isFocused = fAg === st.ag && fCh === st.ch;
          return `<tr>
            <td><span class="badge badge-ag">${st.ag}</span> <span class="badge badge-ch">${st.ch}</span></td>
            <td>${Core.escapeHtml(resolveMachineName(st.cnc))}</td>
            <td class="mono">${st.limitMins}m</td>
            <td class="mono" style="font-weight:700;">${st.stops}</td>
            <td class="mono" style="font-weight:800; color:var(--cherry);">${Core.formatDurationFull(st.totalMs)}</td>
            <td class="mono" style="font-weight:700; color:var(--amber);">${Core.formatDurationFull(st.longestMs)}</td>
            <td class="mono">${Core.escapeHtml(fStr)} → ${Core.escapeHtml(lStr)}</td>
            <td>${liveBadge}</td>
            <td style="text-align:right;">
              <button type="button" class="btn btn-sm idle-st-focus-btn ${isFocused ? "is-active" : ""}" data-fag="${st.ag}" data-fch="${st.ch}">${isFocused ? "Show All" : "Filter"}</button>
            </td>
          </tr>`;
        }).join("");

        stBody.querySelectorAll(".idle-st-focus-btn").forEach((btn) => {
          btn.addEventListener("click", () => {
            const fag = btn.getAttribute("data-fag");
            const fch = btn.getAttribute("data-fch");
            if (agSel && chSel) {
              if (agSel.value === fag && chSel.value === fch) {
                agSel.value = "ALL";
                chSel.value = "ALL";
              } else {
                agSel.value = fag;
                chSel.value = fch;
              }
              renderIdleLogTab(false);
            }
          });
        });
      }
    }

    // Render Detailed From -> To Timeline Table
    const tbody = $("idleLogTableBody");
    if (tbody) {
      if (filteredEvents.length === 0) {
        tbody.innerHTML = `<tr><td colspan="11" style="text-align:center; padding:22px; color:var(--text-400);">No inactivity intervals recorded for the selected filters.</td></tr>`;
      } else {
        tbody.innerHTML = filteredEvents.map((ev, idx) => {
          const fromHms = Core.formatTimeHms(ev.idleStartMs);
          const toHms = ev.isLive ? `Live (${Core.formatTimeHms(ev.idleEndMs)})` : Core.formatTimeHms(ev.idleEndMs);
          const refHms = Core.formatTimeHms(ev.lastActivityMs);
          let stBadge = `<span class="badge badge-rework">${Core.escapeHtml(ev.endReason || "Resumed")}</span>`;
          if (ev.isLive) stBadge = `<span class="badge badge-idle">● Live Inactive</span>`;
          else if (ev.endReason === "Resumed") stBadge = `<span class="badge badge-accept">Resumed</span>`;
          else if (ev.endReason === "Shift Ended" || ev.endReason === "Break Start") stBadge = `<span class="badge badge-nonop">${Core.escapeHtml(ev.endReason)}</span>`;

          return `<tr class="${ev.isLive ? "row-editing" : ""}">
            <td class="mono">${idx + 1}</td>
            <td class="mono">${Core.escapeHtml(ev.date)}</td>
            <td style="white-space:nowrap;"><span class="badge badge-ag">${ev.ag}</span> <span class="badge badge-ch">${ev.ch}</span></td>
            <td>${Core.escapeHtml(resolveMachineName(ev.cnc))}</td>
            <td><span class="badge badge-rework">${Core.escapeHtml(ev.shiftCode)}</span></td>
            <td class="mono">${ev.limitMins}m</td>
            <td class="mono" style="font-size:11.5px; color:var(--text-600);">${refHms} <span style="color:var(--text-400);">(${Core.escapeHtml(ev.triggerType)})</span></td>
            <td class="mono" style="font-weight:800; color:var(--cherry);">${fromHms}</td>
            <td class="mono" style="font-weight:800; color:var(--text-900);">${Core.escapeHtml(toHms)}</td>
            <td class="mono" style="font-weight:800; color:var(--cherry);">${Core.formatDurationFull(ev.durationMs)}</td>
            <td>${stBadge}</td>
          </tr>`;
        }).join("");
      }
    }

    if ($("idleLogFooterSummary")) {
      $("idleLogFooterSummary").textContent = `Showing ${filteredEvents.length} inactivity period(s) · ${agUnits.size} AG · ${stUnits.size} CH · ${rangeText}`;
    }
    if ($("idleLogFooterDuration")) {
      $("idleLogFooterDuration").textContent = `Total Inactive: ${Core.formatDurationFull(totalMs)}`;
    }

    // Light throttled Cloud backup of daily inactivity history
    syncIdleLogsToCloud(false);
  }

  function exportIdleLogCsv() {
    const rows = State.idleLogFiltered || [];
    if (rows.length === 0) { showToast("No inactivity records to export.", "err"); return; }
    const header = ["S.No", "Date", "Air Gauge", "Channel", "Machine", "Shift", "Limit (Min)", "Last Reading / Ref Time", "Trigger", "Inactive From", "Inactive To", "Inactive Duration", "Duration (Seconds)", "Status"];
    const lines = [header.map((h) => `"${h}"`).join(",")];
    rows.forEach((ev, idx) => {
      const vals = [
        idx + 1,
        ev.date,
        ev.ag,
        ev.ch,
        resolveMachineName(ev.cnc),
        ev.shiftCode,
        ev.limitMins,
        Core.formatTimeHms(ev.lastActivityMs),
        ev.triggerType || "Last Reading",
        Core.formatTimeHms(ev.idleStartMs),
        ev.isLive ? `Live (${Core.formatTimeHms(ev.idleEndMs)})` : Core.formatTimeHms(ev.idleEndMs),
        Core.formatDurationFull(ev.durationMs),
        Math.round((ev.durationMs || 0) / 1000),
        ev.isLive ? "Live Inactive" : (ev.endReason || "Completed")
      ];
      lines.push(vals.map((v) => `"${String(v == null ? "" : v).replace(/"/g, '""')}"`).join(","));
    });
    const fromIso = ($("idleLogFromDate") && $("idleLogFromDate").value) || Core.getTodayIso();
    const toIso = ($("idleLogToDate") && $("idleLogToDate").value) || fromIso;
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `Cherry_Inactivity_Report_${fromIso}_to_${toIso}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showToast(`Exported ${rows.length} inactivity record(s) to CSV`, "ok");
  }

  function printIdleLogPdf() {
    const rows = State.idleLogFiltered || [];
    const stRows = State.idleLogStationSummary || [];
    const org = (State.auth.organization && State.auth.organization.name) || "Cherry Precision Products";
    const totalMs = rows.reduce((s, r) => s + (r.durationMs || 0), 0);
    const agCnt = new Set(rows.map((r) => r.ag)).size;
    const chCnt = new Set(rows.map((r) => `${r.ag}|${r.ch}`)).size;
    const fromIso = ($("idleLogFromDate") && $("idleLogFromDate").value) || Core.getTodayIso();
    const toIso = ($("idleLogToDate") && $("idleLogToDate").value) || fromIso;
    const area = $("printableReportArea");
    if (!area) return;

    area.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #E11D48; padding-bottom:10px; margin-bottom:14px;">
        <img src="assets/cherry_full_logo.png" style="height:42px;" />
        <div style="text-align:right;">
          <h2 style="margin:0; font-size:18px;">STATION INACTIVITY REPORT</h2>
          <div style="font-size:11px; color:#475569;">${Core.escapeHtml(org)} · Period: ${Core.formatIsoToDmy(fromIso)} to ${Core.formatIsoToDmy(toIso)} · Generated ${new Date().toLocaleString()}</div>
        </div>
      </div>
      <div style="display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-bottom:14px; font-size:12px;">
        <div style="border:1px solid #FECDD3; background:#FFF1F2; color:#BE123C; padding:8px; border-radius:8px;"><b>Total Inactive Time:</b><br/>${Core.formatDurationFull(totalMs)}</div>
        <div style="border:1px solid #CBD5E1; padding:8px; border-radius:8px;"><b>Inactive AG &amp; CH:</b><br/>${agCnt} AG · ${chCnt} CH</div>
        <div style="border:1px solid #CBD5E1; padding:8px; border-radius:8px;"><b>Total Incidents:</b><br/>${rows.length}</div>
        <div style="border:1px solid #FDE68A; background:#FFFBEB; color:#B45309; padding:8px; border-radius:8px;"><b>Longest Stop:</b><br/>${rows.length ? Core.formatDurationFull(Math.max(...rows.map((r) => r.durationMs || 0))) : "0s"}</div>
      </div>
      <h3 style="margin:0 0 6px; font-size:13px;">Station-Wise Summary</h3>
      <table style="width:100%; border-collapse:collapse; font-size:10.5px; margin-bottom:14px;">
        <thead><tr style="background:#F1F5F9;">
          <th style="border:1px solid #CBD5E1; padding:5px;">Station</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Machine</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Limit</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Stops</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Total Inactive Time</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Longest Stop</th>
        </tr></thead>
        <tbody>
          ${stRows.map((st) => `<tr>
            <td style="border:1px solid #E2E8F0; padding:4px;"><b>${st.ag} · ${st.ch}</b></td>
            <td style="border:1px solid #E2E8F0; padding:4px;">${Core.escapeHtml(resolveMachineName(st.cnc))}</td>
            <td style="border:1px solid #E2E8F0; padding:4px;">${st.limitMins}m</td>
            <td style="border:1px solid #E2E8F0; padding:4px;">${st.stops}</td>
            <td style="border:1px solid #E2E8F0; padding:4px;"><b>${Core.formatDurationFull(st.totalMs)}</b></td>
            <td style="border:1px solid #E2E8F0; padding:4px;">${Core.formatDurationFull(st.longestMs)}</td>
          </tr>`).join("")}
        </tbody>
      </table>
      <h3 style="margin:0 0 6px; font-size:13px;">Detailed Inactivity Timeline (From → To Time)</h3>
      <table style="width:100%; border-collapse:collapse; font-size:10.5px;">
        <thead><tr style="background:#F1F5F9;">
          <th style="border:1px solid #CBD5E1; padding:5px;">#</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Date</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">AG · CH</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Machine</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Shift</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Last Ref</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Inactive From</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Inactive To</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Duration</th>
          <th style="border:1px solid #CBD5E1; padding:5px;">Status</th>
        </tr></thead>
        <tbody>
          ${rows.map((ev, idx) => `<tr>
            <td style="border:1px solid #E2E8F0; padding:4px;">${idx + 1}</td>
            <td style="border:1px solid #E2E8F0; padding:4px;">${Core.escapeHtml(ev.date)}</td>
            <td style="border:1px solid #E2E8F0; padding:4px;">${ev.ag} · ${ev.ch}</td>
            <td style="border:1px solid #E2E8F0; padding:4px;">${Core.escapeHtml(resolveMachineName(ev.cnc))}</td>
            <td style="border:1px solid #E2E8F0; padding:4px;">${Core.escapeHtml(ev.shiftCode)}</td>
            <td style="border:1px solid #E2E8F0; padding:4px;">${Core.formatTimeHms(ev.lastActivityMs)}</td>
            <td style="border:1px solid #E2E8F0; padding:4px;"><b>${Core.formatTimeHms(ev.idleStartMs)}</b></td>
            <td style="border:1px solid #E2E8F0; padding:4px;"><b>${ev.isLive ? `Live (${Core.formatTimeHms(ev.idleEndMs)})` : Core.formatTimeHms(ev.idleEndMs)}</b></td>
            <td style="border:1px solid #E2E8F0; padding:4px;"><b>${Core.formatDurationFull(ev.durationMs)}</b></td>
            <td style="border:1px solid #E2E8F0; padding:4px;">${ev.isLive ? "Live Inactive" : Core.escapeHtml(ev.endReason || "Resumed")}</td>
          </tr>`).join("")}
        </tbody>
      </table>
    `;
    setTimeout(() => window.print(), 120);
  }

  // --- 7.5–7.10 Plant Masters (Air Gauges, Machines, Items, Processes, Operators, Customers) ---
  function renderSimpleMaster(tbodyId, dict, cols, onEdit, onDelete, editingKey) {
    const tbody = $(tbodyId);
    if (!tbody) return;
    const keys = sortMasterKeys(dict);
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

  function syncDateRangeLabelPair(fromInputId, toInputId, fromLblId, toLblId, emptyText) {
    const syncOne = (inId, lblId) => {
      const val = $(inId) ? String($(inId).value || "").trim() : "";
      const lbl = $(lblId);
      if (!lbl) return;
      if (val && /^\d{4}-\d{2}-\d{2}$/.test(val)) {
        const p = val.split("-");
        lbl.textContent = `${p[2]}-${p[1]}-${p[0]}`;
        lbl.style.color = "var(--text-900)";
        lbl.style.fontWeight = "700";
      } else {
        lbl.textContent = emptyText || "All Dates";
        lbl.style.color = "var(--text-600)";
        lbl.style.fontWeight = "600";
      }
    };
    syncOne(fromInputId, fromLblId);
    syncOne(toInputId, toLblId);
  }

  function syncReportDatePickerLabels() {
    syncDateRangeLabelPair("repFromDate", "repToDate", "lblRepFromDate", "lblRepToDate", "All Dates");
  }

  function syncIdleLogDatePickerLabels() {
    syncDateRangeLabelPair("idleLogFromDate", "idleLogToDate", "lblIdleLogFromDate", "lblIdleLogToDate", "Today");
  }

  function syncCalendarDatePickerLabels() {
    syncDateRangeLabelPair("plantCloseDateInput", "holidayDateInput", "lblPlantCloseDate", "lblHolidayDate", "Select Date");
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
    document.querySelectorAll(".settings-tab-pill").forEach((btn) => {
      btn.addEventListener("click", () => switchSettingsTab(btn.getAttribute("data-stab")));
    });
    document.querySelectorAll("[data-stab-jump]").forEach((btn) => {
      btn.addEventListener("click", () => switchSettingsTab(btn.getAttribute("data-stab-jump")));
    });

    // Live Data filters & export
    ["liveFilterAg", "liveFilterStatus"].forEach((id) => $(id).addEventListener("change", renderLiveDataView));
    $("liveSearchInput").addEventListener("input", renderLiveDataView);
    $("liveExportCsvBtn").addEventListener("click", () => {
      const exportList = Array.isArray(State.liveFilteredRows)
        ? State.liveFilteredRows
        : Core.getTodayShiftBuckets(State.measurements, State.shift, Core.getTodayIso()).allRows;
      exportRowsToCsv(exportList, `Cherry_Live_Data_${Core.getTodayIso()}.csv`);
    });

    // Run Chart controls (2-col grid default + scrollback + fullscreen inspection)
    $("btnAddRunChart").addEventListener("click", () => {
      if (!Array.isArray(State.runChartPanels)) State.runChartPanels = [];
      const pairs = getAllDetectedStationPairs();
      const nextPair = pairs[State.runChartPanels.length % Math.max(1, pairs.length)] || { ag: "", ch: "" };
      State.runChartPanels.push({ ag: nextPair.ag, ch: nextPair.ch, start: 0, autoFollow: true });
      persistRunChartPanels();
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
      const todayIso = Core.getTodayIso();
      $("repFromDate").value = todayIso; $("repToDate").value = todayIso;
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

    // Report Delete Selected + Admin Password Verification
    let pendingRepDeleteIds = [];
    let repDeleteBusy = false;

    function setRepDeleteError(msg) {
      const errEl = $("repDeleteAuthErr");
      if (!errEl) return;
      errEl.textContent = msg || "";
      errEl.style.display = msg ? "" : "none";
    }

    function resetRepDeletePasswordField() {
      const inp = $("repDeletePassInput");
      if (!inp) return;
      inp.value = "";
      if (inp.type !== "password") {
        const eyeBtn = document.querySelector('.pw-eye-btn[data-eye-target="repDeletePassInput"]');
        if (eyeBtn) eyeBtn.click();
        else inp.type = "password";
      }
    }

    function closeReportDeleteModal() {
      if (repDeleteBusy) return;
      pendingRepDeleteIds = [];
      resetRepDeletePasswordField();
      setRepDeleteError("");
      if ($("repDeleteAuthModal")) $("repDeleteAuthModal").classList.remove("active");
    }

    function openReportDeleteModal() {
      const rows = State.reportFiltered || [];
      if (rows.length === 0) {
        showToast("No records available to delete.", "err");
        return;
      }
      const visibleIds = new Set(rows.map((r) => r.id));
      const targetIds = Array.from(State.reportSelectedIds || []).filter((id) => visibleIds.has(id));
      if (targetIds.length === 0) {
        showToast("Tick at least one row (or use the Select All checkbox) to delete.", "err");
        return;
      }
      if (!State.user || String(State.user.role || "").toLowerCase() !== "admin") {
        showToast("Admin login is required to delete database records.", "err");
        return;
      }

      pendingRepDeleteIds = targetIds;
      if ($("repDeleteCountText")) $("repDeleteCountText").textContent = String(targetIds.length);
      if ($("repDeleteAdminLabel")) {
        $("repDeleteAdminLabel").textContent = State.user.email || State.user.fullName || "Admin";
      }
      resetRepDeletePasswordField();
      setRepDeleteError("");
      if ($("repDeleteConfirmBtn")) {
        $("repDeleteConfirmBtn").disabled = false;
        $("repDeleteConfirmBtn").textContent = "Verify & Delete";
      }
      if ($("repDeleteAuthModal")) $("repDeleteAuthModal").classList.add("active");
      setTimeout(() => { if ($("repDeletePassInput")) $("repDeletePassInput").focus(); }, 40);
    }

    async function verifyAdminDeletePassword(enteredPass) {
      const pass = String(enteredPass || "");
      if (!pass) return false;
      try {
        if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase && window.CHERRY_PC_CLOUD.auth.readAll) {
          const fresh = await window.CHERRY_PC_CLOUD.auth.readAll();
          if (fresh) window.onCloudAuthSnapshot(fresh);
        }
      } catch (e) {}

      const matchesAcc = (acc) => {
        if (!acc || String(acc.role || "admin").toLowerCase() !== "admin") return false;
        if (acc.passwordHash) {
          return String(acc.passwordHash) === hashAuthPassword(acc.email || "", pass);
        }
        return String(acc.password || "") === pass;
      };

      const userEmail = State.user && State.user.email ? normalizeAuthEmail(State.user.email) : "";
      const currentAcc = userEmail ? findAccountByEmail(userEmail) : null;
      if (currentAcc) {
        return matchesAcc(currentAcc);
      }

      const allAccs = Object.values((State.auth && State.auth.accounts) || {});
      if (allAccs.length > 0) {
        return allAccs.some(matchesAcc);
      }
      return pass === ADMIN_PASSKEY;
    }

    if ($("repDeleteBtn")) $("repDeleteBtn").addEventListener("click", openReportDeleteModal);
    if ($("repDeleteCloseBtn")) $("repDeleteCloseBtn").addEventListener("click", closeReportDeleteModal);
    if ($("repDeleteCancelBtn")) $("repDeleteCancelBtn").addEventListener("click", closeReportDeleteModal);
    if ($("repDeleteAuthModal")) {
      $("repDeleteAuthModal").addEventListener("click", (e) => {
        if (e.target === $("repDeleteAuthModal")) closeReportDeleteModal();
      });
    }
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && $("repDeleteAuthModal") && $("repDeleteAuthModal").classList.contains("active")) {
        closeReportDeleteModal();
      }
    });
    if ($("repDeleteAuthForm")) {
      $("repDeleteAuthForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        if (repDeleteBusy) return;
        const pass = $("repDeletePassInput") ? $("repDeletePassInput").value : "";
        if (!pass) {
          setRepDeleteError("Please enter your Admin password.");
          if ($("repDeletePassInput")) $("repDeletePassInput").focus();
          return;
        }
        if (pendingRepDeleteIds.length === 0) {
          closeReportDeleteModal();
          return;
        }

        repDeleteBusy = true;
        setRepDeleteError("");
        const confirmBtn = $("repDeleteConfirmBtn");
        if (confirmBtn) {
          confirmBtn.disabled = true;
          confirmBtn.textContent = "Verifying...";
        }

        try {
          const valid = await verifyAdminDeletePassword(pass);
          if (!valid) {
            setRepDeleteError("Incorrect Admin password. Records were not deleted.");
            if ($("repDeletePassInput")) {
              $("repDeletePassInput").focus();
              $("repDeletePassInput").select();
            }
            return;
          }

          if (confirmBtn) confirmBtn.textContent = "Deleting...";
          const idsToDelete = pendingRepDeleteIds.slice();
          const deleteSet = new Set(idsToDelete);

          if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase && window.CHERRY_PC_CLOUD.measurements.deleteByIds) {
            await window.CHERRY_PC_CLOUD.measurements.deleteByIds(idsToDelete);
          }

          State.measurements = (State.measurements || []).filter((m) => !deleteSet.has(m.id));
          idsToDelete.forEach((id) => {
            if (State.reportSelectedIds) State.reportSelectedIds.delete(id);
            if (State.recordLiveArrivalMs) delete State.recordLiveArrivalMs[id];
          });
          if (State.measurements.length === 0) {
            State.stationActivityMap = {};
            syncStationActivityToCloud(true);
          }

          rebuildFleetFromMeasurements();
          rebuildTodayIdleLogsInCloud();
          rebuildAlerts();
          repDeleteBusy = false;
          closeReportDeleteModal();
          refreshAllVisibleViews();
          showToast(`Deleted ${idsToDelete.length} record(s) permanently from database.`, "ok");
        } catch (err) {
          setRepDeleteError(`Database delete failed: ${err && err.message ? err.message : err}`);
        } finally {
          repDeleteBusy = false;
          if (confirmBtn) {
            confirmBtn.disabled = false;
            confirmBtn.textContent = "Verify & Delete";
          }
        }
      });
    }

    $("repSelectAllChk").addEventListener("change", (e) => {
      const rows = State.reportFiltered || [];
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

      const nomKey = nom.toFixed(4);
      const key = `${ag}|${ch}|${nomKey}`;
      const oldKey = State.csEditingKey;
      if (oldKey && oldKey !== key) {
        delete State.tolerances[oldKey];
        delete State.componentSetup[oldKey];
      }
      State.tolerances[key] = {
        nominal: nomKey,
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
        nominal: nomKey,
        utl: usl.toFixed(4),
        ltl: lsl.toFixed(4),
        compType: State.csFeatureType,
        item_code: itemCode,
        item_name: itemCode && State.items[itemCode] ? State.items[itemCode].name : "",
        customer_code: custCode,
        customer_name: custCode && State.customers[custCode] ? State.customers[custCode].name : "",
        machine_id: machId
      };
      if (window.CHERRY_PC_CLOUD && window.CHERRY_PC_CLOUD.isFirebase) {
        window.CHERRY_PC_CLOUD.config.writeTolerances(State.tolerances);
        window.CHERRY_PC_CLOUD.config.writeComponentSetup(State.componentSetup);
      }
      reclassifyAllMeasurements();
      clearComponentSetupInputs();
      renderComponentSetupTab();
      showToast(`Saved & synced ${ag} · ${ch} (${nomKey} mm) to Cloud!`, "ok");
    });

    // Idle Time controls
    $("idleAgSelect").addEventListener("change", renderIdleTimeTab);
    $("idleChSelect").addEventListener("change", () => {
      const ag = $("idleAgSelect").value, ch = $("idleChSelect").value;
      if (ag && ch) {
        const mins = getStationIdleLimit(ag, ch).idleMinutes;
        $("idleMinsInput").value = String(mins);
        syncIdlePresetChips(mins);
      }
      syncIdleTimeSelects();
    });
    $("idleMinsInput").addEventListener("input", () => {
      syncIdlePresetChips($("idleMinsInput").value);
    });
    document.querySelectorAll("[data-idlepreset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = btn.getAttribute("data-idlepreset");
        $("idleMinsInput").value = val;
        syncIdlePresetChips(val);
      });
    });
    $("idleSaveLimitBtn").addEventListener("click", () => {
      const ag = $("idleAgSelect").value, ch = $("idleChSelect").value;
      const mins = Math.max(1, Math.min(180, parseInt($("idleMinsInput").value, 10) || 10));
      if (!ag || !ch) { showToast("Select a detected Air Gauge and Channel.", "err"); return; }
      if (!State.idle.stations) State.idle.stations = {};
      if (!State.idle.operationalGrace) State.idle.operationalGrace = {};
      const stKey = `${ag}|${ch}`;
      State.idle.stations[stKey] = { idleMinutes: mins };
      if (State.idle.operationalGrace && State.idle.operationalGrace[stKey]) {
        delete State.idle.operationalGrace[stKey];
      }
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
        const closeDateInput = $("plantCloseDateInput");
        if (closeDateInput && !closeDateInput.value) closeDateInput.value = Core.getTodayIso();
        persistCalendarConfig();
        renderPlantCalendarTab();
        showToast(`Plant marked CLOSED: ${reason}`, "warn");
      });
    }
    if ($("savePlantCloseBtn")) {
      $("savePlantCloseBtn").addEventListener("click", () => {
        if (!State.calendar) State.calendar = {};
        const reasonInput = $("plantCloseReasonInput");
        const dateInput = $("plantCloseDateInput");
        const reason = (reasonInput && reasonInput.value.trim()) || "Plant Closed (Emergency / Leave)";
        const date = (dateInput && dateInput.value) || "";
        if (!date) { showToast("Select a valid leave date.", "err"); return; }
        State.calendar.plant_status_override = { is_closed: true, reason };
        if (!Array.isArray(State.calendar.holidays)) State.calendar.holidays = [];
        const existing = State.calendar.holidays.find((h) => h && h.date === date);
        if (existing) {
          existing.name = reason;
        } else {
          State.calendar.holidays.push({ id: `hol_${Date.now()}`, date, name: reason });
        }
        persistCalendarConfig();
        renderPlantCalendarTab();
        showToast(`Saved "${reason}" (${date}) to Declared Holidays!`, "ok");
      });
    }
    if ($("plantCloseReasonInput")) {
      $("plantCloseReasonInput").addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          if ($("savePlantCloseBtn")) $("savePlantCloseBtn").click();
        }
      });
    }
    const applyWorkingDaysPreset = (presetMap) => {
      if (!State.calendar) State.calendar = {};
      State.calendar.working_days = Object.assign({}, presetMap);
      renderPlantCalendarTab();
    };
    if ($("presetMonSat")) {
      $("presetMonSat").addEventListener("click", () => applyWorkingDaysPreset({ mon: true, tue: true, wed: true, thu: true, fri: true, sat: true, sun: false }));
    }
    if ($("presetMonFri")) {
      $("presetMonFri").addEventListener("click", () => applyWorkingDaysPreset({ mon: true, tue: true, wed: true, thu: true, fri: true, sat: false, sun: false }));
    }
    if ($("presetAllDays")) {
      $("presetAllDays").addEventListener("click", () => applyWorkingDaysPreset({ mon: true, tue: true, wed: true, thu: true, fri: true, sat: true, sun: true }));
    }
    ["mon", "tue", "wed", "thu", "fri", "sat", "sun"].forEach((d) => {
      const chk = $("calDay_" + d);
      if (chk) {
        chk.addEventListener("change", () => {
          if (!State.calendar) State.calendar = {};
          if (!State.calendar.working_days) State.calendar.working_days = {};
          State.calendar.working_days[d] = !!chk.checked;
          renderPlantCalendarTab();
        });
      }
    });
    if ($("btnPlantCloseDate")) {
      $("btnPlantCloseDate").addEventListener("click", () => {
        openPcDatePicker("EMERGENCY / LEAVE DATE", $("plantCloseDateInput").value, (iso) => {
          $("plantCloseDateInput").value = iso || "";
          syncCalendarDatePickerLabels();
        });
      });
    }
    if ($("btnHolidayDate")) {
      $("btnHolidayDate").addEventListener("click", () => {
        openPcDatePicker("COMPANY HOLIDAY DATE", $("holidayDateInput").value, (iso) => {
          $("holidayDateInput").value = iso || "";
          syncCalendarDatePickerLabels();
        });
      });
    }
    document.querySelectorAll("[data-holpreset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [name, date] = btn.getAttribute("data-holpreset").split("|");
        if ($("holidayNameInput")) $("holidayNameInput").value = name;
        if ($("holidayDateInput")) $("holidayDateInput").value = date;
        syncCalendarDatePickerLabels();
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

    $("idleLogRefreshBtn").addEventListener("click", () => renderIdleLogTab(false));
    if ($("idleLogSaveBtn")) {
      $("idleLogSaveBtn").addEventListener("click", () => {
        const saved = syncIdleLogsToCloud(true);
        renderIdleLogTab(false);
        showToast(saved > 0 ? `Saved ${saved} day(s) of inactivity logs to Cloud!` : "Inactivity report is already up to date in Cloud.", "ok");
      });
    }
    if ($("idleLogCsvBtn")) $("idleLogCsvBtn").addEventListener("click", exportIdleLogCsv);
    if ($("idleLogPdfBtn")) $("idleLogPdfBtn").addEventListener("click", printIdleLogPdf);
    document.querySelectorAll("[data-idlelogpreset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        applyIdleLogPreset(btn.getAttribute("data-idlelogpreset"));
        renderIdleLogTab(false);
      });
    });
    if ($("btnIdleLogFromDate")) {
      $("btnIdleLogFromDate").addEventListener("click", () => {
        openPcDatePicker("INACTIVITY · FROM DATE", $("idleLogFromDate").value, (iso) => {
          $("idleLogFromDate").value = iso;
          State.idleLogPreset = "custom";
          syncIdleLogPresetButtons();
          syncIdleLogDatePickerLabels();
          renderIdleLogTab(false);
        });
      });
    }
    if ($("btnIdleLogToDate")) {
      $("btnIdleLogToDate").addEventListener("click", () => {
        openPcDatePicker("INACTIVITY · TO DATE", $("idleLogToDate").value, (iso) => {
          $("idleLogToDate").value = iso;
          State.idleLogPreset = "custom";
          syncIdleLogPresetButtons();
          syncIdleLogDatePickerLabels();
          renderIdleLogTab(false);
        });
      });
    }
    ["idleLogFilterAg", "idleLogFilterCh", "idleLogFilterShift", "idleLogFilterStatus"].forEach((id) => {
      if ($(id)) $(id).addEventListener("change", () => renderIdleLogTab(false));
    });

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
        renderIdleLogTab(true);
      }
    };
    tick();
    setInterval(tick, 1000);
  }

  function init() {
    setupAuthEvents();
    setupTimePickerModal();
    setupDatePickerModal();
    const defaultTodayIso = Core.getTodayIso();
    if ($("repFromDate") && !$("repFromDate").value) $("repFromDate").value = defaultTodayIso;
    if ($("repToDate") && !$("repToDate").value) $("repToDate").value = defaultTodayIso;
    syncReportDatePickerLabels();
    if ($("idleLogFromDate") && !$("idleLogFromDate").value) $("idleLogFromDate").value = defaultTodayIso;
    if ($("idleLogToDate") && !$("idleLogToDate").value) $("idleLogToDate").value = defaultTodayIso;
    syncIdleLogDatePickerLabels();
    syncCalendarDatePickerLabels();
    wireAllEvents();
    startClockAndIdleTicker();

    // Smooth splash completion
    setTimeout(() => { if ($("splashBarFill")) $("splashBarFill").style.width = "85%"; }, 150);
    setTimeout(() => {
      if ($("splashBarFill")) $("splashBarFill").style.width = "100%";
      if ($("pcSplash")) $("pcSplash").classList.add("hidden");
      if (!State.user || String(State.user.role || "").toLowerCase() !== "admin") {
        State.user = null;
        saveJson("CHERRY_PC_AUTH_SESSION", null);
        showAuthGate();
      } else {
        hideAuthGate();
      }
      refreshAllVisibleViews();
    }, 550);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
