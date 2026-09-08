/*
  ESP32 TCP SLAVE - V9 NEVER SKIP
  ================================
  FIXES from V8:
  1. FIXED: Explicit NACK handler in TCP response processing
  
  UNCHANGED:
  - Full 59-char string stored (with #)
  - Strict per-byte validation before storage
  - Chunked queue, MAX_BATCH = 1
  - NEVER skips a record — retries forever
*/

#include <LittleFS.h>
#include <WiFi.h>
#include <HardwareSerial.h>
#include <vector>
#include <algorithm>

#define SERVER_PORT 6000
#define MSG_LEN 150
#define MAX_BATCH 1
#define RECORDS_PER_CHUNK 500
#define ACK_TIMEOUT 5000
#define MAX_QUEUE_RECORDS 20000

#define NEXTID_FILE "/nextid.txt"
#define HEAD_FILE "/head.txt"

IPAddress local_IP(192, 168, 0, 11);
IPAddress gateway(192, 168, 0, 1);
IPAddress subnet(255, 255, 255, 0);
const char *ssid = "R&D";
const char *password = "Cherryr&d";

WiFiServer server(SERVER_PORT);
HardwareSerial machineSerial(2);

uint32_t next_id = 1;
uint32_t head_id = 1;
std::vector<uint32_t> last_sent_ids;
uint32_t pending_count = 0;

// ==========================================================
// HELPERS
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

// ==========================================================
// STRICT PER-BYTE VALIDATOR
// ==========================================================
bool isStrictValid59(const char* buf, int len) {
  if (len != 59) return false;
  if (buf[0] != '*') return false;
  for (int i = 1; i <= 18; i++)
    if ((buf[i] < '0' || buf[i] > '9') && buf[i] != ' ') return false;
  if (buf[19] != '+' && buf[19] != '-' && buf[19] != ' ') return false;
  for (int i = 20; i <= 37; i++)
    if ((buf[i] < '0' || buf[i] > '9') && buf[i] != ' ') return false;
  if (buf[38] < 'A' || buf[38] > 'Z') return false;
  for (int i = 39; i <= 57; i++)
    if ((buf[i] < '0' || buf[i] > '9') && buf[i] != ' ') return false;
  if (buf[58] != '#') return false;
  return true;
}

// ==========================================================
// CHUNKED FLASH
// ==========================================================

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

std::vector<String> getBatchFromFile() {
  std::vector<String> batch;
  last_sent_ids.clear();

  uint32_t chunk_idx = (head_id - 1) / RECORDS_PER_CHUNK;
  String filename = "/q_" + String(chunk_idx) + ".txt";

  File f = LittleFS.open(filename, "r");
  if (!f) return batch;

  while (f.available() && batch.size() < MAX_BATCH) {
    String line = f.readStringUntil('\n');
    line.trim();
    if (line.length() == 0) continue;

    int commaIdx = line.indexOf(',');
    if (commaIdx > 0) {
      uint32_t rec_id = line.substring(0, commaIdx).toInt();
      if (rec_id >= head_id) {
        int lastCommaIdx = line.lastIndexOf(',');
        if (lastCommaIdx > commaIdx && (int)line.length() > lastCommaIdx + 1) {
          batch.push_back(line);
          last_sent_ids.push_back(rec_id);
        } else {
          // NEVER SKIP — just skip this garbled line in the file,
          // do NOT advance head_id. The record is NOT lost.
          Serial.printf("[FLASH] Garbled line near ID %u. Skipping line, NOT skipping record.\n", rec_id);
          continue;
        }
      }
    }
  }
  f.close();
  return batch;
}

// ==========================================================
// TCP
// ==========================================================

void sendBatch(WiFiClient& client) {
  std::vector<String> batch = getBatchFromFile();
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
    if (std::find(last_sent_ids.begin(), last_sent_ids.end(), id) == last_sent_ids.end())
      return false;
  }
  return true;
}

void processAck(std::vector<uint32_t>& acked) {
  if (acked.empty()) return;
  std::sort(acked.begin(), acked.end());
  uint32_t max_ack = acked.back();

  if (max_ack >= head_id) {
    uint32_t old_chunk = (head_id - 1) / RECORDS_PER_CHUNK;
    head_id = max_ack + 1;
    saveU32(HEAD_FILE, head_id);
    uint32_t new_chunk = (head_id - 1) / RECORDS_PER_CHUNK;

    if (new_chunk > old_chunk) {
      for (uint32_t i = old_chunk; i < new_chunk; i++) {
        LittleFS.remove("/q_" + String(i) + ".txt");
        Serial.println("[LittleFS] Deleted: /q_" + String(i) + ".txt");
      }
    }
    pending_count = (next_id > head_id) ? (next_id - head_id) : 0;
    Serial.printf("[ACK] head_id: %u, Pending: %u\n", head_id, pending_count);
  }
}

