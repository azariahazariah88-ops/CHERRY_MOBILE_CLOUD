import re

file_path = r'd:\cherryiot\cherryspc_package\cherry-precisions-product\CHERRY_SPC.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Fix the reading zero-padding formatting
# Search for: r[3] = f"{new_val:.4f}"
# Replace with:
# formatted_val = f"{new_val:.4f}"
# if len(old_r_val) > len(formatted_val):
#     formatted_val = formatted_val.zfill(len(old_r_val))
# r[3] = formatted_val
old_format = r'r\[3\] = f"\{new_val:\.4f\}"'
new_format = '''formatted_val = f"{new_val:.4f}"
            if len(old_r_val) > len(formatted_val):
                formatted_val = formatted_val.zfill(len(old_r_val))
            r[3] = formatted_val'''
content = re.sub(old_format, new_format, content)

# 2. Add header strip with Refresh button to RunChatPage
# Search for: self._is_active = False   # becomes True when the page is shown
# Then search for: # === Scrollable Canvas Setup ===
old_init_part = r'(self\._is_active = False\s*# becomes True when the page is shown\s*)# === Scrollable Canvas Setup ==='
new_init_part = r'''\1
        # ====== HEADER ======
        self.header_strip = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0, border_width=0)
        self.header_strip.pack(side="top", fill="x")
        
        inner_hdr = ctk.CTkFrame(self.header_strip, fg_color="transparent")
        inner_hdr.pack(fill="x", padx=24, pady=(18, 16))
        
        ctk.CTkLabel(
            inner_hdr, text="Run Chart Monitor", font=("Segoe UI", 24, "bold"), text_color="#0f172a", anchor="w"
        ).pack(side="left")
        
        if hasattr(self, "refresh_buffer_data"):
            ctk.CTkButton(
                inner_hdr, text="Refresh Graph", width=120, height=36,
                fg_color="#2563eb", hover_color="#1d4ed8",
                command=self.refresh_buffer_data
            ).pack(side="right")
        
        # === Scrollable Canvas Setup ==='''

content = re.sub(old_init_part, new_init_part, content)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print("File successfully patched.")
