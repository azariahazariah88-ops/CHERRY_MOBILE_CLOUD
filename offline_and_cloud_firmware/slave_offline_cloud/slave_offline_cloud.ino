/*
  =============================================================================
  CHERRY SPC - HYBRID FIRMWARE: SLAVE (OFFLINE TCP + CLOUD FIREBASE)
  =============================================================================
  Dual-Path Industrial Architecture:
  
  1. OFFLINE LOCAL PATH (100% Local Intranet - No Internet Required):
     - Receives 59-byte raw inspection strings from Arduino/Air Gauge on UART2 (RX=16, TX=17 @ 9600 baud).
     - Validates strictly and queues into LittleFS flash storage.
     - Serves TCP port 6000 for Master ESP32 queries.
     - When Master queries "REQ", streams data over TCP and waits for "ACK:<id>".
     - Advances head_id_master upon Master ACK.
     - Completely unaffected if 4G internet goes down or loses signal!
  
  2. ONLINE CLOUD PATH (Firebase Realtime Database via 4G Dongle Hotspot):
     - Runs as an independent FreeRTOS task on Core 0 (background upload).
     - Does NOT block UART reception or local TCP Master communication.
     - Formats raw 59-byte packets into RFC 8259 JSON (fixes leading-zero issues).
     - Uploads to Firebase Realtime Database via HTTPS REST:
         * POST /measurements.json   (Permanent inspection history log)
         * PUT  /latest_reading.json (Real-time live mobile dashboard)
         * PUT  /live_alert.json     (Instant alerts on REJECT / REWORK)
     - Advances head_id_cloud upon successful Firebase HTTP 200/201 response.
  
  3. DUAL-HEAD ZERO DATA LOSS QUEUE:
     - Independent heads: /head_m.txt (Master) and /head_c.txt (Cloud).
     - Chunks (/q_X.txt) are deleted ONLY when BOTH Master AND Cloud have processed them:
       min(head_id_master, head_id_cloud) > (X + 1) * RECORDS_PER_CHUNK.
     - If internet drops for hours, PC keeps receiving local data. Cloud catches up when internet returns.
     - If PC is off, Cloud keeps receiving live data. PC catches up when turned on.
  =============================================================================
*/

#include <LittleFS.h>
#include <WiFi.h>
#include <WiFiUdp.h>
#include <ESPmDNS.h>
#include <HardwareSerial.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <vector>
#include <algorithm>

// ==========================================================
// 1. NETWORK & FIREBASE CONFIGURATION
// ==========================================================

// --- MODE SWITCH: Set to true for Router/Company Wi-Fi, false for Dongle ---
#define ROUTER_NETWORK_MODE  true   // Set to 'true' to use your "Cherry2.4" Wi-Fi

#if ROUTER_NETWORK_MODE
  // -------------------------------------------------------------------------
  // COMPANY WI-FI CONFIGURATION (DHCP Mode for Cherry2.4)
  // -------------------------------------------------------------------------
  const char *ssid        = "Cherry2.4";        // Company Wi-Fi SSID
  const char *password    = "Cherry22";         // Company Wi-Fi Password

  // DHCP Mode (Router assigns IP, Gateway, Subnet & DNS automatically):
  #define USE_STATIC_IP   false
  IPAddress local_IP(192, 168, 10, 11);         // Only used if USE_STATIC_IP is true
  IPAddress gateway(192, 168, 10, 1);
  IPAddress subnet(255, 255, 255, 0);
  IPAddress primaryDNS(8, 8, 8, 8);
  IPAddress secondaryDNS(192, 168, 10, 1);

#else
  // -------------------------------------------------------------------------
  // FACTORY PRODUCTION MODE (Fixed Static IP for 4G Dongle / R&D Network)
  // -------------------------------------------------------------------------
  const char *ssid        = "R&D";          // Production 4G Dongle SSID
  const char *password    = "Cherryr&d";    // Production 4G Dongle Password

  #define USE_STATIC_IP   true              // Static IP for fixed factory intranet
  IPAddress local_IP(192, 168, 0, 11);
  IPAddress gateway(192, 168, 0, 1);
  IPAddress subnet(255, 255, 255, 0);
  IPAddress primaryDNS(192, 168, 0, 1);     // Dongle Gateway DNS
  IPAddress secondaryDNS(8, 8, 8, 8);       // Public DNS fallback
#endif

// Your exact Firebase Realtime Database Host
const char* FIREBASE_HOST = "cherry-spc-cloud-default-rtdb.asia-southeast1.firebasedatabase.app";

// ==========================================================
// 2. CONSTANTS & QUEUE DEFINITIONS
// ==========================================================
#define SERVER_PORT        6000
#define DISCOVERY_PORT     6001
#define MSG_LEN            150
#define MAX_BATCH          1
#define RECORDS_PER_CHUNK  500
#define ACK_TIMEOUT        5000
#define MAX_QUEUE_RECORDS  20000

