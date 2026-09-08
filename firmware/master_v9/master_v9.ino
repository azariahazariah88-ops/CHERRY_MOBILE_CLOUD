/*
  ESP32 TCP MASTER - V9 ZERO DATA LOSS
  ======================================
  FIXES from V8:
  1. FIXED: static buf[] leaked stale zero bytes → now local + full memset
  2. FIXED: Data output wrapped with "DATA:" prefix for unambiguous parsing
  3. FIXED: RSSI no longer uses *..# framing (was confused with data records)
  4. FIXED: Serial.flush() after data print + increased pacing delay
  5. FIXED: All debug prints prefixed with [DBG] to never confuse Python
  
  UNCHANGED:
  - NO retry limit — resends forever until 59-char string arrives
  - Strict per-byte validation (every position checked)
  - No artificial reconstruction (full 59-char from slave)
  - Dynamic slave IPs with NVS persistence
*/

#include <WiFi.h>
#include <vector>
#include <algorithm>
#include <map>
#include <Preferences.h>

#define SERVER_PORT 6000
#define BUF_SIZE 8192
#define TIMEOUT_MS 5000
#define RECORD_MAX_LEN 256
#define MAX_SLAVES 10

IPAddress local_IP(192, 168, 0, 10);
IPAddress gateway(192, 168, 0, 1);
IPAddress subnet(255, 255, 255, 0);
const char* ssid     = "R&D";
const char* password = "Cherryr&d";

std::vector<String> slave_ips;
Preferences preferences;

const int RECENT_ID_CACHE = 256;

struct SlaveTracker {
  uint32_t last_processed_id = 0;
  uint32_t recent_ids[RECENT_ID_CACHE] = {0};
  int recent_put = 0;
  int recent_count = 0;
};

std::map<String, SlaveTracker> slave_trackers;

enum MasterState { IDLE, RUNNING };
MasterState masterState = IDLE;
String cmdBuffer = "";

// ==========================================================
// HELPERS
// ==========================================================

bool seenBefore(String ip, uint32_t id) {
  SlaveTracker &t = slave_trackers[ip];
  for (int i = 0; i < t.recent_count; ++i) {
    int idx = (t.recent_put - 1 - i + RECENT_ID_CACHE) % RECENT_ID_CACHE;
    if (t.recent_ids[idx] == id) return true;
  }
  if (t.last_processed_id > id + 100) {
    t.last_processed_id = 0;
    t.recent_count = 0;
    t.recent_put = 0;
  }
  return false;
}

void markSeen(String ip, uint32_t id) {
  SlaveTracker &t = slave_trackers[ip];
  if (id > t.last_processed_id) t.last_processed_id = id;
  t.recent_ids[t.recent_put] = id;
  t.recent_put = (t.recent_put + 1) % RECENT_ID_CACHE;
  if (t.recent_count < RECENT_ID_CACHE) ++t.recent_count;
}

uint8_t checksum8(const char* s) {
  uint8_t c = 0;
  while (*s) c ^= (uint8_t)*s++;
  return c;
}

String buildRanges(const std::vector<uint32_t> &ids) {
  if (ids.empty()) return String();
  String out = "";
  uint32_t start = ids[0], prev = ids[0];
  for (size_t i = 1; i < ids.size(); ++i) {
    uint32_t v = ids[i];
    if (v == prev + 1) { prev = v; continue; }
    out += (start == prev) ? String(start) : String(start) + "-" + String(prev);
    out += ",";
    start = prev = v;
  }
  out += (start == prev) ? String(start) : String(start) + "-" + String(prev);
  return out;
}

bool parseRecord(const char* recStart, int recLen, String &payloadOut, uint32_t &idOut) {
  if (recLen <= 0 || recLen >= RECORD_MAX_LEN) return false;
  char tmp[RECORD_MAX_LEN];
  memcpy(tmp, recStart, recLen);
  tmp[recLen] = '\0';

  char *sep1 = strchr(tmp, ',');
  if (!sep1) return false;
  char *sep2 = strrchr(tmp, ',');
  if (!sep2 || sep1 == sep2) return false;

  *sep1 = '\0'; *sep2 = '\0';
  char *idstr = tmp, *payload = sep1 + 1, *csstr = sep2 + 1;

  char *endptr = nullptr;
  unsigned long idval = strtoul(idstr, &endptr, 10);
  if (idval == 0 && idstr == endptr) return false;

  uint8_t rx_cs = (uint8_t)strtoul(csstr, NULL, 16);
  if (checksum8(payload) != rx_cs) return false;

  payloadOut = String(payload);
  idOut = (uint32_t)idval;
  return true;
}

