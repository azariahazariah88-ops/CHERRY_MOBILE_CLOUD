import re

file_path = r'd:\cherryiot\cherryspc_package\cherry-precisions-product\CHERRY_SPC.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update text size and path effects
old_text_block = r'''                    t_obj = ax\.text\(
                        xi, yi - offset_y, f"\{yi:\.3f\}", 
                        color=color, fontsize=8, ha='center', va='top', fontweight='bold'
                    \)'''

new_text_block = '''                    import matplotlib.patheffects as path_effects
                    t_obj = ax.text(
                        xi, yi - offset_y, f"{yi:.4f}", 
                        color=color, fontsize=10, ha='center', va='top', fontweight='bold'
                    )
                    t_obj.set_path_effects([path_effects.withStroke(linewidth=3, foreground='white')])'''

content = re.sub(old_text_block, new_text_block, content)

# 2. Update dull yellow to bright orange-yellow (#FFC107)
content = content.replace('#FDE047', '#FFC107')

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print("File successfully patched with better text visibility and amber yellow color.")