#define NEXTID_FILE        "/nextid.txt"
#define HEAD_MASTER_FILE   "/head_m.txt"
#define HEAD_CLOUD_FILE    "/head_c.txt"

// Hardware Serial 2 for Arduino / Air Gauge communication
HardwareSerial machineSerial(2);
WiFiServer server(SERVER_PORT);
WiFiUDP udpBeacon;

// Queue pointers
uint32_t next_id         = 1;
uint32_t head_id_master  = 1;
uint32_t head_id_cloud   = 1;
uint32_t pending_master  = 0;
uint32_t pending_cloud   = 0;

std::vector<uint32_t> last_sent_master_ids;

// Thread-safety mutex for LittleFS access across Core 0 and Core 1
SemaphoreHandle_t fsMutex = NULL;

// Data structure for parsed measurement
struct Measurement {
  uint32_t id;
  char timeStr[9];       // "HH:MM:SS"
  char dateStr[11];      // "DD/MM/YY"
  int airgauge_id;
  int channel_no;
  int offset_val;
  char drawing_val[12];  // "026.0000"
  char reading[12];      // "026.0307"
  char status[12];       // "ACCEPTED", "REJECTED", "REWORK", "UNKNOWN"
  char status_code;      // 'A', 'B', 'C'
  char compID[16];       // Trimmed component ID
  char userID[8];
  char cncID[8];
  bool is_alert;         // true if REJECTED or REWORK
  const char* alert_type;// "REJECT", "REWORK", or "NONE"
};

// ==========================================================
// 3. PERSISTENCE HELPERS
// ==========================================================
uint8_t checksum8(const char* data) {
  uint8_t chk = 0;
  while (*data) chk ^= (uint8_t)*data++;
  return chk;
}

uint32_t loadU32(const char* path, uint32_t default_val) {
  File f = LittleFS.open(path, "r");
  if (!f) return default_val;
  String s = f.readStringUntil('\n');
  f.close();
  s.trim();
  return s.length() > 0 ? (uint32_t)s.toInt() : default_val;
}

void saveU32(const char* path, uint32_t val) {
  File f = LittleFS.open(path, "w");
  if (f) {
    f.println(val);
    f.close();
  }
}

// Prune chunk files that BOTH Master and Cloud have finished reading
void pruneChunksIfSafe() {
  uint32_t min_head = std::min(head_id_master, head_id_cloud);
  if (min_head <= 1) return;

  uint32_t safe_chunk = (min_head - 1) / RECORDS_PER_CHUNK;
  static uint32_t last_pruned_chunk = 0;

  for (uint32_t c = last_pruned_chunk; c < safe_chunk; c++) {
    String fname = "/q_" + String(c) + ".txt";
    if (LittleFS.exists(fname)) {
      LittleFS.remove(fname);
      Serial.printf("[LittleFS] Pruned chunk %u (Both Master & Cloud finished): %s\n", c, fname.c_str());
    }
  }
  last_pruned_chunk = safe_chunk;
}

bool appendRecord(uint32_t id, const char* data) {
  uint32_t chunk_idx = (id - 1) / RECORDS_PER_CHUNK;
  String filename = "/q_" + String(chunk_idx) + ".txt";

  File f = LittleFS.open(filename, "a");
  if (!f) return false;

  uint8_t chk = checksum8(data);
  size_t written = f.printf("%u,%s,%02X\n", id, data, chk);
  f.close();

  if (written == 0) {
    Serial.println("[FLASH] ERROR: Flash write failed (storage full?)");
    return false;
  }
  return true;
}

bool getRecordById(uint32_t target_id, char* outRawData) {
  uint32_t chunk_idx = (target_id - 1) / RECORDS_PER_CHUNK;
  String filename = "/q_" + String(chunk_idx) + ".txt";

  File f = LittleFS.open(filename, "r");
  if (!f) return false;

  bool found = false;
  while (f.available()) {
    String line = f.readStringUntil('\n');
    line.trim();
    if (line.length() == 0) continue;

    int commaIdx = line.indexOf(',');
    if (commaIdx > 0) {
      uint32_t rec_id = line.substring(0, commaIdx).toInt();
      if (rec_id == target_id) {
        int secondComma = line.indexOf(',', commaIdx + 1);
        if (secondComma > commaIdx) {
          String rawStr = line.substring(commaIdx + 1, secondComma);
          strncpy(outRawData, rawStr.c_str(), 60);
          outRawData[59] = '\0';
          found = true;
          break;
        }
      }
    }
  }
  f.close();
  return found;
}

