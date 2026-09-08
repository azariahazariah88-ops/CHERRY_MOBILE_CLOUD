import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
content = open('d:/cherryiot/cherryspc_package/cherry-precisions-product/CHERRY_SPC.py', 'r', encoding='utf-8').read()
lines = content.split('\n')

# Find where START command is sent
for i, l in enumerate(lines):
    if 'START' in l:
        print(f'{i+1}: {l.strip()[:120]}')

print("---")
# Find connect_serial or similar
for i, l in enumerate(lines):
    if 'def connect_serial' in l or 'def on_connect' in l or 'def start_master' in l:
        for j in range(i, min(i+30, len(lines))):
            print(f'{j+1}: {lines[j].rstrip()[:120]}')
        print("===")