// ==========================================================
// STRICT PER-BYTE VALIDATOR
// ==========================================================
bool checkIsPristine(const String &p) {
  if ((int)p.length() != 59)                                     return false;
  if (p[0]  != '*')                                              return false;
  for (int i = 1;  i <= 18; i++) if ((p[i] < '0' || p[i] > '9') && p[i] != ' ') return false;
  if (p[19] != '+' && p[19] != '-' && p[19] != ' ')             return false;
  for (int i = 20; i <= 37; i++) if ((p[i] < '0' || p[i] > '9') && p[i] != ' ') return false;
  if (p[38] < 'A'  || p[38] > 'Z')                              return false;
  for (int i = 39; i <= 57; i++) if ((p[i] < '0' || p[i] > '9') && p[i] != ' ') return false;
  if (p[58] != '#')                                              return false;
  return true;
}

// ==========================================================
// IP PERSISTENCE
// ==========================================================
void saveIPs() {
  String out = "";
  for (size_t i = 0; i < slave_ips.size(); i++) {
    out += slave_ips[i];
    if (i < slave_ips.size() - 1) out += ",";
  }
  preferences.putString("ips", out);
}

void loadIPs() {
  slave_ips.clear();
  String saved = preferences.getString("ips", "");
  if (saved.length() == 0) return;
  int start = 0;
  while (true) {
    int comma = saved.indexOf(',', start);
    String ip = (comma == -1) ? saved.substring(start) : saved.substring(start, comma);
    ip.trim();
    if (ip.length() > 0) {
      IPAddress tmp; if (tmp.fromString(ip)) slave_ips.push_back(ip);
    }
    if (comma == -1) break;
    start = comma + 1;
  }
}

void addIP(String ip) {
  IPAddress tmp;
  if (!tmp.fromString(ip)) return;
  for (const auto &s : slave_ips) if (s == ip) return;
  if (slave_ips.size() >= MAX_SLAVES) return;
  slave_ips.push_back(ip);
  saveIPs();
}

void deleteIP(String ip) {
  auto it = std::find(slave_ips.begin(), slave_ips.end(), ip);
  if (it != slave_ips.end()) {
    slave_ips.erase(it);
    slave_trackers.erase(ip);
    saveIPs();
  }
}

// ==========================================================
// SERIAL COMMANDS
// ==========================================================
void handleSerialInput() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      String cmdLine = cmdBuffer; cmdLine.trim();
      String cmd = cmdLine, arg = "";
      int space = cmdLine.indexOf(' ');
      if (space != -1) {
        cmd = cmdLine.substring(0, space);
        arg = cmdLine.substring(space + 1); arg.trim();
      }
      cmd.toUpperCase();

      if      (cmd == "START")                         { masterState = RUNNING; Serial.println("[DBG] START received"); }
      else if (cmd == "STOP")                          { masterState = IDLE; Serial.println("[DBG] STOP received"); }
      else if (cmd == "PING")                          { Serial.println("PONG"); Serial.flush(); }
      else if (cmd == "ADD_IP"    && arg.length() > 0) addIP(arg);
      else if (cmd == "DELETE_IP" && arg.length() > 0) deleteIP(arg);
      else if (cmd == "CLEAR_IP") {
        slave_ips.clear(); slave_trackers.clear(); saveIPs();
      }
      else if (cmd == "LIST_IP") {
        Serial.println(String(slave_ips.size()));
        for (size_t i = 0; i < slave_ips.size(); i++) {
          Serial.println(slave_ips[i]); delay(5);
        }
      }
      cmdBuffer = "";
    } else {
      cmdBuffer += c;
      if (cmdBuffer.length() > 128)
        cmdBuffer = cmdBuffer.substring(cmdBuffer.length() - 128);
    }
  }
}

// ==========================================================
// SETUP
// ==========================================================
void setup() {
  Serial.setTxBufferSize(8192);
  Serial.begin(115200);
  delay(1000);
  Serial.println("[DBG] === MASTER V9 ZERO DATA LOSS ===");

  preferences.begin("master_config", false);
  loadIPs();
  masterState = IDLE;

  WiFi.setSleep(false);
  WiFi.config(local_IP, gateway, subnet);
  WiFi.begin(ssid, password);
  Serial.println("[DBG] Connecting to WiFi...");
  unsigned long wifiStart = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - wifiStart < 15000) {
    delay(100);
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("[DBG] WiFi connected. IP: " + WiFi.localIP().toString());
  } else {
    Serial.println("[DBG] WiFi connect timeout - will retry in loop");
  }
}