// ==========================================================
// 4. PACKET VALIDATION & PARSING
// ==========================================================
bool isStrictValid59(const char* buf, int len) {
  if (len != 59) return false;
  if (buf[0] != '*') return false;
  for (int i = 1; i <= 18; i++)
    if ((buf[i] < '0' || buf[i] > '9') && buf[i] != ' ') return false;
  if (buf[19] != '+' && buf[19] != '-' && buf[19] != ' ' && (buf[19] < '0' || buf[19] > '9')) return false;
  for (int i = 20; i <= 37; i++)
    if ((buf[i] < '0' || buf[i] > '9') && buf[i] != ' ') return false;
  if (buf[38] < 'A' || buf[38] > 'Z') return false;
  for (int i = 39; i <= 57; i++)
    if ((buf[i] < '0' || buf[i] > '9') && buf[i] != ' ' && buf[i] != 'A' && buf[i] != 'B') return false;
  if (buf[58] != '#') return false;
  return true;
}

bool parseRawPacket(const char* buf, uint32_t rec_id, Measurement& m) {
  if (!isStrictValid59(buf, 59)) return false;

  m.id = rec_id;

  // Time: HH:MM:SS
  snprintf(m.timeStr, sizeof(m.timeStr), "%c%c:%c%c:%c%c",
           buf[1], buf[2], buf[3], buf[4], buf[5], buf[6]);

  // Date: DD/MM/YY
  snprintf(m.dateStr, sizeof(m.dateStr), "%c%c/%c%c/%c%c",
           buf[8], buf[9], buf[10], buf[11], buf[12], buf[13]);

  // AirGauge ID (buf[14..16])
  char agBuf[4] = { buf[14], buf[15], buf[16], '\0' };
  m.airgauge_id = atoi(agBuf);

  // Channel No (buf[17..18])
  char chBuf[3] = { buf[17], buf[18], '\0' };
  m.channel_no = atoi(chBuf);

  // Offset Value (buf[19..21], e.g. "+05", "-03", "+25")
  char offBuf[4] = { buf[19], buf[20], buf[21], '\0' };
  m.offset_val = atoi(offBuf);

  // Drawing value: buf[22..28] (7 chars -> e.g. 026.0000)
  snprintf(m.drawing_val, sizeof(m.drawing_val), "%c%c%c.%c%c%c%c",
           buf[22], buf[23], buf[24], buf[25], buf[26], buf[27], buf[28]);

  // Reading: buf[31..37] (7 chars -> e.g. 026.0307)
  snprintf(m.reading, sizeof(m.reading), "%c%c%c.%c%c%c%c",
           buf[31], buf[32], buf[33], buf[34], buf[35], buf[36], buf[37]);

  // Status conversion (buf[38])
  m.status_code = toupper(buf[38]);
  if (m.status_code == 'A') {
    strcpy(m.status, "ACCEPTED");
    m.is_alert = false;
    m.alert_type = "NONE";
  } else if (m.status_code == 'B') {
    strcpy(m.status, "REJECTED");
    m.is_alert = true;
    m.alert_type = "REJECT";
  } else if (m.status_code == 'C') {
    strcpy(m.status, "REWORK");
    m.is_alert = true;
    m.alert_type = "REWORK";
  } else {
    strcpy(m.status, "UNKNOWN");
    m.is_alert = false;
    m.alert_type = "NONE";
  }

  // Component ID: buf[39..48] (trimmed)
  char rawComp[11];
  memcpy(rawComp, &buf[39], 10);
  rawComp[10] = '\0';
  for (int i = 9; i >= 0 && rawComp[i] == ' '; i--) rawComp[i] = '\0';
  strncpy(m.compID, rawComp, sizeof(m.compID));

  // User ID: buf[49..51]
  snprintf(m.userID, sizeof(m.userID), "%c%c%c", buf[49], buf[50], buf[51]);

  // CNC Machine ID: buf[52..53]
  snprintf(m.cncID, sizeof(m.cncID), "%c%c", buf[52], buf[53]);

  return true;
}

