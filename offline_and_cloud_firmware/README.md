# Cherry SPC — Hybrid Dual-Path Firmware (Offline Local + Mobile Cloud)

This package contains the complete ESP32 production firmware for simultaneous **100% Offline Local SPC (PC Dashboard)** and **Real-Time Mobile Cloud (Firebase Realtime Database)** using **Architecture Choice 1: Slave Does Both**.

---

## 💡 Single 4G Dongle: How Offline and Online Work Together

**Yes, you can use a single 4G Wi-Fi Dongle for both offline and online operations!**

A 4G Wi-Fi Dongle is actually two devices in one small package:
1. **A Local Wi-Fi Router (Intranet / LAN)**: Creates a local wireless network (SSID & Password) that allows connected devices (ESP32 Slave, ESP32 Master, PC) to talk directly to each other using local IP addresses (`192.168.x.x`). **This local communication works 100% of the time, even if there is NO SIM card or ZERO cellular data.**
2. **A 4G Cellular Modem (Internet / WAN)**: Connects to mobile cell towers to provide internet access to any device that wants to reach outside servers (like Google Firebase).

```
                      ┌───────────────────────────────────────────────┐
                      │             Single 4G Wi-Fi Dongle            │
                      │                                               │
                      │  [Local 2.4GHz Wi-Fi Router (Intranet LAN)]   │
                      │          ▲                         ▲          │
                      │          │ (Local TCP 6000)        │ (Local)  │
                      └──────────┼─────────────────────────┼──────────┘
                                 │                         │
                                 │                         │
       ┌─────────────────────────┴─────────┐         ┌─────┴───────────────┐
       │            ESP32 SLAVE            │         │     ESP32 MASTER    │
       │    (slave_offline_cloud.ino)      │         │ (master_offline_pc) │
       └─────────────────┬─────────────────┘         └──────────┬──────────┘
                         │                                      │ (USB Cable)
         [4G Cellular    │ (HTTPS REST)                         ▼
          Internet WAN]  ▼                              ┌──────────────────┐
                  ┌──────────────┐                      │  PC Desktop App  │
                  │   Firebase   │                      │  CHERRY_SPC.py   │
                  │   Cloud DB   │                      └──────────────────┘
                  └──────┬───────┘
                         ▼
                  ┌──────────────┐
                  │ Mobile Cloud │
                  │     App      │
                  └──────────────┘
```

---

## 📊 Operational Scenarios Matrix

| Scenario | 4G Dongle Cellular Data | Offline Master (PC) Sending `REQ` | What the Slave Does | Data Integrity Guarantee |
| :--- | :--- | :--- | :--- | :--- |
| **Scenario 1 (Normal Production)** | ✅ **Active** | ✅ **Active** | **Pushes to BOTH simultaneously.**<br>• Local TCP sends reading to Master $\to$ PC.<br>• Background Core 0 sends reading to Firebase $\to$ Mobile. | Zero delay. Both PC and Mobile display the measurement in real time. |
| **Scenario 2 (No Cellular / Out of Data)** | ❌ **No Internet** (Signal lost or SIM expired) | ✅ **Active** | **Pushes to Offline Master ONLY.**<br>• Local TCP sends reading to Master $\to$ PC instantly.<br>• Cloud task detects no internet and waits without blocking local SPC. | **Zero PC downtime.** PC keeps working 100% offline. All cloud readings stay queued in LittleFS flash and upload automatically when internet recovers. |
| **Scenario 3 (PC Turned Off / No `REQ`)** | ✅ **Active** | ❌ **Inactive** (PC closed or cable unplugged) | **Pushes to Cloud ONLY.**<br>• Cloud task uploads reading to Firebase $\to$ Mobile instantly.<br>• Master pointer (`head_id_master`) remains paused in LittleFS flash. | **Zero Cloud downtime.** Mobile dashboard updates live. Flash preserves every measurement until PC opens and Master requests them. |
| **Scenario 4 (Dongle Off / Factory Power Down)** | ❌ **Off** | ❌ **Off** | **Saves to LittleFS Flash Queue.**<br>• Saves up to 20,000 readings in internal flash memory. | Once power/dongle returns, both queues resume from where they left off. |

