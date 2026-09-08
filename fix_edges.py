import re

with open('CHERRY_SPC.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Make all shadow frames transparent to remove the sharp pink/lavender edges
content = re.sub(r'(shadow\s*=\s*ctk\.CTkFrame\([^)]*fg_color=")#ede9fe', r'\g<1>transparent', content)

with open('CHERRY_SPC.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("Updated shadow colors to transparent!")