// Convert Measurement struct into strictly compliant JSON (RFC 8259)
int buildJsonPayload(const Measurement& m, char* outJson, size_t maxLen) {
  float clean_reading = atof(m.reading);
  float clean_drawing = atof(m.drawing_val);

  return snprintf(outJson, maxLen,
    "{"
      "\"record_id\":%u,"
      "\"time\":\"%s\","
      "\"date\":\"%s\","
      "\"airgauge_id\":%d,"
      "\"channel_no\":%d,"
      "\"offset_val\":%d,"
      "\"drawing_str\":\"%s\","
      "\"drawing_val\":%.4f,"
      "\"reading_str\":\"%s\","
      "\"reading_val\":%.4f,"
      "\"status\":\"%s\","
      "\"status_code\":\"%c\","
      "\"component_id\":\"%s\","
      "\"user_id\":\"%s\","
      "\"machine_id\":\"%s\","
      "\"slave_ip\":\"%s\","
      "\"alert\":%s,"
      "\"alert_type\":\"%s\""
    "}",
    m.id,
    m.timeStr,
    m.dateStr,
    m.airgauge_id,
    m.channel_no,
    m.offset_val,
    m.drawing_val,
    clean_drawing,
    m.reading,
    clean_reading,
    m.status,
    m.status_code,
    m.compID,
    m.userID,
    m.cncID,
    WiFi.localIP().toString().c_str(),
    m.is_alert ? "true" : "false",
    m.alert_type
  );
}

// ==========================================================
// 5. MASTER TCP SERVICE (Core 1)
// ==========================================================
std::vector<String> getBatchForMaster() {
  std::vector<String> batch;
  last_sent_master_ids.clear();

  while (head_id_master < next_id && batch.empty()) {
    uint32_t chunk_idx = (head_id_master - 1) / RECORDS_PER_CHUNK;
    String filename = "/q_" + String(chunk_idx) + ".txt";

    File f = LittleFS.open(filename, "r");
    if (f) {
      while (f.available() && batch.size() < MAX_BATCH) {
        String line = f.readStringUntil('\n');
        line.trim();
        if (line.length() == 0) continue;

        int commaIdx = line.indexOf(',');
        if (commaIdx > 0) {
          uint32_t rec_id = line.substring(0, commaIdx).toInt();
          if (rec_id >= head_id_master) {
            int lastCommaIdx = line.lastIndexOf(',');
            if (lastCommaIdx > commaIdx && (int)line.length() > lastCommaIdx + 1) {
              batch.push_back(line);
              last_sent_master_ids.push_back(rec_id);
            } else {
              Serial.printf("[MASTER-TCP] Garbled line near ID %u. Skipping line, NOT skipping record.\n", rec_id);
              continue;
            }
          }
        }
      }
      f.close();
    }

    if (batch.empty()) {
      uint32_t next_chunk_start = (chunk_idx + 1) * RECORDS_PER_CHUNK + 1;
      uint32_t new_head = (next_chunk_start < next_id) ? next_chunk_start : next_id;
      Serial.printf("[MASTER-TCP] Missing/empty chunk %s at head %u -> advancing head_id_master to %u\n",
                    filename.c_str(), head_id_master, new_head);
      head_id_master = new_head;
      saveU32(HEAD_MASTER_FILE, head_id_master);
      pending_master = (next_id > head_id_master) ? (next_id - head_id_master) : 0;
    }
  }
  return batch;
}

void sendBatchToMaster(WiFiClient& client) {
  std::vector<String> batch;
  xSemaphoreTake(fsMutex, portMAX_DELAY);
  batch = getBatchForMaster();
  xSemaphoreGive(fsMutex);

  if (batch.empty()) {
    client.print("NONE\n");
    client.flush();
    return;
  }

  client.print("DATA:");
  for (size_t i = 0; i < batch.size(); i++) {
    client.print(batch[i]);
    if (i < batch.size() - 1) client.print(";");
  }
  client.print("\n");
  client.flush();
}

std::vector<uint32_t> parseAckRanges(String res) {
  std::vector<uint32_t> acked;
  res.replace("ACK:", "");
  char* str = strdup(res.c_str());
  char* token = strtok(str, ",");
  while (token != NULL) {
    String t = String(token);
    int dash = t.indexOf('-');
    if (dash > 0) {
      uint32_t s = t.substring(0, dash).toInt();
      uint32_t e = t.substring(dash + 1).toInt();
      for (uint32_t i = s; i <= e; i++) acked.push_back(i);
    } else {
      acked.push_back(t.toInt());
    }
    token = strtok(NULL, ",");
  }
  free(str);
  return acked;
}

bool ackIsSubsetOfLastSent(const std::vector<uint32_t>& acked) {
  for (uint32_t id : acked) {
    if (std::find(last_sent_master_ids.begin(), last_sent_master_ids.end(), id) == last_sent_master_ids.end())
      return false;
  }
  return true;
}

void processMasterAck(std::vector<uint32_t>& acked) {
  if (acked.empty()) return;
  std::sort(acked.begin(), acked.end());
  uint32_t max_ack = acked.back();

  if (max_ack >= head_id_master) {
    xSemaphoreTake(fsMutex, portMAX_DELAY);
    head_id_master = max_ack + 1;
    saveU32(HEAD_MASTER_FILE, head_id_master);
    pruneChunksIfSafe();
    pending_master = (next_id > head_id_master) ? (next_id - head_id_master) : 0;
    xSemaphoreGive(fsMutex);
    Serial.printf("[MASTER-ACK] Offline Master ACK'd up to ID %u (Pending: %u)\n", max_ack, pending_master);
  }
}

