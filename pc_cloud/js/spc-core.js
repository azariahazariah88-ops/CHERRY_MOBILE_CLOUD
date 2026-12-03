// ============================================================
// CHERRY SPC PC CLOUD — CORE MATH, USB PARSER, SHIFT/IDLE & CHARTS
// Matches CHERRY_SPC.py & Mobile Cloud App algorithms verbatim
// ============================================================

(function (global) {
  "use strict";

  const SPC_CONSTANTS = {
    2:  { d2: 1.128, A2: 1.880, D3: 0.000, D4: 3.267 },
    3:  { d2: 1.693, A2: 1.023, D3: 0.000, D4: 2.574 },
    4:  { d2: 2.059, A2: 0.729, D3: 0.000, D4: 2.282 },
    5:  { d2: 2.326, A2: 0.577, D3: 0.000, D4: 2.114 },
    6:  { d2: 2.534, A2: 0.483, D3: 0.000, D4: 2.004 },
    7:  { d2: 2.704, A2: 0.419, D3: 0.076, D4: 1.924 },
    8:  { d2: 2.847, A2: 0.373, D3: 0.136, D4: 1.864 },
    9:  { d2: 2.970, A2: 0.337, D3: 0.184, D4: 1.816 },
    10: { d2: 3.078, A2: 0.308, D3: 0.223, D4: 1.777 },
    25: { d2: 3.931, A2: 0.153, D3: 0.459, D4: 1.541 }
  };

  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatAgId(raw) {
    if (raw === null || raw === undefined) return "AG-01";
    const s = String(raw).trim().toUpperCase();
    if (!s || s === "ALL" || s === "GLOBAL") return s || "AG-01";
    const m = s.match(/(\d+)/);
    if (m) return "AG-" + String(parseInt(m[1], 10)).padStart(2, "0");
    return s.startsWith("AG-") ? s : "AG-" + s;
  }

  function formatChId(raw) {
    if (raw === null || raw === undefined) return "CH-01";
    const s = String(raw).trim().toUpperCase();
    if (!s || s === "ALL") return s || "CH-01";
    const m = s.match(/(\d+)/);
    if (m) return "CH-" + String(parseInt(m[1], 10)).padStart(2, "0");
    return s.startsWith("CH-") ? s : "CH-" + s;
  }

  function formatDuration(ms) {
    const totalSec = Math.max(0, Math.floor((ms || 0) / 1000));
    const h = Math.floor(totalSec / 3600);
    const m = Math.floor((totalSec % 3600) / 60);
    const s = totalSec % 60;
    if (h > 0) return `${h}h ${String(m).padStart(2, "0")}m`;
    if (m > 0) return `${m}m ${String(s).padStart(2, "0")}s`;
    return `${s}s`;
  }

  function formatDurationFull(ms) {
    const totalSec = Math.max(0, Math.floor((ms || 0) / 1000));
    const h = Math.floor(totalSec / 3600);
    const m = Math.floor((totalSec % 3600) / 60);
    const s = totalSec % 60;
    if (h > 0) return `${h}h ${String(m).padStart(2, "0")}m ${String(s).padStart(2, "0")}s`;
    if (m > 0) return `${m}m ${String(s).padStart(2, "0")}s`;
    return `${s}s`;
  }

  function formatTimeHms(ms) {
    if (!ms || isNaN(ms)) return "--:--:--";
    const dt = new Date(ms);
    return `${String(dt.getHours()).padStart(2, "0")}:${String(dt.getMinutes()).padStart(2, "0")}:${String(dt.getSeconds()).padStart(2, "0")}`;
  }

  function parseHmToMin(hm) {
    const parts = String(hm || "00:00").split(":");
    const h = Math.max(0, Math.min(23, parseInt(parts[0], 10) || 0));
    const m = Math.max(0, Math.min(59, parseInt(parts[1], 10) || 0));
    return h * 60 + m;
  }

  function parseDateStrToIso(dateStr) {
    const s = String(dateStr || "").trim();
    if (!s) return "";
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
    const m = s.match(/^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{2,4})$/);
    if (!m) return "";
    let d = parseInt(m[1], 10);
    let mo = parseInt(m[2], 10);
    let y = parseInt(m[3], 10);
    if (y < 100) y += 2000;
    return `${y}-${String(mo).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  }

  function formatIsoToDmy(iso) {
    if (!iso || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return "";
    const [y, m, d] = iso.split("-");
    return `${d}/${m}/${y}`;
  }

  function parseRecordMs(dateStr, timeStr, fallbackTs) {
    const iso = parseDateStrToIso(dateStr);
    if (iso) {
      const t = String(timeStr || "00:00:00").trim();
      const tm = t.match(/^(\d{1,2}):(\d{2})(?::(\d{2}))?/);
      const hh = tm ? String(parseInt(tm[1], 10)).padStart(2, "0") : "00";
      const mm = tm ? tm[2] : "00";
      const ss = tm && tm[3] ? tm[3] : "00";
      const dt = new Date(`${iso}T${hh}:${mm}:${ss}`);
      if (!isNaN(dt.getTime())) return dt.getTime();
    }
    return fallbackTs || Date.now();
  }

  function getTodayIso(nowMs) {
    const dt = new Date(nowMs || Date.now());
    return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
  }

  // ============================================================
  // CHERRY USB .TXT / .CSV PARSER (matches CHERRY_SPC.py verbatim)
  // ============================================================
  function parseCherryUsbFile(fileName, fileText) {
    const rows = [];
    const baseName = String(fileName || "").replace(/\.[^.]+$/, "");
    const ext = String(fileName || "").split(".").pop().toLowerCase();

    // CSV support
    if (ext === "csv") {
      const lines = String(fileText || "").replace(/^\uFEFF/, "").split(/\r?\n/).filter((l) => l.trim());
      if (lines.length < 2) return rows;
      const headers = lines[0].split(",").map((h) => h.replace(/^"|"$/g, "").trim().toLowerCase());
      const findCol = (names) => headers.findIndex((h) => names.some((n) => h.includes(n)));
      const iDate = findCol(["date"]);
      const iTime = findCol(["time"]);
      const iAg = findCol(["air gauge", "airgauge", "ag"]);
      const iCh = findCol(["channel", "ch"]);
      const iRead = findCol(["reading"]);
      const iDraw = findCol(["drawing", "nominal"]);
      const iOff = findCol(["offset", "deviation"]);
      const iStat = findCol(["status"]);
      const iMach = findCol(["machine", "cnc"]);
      const iComp = findCol(["component", "comp"]);
      const iOp = findCol(["operator", "user"]);
      const iItem = findCol(["item"]);
      const iCust = findCol(["customer"]);

      for (let i = 1; i < lines.length; i++) {
        const cols = lines[i].match(/(".*?"|[^",\s]+)(?=\s*,|\s*$)|(?<=,)(?=,)|^$/g) || lines[i].split(",");
        const getVal = (idx) => {
          if (idx < 0 || idx >= cols.length) return "";
          let s = cols[idx].replace(/^"|"$/g, "").replace(/""/g, '"').trim();
          const mEq = s.match(/^="(.*)"$/);
          if (mEq) s = mEq[1];
          return s.trim();
        };
        const rd = parseFloat(getVal(iRead));
        if (isNaN(rd)) continue;
        rows.push({
          date: getVal(iDate) || formatIsoToDmy(getTodayIso()),
          time: getVal(iTime) || "00:00:00",
          agId: formatAgId(getVal(iAg) || "1"),
          chId: formatChId(getVal(iCh) || "1"),
          reading: rd.toFixed(4),
          drawing: (parseFloat(getVal(iDraw)) || 25.0).toFixed(4),
          offset: getVal(iOff) || "0",
          status: (getVal(iStat) || "ACCEPTED").toUpperCase(),
          machine_id: getVal(iMach) || "--",
          component_id: getVal(iComp) || "PART",
          user_id: getVal(iOp) || "--",
          item: getVal(iItem) || "",
          customer: getVal(iCust) || "",
          utl: "",
          ltl: "",
          source: "USB_CSV"
        });
      }
      return rows;
    }

    // Cherry Air Gauge .TXT format (e.g. 010923A1.TXT)
    let fileDate = formatIsoToDmy(getTodayIso());
    let fileAg = "AG-01";
    let fileCh = "CH-01";
    if (baseName.length >= 8 && /^\d{6}/.test(baseName)) {
      fileDate = `${baseName.slice(0, 2)}/${baseName.slice(2, 4)}/20${baseName.slice(4, 6)}`;
      const agChar = baseName[6].toUpperCase();
      const agNum = /[A-Z]/.test(agChar) ? (agChar.charCodeAt(0) - 64) : (parseInt(agChar, 10) || 1);
      fileAg = formatAgId(agNum);
      fileCh = formatChId(parseInt(baseName[7], 10) || 1);
    }

    const fmt7 = (raw) => {
      const digits = String(raw || "").replace(/\D/g, "").padEnd(7, "0");
      return (parseInt(digits.slice(0, 3), 10) + "." + digits.slice(3, 7));
    };

    const lines = String(fileText || "").split(/\r?\n/);
    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!(line.startsWith("*") && line.endsWith("#") && line.length >= 54)) continue;

      const hh = line.slice(1, 3);
      const mm = line.slice(3, 5);
      const ss = line.slice(5, 7);
      const timeStr = `${hh}:${mm}:${ss}`;

      const utl = fmt7(line.slice(8, 15));
      const ltl = fmt7(line.slice(15, 22));
      const drawingVal = fmt7(line.slice(22, 29));
      const readingVal = fmt7(line.slice(31, 38));

      const stRaw = (line[38] || "A").toUpperCase();
      let status = "ACCEPTED";
      if (stRaw === "B") status = "REJECTED";
      else if (stRaw === "C") status = "REWORK";
      else if (stRaw !== "A") status = "UNKNOWN";

      const compId = line.slice(39, 49).trim() || "PART";
      const userId = line.slice(49, 52).trim() || "--";
      const machId = (line.length >= 55 ? line.slice(52, 55) : line.slice(52, 54)).trim() || "--";

      rows.push({
        date: fileDate,
        time: timeStr,
        agId: fileAg,
        chId: fileCh,
        reading: Number(readingVal).toFixed(4),
        drawing: Number(drawingVal).toFixed(4),
        offset: "0",
        status,
        machine_id: machId,
        component_id: compId,
        user_id: userId,
        item: "",
        customer: "",
        process: "",
        utl: Number(utl).toFixed(4),
        ltl: Number(ltl).toFixed(4),
        source: "USB_TXT"
      });
    }
    return rows;
  }

  // ============================================================
  // EXACT CHERRY SPC STATISTICAL ENGINE (Cp/Cpk/Pp/Ppk/Xbar-R)
  // ============================================================
  function computeSpcStats(readingsRaw, tolObj, subgroupSizeReq) {
    const vals = (readingsRaw || [])
      .map((v) => parseFloat(v))
      .filter((v) => !isNaN(v) && isFinite(v));
    const n = vals.length;
    if (n < 2) {
      return { valid: false, reason: "Need at least 2 numeric readings", count: n };
    }

    const mean = vals.reduce((a, b) => a + b, 0) / n;
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const totalRange = max - min;

    // Overall sample std dev (Pp / Ppk)
    const variance = vals.reduce((acc, x) => acc + Math.pow(x - mean, 2), 0) / (n - 1);
    const sigmaOverall = Math.sqrt(variance);

    // Subgroups for X-bar & R chart (default 5, or 2..10)
    let sgSize = parseInt(subgroupSizeReq, 10) || (n >= 25 ? 5 : (n >= 12 ? 4 : Math.max(2, Math.min(5, Math.floor(n / 2)))));
    sgSize = Math.max(2, Math.min(10, sgSize));
    const numSubgroups = Math.floor(n / sgSize);
    const subgroups = [];
    for (let i = 0; i < numSubgroups; i++) {
      const slice = vals.slice(i * sgSize, (i + 1) * sgSize);
      const xbar = slice.reduce((a, b) => a + b, 0) / slice.length;
      const r = Math.max(...slice) - Math.min(...slice);
      subgroups.push({ index: i + 1, values: slice, xbar, range: r });
    }

    const consts = SPC_CONSTANTS[sgSize] || SPC_CONSTANTS[5];
    const xDoubleBar = subgroups.length > 0
      ? subgroups.reduce((a, s) => a + s.xbar, 0) / subgroups.length
      : mean;
    const rBar = subgroups.length > 0
      ? subgroups.reduce((a, s) => a + s.range, 0) / subgroups.length
      : totalRange;

    const sigmaWithin = consts.d2 > 0 ? (rBar / consts.d2) : sigmaOverall;

    const xbarUcl = xDoubleBar + consts.A2 * rBar;
    const xbarLcl = xDoubleBar - consts.A2 * rBar;
    const rUcl = consts.D4 * rBar;
    const rLcl = consts.D3 * rBar;

    // Tolerance evaluation
    const hasTol = !!(tolObj && tolObj.defined && !isNaN(parseFloat(tolObj.usl)) && !isNaN(parseFloat(tolObj.lsl)) && parseFloat(tolObj.usl) > parseFloat(tolObj.lsl));
    let usl = null, lsl = null, nominal = null, span = null;
    let cp = null, cpk = null, cpkl = null, cpku = null;
    let pp = null, ppk = null, ppkl = null, ppku = null;
    let rating = "Tolerances Undefined";
    let ratingTone = "amber";
    let outOfSpec = 0;

    if (hasTol) {
      usl = parseFloat(tolObj.usl);
      lsl = parseFloat(tolObj.lsl);
      nominal = !isNaN(parseFloat(tolObj.nominal)) ? parseFloat(tolObj.nominal) : ((usl + lsl) / 2);
      span = usl - lsl;
      outOfSpec = vals.filter((v) => v < lsl || v > usl).length;

      if (sigmaWithin > 1e-12) {
        cp = span / (6 * sigmaWithin);
        cpku = (usl - mean) / (3 * sigmaWithin);
        cpkl = (mean - lsl) / (3 * sigmaWithin);
        cpk = Math.min(cpku, cpkl);
      }
      if (sigmaOverall > 1e-12) {
        pp = span / (6 * sigmaOverall);
        ppku = (usl - mean) / (3 * sigmaOverall);
        ppkl = (mean - lsl) / (3 * sigmaOverall);
        ppk = Math.min(ppku, ppkl);
      }

      if (cpk !== null) {
        if (cpk >= 1.67) { rating = "Excellent (Six Sigma Ready)"; ratingTone = "emerald"; }
        else if (cpk >= 1.33) { rating = "Capable Process"; ratingTone = "emerald"; }
        else if (cpk >= 1.00) { rating = "Marginal Capability"; ratingTone = "amber"; }
        else { rating = "Not Capable (Action Required)"; ratingTone = "cherry"; }
      }
    }

    // Frequency distribution histogram (8-12 bins)
    const binCount = Math.max(6, Math.min(12, Math.round(Math.sqrt(n))));
    const lowBound = hasTol ? Math.min(min, lsl) : min;
    const highBound = hasTol ? Math.max(max, usl) : max;
    const pad = Math.max((highBound - lowBound) * 0.08, 0.0005);
    const hMin = lowBound - pad;
    const hMax = highBound + pad;
    const binWidth = (hMax - hMin) / binCount;
    const bins = [];
    for (let b = 0; b < binCount; b++) {
      const start = hMin + b * binWidth;
      const end = start + binWidth;
      const count = vals.filter((v) => (b === binCount - 1 ? (v >= start && v <= end) : (v >= start && v < end))).length;
      bins.push({
        start,
        end,
        mid: (start + end) / 2,
        count,
        pct: (count / n) * 100
      });
    }

    return {
      valid: true,
      hasTol,
      count: n,
      mean,
      min,
      max,
      totalRange,
      sigmaWithin,
      sigmaOverall,
      subgroupSize: sgSize,
      numSubgroups: subgroups.length,
      d2: consts.d2,
      A2: consts.A2,
      D3: consts.D3,
      D4: consts.D4,
      subgroups,
      xDoubleBar,
      rBar,
      xbarUcl,
      xbarLcl,
      rUcl,
      rLcl,
      usl,
      lsl,
      nominal,
      span,
      outOfSpec,
      cp,
      cpk,
      cpkl,
      cpku,
      pp,
      ppk,
      ppkl,
      ppku,
      rating,
      ratingTone,
      bins
    };
  }

  // ============================================================
  // SHIFT & SCHEDULED BREAK-AWARE INACTIVITY ENGINE
  // (Excess-over-limit: 11:40 + 3m limit -> at 11:45 idle = 2m!)
  // ============================================================
  function getActiveShifts(shiftCfg) {
    const cfg = shiftCfg || {
      preset: "3_shifts",
      shift1: { name: "Shift 1 (Morning)", start: "06:00", end: "14:00" },
      shift2: { name: "Shift 2 (Evening)", start: "14:00", end: "22:00" },
      shift3: { name: "Shift 3 (Night)", start: "22:00", end: "06:00" }
    };
    const mode = cfg.preset || "3_shifts";
    const list = [];
    if (cfg.shift1 && cfg.shift1.start !== cfg.shift1.end) list.push(cfg.shift1);
    if (mode !== "general" && mode !== "1_shift" && cfg.shift2 && cfg.shift2.start !== cfg.shift2.end) list.push(cfg.shift2);
    if (mode === "3_shifts" && cfg.shift3 && cfg.shift3.start !== cfg.shift3.end) list.push(cfg.shift3);
    if (list.length === 0) list.push({ name: "General Shift", start: "08:30", end: "17:30" });
    return list;
  }

  function isMinInWindow(minOfDay, startMin, endMin) {
    if (startMin === endMin) return true;
    if (startMin < endMin) return minOfDay >= startMin && minOfDay < endMin;
    return minOfDay >= startMin || minOfDay < endMin;
  }

  function getActiveShiftAt(nowMs, shiftCfg) {
    const dt = new Date(nowMs || Date.now());
    const minOfDay = dt.getHours() * 60 + dt.getMinutes();
    const shifts = getActiveShifts(shiftCfg);
    for (const sh of shifts) {
      const sMin = parseHmToMin(sh.start);
      const eMin = parseHmToMin(sh.end);
      if (isMinInWindow(minOfDay, sMin, eMin)) {
        const startDt = new Date(dt.getFullYear(), dt.getMonth(), dt.getDate(), Math.floor(sMin / 60), sMin % 60, 0, 0);
        if (sMin > eMin && minOfDay < eMin) startDt.setDate(startDt.getDate() - 1);
        return { active: true, shift: sh, shiftStartMs: startDt.getTime() };
      }
    }
    return { active: false, shift: null, shiftStartMs: null };
  }

  function getActiveBreakAt(nowMs, shiftCfg) {
    const breaks = (shiftCfg && Array.isArray(shiftCfg.breaks)) ? shiftCfg.breaks : [];
    const dt = new Date(nowMs || Date.now());
    const minOfDay = dt.getHours() * 60 + dt.getMinutes();
    for (const b of breaks) {
      if (!b || !b.start || !b.end || b.start === b.end) continue;
      const sMin = parseHmToMin(b.start);
      const eMin = parseHmToMin(b.end);
      if (isMinInWindow(minOfDay, sMin, eMin)) {
        return { onBreak: true, breakItem: b };
      }
    }
    return { onBreak: false, breakItem: null };
  }

  function subtractBreakMs(fromMs, toMs, shiftCfg) {
    if (toMs <= fromMs) return 0;
    const breaks = (shiftCfg && Array.isArray(shiftCfg.breaks)) ? shiftCfg.breaks : [];
    let excluded = 0;
    const startDay = new Date(fromMs);
    startDay.setHours(0, 0, 0, 0);
    const endDay = new Date(toMs);
    endDay.setHours(0, 0, 0, 0);

    for (let d = new Date(startDay); d <= endDay; d.setDate(d.getDate() + 1)) {
      for (const b of breaks) {
        if (!b || !b.start || !b.end || b.start === b.end) continue;
        const sMin = parseHmToMin(b.start);
        const eMin = parseHmToMin(b.end);
        const bStart = new Date(d.getFullYear(), d.getMonth(), d.getDate(), Math.floor(sMin / 60), sMin % 60, 0, 0).getTime();
        let bEnd = new Date(d.getFullYear(), d.getMonth(), d.getDate(), Math.floor(eMin / 60), eMin % 60, 0, 0).getTime();
        if (bEnd <= bStart) bEnd += 24 * 3600 * 1000;
        const ovStart = Math.max(fromMs, bStart);
        const ovEnd = Math.min(toMs, bEnd);
        if (ovEnd > ovStart) excluded += (ovEnd - ovStart);
      }
    }
    return Math.max(0, (toMs - fromMs) - excluded);
  }

  function getPlantCalendarStatus(nowMs, calendarCfg) {
    const ref = nowMs || Date.now();
    const d = new Date(ref);
    const cfg = calendarCfg || {};

    // 1. Manual / Emergency Plant Closed Override
    const ov = cfg.plant_status_override || {};
    if (ov.is_closed === true) {
      const reason = ov.reason || "Plant Closed by Admin";
      return {
        isWorking: false,
        isClosed: true,
        type: "override",
        reason: reason,
        label: `Plant Closed · ${reason}`
      };
    }

    // 2. Weekly Operating Days (0=Sun, 1=Mon, ..., 6=Sat)
    const dayKeys = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
    const dayNames = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    const dayIdx = d.getDay();
    const dayKey = dayKeys[dayIdx];
    const workingDays = cfg.working_days || { mon: true, tue: true, wed: true, thu: true, fri: true, sat: true, sun: false };
    if (workingDays[dayKey] === false) {
      return {
        isWorking: false,
        isClosed: true,
        type: "weekly_off",
        reason: `Weekly Off (${dayNames[dayIdx]})`,
        label: `Plant Closed · Weekly Off (${dayNames[dayIdx]})`
      };
    }

    // 3. Declared Company Holidays (YYYY-MM-DD)
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    const todayIso = `${y}-${m}-${day}`;
    const holidays = Array.isArray(cfg.holidays) ? cfg.holidays : [];
    const matchedHol = holidays.find((h) => h && h.date === todayIso);
    if (matchedHol) {
      const holName = matchedHol.name || "Declared Holiday";
      return {
        isWorking: false,
        isClosed: true,
        type: "holiday",
        holidayName: holName,
        reason: `Holiday: ${holName}`,
        label: `Plant Closed · ${holName}`
      };
    }

    return {
      isWorking: true,
      isClosed: false,
      type: "normal",
      reason: "",
      label: "Operational"
    };
  }

  function getLatestBreakEndMs(fromMs, toMs, shiftCfg) {
    if (!toMs || toMs <= (fromMs || 0)) return 0;
    const breaks = (shiftCfg && Array.isArray(shiftCfg.breaks)) ? shiftCfg.breaks : [];
    if (breaks.length === 0) return 0;
    let latestEnd = 0;
    const startDay = new Date(fromMs || toMs);
    startDay.setHours(0, 0, 0, 0);
    startDay.setDate(startDay.getDate() - 1);
    const endDay = new Date(toMs);
    endDay.setHours(0, 0, 0, 0);

    for (let d = new Date(startDay); d <= endDay; d.setDate(d.getDate() + 1)) {
      for (const b of breaks) {
        if (!b || !b.start || !b.end || b.start === b.end) continue;
        const sMin = parseHmToMin(b.start);
        const eMin = parseHmToMin(b.end);
        const bStart = new Date(d.getFullYear(), d.getMonth(), d.getDate(), Math.floor(sMin / 60), sMin % 60, 0, 0).getTime();
        let bEnd = new Date(d.getFullYear(), d.getMonth(), d.getDate(), Math.floor(eMin / 60), eMin % 60, 0, 0).getTime();
        if (bEnd <= bStart) bEnd += 24 * 3600 * 1000;
        if (bEnd <= toMs && bEnd > (fromMs || 0) && bEnd > latestEnd) {
          latestEnd = bEnd;
        }
      }
    }
    return latestEnd;
  }

  function evaluateStationIdle(lastMs, nowMs, limitMins, shiftCfg, isNonOp, calendarCfg, graceMs) {
    const refNow = nowMs || Date.now();
    if (isNonOp) return { isIdle: false, onBreak: false, offShift: false, nonOp: true, isClosed: false, idleMs: 0, rawElapsedMs: 0, limitMins };

    // Calendar check: Weekly Off, Holiday, or Admin Plant Closed
    const calStatus = getPlantCalendarStatus(refNow, calendarCfg);
    if (calStatus.isClosed) {
      return {
        isIdle: false,
        onBreak: false,
        offShift: false,
        nonOp: false,
        isClosed: true,
        closeReason: calStatus.reason,
        closeType: calStatus.type,
        idleMs: 0,
        rawElapsedMs: 0,
        limitMins
      };
    }

    const shState = getActiveShiftAt(refNow, shiftCfg);
    if (!shState.active) return { isIdle: false, onBreak: false, offShift: true, nonOp: false, isClosed: false, idleMs: 0, rawElapsedMs: 0, limitMins };
    const brkState = getActiveBreakAt(refNow, shiftCfg);
    if (brkState.onBreak) return { isIdle: false, onBreak: true, breakName: brkState.breakItem.name, offShift: false, nonOp: false, isClosed: false, idleMs: 0, rawElapsedMs: 0, limitMins };

    // Restart timer at 0m 0s whenever a new shift, new day, break end, or Non-Op->Op resume occurs
    const dtNow = new Date(refNow);
    const dayStartMs = new Date(dtNow.getFullYear(), dtNow.getMonth(), dtNow.getDate(), 0, 0, 0, 0).getTime();
    const latestBreakEndMs = getLatestBreakEndMs(shState.shiftStartMs || dayStartMs, refNow, shiftCfg);
    const blockStartMs = Math.max(shState.shiftStartMs || 0, latestBreakEndMs || 0, dayStartMs);
    const effectiveStart = Math.max(lastMs || 0, graceMs || 0, blockStartMs);
    const activeElapsedMs = Math.max(0, refNow - effectiveStart);
    const limitMs = Math.max(1, limitMins || 10) * 60000;
    if (activeElapsedMs < limitMs) {
      return {
        isIdle: false,
        onBreak: false,
        offShift: false,
        nonOp: false,
        isClosed: false,
        idleMs: 0,
        rawElapsedMs: activeElapsedMs,
        effectiveStartMs: effectiveStart,
        limitMins
      };
    }
    // Excess-over-limit: e.g. 11:40 + 3m limit -> at 11:45 idle = 2m
    const excessIdleMs = activeElapsedMs - limitMs;
    return {
      isIdle: true,
      onBreak: false,
      offShift: false,
      nonOp: false,
      isClosed: false,
      idleMs: excessIdleMs,
      rawElapsedMs: activeElapsedMs,
      effectiveStartMs: effectiveStart,
      idleStartMs: effectiveStart + limitMs,
      limitMins
    };
  }

  function splitWindowByBreaks(winStartMs, winEndMs, shiftCfg) {
    if (!winEndMs || winEndMs <= winStartMs) return [];
    const breaks = (shiftCfg && Array.isArray(shiftCfg.breaks)) ? shiftCfg.breaks : [];
    if (breaks.length === 0) return [{ startMs: winStartMs, endMs: winEndMs }];

    const intervals = [];
    const startDay = new Date(winStartMs);
    startDay.setHours(0, 0, 0, 0);
    startDay.setDate(startDay.getDate() - 1);
    const endDay = new Date(winEndMs);
    endDay.setHours(0, 0, 0, 0);

    for (let d = new Date(startDay); d <= endDay; d.setDate(d.getDate() + 1)) {
      for (const b of breaks) {
        if (!b || !b.start || !b.end || b.start === b.end) continue;
        const sMin = parseHmToMin(b.start);
        const eMin = parseHmToMin(b.end);
        const bStart = new Date(d.getFullYear(), d.getMonth(), d.getDate(), Math.floor(sMin / 60), sMin % 60, 0, 0).getTime();
        let bEnd = new Date(d.getFullYear(), d.getMonth(), d.getDate(), Math.floor(eMin / 60), eMin % 60, 0, 0).getTime();
        if (bEnd <= bStart) bEnd += 24 * 3600 * 1000;
        const ovS = Math.max(winStartMs, bStart);
        const ovE = Math.min(winEndMs, bEnd);
        if (ovE > ovS) intervals.push({ startMs: ovS, endMs: ovE });
      }
    }
    if (intervals.length === 0) return [{ startMs: winStartMs, endMs: winEndMs }];

    intervals.sort((a, b) => a.startMs - b.startMs);
    const merged = [intervals[0]];
    for (let i = 1; i < intervals.length; i++) {
      const prev = merged[merged.length - 1];
      if (intervals[i].startMs <= prev.endMs) {
        prev.endMs = Math.max(prev.endMs, intervals[i].endMs);
      } else {
        merged.push(intervals[i]);
      }
    }

    const out = [];
    let cur = winStartMs;
    for (const br of merged) {
      if (br.startMs > cur) out.push({ startMs: cur, endMs: br.startMs });
      cur = Math.max(cur, br.endMs);
    }
    if (cur < winEndMs) out.push({ startMs: cur, endMs: winEndMs });
    return out;
  }

  function isCalendarClosedForIso(dayIso, calendarCfg, todayIso) {
    const cfg = calendarCfg || {};
    if (dayIso === todayIso && cfg.plant_status_override && cfg.plant_status_override.is_closed === true) {
      return { isClosed: true, reason: cfg.plant_status_override.reason || "Plant Closed" };
    }
    const [yy, mm, dd] = dayIso.split("-").map((v) => parseInt(v, 10) || 0);
    const dt = new Date(yy, mm - 1, dd, 12, 0, 0, 0);
    const dayKeys = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
    const workingDays = cfg.working_days || { mon: true, tue: true, wed: true, thu: true, fri: true, sat: true, sun: false };
    if (workingDays[dayKeys[dt.getDay()]] === false) {
      return { isClosed: true, reason: "Weekly Off" };
    }
    const holidays = Array.isArray(cfg.holidays) ? cfg.holidays : [];
    const matchedHol = holidays.find((h) => h && h.date === dayIso);
    if (matchedHol) {
      return { isClosed: true, reason: matchedHol.name || "Holiday" };
    }
    return { isClosed: false, reason: "" };
  }

  function computeHistoricalIdleReport(opts) {
    const o = opts || {};
    const nowMs = o.nowMs || Date.now();
    const todayIso = getTodayIso(nowMs);
    const shiftCfg = o.shiftCfg;
    const calendarCfg = o.calendarCfg;
    const measurements = Array.isArray(o.measurements) ? o.measurements : [];
    const stationList = Array.isArray(o.stationList) ? o.stationList : [];
    const storedLogsByDate = (o.storedLogsByDate && typeof o.storedLogsByDate === "object") ? o.storedLogsByDate : {};

    // Collect available date bounds
    const allDates = new Set();
    allDates.add(todayIso);
    measurements.forEach((m) => { if (m && m.dateIso) allDates.add(m.dateIso); });
    Object.keys(storedLogsByDate).forEach((d) => { if (/^\d{4}-\d{2}-\d{2}$/.test(d)) allDates.add(d); });
    const sortedKnown = Array.from(allDates).sort();

    let fromIso = (o.fromIso && /^\d{4}-\d{2}-\d{2}$/.test(o.fromIso)) ? o.fromIso : (sortedKnown[0] || todayIso);
    let toIso = (o.toIso && /^\d{4}-\d{2}-\d{2}$/.test(o.toIso)) ? o.toIso : todayIso;
    if (toIso > todayIso) toIso = todayIso;
    if (fromIso > toIso) fromIso = toIso;

    // Enumerate dates in [fromIso, toIso] (cap safely at 90 days)
    const dayIsos = [];
    {
      const [fy, fm, fd] = fromIso.split("-").map((v) => parseInt(v, 10) || 0);
      const [ty, tm, td] = toIso.split("-").map((v) => parseInt(v, 10) || 0);
      const curD = new Date(fy, fm - 1, fd, 0, 0, 0, 0);
      const endD = new Date(ty, tm - 1, td, 0, 0, 0, 0);
      let guard = 0;
      while (curD <= endD && guard < 92) {
        const dIso = getTodayIso(curD.getTime());
        if (dIso <= todayIso) dayIsos.push(dIso);
        curD.setDate(curD.getDate() + 1);
        guard++;
      }
    }

    const stationMap = {};
    stationList.forEach((st) => {
      if (!st || !st.ag || !st.ch) return;
      stationMap[`${st.ag}|${st.ch}`] = st;
    });

    // Index parsed readings with timestamps once
    const measWithTs = [];
    for (let i = 0; i < measurements.length; i++) {
      const m = measurements[i];
      if (!m) continue;
      const ag = formatAgId(m.agId || m.airgauge_id);
      const ch = formatChId(m.chId || m.channel_no);
      const recParsedMs = (m.date && m.time) ? parseRecordMs(m.date, m.time, 0) : 0;
      const ts = (recParsedMs > 1704067200000 && recParsedMs <= nowMs + 60000)
        ? recParsedMs
        : (m.ts || parseRecordMs(m.date, m.time, m.timestamp));
      if (!ts || isNaN(ts)) continue;
      measWithTs.push({
        stKey: `${ag}|${ch}`,
        ag,
        ch,
        ts,
        machine_id: m.machine_id || ""
      });
    }
    measWithTs.sort((a, b) => a.ts - b.ts);

    const activeShifts = getActiveShifts(shiftCfg);
    const isGeneral = activeShifts.length <= 1 || !!(shiftCfg && (shiftCfg.preset === "general" || shiftCfg.preset === "1_shift"));
    const eventsByKey = {};

    const addEvent = (ev) => {
      if (!ev || !ev.durationMs || ev.durationMs < 1000) return;
      const uniq = `${ev.dateIso}|${ev.ag}|${ev.ch}|${ev.idleStartMs}`;
      const prev = eventsByKey[uniq];
      if (!prev || (!prev.isLive && ev.isLive) || ev.durationMs > prev.durationMs) {
        eventsByKey[uniq] = Object.assign({ id: uniq }, ev);
      }
    };

    // 1. Seed with stored events from Firebase for selected date range
    //    For todayIso, Step 2 reconstructs the authoritative timeline from measurements unless measurements hit the 3000-row fetch cap mid-day.
    const todayStartLocalMs = (() => {
      const [yy, mm, dd] = todayIso.split("-").map((v) => parseInt(v, 10) || 0);
      return new Date(yy, mm - 1, dd, 0, 0, 0, 0).getTime();
    })();
    const earliestMeasTs = measWithTs.length > 0 ? measWithTs[0].ts : 0;
    const todayMeasurementsComplete = measurements.length < 2900 || (earliestMeasTs > 0 && earliestMeasTs <= todayStartLocalMs);

    dayIsos.forEach((dIso) => {
      if (dIso === todayIso && todayMeasurementsComplete) return;
      const dayBucket = storedLogsByDate[dIso];
      if (!dayBucket || typeof dayBucket !== "object") return;
      const calSt = (dIso === todayIso) ? isCalendarClosedForIso(dIso, calendarCfg, todayIso) : { isClosed: false };
      if (dIso === todayIso && calSt.isClosed) return;

      let todayAllowedSegs = null;
      if (dIso === todayIso) {
        const [yy, mm, dd] = dIso.split("-").map((v) => parseInt(v, 10) || 0);
        const dStart = new Date(yy, mm - 1, dd, 0, 0, 0, 0).getTime();
        todayAllowedSegs = [];
        activeShifts.forEach((sh) => {
          const sM = parseHmToMin(sh.start);
          const eM = parseHmToMin(sh.end);
          const sMs = dStart + sM * 60000;
          let eMs = dStart + eM * 60000;
          if (eMs <= sMs) eMs += 86400000;
          if (sMs < nowMs) {
            splitWindowByBreaks(sMs, Math.min(eMs, nowMs), shiftCfg).forEach((sg) => todayAllowedSegs.push(sg));
          }
        });
      }

      Object.values(dayBucket).forEach((rawEv) => {
        if (!rawEv || typeof rawEv !== "object") return;
        const stMs = parseInt(rawEv.idleStartMs || rawEv.st, 10) || 0;
        const enMs = parseInt(rawEv.idleEndMs || rawEv.en, 10) || 0;
        const durMs = parseInt(rawEv.durationMs || rawEv.dur, 10) || Math.max(0, enMs - stMs);
        if (!stMs || !durMs) return;
        const lmMs = parseInt(rawEv.lastActivityMs || rawEv.lm, 10) || stMs;
        if (todayAllowedSegs) {
          const inCurrentShiftWindow = todayAllowedSegs.some((sg) => lmMs >= sg.startMs && stMs <= sg.endMs);
          if (!inCurrentShiftWindow) return;
        }
        const ag = formatAgId(rawEv.ag);
        const ch = formatChId(rawEv.ch);
        addEvent({
          dateIso: dIso,
          date: formatIsoToDmy(dIso),
          ag,
          ch,
          cnc: rawEv.cnc || ((stationMap[`${ag}|${ch}`] && stationMap[`${ag}|${ch}`].cnc) || "--"),
          shiftCode: rawEv.shiftCode || rawEv.sh || "S1",
          shiftName: rawEv.shiftName || rawEv.shn || "Shift",
          limitMins: parseInt(rawEv.limitMins || rawEv.lim, 10) || 10,
          lastActivityMs: lmMs,
          triggerType: rawEv.triggerType || rawEv.tr || "Last Reading",
          idleStartMs: stMs,
          idleEndMs: enMs,
          durationMs: durMs,
          endReason: rawEv.endReason || rawEv.er || "Resumed",
          isLive: false,
          fromStored: true
        });
      });
    });

    // 2. Reconstruct exact shift-aware, break-excluded idle periods from measurements & live fleet
    dayIsos.forEach((dIso) => {
      const calSt = isCalendarClosedForIso(dIso, calendarCfg, todayIso);
      if (calSt.isClosed) return;

      const [yy, mm, dd] = dIso.split("-").map((v) => parseInt(v, 10) || 0);
      const dayStartMs = new Date(yy, mm - 1, dd, 0, 0, 0, 0).getTime();

      for (let sIdx = 0; sIdx < activeShifts.length; sIdx++) {
        const sh = activeShifts[sIdx];
        const sMin = parseHmToMin(sh.start);
        const eMin = parseHmToMin(sh.end);
        const shStartMs = dayStartMs + sMin * 60000;
        let shEndMs = dayStartMs + eMin * 60000;
        if (shEndMs <= shStartMs) shEndMs += 86400000;

        if (shStartMs >= nowMs) continue;
        const isCurrentShiftNow = nowMs >= shStartMs && nowMs < shEndMs;
        const effShiftEnd = Math.min(shEndMs, nowMs);
        const shCode = isGeneral ? "GS" : `S${sIdx + 1}`;
        const shName = sh.name || (isGeneral ? "General Shift" : `Shift ${sIdx + 1}`);

        // Group measurements in this shift window by station
        const readingsByStation = {};
        for (let i = 0; i < measWithTs.length; i++) {
          const r = measWithTs[i];
          if (r.ts < shStartMs || r.ts >= effShiftEnd) continue;
          if (!readingsByStation[r.stKey]) readingsByStation[r.stKey] = [];
          readingsByStation[r.stKey].push(r);
        }

        const evalStations = new Set(Object.keys(readingsByStation));
        if (isCurrentShiftNow || dIso === todayIso) {
          Object.keys(stationMap).forEach((sk) => evalStations.add(sk));
        }

        const segments = splitWindowByBreaks(shStartMs, effShiftEnd, shiftCfg);
        if (segments.length === 0) continue;

        evalStations.forEach((stKey) => {
          const stInfo = stationMap[stKey] || {
            ag: stKey.split("|")[0],
            ch: stKey.split("|")[1],
            cnc: "--",
            limitMins: 10,
            operational: true,
            graceMs: 0
          };
          const limitMins = Math.max(1, parseInt(stInfo.limitMins, 10) || 10);
          const limitMs = limitMins * 60000;
          const allStReadings = readingsByStation[stKey] || [];
          const hasReadingsInShift = allStReadings.length > 0;
          const fallbackCnc = (allStReadings[allStReadings.length - 1] && allStReadings[allStReadings.length - 1].machine_id) || stInfo.cnc || "--";

          // If current live shift has no readings yet, keep live evaluation identical to evaluateStationIdle
          // Check graceMs on current live shift
          for (let segIdx = 0; segIdx < segments.length; segIdx++) {
            const seg = segments[segIdx];
            const isLastSeg = (segIdx === segments.length - 1);
            const isLiveOpenSeg = isCurrentShiftNow && isLastSeg;
            const segReads = allStReadings.filter((r) => r.ts >= seg.startMs && r.ts <= seg.endMs);

            let cursorMs = seg.startMs;
            let cursorType = segIdx === 0 ? "Shift Start" : "Break End";
            let lastCnc = fallbackCnc;

            // Avoid counting fake hours before the very first reading if station only started partway through the shift on a past day,
            // EXCEPT on today (across shift start & breaks) or when the gap after break end occurs AFTER the station had already started in that shift.
            const startedBeforeSeg = hasReadingsInShift && allStReadings[0].ts < seg.startMs;
            const allowInitialGap = isLiveOpenSeg || startedBeforeSeg || (dIso === todayIso && stInfo.operational !== false);

            for (let ri = 0; ri < segReads.length; ri++) {
              const r = segReads[ri];
              if (r.machine_id && r.machine_id !== "--") lastCnc = r.machine_id;
              if (ri > 0 || allowInitialGap) {
                const gapMs = r.ts - cursorMs;
                if (gapMs > limitMs) {
                  addEvent({
                    dateIso: dIso,
                    date: formatIsoToDmy(dIso),
                    ag: stInfo.ag,
                    ch: stInfo.ch,
                    cnc: lastCnc,
                    shiftCode: shCode,
                    shiftName: shName,
                    limitMins,
                    lastActivityMs: cursorMs,
                    triggerType: cursorType,
                    idleStartMs: cursorMs + limitMs,
                    idleEndMs: r.ts,
                    durationMs: gapMs - limitMs,
                    endReason: "Resumed",
                    isLive: false
                  });
                }
              }
              cursorMs = r.ts;
              cursorType = "Last Reading";
            }

            // Tail from cursorMs (last reading or segment start) to seg.endMs
            if (isLiveOpenSeg) {
              if (stInfo.operational !== false) {
                const effStart = Math.max(cursorMs, stInfo.graceMs || 0);
                const effType = (stInfo.graceMs && stInfo.graceMs > cursorMs) ? "Op Resume" : cursorType;
                const tailMs = seg.endMs - effStart;
                if (tailMs > limitMs) {
                  addEvent({
                    dateIso: dIso,
                    date: formatIsoToDmy(dIso),
                    ag: stInfo.ag,
                    ch: stInfo.ch,
                    cnc: lastCnc,
                    shiftCode: shCode,
                    shiftName: shName,
                    limitMins,
                    lastActivityMs: effStart,
                    triggerType: effType,
                    idleStartMs: effStart + limitMs,
                    idleEndMs: seg.endMs,
                    durationMs: tailMs - limitMs,
                    endReason: "Ongoing (Live)",
                    isLive: true
                  });
                }
              }
            } else if (segReads.length > 0 || startedBeforeSeg || (dIso === todayIso && stInfo.operational !== false)) {
              const tailMs = seg.endMs - cursorMs;
              if (tailMs > limitMs) {
                addEvent({
                  dateIso: dIso,
                  date: formatIsoToDmy(dIso),
                  ag: stInfo.ag,
                  ch: stInfo.ch,
                  cnc: lastCnc,
                  shiftCode: shCode,
                  shiftName: shName,
                  limitMins,
                  lastActivityMs: cursorMs,
                  triggerType: cursorType,
                  idleStartMs: cursorMs + limitMs,
                  idleEndMs: seg.endMs,
                  durationMs: tailMs - limitMs,
                  endReason: isLastSeg ? "Shift Ended" : "Break Start",
                  isLive: false
                });
              }
            }
          }
        });
      }
    });

    const events = Object.values(eventsByKey).sort((a, b) => b.idleStartMs - a.idleStartMs);
    return { fromIso, toIso, todayIso, events };
  }

  function getTodayShiftBuckets(measurements, shiftCfg, todayIso, nowMs) {
    const refNow = nowMs || Date.now();
    const iso = todayIso || getTodayIso(refNow);
    const activeShifts = getActiveShifts(shiftCfg);
    const isGeneral = activeShifts.length <= 1 || !!(shiftCfg && (shiftCfg.preset === "general" || shiftCfg.preset === "1_shift"));
    const is3Shift = !isGeneral && (activeShifts.length >= 3 || (shiftCfg && shiftCfg.preset === "3_shifts"));
    const list = Array.isArray(measurements) ? measurements : [];

    if (is3Shift) {
      const [yy, mm, dd] = iso.split("-").map((v) => parseInt(v, 10) || 0);
      const occs = [];
      for (let dOff = -2; dOff <= 1; dOff++) {
        const dayStart = new Date(yy, mm - 1, dd + dOff, 0, 0, 0, 0);
        const dayIso = getTodayIso(dayStart.getTime());
        const dayLabel = (dayIso === iso) ? "Today" : "Yesterday";
        for (let i = 0; i < activeShifts.length; i++) {
          const sh = activeShifts[i];
          const sMin = parseHmToMin(sh.start);
          const eMin = parseHmToMin(sh.end);
          const startMs = dayStart.getTime() + sMin * 60000;
          let endMs = dayStart.getTime() + eMin * 60000;
          if (endMs <= startMs) endMs += 86400000;
          if (startMs <= refNow) {
            occs.push({
              idx: i,
              key: `shift_${i + 1}`,
              code: `S${i + 1}`,
              name: sh.name || `Shift ${i + 1}`,
              pillLabel: `${dayLabel} · S${i + 1} (${sh.start || "00:00"}–${sh.end || "23:59"})`,
              start: sh.start || "00:00",
              end: sh.end || "23:59",
              startMs,
              endMs,
              dayIso,
              rows: []
            });
          }
        }
      }
      occs.sort((a, b) => b.startMs - a.startMs);
      const selectedOccs = occs.slice(0, 3);
      const allRows = [];

      for (let i = 0; i < list.length; i++) {
        const m = list[i];
        if (!m) continue;
        const recMs = parseRecordMs(m.date, m.time, m.ts);
        let matched = null;
        for (let o = 0; o < selectedOccs.length; o++) {
          if (recMs >= selectedOccs[o].startMs && recMs < selectedOccs[o].endMs) {
            matched = selectedOccs[o];
            break;
          }
        }
        if (matched) {
          const tagged = Object.assign({}, m, {
            shiftIdx: matched.idx,
            shiftCode: matched.code,
            shiftName: matched.name,
            shiftWindow: `${matched.start} – ${matched.end}`,
            isPrevDay: matched.dayIso !== iso
          });
          matched.rows.push(tagged);
          allRows.push(tagged);
        }
      }

      return {
        todayIso: iso,
        mode: "rolling_3_shifts",
        isGeneral: false,
        shiftCount: selectedOccs.length,
        shifts: selectedOccs,
        allRows
      };
    }

    // General Shift (GS) or 2-Shift mode: show FULL date data (e.g. entire 27/11/26 date)
    const shifts = activeShifts.map((sh, i) => ({
      idx: i,
      key: `shift_${i + 1}`,
      code: isGeneral ? "GS" : `S${i + 1}`,
      name: sh.name || (isGeneral ? "General Shift" : `Shift ${i + 1}`),
      pillLabel: `${isGeneral ? "GS" : `S${i + 1}`} (${sh.start || "00:00"}–${sh.end || "23:59"})`,
      start: sh.start || "00:00",
      end: sh.end || "23:59",
      startMin: parseHmToMin(sh.start),
      endMin: parseHmToMin(sh.end),
      rows: []
    }));

    const allRows = [];
    for (let i = 0; i < list.length; i++) {
      const m = list[i];
      if (!m || m.dateIso !== iso) continue;
      const tMin = parseHmToMin(m.time || "00:00");
      let matchedShift = null;
      for (let s = 0; s < shifts.length; s++) {
        if (isMinInWindow(tMin, shifts[s].startMin, shifts[s].endMin)) {
          matchedShift = shifts[s];
          break;
        }
      }
      const tagged = Object.assign({}, m, {
        shiftIdx: matchedShift ? matchedShift.idx : 0,
        shiftCode: isGeneral ? "GS" : (matchedShift ? matchedShift.code : "OFF"),
        shiftName: matchedShift ? matchedShift.name : (isGeneral ? (shifts[0] ? shifts[0].name : "General Shift") : "Off-Shift"),
        shiftWindow: matchedShift ? `${matchedShift.start} – ${matchedShift.end}` : "",
        isPrevDay: false
      });
      if (matchedShift) matchedShift.rows.push(tagged);
      allRows.push(tagged);
    }

    return {
      todayIso: iso,
      mode: "full_date",
      isGeneral,
      shiftCount: shifts.length,
      shifts,
      allRows
    };
  }

  function resolveShiftForTime(timeStr, shiftCfg) {
    const shifts = getActiveShifts(shiftCfg);
    const isGeneral = shifts.length <= 1 || !!(shiftCfg && (shiftCfg.preset === "general" || shiftCfg.preset === "1_shift"));
    const tMin = parseHmToMin(timeStr || "00:00");
    for (let i = 0; i < shifts.length; i++) {
      const sh = shifts[i];
      if (isMinInWindow(tMin, parseHmToMin(sh.start), parseHmToMin(sh.end))) {
        return {
          idx: i,
          code: isGeneral ? "GS" : `S${i + 1}`,
          name: sh.name || (isGeneral ? "General Shift" : `Shift ${i + 1}`),
          window: `${sh.start || "00:00"}–${sh.end || "23:59"}`
        };
      }
    }
    return { idx: -1, code: "OFF", name: "Off-Shift", window: "" };
  }

  // ============================================================
  // SVG CHART RENDERERS (TRICOLOR RUN CHART, X-BAR, R-CHART, HISTOGRAM)
  // Matches CHERRY_SPC.py RunChatPage tricolor zone logic verbatim
  // ============================================================
  function renderRunChartSvg(points, tolObj, width, height, opts) {
    const W = width || 620;
    const H = height || 240;
    const o = opts || {};
    const padL = 66, padR = 26, padT = 22, padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    if (!points || points.length === 0) {
      return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">
        <rect x="${padL}" y="${padT}" width="${plotW}" height="${(plotH / 3).toFixed(1)}" fill="#FFF5F5"/>
        <rect x="${padL}" y="${(padT + plotH / 3).toFixed(1)}" width="${plotW}" height="${(plotH / 3).toFixed(1)}" fill="#F0FDFA"/>
        <rect x="${padL}" y="${(padT + (2 * plotH) / 3).toFixed(1)}" width="${plotW}" height="${(plotH / 3).toFixed(1)}" fill="#FFFBEB"/>
        <line x1="${padL}" y1="${(padT + plotH / 3).toFixed(1)}" x2="${W - padR}" y2="${(padT + plotH / 3).toFixed(1)}" stroke="#EF4444" stroke-width="1.2" stroke-dasharray="5,4"/>
        <line x1="${padL}" y1="${(padT + plotH / 2).toFixed(1)}" x2="${W - padR}" y2="${(padT + plotH / 2).toFixed(1)}" stroke="#3B82F6" stroke-width="1.2" stroke-dasharray="4,4"/>
        <line x1="${padL}" y1="${(padT + (2 * plotH) / 3).toFixed(1)}" x2="${W - padR}" y2="${(padT + (2 * plotH) / 3).toFixed(1)}" stroke="#EAB308" stroke-width="1.2" stroke-dasharray="5,4"/>
        <text x="${padL + plotW / 2}" y="${padT + plotH / 2 + 4}" text-anchor="middle" fill="#64748B" font-size="12.5" font-weight="700">Waiting for readings on this Air Gauge / Channel...</text>
      </svg>`;
    }

    const nums = points.map((p) => p.val);
    const hasDefinedTol = !!(tolObj && tolObj.defined && !isNaN(parseFloat(tolObj.usl)) && !isNaN(parseFloat(tolObj.lsl)) && parseFloat(tolObj.usl) > parseFloat(tolObj.lsl));
    const isShaft = hasDefinedTol && String(tolObj.compType || "HOLE").toUpperCase() === "SHAFT";

    let usl, lsl, nom, isAutoBand = false;
    if (hasDefinedTol) {
      usl = parseFloat(tolObj.usl);
      lsl = parseFloat(tolObj.lsl);
      nom = !isNaN(parseFloat(tolObj.nominal)) ? parseFloat(tolObj.nominal) : ((usl + lsl) / 2);
    } else {
      isAutoBand = true;
      const drawVals = points.map((p) => parseFloat(p.drawing)).filter((v) => !isNaN(v) && v > 0);
      const meanVal = nums.reduce((a, b) => a + b, 0) / nums.length;
      nom = drawVals.length ? drawVals[drawVals.length - 1] : meanVal;
      const maxDev = Math.max(...nums.map((v) => Math.abs(v - nom)), 0.005);
      const halfBand = Math.max(0.015, maxDev * 1.15);
      usl = nom + halfBand;
      lsl = nom - halfBand;
    }

    const diff = Math.max(usl - lsl, 0.002);
    const pad = diff * 0.72;
    let yMin = Math.min(lsl - pad, ...nums.map((v) => v - diff * 0.18));
    let yMax = Math.max(usl + pad, ...nums.map((v) => v + diff * 0.18));
    if (yMax <= yMin) { yMin -= 0.01; yMax += 0.01; }

    const xAt = (i) => points.length === 1 ? (padL + plotW / 2) : (padL + 16 + (i / (points.length - 1)) * (plotW - 32));
    const yAt = (v) => padT + (1 - (v - yMin) / (yMax - yMin)) * plotH;

    const yTop = padT;
    const yBot = padT + plotH;
    const yU = Math.max(yTop, Math.min(yBot, yAt(usl)));
    const yL = Math.max(yTop, Math.min(yBot, yAt(lsl)));
    const yN = Math.max(yTop, Math.min(yBot, yAt(nom)));

    // Tricolor band palette matching CHERRY_SPC.py (adapts High/Low for Hole vs Shaft)
    const highBg = isShaft ? "#FFFBEB" : "#FFF1F2";
    const highClr = isShaft ? "#EAB308" : "#EF4444";
    const midBg  = "#ECFDF5";
    const targClr = "#3B82F6";
    const lowBg  = isShaft ? "#FFF1F2" : "#FFFBEB";
    const lowClr = isShaft ? "#EF4444" : "#EAB308";

    let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">`;

    // 1) Tricolor horizontal bands (High / Tolerance Mid / Low)
    if (yU > yTop) {
      svg += `<rect x="${padL}" y="${yTop.toFixed(1)}" width="${plotW}" height="${(yU - yTop).toFixed(1)}" fill="${highBg}"/>`;
    }
    if (yL > yU) {
      svg += `<rect x="${padL}" y="${yU.toFixed(1)}" width="${plotW}" height="${(yL - yU).toFixed(1)}" fill="${midBg}"/>`;
    }
    if (yBot > yL) {
      svg += `<rect x="${padL}" y="${yL.toFixed(1)}" width="${plotW}" height="${(yBot - yL).toFixed(1)}" fill="${lowBg}"/>`;
    }

    // 2) Subtle plot border + vertical gridlines
    svg += `<rect x="${padL}" y="${yTop}" width="${plotW}" height="${plotH}" fill="none" stroke="#E2E8F0" stroke-width="1"/>`;
    const xStepGrid = Math.max(1, Math.ceil(points.length / 8));
    points.forEach((p, i) => {
      if (i % xStepGrid === 0 || i === points.length - 1) {
        const cx = xAt(i);
        svg += `<line x1="${cx.toFixed(1)}" y1="${yTop}" x2="${cx.toFixed(1)}" y2="${yBot}" stroke="#E2E8F0" stroke-width="0.7" stroke-dasharray="3,3"/>`;
      }
    });

    // 3) Dashed USL / Target(Nominal) / LSL lines + Y-axis labels (like CHERRY_SPC.py)
    svg += `<line x1="${padL}" y1="${yU.toFixed(1)}" x2="${W - padR}" y2="${yU.toFixed(1)}" stroke="${highClr}" stroke-width="1.5" stroke-dasharray="6,4"/>`;
    svg += `<text x="${padL - 7}" y="${(yU + 3.5).toFixed(1)}" text-anchor="end" fill="${highClr}" font-size="9.5" font-weight="800" font-family="JetBrains Mono, monospace">${usl.toFixed(4)}</text>`;
    svg += `<text x="${W - padR - 4}" y="${Math.max(yTop + 10, yU - 4).toFixed(1)}" text-anchor="end" fill="${highClr}" font-size="9" font-weight="800">${isAutoBand ? "HIGH" : "USL"} ${usl.toFixed(4)}</text>`;

    svg += `<line x1="${padL}" y1="${yN.toFixed(1)}" x2="${W - padR}" y2="${yN.toFixed(1)}" stroke="${targClr}" stroke-width="1.3" stroke-dasharray="4,4"/>`;
    svg += `<text x="${padL - 7}" y="${(yN + 3.5).toFixed(1)}" text-anchor="end" fill="${targClr}" font-size="9.5" font-weight="800" font-family="JetBrains Mono, monospace">${nom.toFixed(4)}</text>`;

    svg += `<line x1="${padL}" y1="${yL.toFixed(1)}" x2="${W - padR}" y2="${yL.toFixed(1)}" stroke="${lowClr}" stroke-width="1.5" stroke-dasharray="6,4"/>`;
    svg += `<text x="${padL - 7}" y="${(yL + 3.5).toFixed(1)}" text-anchor="end" fill="${lowClr}" font-size="9.5" font-weight="800" font-family="JetBrains Mono, monospace">${lsl.toFixed(4)}</text>`;
    svg += `<text x="${W - padR - 4}" y="${Math.min(yBot - 4, yL + 11).toFixed(1)}" text-anchor="end" fill="${lowClr}" font-size="9" font-weight="800">${isAutoBand ? "LOW" : "LSL"} ${lsl.toFixed(4)}</text>`;

    // 4) Connecting trend line
    const polyPts = points.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.val).toFixed(1)}`).join(" ");
    svg += `<polyline fill="none" stroke="#10B981" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" points="${polyPts}"/>`;

    // 5) Tricolor point markers, value labels & X-axis indices
    const maxLblPts = W >= 900 ? 22 : 16;
    const showValLabels = o.showValues !== false && points.length <= maxLblPts;
    const stepLbl = (W >= 900 && points.length <= maxLblPts) ? 1 : Math.max(1, Math.ceil(points.length / 10));
    points.forEach((p, i) => {
      const cx = xAt(i), cy = yAt(p.val);
      const st = String(p.status || "ACCEPTED").toUpperCase();
      let fill = "#059669";
      if (st === "REJECTED" || (hasDefinedTol && ((isShaft && p.val < lsl) || (!isShaft && p.val > usl)))) {
        fill = "#E11D48";
      } else if (st === "REWORK" || (hasDefinedTol && ((isShaft && p.val > usl) || (!isShaft && p.val < lsl)))) {
        fill = "#D97706";
      }
      const r = points.length <= maxLblPts ? 4.8 : 3.8;
      svg += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r}" fill="${fill}" stroke="#FFFFFF" stroke-width="1.6"><title>#${p.idx || (i + 1)}: ${p.val.toFixed(4)} mm (${st}) · ${p.date || ""} ${p.time || ""}</title></circle>`;
      if (showValLabels) {
        const lblY = cy > (yTop + 20) ? (cy - 8) : (cy + 15);
        svg += `<text x="${cx.toFixed(1)}" y="${lblY.toFixed(1)}" text-anchor="middle" fill="${fill}" font-size="8.5" font-weight="800" font-family="JetBrains Mono, monospace">${p.val.toFixed(3)}</text>`;
      }
      if (i % stepLbl === 0 || i === points.length - 1) {
        svg += `<text x="${cx.toFixed(1)}" y="${H - 11}" text-anchor="middle" fill="#475569" font-size="9.5" font-weight="700" font-family="JetBrains Mono, monospace">#${p.idx || (i + 1)}</text>`;
      }
    });

    svg += `</svg>`;
    return svg;
  }

  function renderControlChartSvg(series, ucl, cl, lcl, title, width, height) {
    const W = width || 580;
    const H = height || 220;
    const padL = 62, padR = 18, padT = 24, padB = 30;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    if (!series || series.length === 0) {
      return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="100%"><text x="${W / 2}" y="${H / 2}" text-anchor="middle" fill="#94A3B8" font-size="12">Not enough subgroups for ${escapeHtml(title)}</text></svg>`;
    }

    let yMin = Math.min(...series, lcl);
    let yMax = Math.max(...series, ucl);
    const span = Math.max(yMax - yMin, 0.0008);
    yMin -= span * 0.16;
    yMax += span * 0.16;

    const xAt = (i) => series.length === 1 ? (padL + plotW / 2) : (padL + (i / (series.length - 1)) * plotW);
    const yAt = (v) => padT + (1 - (v - yMin) / (yMax - yMin)) * plotH;

    let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">`;
    for (let g = 0; g <= 4; g++) {
      const yv = yMin + (g / 4) * (yMax - yMin);
      const yy = yAt(yv);
      svg += `<line x1="${padL}" y1="${yy.toFixed(1)}" x2="${W - padR}" y2="${yy.toFixed(1)}" stroke="#E2E8F0" stroke-width="1"/>`;
      svg += `<text x="${padL - 8}" y="${(yy + 4).toFixed(1)}" text-anchor="end" fill="#64748B" font-size="9.5" font-family="JetBrains Mono, monospace">${yv.toFixed(4)}</text>`;
    }

    const yUcl = yAt(ucl), yCl = yAt(cl), yLcl = yAt(lcl);
    svg += `<line x1="${padL}" y1="${yUcl.toFixed(1)}" x2="${W - padR}" y2="${yUcl.toFixed(1)}" stroke="#E11D48" stroke-width="1.4" stroke-dasharray="5,4"/>`;
    svg += `<text x="${W - padR - 4}" y="${(yUcl - 4).toFixed(1)}" text-anchor="end" fill="#E11D48" font-size="9" font-weight="800">UCL ${ucl.toFixed(4)}</text>`;
    svg += `<line x1="${padL}" y1="${yCl.toFixed(1)}" x2="${W - padR}" y2="${yCl.toFixed(1)}" stroke="#059669" stroke-width="1.4"/>`;
    svg += `<text x="${W - padR - 4}" y="${(yCl - 4).toFixed(1)}" text-anchor="end" fill="#059669" font-size="9" font-weight="800">CL ${cl.toFixed(4)}</text>`;
    svg += `<line x1="${padL}" y1="${yLcl.toFixed(1)}" x2="${W - padR}" y2="${yLcl.toFixed(1)}" stroke="#E11D48" stroke-width="1.4" stroke-dasharray="5,4"/>`;
    svg += `<text x="${W - padR - 4}" y="${(yLcl + 11).toFixed(1)}" text-anchor="end" fill="#E11D48" font-size="9" font-weight="800">LCL ${lcl.toFixed(4)}</text>`;

    const pts = series.map((v, i) => `${xAt(i).toFixed(1)},${yAt(v).toFixed(1)}`).join(" ");
    svg += `<polyline fill="none" stroke="#334155" stroke-width="2" points="${pts}"/>`;

    const step = Math.max(1, Math.ceil(series.length / 10));
    series.forEach((v, i) => {
      const ooc = v > ucl || v < lcl;
      const cx = xAt(i), cy = yAt(v);
      svg += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="4" fill="${ooc ? "#E11D48" : "#4F46E5"}" stroke="#FFFFFF" stroke-width="1.4"><title>Subgroup #${i + 1}: ${v.toFixed(4)}</title></circle>`;
      if (i % step === 0 || i === series.length - 1) {
        svg += `<text x="${cx.toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#64748B" font-size="9.5">S${i + 1}</text>`;
      }
    });
    svg += `</svg>`;
    return svg;
  }

  function renderHistogramSvg(spc, width, height) {
    const W = width || 580;
    const H = height || 240;
    const padL = 44, padR = 20, padT = 26, padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    if (!spc || !spc.valid || !spc.bins || spc.bins.length === 0) {
      return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="100%"></svg>`;
    }

    const bins = spc.bins;
    const xMin = bins[0].start;
    const xMax = bins[bins.length - 1].end;
    const maxCnt = Math.max(...bins.map((b) => b.count), 1);
    const binW = bins[0].end - bins[0].start;
    const peakCurveCnt = (spc.sigmaOverall > 1e-9)
      ? ((1 / (spc.sigmaOverall * Math.sqrt(2 * Math.PI))) * spc.count * binW)
      : 0;
    const yScaleTop = Math.max(maxCnt, peakCurveCnt, 1) * 1.15;
    const xAt = (v) => padL + ((v - xMin) / Math.max(xMax - xMin, 1e-9)) * plotW;
    const yAt = (c) => padT + (1 - c / yScaleTop) * plotH;

    let svg = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">`;

    // Horizontal gridlines + baseline
    for (let g = 0; g <= 4; g++) {
      const yy = padT + (g / 4) * plotH;
      svg += `<line x1="${padL}" y1="${yy.toFixed(1)}" x2="${W - padR}" y2="${yy.toFixed(1)}" stroke="${g === 4 ? "#CBD5E1" : "#E2E8F0"}" stroke-width="${g === 4 ? "1.3" : "0.9"}"/>`;
    }

    // Bars (solid print-safe fill + crisp border so PDF never drops url(#id) gradients)
    bins.forEach((b) => {
      const bx = xAt(b.start) + 1.5;
      const bw = Math.max(2, xAt(b.end) - xAt(b.start) - 3);
      const by = yAt(b.count);
      const bh = (padT + plotH) - by;
      const isOosBin = spc.hasTol && (b.end < spc.lsl || b.start > spc.usl);
      const barFill = isOosBin ? "#FCA5A5" : "#FDA4AF";
      const barStroke = isOosBin ? "#B91C1C" : "#E11D48";
      if (b.count > 0) {
        svg += `<rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1.5, bh).toFixed(1)}" rx="2.5" fill="${barFill}" fill-opacity="0.78" stroke="${barStroke}" stroke-width="1.3"><title>${b.start.toFixed(4)} – ${b.end.toFixed(4)}: ${b.count} (${b.pct.toFixed(1)}%)</title></rect>`;
        svg += `<text x="${(bx + bw / 2).toFixed(1)}" y="${(by - 4).toFixed(1)}" text-anchor="middle" fill="#334155" font-size="9" font-weight="800">${b.count}</text>`;
      }
    });

    // Normal Bell Curve overlay
    if (spc.sigmaOverall > 1e-9) {
      const binW = bins[0].end - bins[0].start;
      const curvePts = [];
      for (let i = 0; i <= 60; i++) {
        const xv = xMin + (i / 60) * (xMax - xMin);
        const pdf = (1 / (spc.sigmaOverall * Math.sqrt(2 * Math.PI))) * Math.exp(-0.5 * Math.pow((xv - spc.mean) / spc.sigmaOverall, 2));
        const expectedCnt = pdf * spc.count * binW;
        curvePts.push(`${xAt(xv).toFixed(1)},${Math.max(padT, yAt(expectedCnt)).toFixed(1)}`);
      }
      svg += `<polyline fill="none" stroke="#0F172A" stroke-width="2" points="${curvePts.join(" ")}"/>`;
    }

    // LSL / Nominal / USL lines
    if (spc.hasTol) {
      const drawV = (val, color, lbl) => {
        const xx = xAt(val);
        if (xx < padL || xx > W - padR) return;
        svg += `<line x1="${xx.toFixed(1)}" y1="${padT}" x2="${xx.toFixed(1)}" y2="${padT + plotH}" stroke="${color}" stroke-width="1.8" stroke-dasharray="4,3"/>`;
        svg += `<text x="${xx.toFixed(1)}" y="${padT - 6}" text-anchor="middle" fill="${color}" font-size="9.5" font-weight="800">${lbl}</text>`;
      };
      drawV(spc.lsl, "#D97706", "LSL");
      drawV(spc.nominal, "#059669", "NOM");
      drawV(spc.usl, "#E11D48", "USL");
    }

    // X axis labels
    for (let i = 0; i <= 4; i++) {
      const xv = xMin + (i / 4) * (xMax - xMin);
      svg += `<text x="${xAt(xv).toFixed(1)}" y="${H - 10}" text-anchor="middle" fill="#64748B" font-size="9.5" font-family="JetBrains Mono, monospace">${xv.toFixed(4)}</text>`;
    }

    svg += `</svg>`;
    return svg;
  }

  global.CherryCore = {
    SPC_CONSTANTS,
    escapeHtml,
    formatAgId,
    formatChId,
    formatDuration,
    formatDurationFull,
    formatTimeHms,
    parseHmToMin,
    parseDateStrToIso,
    formatIsoToDmy,
    parseRecordMs,
    getTodayIso,
    parseCherryUsbFile,
    computeSpcStats,
    getActiveShifts,
    getActiveShiftAt,
    getActiveBreakAt,
    getTodayShiftBuckets,
    resolveShiftForTime,
    getPlantCalendarStatus,
    evaluateStationIdle,
    splitWindowByBreaks,
    computeHistoricalIdleReport,
    renderRunChartSvg,
    renderControlChartSvg,
    renderHistogramSvg
  };
})(window);
