import re
import os

filepath = r'd:\cherryiot\cherryspc_package\cherry-precisions-product\CHERRY_SPC.py'
with open(filepath, 'r', encoding='utf-8') as f:
    content = f.read()

# Replace resource_path with data_path
content2 = re.sub(r'sqlite3\.connect\(\s*resource_path\(\s*(.*?)\s*\)\s*\)', r'sqlite3.connect(data_path(\1))', content)

# Replace plain string connections
content3 = re.sub(r'sqlite3\.connect\(\s*([\'"].*?\.db[\'"])\s*\)', r'sqlite3.connect(data_path(\1))', content2)

# Check for any remaining sqlite3.connect without data_path or variables
lines = content3.split('\n')
for i, line in enumerate(lines):
    if 'sqlite3.connect(' in line or '_sqlite3.connect(' in line:
        if 'data_path' not in line and 'db_path' not in line and 'monolith_path' not in line and 'SetupDatabase.DB_FILE' not in line:
            print(f'{i+1}: {line.strip()}')

# Write it back
with open(filepath, 'w', encoding='utf-8') as f:
    f.write(content3)