// ==========================================================
// 6. CLOUD FIREBASE SERVICE (Core 0 Background Task)
// ==========================================================
bool transmitToFirebase(const Measurement& m, const char* jsonPayload) {
  if (WiFi.status() != WL_CONNECTED) return false;

  WiFiClientSecure client;
  client.setInsecure(); // SSL without certificate verification

  HTTPClient https;
  https.setTimeout(6000);

  // 1. POST record to /measurements.json (Permanent inspection history log)
  String measurementsUrl = "https://" + String(FIREBASE_HOST) + "/measurements.json";
  if (!https.begin(client, measurementsUrl)) return false;

  https.addHeader("Content-Type", "application/json");
  int httpCode = https.POST(jsonPayload);
  String response = https.getString();
  bool success = (httpCode == HTTP_CODE_OK || httpCode == 200 || httpCode == 201);
  https.end();

  if (!success) {
    Serial.printf("[CLOUD] ❌ Failed to POST measurement ID %u, HTTP Code: %d\n", m.id, httpCode);
    return false;
  }

  // 2. PUT latest reading to /latest_reading.json (For live mobile gauge)
  String latestUrl = "https://" + String(FIREBASE_HOST) + "/latest_reading.json";
  if (https.begin(client, latestUrl)) {
    https.addHeader("Content-Type", "application/json");
    https.PUT(jsonPayload);
    https.end();
  }

  // 3. If REJECT or REWORK, update /live_alert.json (Triggers Mobile Push Notification)
  if (m.is_alert) {
    String alertUrl = "https://" + String(FIREBASE_HOST) + "/live_alert.json";
    if (https.begin(client, alertUrl)) {
      https.addHeader("Content-Type", "application/json");
      https.PUT(jsonPayload);
      https.end();
      Serial.printf("[ALERT] 🚨 Live Alert sent to Mobile Cloud for CNC %s (%s)\n", m.cncID, m.alert_type);
    }
  }

  return true;
}

void cloudTask(void *pvParameters) {
  Serial.println("[CLOUD] FreeRTOS Cloud Task started on Core 0");

  for (;;) {
    // Check Wi-Fi status
    if (WiFi.status() != WL_CONNECTED) {
      vTaskDelay(pdMS_TO_TICKS(1000));
      continue;
    }

    uint32_t target_id = 0;
    uint32_t cur_next  = 0;

    // Check if cloud queue has work
    xSemaphoreTake(fsMutex, portMAX_DELAY);
    target_id = head_id_cloud;
    cur_next  = next_id;
    xSemaphoreGive(fsMutex);

    if (target_id >= cur_next) {
      // Nothing pending for Cloud, yield
      vTaskDelay(pdMS_TO_TICKS(50));
      continue;
    }

    // Retrieve raw record from flash
    char rawData[64] = {0};
    bool found = false;

    xSemaphoreTake(fsMutex, portMAX_DELAY);
    found = getRecordById(target_id, rawData);
    xSemaphoreGive(fsMutex);

    if (!found) {
      // Skip missing record so queue doesn't hang
      Serial.printf("[CLOUD] Record ID %u missing -> advancing head_id_cloud\n", target_id);
      xSemaphoreTake(fsMutex, portMAX_DELAY);
      head_id_cloud++;
      saveU32(HEAD_CLOUD_FILE, head_id_cloud);
      pruneChunksIfSafe();
      pending_cloud = (next_id > head_id_cloud) ? (next_id - head_id_cloud) : 0;
      xSemaphoreGive(fsMutex);
      vTaskDelay(pdMS_TO_TICKS(10));
      continue;
    }

    Measurement m;
    if (!parseRawPacket(rawData, target_id, m)) {
      Serial.printf("[CLOUD] Record ID %u invalid format -> advancing head_id_cloud\n", target_id);
      xSemaphoreTake(fsMutex, portMAX_DELAY);
      head_id_cloud++;
      saveU32(HEAD_CLOUD_FILE, head_id_cloud);
      pruneChunksIfSafe();
      pending_cloud = (next_id > head_id_cloud) ? (next_id - head_id_cloud) : 0;
      xSemaphoreGive(fsMutex);
      vTaskDelay(pdMS_TO_TICKS(10));
      continue;
    }

    char jsonBuf[512];
    buildJsonPayload(m, jsonBuf, sizeof(jsonBuf));

    // Upload to Firebase
    if (transmitToFirebase(m, jsonBuf)) {
      xSemaphoreTake(fsMutex, portMAX_DELAY);
      head_id_cloud++;
      saveU32(HEAD_CLOUD_FILE, head_id_cloud);
      pruneChunksIfSafe();
      pending_cloud = (next_id > head_id_cloud) ? (next_id - head_id_cloud) : 0;
      xSemaphoreGive(fsMutex);
      Serial.printf("[CLOUD] ✅ Record %u synced to Firebase! (%s, %s) Pending: %u\n",
                    m.id, m.status, m.reading, pending_cloud);
      vTaskDelay(pdMS_TO_TICKS(40)); // Yield briefly between cloud uploads
    } else {
      // Internet / Firebase issue: wait 1 second before retrying (NEVER SKIP)
      vTaskDelay(pdMS_TO_TICKS(1000));
    }
  }
}

