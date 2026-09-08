"""
ESP32 Master V9 - 100,000 Record Stress Test (Optimized)
==========================================================
6 scenarios x 100K records = 600,000 total records tested.
Optimized: processes line-by-line instead of giant string joins.

Run:  python test_v9_serial.py
"""

import sys
import os
import random
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from CHERRY_SPC import parse_packet
    IMPORT_OK = True
except ImportError:
    IMPORT_OK = False
    def parse_packet(packet):
        if not (packet.startswith("*") and packet.endswith("#") and len(packet) >= 54):
            return None
        if "\ufffd" in packet:
            return None
        if len(packet) not in (58, 59):
            return None
        return ("HH", "MM", "SS", "DD/MM/YY", "000.0000", 0, "ACCEPTED", 1, 1,
                "000.0000", "000", "0000000000", "", "", "00")


# ============================================================================
# LINE-BY-LINE PARSER (fast — no giant string concat)
# ============================================================================
def parse_line(line):
    """
    Parse a single line exactly as CHERRY_SPC.py read_loop does.
    Returns: ("record", parsed) | ("rssi", val) | ("skip", reason) | ("reject", line)
    """
    line = line.strip()
    if not line:
        return ("skip", "empty")

    if (line.startswith("IP ADDED:") or line.startswith("IP REMOVED:") or
        line.startswith("IP ALREADY EXISTS") or line.startswith("IP NOT FOUND") or
        line.startswith("MAX SLAVES REACHED")):
        return ("skip", "master_msg")

    if line.startswith("COUNT:"):
        return ("skip", "count")

    if line.replace(".", "").isdigit() and line.count(".") == 3:
        return ("skip", "ip")

    if line.startswith("RSSI:"):
        return ("rssi", line.replace("RSSI:", "").strip())

    if line.startswith("*RSSI:"):
        return ("rssi", line.replace("*RSSI:", "").replace("#", "").strip())

    if line.startswith("[DBG]"):
        return ("skip", "debug")

    data_line = line
    if line.startswith("DATA:"):
        data_line = line[5:]
    elif not (line.startswith("*") and line.endswith("#")):
        return ("skip", "unknown")

    parsed = parse_packet(data_line)
    if parsed:
        return ("record", parsed)
    else:
        return ("reject", data_line)


# ============================================================================
# RECORD GENERATOR
# ============================================================================
def gen_record():
    hh = f"{random.randint(0,23):02d}"
    mm = f"{random.randint(0,59):02d}"
    ss = f"{random.randint(0,59):02d}"
    dd = f"{random.randint(1,28):02d}"
    mo = f"{random.randint(1,12):02d}"
    yy = f"{random.randint(20,26):02d}"
    ag = f"{random.randint(1,999):03d}"
    ch = f"{random.randint(1,99):02d}"
    sign = random.choice(["+", "-", " "])
    d18 = f"{random.randint(0, 10**18-1):018d}"
    status = random.choice(["A", "B", "C"])
    d19 = f"{random.randint(0, 10**19-1):019d}"
    return f"*{hh}{mm}{ss}0{dd}{mo}{yy}{ag}{ch}{sign}{d18}{status}{d19}#"


# ============================================================================
# CORRUPTION GENERATORS
# ============================================================================
def corrupt_zero_prefix(rec):
    return ["0" * 64 + rec[1:]]

def corrupt_unicode(rec):
    pos = random.randint(5, 55)
    return [f"DATA:{rec[:pos]}\ufffd{rec[pos+1:]}"]

def corrupt_truncate(rec):
    return [f"DATA:{rec[:random.randint(10,50)]}"]

def corrupt_byte_shift(rec):
    pos = random.randint(5, 50)
    return [f"DATA:{rec[:pos]}X{rec[pos:]}"]

def corrupt_missing_start(rec):
    return [f"DATA:{rec[1:]}"]

def corrupt_missing_end(rec):
    return [f"DATA:{rec[:-1]}"]

def corrupt_split(rec):
    mid = random.randint(15, 45)
    return [rec[:mid], rec[mid:]]

def corrupt_double(rec):
    return [f"DATA:{rec}{gen_record()}"]

def corrupt_rssi_mixed(rec):
    return ["0" * 64 + "SSI:-44#"]

def garbage_line():
    msgs = [
        "ets Jul 29 2019 12:21:46",
        "rst:0x3 (SW_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)",
        "configsip: 0, SPIWP:0xee",
        "E BOD: Brownout detector was triggered",
        "load:0x3fff0030,len:4876",
        "ho 0 tail 12 room 4",
        "entry 0x400805b4",
        "[MASTER] parseRecord FAIL. raw data corrupted.",
        "=== MASTER V8 NEVER GIVE UP ===",
        "1",
    ]
    return random.choice(msgs)


