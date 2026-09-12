/*
  ESP32 TCP MASTER - V10 BULLETPROOF ZERO DATA LOSS
  ==================================================
  Architecture change from V9:
  
  PROBLEM: V9 called Serial.flush() + delay(25) INSIDE the TCP loop.
  With MAX_BATCH=1 on the slave and 5000 records, that's 5000 × ~75ms = 
  375 seconds of blocking. The slave's 5000ms ACK_TIMEOUT fires, the TCP 
  connection breaks, and records are silently lost or re-sent into limbo.

  SOLUTION: Decouple networking from serial output using a FreeRTOS queue.

  Core 0 (loop):  TCP networking — drains slave at wire speed, pushes 
                   validated payloads into a RAM queue, sends ACK instantly.
  Core 1 (task):  Serial printing — pops from queue, prints DATA: lines 
                   with proper USB pacing (delay + flush). Never blocks TCP.

  PROTOCOL (unchanged, wire-compatible with slave_v9):
    Master → Slave:  REQ\n
    Slave  → Master: DATA:<id>,<59-char-payload>,<2-hex-checksum>\n  or  NONE\n
    Master → Slave:  ACK:<id-ranges>\n  or  NACK\n  or  DONE\n

  SAFETY GUARANTEES:
  - Record is ACK'd to slave ONLY after it is successfully queued in RAM
  - If queue is full, master NACKs → slave resends (backpressure)
  - If parse/validation fails, master NACKs → slave resends (retry forever)
  - Duplicate detection via circular ID cache (unchanged from V9)
  - Queue depth = 512 records = ~32KB RAM — fits easily in ESP32's 320KB
*/

#include <WiFi.h>
#include <vector>
#include <algorithm>
#include <map>
#include <Preferences.h>

// ===================== CONFIGURATION =====================
#define SERVER_PORT    6000
#define TIMEOUT_MS     5000    // Must be < slave's ACK_TIMEOUT (5000ms)
#define CONNECT_MS     3000    // TCP connect timeout per slave
#define MAX_SLAVES     10
#define QUEUE_DEPTH    512     // FreeRTOS queue depth (records in RAM)
#define SERIAL_PACE_MS 20     // Delay between serial prints (USB pacing)
#define PAYLOAD_BUF_SZ 64     // Buffer size for queue items (59 chars + null + margin)

IPAddress local_IP(192, 168, 0, 10);
IPAddress gateway(192, 168, 0, 1);
IPAddress subnet(255, 255, 255, 0);
const char* ssid     = "R&D";
const char* password = "Cherryr&d";

// ===================== GLOBALS =====================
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
volatile MasterState masterState = IDLE;   // volatile: written from loop, read from task
String cmdBuffer = "";

// FreeRTOS queue: each item is a fixed-size char buffer holding one 59-char payload
QueueHandle_t serialQueue = NULL;

// Statistics (for debug monitoring)
volatile uint32_t stat_queued   = 0;  // Total records pushed to queue
volatile uint32_t stat_printed  = 0;  // Total records printed to serial
volatile uint32_t stat_nacks    = 0;  // Total NACKs sent (queue full or validation fail)
volatile uint32_t stat_dupes    = 0;  // Total duplicates skipped

// ==========================================================
// HELPERS
// ==========================================================

bool seenBefore(const String &ip, uint32_t id) {
  SlaveTracker &t = slave_trackers[ip];
  for (int i = 0; i < t.recent_count; ++i) {
    int idx = (t.recent_put - 1 - i + RECENT_ID_CACHE) % RECENT_ID_CACHE;
    if (t.recent_ids[idx] == id) return true;
  }
  // Reset tracker if IDs wrapped around or slave restarted
  if (t.last_processed_id > id + 100) {
    t.last_processed_id = 0;
    t.recent_count = 0;
    t.recent_put = 0;
  }
  return false;
}