// ==========================================================
// 7. UART SERVICE (Reads Air Gauge from Arduino on RX=16, TX=17)
// ==========================================================
void serviceUART() {
  static char rxBuf[MSG_LEN];
  static int rxIdx = 0;

  while (machineSerial.available()) {
    char c = machineSerial.read();

    if (c == '*') {
      rxIdx = 0;
      rxBuf[rxIdx++] = c;
    }
    else if (c == '#') {
      rxBuf[rxIdx++] = '#';
      rxBuf[rxIdx] = '\0';

      if (isStrictValid59(rxBuf, rxIdx)) {
#if MAX_QUEUE_RECORDS > 0
        if (pending_master >= MAX_QUEUE_RECORDS && pending_cloud >= MAX_QUEUE_RECORDS) {
          Serial.println("[UART] FLASH QUEUE FULL -> DROPPED");
        } else {
#endif
          xSemaphoreTake(fsMutex, portMAX_DELAY);
          if (appendRecord(next_id, rxBuf)) {
            Serial.printf("[UART] Captured #%u: %s\n", next_id, rxBuf);
            // DIRECT USB STREAMING: Stream directly to PC if CHERRY_SPC.py is connected to this ESP32 via USB
            Serial.printf("DATA:%s\n", rxBuf);
            Serial.flush();
            next_id++;
            saveU32(NEXTID_FILE, next_id);
            pending_master = (next_id > head_id_master) ? (next_id - head_id_master) : 0;
            pending_cloud  = (next_id > head_id_cloud)  ? (next_id - head_id_cloud)  : 0;
          }
          xSemaphoreGive(fsMutex);
#if MAX_QUEUE_RECORDS > 0
        }
#endif
      } else {
        Serial.printf("[UART] REJECTED len=%d: %s\n", rxIdx, rxBuf);
      }
      rxIdx = 0;
    }
    else if (c == '\r' || c == '\n') { }
    else if (rxIdx < MSG_LEN - 1) { rxBuf[rxIdx++] = c; }
    else { rxIdx = 0; }
  }
}

// ==========================================================
// 8. SERIAL CONSOLE COMMANDS
// ==========================================================
void handleSerialCommand(String cmd) {
  cmd.trim();
  cmd.toUpperCase();
  if (cmd == "PING") {
    Serial.println("PONG");
    Serial.flush();
  }
  else if (cmd == "START") {
    Serial.println("[DBG] START received");
  }
  else if (cmd == "STOP") {
    Serial.println("[DBG] STOP received");
  }
  else if (cmd == "STATUS") {
    Serial.println("================= SLAVE STATUS =================");
    Serial.printf("Next ID: %u\n", next_id);
    Serial.printf("Master Head: %u (Pending for PC: %u)\n", head_id_master, pending_master);
    Serial.printf("Cloud Head:  %u (Pending for Firebase: %u)\n", head_id_cloud, pending_cloud);
    Serial.printf("Wi-Fi Status: %s | IP: %s | RSSI: %d dBm\n",
                  WiFi.status() == WL_CONNECTED ? "CONNECTED" : "DISCONNECTED",
                  WiFi.localIP().toString().c_str(),
                  WiFi.RSSI());
    Serial.println("================================================");
  }
  else if (cmd == "CLEAR") {
    xSemaphoreTake(fsMutex, portMAX_DELAY);
    uint32_t c1 = (std::min(head_id_master, head_id_cloud) > 0 ? std::min(head_id_master, head_id_cloud) - 1 : 0) / RECORDS_PER_CHUNK;
    uint32_t c2 = (next_id > 0 ? next_id - 1 : 0) / RECORDS_PER_CHUNK;
    for (uint32_t i = c1; i <= c2; i++) {
      LittleFS.remove("/q_" + String(i) + ".txt");
    }
    next_id = 1;
    head_id_master = 1;
    head_id_cloud = 1;
    pending_master = 0;
    pending_cloud = 0;
    saveU32(NEXTID_FILE, next_id);
    saveU32(HEAD_MASTER_FILE, head_id_master);
    saveU32(HEAD_CLOUD_FILE, head_id_cloud);
    xSemaphoreGive(fsMutex);
    Serial.println("[SYS] Flash queues cleared! Reset all heads to 1.");
  }
}

