import re

file_path = r'd:\cherryiot\cherryspc_package\cherry-precisions-product\CHERRY_SPC.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Replace f"{new_val:.4f}" with formatted_val in the SQLite update block
# Specifically in: "", (f"{new_val:.4f}", new_status, d_raw, d_norm, t_like, old_r_val, f"{old_r_val}%", 
old_sql_bind = r'\"\"\", \(f\"\{new_val:\.4f\}\", new_status, d_raw, d_norm, t_like, old_r_val, f\"\{old_r_val\}%\"'
new_sql_bind = r'""", (formatted_val, new_status, d_raw, d_norm, t_like, old_r_val, f"{old_r_val}%"'

content = re.sub(old_sql_bind, new_sql_bind, content)

# Replace float(new_val) with formatted_val in the data_manager.buffer update block
# Specifically in: lst_parsed[4] = float(new_val)
old_buf_update = r'lst_parsed\[4\] = float\(new_val\)'
new_buf_update = r'lst_parsed[4] = formatted_val'

content = re.sub(old_buf_update, new_buf_update, content)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print("File successfully patched 3.")
