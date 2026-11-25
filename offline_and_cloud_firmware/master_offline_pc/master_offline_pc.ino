/*
  =============================================================================
  CHERRY SPC - OFFLINE MASTER FIRMWARE (FOR PC DESKTOP DASHBOARD)
  =============================================================================
  Dual-Core FreeRTOS Architecture:
  
  Core 0 (Networking & Command Loop):
  - Connects to Wi-Fi network (Dongle / Local Router / Hotspot).
  - Listens for PC commands over USB Serial (115200 baud):
      * "START"    -> Starts polling Slaves
      * "STOP"     -> Stops polling Slaves
      * "PING"     -> Replies "PONG"
      * "ADD_IP"   -> Adds a Slave IP address to NVS memory
      * "LIST_IP"  -> Lists all configured Slave IPs
      * "CLEAR_IP" -> Clears all configured Slave IPs
      * "STATUS"   -> Reports RAM queue health and packet counters
  - Connects to Slave ESP32 at port 6000 (default: 192.168.0.11).
  - Sends "REQ\n", receives "DATA:<id>,<59-byte-data>,<hex-checksum>\n".
  - Strictly validates checksum and 59-character format.
  - Pushes validated payload into FreeRTOS RAM Queue (512 slots).
  - Sends instant "ACK:<id>\n" back to Slave.
  
  Core 1 (USB Serial Streaming Task):
  - Pops 59-byte records from FreeRTOS Queue.
  - Formats output: "DATA:*...#\n".
  - Paces output with 20ms delay + Serial.flush() to ensure PC python buffer
    (CHERRY_SPC.py) never drops a single byte.
  - Fully decoupled: TCP never blocks on Serial, Serial never blocks on TCP!
  =============================================================================
*/

#include <WiFi.h>
#include <WiFiUdp.h>
#include <ESPmDNS.h>
#include <vector>
#include <algorithm>
#include <map>
#include <Preferences.h>

// ==========================================================
// 1. NETWORK & HARDWARE CONFIGURATION
// ==========================================================

// --- MODE SWITCH: Set to true for Router/Company Wi-Fi, false for Dongle ---
#define ROUTER_NETWORK_MODE  true   // Set to 'true' to use your "Cherry2.4" Wi-Fi

#if ROUTER_NETWORK_MODE
  // -------------------------------------------------------------------------
  // COMPANY WI-FI CONFIGURATION (DHCP Mode for Cherry2.4)
  // -------------------------------------------------------------------------
  const char* ssid     = "Cherry2.4";        // Company Wi-Fi SSID
  const char* password = "Cherry22";         // Company Wi-Fi Password

  // DHCP Mode (Router assigns IP, Gateway, Subnet & DNS automatically):
  #define USE_STATIC_IP false
  IPAddress local_IP(192, 168, 10, 12);      // Only used if USE_STATIC_IP is true
  IPAddress gateway(192, 168, 10, 1);
  IPAddress subnet(255, 255, 255, 0);
  IPAddress primaryDNS(8, 8, 8, 8);
  IPAddress secondaryDNS(192, 168, 10, 1);

  // Fallback Slave IP (Master auto-discovers Slave's DHCP IP via UDP/mDNS/Scan)
  const char* DEFAULT_SLAVE_IP = "192.168.10.11";

#else
  // -------------------------------------------------------------------------
  // FACTORY PRODUCTION MODE (Fixed Static IP for 4G Dongle / R&D Router)
  // -------------------------------------------------------------------------
  const char* ssid     = "R&D";          // Must match Slave Wi-Fi SSID
  const char* password = "Cherryr&d";    // Must match Slave Wi-Fi Password

  #define USE_STATIC_IP true
  IPAddress local_IP(192, 168, 0, 10);
  IPAddress gateway(192, 168, 0, 1);
  IPAddress subnet(255, 255, 255, 0);
  IPAddress primaryDNS(8, 8, 8, 8);
  IPAddress secondaryDNS(192, 168, 0, 1);

  // Default Slave IP to connect to out of the box in production
  const char* DEFAULT_SLAVE_IP = "192.168.0.11";
