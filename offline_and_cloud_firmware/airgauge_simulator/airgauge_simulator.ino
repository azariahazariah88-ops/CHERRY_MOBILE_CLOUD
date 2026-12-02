#include <SoftwareSerial.h>
#include <Wire.h>
#if defined(__AVR__)
  #include <EEPROM.h>
#endif

#define BUTTON_PIN 2
#define RTC_I2C_ADDR 0x68
#define EEPROM_RTC_ADDR 0
#define EEPROM_RTC_MAGIC 0x4352 // "CR"
bool lastButtonState = HIGH;

// SoftwareSerial pins connected to ESP32: RX = Pin 11, TX = Pin 10
SoftwareSerial espSerial(10, 11);

// Base template: EXACTLY 59 CHARACTERS (Indices 0 to 58)
// *HHMMSS0DDMMYY...#
String templateStr = "*000000028112600101+000250000000250000A0000000000100020100#";

long globalComponentId = 1;

// Real-Time Clock state (DS3231/DS1307 I2C auto-detect, with compile-time + millis() fallback)
bool hasHardwareRtc = false;
uint8_t rtcHours = 0;
uint8_t rtcMinutes = 0;
uint8_t rtcSeconds = 0;
uint8_t rtcDay = 1;
uint8_t rtcMonth = 1;
uint8_t rtcYear2d = 26;
unsigned long lastRtcMillis = 0;

uint8_t decToBcd(uint8_t val) { return ((val / 10) << 4) | (val % 10); }
uint8_t bcdToDec(uint8_t val) { return ((val >> 4) * 10) + (val & 0x0F); }

