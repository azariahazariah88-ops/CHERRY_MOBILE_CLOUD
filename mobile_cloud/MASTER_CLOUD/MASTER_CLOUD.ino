/*
  =============================================================================
  CHERRY SPC - ESP32 FIREBASE CLOUD GATEWAY (V11 - FULLY FIXED)
  =============================================================================
  - Hardware: ESP32 (UART2 on RX=16, TX=17 for Air Gauge at 9600 baud)
  - Network: Nothing Phone (4a) Pro (DHCP Dynamic IP)
  - Cloud: Firebase Realtime Database (HTTPS REST)
  - Fixes:
      * Fixed HTTP 400: Quotes leading-zero numbers to comply with JSON RFC 8259
      * Added both string and numeric float readings (e.g. "026.0307" and 26.0307)
      * Retains LittleFS offline queue (NEVER SKIP)
      * Updates /measurements.json (History Log)
      * Updates /latest_reading.json (For live mobile gauge)
      * Updates /live_alert.json (Instant alert for REJECT or REWORK)
  =============================================================================
*/

#include <LittleFS.h>
#include <WiFi.h>
#include <HardwareSerial.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>

// ==========================================================
// 1. NETWORK & FIREBASE CONFIGURATION
// ==========================================================
const char *ssid        = "Nothing Phone (4a) Pro";
const char *password    = "12345678";

// Your exact Firebase Realtime Database host
const char* FIREBASE_HOST = "cherry-spc-cloud-default-rtdb.asia-southeast1.firebasedatabase.app";

// ==========================================================
// 2. CONSTANTS & QUEUE
// ==========================================================
#define MSG_LEN            150
#define RECORDS_PER_CHUNK  500
#define MAX_QUEUE_RECORDS  20000

#define NEXTID_FILE        "/nextid.txt"
#define HEAD_FILE          "/head.txt"

HardwareSerial machineSerial(2);

uint32_t next_id = 1;
uint32_t head_id = 1;
uint32_t pending_count = 0;

// Timing trackers
unsigned long lastWifiAttempt = 0;
unsigned long lastTransmissionTime = 0;
const unsigned long TRANSMIT_INTERVAL_MS = 100; // Spacing between uploads

// Data struct for parsed measurement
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
// 3. FLASH PERSISTENCE HELPERS
// ==========================================================
uint8_t checksum8(const char* data) {
  uint8_t chk = 0;
  while (*data) chk ^= *data++;
  return chk;
}

uint32_t loadU32(const char* path, uint32_t default_val) {
  File f = LittleFS.open(path, "r");
  if (!f) return default_val;
  String s = f.readStringUntil('\n');
  f.close();
  s.trim();
  return s.length() > 0 ? s.toInt() : default_val;
}

void saveU32(const char* path, uint32_t val) {
  File f = LittleFS.open(path, "w");
  if (f) { f.println(val); f.close(); }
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
    Serial.println("[FLASH] ERROR: Flash full!");
    return false;
  }
  return true;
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
  // Convert strings to clean numeric floats without illegal leading zeros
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
    m.is_alert ? "true" : "false",
    m.alert_type
  );
}

// ==========================================================
// 5. QUEUE RETRIEVAL & HEAD ADVANCEMENT
// ==========================================================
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

void advanceHeadRecord() {
  uint32_t old_chunk = (head_id - 1) / RECORDS_PER_CHUNK;
  head_id++;
  saveU32(HEAD_FILE, head_id);
  uint32_t new_chunk = (head_id - 1) / RECORDS_PER_CHUNK;

  if (new_chunk > old_chunk) {
    String oldFile = "/q_" + String(old_chunk) + ".txt";
    LittleFS.remove(oldFile);
    Serial.println("[LittleFS] Chunk cleared: " + oldFile);
  }

  pending_count = (next_id > head_id) ? (next_id - head_id) : 0;
  Serial.printf("[QUEUE] Head advanced to: %u (Pending: %u)\n", head_id, pending_count);
}

// ==========================================================
// 6. FIREBASE CLOUD TRANSMISSION (HTTPS REST)
// ==========================================================
bool transmitToFirebase(const Measurement& m, const char* jsonPayload) {
  if (WiFi.status() != WL_CONNECTED) return false;

  WiFiClientSecure client;
  client.setInsecure(); // Secure SSL connection without cert validation

  HTTPClient https;
  https.setTimeout(5000);

  // 1. POST record to /measurements.json (Permanent History Log)
  String measurementsUrl = "https://" + String(FIREBASE_HOST) + "/measurements.json";
  if (!https.begin(client, measurementsUrl)) return false;

  https.addHeader("Content-Type", "application/json");
  int httpCode = https.POST(jsonPayload);
  String response = https.getString();
  bool success = (httpCode == HTTP_CODE_OK || httpCode == 200 || httpCode == 201);
  https.end();

  if (!success) {
    Serial.printf("[CLOUD] ❌ Failed, HTTP Code: %d\n", httpCode);
    Serial.printf("[CLOUD] Server Error: %s\n", response.c_str());
    Serial.printf("[CLOUD] Sent JSON was: %s\n", jsonPayload);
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
      Serial.printf("[ALERT] 🚨 Live Alert sent for CNC %s (%s)\n", m.cncID, m.alert_type);
    }
  }

  return true;
}

