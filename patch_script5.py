import re

def patch_file():
    with open('CHERRY_SPC.py', 'r', encoding='utf-8') as f:
        content = f.read()

    # The goal is to replace `def _build_ui(self):` and `def save_config(self):`
    # First, let's extract the start of _build_ui to the end of save_config

    class_start = content.find('class ShiftTimePage(ctk.CTkFrame):')
    
    new_init_and_ui = """    def __init__(self, parent, app):
        super().__init__(parent, fg_color="white")
        self.app = app
        self.config = load_shift_config()
        self.entries = []
        self._build_ui()

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color="white", corner_radius=0, height=60)
        header.pack(fill="x", side="top", pady=10)
        
        back_btn = ctk.CTkButton(
            header, text="Back", width=60, height=32,
            fg_color="#f1f5f9", text_color="#1e293b", hover_color="#e2e8f0",
            font=("Segoe UI", 13, "bold"),
            command=self.go_back
        )
        back_btn.pack(side="left", padx=20)
        
        title_lbl = ctk.CTkLabel(header, text="Shift Time Setup", font=("Segoe UI", 20, "bold"), text_color="#0f172a")
        title_lbl.pack(side="left", padx=10)
        
        ctk.CTkFrame(self, fg_color="#e2e8f0", height=1).pack(fill="x")
        
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=40, pady=30)
        
        # Configuration Mode Dropdown
        mode_frame = ctk.CTkFrame(content, fg_color="transparent")
        mode_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        ctk.CTkLabel(mode_frame, text="Number of Shifts:", font=("Segoe UI", 14, "bold"), text_color="#1e293b").pack(side="left")
        
        import tkinter as tk
        self.mode_var = tk.StringVar(value="3 Shifts")
        num_shifts = len(self.config) if self.config else 3
        if num_shifts == 1:
            self.mode_var.set("1 Shift (General)")
        elif num_shifts == 2:
            self.mode_var.set("2 Shifts")
        else:
            self.mode_var.set("3 Shifts")
            
        mode_dropdown = ctk.CTkOptionMenu(
            mode_frame, variable=self.mode_var,
            values=["1 Shift (General)", "2 Shifts", "3 Shifts"],
            width=160, font=("Segoe UI", 13),
            fg_color="#f8fafc", text_color="#0f172a", button_color="#e2e8f0", button_hover_color="#cbd5e1",
            command=self._on_mode_change
        )
        mode_dropdown.pack(side="left", padx=15)
        
        self.form_card = ctk.CTkFrame(content, fg_color="#f8fafc", corner_radius=12, border_width=1, border_color="#e2e8f0")
        self.form_card.pack(fill="x", padx=10, pady=10)
        
        self._build_form_rows()
        
    def _on_mode_change(self, choice):
        self._build_form_rows(keep_existing=False)
        
    def _build_form_rows(self, keep_existing=True):
        import tkinter as tk
        # Clear existing form card
        for widget in self.form_card.winfo_children():
            widget.destroy()
            
        self.entries = []
        mode = self.mode_var.get()
        if mode == "1 Shift (General)":
            num_rows = 1
        elif mode == "2 Shifts":
            num_rows = 2
        else:
            num_rows = 3
            
        existing_shifts = list(self.config.items())
        
        for i in range(num_rows):
            shift_name_val = ""
            start_val = ""
            end_val = ""
            
            if keep_existing and i < len(existing_shifts):
                shift_name_val = existing_shifts[i][0]
                start_val = existing_shifts[i][1].get("start", "")
                end_val = existing_shifts[i][1].get("end", "")
            elif not keep_existing:
                # Provide defaults based on mode
                if num_rows == 1:
                    shift_name_val = "GS"
                    start_val = "08:00"
                    end_val = "20:00"
                else:
                    shift_name_val = f"Shift {['A', 'B', 'C'][i]}"
                    if i == 0:
                        start_val, end_val = "08:00", "16:00"
                    elif i == 1:
                        start_val, end_val = "16:00", "00:00"
                    elif i == 2:
                        start_val, end_val = "00:00", "08:00"
                
            shift_frame = ctk.CTkFrame(self.form_card, fg_color="transparent")
            shift_frame.pack(fill="x", padx=20, pady=15)
            
            # Shift Name
            ctk.CTkLabel(shift_frame, text=f"Shift {i+1} Name:", font=("Segoe UI", 13, "bold"), text_color="#1e293b").pack(side="left")
            name_var = tk.StringVar(value=shift_name_val)
            name_entry = ctk.CTkEntry(shift_frame, textvariable=name_var, width=120, font=("Segoe UI", 13), placeholder_text="e.g. GS")
            name_entry.pack(side="left", padx=(5, 20))
            
            # Start Time
            ctk.CTkLabel(shift_frame, text="Start Time:", font=("Segoe UI", 13), text_color="#475569").pack(side="left", padx=(0, 5))
            start_var = tk.StringVar(value=start_val)
            start_entry = ctk.CTkEntry(shift_frame, textvariable=start_var, width=80, font=("Segoe UI", 13), placeholder_text="HH:MM")
            start_entry.pack(side="left", padx=5)
            start_entry.bind("<Button-1>", lambda e, v=start_var, w=start_entry: self.open_clock_popup(w, v))
            try: start_entry._entry.bind("<Button-1>", lambda e, v=start_var, w=start_entry: self.open_clock_popup(w, v))
            except: pass
            
            # End Time
            ctk.CTkLabel(shift_frame, text="End Time:", font=("Segoe UI", 13), text_color="#475569").pack(side="left", padx=(30, 5))
            end_var = tk.StringVar(value=end_val)
            end_entry = ctk.CTkEntry(shift_frame, textvariable=end_var, width=80, font=("Segoe UI", 13), placeholder_text="HH:MM")
            end_entry.pack(side="left", padx=5)
            end_entry.bind("<Button-1>", lambda e, v=end_var, w=end_entry: self.open_clock_popup(w, v))
            try: end_entry._entry.bind("<Button-1>", lambda e, v=end_var, w=end_entry: self.open_clock_popup(w, v))
            except: pass
            
            self.entries.append({"name": name_var, "start": start_var, "end": end_var})
            
        btn_frame = ctk.CTkFrame(self.form_card, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=20)
        
        save_btn = ModernButton(
            btn_frame, text="💾 Save Changes", width=140, height=36,
            fg_color="#10b981", text_color="white", hover_color="#059669",
            command=self.save_config
        )
        save_btn.pack(side="right")
"""

    new_save_config = """    def save_config(self):
        new_config = {}
        intervals = []
        from tkinter import messagebox
        for row in self.entries:
            name = row["name"].get().strip()
            start = row["start"].get().strip()
            end = row["end"].get().strip()
            
            if not name or not start or not end:
                messagebox.showerror("Missing Fields", "Please completely fill out all configured shifts.")
                return
                
            try:
                s_parts = start.split(":")
                e_parts = end.split(":")
                s_m = int(s_parts[0]) * 60 + int(s_parts[1])
                e_m = int(e_parts[0]) * 60 + int(e_parts[1])
                if s_m == e_m:
                    messagebox.showerror("Invalid Time", f"Shift '{name}' cannot have the same start and end time.")
                    return
                intervals.append((name, s_m, e_m, start, end))
            except Exception:
                messagebox.showerror("Invalid Format", f"Shift '{name}' has an invalid time format. Use HH:MM.")
                return
        
        if len(intervals) > 1:
            for i in range(len(intervals)):
                name1, s1, e1, st1, en1 = intervals[i]
                for j in range(i + 1, len(intervals)):
                    name2, s2, e2, st2, en2 = intervals[j]
                    
                    def get_minutes(s, e):
                        if s < e: return set(range(s, e))
                        else: return set(range(s, 24*60)) | set(range(0, e))
                        
                    if get_minutes(s1, e1) & get_minutes(s2, e2):
                        messagebox.showerror("Shift Overlap", f"Shift '{name1}' and Shift '{name2}' overlap.\\nPlease ensure shifts do not overlap.")
                        return
                    
        for name, s_m, e_m, st, en in intervals:
            new_config[name] = {"start": st, "end": en}
            
        save_shift_config(new_config)
        self.config = new_config
        messagebox.showinfo("Success", "Shift times saved successfully!")
"""

    # We will replace from __init__ down to open_clock_popup
    # Then we will replace save_config
    
    init_start = content.find('    def __init__(self, parent, app):', class_start)
    open_clock_popup_start = content.find('    def open_clock_popup(self, entry_widget, target_var):', init_start)
    
    content = content[:init_start] + new_init_and_ui + "\\n" + content[open_clock_popup_start:]
    
    # Re-find save_config after the first replacement
    class_start = content.find('class ShiftTimePage(ctk.CTkFrame):')
    save_config_start = content.find('    def save_config(self):', class_start)
    
    # Find the end of save_config (next def or end of class)
    next_def = content.find('    def go_back(self):', save_config_start)
    
    content = content[:save_config_start] + new_save_config + "\\n" + content[next_def:]
    
    with open('CHERRY_SPC.py', 'w', encoding='utf-8') as f:
        f.write(content)
    
    print("Patch applied successfully.")

if __name__ == '__main__':
    patch_file()