---

## 🌟 How Zero Data Loss Is Guaranteed: Dual Independent Head Pointers

The ESP32 Slave maintains **two independent reading pointers** in persistent LittleFS flash memory:
1. `head_id_master` (persisted in `/head_m.txt`): Increments only when Master successfully receives and sends `ACK:<id>`.
2. `head_id_cloud` (persisted in `/head_c.txt`): Increments only when Firebase returns `HTTP 200/201 OK`.

### Flash Chunk Retention Rule
Inspection records are stored in flash chunks (`/q_0.txt`, `/q_1.txt`, ... 500 records per chunk).
A chunk is **ONLY** deleted when:
$$\min(\text{head\_id\_master}, \text{head\_id\_cloud}) > (X + 1) \times \text{RECORDS\_PER\_CHUNK}$$

- If Master is at record 500 but Cloud has been offline since record 50: **No files are deleted.** Cloud will still find records 50 to 500 when it reconnects.
- If Cloud is at record 500 but PC has been off since record 50: **No files are deleted.** Master will still find records 50 to 500 when PC connects.

---

## ⚡ FreeRTOS Dual-Core Multitasking (No Blocking)

The ESP32 has two independent hardware CPU cores:
- **Core 1 (Loop & Local TCP)**:
  - Continuously polls Arduino / Air Gauge on UART2 (`RX=16`, `TX=17` @ 9600 baud).
  - Runs TCP Server on port `6000` to serve the Master immediately.
- **Core 0 (Background Cloud Task)**:
  - Dedicated entirely to HTTPS SSL handshakes and Firebase REST uploads.
  - Even if mobile internet is slow or lagging (500ms - 2000ms latency), it **never slows down the local UART sampling or Master PC transmission!**

---

## 🔌 Hardware Wiring & Pinout

### 1. ESP32 Slave (Near Machine / Air Gauge)
| ESP32 Pin | Connected To | Description |
| :--- | :--- | :--- |
| **GPIO 16 (RX2)** | Arduino / Machine TX | Receives 59-byte raw inspection packet (`*...#`) |
| **GPIO 17 (TX2)** | Arduino / Machine RX | Machine Serial transmit (optional/handshake) |
| **GND** | Arduino / Machine GND | Common ground connection (**Mandatory**) |
| **VIN / 5V** | 5V 2A Power Supply | Powered via adapter or USB |

### 2. ESP32 Master (Near PC)
| ESP32 Pin | Connected To | Description |
| :--- | :--- | :--- |
| **Micro-USB / Type-C** | PC USB Port (COMx) | High-speed serial connection (115200 baud) |
| **No other wires needed** | — | Master receives all data wirelessly from Slave |

---

## ⚙️ Configuration & Setup