#endif

// ==========================================================
// 2. TIMING & QUEUE CONSTANTS
// ==========================================================
#define SERVER_PORT    6000
#define DISCOVERY_PORT 6001
#define TIMEOUT_MS     5000    // Slave ACK timeout limit
#define CONNECT_MS     3000    // TCP connection timeout per slave
#define MAX_SLAVES     10
#define QUEUE_DEPTH    512     // FreeRTOS queue depth (records in RAM)
#define SERIAL_PACE_MS 20      // Delay between serial prints (USB pacing for CHERRY_SPC.py)
#define PAYLOAD_BUF_SZ 64      // Buffer size for queue items (59 chars + null + margin)

// ==========================================================
// 3. GLOBALS & DATA STRUCTURES
// ==========================================================
std::vector<String> slave_ips;
Preferences preferences;
WiFiUDP udpListen;
bool autoDiscovered = false;
bool scanForSlave();

const int RECENT_ID_CACHE = 256;

struct SlaveTracker {
  uint32_t last_processed_id = 0;
  uint32_t recent_ids[RECENT_ID_CACHE] = {0};
  int recent_put = 0;
  int recent_count = 0;
};

std::map<String, SlaveTracker> slave_trackers;

enum MasterState { IDLE, RUNNING };
volatile MasterState masterState = RUNNING;   // Default RUNNING so it begins streaming on boot
String cmdBuffer = "";

// FreeRTOS queue for serial decoupling
QueueHandle_t serialQueue = NULL;

// Telemetry counters
volatile uint32_t stat_queued   = 0;  // Records pushed to queue
volatile uint32_t stat_printed  = 0;  // Records sent to PC
volatile uint32_t stat_nacks    = 0;  // NACKs sent
volatile uint32_t stat_dupes    = 0;  // Duplicates ignored

// ==========================================================
// 4. DUPLICATE & CHECKSUM HELPERS
// ==========================================================
bool seenBefore(const String &ip, uint32_t id) {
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
// 5. PACKET PARSING & VALIDATION
// ==========================================================
bool parseRecord(const String &record, String &payloadOut, uint32_t &idOut) {
  int firstComma = record.indexOf(',');
  if (firstComma <= 0) return false;

  int lastComma = record.lastIndexOf(',');
  if (lastComma <= firstComma) return false;

  String idStr      = record.substring(0, firstComma);
  String payloadStr = record.substring(firstComma + 1, lastComma);
  String csStr      = record.substring(lastComma + 1);

  char *endptr = nullptr;
  unsigned long idVal = strtoul(idStr.c_str(), &endptr, 10);
  if (endptr == idStr.c_str()) return false;

  uint8_t rxCs = (uint8_t)strtoul(csStr.c_str(), NULL, 16);
  if (checksum8(payloadStr.c_str()) != rxCs) return false;

  payloadOut = payloadStr;
  idOut = (uint32_t)idVal;
  return true;
}

// Strict 59-byte check: *<18 digits/spaces><sign><18 digits/spaces><A-Z><19 digits/spaces>#
bool checkIsPristine(const String &p) {
  if ((int)p.length() != 59) return false;
  if (p[0]  != '*') return false;
  for (int i = 1;  i <= 18; i++) if ((p[i] < '0' || p[i] > '9') && p[i] != ' ') return false;
  if (p[19] != '+' && p[19] != '-' && p[19] != ' ' && (p[19] < '0' || p[19] > '9')) return false;
  for (int i = 20; i <= 37; i++) if ((p[i] < '0' || p[i] > '9') && p[i] != ' ') return false;
  if (p[38] < 'A'  || p[38] > 'Z') return false;
  for (int i = 39; i <= 57; i++) if ((p[i] < '0' || p[i] > '9') && p[i] != ' ') return false;
  if (p[58] != '#') return false;
  return true;
}

// ==========================================================
// 6. NVS SLAVE IP STORAGE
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
  if (saved.length() == 0) {
    // If no IPs saved, add default slave IP (will be updated automatically via DHCP discovery)
    slave_ips.push_back(DEFAULT_SLAVE_IP);
    saveIPs();
    return;
  }
  int start = 0;
  while (true) {
    int comma = saved.indexOf(',', start);
    String ip = (comma == -1) ? saved.substring(start) : saved.substring(start, comma);
    ip.trim();
    if (ip.length() > 0) {
      IPAddress tmp;
      if (tmp.fromString(ip)) slave_ips.push_back(ip);
    }
    if (comma == -1) break;
    start = comma + 1;
  }
  if (slave_ips.empty()) {
    slave_ips.push_back(DEFAULT_SLAVE_IP);
    saveIPs();
  }
}

