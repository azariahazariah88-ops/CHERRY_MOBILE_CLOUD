// ============================================================
// CHERRY SPC PC CLOUD — UNIVERSAL FIREBASE RTDB BRIDGE
// Works identically over file:// AND http://127.0.0.1 AND https://
// Uses Firebase RTDB native CORS REST API + Real-Time SSE Streaming
// Database: https://cherry-spc-cloud-default-rtdb.asia-southeast1.firebasedatabase.app
// ============================================================

(function (global) {
  "use strict";

  const FIREBASE_DB_URL = "https://cherry-spc-cloud-default-rtdb.asia-southeast1.firebasedatabase.app";

  function sanitizeForFirebase(obj) {
    if (obj === null || obj === undefined) return null;
    if (typeof obj !== "object") return obj;
    if (Array.isArray(obj)) {
      return obj.map(sanitizeForFirebase).filter((v) => v !== undefined);
    }
    const clean = {};
    Object.keys(obj).forEach((k) => {
      const v = obj[k];
      if (v === undefined || typeof v === "function") return;
      // Firebase RTDB forbids . $ # [ ] / in keys (pipe | IS allowed and used by Mobile App!)
      const safeKey = String(k).replace(/[.$#\[\]\/]/g, "_");
      if (!safeKey) return;
      clean[safeKey] = sanitizeForFirebase(v);
    });
    return clean;
  }

  function encodePathSegment(seg) {
    return encodeURIComponent(String(seg || "").trim());
  }

  async function rtdbGet(path, queryStr) {
    const url = `${FIREBASE_DB_URL}/${path}.json${queryStr ? "?" + queryStr : ""}`;
    const res = await fetch(url, { method: "GET", cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status} reading ${path}`);
    return await res.json();
  }

  async function rtdbPut(path, data) {
    const url = `${FIREBASE_DB_URL}/${path}.json`;
    const res = await fetch(url, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(sanitizeForFirebase(data))
    });
    if (!res.ok) {
      const txt = await res.text().catch(() => "");
      throw new Error(`HTTP ${res.status} writing ${path}: ${txt}`);
    }
    return await res.json();
  }

  async function rtdbPatch(path, data) {
    const url = `${FIREBASE_DB_URL}/${path}.json`;
    const res = await fetch(url, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data)
    });
    if (!res.ok) {
      const txt = await res.text().catch(() => "");
      throw new Error(`HTTP ${res.status} patching ${path}: ${txt}`);
    }
    return await res.json();
  }

  async function rtdbDelete(path) {
    const url = `${FIREBASE_DB_URL}/${path}.json`;
    const res = await fetch(url, { method: "DELETE" });
    if (!res.ok) throw new Error(`HTTP ${res.status} deleting ${path}`);
    return true;
  }

  function notifyErr(label, err) {
    console.warn("[Cherry PC Cloud]", label, err);
    if (typeof global.showToast === "function") {
      global.showToast(`Cloud sync (${label}): ${err && err.message ? err.message : err}`, "err");
    }
  }

  function safeMobileKey(mobile) {
    const digits = String(mobile || "").replace(/\D/g, "");
    return digits.length > 10 ? digits.slice(-10) : digits;
  }

  function safeAccountKey(email) {
    if (typeof global.encodeFirebaseSafeKey === "function") {
      return global.encodeFirebaseSafeKey(email);
    }
    return String(email || "").trim().toLowerCase().replace(/[^a-z0-9]/g, "_");
  }

  let isConnected = false;
  let lastMeasSig = "";
  let lastMeasKeysSig = "";
  let lastCfgSig = "";
  let lastAuthSig = "";
  let measCache = {};
  let configWriteSeq = 0;
  let authWriteSeq = 0;
  let initialMeasLoaded = false;
  let prevMeasKeys = new Set();
  let prevMeasSigs = new Map();
  let initialLatestSse = false;
  let lastLatestSseSig = "";

  function setConnectedState(ok) {
    if (isConnected !== ok) {
      isConnected = ok;
      if (typeof global.onCloudConnectionChange === "function") {
        global.onCloudConnectionChange(ok);
      }
    } else if (ok && typeof global.onCloudConnectionChange === "function") {
      global.onCloudConnectionChange(true);
    }
  }

  const cloud = {
    ready: true,
    isFirebase: true,
    dbUrl: FIREBASE_DB_URL,

    // -------- AUTH (/cherry_spc_auth) --------
    auth: {
      readAll: async () => {
        const val = (await rtdbGet("cherry_spc_auth")) || {};
        setConnectedState(true);
        return {
          __authoritative: true,
          organization: val.organization || null,
          accounts: val.accounts || {},
          user_access: val.user_access || {}
        };
      },
      writeOrganization: (org) => {
        authWriteSeq++;
        return rtdbPut("cherry_spc_auth/organization", org).catch((e) => notifyErr("Organization", e));
      },
      writeAccount: (email, acc) => {
        const key = safeAccountKey(email);
        if (!key) return Promise.resolve();
        authWriteSeq++;
        return rtdbPut(`cherry_spc_auth/accounts/${encodePathSegment(key)}`, acc)
          .catch((e) => notifyErr("Account", e));
      },
      writeUserAccess: (mobile, entry) => {
        const key = safeMobileKey(mobile);
        if (!key) return Promise.resolve();
        authWriteSeq++;
        return rtdbPut(`cherry_spc_auth/user_access/${encodePathSegment(key)}`, entry)
          .catch((e) => notifyErr("User Access", e));
      },
      removeUserAccess: (mobile) => {
        const key = safeMobileKey(mobile);
        if (!key) return Promise.resolve();
        authWriteSeq++;
        return rtdbDelete(`cherry_spc_auth/user_access/${encodePathSegment(key)}`)
          .catch((e) => notifyErr("Remove User Access", e));
      }
    },

    // -------- CONFIG & MASTERS (/cherry_spc_config) --------
    config: {
      readAll: async () => {
        try {
          const val = await rtdbGet("cherry_spc_config");
          setConnectedState(true);
          return val || {};
        } catch (e) {
          console.warn("[Cherry PC Cloud] Config read failed:", e);
          return null;
        }
      },
      writePath: (subPath, data) => {
        configWriteSeq++;
        const payload = sanitizeForFirebase(data);
        if (payload === null) {
          return rtdbDelete(`cherry_spc_config/${subPath}`)
            .catch((e) => notifyErr(subPath, e));
        }
        return rtdbPut(`cherry_spc_config/${subPath}`, payload)
          .catch((e) => notifyErr(subPath, e));
      },
      writeTolerances: (d) => cloud.config.writePath("tolerances", d),
      writeIdle: (d) => cloud.config.writePath("idle", d),
      writeStationStatus: (d) => cloud.config.writePath("station_status", d),
      writeShift: (d) => cloud.config.writePath("shift", d),
      writeCalendar: (d) => cloud.config.writePath("plant_calendar", d),
      writeOperators: (d) => cloud.config.writePath("operators", d),
      writeMachines: (d) => cloud.config.writePath("machines", d),
      writeItems: (d) => cloud.config.writePath("items", d),
      writeProcesses: (d) => cloud.config.writePath("processes", d),
      writeCustomers: (d) => cloud.config.writePath("customers", d),
      writeComponentSetup: (d) => cloud.config.writePath("component_setup", d),
      writeAirgauges: (d) => cloud.config.writePath("airgauges", d),
      writeRunCharts: (d) => cloud.config.writePath("run_charts", d),
      writeStationActivity: (d) => cloud.config.writePath("station_activity", d),
      writeIdleLogDay: (dayIso, d) => cloud.config.writePath(`idle_logs/${encodePathSegment(dayIso)}`, d),
      writeIdleLogs: (d) => cloud.config.writePath("idle_logs", d)
    },

    // -------- MEASUREMENTS (/measurements & /latest_reading) --------
    measurements: {
      readLatest: async (limit) => {
        const lim = limit || 1500;
        const val = await rtdbGet("measurements", `orderBy=%22%24key%22&limitToLast=${lim}`);
        setConnectedState(true);
        return val || {};
      },
      pushOne: async (rec) => {
        const id = rec.record_id || (`PC_${Date.now()}_${Math.floor(Math.random() * 100000)}`);
        const payload = sanitizeForFirebase({
          airgauge_id: rec.airgauge_id || rec.agId || "AG-01",
          channel_no: rec.channel_no || rec.chId || "CH-01",
          reading_val: parseFloat(rec.reading) || 0,
          reading_str: String(rec.reading || "0.0000"),
          drawing_val: parseFloat(rec.drawing) || 25.0,
          drawing_str: String(rec.drawing || "25.0000"),
          offset_val: parseFloat(rec.offset) || 0,
          status: String(rec.status || "ACCEPTED").toUpperCase(),
          machine_id: String(rec.machine_id || rec.cnc || "--"),
          component_id: String(rec.component_id || rec.comp || "PART"),
          item_name: String(rec.item || ""),
          customer_name: String(rec.customer || ""),
          process_name: String(rec.process || ""),
          user_id: String(rec.user_id || rec.user || "--"),
          utl: String(rec.utl || ""),
          ltl: String(rec.ltl || ""),
          date: String(rec.date || ""),
          time: String(rec.time || ""),
          source: String(rec.source || "USB_PC"),
          timestamp: rec.timestamp || Date.now()
        });
        await rtdbPut(`measurements/${encodePathSegment(id)}`, payload);
        return { id, payload };
      },
      pushBatch: async (records) => {
        let lastPayload = null;
        let uploaded = 0;
        for (const rec of records) {
          const res = await cloud.measurements.pushOne(rec);
          lastPayload = res.payload;
          uploaded++;
        }
        if (lastPayload) {
          try {
            await rtdbPut("latest_reading", lastPayload);
          } catch (e) {}
        }
        // Immediately refresh measurements after upload
        pollAllOnce();
        return uploaded;
      },
      deleteByIds: async (ids) => {
        const cleanIds = Array.from(new Set(
          (Array.isArray(ids) ? ids : []).map((x) => String(x || "").trim()).filter((x) => x && !x.startsWith("LOCAL_"))
        ));
        if (cleanIds.length === 0) return 0;

        const CHUNK_SIZE = 200;
        for (let i = 0; i < cleanIds.length; i += CHUNK_SIZE) {
          const chunk = cleanIds.slice(i, i + CHUNK_SIZE);
          const patchObj = {};
          chunk.forEach((id) => { patchObj[id] = null; });
          try {
            await rtdbPatch("measurements", patchObj);
          } catch (patchErr) {
            await Promise.all(chunk.map((id) => rtdbDelete(`measurements/${encodePathSegment(id)}`)));
          }
          chunk.forEach((id) => {
            delete measCache[id];
            prevMeasKeys.delete(id);
            prevMeasSigs.delete(id);
          });
        }

        try {
          const remaining = await rtdbGet("measurements", "shallow=true");
          if (!remaining || typeof remaining !== "object" || Object.keys(remaining).length === 0) {
            await rtdbDelete("latest_reading").catch(() => {});
            lastLatestSseSig = "";
          }
        } catch (e) {}

        await pollAllOnce(true);
        return cleanIds.length;
      }
    },

    // Manual force refresh
    refreshNow: () => pollAllOnce(true)
  };

  global.CHERRY_PC_CLOUD = cloud;

  // ============================================================
  // REAL-TIME SYNC ENGINE (Initial Load + SSE + Low-Bandwidth Polling)
  // ============================================================
  async function pollAllOnce(forceFullMeas) {
    const startAuthSeq = authWriteSeq;
    const startCfgSeq = configWriteSeq;
    try {
      const [authRes, cfgRes, measShallow] = await Promise.all([
        cloud.auth.readAll(),
        rtdbGet("cherry_spc_config"),
        forceFullMeas || !initialMeasLoaded
          ? rtdbGet("measurements", "orderBy=%22%24key%22&limitToLast=3000")
          : rtdbGet("measurements", "shallow=true")
      ]);

      setConnectedState(true);

      if (startAuthSeq === authWriteSeq) {
        const authSig = JSON.stringify(authRes || {});
        if (authSig !== lastAuthSig) {
          lastAuthSig = authSig;
          if (typeof global.onCloudAuthSnapshot === "function") {
            global.onCloudAuthSnapshot(authRes);
          }
        }
      }

      if (startCfgSeq === configWriteSeq) {
        const cfgSig = JSON.stringify(cfgRes || {});
        if (cfgSig !== lastCfgSig) {
          lastCfgSig = cfgSig;
          if (typeof global.onCloudConfigSnapshot === "function") {
            global.onCloudConfigSnapshot(cfgRes || {});
          }
        }
      }

      if (forceFullMeas || !initialMeasLoaded) {
        const fullObj = (measShallow && typeof measShallow === "object") ? measShallow : {};
        const fullKeys = Object.keys(fullObj);
        lastMeasKeysSig = `${fullKeys.length}|${fullKeys[0] || ""}|${fullKeys[fullKeys.length - 1] || ""}`;
        handleMeasurementsMap(fullObj);
      } else {
        const shObj = (measShallow && typeof measShallow === "object") ? measShallow : {};
        const shKeys = Object.keys(shObj);
        const shSig = `${shKeys.length}|${shKeys[0] || ""}|${shKeys[shKeys.length - 1] || ""}`;
        if (shSig !== lastMeasKeysSig) {
          lastMeasKeysSig = shSig;
          const fullMeas = shKeys.length > 0
            ? await rtdbGet("measurements", "orderBy=%22%24key%22&limitToLast=3000")
            : {};
          handleMeasurementsMap(fullMeas || {});
        }
      }
    } catch (err) {
      console.warn("[Cherry PC Cloud] Poll warning:", err);
      setConnectedState(false);
    }
  }

  function handleMeasurementsMap(rawObj) {
    const mObj = (rawObj && typeof rawObj === "object") ? rawObj : {};
    measCache = mObj;
    const mKeys = Object.keys(mObj);
    const measSig = `${mKeys.length}|${mKeys[mKeys.length - 1] || ""}|${JSON.stringify(mKeys.length ? mObj[mKeys[mKeys.length - 1]] : "")}`;
    if (measSig === lastMeasSig) return;
    lastMeasSig = measSig;

    const wallNow = Date.now();
    const byRecordId = {};
    const nextKeys = new Set();
    const nextSigs = new Map();
    let liveSeq = 0;
    mKeys.forEach((k) => {
      const rec = mObj[k];
      if (!rec || typeof rec !== "object") return;
      const sig = JSON.stringify(rec);
      nextKeys.add(k);
      nextSigs.set(k, sig);
      if (initialMeasLoaded && (!prevMeasKeys.has(k) || prevMeasSigs.get(k) !== sig)) {
        const src = String(rec.source || "").toUpperCase();
        if (src !== "USB_PC" && src !== "USB_TXT") {
          byRecordId[k] = wallNow + (liveSeq++);
        }
      }
    });
    const isInitial = !initialMeasLoaded;
    initialMeasLoaded = true;
    prevMeasKeys = nextKeys;
    prevMeasSigs = nextSigs;

    if (typeof global.onCloudMeasurementsSnapshot === "function") {
      global.onCloudMeasurementsSnapshot(mObj, { isInitial, byRecordId, arrivedAt: wallNow });
    }
  }

  // Real-time Server-Sent Events (SSE) stream on /latest_reading for instant sub-second updates!
  function startRealtimeSse() {
    if (typeof EventSource === "undefined") return;
    try {
      const es = new EventSource(`${FIREBASE_DB_URL}/latest_reading.json`);
      es.addEventListener("put", (evt) => {
        setConnectedState(true);
        try {
          const parsed = evt && evt.data ? JSON.parse(evt.data) : null;
          const payload = parsed && parsed.path === "/" ? parsed.data : (parsed ? parsed.data : null);
          const sig = payload ? JSON.stringify(payload) : "";
          if (!initialLatestSse) {
            initialLatestSse = true;
            lastLatestSseSig = sig;
          } else if (payload && typeof payload === "object" && sig !== lastLatestSseSig) {
            lastLatestSseSig = sig;
            const src = String(payload.source || "").toUpperCase();
            if (src !== "USB_PC" && src !== "USB_TXT" && typeof global.onCloudLatestReadingLive === "function") {
              global.onCloudLatestReadingLive(payload, Date.now());
            }
          } else if (!payload) {
            lastLatestSseSig = "";
          }
        } catch (e) {}

        // Fetch fresh delta immediately when a new reading lands
        rtdbGet("measurements", "orderBy=%22%24key%22&limitToLast=3000")
          .then((measRes) => {
            const fullObj = (measRes && typeof measRes === "object") ? measRes : {};
            const fullKeys = Object.keys(fullObj);
            lastMeasKeysSig = `${fullKeys.length}|${fullKeys[0] || ""}|${fullKeys[fullKeys.length - 1] || ""}`;
            handleMeasurementsMap(fullObj);
          })
          .catch(() => {});
      });
      es.addEventListener("patch", () => pollAllOnce());
      es.onerror = () => {
        // Polling loop keeps sync alive seamlessly if SSE reconnects
      };
    } catch (e) {
      console.warn("[Cherry PC Cloud] SSE fallback to polling:", e);
    }
  }

  function startSyncEngine() {
    pollAllOnce();
    startRealtimeSse();
    // Resilient 3-second sync loop for config, auth & measurements across PC + Mobile
    setInterval(pollAllOnce, 3000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(startSyncEngine, 80));
  } else {
    setTimeout(startSyncEngine, 80);
  }
})(window);