// ==========================================================
// 9. SETUP
// ==========================================================
void setup() {
  Serial.begin(115200);
  delay(1000);

  // FreeRTOS Mutex for LittleFS thread-safety
  fsMutex = xSemaphoreCreateMutex();

  // Air Gauge UART (RX=16, TX=17 @ 9600 baud)
  machineSerial.setRxBufferSize(8192);
  machineSerial.begin(9600, SERIAL_8N1, 16, 17);

  // Mount LittleFS
  if (!LittleFS.begin(true)) {
    Serial.println("[LittleFS] Mount Failed!");
    return;
  }
  LittleFS.remove("/queue.dat");
  LittleFS.remove("/qtmp.dat");

  // Load head and next IDs
  next_id        = loadU32(NEXTID_FILE, 1);
  head_id_master = loadU32(HEAD_MASTER_FILE, 1);
  head_id_cloud  = loadU32(HEAD_CLOUD_FILE, 1);
  pending_master = (next_id > head_id_master) ? (next_id - head_id_master) : 0;
  pending_cloud  = (next_id > head_id_cloud)  ? (next_id - head_id_cloud)  : 0;

  Serial.println("\n[SYS] =========================================");
  Serial.println("[SYS] CHERRY SPC - HYBRID SLAVE (TCP + CLOUD)");
  Serial.println("[SYS] =========================================");
  Serial.printf("[SYS] next_id: %u | master_head: %u (Pending: %u) | cloud_head: %u (Pending: %u)\n",
                next_id, head_id_master, pending_master, head_id_cloud, pending_cloud);

  // Wi-Fi Event Monitor
  WiFi.onEvent([](WiFiEvent_t event, WiFiEventInfo_t info) {
    if (event == ARDUINO_EVENT_WIFI_STA_CONNECTED) {
      Serial.println("\n[WiFi-Event] Connected to Router AP!");
    } else if (event == ARDUINO_EVENT_WIFI_STA_GOT_IP) {
      Serial.printf("[WiFi-Event] DHCP IP Assigned: %s\n", WiFi.localIP().toString().c_str());
    } else if (event == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
      Serial.printf("\n[WiFi-Event] Disconnected (Reason code: %d)\n", info.wifi_sta_disconnected.reason);
    }
  });

  // Wi-Fi Connection (DHCP / Station Mode for Company Wi-Fi)
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setTxPower(WIFI_POWER_19_5dBm);
#if USE_STATIC_IP
  WiFi.config(local_IP, gateway, subnet, primaryDNS, secondaryDNS);
#else
  WiFi.config(INADDR_NONE, INADDR_NONE, INADDR_NONE); // Ensure clean DHCP
#endif
  WiFi.begin(ssid, password);
  Serial.println("[WiFi] Connecting to: " + String(ssid));

  // Launch Core 0 Cloud Upload Task
  xTaskCreatePinnedToCore(
    cloudTask,        // Function
    "CloudUpload",    // Name
    12288,            // Stack size (12KB for HTTPS / mbedTLS + LittleFS)
    NULL,             // Parameter
    1,                // Priority
    NULL,             // Task handle
    0                 // Pinned to Core 0
  );
}

// ==========================================================
// 10. LOOP (Core 1 - Local Offline TCP Master Service)
// ==========================================================
static bool serverStarted = false;
static unsigned long lastWifiAttempt = 0;
static unsigned long lastBeaconMs = 0;

void serviceDiscoveryBeacon() {
  // Reply immediately if Master sends a UDP discovery ping
  int pktSize = udpBeacon.parsePacket();
  if (pktSize > 0) {
    char pktBuf[64];
    int len = udpBeacon.read(pktBuf, sizeof(pktBuf) - 1);
    if (len > 0) {
      pktBuf[len] = '\0';
      if (strncmp(pktBuf, "CHERRY_DISCOVER", 15) == 0) {
        String msg = "CHERRY_SLAVE:" + WiFi.localIP().toString() + ":" + String(SERVER_PORT);
        udpBeacon.beginPacket(udpBeacon.remoteIP(), DISCOVERY_PORT);
        udpBeacon.print(msg);
        udpBeacon.endPacket();
      }
    }
  }

  // Broadcast Slave presence every 2 seconds for instant zero-config Master sync
  if (millis() - lastBeaconMs >= 2000) {
    lastBeaconMs = millis();
    String msg = "CHERRY_SLAVE:" + WiFi.localIP().toString() + ":" + String(SERVER_PORT);
    IPAddress bcast((uint32_t)WiFi.localIP() | ~(uint32_t)WiFi.subnetMask());
    udpBeacon.beginPacket(bcast, DISCOVERY_PORT);
    udpBeacon.print(msg);
    udpBeacon.endPacket();
    udpBeacon.beginPacket(IPAddress(255, 255, 255, 255), DISCOVERY_PORT);
    udpBeacon.print(msg);
    udpBeacon.endPacket();
  }
}