void setDiscoveredSlaveIP(const String &ip) {
  IPAddress tmp;
  if (!tmp.fromString(ip)) return;
  for (const auto &s : slave_ips) {
    if (s == ip) {
      autoDiscovered = true;
      return;
    }
  }
  // Replace stale single default/old DHCP IP when auto-discovering
  if (!autoDiscovered && slave_ips.size() <= 1) {
    slave_ips.clear();
    slave_ips.push_back(ip);
  } else if (slave_ips.size() < MAX_SLAVES) {
    slave_ips.push_back(ip);
  }
  saveIPs();
  autoDiscovered = true;
  Serial.printf("[DBG] 🎯 Auto-discovered Slave at %s:%d (saved for DHCP)\n", ip.c_str(), SERVER_PORT);
}

void addIP(String ip) {
  IPAddress tmp;
  if (!tmp.fromString(ip)) return;
  for (const auto &s : slave_ips) if (s == ip) return;
  if (slave_ips.size() >= MAX_SLAVES) return;
  slave_ips.push_back(ip);
  saveIPs();
  Serial.println("IP ADDED: " + ip);
}

void deleteIP(String ip) {
  auto it = std::find(slave_ips.begin(), slave_ips.end(), ip);
  if (it != slave_ips.end()) {
    slave_ips.erase(it);
    slave_trackers.erase(ip);
    saveIPs();
    Serial.println("IP REMOVED: " + ip);
  }
}

// ==========================================================
// 7. SERIAL COMMAND HANDLER (Core 0)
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
        Serial.println("[MASTER] All Slave IPs cleared.");
      }
      else if (cmd == "LIST_IP") {
        Serial.printf("COUNT: %u\n", (uint32_t)slave_ips.size());
        for (size_t i = 0; i < slave_ips.size(); i++) {
          Serial.println(slave_ips[i]); delay(5);
        }
      }
      else if (cmd == "SCAN") {
        scanForSlave();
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
// 8. FREERTOS SERIAL PRINT TASK (Runs on Core 1)
// ==========================================================
void serialPrintTask(void *pvParameters) {
  char buf[PAYLOAD_BUF_SZ];

  for (;;) {
    if (xQueueReceive(serialQueue, buf, portMAX_DELAY) == pdPASS) {
      Serial.printf("DATA:%s\n", buf);
      Serial.flush();
      stat_printed++;
      delay(SERIAL_PACE_MS); // Safe USB pacing for CHERRY_SPC.py
    }
  }
}

// ==========================================================
// 9. TCP CLIENT LINE READER
// ==========================================================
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
    } else {
      delay(1);
    }
  }
  return "";
}

