import os

path = 'd:/cherryiot/cherryspc_package/cherry-precisions-product/CHERRY_SPC.py'
with open(path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
in_block = False
replaced = False

for i, line in enumerate(lines):
    if i == 620: # 0-indexed, so line 621 is index 620
        in_block = True
        new_lines.extend([
            '        # --- Support both 59-char and 58-char strings (missing separator) ---\n',
            '        is_short = (len(data) == 58)\n',
            '        status_idx = 37 if is_short else 38\n',
            '        compid_idx = 38 if is_short else 39\n',
            '\n',
            '        status_raw = data[status_idx].upper()\n',
            '\n',
            '        if status_raw == "A":\n',
            '            status = "ACCEPTED"\n',
            '        elif status_raw == "B":\n',
            '            status = "REJECTED"\n',
            '        elif status_raw == "C":\n',
            '            status = "REWORK"\n',
            '        else:\n',
            '            status = f"UNKNOWN (\'{status_raw}\')"\n',
            '            with open("unknown_packets.log", "a") as f:\n',
            '                f.write(f"RAW PACKET: {repr(packet)}\\n")\n',
            '            return None\n',
            '\n',
            '        # --- IDs ---\n',
            '        # Handle variable length compID by anchoring from the end if padding is present.\n',
            '        clean_data = data.strip()\n',
            '        if clean_data.endswith("#"):\n',
            '            clean_data = clean_data[:-1].rstrip() + "#"\n',
            '\n',
            '        if clean_data.endswith("0000#"):\n',
            '            # Expected suffix before \'#\': userID (3) + cncID (2) + "0000"\n',
            '            compID = clean_data[compid_idx:-10].strip()\n',
            '            userID = clean_data[-10:-7]\n',
            '            cncID = clean_data[-7:-5]\n',
            '        elif clean_data.endswith("000#"):\n',
            '            # Expected suffix before \'#\': userID (3) + cncID (3) + "000"\n',
            '            compID = clean_data[compid_idx:-10].strip()\n',
            '            userID = clean_data[-10:-7]\n',
            '            cncID = clean_data[-7:-4]\n',
            '        else:\n',
            '            # Fallback to fixed indexing\n',
            '            compID = clean_data[compid_idx:compid_idx+10].strip()\n',
            '            userID = clean_data[compid_idx+10:compid_idx+13]\n',
            '            cncID = clean_data[compid_idx+13:compid_idx+15].strip()\n',
            '\n'
        ])
    elif i > 620 and i <= 655:
        # Skip the old block
        pass
    else:
        new_lines.append(line)

with open(path, 'w', encoding='utf-8') as f:
    f.writelines(new_lines)
print('SUCCESS')
