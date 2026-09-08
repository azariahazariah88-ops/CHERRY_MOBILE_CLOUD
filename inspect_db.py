import sys
sys.stdout.reconfigure(encoding='utf-8')
import re

with open('CHERRY_SPC.py', 'rb') as f:
    content = f.read().decode('utf-8')

# Find all occurrences of ctk.CTkFrame for headers
matches = re.finditer(r'self\.header_row_frame\s*=\s*ctk\.CTkFrame\([^)]*corner_radius=0\)', content)
for m in matches:
    print(m.group(0))