// ==========================================================
// 10. SETUP
// ==========================================================
void setup() {
  Serial.setTxBufferSize(8192);
  Serial.setRxBufferSize(1024);
  Serial.begin(115200);
  delay(250);
  Serial.println("\n[DBG] =========================================");
  Serial.println("[DBG] CHERRY SPC - OFFLINE MASTER (PC GATEWAY)");
  Serial.println("[DBG] =========================================");

  // Initialize FreeRTOS Queue
  serialQueue = xQueueCreate(QUEUE_DEPTH, PAYLOAD_BUF_SZ);
  if (serialQueue == NULL) {
    Serial.println("[DBG] FATAL: Failed to create FreeRTOS serial queue!");
    while (true) delay(1000);
  }

  // Create Serial Print Task on Core 1
  BaseType_t taskResult = xTaskCreatePinnedToCore(
    serialPrintTask,
    "SerialPrint",
    4096,
    NULL,
    2,
    NULL,
    1
  );

  if (taskResult != pdPASS) {
    Serial.println("[DBG] FATAL: Failed to start SerialPrint task!");
    while (true) delay(1000);
  }

  // Load configured Slave IPs
  preferences.begin("master_config", false);
  loadIPs();
  Serial.printf("[DBG] Loaded %u Slave IP(s). Target #1: %s\n",
                (uint32_t)slave_ips.size(), slave_ips.empty() ? "NONE" : slave_ips[0].c_str());

  // Wi-Fi Event Monitor for transparent debugging
  WiFi.onEvent([](WiFiEvent_t event, WiFiEventInfo_t info) {
    if (event == ARDUINO_EVENT_WIFI_STA_CONNECTED) {
      Serial.println("\n[WiFi-Event] Connected to Router AP!");
    } else if (event == ARDUINO_EVENT_WIFI_STA_GOT_IP) {
      Serial.printf("[WiFi-Event] IP Assigned: %s\n", WiFi.localIP().toString().c_str());
    } else if (event == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
      Serial.printf("\n[WiFi-Event] Disconnected (Reason code: %d)\n", info.wifi_sta_disconnected.reason);
    }
  });

  // Connect to Wi-Fi (Non-blocking DHCP Station Mode so PING replies instantly)
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setTxPower(WIFI_POWER_19_5dBm);
#if USE_STATIC_IP
  WiFi.config(local_IP, gateway, subnet, primaryDNS, secondaryDNS);
#else
  WiFi.config(INADDR_NONE, INADDR_NONE, INADDR_NONE); // Ensure clean DHCP
#endif
  WiFi.begin(ssid, password);
  Serial.printf("[DBG] Connecting to Wi-Fi (DHCP): %s\n", ssid);
}

// ==========================================================
// 10b. AUTOMATIC DHCP SLAVE DISCOVERY (UDP + mDNS + SUBNET SCAN)
// ==========================================================
void checkUdpDiscovery(bool sendQuery) {
  static unsigned long lastQueryMs = 0;
  if (WiFi.status() != WL_CONNECTED) return;

  if (sendQuery && millis() - lastQueryMs >= 2000) {
    lastQueryMs = millis();
    IPAddress bcast((uint32_t)WiFi.localIP() | ~(uint32_t)WiFi.subnetMask());
    udpListen.beginPacket(bcast, DISCOVERY_PORT);
    udpListen.print("CHERRY_DISCOVER");
    udpListen.endPacket();
    udpListen.beginPacket(IPAddress(255, 255, 255, 255), DISCOVERY_PORT);
    udpListen.print("CHERRY_DISCOVER");
    udpListen.endPacket();
  }

  int pktSize = udpListen.parsePacket();
  while (pktSize > 0) {
    char pktBuf[80];
    int len = udpListen.read(pktBuf, sizeof(pktBuf) - 1);
    if (len > 0) {
      pktBuf[len] = '\0';
      String msg = String(pktBuf);
      msg.trim();
      if (msg.startsWith("CHERRY_SLAVE:")) {
        int c1 = msg.indexOf(':');
        int c2 = msg.indexOf(':', c1 + 1);
        String foundIP = (c2 > c1) ? msg.substring(c1 + 1, c2) : msg.substring(c1 + 1);
        foundIP.trim();
        setDiscoveredSlaveIP(foundIP);
      }
    }
    pktSize = udpListen.parsePacket();
  }
}

bool probePort6000(const IPAddress &tip, int timeoutMs) {
  handleSerialInput();
  WiFiClient probe;
  probe.setNoDelay(true);
  if (probe.connect(tip, SERVER_PORT, timeoutMs)) {
    probe.stop();
    return true;
  }
  return false;
}