void loop() {
  // 1. Service UART immediately (highest priority, non-blocking)
  serviceUART();

  // 1b. Transmit RSSI heartbeat every 2 seconds for PC UI signal bar (if plugged in via USB)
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

  // 2. Process USB debug commands
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    handleSerialCommand(cmd);
  }

  // 3. Wi-Fi Health Check & Auto-Reconnect
  if (WiFi.status() != WL_CONNECTED) {
    if (serverStarted) {
      serverStarted = false;
      udpBeacon.stop();
      MDNS.end();
    }
    if (millis() - lastWifiAttempt > 15000) {
      WiFi.disconnect();
      WiFi.mode(WIFI_STA);
#if USE_STATIC_IP
      WiFi.config(local_IP, gateway, subnet, primaryDNS, secondaryDNS);
#else
      WiFi.config(INADDR_NONE, INADDR_NONE, INADDR_NONE);
#endif
      WiFi.begin(ssid, password);
      lastWifiAttempt = millis();
    }
    return; // Safely wait for Wi-Fi before servicing TCP server (prevents kernel panic/reset!)
  }

  // 4. Start TCP Server, mDNS & Discovery Beacon once Wi-Fi is connected
  if (!serverStarted) {
    WiFi.setSleep(false);
    server.begin();
    udpBeacon.begin(DISCOVERY_PORT);
    if (MDNS.begin("cherry-slave")) {
      MDNS.addService("cherryspc", "tcp", SERVER_PORT);
    }
    serverStarted = true;
    Serial.println("\n[WiFi] =========================================");
    Serial.printf("[WiFi] Connected to: %s\n", ssid);
    Serial.printf("[WiFi] Slave DHCP IP:      %s\n", WiFi.localIP().toString().c_str());
    Serial.printf("[WiFi] Gateway IP:         %s\n", WiFi.gatewayIP().toString().c_str());
    Serial.printf("[WiFi] DNS Server:         %s\n", WiFi.dnsIP().toString().c_str());
    Serial.printf("[WiFi] Signal (RSSI):      %d dBm\n", WiFi.RSSI());
    Serial.println("[WiFi] Firebase Cloud:     READY -> Streaming to Mobile App");
    Serial.printf("[WiFi] Offline Master:     READY -> TCP %s:%d (Auto-Discovery ON)\n", WiFi.localIP().toString().c_str(), SERVER_PORT);
    Serial.println("[WiFi] =========================================\n");
  }

  // 4b. Broadcast Slave IP so Master finds it automatically on DHCP
  serviceDiscoveryBeacon();

  // 5. Handle Offline Master TCP Connections
  WiFiClient client = server.available();
  if (!client) return;

  client.setNoDelay(true); // Disable Nagle's algorithm for instant response
  unsigned long t0 = millis();

  while (!client.available() && millis() - t0 < ACK_TIMEOUT && client.connected()) {
    serviceUART();
    delay(2);
  }
  if (!client.available()) {
    client.stop();
    return;
  }

  while (client.connected()) {
    serviceUART();
    t0 = millis();
    while (!client.available() && millis() - t0 < ACK_TIMEOUT && client.connected()) {
      serviceUART();
      delay(2);
    }
    if (!client.connected() || !client.available()) break;

    String cmd = client.readStringUntil('\n');
    cmd.trim();

    if (cmd == "REQ") {
      sendBatchToMaster(client);
      t0 = millis();
      while (!client.available() && millis() - t0 < ACK_TIMEOUT && client.connected()) {
        serviceUART();
        delay(2);
      }
      if (!client.available()) break;

      String res = client.readStringUntil('\n');
      res.trim();

      if (res.startsWith("ACK:")) {
        std::vector<uint32_t> acked = parseAckRanges(res);
        if (ackIsSubsetOfLastSent(acked)) {
          processMasterAck(acked);
        }
      }
      else if (res == "DONE") {
        break;
      }
      else if (res == "NACK") {
        Serial.printf("[MASTER-TCP] NACK received. Will resend id=%u on next REQ.\n",
                      last_sent_master_ids.empty() ? 0 : last_sent_master_ids[0]);
      }
    }
    else if (cmd == "DONE") {
      break;
    }
    else if (cmd.length() > 0) {
      client.print("ERR\n");
      client.flush();
      break;
    }
  }

  client.flush();
  delay(5);
  client.stop();
}
