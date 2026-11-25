#include <SoftwareSerial.h>

#define BUTTON_PIN 2
bool lastButtonState = HIGH;

// SoftwareSerial pins connected to ESP32: RX = Pin 11, TX = Pin 10
SoftwareSerial espSerial(10, 11);

// Base template: EXACTLY 59 CHARACTERS (Indices 0 to 58)
// *000000024112600101+000250000000250000A0000000000100020100#
String templateStr = "*000000025112600101+000250000000250000A0000000000100020100#";

long globalComponentId = 1;

// Time tracking
uint8_t hours = 8;
uint8_t minutes = 30;
uint8_t seconds = 0;

void setup() {
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  randomSeed(analogRead(A0));

  Serial.begin(9600);    // PC Debug Serial Monitor
  espSerial.begin(9600); // UART link to ESP32

  Serial.println(F("=================================================="));
  Serial.println(F(" CHERRY SPC - AG-01 / CH-01 SIMULATOR"));
  Serial.print(F(" Protocol Length: "));
  Serial.print(templateStr.length());
  Serial.println(F(" bytes (Strict 59)"));
  Serial.println(F(" Press Button on Pin 2 to send 50 SPC Readings"));
  Serial.println(F("=================================================="));
}

void loop() {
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

  // --- 1. Advance Time (Indices 1 to 6) ---
  seconds += random(1, 3);
  if (seconds >= 60) {
    seconds %= 60;
    minutes++;
    if (minutes >= 60) {
      minutes = 0;
      hours = (hours + 1) % 24;
    }
  }
  sprintf(buffer, "%02d%02d%02d", hours, minutes, seconds);
  for (int i = 0; i < 6; i++) {
    result.setCharAt(1 + i, buffer[i]);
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