bool scanForSlave() {
  IPAddress local = WiFi.localIP();
  if (local[0] == 0) return false;
  Serial.printf("\n[DBG] 🔍 Auto-discovering Slave on DHCP subnet (%u.%u.%u.x:%d)...\n",
                local[0], local[1], local[2], SERVER_PORT);
  int myHost = local[3];

  // 1. Check UDP beacon first
  checkUdpDiscovery(true);
  delay(80);
  checkUdpDiscovery(false);
  if (autoDiscovered && !slave_ips.empty()) {
    IPAddress tip;
    if (tip.fromString(slave_ips[0]) && probePort6000(tip, 300)) {
      return true;
    }
  }

  // 2. Check mDNS (cherry-slave.local)
  IPAddress mdnsIP = MDNS.queryHost("cherry-slave", 500);
  if (mdnsIP != INADDR_NONE && mdnsIP[0] != 0) {
    if (probePort6000(mdnsIP, 300)) {
      setDiscoveredSlaveIP(mdnsIP.toString());
      return true;
    }
  }

  // 3. Probe existing configured IPs quickly
  for (const auto& ip : slave_ips) {
    IPAddress tip;
    if (tip.fromString(ip) && probePort6000(tip, 250)) {
      Serial.printf("[DBG] ✅ Slave is reachable at %s:%d!\n", ip.c_str(), SERVER_PORT);
      autoDiscovered = true;
      return true;
    }
  }

  // 4. Scan close DHCP neighbors (+/- 30 around Master IP) with 300ms Wi-Fi safe timeout
  for (int delta = 1; delta <= 30; delta++) {
    int hosts[2] = { myHost + delta, myHost - delta };
    for (int k = 0; k < 2; k++) {
      int h = hosts[k];
      if (h > 1 && h < 255) {
        IPAddress tip(local[0], local[1], local[2], h);
        if (probePort6000(tip, 300)) {
          setDiscoveredSlaveIP(tip.toString());
          return true;
        }
      }
    }
  }

  // 5. Scan remaining DHCP subnet range 2..254
  for (int h = 2; h <= 254; h++) {
    if (h == myHost || abs(h - myHost) <= 30) continue;
    IPAddress tip(local[0], local[1], local[2], h);
    if (probePort6000(tip, 220)) {
      setDiscoveredSlaveIP(tip.toString());
      return true;
    }
  }

  Serial.println("[DBG] ⚠️ Subnet scan finished. Could not reach Slave on port 6000.");
  Serial.println("[DBG] -> Ensure Slave is connected to 'Cherry2.4' Wi-Fi, or type: ADD_IP <slave_ip>");
  return false;
}

