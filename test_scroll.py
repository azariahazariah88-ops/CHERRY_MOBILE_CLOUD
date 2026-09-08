import tksheet, customtkinter as ctk

try:
    app = ctk.CTk()
    sheet = tksheet.Sheet(app, show_y_scrollbar=False)
    scroll = ctk.CTkScrollbar(app, command=sheet.yview)
    
    # Check if we can bind scrollbar to tksheet
    sheet.MT.config(yscrollcommand=scroll.set)
    print("Binding successful!")
except Exception as e:
    print(f"Error: {e}")
