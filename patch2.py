import os
import re

path = 'd:/cherryiot/cherryspc_package/cherry-precisions-product/CHERRY_SPC.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# Just use regex to find and replace the block
pattern = re.compile(r'        status_raw = data\[38\]\.upper\(\)\s+if status_raw == "A":.*?except:\s+compID = clean_data\[39:49\]\.strip\(\)', re.DOTALL)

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
            compID = compID_raw.strip()
            if not compID:
                compID = compID_raw[:10].strip()
        except:
            compID = compID_raw[:10].strip()'''

match = pattern.search(content)
if match:
    content = content[:match.start()] + replacement + content[match.end():]
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print('REGEX SUCCESS')
else:
    print('Regex failed too.')