### Mode Selection: Mobile Hotspot Testing vs Factory Production
Both firmware files ([slave_offline_cloud.ino](file:///d:/cherry_spc_project/CHERRY_SPC/offline_and_cloud_firmware/slave_offline_cloud/slave_offline_cloud.ino) and [master_offline_pc.ino](file:///d:/cherry_spc_project/CHERRY_SPC/offline_and_cloud_firmware/master_offline_pc/master_offline_pc.ino)) feature a one-switch `#define MOBILE_TESTING_MODE`:

```cpp
#define MOBILE_TESTING_MODE  true   // 'true' for Mobile Phone Hotspot testing | 'false' for Factory R&D Dongle
```

---

### 📱 Mode A: Mobile Phone Hotspot Testing (Dual ESP32 Direct Link)
When `#define MOBILE_TESTING_MODE true` is selected:
- **Slave ESP32 runs Dual-Path Wi-Fi (`WIFI_AP_STA`)**:
  1. **Station interface**: Connects to your Mobile Phone Hotspot (`Nothing Phone (4a) Pro` / `12345678`) to stream live inspection records to **Firebase Realtime Database**.
  2. **SoftAP interface**: Broadcasts a dedicated direct Wi-Fi network:
     - **SSID**: `CHERRY_LINK`
     - **Password**: `12345678`
     - **IP**: `192.168.4.1` (Always fixed and guaranteed by ESP32 SoftAP!).
- **Master ESP32 connects directly to `CHERRY_LINK`**:
  - Master connects directly to `192.168.4.1:6000` on the Slave.
  - **100% immune to phone hotspot AP isolation** (packets never touch the phone's router).
  - **Zero IP configuration** (always connects to `192.168.4.1`).
  - Streams live readings over USB Serial directly into [CHERRY_SPC.py](file:///d:/cherry_spc_project/CHERRY_SPC/CHERRY_SPC.py).

> [!IMPORTANT]
> **Mobile Hotspot 2.4 GHz Band Requirement**:
> The ESP32 hardware **only supports 2.4 GHz Wi-Fi**. It cannot see or connect to 5 GHz networks!
> - **On Android**: In Hotspot Settings $\to$ Set **AP Band** to **2.4 GHz Band**.
> - **On iPhone**: In Settings $\to$ Personal Hotspot $\to$ Turn ON **"Maximize Compatibility"** (forces 2.4 GHz).

---

### 🏭 Mode B: Factory Production (4G Dongle / R&D Network)
When `#define MOBILE_TESTING_MODE false` is selected:
- Uses the fixed factory credentials (`R&D` / `Cherryr&d`).
- Uses static IPs for 100% deterministic local intranet routing:
  - **Slave ESP32 IP**: `192.168.0.11` (Port: `6000`)
  - **Master ESP32 IP**: `192.168.0.10`
  - **Gateway / Dongle**: `192.168.0.1`

> [!IMPORTANT]
> **Dongle AP Isolation Setting**:
> On your 4G Dongle's admin dashboard (usually at `192.168.0.1` or `192.168.8.1`), ensure that **"AP Isolation"** (sometimes called **"Client Isolation"** or **"WLAN Partition"**) is **Disabled / OFF**. This allows devices connected to the dongle's Wi-Fi to communicate directly with each other.

### Step 3: Flash the Firmware
1. Open Arduino IDE.
2. Select Board: **ESP32 Dev Module**.
3. Select Partition Scheme: **Default 4MB with spiffs** or **Minimal SPIFFS (1.9MB APP with OTA/190KB SPIFFS)**.
4. Flash `slave_offline_cloud.ino` to Slave ESP32.
5. Flash `master_offline_pc.ino` to Master ESP32.

---

## 🧪 Testing & Verification

1. **Verify Slave Status**:
   - Open Serial Monitor on Slave COM port (115200 baud).
   - Type `STATUS` and press Enter:
     ```
     ================= SLAVE STATUS =================
     Next ID: 1
     Master Head: 1 (Pending for PC: 0)
     Cloud Head:  1 (Pending for Firebase: 0)
     Wi-Fi Status: CONNECTED | IP: 192.168.0.11 | RSSI: -42 dBm
     ================================================
     ```
2. **Verify Master Status**:
   - Open Serial Monitor on Master COM port (115200 baud).
   - Type `PING` $\to$ Returns `PONG`.
   - Type `STATUS` $\to$ Shows FreeRTOS RAM queue health.
3. **Verify Offline Isolation (Scenario 2 Test)**:
   - Remove the SIM card from the 4G dongle or turn off mobile data in the dongle settings.
   - Trigger a measurement on the Air Gauge.
   - The Master receives the reading on USB Serial immediately (`DATA:*...#`).
   - The PC desktop app ([CHERRY_SPC.py](file:///d:/cherry_spc_project/CHERRY_SPC/CHERRY_SPC.py)) plots the graph with zero delay.
   - Check Slave `STATUS`: `Master Head` advanced, `Cloud Head` is pending.
   - Re-insert SIM or turn data back on: Slave uploads the pending reading to Firebase automatically!
4. **Verify PC Off Isolation (Scenario 3 Test)**:
   - Unplug the Master USB cable or close [CHERRY_SPC.py](file:///d:/cherry_spc_project/CHERRY_SPC/CHERRY_SPC.py).
   - Trigger a measurement on the Air Gauge.
   - The Mobile Cloud dashboard updates immediately.
   - Check Slave `STATUS`: `Cloud Head` advanced, `Master Head` is pending.
   - Plug the Master back in: Master queries the pending data and outputs it to PC!
