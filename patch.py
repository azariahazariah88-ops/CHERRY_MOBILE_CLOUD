import os

path = 'd:/cherryiot/cherryspc_package/cherry-precisions-product/CHERRY_SPC.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

target = '''        status_raw = data[38].upper()

        if status_raw == "A":
            status = "ACCEPTED"
        elif status_raw == "B":
            status = "REJECTED"
        elif status_raw == "C":
            status = "REWORK"
        else:
            status = f"UNKNOWN ('{status_raw}')"
            with open("unknown_packets.log", "a") as f:
                f.write(f"RAW PACKET: {repr(packet)}\\n")
            return None

        # --- IDs ---
        try:
            # Handle variable length compID by anchoring from the end if padding is present.
            # Some versions send right-padded strings, others send exactly 10 chars.
            compID = clean_data[39:-10].strip()
            if not compID:
                compID = clean_data[39:49].strip()
        except:
            compID = clean_data[39:49].strip()'''

replacement = '''        # --- Support both 59-char and 58-char strings (missing separator) ---
        if len(data) == 58:
            status_raw = data[37].upper()
            compID_raw = clean_data[38:-10]
        else:
            status_raw = data[38].upper()
            compID_raw = clean_data[39:-10]

        if status_raw == "A":
            status = "ACCEPTED"
        elif status_raw == "B":
            status = "REJECTED"
        elif status_raw == "C":
            status = "REWORK"
        else:
            status = f"UNKNOWN ('{status_raw}')"
            with open("unknown_packets.log", "a") as f:
                f.write(f"RAW PACKET: {repr(packet)}\\n")
            return None

        # --- IDs ---
        try:
            # Handle variable length compID by anchoring from the end if padding is present.
            # Some versions send right-padded strings, others send exactly 10 chars.
            compID = compID_raw.strip()
            if not compID:
                compID = compID_raw[:10].strip()
        except:
            compID = compID_raw[:10].strip()'''

if target in content:
    content = content.replace(target, replacement)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print('SUCCESS')
else:
    print('Target not found again.')
