import sys

file_path = r'd:\cherryiot\cherryspc_package\cherry-precisions-product\CHERRY_SPC.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

import re

# 1. Fix SQLite update time constraint
old_sql_pattern = r'cursor\.execute\(\"\"\"\s*UPDATE measurements SET reading=\?, status=\?\s*WHERE id = \(\s*SELECT id FROM measurements\s*WHERE \(date = \? OR date = \?\)\s*AND time = \?\s*AND \(reading = \? OR reading LIKE \?\)\s*AND UPPER\(status\) LIKE \?\s*LIMIT 1\s*\)\s*\"\"\", \(f\"\{new_val:\.4f\}\", new_status, d_raw, d_norm, t_str, old_r_val, f\"\{old_r_val\}%\",\s*f\"%\{s_prefix\}%\"\)\)'

new_sql = '''parts_t = t_str.split(":")
                t_like = f"%{parts_t[1]}:{parts_t[2]}" if len(parts_t) == 3 else t_str
                cursor.execute("""
                    UPDATE measurements SET reading=?, status=?
                    WHERE id = (
                        SELECT id FROM measurements
                        WHERE (date = ? OR date = ?)
                          AND time LIKE ?
                          AND (reading = ? OR reading LIKE ?)
                          AND UPPER(status) LIKE ?
                        LIMIT 1
                    )
                """, (f"{new_val:.4f}", new_status, d_raw, d_norm, t_like, old_r_val, f"{old_r_val}%", 
f"%{s_prefix}%"))'''

content = re.sub(old_sql_pattern, new_sql, content)

# 2. Fix data_manager.buffer time match logic (which the user messed up)
# The user changed: buf_time = f"{int(parsed[0]):02d}:{int(parsed[1]):02d}:{int(parsed[2]):02d}"
# Or we might have replaced it. Let's make sure it handles string integers correctly.
old_buf_match_pattern = r'if len\(parsed\) >= 15:\s*(?:try:\s*)?buf_time = f"\{.*?\}"\s*(?:except Exception:\s*buf_time = f"\{.*?\}"\s*)?if buf_time == t_str and parsed\[3\] == d_raw'

new_buf_match = '''if len(parsed) >= 15:
                        try:
                            buf_time = f"{int(parsed[0])}:{int(parsed[1]):02d}:{int(parsed[2]):02d}"
                        except Exception:
                            buf_time = f"{str(parsed[0]).strip()}:{str(parsed[1]).strip().zfill(2)}:{str(parsed[2]).strip().zfill(2)}"
                        if buf_time == t_str and parsed[3] == d_raw'''

content = re.sub(old_buf_match_pattern, new_buf_match, content)


with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print('File updated successfully.')