// ==========================================================
// LOOP
// ==========================================================
void loop() {
  // ALWAYS process serial commands — even during WiFi reconnect
  // Otherwise START/STOP from Python get lost
  handleSerialInput();

  // ALWAYS send RSSI heartbeat (0 when disconnected)
  static unsigned long last_rssi = 0;
  if (millis() - last_rssi >= 2000) {
    last_rssi = millis();
    if (WiFi.status() == WL_CONNECTED) {
      Serial.printf("RSSI:%d\n", WiFi.RSSI());
    } else {
      Serial.println("RSSI:0");
    }
    Serial.flush();
  }

  if (WiFi.status() != WL_CONNECTED) {
    WiFi.disconnect(); WiFi.setSleep(false);
    WiFi.config(local_IP, gateway, subnet);
    WiFi.begin(ssid, password);
    unsigned long tw = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - tw < 5000) delay(200);
    return;
  }

  if (masterState != RUNNING || slave_ips.empty()) { delay(500); return; }

  for (size_t s = 0; s < slave_ips.size(); s++) {
    if (masterState != RUNNING) break;

    String slaveIP = slave_ips[s];
    IPAddress targetIP; targetIP.fromString(slaveIP);

    WiFiClient client;
    if (!client.connect(targetIP, SERVER_PORT, 3000)) continue;

    bool slave_drained = false;

    while (!slave_drained && masterState == RUNNING && client.connected()) {
      handleSerialInput();
      if (masterState != RUNNING) break;

      client.print("REQ\n");
      client.flush();

      // ====== FIX #1: STATIC buffer, FULLY zeroed every cycle ======
      // Static to avoid 8KB stack allocation (causes stack overflow)
      // Full memset each cycle — impossible to leak stale data
      static char buf[BUF_SIZE];
      memset(buf, 0, sizeof(buf));
      int idx = 0;
      bool endOfBatch = false;
      unsigned long to = millis();

      while (millis() - to < TIMEOUT_MS && idx < BUF_SIZE - 1) {
        if (masterState != RUNNING) { slave_drained = true; break; }
        while (client.available() && idx < BUF_SIZE - 1) {
          char c = client.read();
          buf[idx++] = c;
          to = millis();
          if (c == '\n') { endOfBatch = true; break; }
        }
        if (endOfBatch) break;
        delay(2);
      }

      if (slave_drained) break;
      if (!endOfBatch) { break; }  // Timeout — break cleanly, reconnect

      buf[idx] = '\0';

      if (idx == 0 || strstr(buf, "NONE")) {
        client.print("DONE\n"); client.flush();
        slave_drained = true;
        break;
      }

      // STOP-ON-FIRST-FAILURE
      std::vector<uint32_t> ids_to_ack;
      char *pos = buf;
      if (strncmp(buf, "DATA:", 5) == 0) pos += 5;
      bool batch_ok = true;

      while (batch_ok && *pos != '\0') {
        char *tokEnd = pos;
        while (*tokEnd && *tokEnd != ';' && *tokEnd != '\n' && *tokEnd != '\r') tokEnd++;

        int tokLen = tokEnd - pos;
        if (tokLen > 0) {
          String payload;
          uint32_t id = 0;

          if (!parseRecord(pos, tokLen, payload, id)) {
            batch_ok = false;
            Serial.println("[DBG] parseRecord FAIL. Will NACK and RETRY.");
            break;
          }

          if (seenBefore(slaveIP, id)) {
            ids_to_ack.push_back(id);
          } else {
            // PAYLOAD IS ALREADY FULL 59-CHAR STRING — NO RECONSTRUCTION
            if (checkIsPristine(payload)) {
              // ====== FIX #2: DATA: prefix for unambiguous framing ======
              // Python will ONLY parse lines starting with "DATA:"
              // All debug/status lines use [DBG] or other prefixes
              Serial.print("DATA:");
              Serial.println(payload);
              Serial.flush();    // FIX #4: Force USB TX buffer flush
              delay(25);         // FIX #5: Increased pacing for USB reliability
              ids_to_ack.push_back(id);
              markSeen(slaveIP, id);
            } else {
              batch_ok = false;
              Serial.printf("[DBG] isPristine FAIL id=%u len=%u. NACK+RETRY.\n",
                            id, payload.length());
              break;
            }
          }
        }
        if (*tokEnd == '\0') break;
        pos = tokEnd + 1;
        while (*pos == ';' || *pos == '\n' || *pos == '\r') pos++;
      }

      if (!ids_to_ack.empty()) {
        std::sort(ids_to_ack.begin(), ids_to_ack.end());
        ids_to_ack.erase(std::unique(ids_to_ack.begin(), ids_to_ack.end()), ids_to_ack.end());
        client.print("ACK:" + buildRanges(ids_to_ack) + "\n");
        client.flush();
      } else {
        // NACK — slave will resend the SAME record. NO LIMIT. NEVER GIVES UP.
        client.print("NACK\n");
        client.flush();
        Serial.println("[DBG] NACK sent. Slave will resend. NEVER giving up.");
      }
      delay(50);
    }

    if (client) { client.flush(); delay(10); client.stop(); }
    delay(50);
  }
}