void markSeen(const String &ip, uint32_t id) {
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

// ==========================================================
// RECORD PARSING
// ==========================================================
// Slave sends: DATA:<id>,<59-char-payload>,<2-hex-checksum>\n
// After stripping "DATA:" prefix, each record is: <id>,<payload>,<hex-cs>
// With MAX_BATCH=1, there's exactly one record per line (no ';' separators).

bool parseRecord(const String &record, String &payloadOut, uint32_t &idOut) {
  int firstComma = record.indexOf(',');
  if (firstComma <= 0) return false;

  int lastComma = record.lastIndexOf(',');
  if (lastComma <= firstComma) return false;

  String idStr      = record.substring(0, firstComma);
  String payloadStr = record.substring(firstComma + 1, lastComma);
  String csStr      = record.substring(lastComma + 1);

  // Parse ID
  char *endptr = nullptr;
  unsigned long idVal = strtoul(idStr.c_str(), &endptr, 10);
  if (endptr == idStr.c_str()) return false;  // No digits parsed

  // Verify checksum
  uint8_t rxCs = (uint8_t)strtoul(csStr.c_str(), NULL, 16);
  if (checksum8(payloadStr.c_str()) != rxCs) return false;

  payloadOut = payloadStr;
  idOut = (uint32_t)idVal;
  return true;
}

// ==========================================================
// STRICT PER-BYTE VALIDATOR (59-char payload)
// ==========================================================
// Format: *<18 digits/spaces><sign><18 digits/spaces><A-Z><19 digits/spaces>#
//         0 1----------18    19    20----------37     38   39----------57    58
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
// IP PERSISTENCE (NVS)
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
// SERIAL COMMANDS (processed on Core 0 / loop)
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

      if      (cmd == "START") { 
        masterState = RUNNING; 
        Serial.println("[DBG] START received"); 
      }
      else if (cmd == "STOP") { 
        masterState = IDLE; 
        Serial.println("[DBG] STOP received"); 
      }
      else if (cmd == "PING") { 
        Serial.println("PONG"); 
        Serial.flush(); 
      }
      else if (cmd == "ADD_IP"    && arg.length() > 0) { addIP(arg); }
      else if (cmd == "DELETE_IP" && arg.length() > 0) { deleteIP(arg); }
      else if (cmd == "CLEAR_IP") {
        slave_ips.clear(); slave_trackers.clear(); saveIPs();
      }
      else if (cmd == "LIST_IP") {
        Serial.println(String(slave_ips.size()));
        for (size_t i = 0; i < slave_ips.size(); i++) {
          Serial.println(slave_ips[i]); delay(5);
        }
      }
      else if (cmd == "STATUS") {
        Serial.printf("[DBG] queued=%u printed=%u nacks=%u dupes=%u qFree=%u/%u\n",
                      stat_queued, stat_printed, stat_nacks, stat_dupes,
                      (uint32_t)uxQueueSpacesAvailable(serialQueue), (uint32_t)QUEUE_DEPTH);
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
// FREERTOS SERIAL PRINT TASK (runs on Core 1)
// ==========================================================
// This task is the ONLY writer to Serial for DATA: lines.
// It runs independently of the TCP networking loop on Core 0.
// It paces output with delay(SERIAL_PACE_MS) + Serial.flush()
// to prevent USB buffer overruns without ever blocking TCP.

void serialPrintTask(void *pvParameters) {
  char buf[PAYLOAD_BUF_SZ];

  for (;;) {
    // Block forever waiting for next item — zero CPU when idle
    if (xQueueReceive(serialQueue, buf, portMAX_DELAY) == pdPASS) {
      Serial.print("DATA:");
      Serial.println(buf);
      Serial.flush();
      stat_printed++;
      delay(SERIAL_PACE_MS);
    }
  }
}

// ==========================================================
// TCP: Read one full line from client with timeout
// ==========================================================
// Returns empty string on timeout/disconnect.
// Uses character-by-character reading to avoid readStringUntil's
// internal timeout interference with our own timeout logic.

String readLineFromClient(WiFiClient &client, unsigned long timeoutMs) {
  String result = "";
  result.reserve(128);
  unsigned long deadline = millis() + timeoutMs;

  while (millis() < deadline) {
    if (!client.connected()) return "";

    if (client.available()) {
      char c = client.read();
      if (c == '\n') return result;
      if (c != '\r') result += c;
      // Don't reset deadline — total timeout from call start
    } else {
      delay(1);  // Yield briefly, don't spin-wait
    }
  }
  return "";  // Timeout
}

// ==========================================================
// SETUP
// ==========================================================
void setup() {
  Serial.setTxBufferSize(8192);    // Large USB TX buffer
  Serial.setRxBufferSize(1024);    // Generous RX buffer for commands
  Serial.begin(115200);
  delay(1000);
  Serial.println("[DBG] === MASTER V10 BULLETPROOF ===");

  // Create FreeRTOS queue BEFORE starting the print task
  serialQueue = xQueueCreate(QUEUE_DEPTH, PAYLOAD_BUF_SZ);
  if (serialQueue == NULL) {
    Serial.println("[DBG] FATAL: Failed to create queue!");
    while (true) delay(1000);  // Halt — can't operate without queue
  }
  Serial.printf("[DBG] Queue created: %u slots x %u bytes = %u bytes RAM\n",
                QUEUE_DEPTH, PAYLOAD_BUF_SZ, QUEUE_DEPTH * PAYLOAD_BUF_SZ);

  // Launch serial print task on Core 1 (loop() runs on Core 0 on ESP32-Arduino)
  // Stack: 4096 bytes (plenty for Serial.println + small buffer)
  // Priority: 2 (higher than loop's default 1, so prints get CPU time)
  BaseType_t taskResult = xTaskCreatePinnedToCore(
    serialPrintTask,   // Function
    "SerialPrint",     // Name
    4096,              // Stack
    NULL,              // Parameter
    2,                 // Priority (higher than loop)
    NULL,              // Task handle (not needed)
    1                  // Core 1
  );
  if (taskResult != pdPASS) {
    Serial.println("[DBG] FATAL: Failed to create SerialPrint task!");
    while (true) delay(1000);
  }
  Serial.println("[DBG] SerialPrint task started on Core 1");

  // NVS for slave IP persistence
  preferences.begin("master_config", false);
  loadIPs();
  masterState = IDLE;

  // WiFi setup
  WiFi.setSleep(false);            // Disable WiFi modem sleep for latency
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
// LOOP (Core 0 — TCP Networking)
// ==========================================================
void loop() {
  // ── 1. Always process serial commands (START/STOP/PING etc.) ──
  handleSerialInput();

  // ── 2. RSSI heartbeat every 2 seconds ──
  static unsigned long lastRssi = 0;
  if (millis() - lastRssi >= 2000) {
    lastRssi = millis();
    if (WiFi.status() == WL_CONNECTED) {
      Serial.printf("RSSI:%d\n", WiFi.RSSI());
    } else {
      Serial.println("RSSI:0");
    }
    Serial.flush();
  }

  // ── 3. WiFi reconnect ──
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.disconnect();
    WiFi.setSleep(false);
    WiFi.config(local_IP, gateway, subnet);
    WiFi.begin(ssid, password);
    unsigned long tw = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - tw < 5000) {
      handleSerialInput();   // Stay responsive during reconnect
      delay(200);
    }
    return;
  }

  // ── 4. Wait if not running or no slaves ──
  if (masterState != RUNNING || slave_ips.empty()) {
    delay(100);
    return;
  }

  // ── 5. Poll each slave ──
  for (size_t s = 0; s < slave_ips.size(); s++) {
    if (masterState != RUNNING) break;
    handleSerialInput();

    String slaveIP = slave_ips[s];
    IPAddress targetIP;
    targetIP.fromString(slaveIP);

    WiFiClient client;
    client.setNoDelay(true);   // Disable Nagle's — send ACKs immediately
    if (!client.connect(targetIP, SERVER_PORT, CONNECT_MS)) {
      continue;  // Slave unreachable, try next
    }

    // ── Drain this slave: REQ → parse → queue → ACK, repeat until NONE ──
    bool slaveDrained = false;

    while (!slaveDrained && masterState == RUNNING && client.connected()) {
      handleSerialInput();
      if (masterState != RUNNING) break;

      // ── Send REQ ──
      client.print("REQ\n");
      client.flush();

      // ── Read response line ──
      String line = readLineFromClient(client, TIMEOUT_MS);

      // Timeout or disconnect — break out, will reconnect next cycle
      if (line.length() == 0 && !client.connected()) break;
      if (line.length() == 0) break;  // Timeout

      // ── NONE response: slave queue is empty ──
      if (line == "NONE" || line.startsWith("NONE")) {
        client.print("DONE\n");
        client.flush();
        slaveDrained = true;
        break;
      }

      // ── DATA: response ──
      if (!line.startsWith("DATA:")) {
        // Unexpected response — NACK and retry
        client.print("NACK\n");
        client.flush();
        stat_nacks++;
        Serial.printf("[DBG] Unexpected response from %s: %.30s...\n", slaveIP.c_str(), line.c_str());
        continue;
      }

      // Strip "DATA:" prefix
      String recordStr = line.substring(5);
      recordStr.trim();

      if (recordStr.length() == 0) {
        client.print("NACK\n");
        client.flush();
        stat_nacks++;
        continue;
      }

      // ── Parse: split on semicolons for batch support ──
      // (Slave V9 uses MAX_BATCH=1, so typically one record, but handle multiple for robustness)
      std::vector<uint32_t> idsToAck;
      bool batchOk = true;
      int startIdx = 0;

      while (batchOk && startIdx < (int)recordStr.length()) {
        int semiIdx = recordStr.indexOf(';', startIdx);
        if (semiIdx == -1) semiIdx = recordStr.length();

        String oneRecord = recordStr.substring(startIdx, semiIdx);
        oneRecord.trim();
        startIdx = semiIdx + 1;

        if (oneRecord.length() == 0) continue;

        String payload;
        uint32_t id = 0;

        // ── Parse record: <id>,<payload>,<hex-checksum> ──
        if (!parseRecord(oneRecord, payload, id)) {
          batchOk = false;
          Serial.printf("[DBG] Parse FAIL on record from %s. NACK.\n", slaveIP.c_str());
          break;
        }

        // ── Duplicate check ──
        if (seenBefore(slaveIP, id)) {
          idsToAck.push_back(id);  // Re-ACK duplicates so slave advances
          stat_dupes++;
          continue;
        }

        // ── Strict 59-char validation ──
        if (!checkIsPristine(payload)) {
          batchOk = false;
          Serial.printf("[DBG] Pristine FAIL id=%u len=%d from %s. NACK.\n",
                        id, (int)payload.length(), slaveIP.c_str());
          break;
        }

        // ── Push to FreeRTOS queue ──
        // Copy payload into fixed-size buffer for queue
        char qBuf[PAYLOAD_BUF_SZ];
        memset(qBuf, 0, sizeof(qBuf));
        strncpy(qBuf, payload.c_str(), PAYLOAD_BUF_SZ - 1);

        // Wait up to 1000ms if queue is full (backpressure)
        if (xQueueSend(serialQueue, qBuf, pdMS_TO_TICKS(1000)) == pdPASS) {
          idsToAck.push_back(id);
          markSeen(slaveIP, id);
          stat_queued++;
        } else {
          // Queue stayed full for 1 second — NACK to tell slave to resend
          batchOk = false;
          stat_nacks++;
          Serial.printf("[DBG] Queue FULL for 1s! id=%u. NACK.\n", id);
          break;
        }
      }

      // ── Send ACK or NACK ──
      if (batchOk && !idsToAck.empty()) {
        std::sort(idsToAck.begin(), idsToAck.end());
        idsToAck.erase(std::unique(idsToAck.begin(), idsToAck.end()), idsToAck.end());
        String ackMsg = "ACK:" + buildRanges(idsToAck) + "\n";
        client.print(ackMsg);
        client.flush();
      } else {
        client.print("NACK\n");
        client.flush();
        stat_nacks++;
      }

      // No delay here! TCP runs at full speed. Pacing happens in the serial task.
    }

    // ── Clean up connection ──
    if (client.connected()) {
      client.flush();
      delay(5);
      client.stop();
    }

    // Tiny yield between slaves (not per-record!)
    delay(10);
  }
}
