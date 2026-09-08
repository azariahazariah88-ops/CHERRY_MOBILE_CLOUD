import tkinter as tk
import customtkinter as ctk

app = ctk.CTk()
app.geometry("400x400")
app.configure(fg_color="#ffffff")

frame = ctk.CTkFrame(app, corner_radius=16, fg_color="#fdf4ff", border_width=1, border_color="#a78bfa")
frame.pack(fill="both", expand=True, padx=20, pady=20)

inner_wrapper = tk.Frame(frame, bg="#fdf4ff")
inner_wrapper.pack(fill="both", expand=True, padx=12, pady=12)

header = tk.Frame(inner_wrapper, bg="#f5f3ff", height=42)
header.pack(side="top", fill="x")

sheet = tk.Frame(inner_wrapper, bg="#fdf4ff")
sheet.pack(side="bottom", fill="both", expand=True)

def apply_table_corner_masks(widget, radius=12, outer_color="#fdf4ff", top_inner="#f5f3ff", bottom_inner="#fdf4ff"):
    import tkinter as tk
    for anchor, x, y, start, inner_color in [
        ("nw", 0.0, 0.0, 90, top_inner),
        ("ne", 1.0, 0.0, 0, top_inner),
        ("sw", 0.0, 1.0, 180, bottom_inner),
        ("se", 1.0, 1.0, 270, bottom_inner)
    ]:
        c = tk.Canvas(widget, width=radius, height=radius, bg=outer_color, highlightthickness=0)
        c.place(relx=x, rely=y, anchor=anchor)
        if anchor == "nw": bbox = (0, 0, radius*2, radius*2)
        elif anchor == "ne": bbox = (-radius, 0, radius, radius*2)
        elif anchor == "sw": bbox = (0, -radius, radius*2, radius)
        else: bbox = (-radius, -radius, radius, radius)
        c.create_arc(bbox, start=start, extent=90, fill=inner_color, outline=inner_color)

apply_table_corner_masks(inner_wrapper)

app.after(3000, app.destroy)
app.mainloop()