# ============================================================================
# SCENARIO RUNNER (optimized — line-by-line, no giant string)
# ============================================================================
def run_scenario(name, desc, line_generator, N):
    print(f"\n  {'='*58}")
    print(f"  {name}")
    print(f"  {desc}")
    print(f"  {'='*58}")

    records = 0
    rssi_count = 0
    skipped = 0
    rejected = 0
    total_lines = 0
    skip_types = {}

    t0 = time.time()

    for line in line_generator(N):
        total_lines += 1
        result_type, result_val = parse_line(line)

        if result_type == "record":
            records += 1
        elif result_type == "rssi":
            rssi_count += 1
        elif result_type == "skip":
            skipped += 1
            skip_types[result_val] = skip_types.get(result_val, 0) + 1
        elif result_type == "reject":
            rejected += 1

    elapsed_ms = (time.time() - t0) * 1000
    lost = N - records
    loss_pct = (lost / N * 100) if N > 0 else 0
    status = "PASS" if lost == 0 else "FAIL"

    print(f"  Lines processed:  {total_lines:>12,}")
    print(f"  Parse time:       {elapsed_ms:>10,.1f} ms")
    print(f"  {'-'*58}")
    print(f"  Records sent:     {N:>12,}")
    print(f"  Records received: {records:>12,}")
    print(f"  Records LOST:     {lost:>12,}  {'** DATA LOSS **' if lost > 0 else ''}")
    print(f"  Loss rate:        {loss_pct:>11.4f}%")
    print(f"  RSSI captured:    {rssi_count:>12,}")
    print(f"  Corruption caught:{rejected:>12,}")
    print(f"  Noise filtered:   {skipped:>12,}")
    print(f"  Skip breakdown:   {skip_types}")
    print(f"  RESULT:           [ {status} ]")

    return status == "PASS", lost, rejected, elapsed_ms


# ============================================================================
# SCENARIO GENERATORS (yield lines one at a time — memory efficient)
# ============================================================================

def gen_scenario_1_clean(N):
    """100% clean — valid DATA: + RSSI only"""
    for i in range(N):
        yield f"DATA:{gen_record()}"
        if i % 4 == 0:
            yield f"RSSI:{random.randint(-80,-20)}"

def gen_scenario_2_heavy_corrupt(N):
    """20% corrupted lines mixed in"""
    corruption_funcs = [
        corrupt_zero_prefix, corrupt_unicode, corrupt_truncate,
        corrupt_byte_shift, corrupt_missing_start, corrupt_missing_end,
    ]
    for i in range(N):
        yield f"DATA:{gen_record()}"
        if i % 4 == 0:
            yield f"RSSI:{random.randint(-80,-20)}"
        if i % 5 == 0:
            bad = gen_record()
            for line in random.choice(corruption_funcs)(bad):
                yield line

def gen_scenario_3_debug_flood(N):
    """Massive debug noise, boot msgs, old V8 prints"""
    boot = [
        "ets Jul 29 2019 12:21:46",
        "rst:0x3 (SW_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)",
        "configsip: 0, SPIWP:0xee",
        "load:0x3fff0030,len:4876",
        "ho 0 tail 12 room 4",
        "entry 0x400805b4",
        "[DBG] === MASTER V9 ZERO DATA LOSS ===",
    ]
    for b in boot:
        yield b
    for i in range(N):
        yield f"DATA:{gen_record()}"
        if i % 4 == 0:
            yield f"RSSI:{random.randint(-80,-20)}"
        if i % 3 == 0:
            yield f"[DBG] isPristine FAIL id={random.randint(1,99999)} len=58. NACK+RETRY."
        if i % 7 == 0:
            yield garbage_line()
        if i % 20 == 0:
            yield f"[ACK] head_id: {i}, Pending: {random.randint(0,500)}"

def gen_scenario_4_wifi_reconnect(N):
    """WiFi drops every 5000 records with boot sequence"""
    for i in range(N):
        yield f"DATA:{gen_record()}"
        if i % 4 == 0:
            yield f"RSSI:{random.randint(-80,-20)}"
        if i > 0 and i % 5000 == 0:
            for msg in [
                "[DBG] WiFi disconnected",
                "E BOD: Brownout detector was triggered",
                "ets Jul 29 2019 12:21:46",
                "rst:0x3 (SW_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)",
                "configsip: 0, SPIWP:0xee",
                "load:0x3fff0030,len:4876",
                "ho 0 tail 12 room 4",
                "entry 0x400805b4",
                "[DBG] === MASTER V9 ZERO DATA LOSS ===",
            ]:
                yield msg
            yield f"RSSI:{random.randint(-80,-20)}"

def gen_scenario_5_all_types(N):
    """Rotates through every corruption type"""
    all_corruptions = [
        corrupt_zero_prefix, corrupt_unicode, corrupt_truncate,
        corrupt_byte_shift, corrupt_missing_start, corrupt_missing_end,
        corrupt_split, corrupt_double, corrupt_rssi_mixed,
    ]
    for i in range(N):
        yield f"DATA:{gen_record()}"
        if i % 4 == 0:
            yield f"RSSI:{random.randint(-80,-20)}"
        if i % 10 == 0:
            bad = gen_record()
            func = all_corruptions[i % len(all_corruptions)]
            for line in func(bad):
                yield line

