import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.geometry("200x200")

style = ttk.Style()
style.theme_use("default")

style.layout("Vertical.TScrollbar",
             [('Vertical.Scrollbar.trough',
               {'children': [('Vertical.Scrollbar.thumb',
                              {'expand': '1', 'sticky': 'nswe'})],
                'sticky': 'ns'})])

style.configure("Vertical.TScrollbar", background="purple", troughcolor="white", bordercolor="white", relief="flat", width=8)

frame = tk.Frame(root)
frame.pack(fill="both", expand=True)
listbox = tk.Listbox(frame)
listbox.pack(side="left", fill="both", expand=True)
for i in range(100):
    listbox.insert("end", f"Item {i}")

scroll = ttk.Scrollbar(frame, command=listbox.yview, style="Vertical.TScrollbar")
scroll.pack(side="right", fill="y")
listbox.config(yscrollcommand=scroll.set)

print(style.layout("Vertical.TScrollbar"))
root.after(2000, root.destroy)
root.mainloop()