// ==========================================================
// 7. QUEUE PROCESSOR & WI-FI RECONNECT
// ==========================================================
void checkWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;

  if (millis() - lastWifiAttempt > 5000) {
    lastWifiAttempt = millis();
    Serial.println("[WiFi] Connecting to: " + String(ssid));
    WiFi.disconnect();
    WiFi.setSleep(false);
    WiFi.begin(ssid, password);
  }
}

void processTransmissionQueue() {
  if (head_id >= next_id) return; // Queue empty

  if (millis() - lastTransmissionTime < TRANSMIT_INTERVAL_MS) return;

  char rawData[64];
  if (!getRecordById(head_id, rawData)) {
    Serial.printf("[QUEUE] Retrying ID %u...\n", head_id);
    lastTransmissionTime = millis();
    return;
  }

  Measurement m;
  if (!parseRawPacket(rawData, head_id, m)) {
    Serial.printf("[QUEUE] Invalid format on ID %u -> skipping.\n", head_id);
    advanceHeadRecord();
    return;
  }

  char jsonBuf[512];
  buildJsonPayload(m, jsonBuf, sizeof(jsonBuf));

  if (transmitToFirebase(m, jsonBuf)) {
    Serial.printf("[CLOUD] ✅ Record %u synced to Firebase! (%s, %s)\n", m.id, m.status, m.reading);
    advanceHeadRecord();
    lastTransmissionTime = millis();
  } else {
    // Retry on next cycle without advancing head_id (NEVER SKIP)
    lastTransmissionTime = millis() + 500;
  }
}

// ==========================================================
// 8. UART SERVICE (Reads Air Gauge Packets continuously)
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
        if (pending_count >= MAX_QUEUE_RECORDS) {
          Serial.println("[UART] FLASH QUEUE FULL -> DROPPED");
        } else {
#endif
          if (appendRecord(next_id, rxBuf)) {
            pending_count++;
            Serial.printf("[UART] Captured #%u: %s\n", next_id, rxBuf);
            next_id++;
            saveU32(NEXTID_FILE, next_id);
          }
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
// 9. SERIAL COMMAND CONSOLE
// ==========================================================
void handleSerialCommand(String cmd) {
  cmd.trim();
  if (cmd == "STATUS") {
    Serial.printf("Status -> next_id: %u, head_id: %u, pending: %u, WiFi: %s\n",
                  next_id, head_id, pending_count,
                  WiFi.status() == WL_CONNECTED ? "Connected" : "Disconnected");
  }
  else if (cmd == "CLEAR") {
    uint32_t c1 = (head_id > 0 ? head_id - 1 : 0) / RECORDS_PER_CHUNK;
    uint32_t c2 = (next_id > 0 ? next_id - 1 : 0) / RECORDS_PER_CHUNK;
    for (uint32_t i = c1; i <= c2; i++) {
      LittleFS.remove("/q_" + String(i) + ".txt");
    }
    next_id = 1; head_id = 1; pending_count = 0;
    saveU32(NEXTID_FILE, next_id);
    saveU32(HEAD_FILE, head_id);
    Serial.println("[SYS] Flash Queue cleared.");
  }
}

// ==========================================================
// 10. SETUP & MAIN LOOP
// ==========================================================
void setup() {
  Serial.begin(115200);

  // Initialize Air Gauge UART (RX=Pin 16, TX=Pin 17)
  machineSerial.setRxBufferSize(8192);
  machineSerial.begin(9600, SERIAL_8N1, 16, 17);

  // Mount LittleFS
  if (!LittleFS.begin(true)) {
    Serial.println("[LittleFS] Mount Failed!");
    return;
  }

  next_id = loadU32(NEXTID_FILE, 1);
  head_id = loadU32(HEAD_FILE, 1);
  pending_count = (next_id > head_id) ? (next_id - head_id) : 0;

  Serial.println("\n[SYS] CHERRY SPC - Firebase Cloud Gateway Started");
  Serial.printf("[SYS] next_id: %u, head_id: %u, pending: %u\n", next_id, head_id, pending_count);

  // Connect to Nothing Phone hotspot
  WiFi.begin(ssid, password);
}

void loop() {
  // 1. Service UART immediately (Highest Priority - Never drop sensor bytes)
  serviceUART();

  // 2. Handle interactive commands over USB Serial (STATUS / CLEAR)
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    handleSerialCommand(cmd);
  }

  // 3. Keep Wi-Fi connected to your Nothing Phone hotspot
  checkWiFi();

  // 4. Transmit queued measurements to Firebase Cloud
  if (WiFi.status() == WL_CONNECTED) {
    processTransmissionQueue();
  }
}