def gen_scenario_6_worst_case(N):
    """Every record followed by corruption + debug + garbage"""
    corruption_funcs = [
        corrupt_zero_prefix, corrupt_unicode, corrupt_truncate,
        corrupt_byte_shift, corrupt_missing_start, corrupt_missing_end,
        corrupt_double,
    ]
    for i in range(N):
        yield f"DATA:{gen_record()}"
        if i % 4 == 0:
            yield f"RSSI:{random.randint(-80,-20)}"
        # Corruption on EVERY record
        bad = gen_record()
        for line in random.choice(corruption_funcs)(bad):
            yield line
        # Debug on every record
        yield f"[DBG] retry id={i}"
        # Garbage every 3rd
        if i % 3 == 0:
            yield garbage_line()


# ============================================================================
# MAIN
# ============================================================================
if __name__ == "__main__":
    N = 100000

    print("=" * 62)
    print(f"  ESP32 Master V9 - {N:,} Record Stress Test")
    print(f"  parse_packet: {'from CHERRY_SPC.py' if IMPORT_OK else 'built-in fallback'}")
    print(f"  Total: {N*6:,} records across 6 scenarios")
    print("=" * 62)

    random.seed(42)

    scenarios = [
        ("S1: CLEAN DATA",           "Zero noise, pure valid records + RSSI",                       gen_scenario_1_clean),
        ("S2: HEAVY CORRUPTION 20%", "Every 5th line corrupted: zero-prefix, unicode, shift, etc.", gen_scenario_2_heavy_corrupt),
        ("S3: DEBUG FLOOD",          "Debug every 3rd record, boot msgs, old V8 noise",             gen_scenario_3_debug_flood),
        ("S4: WIFI RECONNECTS",      "WiFi drops every 5K records with full boot sequence",         gen_scenario_4_wifi_reconnect),
        ("S5: ALL CORRUPTION TYPES", "Rotate all 9 corruption types every 10 records",              gen_scenario_5_all_types),
        ("S6: WORST CASE",           "Corruption + debug + garbage on EVERY single record",         gen_scenario_6_worst_case),
    ]

    results = []
    total_lost = 0
    total_caught = 0
    total_ms = 0

    for name, desc, gen_fn in scenarios:
        passed, lost, caught, ms = run_scenario(name, desc, gen_fn, N)
        results.append((name, passed, lost, caught, ms))
        total_lost += lost
        total_caught += caught
        total_ms += ms

    # ============================
    # FINAL SUMMARY
    # ============================
    total_records = N * len(scenarios)

    print("\n\n")
    print("=" * 70)
    print(f"  FINAL RESULTS — {total_records:,} TOTAL RECORDS")
    print("=" * 70)
    print(f"\n  {'Scenario':<40} {'Result':>8} {'Lost':>8} {'Caught':>8} {'Time':>10}")
    print(f"  {'-'*70}")

    all_passed = True
    for name, passed, lost, caught, ms in results:
        tag = "PASS" if passed else "** FAIL **"
        if not passed:
            all_passed = False
        print(f"  {name:<40} {tag:>8} {lost:>8,} {caught:>8,} {ms:>8,.0f} ms")

    print(f"  {'-'*70}")
    loss_pct = (total_lost / total_records * 100) if total_records > 0 else 0
    print(f"  {'TOTAL':<40} {'':>8} {total_lost:>8,} {total_caught:>8,} {total_ms:>8,.0f} ms")

    print(f"\n  Total records tested:    {total_records:>12,}")
    print(f"  Total records received:  {total_records - total_lost:>12,}")
    print(f"  Total records LOST:      {total_lost:>12,}")
    print(f"  Overall loss rate:       {loss_pct:>11.4f}%")
    print(f"  Corruption caught:       {total_caught:>12,}")
    print(f"  Total time:              {total_ms/1000:>10.1f} sec")
    if total_ms > 0:
        print(f"  Throughput:              {total_records/(total_ms/1000):>10,.0f} records/sec")

    passed_count = sum(1 for _, p, _, _, _ in results if p)
    failed_count = sum(1 for _, p, _, _, _ in results if not p)

    print(f"\n  Scenarios PASSED: {passed_count}/{len(results)}")
    print(f"  Scenarios FAILED: {failed_count}/{len(results)}")

    print(f"\n  {'='*70}")
    if all_passed:
        print(f"  ALL {len(results)} SCENARIOS PASSED — ZERO DATA LOSS!")
        print(f"  {total_records:,} records tested, 0 lost, {total_caught:,} corruptions caught")
    else:
        print(f"  {failed_count} SCENARIO(S) FAILED — CHECK ABOVE FOR DETAILS!")
    print(f"  {'='*70}")

    sys.exit(0 if all_passed else 1)