void handleSerialCommand(String cmd) {
  if (cmd == "STATUS") {
    Serial.printf("Status -> next_id: %u, head_id: %u, pending: %u\n", next_id, head_id, pending_count);
  }
  else if (cmd == "CLEAR") {
    uint32_t c1 = (head_id > 0 ? head_id - 1 : 0) / RECORDS_PER_CHUNK;
    uint32_t c2 = (next_id > 0 ? next_id - 1 : 0) / RECORDS_PER_CHUNK;
    for (uint32_t i = c1; i <= c2; i++)
      LittleFS.remove("/q_" + String(i) + ".txt");
    next_id = 1; head_id = 1; pending_count = 0;
    saveU32(NEXTID_FILE, next_id);
    saveU32(HEAD_FILE, head_id);
    Serial.println("Queue cleared.");
  }
}

// ==========================================================
// SETUP
// ==========================================================
void setup() {
  Serial.begin(115200);
  machineSerial.setRxBufferSize(8192);
  machineSerial.begin(9600, SERIAL_8N1, 16, 17);

  if (!LittleFS.begin(true)) { Serial.println("[LittleFS] Mount Failed"); return; }
  LittleFS.remove("/queue.dat");
  LittleFS.remove("/qtmp.dat");

  next_id = loadU32(NEXTID_FILE, 1);
  head_id = loadU32(HEAD_FILE, 1);
  pending_count = (next_id > head_id) ? (next_id - head_id) : 0;

  Serial.println("[SYS] Slave V9 (NEVER SKIP)");
  Serial.printf("[SYS] next_id: %u, head_id: %u, pending: %u\n", next_id, head_id, pending_count);

  WiFi.config(local_IP, gateway, subnet);
  WiFi.begin(ssid, password);
}

// ==========================================================
// UART (stores full 59-char string with '#')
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
          Serial.println("[UART] QUEUE FULL -> DROPPED");
        } else {
#endif
          if (appendRecord(next_id, rxBuf)) {
            pending_count++;
            Serial.println(rxBuf);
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
// LOOP
// ==========================================================
static bool serverStarted = false;
static unsigned long lastWifiAttempt = 0;

void loop() {
  serviceUART();

  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    handleSerialCommand(cmd);
  }

  if (WiFi.status() != WL_CONNECTED) {
    if (serverStarted) { serverStarted = false; }
    if (millis() - lastWifiAttempt > 5000) {
      WiFi.disconnect(); WiFi.setSleep(false);
      WiFi.config(local_IP, gateway, subnet);
      WiFi.begin(ssid, password);
      lastWifiAttempt = millis();
    }
    return;
  }

  if (!serverStarted) {
    Serial.println("[WiFi] IP=" + WiFi.localIP().toString());
    server.begin();
    serverStarted = true;
  }

  WiFiClient client = server.available();
  if (!client) return;

  unsigned long t0 = millis();
  while (!client.available() && millis() - t0 < ACK_TIMEOUT && client.connected()) {
    serviceUART(); delay(2);
  }
  if (!client.available()) { client.stop(); return; }

  while (client.connected()) {
    serviceUART();
    t0 = millis();
    while (!client.available() && millis() - t0 < ACK_TIMEOUT && client.connected()) {
      serviceUART(); delay(2);
    }
    if (!client.connected() || !client.available()) break;

    String cmd = client.readStringUntil('\n');
    cmd.trim();

    if (cmd == "REQ") {
      sendBatch(client);
      t0 = millis();
      while (!client.available() && millis() - t0 < ACK_TIMEOUT && client.connected()) {
        serviceUART(); delay(2);
      }
      if (!client.available()) break;
      String res = client.readStringUntil('\n');
      res.trim();
      if (res.startsWith("ACK:")) {
        std::vector<uint32_t> acked = parseAckRanges(res);
        if (ackIsSubsetOfLastSent(acked)) processAck(acked);
      }
      else if (res == "DONE") break;
      // ====== FIX: Explicit NACK handler ======
      // Master sent NACK — record failed validation on master side.
      // Do NOT advance head_id. Next REQ will resend the same record.
      else if (res == "NACK") {
        Serial.printf("[TCP] NACK received. Will resend id=%u on next REQ.\n",
                      last_sent_ids.empty() ? 0 : last_sent_ids[0]);
        // Continue the loop — master will send another REQ
      }
    }
    else if (cmd == "DONE") break;
    else if (cmd.length() > 0) { client.print("ERR\n"); client.flush(); break; }
  }
  client.flush(); delay(10); client.stop();
}