// ==========================================================
// 11. LOOP (Core 0 - TCP Networking & USB Commands)
// ==========================================================
void loop() {
  // 1. Process incoming commands from CHERRY_SPC.py
  handleSerialInput();

  // 2. Transmit RSSI heartbeat every 2 seconds for PC UI signal bar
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

  // 3. Wi-Fi Health Check & Connection Banner (Matching Slave pattern)
  static bool masterBannerPrinted = false;
  static unsigned long lastWifiAttempt = 0;

  if (WiFi.status() != WL_CONNECTED) {
    if (masterBannerPrinted) {
      masterBannerPrinted = false;
      udpListen.stop();
      MDNS.end();
    }
    if (millis() - lastWifiAttempt > 15000) {
      Serial.println("[DBG] Connecting to Wi-Fi: " + String(ssid));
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
    return;
  }

  if (!masterBannerPrinted) {
    masterBannerPrinted = true;
    WiFi.setSleep(false);
    udpListen.begin(DISCOVERY_PORT);
    MDNS.begin("cherry-master");
    Serial.println("\n[DBG] =========================================");
    Serial.printf("[DBG] Master Connected to: %s\n", ssid);
    Serial.printf("[DBG] Master DHCP IP:     %s\n", WiFi.localIP().toString().c_str());
    Serial.printf("[DBG] Gateway IP:         %s\n", WiFi.gatewayIP().toString().c_str());
    Serial.printf("[DBG] Signal (RSSI):      %d dBm\n", WiFi.RSSI());
    Serial.println("[DBG] Mode:               COMPANY WI-FI (DHCP + Auto-Discovery)");
    Serial.printf("[DBG] Target Slave IPs (%u configured):\n", (uint32_t)slave_ips.size());
    for (size_t i = 0; i < slave_ips.size(); i++) {
      Serial.printf("[DBG]   -> #%u: %s:%d\n", (uint32_t)(i + 1), slave_ips[i].c_str(), SERVER_PORT);
    }
    Serial.println("[DBG] =========================================\n");
    checkUdpDiscovery(true);
  }

  // Listen for Slave UDP beacon even while idle or running
  checkUdpDiscovery(false);

  // 4. Idle if paused or no slaves configured
  if (masterState != RUNNING || slave_ips.empty()) {
    delay(100);
    return;
  }

  // 5. Poll each configured Slave over TCP Port 6000
  bool anyDrained = false;
  for (size_t s = 0; s < slave_ips.size(); s++) {
    if (masterState != RUNNING) break;
    handleSerialInput();
    checkUdpDiscovery(false);

    String slaveIP = slave_ips[s];
    IPAddress targetIP;
    targetIP.fromString(slaveIP);

    WiFiClient client;
    client.setNoDelay(true);
    if (!client.connect(targetIP, SERVER_PORT, CONNECT_MS)) {
      checkUdpDiscovery(true);
      static unsigned long lastConnWarn = 0;
      static unsigned long lastScanMs = 0;
      if (millis() - lastConnWarn > 4000) {
        Serial.printf("[DBG] Master cannot reach Slave %s:%d -> listening for DHCP beacon...\n",
                      slaveIP.c_str(), SERVER_PORT);
        lastConnWarn = millis();
      }
      if (millis() - lastScanMs > 15000) {
        lastScanMs = millis();
        scanForSlave();
      }
      continue; // Slave unreachable, check next
    }

    bool slaveDrained = false;
    while (!slaveDrained && masterState == RUNNING && client.connected()) {
      handleSerialInput();
      if (masterState != RUNNING) break;

      // Send request to Slave
      client.print("REQ\n");
      client.flush();

      // Read response
      String line = readLineFromClient(client, TIMEOUT_MS);
      if (line.length() == 0) break; // Timeout or disconnect

      if (line == "NONE" || line.startsWith("NONE")) {
        client.print("DONE\n");
        client.flush();
        slaveDrained = true;
        break;
      }

      if (!line.startsWith("DATA:")) {
        client.print("NACK\n");
        client.flush();
        stat_nacks++;
        continue;
      }

      String recordStr = line.substring(5);
      recordStr.trim();
      if (recordStr.length() == 0) {
        client.print("NACK\n");
        client.flush();
        stat_nacks++;
        continue;
      }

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

        if (!parseRecord(oneRecord, payload, id)) {
          batchOk = false;
          break;
        }

        if (seenBefore(slaveIP, id)) {
          idsToAck.push_back(id);
          stat_dupes++;
          continue;
        }

        if (!checkIsPristine(payload)) {
          batchOk = false;
          break;
        }

        char qBuf[PAYLOAD_BUF_SZ];
        memset(qBuf, 0, sizeof(qBuf));
        strncpy(qBuf, payload.c_str(), PAYLOAD_BUF_SZ - 1);

        if (xQueueSend(serialQueue, qBuf, pdMS_TO_TICKS(1000)) == pdPASS) {
          idsToAck.push_back(id);
          markSeen(slaveIP, id);
          stat_queued++;
        } else {
          batchOk = false;
          stat_nacks++;
          break;
        }
      }

      // Send ACK or NACK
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
    }

    if (slaveDrained) anyDrained = true;

    if (client.connected()) {
      client.flush();
      delay(5);
      client.stop();
    }

    delay(10);
  }

  // Avoid saturating ESP32 LwIP sockets & 2.4GHz airtime when all Slaves report NONE
  if (anyDrained) {
    for (int d = 0; d < 6; d++) {
      handleSerialInput();
      checkUdpDiscovery(false);
      delay(20);
    }
  }
}