uint8_t daysInMonth(uint8_t m, uint8_t y2d) {
  static const uint8_t mdays[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
  if (m < 1 || m > 12) return 30;
  if (m == 2 && ((2000 + y2d) % 4 == 0)) return 29;
  return mdays[m - 1];
}

void getCompileTimestamp(uint8_t &cH, uint8_t &cMin, uint8_t &cSec, uint8_t &cD, uint8_t &cM, uint8_t &cY) {
  // Parse __TIME__ ("HH:MM:SS")
  const char* t = __TIME__;
  cH   = (uint8_t)((t[0] - '0') * 10 + (t[1] - '0'));
  cMin = (uint8_t)((t[3] - '0') * 10 + (t[4] - '0'));
  cSec = (uint8_t)((t[6] - '0') * 10 + (t[7] - '0'));

  // Parse __DATE__ ("Mmm DD YYYY")
  const char* d = __DATE__;
  const char* months = "JanFebMarAprMayJunJulAugSepOctNovDec";
  cM = 1;
  for (uint8_t i = 0; i < 12; i++) {
    if (d[0] == months[i * 3] && d[1] == months[i * 3 + 1] && d[2] == months[i * 3 + 2]) {
      cM = i + 1;
      break;
    }
  }
  cD = (uint8_t)(((d[4] == ' ' ? 0 : d[4] - '0') * 10) + (d[5] - '0'));
  cY = (uint8_t)((d[9] - '0') * 10 + (d[10] - '0'));
}

bool isTimestampOlder(uint8_t y1, uint8_t m1, uint8_t d1, uint8_t h1, uint8_t min1, uint8_t s1,
                      uint8_t y2, uint8_t m2, uint8_t d2, uint8_t h2, uint8_t min2, uint8_t s2) {
  const uint8_t a[6] = { y1, m1, d1, h1, min1, s1 };
  const uint8_t b[6] = { y2, m2, d2, h2, min2, s2 };
  for (uint8_t i = 0; i < 6; i++) {
    if (a[i] != b[i]) return a[i] < b[i];
  }
  return false;
}

void seedFromCompileTimestamp() {
  getCompileTimestamp(rtcHours, rtcMinutes, rtcSeconds, rtcDay, rtcMonth, rtcYear2d);
  lastRtcMillis = millis();
}

void saveRtcToEeprom() {
#if defined(__AVR__)
  struct SavedRtc {
    uint16_t magic;
    uint8_t y, mo, d, h, mi, s;
  } rec = { EEPROM_RTC_MAGIC, rtcYear2d, rtcMonth, rtcDay, rtcHours, rtcMinutes, rtcSeconds };
  EEPROM.put(EEPROM_RTC_ADDR, rec);
#endif
}

bool loadRtcFromEepromIfNewer(uint8_t cY, uint8_t cM, uint8_t cD, uint8_t cH, uint8_t cMin, uint8_t cSec) {
#if defined(__AVR__)
  struct SavedRtc {
    uint16_t magic;
    uint8_t y, mo, d, h, mi, s;
  } rec;
  EEPROM.get(EEPROM_RTC_ADDR, rec);
  if (rec.magic == EEPROM_RTC_MAGIC && rec.mo >= 1 && rec.mo <= 12 && rec.d >= 1 && rec.d <= 31 && rec.h < 24 && rec.mi < 60 && rec.s < 60) {
    if (isTimestampOlder(cY, cM, cD, cH, cMin, cSec, rec.y, rec.mo, rec.d, rec.h, rec.mi, rec.s)) {
      rtcYear2d = rec.y; rtcMonth = rec.mo; rtcDay = rec.d;
      rtcHours = rec.h; rtcMinutes = rec.mi; rtcSeconds = rec.s;
      lastRtcMillis = millis();
      return true;
    }
  }
#endif
  return false;
}

bool readHardwareRtc() {
  Wire.beginTransmission(RTC_I2C_ADDR);
  Wire.write((uint8_t)0x00);
  if (Wire.endTransmission() != 0) return false;
  if (Wire.requestFrom((uint8_t)RTC_I2C_ADDR, (uint8_t)7) != 7) return false;

  uint8_t rawSec = Wire.read();
  uint8_t rawMin = Wire.read();
  uint8_t rawHr  = Wire.read();
  Wire.read(); // Day of week
  uint8_t rawDay = Wire.read();
  uint8_t rawMon = Wire.read();
  uint8_t rawYr  = Wire.read();

  // Check DS1307 Clock Halt bit (bit 7 of sec) or invalid year
  if (rawSec & 0x80) return false;

  rtcSeconds = bcdToDec(rawSec & 0x7F);
  rtcMinutes = bcdToDec(rawMin & 0x7F);
  rtcHours   = bcdToDec(rawHr & 0x3F);
  rtcDay     = bcdToDec(rawDay & 0x3F);
  rtcMonth   = bcdToDec(rawMon & 0x1F);
  rtcYear2d  = bcdToDec(rawYr);
  if (rtcMonth < 1 || rtcMonth > 12 || rtcDay < 1 || rtcDay > 31) return false;
  return true;
}

void writeHardwareRtc() {
  if (!hasHardwareRtc) return;
  Wire.beginTransmission(RTC_I2C_ADDR);
  Wire.write((uint8_t)0x00);
  Wire.write(decToBcd(rtcSeconds) & 0x7F); // Clear CH bit so DS1307 ticks
  Wire.write(decToBcd(rtcMinutes));
  Wire.write(decToBcd(rtcHours));
  Wire.write((uint8_t)1);
  Wire.write(decToBcd(rtcDay));
  Wire.write(decToBcd(rtcMonth));
  Wire.write(decToBcd(rtcYear2d));
  Wire.endTransmission();
}

void advanceSoftwareRtcToNow() {
  unsigned long nowMs = millis();
  unsigned long elapsedMs = nowMs - lastRtcMillis;
  if (elapsedMs < 1000UL) return;

  unsigned long addSec = elapsedMs / 1000UL;
  lastRtcMillis += addSec * 1000UL;

  unsigned long totalSec = (unsigned long)rtcSeconds + addSec;
  rtcSeconds = (uint8_t)(totalSec % 60UL);
  unsigned long addMin = totalSec / 60UL;
  if (addMin == 0) return;

  unsigned long totalMin = (unsigned long)rtcMinutes + addMin;
  rtcMinutes = (uint8_t)(totalMin % 60UL);
  unsigned long addHr = totalMin / 60UL;
  if (addHr == 0) return;

  unsigned long totalHr = (unsigned long)rtcHours + addHr;
  rtcHours = (uint8_t)(totalHr % 24UL);
  unsigned long addDays = totalHr / 24UL;
  if (addDays > 0) {
    while (addDays-- > 0) {
      rtcDay++;
      if (rtcDay > daysInMonth(rtcMonth, rtcYear2d)) {
        rtcDay = 1;
        rtcMonth++;
        if (rtcMonth > 12) {
          rtcMonth = 1;
          rtcYear2d = (rtcYear2d + 1) % 100;
        }
      }
    }
    saveRtcToEeprom();
  }
}

void syncRtcClock() {
  if (hasHardwareRtc) {
    if (readHardwareRtc()) return;
  }
  advanceSoftwareRtcToNow();
}

void initRtc() {
  uint8_t cH, cMin, cSec, cD, cM, cY;
  getCompileTimestamp(cH, cMin, cSec, cD, cM, cY);
  seedFromCompileTimestamp();
  loadRtcFromEepromIfNewer(cY, cM, cD, cH, cMin, cSec);

  pinMode(SDA, INPUT_PULLUP);
  pinMode(SCL, INPUT_PULLUP);
  delay(2);
  if (digitalRead(SDA) == HIGH && digitalRead(SCL) == HIGH) {
    Wire.begin();
    #ifdef WIRE_HAS_TIMEOUT
      Wire.setWireTimeout(5000, true);
    #endif
    Wire.beginTransmission(RTC_I2C_ADDR);
    if (Wire.endTransmission() == 0) {
      hasHardwareRtc = true;
      bool hwOk = readHardwareRtc();
      // Sync hardware RTC whenever it is invalid, halted, or behind the fresh compile timestamp
      if (!hwOk || isTimestampOlder(rtcYear2d, rtcMonth, rtcDay, rtcHours, rtcMinutes, rtcSeconds, cY, cM, cD, cH, cMin, cSec)) {
        seedFromCompileTimestamp();
        writeHardwareRtc();
      }
    }
  }
}

// Optional Serial command to set clock at runtime:
//   T HHMMSS DDMMYY  -> sets both time & date
//   D DDMMYY         -> sets date only (keeps live time)
void checkSerialClockSync() {
  if (!Serial.available()) return;
  String line = Serial.readStringUntil('\n');
  line.trim();
  if (line.length() == 0) return;

  char cmd = line.charAt(0);
  if (cmd == 'D' || cmd == 'd') {
    line = line.substring(1);
    line.trim();
    line.replace("/", "");
    line.replace("-", "");
    line.replace(" ", "");
    if (line.length() == 6) {
      uint8_t dd = (uint8_t)line.substring(0, 2).toInt();
      uint8_t mo = (uint8_t)line.substring(2, 4).toInt();
      uint8_t yy = (uint8_t)line.substring(4, 6).toInt();
      if (dd >= 1 && dd <= 31 && mo >= 1 && mo <= 12) {
        advanceSoftwareRtcToNow();
        rtcDay = dd; rtcMonth = mo; rtcYear2d = yy;
        if (hasHardwareRtc) writeHardwareRtc();
        saveRtcToEeprom();
        char msg[40];
        sprintf(msg, "Date updated: %02d:%02d:%02d %02d/%02d/%02d",
                rtcHours, rtcMinutes, rtcSeconds, rtcDay, rtcMonth, rtcYear2d);
        Serial.println(msg);
        return;
      }
    }
    Serial.println(F("Invalid date format. Use: D DDMMYY"));
    return;
  }

  if (cmd == 'T' || cmd == 't') {
    line = line.substring(1);
    line.trim();
  }
  line.replace(":", "");
  line.replace("/", "");
  line.replace("-", "");
  line.replace(" ", "");
  if (line.length() == 12) {
    uint8_t hh = (uint8_t)line.substring(0, 2).toInt();
    uint8_t mm = (uint8_t)line.substring(2, 4).toInt();
    uint8_t ss = (uint8_t)line.substring(4, 6).toInt();
    uint8_t dd = (uint8_t)line.substring(6, 8).toInt();
    uint8_t mo = (uint8_t)line.substring(8, 10).toInt();
    uint8_t yy = (uint8_t)line.substring(10, 12).toInt();
    if (hh < 24 && mm < 60 && ss < 60 && dd >= 1 && dd <= 31 && mo >= 1 && mo <= 12) {
      rtcHours = hh; rtcMinutes = mm; rtcSeconds = ss;
      rtcDay = dd; rtcMonth = mo; rtcYear2d = yy;
      lastRtcMillis = millis();
      if (hasHardwareRtc) writeHardwareRtc();
      saveRtcToEeprom();
      char msg[40];
      sprintf(msg, "RTC updated: %02d:%02d:%02d %02d/%02d/%02d",
              rtcHours, rtcMinutes, rtcSeconds, rtcDay, rtcMonth, rtcYear2d);
      Serial.println(msg);
    } else {
      Serial.println(F("Invalid format. Use: T HHMMSS DDMMYY or D DDMMYY"));
    }
  }
}

void setup() {
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  randomSeed(analogRead(A0));

  Serial.begin(9600);    // PC Debug Serial Monitor
  espSerial.begin(9600); // UART link to ESP32
  initRtc();

  char clkBuf[32];
  sprintf(clkBuf, "%02d:%02d:%02d %02d/%02d/%02d",
          rtcHours, rtcMinutes, rtcSeconds, rtcDay, rtcMonth, rtcYear2d);

  Serial.println(F("=================================================="));
  Serial.println(F(" CHERRY SPC - AG-01 / CH-01 SIMULATOR"));
  Serial.print(F(" Protocol Length: "));
  Serial.print(templateStr.length());
  Serial.println(F(" bytes (Strict 59)"));
  Serial.print(F(" Clock Source: "));
  Serial.println(hasHardwareRtc ? F("Hardware I2C RTC (DS1307/DS3231)") : F("Software RTC (Compile Time + millis)"));
  Serial.print(F(" Current RTC:  "));
  Serial.println(clkBuf);
  Serial.println(F(" Set Time Cmd: T HHMMSS DDMMYY (Serial 9600)"));
  Serial.println(F(" Press Button on Pin 2 to send 50 SPC Readings"));
  Serial.println(F("=================================================="));
}

void loop() {
  syncRtcClock();
  checkSerialClockSync();
  bool buttonState = digitalRead(BUTTON_PIN);

  // Detect button press (falling edge)
  if (lastButtonState == HIGH && buttonState == LOW) {
    Serial.println(F("\n>>> Generating 50 SPC Readings for AG-01 / CH-01..."));

    for (int i = 0; i < 50; i++) {
      String data = generateSpcReadingString(globalComponentId, i);

      // Transmit to ESP32 and show on Serial Monitor
      espSerial.println(data);

      Serial.print(F("["));
      if (i + 1 < 10) Serial.print('0');
      Serial.print(i + 1);
      Serial.print(F("/50 | Len:"));
      Serial.print(data.length());
      Serial.print(F("] "));
      Serial.println(data);

      globalComponentId++;
      delay(600); // 600ms spacing between readings
    }

    Serial.println(F("\n=== 50 Samples Successfully Sent to ESP32! ==="));
    Serial.println(F("Open Mobile Dashboard to inspect Cp, Cpk, Pp, Ppk.\n"));

    delay(500); // Debounce
  }

  lastButtonState = buttonState;
}

String generateSpcReadingString(long compId, int loopIndex) {
  String result = templateStr;
  char buffer[16];

  // --- 1. Real-Time Clock: Indices 1..6 = HHMMSS, Indices 8..13 = DDMMYY ---
  syncRtcClock();
  sprintf(buffer, "%02d%02d%02d", rtcHours, rtcMinutes, rtcSeconds);
  for (int i = 0; i < 6; i++) {
    result.setCharAt(1 + i, buffer[i]);
  }
  sprintf(buffer, "%02d%02d%02d", rtcDay, rtcMonth, rtcYear2d);
  for (int i = 0; i < 6; i++) {
    result.setCharAt(8 + i, buffer[i]);
  }

  // --- 2. Fix Air Gauge to 001 (Indices 14..16) and Channel to 01 (Indices 17..18) ---
  result.setCharAt(14, '0');
  result.setCharAt(15, '0');
  result.setCharAt(16, '1'); // AG-01
  result.setCharAt(17, '0');
  result.setCharAt(18, '1'); // CH-01

  // --- 3. Generate Normal Bell-Curve Reading (Indices 31..37: 7 digits) ---
  // Nominal / Mean = 250000 (25.0000 mm). Sum of uniform randoms creates Gaussian bell curve
  const long nominalRaw = 250000L;
  long r1 = random(-18, 19);
  long r2 = random(-18, 19);
  long r3 = random(-18, 19);
  long delta = (r1 + r2 + r3) / 2;

  // Occasional edge-condition test points
  if (loopIndex == 15) {
    delta = 52;  // 25.0052 mm (Over +0.0050 tolerance -> REWORK)
  } else if (loopIndex == 35) {
    delta = -54; // 24.9946 mm (Under -0.0050 tolerance -> REJECT)
  }

  long readingRaw = nominalRaw + delta;
  sprintf(buffer, "%07ld", readingRaw);
  for (int i = 0; i < 7; i++) {
    result.setCharAt(31 + i, buffer[i]);
  }

  // --- 4. Offset Derived from Reading & Mean (Indices 19..21: Sign + 2 Digits) ---
  // e.g. Reading 25.0013 vs Mean 25.0000 -> +13 | Reading 24.9987 vs Mean 25.0000 -> -13
  long offsetVal = readingRaw - nominalRaw;
  if (offsetVal > 99) offsetVal = 99;
  if (offsetVal < -99) offsetVal = -99;

  char offsetSign = (offsetVal >= 0) ? '+' : '-';
  result.setCharAt(19, offsetSign);

  sprintf(buffer, "%02ld", labs(offsetVal));
  result.setCharAt(20, buffer[0]);
  result.setCharAt(21, buffer[1]);

  // --- 5. Quality Status Code at Index 38 ('A'=Accepted, 'B'=Reject, 'C'=Rework) ---
  if (readingRaw > 250050) {
    result.setCharAt(38, 'C'); // REWORK
  } else if (readingRaw < 249950) {
    result.setCharAt(38, 'B'); // REJECT
  } else {
    result.setCharAt(38, 'A'); // ACCEPTED
  }

  // --- 6. 10-digit Component ID (Indices 39..48) ---
  sprintf(buffer, "%010ld", compId);
  for (int i = 0; i < 10; i++) {
    result.setCharAt(39 + i, buffer[i]);
  }

  // --- 7. Operator ID (Indices 49..51) & CNC Machine (Indices 52..53) ---
  result.setCharAt(49, '1');
  result.setCharAt(50, '0');
  result.setCharAt(51, '0'); // OP 001
  result.setCharAt(52, '0');
  result.setCharAt(53, '1'); // CNC 01

  return result;
}
