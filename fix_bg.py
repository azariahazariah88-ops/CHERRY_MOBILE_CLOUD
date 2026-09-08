import re

with open('CHERRY_SPC.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Add bg_color="transparent" to table_shadow and table_card
content = re.sub(r'(table_shadow\s*=\s*ctk\.CTkFrame\([^)]*corner_radius=27)', r'\g<1>, bg_color="transparent"', content)
content = re.sub(r'(table_card\s*=\s*ctk\.CTkFrame\([^)]*corner_radius=25)', r'\g<1>, bg_color="transparent"', content)

with open('CHERRY_SPC.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("Added bg_color transparent!")
