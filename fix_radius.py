import re

with open('CHERRY_SPC.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace corner_radius for table_shadow
content = re.sub(r'(table_shadow\s*=\s*ctk\.CTkFrame\([^)]*corner_radius=)\d+', r'\g<1>27', content)

# Replace corner_radius for table_card
content = re.sub(r'(table_card\s*=\s*ctk\.CTkFrame\([^)]*corner_radius=)\d+', r'\g<1>25', content)

with open('CHERRY_SPC.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("Updated corner radius!")
