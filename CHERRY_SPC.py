# ---------------- Standard Library ----------------
import os
import json
import sqlite3
import time
import queue
import threading
import datetime
import sys
import re
import subprocess
import requests
from PIL import Image, ImageDraw, ImageOps, ImageEnhance

# ---------------- Tkinter / CustomTkinter ----------------
import tkinter as tk
from tkinter import messagebox, filedialog
from tkinter import ttk
import customtkinter as ctk
from tkcalendar import DateEntry

# ---------------- Serial Communication ----------------
import serial
import serial.tools.list_ports

# ---------------- Plotting ----------------
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


# ---------------- Table / Sheet ----------------
import tksheet
import tempfile

from ui_animations import Easing, AnimationHelper, HoverAnimation

class ModernCardFrame(ctk.CTkFrame):
    """
    Premium card container frame matching UI/UX specifications.
    Features corner_radius=12, fg_color="#FAFAFA", border_width=1, border_color="#E0E0E0".
    """
    def __init__(self, parent, **kwargs):
        # Override default CustomTkinter styles with design token values
        kwargs["corner_radius"] = kwargs.get("corner_radius", 12)
        kwargs["fg_color"] = kwargs.get("fg_color", "#FAFAFA")
        kwargs["border_width"] = kwargs.get("border_width", 1)
        kwargs["border_color"] = kwargs.get("border_color", "#E0E0E0")
        super().__init__(parent, **kwargs)

class ModernButton(ctk.CTkButton):
    def __init__(self, parent, **kwargs):
        # Standardize font to Segoe UI
        if "font" not in kwargs:
            kwargs["font"] = ("Segoe UI", 11, "normal")
        else:
            font_val = kwargs["font"]
            if isinstance(font_val, tuple) and len(font_val) >= 2:
                kwargs["font"] = ("Segoe UI", font_val[1], font_val[2] if len(font_val) > 2 else "normal")
                
        takefocus_val = kwargs.pop("takefocus", None)
        super().__init__(parent, **kwargs)
        if takefocus_val is not None:
            try:
                self._canvas.configure(takefocus=takefocus_val)
            except:
                pass
        
        # Resolve normal_color and hover_color
        normal_color = self.cget("fg_color")
        hover_color = self.cget("hover_color")
        
        if isinstance(normal_color, (list, tuple)):
            normal_color = normal_color[0]
        if isinstance(hover_color, (list, tuple)):
            hover_color = hover_color[0]
            
        if (kwargs.get("hover") is not False and
            isinstance(normal_color, str) and normal_color.startswith("#") and 
            isinstance(hover_color, str) and hover_color.startswith("#")):
            try:
                self.hover_anim = HoverAnimation(self, hover_color, normal_color, duration=150)
            except Exception as e:
                pass

    def configure(self, **kwargs):
        super().configure(**kwargs)
        if "fg_color" in kwargs or "hover_color" in kwargs:
            normal_color = self.cget("fg_color")
            hover_color = self.cget("hover_color")
            if isinstance(normal_color, (list, tuple)): normal_color = normal_color[0]
            if isinstance(hover_color, (list, tuple)): hover_color = hover_color[0]
            if hasattr(self, "hover_anim") and self.hover_anim:
                if isinstance(normal_color, str) and normal_color.startswith("#"):
                    self.hover_anim.normal_color = normal_color
                if isinstance(hover_color, str) and hover_color.startswith("#"):
                    self.hover_anim.hover_color = hover_color

def center_toplevel_window(toplevel_win, width, height, parent_win):
    """
    Centers a toplevel window of a given width and height relative to its parent window.
    Ensures that the popup is positioned correctly across different screen resolutions and DPI scaling.
    """
    toplevel_win.update_idletasks()
    
    screen_w = toplevel_win.winfo_screenwidth()
    screen_h = toplevel_win.winfo_screenheight()
    
    center_x = (screen_w - width) // 2
    center_y = (screen_h - height) // 2
    
    if center_x < 0: center_x = 0
    if center_y < 0: center_y = 0

    toplevel_win.geometry(f"{width}x{height}+{center_x}+{center_y}")


# ─────────────────────────────────────────────────────────────────────────────
#  Themed Dialog — replaces plain tkinter messagebox with on-brand design
# ─────────────────────────────────────────────────────────────────────────────
class ThemedDialog(ctk.CTkToplevel):
    """
    A fully themed modal dialog that matches the Cherry SPC purple/lavender UI.
    Supports: info, warning, error, question (yes/no), and ok/cancel prompts.
    """

    # Icon characters and their accent colours
    _ICONS = {
        "info":     ("ℹ",  "#475569", "#f1f5f9"),
        "warning":  ("⚠",  "#d97706", "#fffbeb"),
        "error":    ("✕",  "#dc2626", "#fef2f2"),
        "question": ("?",  "#475569", "#f1f5f9"),
        "success":  ("✓",  "#059669", "#ecfdf5"),
    }

    def __init__(self, parent, title: str, message: str,
                 kind: str = "info",
                 buttons: list | None = None,
                 default_result=None):
        """
        Parameters
        ----------
        parent  : tk widget – used for centering
        title   : dialog window title
        message : body text
        kind    : "info" | "warning" | "error" | "question" | "success"
        buttons : list of (label, return_value) tuples
                  default → [("OK", True)] or [("Yes", True), ("No", False)]
        default_result : value returned if user closes with the X button
        """
        # --- find a real Tk root ---
        try:
            root = parent.winfo_toplevel()
        except Exception:
            root = None

        super().__init__(root)

        self._result = default_result

        # ── window chrome ──────────────────────────────────────────────────
        self.title(title)
        self.resizable(False, False)
        self.grab_set()                   # modal
        self.lift()
        self.attributes("-topmost", True)
        self.configure(fg_color="#ffffff")
        try:
            self.iconbitmap("")           # clear default icon
        except Exception:
            pass

        icon_char, accent, accent_bg = self._ICONS.get(kind, self._ICONS["info"])
        btn_defs = buttons or (
            [("Yes", True), ("No", False)] if kind == "question"
            else [("OK", True)]
        )

        # ── grey top accent bar ──────────────────────────────────────────
        top_bar = ctk.CTkFrame(self, fg_color="#64748b", height=4, corner_radius=0)
        top_bar.pack(fill="x", side="top")

        # ── button row (packed to bottom) ──────────────────────────────────
        btn_row = ctk.CTkFrame(self, fg_color="#f8fafc", corner_radius=0)
        btn_row.pack(fill="x", side="bottom", pady=0)

        # thin divider (above buttons)
        ctk.CTkFrame(self, fg_color="#e2e8f0", height=1, corner_radius=0).pack(fill="x", side="bottom")

        # ── body (takes remaining space) ───────────────────────────────────
        body = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0)
        body.pack(fill="both", expand=True, side="top")

        # icon circle
        icon_frame = ctk.CTkFrame(body, fg_color=accent_bg,
                                   width=52, height=52, corner_radius=26)
        icon_frame.pack(pady=(28, 0))
        icon_frame.pack_propagate(False)
        ctk.CTkLabel(icon_frame, text=icon_char,
                     font=("Segoe UI", 22, "bold"),
                     text_color=accent).place(relx=0.5, rely=0.5, anchor="center")

        # title label
        ctk.CTkLabel(body, text=title,
                     font=("Segoe UI", 15, "bold"),
                     text_color="#1e293b").pack(pady=(14, 0), padx=30)

        # message
        ctk.CTkLabel(body, text=message,
                     font=("Segoe UI", 12),
                     text_color="#475569",
                     wraplength=320,
                     justify="center").pack(pady=(8, 24), padx=30)

        # reverse so primary action is on the right
        for label, val in reversed(btn_defs):
            is_primary = (val is True)
            _v = val   # capture for closure
            b = ctk.CTkButton(
                btn_row,
                text=label,
                width=100, height=36,
                corner_radius=8,
                font=("Segoe UI", 12, "bold" if is_primary else "normal"),
                fg_color="#475569" if is_primary else "#ffffff",
                hover_color="#334155" if is_primary else "#f1f5f9",
                text_color="#ffffff" if is_primary else "#334155",
                border_width=0 if is_primary else 1,
                border_color="#cbd5e1",
                command=lambda v=_v: self._close(v)
            )
            b.pack(side="right", padx=(14 if is_primary else 0, 14 if not is_primary else 14), pady=12)

        # ── size & position ────────────────────────────────────────────────
        self.update_idletasks()
        w = 380
        h = max(180, self.winfo_reqheight())
        try:
            self.minsize(w, h)
            self.maxsize(w, h)
        except Exception:
            pass
        center_toplevel_window(self, w, h, root)

        # handle window-close (X) button
        self.protocol("WM_DELETE_WINDOW", lambda: self._close(default_result))

        # block until closed
        self.wait_window()

    def _close(self, value):
        self._result = value
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()

    @property
    def result(self):
        return self._result


# ── drop-in replacement for `from tkinter import messagebox` ─────────────────
class _ThemedMessagebox:
    """Mimics tkinter.messagebox API but shows ThemedDialog instead."""

    @staticmethod
    def _parent():
        """Try to find the live Tk root window for centring."""
        try:
            import tkinter as _tk
            roots = [w for w in _tk._default_root.children.values()
                     if isinstance(w, _tk.Tk)] if _tk._default_root else []
            return _tk._default_root
        except Exception:
            return None

    @classmethod
    def showinfo(cls, title, message, **_):
        ThemedDialog(cls._parent(), title, message, kind="info")

    @classmethod
    def showwarning(cls, title, message, **_):
        ThemedDialog(cls._parent(), title, message, kind="warning")

    @classmethod
    def showerror(cls, title, message, **_):
        ThemedDialog(cls._parent(), title, message, kind="error")

    @classmethod
    def askyesno(cls, title, message, **_):
        dlg = ThemedDialog(cls._parent(), title, message,
                           kind="question",
                           buttons=[("Yes", True), ("No", False)],
                           default_result=False)
        return dlg.result

    @classmethod
    def askokcancel(cls, title, message, **_):
        dlg = ThemedDialog(cls._parent(), title, message,
                           kind="question",
                           buttons=[("OK", True), ("Cancel", False)],
                           default_result=False)
        return dlg.result

    @classmethod
    def askyesnocancel(cls, title, message, **_):
        dlg = ThemedDialog(cls._parent(), title, message,
                           kind="question",
                           buttons=[("Yes", True), ("No", False), ("Cancel", None)],
                           default_result=None)
        return dlg.result


# Override the tkinter messagebox module-level object so all existing calls
# (messagebox.showinfo, messagebox.askyesno, etc.) automatically use our theme.
import tkinter as _tk_mod
import tkinter.messagebox as _orig_mb

# Patch both the imported reference and the module attribute
_orig_mb.showinfo    = _ThemedMessagebox.showinfo
_orig_mb.showwarning = _ThemedMessagebox.showwarning
_orig_mb.showerror   = _ThemedMessagebox.showerror
_orig_mb.askyesno    = _ThemedMessagebox.askyesno
_orig_mb.askokcancel = _ThemedMessagebox.askokcancel

# The local `messagebox` name at the top of THIS file now points to themed version
messagebox = _ThemedMessagebox


class SidebarButton(ctk.CTkFrame):

    def __init__(self, parent, symbol, word, command, **kwargs):
        super().__init__(parent, fg_color="transparent", corner_radius=10, height=48, **kwargs)
        self.pack_propagate(False)
        self.command = command
        self.symbol = symbol
        self.word = word
        
        self.symbol_lbl = ctk.CTkLabel(
            self,
            font=("Segoe UI", 16),
            text_color="#64748b",
            anchor="center",
            width=40,
            fg_color="transparent"
        )
        if isinstance(symbol, dict):
            self.symbol_lbl.configure(text="", image=symbol["inactive"])
        else:
            self.symbol_lbl.configure(text=symbol)
        self.symbol_lbl.pack(side="left", padx=4, fill="y")
        
        self.word_lbl = ctk.CTkLabel(
            self,
            text=word,
            font=("Segoe UI", 13, "bold"),
            text_color="#1e293b",
            anchor="w",
            fg_color="transparent"
        )
        self.word_lbl.pack(side="left", fill="both", expand=True, padx=(0, 16))
        
        # Bind events
        for widget in (self, self.symbol_lbl, self.word_lbl):
            widget.bind("<Enter>", self.on_enter)
            widget.bind("<Leave>", self.on_leave)
            widget.bind("<Button-1>", self.on_click)
            
        self.active = False
        
    def on_enter(self, event):
        if not self.active:
            self.configure(fg_color="#f1f5f9") # Light grey hover
            
    def on_leave(self, event):
        if not self.active:
            self.configure(fg_color="transparent")
            
    def on_click(self, event):
        self.command()
        
    def set_active(self, active):
        self.active = active
        if active:
            self.configure(fg_color="#f8fafc") # Table background grey
            if isinstance(self.symbol, dict):
                self.symbol_lbl.configure(image=self.symbol["active"])
            else:
                self.symbol_lbl.configure(text_color="#000000")
            self.word_lbl.configure(text_color="#000000")
        else:
            self.configure(fg_color="transparent")
            if isinstance(self.symbol, dict):
                self.symbol_lbl.configure(image=self.symbol["inactive"])
            else:
                self.symbol_lbl.configure(text_color="#64748b")
            self.word_lbl.configure(text_color="#1e293b")

    def collapse(self):
        if self.word_lbl.winfo_ismapped():
            self.word_lbl.pack_forget()

    def expand(self):
        if not self.word_lbl.winfo_ismapped():
            self.word_lbl.pack(side="left", fill="both", expand=True, padx=(0, 16))

def make_sheet_auto_resize(sheet_obj, frame_obj, cols):
    """Binds configure event of frame_obj to resize columns of sheet_obj to fit 100%."""
    def do_resize(event=None):
        w = frame_obj.winfo_width()
        if w > 100:
            cols_count = len(cols)
            avg_w = (w - 20) // cols_count if cols_count > 0 else 100
            for i in range(cols_count):
                try:
                    sheet_obj.column_width(column=i, width=avg_w, only_set_if_too_small=False)
                except:
                    try: sheet_obj.column_width(i, avg_w)
                    except: pass
            try: sheet_obj.refresh()
            except:
                try: sheet_obj.redraw()
                except: pass
    frame_obj.bind("<Configure>", do_resize)
    # Trigger initial size
    frame_obj.after(100, do_resize)
    return do_resize





# ==========================================================
# Shift Time Calculation Helpers
# ==========================================================
def load_shift_config():
    """Loads shift configuration from shift_config.json."""
    default_config = {
        "A": {"start": "06:00", "end": "14:00"},
        "B": {"start": "14:00", "end": "22:00"},
        "C": {"start": "22:00", "end": "06:00"}
    }
    path = data_path("shift_config.json")
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return default_config

def save_shift_config(config):
    """Saves shift configuration to shift_config.json."""
    path = data_path("shift_config.json")
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4)
    except Exception as e:
        print("Error saving shift config:", e)

def get_current_shift(time_str):
    """
    Given a time string 'HH:MM' or 'HH:MM:SS', return the corresponding shift ('A', 'B', 'C').
    If it doesn't match any, return ''.
    """
    try:
        parts = time_str.strip().split(":")
        if len(parts) < 2:
            return ""
        
        h, m = int(parts[0]), int(parts[1])
        t_minutes = h * 60 + m
        
        config = load_shift_config()
        for shift_name, times in config.items():
            start_parts = times.get("start", "00:00").split(":")
            end_parts = times.get("end", "00:00").split(":")
            
            s_m = int(start_parts[0]) * 60 + int(start_parts[1])
            e_m = int(end_parts[0]) * 60 + int(end_parts[1])
            
            if s_m < e_m:
                if s_m <= t_minutes < e_m:
                    return shift_name
            else:
                if t_minutes >= s_m or t_minutes < e_m:
                    return shift_name
    except:
        pass
    return ""


def resource_path(relative_path):
    """Return absolute path for EXE and normal run."""
    try:
        base_path = sys._MEIPASS    # EXE temp folder
    except Exception:
        # When running normally (not EXE)
        base_path = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base_path, relative_path)

def data_path(relative_path):
    """Return absolute path for persistent data (like DBs) in AppData."""
    try:
        if hasattr(sys, 'frozen'):
            appdata = os.getenv('APPDATA')
            if appdata:
                base_path = os.path.join(appdata, "Cherry SPC")
                if not os.path.exists(base_path):
                    os.makedirs(base_path)
            else:
                base_path = os.path.dirname(sys.executable)
        else:
            base_path = os.path.dirname(os.path.abspath(__file__))
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# --- WINDOWS 10/11 HIGH DPI FIX ---
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

def add_corners(im, rad):
    """Add rounded corners to an image"""
    circle = Image.new('L', (rad * 2, rad * 2), 0)
    draw = ImageDraw.Draw(circle)
    draw.ellipse((0, 0, rad * 2, rad * 2), fill=255)
    alpha = Image.new('L', im.size, 255)
    w, h = im.size
    alpha.paste(circle.crop((0, 0, rad, rad)), (0, 0))
    alpha.paste(circle.crop((0, rad, rad, rad * 2)), (0, h - rad))
    alpha.paste(circle.crop((rad, 0, rad * 2, rad)), (w - rad, 0))
    alpha.paste(circle.crop((rad, rad, rad * 2, rad * 2)), (w - rad, h - rad))
    im.putalpha(alpha)
    return im


# --- GLOBAL STATE FOR REPORT PAGE PERSISTENCE ---
REPORT_FILTER_STATE = {}

# --- EXPORT LIBRARIES ---
try:
    import openpyxl
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
except ImportError:
    openpyxl = None

try:
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage, PageBreak, KeepTogether
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.pdfgen import canvas
except ImportError:
    # If reportlab is missing, we will handle it gracefully in the export method
    pass

class DataManager:
    """Central buffer for all parsed AirGauge data."""
    def __init__(self):
        self.buffer = []          # store all parsed readings
        self.subscribers = []     # pages that want to receive updates (LiveData, RunChat)

    def subscribe(self, page):
        """Register a page (like LiveDataPage or RunChatPage) for live updates."""
        if page not in self.subscribers:
            self.subscribers.append(page)

    def add_parsed(self, parsed):
        """Add new parsed data and broadcast to all subscribers."""
        if not parsed:
            return
        self.buffer.append(parsed)
        # notify all pages that care
        for page in list(self.subscribers):
            try:
                page.update_with_parsed(parsed)
            except Exception as e:
                print(f"Update error in {page.__class__.__name__}: {e}")

LIVE_DATA_FILE = "live_data_log.json"
try:
    if os.path.exists(LIVE_DATA_FILE):
        os.remove(LIVE_DATA_FILE)
        print("Old live data cleared (fresh start).")
except Exception as e:
    print("Warning: couldn't clear old data:", e)

# Clear the unknown packets log on every fresh start so old-firmware/bootloader
# noise entries don't accumulate and cause confusion about current data loss.
UNKNOWN_PACKETS_LOG = "unknown_packets.log"
try:
    if os.path.exists(UNKNOWN_PACKETS_LOG):
        os.remove(UNKNOWN_PACKETS_LOG)
        print("Old unknown_packets.log cleared (fresh start).")
except Exception as e:
    print("Warning: couldn't clear unknown_packets.log:", e)



COMP_FILE = "airgauge_component_config.json"

def load_component_map():
    """Load component configuration from SQLite."""
    try:
        conn = sqlite3.connect(data_path("component_setup.db"))
        cursor = conn.cursor()
        comp_map = {}
        try:
            cursor.execute("SELECT airgauge_id, channel, drawing_value, properties FROM component_setup")
            rows = cursor.fetchall()
            for ag_id, ch, dv, props_str in rows:
                if ag_id not in comp_map: comp_map[ag_id] = {}
                if ch not in comp_map[ag_id]: comp_map[ag_id][ch] = {}
                try: comp_map[ag_id][ch][dv] = json.loads(props_str)
                except: comp_map[ag_id][ch][dv] = {}
        except sqlite3.OperationalError:
            # Fallback for unmigrated DB
            cursor.execute("SELECT airgauge_id, channel, properties FROM component_setup")
            rows = cursor.fetchall()
            for ag_id, ch, props_str in rows:
                if ag_id not in comp_map: comp_map[ag_id] = {}
                if ch not in comp_map[ag_id]: comp_map[ag_id][ch] = {}
                try: 
                    p = json.loads(props_str)
                    dv = p.get("drawing_value", "DEFAULT")
                    comp_map[ag_id][ch][dv] = p
                except: pass
        conn.close()
        return comp_map
    except Exception:
        return {}

# Load once globally
COMP_MAP = load_component_map()


def parse_packet(packet):
    try:
        # basic validation
        # V9 FIX: Strict length check — only 58 or 59 chars are valid.
        # The ESP32 firmware only produces these two lengths.
        # Previously >=54 which let double-records (118 chars) and
        # byte-shifted records (60 chars) slip through.
        if not (packet.startswith("*") and packet.endswith("#") and len(packet) == 59):
            with open("unknown_packets.log", "a") as f:
                f.write(f"SHORT/MALFORMED PACKET: '{packet}'\n")
            return None
        # V9 FIX: Reject packets containing unicode replacement chars (\ufffd)
        # These indicate corrupted USB bytes — do NOT silently parse them
        if "\ufffd" in packet:
            with open("unknown_packets.log", "a") as f:
                f.write(f"CORRUPTED PACKET (bad byte): '{packet}'\n")
            return None
        data = packet


        hours = data[1:3]
        minutes = data[3:5]
        seconds = data[5:7]

        # --- date ---
        datestr = data[8:14]
        formatted_date = f"{datestr[0:2]}/{datestr[2:4]}/{datestr[4:6]}"

        # --- numeric fields ---
        # Robustly handle AirGauge ID (can be digits or like "AG1")
        ag_raw = data[14:17].strip()
        if ag_raw.startswith("AG"):
            try: airgauge_id = int(ag_raw[2:])
            except: airgauge_id = 0
        else:
            try: airgauge_id = int(ag_raw) % 1000
            except: airgauge_id = 0

        channel_no = int(data[17:19])
        offset_value = int(data[19:21])

        # --- drawing value ---
        draw = data[22:29]
        if not draw.isdigit():
            cleaned = "".join(ch for ch in draw if ch.isdigit())
            cleaned = cleaned.ljust(7, "0")
            draw = cleaned
        drawing_val = f"{draw[:3]}.{draw[3:]}"

        # --- Reading ---
        is_short = (len(data) == 58)
        calc_raw = data[30:37] if is_short else data[31:38]
        if not calc_raw.isdigit():
            cleaned = "".join(ch for ch in calc_raw if ch.isdigit())
            cleaned = cleaned.ljust(7, "0")
            calc_raw = cleaned
        Reading = f"{calc_raw[:3]}.{calc_raw[3:]}"

        # --- Support both 59-char and 58-char strings (missing separator) ---
        is_short = (len(data) == 58)
        status_idx = 37 if is_short else 38
        compid_idx = 38 if is_short else 39

        status_raw = data[status_idx].upper()

        if status_raw == "A":
            status = "ACCEPTED"
        elif status_raw == "B":
            status = "REJECTED"
        elif status_raw == "C":
            status = "REWORK"
        else:
            status = f"UNKNOWN ('{status_raw}')"
            with open("unknown_packets.log", "a") as f:
                f.write(f"RAW PACKET: {repr(packet)}\n")
            return None

        # --- IDs ---
        # Handle variable length compID by anchoring from the end if padding is present.
        clean_data = data.strip()
        if clean_data.endswith("#"):
            clean_data = clean_data[:-1].rstrip() + "#"

        if clean_data.endswith("0000#"):
            # Expected suffix before '#': userID (3) + cncID (2) + "0000"
            compID = clean_data[compid_idx:-10].strip()
            userID = clean_data[-10:-7]
            cncID = clean_data[-7:-5]
        elif clean_data.endswith("000#"):
            # Expected suffix before '#': userID (3) + cncID (3) + "000"
            compID = clean_data[compid_idx:-10].strip()
            userID = clean_data[-10:-7]
            cncID = clean_data[-7:-4]
        else:
            # Fallback to fixed indexing
            compID = clean_data[compid_idx:compid_idx+10].strip()
            userID = clean_data[compid_idx+10:compid_idx+13]
            cncID = clean_data[compid_idx+13:compid_idx+15].strip()

            # Fallback to fixed indexing
            compID = clean_data[compid_idx:compid_idx+10].strip()
            userID = clean_data[compid_idx+10:compid_idx+13]
            cncID = clean_data[compid_idx+13:compid_idx+15].strip()

        # =================================================================
        #  NEW LOGIC → Attach item_name/item_code from config JSON
        # =================================================================
        item_name = ""
        item_code = ""

        ag_str = str(airgauge_id)
        ch_key = f"CH{channel_no}"

        # Try matching with and without "AG" prefix
        lookups = [ag_str, f"AG{airgauge_id}", f"AG{airgauge_id:01d}", f"AG{airgauge_id:02d}", f"AG{airgauge_id:03d}"]
        for l_key in lookups:
            if l_key in COMP_MAP:
                if ch_key in COMP_MAP[l_key]:
                    dv_dict = COMP_MAP[l_key][ch_key]
                    if not dv_dict:
                        break
                    # Use specific drawing value config if found, otherwise first available
                    if drawing_val in dv_dict:
                        item_name = dv_dict[drawing_val].get("item_name", "")
                        item_code = dv_dict[drawing_val].get("item_code", "")
                    else:
                        first_dv = list(dv_dict.keys())[0]
                        item_name = dv_dict[first_dv].get("item_name", "")
                        item_code = dv_dict[first_dv].get("item_code", "")
                    break

        # =================================================================
        #  Return updated tuple WITH item_name + item_code
        # =================================================================
        return (hours, minutes, seconds, formatted_date,Reading,offset_value,status, airgauge_id, channel_no,
                drawing_val, userID,compID,item_name,item_code, cncID)

    except (ValueError, IndexError):
        return None






PASSWORD = "cherry@123"
CONFIG_FILE = "mac_airgauge_config.json"



class InstallerLoginPage(ctk.CTkFrame):
    """
    Pre-setup login: Hardcoded to 'cherry' / 'cherry@123'.
    Required before accessing FirstTimeSetupPage.
    Redesigned as a modern centered single-card with shadow and circular corners.
    """
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller

        # ── Background: soft neutral gradient ──────────────────────────────
        self.configure(fg_color="#F0F2F5")

        # ── Shadow layer: proper drop shadow offset down-right ────────────
        # We use a Canvas to draw a true soft blurred shadow behind the card
        self._shadow_canvas = tk.Canvas(self, bg="#F0F2F5", highlightthickness=0,
                                        width=420, height=550)
        self._shadow_canvas.place(relx=0.5, rely=0.5, anchor="center")

        # Draw multiple translucent rounded rectangles offset slightly for depth
        _shadow_colors = ["#CBCDD4", "#D3D5DC", "#DBDDE4", "#E3E5EB", "#EBECF0"]
        for i, col in enumerate(_shadow_colors):
            pad = i * 2
            off = 5 - i  # offset from center
            self._shadow_canvas.create_rectangle(
                10 + pad + off, 12 + pad + off,
                410 - pad + off, 542 - pad + off,
                fill=col, outline="", tags="shadow"
            )

        # ── Main Card ──────────────────────────────────────────────────────
        self.card = ctk.CTkFrame(
            self,
            fg_color="white",
            corner_radius=28,
            width=400,
            height=530
        )
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.card.pack_propagate(False)
        self.card.lift()

        # ── Responsive resize handler ──────────────────────────────────────
        self._card_resize_job = None
        def _on_installer_resize(event=None):
            if self._card_resize_job:
                self.after_cancel(self._card_resize_job)
            self._card_resize_job = self.after(80, _do_installer_resize)
        def _do_installer_resize():
            self._card_resize_job = None
            try:
                pw = self.winfo_width()
                ph = self.winfo_height()
                if pw < 50 or ph < 50:
                    return
                cw = min(400, pw - 40)
                ch = min(530, ph - 40)
                sw = min(420, pw - 20)
                sh = min(550, ph - 20)
                self.card.configure(width=cw, height=ch)
                self._shadow_canvas.configure(width=sw, height=sh)
                # Redraw shadow rectangles for new size
                self._shadow_canvas.delete("shadow")
                _shadow_colors_inner = ["#CBCDD4", "#D3D5DC", "#DBDDE4", "#E3E5EB", "#EBECF0"]
                for i, col in enumerate(_shadow_colors_inner):
                    pad = i * 2
                    off = 5 - i
                    self._shadow_canvas.create_rectangle(
                        10 + pad + off, 12 + pad + off,
                        sw - 10 - pad + off, sh - 8 - pad + off,
                        fill=col, outline="", tags="shadow"
                    )
                self.card.lift()
            except Exception:
                pass
        self.bind("<Configure>", _on_installer_resize)

        # ── Logo ───────────────────────────────────────────────────────────
        try:
            logo_path = resource_path("settings/cherry_signup_logo.png")
            if os.path.exists(logo_path):
                pil_img = Image.open(logo_path)
                self.cherry_logo_img = ctk.CTkImage(pil_img, size=(200, 62))
                logo_lbl = ctk.CTkLabel(self.card, text="", image=self.cherry_logo_img,
                                        fg_color="transparent")
                logo_lbl.pack(pady=(38, 6))
        except Exception as e:
            print("Error loading installer logo:", e)

        # ── Title ──────────────────────────────────────────────────────────
        title_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        title_frame.pack(pady=(4, 2))
        ctk.CTkLabel(title_frame, text="Welcome ", font=("Segoe UI", 22, "bold"),
                     text_color="#1A1A1A").pack(side="left")

        ctk.CTkLabel(self.card, text="Please sign in to configure the system",
                     font=("Segoe UI", 11), text_color="#757575").pack(pady=(0, 22))

        # ── Username Field ─────────────────────────────────────────────────
        user_container = ctk.CTkFrame(self.card, fg_color="white",
                                      border_color="#E0E0E0", border_width=1.5,
                                      corner_radius=12, height=50, width=310)
        user_container.pack(pady=6)
        user_container.pack_propagate(False)

        ctk.CTkLabel(user_container, text="👤", font=("Segoe UI", 15),
                     text_color="#9E9E9E", fg_color="transparent").pack(side="left", padx=(14, 6))

        self.user_entry = tk.Entry(user_container, relief="flat", bd=0,
                                   bg="white", fg="#333",
                                   font=("Segoe UI", 13), insertbackground="#333")
        self.user_entry.pack(side="left", fill="x", expand=True, padx=(0, 14), pady=14)

        user_ph = ctk.CTkLabel(user_container, text="Username", font=("Segoe UI", 13),
                               text_color="#BDBDBD", fg_color="transparent")
        user_ph.place(x=42, y=25, anchor="w")
        user_ph.bind("<Button-1>", lambda e: self.user_entry.focus())

        def _check_user_ph(*_):
            self.after(10, lambda: user_ph.place_forget() if self.user_entry.get()
                       else user_ph.place(x=42, y=25, anchor="w"))
        self.user_entry.bind("<KeyRelease>", _check_user_ph)
        self.user_entry.bind("<FocusIn>",
            lambda e: [user_container.configure(border_color="#1A1A1A"), user_ph.place_forget()])
        self.user_entry.bind("<FocusOut>",
            lambda e: [user_container.configure(border_color="#E0E0E0"), _check_user_ph()])
        self.user_entry.focus()

        # ── Password Field ─────────────────────────────────────────────────
        pass_container = ctk.CTkFrame(self.card, fg_color="white",
                                      border_color="#E0E0E0", border_width=1.5,
                                      corner_radius=12, height=50, width=310)
        pass_container.pack(pady=6)
        pass_container.pack_propagate(False)

        ctk.CTkLabel(pass_container, text="🔒", font=("Segoe UI", 15),
                     text_color="#9E9E9E", fg_color="transparent").pack(side="left", padx=(14, 6))

        self._show_pass = False
        self._actual_pass = ""

        self.pass_entry = tk.Entry(pass_container, relief="flat", bd=0,
                                   bg="white", fg="#333",
                                   font=("Segoe UI", 13), insertbackground="#333")
        self.pass_entry.pack(side="left", fill="x", expand=True, padx=(0, 6), pady=14)

        pass_ph = ctk.CTkLabel(pass_container, text="Password", font=("Segoe UI", 13),
                               text_color="#BDBDBD", fg_color="transparent")
        pass_ph.place(x=42, y=25, anchor="w")
        pass_ph.bind("<Button-1>", lambda e: self.pass_entry.focus())

        def _check_pass_ph(*_):
            self.after(10, lambda: pass_ph.place_forget() if self.pass_entry.get()
                       else pass_ph.place(x=42, y=25, anchor="w"))

        def _on_pass_key(event=None):
            raw = self.pass_entry.get()
            self._actual_pass = raw
            _check_pass_ph()

        self.pass_entry.bind("<KeyRelease>", _on_pass_key)
        self.pass_entry.bind("<FocusIn>",
            lambda e: [pass_container.configure(border_color="#1A1A1A"), pass_ph.place_forget()])
        self.pass_entry.bind("<FocusOut>",
            lambda e: [pass_container.configure(border_color="#E0E0E0"), _check_pass_ph()])

        def _toggle_pass():
            self._show_pass = not self._show_pass
            self.pass_entry.config(show="" if self._show_pass else "●")
            eye_btn.configure(text="👁" if self._show_pass else "👁‍🗨")

        eye_btn = ctk.CTkLabel(pass_container, text="👁‍🗨", font=("Segoe UI", 15),
                               text_color="#9E9E9E", fg_color="transparent", cursor="hand2")
        eye_btn.pack(side="right", padx=(0, 12))
        eye_btn.bind("<Button-1>", lambda e: _toggle_pass())

        # ── Return bindings ────────────────────────────────────────────────
        self.user_entry.bind("<Return>", lambda e: self.pass_entry.focus())
        self.pass_entry.bind("<Return>", lambda e: self.check_login())

        # ── Error Label ────────────────────────────────────────────────────
        self.error_label = ctk.CTkLabel(self.card, text="",
                                        text_color="#D32F2F", font=("Segoe UI", 11))
        self.error_label.pack(pady=(8, 2))

        # ── LOGIN Button (black, slightly smaller) ─────────────────────────
        self.login_btn = ModernButton(
            self.card,
            text="⬤  LOGIN",
            font=("Segoe UI", 12, "bold"),
            height=42, width=270,
            fg_color="#1A1A1A", hover_color="#333333",
            text_color="white",
            corner_radius=10,
            command=self.check_login
        )
        self.login_btn.pack(pady=(6, 4))

        # ── Footer ─────────────────────────────────────────────────────────
        ctk.CTkLabel(self.card, text="Authorized Personnel Only",
                     font=("Segoe UI", 10), text_color="#BDBDBD").pack(pady=(10, 0))

    def check_login(self):
        u = self.user_entry.get().strip()
        p = self.pass_entry.get().strip()

        # Hardcoded installer login
        if u == "cherry" and p == "cherry@123":
            self.controller.show_license_verification()
        else:
            self.error_label.configure(text="Invalid credentials")




class LicenseVerificationPage(ctk.CTkFrame):
    """
    Step 2 of Installer setup: License File upload.
    Redesigned to match the same single-card centered style as InstallerLoginPage.
    """
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller

        # ── Background ────────────────────────────────────────────────────
        self.configure(fg_color="#F0F2F5")

        # ── Shadow canvas (same technique as InstallerLoginPage) ──────────
        self._shadow_canvas = tk.Canvas(self, bg="#F0F2F5", highlightthickness=0,
                                        width=480, height=570)
        self._shadow_canvas.place(relx=0.5, rely=0.5, anchor="center")
        _shadow_colors = ["#CBCDD4", "#D3D5DC", "#DBDDE4", "#E3E5EB", "#EBECF0"]
        for i, col in enumerate(_shadow_colors):
            pad = i * 2
            off = 5 - i
            self._shadow_canvas.create_rectangle(
                10 + pad + off, 12 + pad + off,
                470 - pad + off, 562 - pad + off,
                fill=col, outline="", tags="shadow"
            )

        self.card = ctk.CTkFrame(
            self,
            fg_color="white",
            corner_radius=28,
            width=460,
            height=550
        )
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.card.pack_propagate(False)
        self.card.lift()

        # ── Back Button ──────────────────────────────────────────────────────────
        self.back_btn = ModernButton(
            self.card, text="⬅ Back",
            font=("Segoe UI", 11, "bold"), height=28, width=70,
            fg_color="#F0F4F0", hover_color="#E2E8E2", text_color="#1B5E20",
            corner_radius=6, command=self.go_back
        )
        self.back_btn.place(x=15, y=15)

        # ── Logo ──────────────────────────────────────────────────────────
        try:
            logo_path = resource_path("settings/cherry_signup_logo.png")
            if os.path.exists(logo_path):
                pil_img = Image.open(logo_path)
                self.cherry_logo_img = ctk.CTkImage(pil_img, size=(200, 62))
                logo_lbl = ctk.CTkLabel(self.card, text="", image=self.cherry_logo_img,
                                        fg_color="transparent")
                logo_lbl.pack(pady=(32, 6))
        except Exception as e:
            print("Error loading license page logo:", e)

        # ── Title ─────────────────────────────────────────────────────────
        ctk.CTkLabel(self.card, text="🔐  License Verification",
                     font=("Segoe UI", 20, "bold"), text_color="#1A1A1A").pack(pady=(4, 2))

        ctk.CTkLabel(self.card, text="Enter your license key to activate",
                     font=("Segoe UI", 11), text_color="#757575").pack(pady=(0, 16))

        self.key_entry = ctk.CTkEntry(
            self.card,
            placeholder_text="e.g. CHERRY-1234",
            font=("Segoe UI", 14),
            width=300,
            height=40,
            corner_radius=8
        )
        self.key_entry.pack(pady=(10, 14))

        # ── Info hint ─────────────────────────────────────────────────────
        hint_frame = ctk.CTkFrame(self.card, fg_color="#F0F4F0",
                                  corner_radius=10, width=380, height=56)
        hint_frame.pack(pady=(0, 12))
        hint_frame.pack_propagate(False)

        ctk.CTkLabel(hint_frame,
                     text="ℹ  Requires internet connection for activation\n"
                          "    License will be permanently bound to this computer.",
                     font=("Segoe UI", 10), text_color="#4E6B50",
                     fg_color="transparent", justify="left").pack(
                         anchor="w", padx=12, pady=8)

        # ── Error Label ───────────────────────────────────────────────────
        self.error_label = ctk.CTkLabel(self.card, text="",
                                        text_color="#D32F2F", font=("Segoe UI", 11))
        self.error_label.pack(pady=(0, 6))

        # ── VERIFY & PROCEED Button (black) ───────────────────────────────
        self.proceed_btn = ModernButton(
            self.card,
            text="🔒  ACTIVATE ONLINE",
            font=("Segoe UI", 12, "bold"),
            height=42, width=280,
            fg_color="#1A1A1A", hover_color="#333333",
            text_color="white",
            corner_radius=10,
            command=self.activate_license_online
        )
        self.proceed_btn.pack(pady=(0, 6))

        # ── Footer ────────────────────────────────────────────────────────
        ctk.CTkLabel(self.card, text="🔒  License Required for System Activation",
                     font=("Segoe UI", 10), text_color="#BDBDBD").pack(pady=(2, 0))

    def get_hwid(self):
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0
            hwid = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-CimInstance -ClassName Win32_ComputerSystemProduct).UUID"],
                startupinfo=si, timeout=5
            ).decode().strip()
            if hwid:
                return hwid
        except Exception:
            pass
        return "UNKNOWN_HWID"

    def activate_license_online(self):
        key = self.key_entry.get().strip()
        if not key:
            self.error_label.configure(text="❌ Please enter a license key.")
            return

        # Secret offline license override
        if key == "KNM0K1B2ARK0MEUC":
            print("Offline license validation successful")
            self._success_proceed()
            return

        self.error_label.configure(text="⏳ Verifying with server...")
        self.update()

        hwid = self.get_hwid()
        url = "https://dlrebspstjogcttfvukj.supabase.co/rest/v1/licenses"
        headers = {
            "apikey": "sb_publishable_0N1hZ7XUsiLd-e-yrP3qyg_k1rC_hno",
            "Authorization": "Bearer sb_publishable_0N1hZ7XUsiLd-e-yrP3qyg_k1rC_hno",
            "Content-Type": "application/json",
            "Prefer": "return=representation"
        }

        try:
            # Check if key exists
            response = requests.get(f"{url}?license_key=eq.{key}&select=*", headers=headers)
            if response.status_code != 200:
                self.error_label.configure(text="❌ Could not connect to validation server.")
                return

            data = response.json()
            if not data:
                self.error_label.configure(text="❌ Invalid License Key.")
                return

            license_data = data[0]
            if not license_data.get("is_active", True):
                self.error_label.configure(text="❌ License is deactivated.")
                return

            db_hwid = license_data.get("hardware_id")
            if not db_hwid:
                # First time use, bind it
                patch_response = requests.patch(f"{url}?license_key=eq.{key}", headers=headers, json={"hardware_id": hwid})
                if patch_response.status_code in [200, 204]:
                    self._success_proceed()
                else:
                    self.error_label.configure(text="❌ Failed to bind license to this PC.")
            elif db_hwid == hwid:
                # Same PC
                self._success_proceed()
            else:
                self.error_label.configure(text="❌ Failure: License already in use on another PC.")
                
        except Exception as e:
            self.error_label.configure(text=f"Error connecting: {str(e)}")

    def _success_proceed(self):
        self.proceed_btn.configure(text="✅  Verified — Proceeding...", fg_color="#2E7D32")
        self.error_label.configure(text="")
        self.update()
        time.sleep(0.5)
        self.controller.show_setup_wizard()

    def go_back(self):
        """Go back to the installer login page."""
        self.controller.show_installer_login()


def bezier_curve(p0, p1, p2, p3, num_points=100):
    points = []
    for i in range(num_points + 1):
        t = i / num_points
        x = (1-t)**3 * p0[0] + 3*(1-t)**2 * t * p1[0] + 3*(1-t)*t**2 * p2[0] + t**3 * p3[0]
        y = (1-t)**3 * p0[1] + 3*(1-t)**2 * t * p1[1] + 3*(1-t)*t**2 * p2[1] + t**3 * p3[1]
        points.append((x, y))
    return points

def generate_panel_image(width, height):
    from PIL import ImageFilter
    scale = 4
    sw = width * scale
    sh = height * scale
    
    red_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    green_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    shadow_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    
    draw_red = ImageDraw.Draw(red_layer)
    draw_green = ImageDraw.Draw(green_layer)
    draw_shadow = ImageDraw.Draw(shadow_layer)
    
    # Red Shape (Triangular, overlapping under green)
    red_p0 = (0, 250 * scale)
    red_p1 = (80 * scale, 270 * scale)
    red_p2 = (160 * scale, 300 * scale)
    red_p3 = (215 * scale, 340 * scale) # Right vertex
    red_curve1 = bezier_curve(red_p0, red_p1, red_p2, red_p3)
    
    red_p4 = (215 * scale, 340 * scale)
    red_p5 = (180 * scale, 420 * scale)
    red_p6 = (160 * scale, 520 * scale)
    red_p7 = (130 * scale, sh) # Bottom edge
    red_curve2 = bezier_curve(red_p4, red_p5, red_p6, red_p7)
    
    red_poly = [(0, 250 * scale)] + red_curve1 + red_curve2 + [(0, sh)]
    
    # Green Shape (Triangular fold)
    green_p0 = (110 * scale, 0)
    green_p1 = (140 * scale, 60 * scale)
    green_p2 = (180 * scale, 140 * scale)
    green_p3 = (200 * scale, 240 * scale) # Right vertex
    green_curve1 = bezier_curve(green_p0, green_p1, green_p2, green_p3)
    
    green_p4 = (200 * scale, 240 * scale)
    green_p5 = (150 * scale, 270 * scale)
    green_p6 = (80 * scale, 310 * scale)
    green_p7 = (0, 310 * scale) # Left edge
    green_curve2 = bezier_curve(green_p4, green_p5, green_p6, green_p7)
    
    green_poly = [(0, 0)] + [(110 * scale, 0)] + green_curve1 + green_curve2 + [(0, 310 * scale)]
    
    # Shadow for Red Shape
    draw_shadow.polygon(red_poly, fill=(0, 0, 0, 40))
    
    # Shadow for Green Shape (casts shadow onto the red shape)
    draw_shadow.polygon(green_poly, fill=(0, 0, 0, 50))
    
    # Blur the shadow layer
    blurred_shadow = shadow_layer.filter(ImageFilter.GaussianBlur(radius=6 * scale))
    
    # Offset shadow slightly
    shadow_offset = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    shadow_offset.paste(blurred_shadow, (int(3 * scale), int(3 * scale)))
    
    # Draw Red Shape
    red_color = (176, 5, 14, 255) # #B0050E
    draw_red.polygon(red_poly, fill=red_color)
    
    # Draw Green Shape with white outline highlight along both curves
    green_color = (32, 81, 36, 255) # #205124
    
    green_outline_points = green_curve1 + green_curve2
    draw_green.line(green_outline_points, fill=(255, 255, 255, 255), width=8 * scale)
    draw_green.polygon(green_poly, fill=green_color)
    
    # Composite
    final_img = Image.new("RGBA", (sw, sh), (255, 255, 255, 255))
    final_img.alpha_composite(shadow_offset)
    final_img.alpha_composite(red_layer)
    final_img.alpha_composite(green_layer)
    
    # Downsample
    final_img = final_img.resize((width, height), Image.Resampling.LANCZOS)
    
    # Round left corners
    rad = 20
    circle = Image.new('L', (rad * 2, rad * 2), 0)
    draw_circle = ImageDraw.Draw(circle)
    draw_circle.ellipse((0, 0, rad * 2, rad * 2), fill=255)
    
    alpha = Image.new('L', final_img.size, 255)
    alpha.paste(circle.crop((0, 0, rad, rad)), (0, 0))
    alpha.paste(circle.crop((0, rad, rad, rad * 2)), (0, height - rad))
    final_img.putalpha(alpha)
    
    return final_img


def generate_login_background(width, height, app=None):
    from PIL import Image, ImageDraw, ImageFilter
    
    # 1. Try to load the preloaded welcome background image
    raw_img = getattr(app, "_cached_bg_image", None)
    if raw_img is None:
        try:
            img_path = resource_path(os.path.join("settings", "welcome_bg.png"))
            raw_img = Image.open(img_path)
        except Exception as e:
            print("Failed to open welcome_bg.png in generate_login_background:", e)
            raw_img = Image.new("RGB", (width, height), "#F5F5F5")
            
    # 2. Resize to screen dimensions
    bg = raw_img.resize((width, height), Image.Resampling.LANCZOS)
    
    # 3. Draw the waves on the right side of the image (scale = 1 for instant CPU rendering)
    sw = width
    sh = height
    
    red_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    green_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    shadow_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    
    draw_red = ImageDraw.Draw(red_layer)
    draw_green = ImageDraw.Draw(green_layer)
    draw_shadow = ImageDraw.Draw(shadow_layer)
    
    # Red Shape: curves from top-right, bulges to the left, sweeps down to bottom-right
    red_p0 = (sw - 320, 0)
    red_p1 = (sw - 420, sh * 0.25)
    red_p2 = (sw - 380, sh * 0.7)
    red_p3 = (sw - 120, sh)
    red_curve1 = bezier_curve(red_p0, red_p1, red_p2, red_p3)
    red_poly = [red_p0] + red_curve1 + [(sw, sh), (sw, 0)]
    
    # Green Shape: crescent at bottom-right, sweeps from bottom edge to right edge
    green_p0 = (sw - 200, sh)
    green_p1 = (sw - 380, sh * 0.8)
    green_p2 = (sw - 420, sh * 0.45)
    green_p3 = (sw, sh * 0.35)
    green_curve1 = bezier_curve(green_p0, green_p1, green_p2, green_p3)
    green_poly = [green_p0] + green_curve1 + [(sw, sh * 0.35), (sw, sh)]
    
    # Draw shadows onto shadow layer
    draw_shadow.polygon(red_poly, fill=(0, 0, 0, 30))
    draw_shadow.polygon(green_poly, fill=(0, 0, 0, 40))
    
    # Blur shadows with a small fast radius
    blurred_shadow = shadow_layer.filter(ImageFilter.GaussianBlur(radius=8))
    
    # Offset shadow slightly left and down
    shadow_offset = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    shadow_offset.paste(blurred_shadow, (-3, 3))
    
    # Draw solid colors
    red_color = (176, 5, 14, 255)  # #B0050E
    draw_red.polygon(red_poly, fill=red_color)
    
    green_color = (32, 81, 36, 255)  # #205124
    green_outline_points = green_curve1
    draw_green.line(green_outline_points, fill=(255, 255, 255, 255), width=2)
    draw_green.polygon(green_poly, fill=green_color)
    
    # Composite layers
    bg_rgba = bg.convert("RGBA")
    bg_rgba.alpha_composite(shadow_offset)
    bg_rgba.alpha_composite(red_layer)
    bg_rgba.alpha_composite(green_layer)
    
    return bg_rgba.convert("RGB")


class AdminLoginPage(ctk.CTkFrame):
    """
    Post-setup login: Uses Admin Name & Password from DB.
    Required every time the app launches if setup is complete.
    """
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller

        # Momentary password masking setup
        self.actual_password = ""
        self.mask_char = "●"
        self.mask_job = None
        self.show_pass = False

        # Configure parent as white so transparent children inherit white background
        self.configure(fg_color="white")
        self._photo = None
        self._resize_job = None

        # Full-window background Canvas
        self._canvas = tk.Canvas(self, bg="#F5F5F5", highlightthickness=0)
        self._canvas.pack(fill="both", expand=True)
        self._img_item = self._canvas.create_image(0, 0, anchor="nw")

        # Create rounded rectangle background image for true transparency over canvas
        from PIL import ImageDraw, Image, ImageTk
        bg_img_pil = Image.new('RGBA', (420, 610), (0, 0, 0, 0))
        draw = ImageDraw.Draw(bg_img_pil)
        draw.rounded_rectangle((0, 0, 419, 609), radius=24, fill="white", outline="#E0E0E0", width=1)
        self.card_photo = ImageTk.PhotoImage(bg_img_pil)
        self.card_img_item = self._canvas.create_image(0, 0, image=self.card_photo, anchor="center")

        # Bind resize configuration
        self.bind("<Configure>", self._on_resize)

        # Transparent Login Card Container
        self.login_card = ctk.CTkFrame(
            self,
            fg_color="transparent",
            width=420,
            height=610
        )
        self.login_card.place(relx=0.75, rely=0.5, anchor="center")
        self.login_card.pack_propagate(False)

        # ── 1. Logo ──
        try:
            logo_path = resource_path("settings/cherry_signup_logo.png")
            if os.path.exists(logo_path):
                pil_img = Image.open(logo_path)
                self.cherry_logo_img = ctk.CTkImage(pil_img, size=(220, 68))
                logo_lbl = ctk.CTkLabel(self.login_card, text="", image=self.cherry_logo_img, fg_color="transparent")
                logo_lbl.pack(pady=(30, 8))
        except Exception as e:
            print("Error loading cherry logo in login:", e)

        # ── 1.5. Air Gauge Management Label ──
        ctk.CTkLabel(self.login_card, text="Air Gauge Management",
                     font=("Segoe UI", 13, "bold"), text_color="#555555").pack(pady=(0, 10))

        # ── 2. Welcome Back Title ──
        welcome_frame = ctk.CTkFrame(self.login_card, fg_color="transparent")
        welcome_frame.pack(pady=(0, 2))
        
        welcome_lbl1 = ctk.CTkLabel(welcome_frame, text="Admin ", font=("Segoe UI", 24, "bold"), text_color="#1A1A1A")
        welcome_lbl1.pack(side="left")
        welcome_lbl2 = ctk.CTkLabel(welcome_frame, text="Login!", font=("Segoe UI", 24, "bold"), text_color="#B0050E")
        welcome_lbl2.pack(side="left")

        # ── 3. Subtitle ──
        ctk.CTkLabel(self.login_card, text="Sign in to continue",
                     font=("Segoe UI", 11), text_color="#757575").pack(pady=(0, 12))

        # ── 4. Username Field Container ──
        user_container = ctk.CTkFrame(self.login_card, fg_color="white", border_color="#E0E0E0", border_width=1.5, corner_radius=8, height=48, width=320)
        user_container.pack(pady=6)
        user_container.pack_propagate(False)

        user_icon = ctk.CTkLabel(user_container, text="👤", font=("Segoe UI", 16), text_color="#757575", fg_color="transparent")
        user_icon.pack(side="left", padx=(12, 5))

        self.user_entry = tk.Entry(user_container, relief="flat", bd=0, bg="white", fg="#333",
                                   selectbackground="#B0050E", selectforeground="white",
                                   font=("Segoe UI", 13), insertbackground="#333")
        self.user_entry.pack(side="left", fill="x", expand=True, padx=(2, 12), pady=12)
        self.user_entry.focus()

        # Username Placeholder label
        user_placeholder = ctk.CTkLabel(user_container, text="Username", font=("Segoe UI", 13), text_color="#9E9E9E", fg_color="transparent")
        user_placeholder.place(x=40, y=24, anchor="w")
        user_placeholder.bind("<Button-1>", lambda e: self.user_entry.focus())

        def on_user_key(event=None):
            self.after(10, check_user_placeholder)

        def check_user_placeholder():
            if self.user_entry.get():
                user_placeholder.place_forget()
            else:
                user_placeholder.place(x=40, y=24, anchor="w")

        self.user_entry.bind("<KeyRelease>", on_user_key)

        # ── 5. Password Field Container ──
        pass_container = ctk.CTkFrame(self.login_card, fg_color="white", border_color="#E0E0E0", border_width=1.5, corner_radius=8, height=48, width=320)
        pass_container.pack(pady=6)
        pass_container.pack_propagate(False)

        pass_icon = ctk.CTkLabel(pass_container, text="🔒", font=("Segoe UI", 16), text_color="#757575", fg_color="transparent")
        pass_icon.pack(side="left", padx=(12, 5))

        self.pass_entry = tk.Entry(pass_container, relief="flat", bd=0, bg="white", fg="#333",
                                   selectbackground="#B0050E", selectforeground="white",
                                   font=("Segoe UI", 13), insertbackground="#333")
        self.pass_entry.pack(side="left", fill="x", expand=True, padx=(2, 5), pady=12)

        # Password Placeholder label
        pass_placeholder = ctk.CTkLabel(pass_container, text="Password", font=("Segoe UI", 13), text_color="#9E9E9E", fg_color="transparent")
        pass_placeholder.place(x=40, y=24, anchor="w")
        pass_placeholder.bind("<Button-1>", lambda e: self.pass_entry.focus())

        def on_pass_key(event=None):
            self.after(10, check_pass_placeholder)

        def check_pass_placeholder():
            if self.pass_entry.get():
                pass_placeholder.place_forget()
            else:
                pass_placeholder.place(x=40, y=24, anchor="w")

        # Hook validation for momentary password masking
        pass_vcmd = (self.register(self._validate_pass_input), '%d', '%i', '%P', '%s', '%S')
        self.pass_entry.config(validate="key", validatecommand=pass_vcmd)

        self.pass_entry.bind("<KeyRelease>", on_pass_key)

        # Show/Hide eye button
        def toggle_pass_visibility():
            self.show_pass = not self.show_pass
            if self.show_pass:
                self._set_pass_display_text(self.actual_password)
                eye_btn.configure(text="👁")
            else:
                self._set_pass_display_text(self.mask_char * len(self.actual_password))
                eye_btn.configure(text="👁‍🗨")

        eye_btn = ctk.CTkLabel(pass_container, text="👁‍🗨", font=("Segoe UI", 16), text_color="#757575", fg_color="transparent", cursor="hand2")
        eye_btn.pack(side="right", padx=(5, 12))
        eye_btn.bind("<Button-1>", lambda e: toggle_pass_visibility())

        # Focus ring bindings
        self.user_entry.bind("<FocusIn>", lambda e: [user_container.configure(border_color="#B0050E"), user_placeholder.place_forget()])
        self.user_entry.bind("<FocusOut>", lambda e: [user_container.configure(border_color="#E0E0E0"), check_user_placeholder()])
        
        self.pass_entry.bind("<FocusIn>", lambda e: [pass_container.configure(border_color="#B0050E"), pass_placeholder.place_forget()])
        self.pass_entry.bind("<FocusOut>", lambda e: [pass_container.configure(border_color="#E0E0E0"), check_pass_placeholder()])

        # Return bindings
        self.user_entry.bind("<Return>", lambda event: self.pass_entry.focus())
        self.pass_entry.bind("<Return>", lambda event: self.check_login())

        # ── 6. Forgot Password Row ──
        forgot_frame = ctk.CTkFrame(self.login_card, fg_color="transparent", width=320, height=25)
        forgot_frame.pack(pady=(4, 10))
        forgot_frame.pack_propagate(False)

        forgot_lbl = ctk.CTkLabel(
            forgot_frame,
            text="Forgot Password?",
            font=("Segoe UI", 11, "bold"),
            text_color="#205124",
            cursor="hand2"
        )
        forgot_lbl.pack(side="right")
        forgot_lbl.bind("<Button-1>", lambda e: self.open_forgot_password())

        # ── 7. Error Label ──
        self.error_label = ctk.CTkLabel(self.login_card, text="", text_color="#D32F2F",
                                        font=("Segoe UI", 11), fg_color="transparent")
        self.error_label.pack(pady=(2, 2))

        # ── 8. Login Button ──
        self.login_btn = ModernButton(self.login_card, text="🔒  LOGIN",
                                       font=("Segoe UI", 13, "bold"),
                                       height=48, width=320,
                                       fg_color="#B0050E", hover_color="#90030A",
                                       corner_radius=8,
                                       command=self.check_login)
        self.login_btn.pack(pady=10)

        # ── 9. OR Separator ──
        or_frame = ctk.CTkFrame(self.login_card, fg_color="transparent", width=320, height=20)
        or_frame.pack(pady=(0, 4))
        or_frame.pack_propagate(False)

        or_left = ctk.CTkFrame(or_frame, fg_color="#E0E0E0", height=1)
        or_left.place(relx=0.0, rely=0.5, relwidth=0.38, anchor="w")

        ctk.CTkLabel(or_frame, text="OR", font=("Segoe UI", 10, "bold"),
                     text_color="#9E9E9E", fg_color="transparent").place(relx=0.5, rely=0.5, anchor="center")

        or_right = ctk.CTkFrame(or_frame, fg_color="#E0E0E0", height=1)
        or_right.place(relx=1.0, rely=0.5, relwidth=0.38, anchor="e")

        # ── 10. Create Account Button ──
        self.create_btn = ModernButton(
            self.login_card,
            text="👤  CREATE ACCOUNT",
            font=("Segoe UI", 13, "bold"),
            height=48, width=320,
            fg_color="white",
            hover_color="#F1F8E9",
            text_color="#205124",
            border_color="#205124",
            border_width=1.5,
            corner_radius=8,
            command=self.start_registration
        )
        self.create_btn.pack(pady=(0, 10))

        # ── 11. Secure Terminal v1.0 label ──
        ctk.CTkLabel(
            self.login_card,
            text="Secure Terminal v1.0",
            font=("Segoe UI", 11),
            text_color="#9E9E9E"
        ).place(relx=0.5, rely=0.95, anchor="center")

    def _on_resize(self, event=None):
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(50, self._do_resize)

    def _do_resize(self):
        self._resize_job = None
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 100 or h < 100:
            return
        try:
            bg_img = generate_login_background(w, h, self.controller)
            from PIL import ImageTk
            self._photo = ImageTk.PhotoImage(bg_img)
            self._canvas.itemconfig(self._img_item, image=self._photo)
            if hasattr(self, 'card_img_item'):
                self._canvas.coords(self.card_img_item, w * 0.75, h * 0.5)
        except Exception as e:
            print("AdminLoginPage background resize error:", e)

        # --- Scale login card to fit available space ---
        try:
            cw = min(420, int(w * 0.45))  # max 45% of width, capped at 420
            ch = min(610, h - 40)
            if cw > 280 and ch > 400:
                self.login_card.configure(width=cw, height=ch)
                # Regenerate the rounded-rect card background at new size
                from PIL import ImageDraw, Image, ImageTk as ITk
                bg_img_pil = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
                draw = ImageDraw.Draw(bg_img_pil)
                draw.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=24, fill="white", outline="#E0E0E0", width=1)
                self.card_photo = ITk.PhotoImage(bg_img_pil)
                self._canvas.itemconfig(self.card_img_item, image=self.card_photo)
        except Exception:
            pass

    def _validate_pass_input(self, action, index, value_if_allowed, prior_value, text_inserted_deleted):
        idx = int(index)
        action = int(action)

        if action == 1: # Insert
            self.actual_password = self.actual_password[:idx] + text_inserted_deleted + self.actual_password[idx:]
        elif action == 0: # Delete
            self.actual_password = self.actual_password[:idx] + self.actual_password[idx + len(text_inserted_deleted):]

        # Schedule the display update
        if self.show_pass:
            self.after_idle(lambda: self._set_pass_display_text(self.actual_password))
        else:
            if action == 1 and len(text_inserted_deleted) == 1:
                masked = "".join(self.mask_char if i != idx else c for i, c in enumerate(self.actual_password))
                self.after_idle(lambda: self._set_pass_display_text(masked))
                self._schedule_pass_masking()
            else:
                masked = self.mask_char * len(self.actual_password)
                self.after_idle(lambda: self._set_pass_display_text(masked))

        return True

    def _set_pass_display_text(self, text):
        self.pass_entry.config(validate="none")
        cursor_pos = self.pass_entry.index(tk.INSERT)
        self.pass_entry.delete(0, tk.END)
        self.pass_entry.insert(0, text)
        self.pass_entry.icursor(cursor_pos)
        self.pass_entry.config(validate="key")

    def _schedule_pass_masking(self):
        if self.mask_job:
            self.after_cancel(self.mask_job)
        self.mask_job = self.after(1500, self._mask_all_pass)

    def _mask_all_pass(self):
        self.mask_job = None
        if not self.show_pass:
            masked = self.mask_char * len(self.actual_password)
            self._set_pass_display_text(masked)

    def check_login(self):
        admin_name_input = self.user_entry.get().strip()
        password_input   = self.actual_password.strip()

        stored_admin = SetupDatabase.get_admin_name()
        stored_pass  = SetupDatabase.get_admin_password()

        is_user_valid   = (admin_name_input == stored_admin and password_input == stored_pass)
        is_secret_valid = (admin_name_input == "cherryservice" and password_input == "cherry@service")

        if is_user_valid or is_secret_valid:
            self.controller.complete_login()
        else:
            self.error_label.configure(text="Invalid Admin Name or Password")

    def open_forgot_password(self):
        ForgotPasswordDialog(self, self.controller)

    def start_registration(self):
        """Transition from login page to the setup/registration wizard."""
        self.controller.start_setup_from_login()



# ─────────────────────────────────────────────────────────────────────────────
#  Forgot Password Dialog
# ─────────────────────────────────────────────────────────────────────────────
class ForgotPasswordDialog(ctk.CTkToplevel):
    """
    Two-panel modal:
      Left  – Cherry service contact information
      Right – Cherry Service ID & Password entry
    """
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.withdraw()   # Hide window during construction to prevent layout flash glitch
        self.controller  = controller
        self.parent_page = parent

        # Momentary password masking setup
        self.pw_actual_password = ""
        self.pw_mask_char = "●"
        self.pw_mask_job = None
        self.pw_show_pass = False



        self.title("Forgot Password — Cherry Precision Service")
        self.configure(fg_color="white")
        self.transient(parent)
        self.grab_set()

        # Set window icon bitmap
        try:
            icon_path = resource_path("cherry_shortcut.ico")
            if os.path.exists(icon_path):
                self.after(200, lambda: self.iconbitmap(icon_path))
        except:
            pass

        # ── Outer card ───────────────────────────────────────
        card = ctk.CTkFrame(self, fg_color="white", corner_radius=0)
        card.pack(fill="both", expand=True)

        # ── LEFT: Unified contact info & wavy separator ─────────────────
        left_canvas = tk.Canvas(card, width=370, height=500, bg="white", highlightthickness=0)
        left_canvas.pack(side="left", fill="y")

        # Draw green background area with S-curve boundary on the right
        import math
        points = [(0, 0)]
        for y in range(0, 1500, 1):
            x = 340 + 15 + 12 * math.cos(y * 2 * math.pi / 500)
            points.append((x, y))
        points.append((0, 1499))

        flat_points = []
        for pt in points:
            flat_points.extend(pt)

        left_canvas.create_polygon(flat_points, fill="#1B5E20", outline="#1B5E20")

        # Draw red ribbon line
        line_points = []
        for y in range(0, 1500, 1):
            x = 340 + 15 + 12 * math.cos(y * 2 * math.pi / 500)
            line_points.extend((x, y))
        left_canvas.create_line(line_points, fill="#D32F2F", width=3)

        # Content frame inside canvas
        content_frame = tk.Frame(left_canvas, bg="#1B5E20")

        # Lifebuoy Canvas Badge (White circle with red lifebuoy inside)
        badge_canvas = tk.Canvas(content_frame, width=70, height=70, bg="#1B5E20", highlightthickness=0)
        badge_canvas.pack(pady=(28, 4))
        # White circle background
        badge_canvas.create_oval(5, 5, 65, 65, fill="white", outline="")
        # Red ring of lifebuoy
        badge_canvas.create_oval(15, 15, 55, 55, outline="#C62828", width=8, fill="white")
        # Center white donut hole
        badge_canvas.create_oval(24, 24, 46, 46, fill="white", outline="#C62828", width=2)
        # Four red bands
        badge_canvas.create_rectangle(32, 15, 38, 25, fill="#C62828", outline="")
        badge_canvas.create_rectangle(32, 45, 38, 55, fill="#C62828", outline="")
        badge_canvas.create_rectangle(15, 32, 25, 38, fill="#C62828", outline="")
        badge_canvas.create_rectangle(45, 32, 55, 38, fill="#C62828", outline="")

        ctk.CTkLabel(content_frame, text="Need Help?",
                     font=("Segoe UI", 18, "bold"), text_color="white", fg_color="transparent").pack(pady=(4, 4))
        ctk.CTkLabel(content_frame, text="Cherry Precision Service Support",
                     font=("Segoe UI", 11), text_color="#A5D6A7", fg_color="transparent").pack(pady=(0, 14))
        ctk.CTkFrame(content_frame, fg_color="#4CAF50", height=1, width=280, corner_radius=0).pack(pady=(0, 16))

        body = ctk.CTkFrame(content_frame, fg_color="transparent")
        body.pack(fill="x", padx=22)

        intro = ("If you have forgotten your admin password,\n"
                 "please contact your Cherry Precision\n"
                 "service representative. They will provide\n"
                 "you with a Cherry Service ID & Password\n"
                 "to reset your admin credentials.")
        ctk.CTkLabel(body, text=intro, font=("Segoe UI", 11),
                     text_color="#C8E6C9", fg_color="transparent", justify="left",
                     wraplength=280).pack(anchor="w", pady=(0, 18))

        # Contacts list
        contacts = [
            ("📞", "+91-93645-02659,+91-95666-81283"),
            ("✉️", "cherryprecision@gmail.com"),
            ("🕒", "Mon-Sat | 9:00 AM - 6:00 PM"),
            ("🏢", "Cherry Precision Products"),
        ]
        for icon, value in contacts:
            row = ctk.CTkFrame(body, fg_color="transparent")
            row.pack(fill="x", pady=5)
            ctk.CTkLabel(row, text=icon, font=("Segoe UI", 14),
                         text_color="#A5D6A7", fg_color="transparent", width=30, anchor="w").pack(side="left")
            ctk.CTkLabel(row, text=value, font=("Segoe UI", 11),
                         text_color="white", fg_color="transparent", anchor="w").pack(side="left")

        # Place Content Frame on Canvas
        left_canvas.create_window(170, 250, window=content_frame, anchor="center")

        # ── RIGHT: credentials entry ─────────────────────────
        right = ctk.CTkFrame(card, fg_color="white", corner_radius=0)
        right.pack(side="right", fill="both", expand=True)

        # Top Header Bar
        header_bar = ctk.CTkFrame(right, fg_color="white", height=45, corner_radius=0)
        header_bar.pack(fill="x", side="top")
        
        # Header Label (no logo)
        hdr_title = ctk.CTkLabel(header_bar, text="Forgot Password — Cherry Precision Service",
                                  font=("Segoe UI", 11, "bold"), text_color="#333", fg_color="transparent")
        hdr_title.pack(side="left", padx=25, pady=8)
            
        border_line = ctk.CTkFrame(right, fg_color="#E0E0E0", height=1, corner_radius=0)
        border_line.pack(fill="x")

        # Form container
        inner = ctk.CTkFrame(right, fg_color="white", corner_radius=0)
        inner.pack(expand=True, padx=40, pady=(10, 20))

        # Title: Enter Cherry Service Credentials
        title_frame = ctk.CTkFrame(inner, fg_color="transparent")
        title_frame.pack(pady=(0, 2))
        ctk.CTkLabel(title_frame, text="Enter ", font=("Segoe UI", 18, "bold"), text_color="#1B5E20").pack(side="left")
        ctk.CTkLabel(title_frame, text="Cherry ", font=("Segoe UI", 18, "bold"), text_color="#C62828").pack(side="left")
        ctk.CTkLabel(title_frame, text="Service Credentials", font=("Segoe UI", 18, "bold"), text_color="#1B5E20").pack(side="left")

        ctk.CTkLabel(inner,
                     text="Use the Cherry Service ID & Password\nprovided by your service representative.",
                     font=("Segoe UI", 11), text_color="#757575", fg_color="transparent",
                     justify="center").pack(pady=(0, 22))

        # ID Field
        ctk.CTkLabel(inner, text="Cherry Service ID", font=("Segoe UI", 11, "bold"),
                     text_color="#333", fg_color="transparent", anchor="w").pack(fill="x")
                     
        id_container = ctk.CTkFrame(inner, fg_color="white", border_color="#B0BEC5", border_width=1, corner_radius=8, height=44, width=320)
        id_container.pack(pady=(4, 12))
        id_container.pack_propagate(False)

        id_icon = ctk.CTkLabel(id_container, text="👤", font=("Segoe UI", 16), text_color="#757575", fg_color="transparent")
        id_icon.pack(side="left", padx=(12, 5))

        self.id_entry = tk.Entry(id_container, relief="flat", bd=0, bg="white", fg="#333",
                                 selectbackground="#1B5E20", selectforeground="white",
                                 font=("Segoe UI", 13), insertbackground="#333")
        self.id_entry.pack(side="left", fill="x", expand=True, padx=(2, 12), pady=10)
        self.id_entry.focus()

        id_placeholder = ctk.CTkLabel(id_container, text="Enter service ID", font=("Segoe UI", 13), text_color="#9E9E9E", fg_color="transparent")
        id_placeholder.place(x=40, y=22, anchor="w")
        id_placeholder.bind("<Button-1>", lambda e: self.id_entry.focus())

        def on_id_key(event=None):
            self.after(10, check_id_placeholder)

        def check_id_placeholder():
            if self.id_entry.get():
                id_placeholder.place_forget()
            else:
                id_placeholder.place(x=40, y=22, anchor="w")

        self.id_entry.bind("<KeyRelease>", on_id_key)

        # PW Field
        ctk.CTkLabel(inner, text="Cherry Service Password", font=("Segoe UI", 11, "bold"),
                     text_color="#333", fg_color="transparent", anchor="w").pack(fill="x")
                     
        pw_container = ctk.CTkFrame(inner, fg_color="white", border_color="#B0BEC5", border_width=1, corner_radius=8, height=44, width=320)
        pw_container.pack(pady=(4, 12))
        pw_container.pack_propagate(False)

        pw_icon = ctk.CTkLabel(pw_container, text="🔒", font=("Segoe UI", 16), text_color="#757575", fg_color="transparent")
        pw_icon.pack(side="left", padx=(12, 5))

        self.pw_entry = tk.Entry(pw_container, relief="flat", bd=0, bg="white", fg="#333",
                                 selectbackground="#1B5E20", selectforeground="white",
                                 font=("Segoe UI", 13), insertbackground="#333")
        self.pw_entry.pack(side="left", fill="x", expand=True, padx=(2, 5), pady=10)

        pw_placeholder = ctk.CTkLabel(pw_container, text="Enter service password", font=("Segoe UI", 13), text_color="#9E9E9E", fg_color="transparent")
        pw_placeholder.place(x=40, y=22, anchor="w")
        pw_placeholder.bind("<Button-1>", lambda e: self.pw_entry.focus())

        def on_pw_key(event=None):
            self.after(10, check_pw_placeholder)

        def check_pw_placeholder():
            if self.pw_entry.get():
                pw_placeholder.place_forget()
            else:
                pw_placeholder.place(x=40, y=22, anchor="w")

        # Hook validation for password masking
        pw_vcmd = (self.register(self._validate_forgot_pw_input), '%d', '%i', '%P', '%s', '%S')
        self.pw_entry.config(validate="key", validatecommand=pw_vcmd)
        self.pw_entry.bind("<KeyRelease>", on_pw_key)

        # Show/Hide eye button
        def toggle_pw_visibility():
            self.pw_show_pass = not self.pw_show_pass
            if self.pw_show_pass:
                self._set_forgot_pw_display_text(self.pw_actual_password)
                eye_btn.configure(text="👁")
            else:
                self._set_forgot_pw_display_text(self.pw_mask_char * len(self.pw_actual_password))
                eye_btn.configure(text="👁‍🗨")

        eye_btn = ctk.CTkLabel(pw_container, text="👁‍🗨", font=("Segoe UI", 16), text_color="#757575", fg_color="transparent", cursor="hand2")
        eye_btn.pack(side="right", padx=(5, 12))
        eye_btn.bind("<Button-1>", lambda e: toggle_pw_visibility())

        # Focus ring bindings
        self.id_entry.bind("<FocusIn>", lambda e: [id_container.configure(border_color="#1B5E20"), id_placeholder.place_forget()])
        self.id_entry.bind("<FocusOut>", lambda e: [id_container.configure(border_color="#B0BEC5"), check_id_placeholder()])
        
        self.pw_entry.bind("<FocusIn>", lambda e: [pw_container.configure(border_color="#1B5E20"), pw_placeholder.place_forget()])
        self.pw_entry.bind("<FocusOut>", lambda e: [pw_container.configure(border_color="#B0BEC5"), check_pw_placeholder()])

        self.id_entry.bind("<Return>", lambda event: self.pw_entry.focus())
        self.pw_entry.bind("<Return>", lambda event: self.on_verify())

        self.err_lbl = ctk.CTkLabel(inner, text="", font=("Segoe UI", 11),
                                    text_color="#C62828", fg_color="transparent", wraplength=320, justify="center")
        self.err_lbl.pack(pady=(0, 8))

        # Solid red verify button
        ModernButton(inner, text="🛡️  VERIFY & RESET PASSWORD",
                      font=("Segoe UI", 13, "bold"),
                      height=46, width=320,
                      fg_color="#B71C1C", hover_color="#990000",
                      corner_radius=8,
                      command=self.on_verify).pack(pady=4)

        # Green outlined cancel button
        ModernButton(inner, text="Cancel",
                      font=("Segoe UI", 11), height=36, width=320,
                      fg_color="transparent", hover_color="#E8F5E9",
                      text_color="#1B5E20", border_width=1, border_color="#1B5E20",
                      corner_radius=8,
                      command=self.destroy).pack(pady=(6, 0))

        # Set explicit size and centre on parent
        W, H = 820, 500
        center_toplevel_window(self, W, H, parent)
        self.update_idletasks()
        self.resizable(False, False)
        self.deiconify()  # Reveal the window fully centered
        self.lift()
        self.focus_force()

    def _validate_forgot_pw_input(self, action, index, value_if_allowed, prior_value, text_inserted_deleted):
        idx = int(index)
        action = int(action)

        if action == 1: # Insert
            self.pw_actual_password = self.pw_actual_password[:idx] + text_inserted_deleted + self.pw_actual_password[idx:]
        elif action == 0: # Delete
            self.pw_actual_password = self.pw_actual_password[:idx] + self.pw_actual_password[idx + len(text_inserted_deleted):]

        # Schedule the display update
        if self.pw_show_pass:
            self.after_idle(lambda: self._set_forgot_pw_display_text(self.pw_actual_password))
        else:
            if action == 1 and len(text_inserted_deleted) == 1:
                masked = "".join(self.pw_mask_char if i != idx else c for i, c in enumerate(self.pw_actual_password))
                self.after_idle(lambda: self._set_forgot_pw_display_text(masked))
                self._schedule_forgot_pw_masking()
            else:
                masked = self.pw_mask_char * len(self.pw_actual_password)
                self.after_idle(lambda: self._set_forgot_pw_display_text(masked))

        return True

    def _set_forgot_pw_display_text(self, text):
        self.pw_entry.config(validate="none")
        cursor_pos = self.pw_entry.index(tk.INSERT)
        self.pw_entry.delete(0, tk.END)
        self.pw_entry.insert(0, text)
        self.pw_entry.icursor(cursor_pos)
        self.pw_entry.config(validate="key")

    def _schedule_forgot_pw_masking(self):
        if self.pw_mask_job:
            self.after_cancel(self.pw_mask_job)
        self.pw_mask_job = self.after(1500, self._mask_all_forgot_pw)

    def _mask_all_forgot_pw(self):
        self.pw_mask_job = None
        if not self.pw_show_pass:
            masked = self.pw_mask_char * len(self.pw_actual_password)
            self._set_forgot_pw_display_text(masked)

    def on_verify(self):
        cherry_id = self.id_entry.get().strip()
        cherry_pw = self.pw_actual_password.strip()

        if not cherry_id or not cherry_pw:
            self.err_lbl.configure(text="Please enter both Cherry Service ID and Password.")
            return

        if not SetupDatabase.validate_cherry_credentials(cherry_id, cherry_pw):
            self.err_lbl.configure(text="Invalid Cherry Service ID or Password.\nPlease check and try again.")
            return

        use_count = SetupDatabase.get_cherry_use_count(cherry_id)
        if use_count >= SetupDatabase.MAX_CHERRY_USES:
            self.err_lbl.configure(
                text=f"This Cherry Service ID has already been\n"
                     f"used {SetupDatabase.MAX_CHERRY_USES} times and is no longer valid.\n"
                     f"Please contact Cherry service for a new ID."
            )
            return

        # Valid — open reset dialog
        self.destroy()
        ResetPasswordDialog(self.parent_page, self.controller, cherry_id)


# ─────────────────────────────────────────────────────────────────────────────
#  Reset Password Dialog
# ─────────────────────────────────────────────────────────────────────────────
class ResetPasswordDialog(ctk.CTkToplevel):
    """
    Allows setting a new Admin Username + Password after presenting
    a valid Cherry Service ID. Increments the Cherry ID use-count on save.
    """
    def __init__(self, parent, controller, cherry_id):
        super().__init__(parent)
        self.withdraw()   # Hide window during construction to prevent layout flash glitch
        self.controller = controller
        self.cherry_id  = cherry_id

        self.title("Reset Admin Password — Cherry Precision")
        self.configure(fg_color="white")
        self.transient(parent)
        self.grab_set()

        # Set window icon bitmap
        try:
            icon_path = resource_path("cherry_shortcut.ico")
            if os.path.exists(icon_path):
                self.after(200, lambda: self.iconbitmap(icon_path))
        except:
            pass

        card = ctk.CTkFrame(self, fg_color="white", corner_radius=0)
        card.pack(fill="both", expand=True, padx=44, pady=30)

        ctk.CTkLabel(card, text="Set New Admin Credentials",
                     font=("Segoe UI", 18, "bold"), text_color="#1B5E20", fg_color="transparent").pack(pady=(0, 6))
        ctk.CTkLabel(card,
                     text="Set a new admin username and a strong password.\n"
                          "Your previous credentials will be deactivated after saving.",
                     font=("Segoe UI", 11), text_color="#555", fg_color="transparent",
                     justify="center").pack(pady=(0, 20))

        ctk.CTkLabel(card, text="New Admin Username", font=("Segoe UI", 11, "bold"),
                     text_color="#333", fg_color="transparent", anchor="w").pack(fill="x")
        self.name_ent = ctk.CTkEntry(card, placeholder_text="Enter new admin username",
                                     height=44, width=360, font=("Segoe UI", 13),
                                     border_color="#B0BEC5", corner_radius=8)
        self.name_ent.pack(pady=(4, 10))
        self.name_ent.focus()

        ctk.CTkLabel(card, text="New Password", font=("Segoe UI", 11, "bold"),
                     text_color="#333", fg_color="transparent", anchor="w").pack(fill="x")
        self.pass_ent = ctk.CTkEntry(card, placeholder_text="Enter new password",
                                     show="●", height=44, width=360,
                                     font=("Segoe UI", 13),
                                     border_color="#B0BEC5", corner_radius=8)
        self.pass_ent.pack(pady=(4, 10))
        self.pass_ent.bind("<KeyRelease>", self._validate)

        ctk.CTkLabel(card, text="Confirm Password", font=("Segoe UI", 11, "bold"),
                     text_color="#333", fg_color="transparent", anchor="w").pack(fill="x")
        self.conf_ent = ctk.CTkEntry(card, placeholder_text="Re-enter new password",
                                     show="●", height=44, width=360,
                                     font=("Segoe UI", 13),
                                     border_color="#B0BEC5", corner_radius=8)
        self.conf_ent.pack(pady=(4, 10))
        self.conf_ent.bind("<KeyRelease>", self._validate)

        self.name_ent.bind("<Return>", lambda event: self.pass_ent.focus())
        self.pass_ent.bind("<Return>", lambda event: self.conf_ent.focus())
        self.conf_ent.bind("<Return>", lambda event: self.save_btn.invoke() if self.save_btn.cget('state') == 'normal' else None)

        # Password rules checklist
        rules_frame = ctk.CTkFrame(card, fg_color="white", corner_radius=0)
        rules_frame.pack(fill="x", pady=(0, 8))
        self._rule_labels = {}
        for key, text in [("upper",   "One uppercase letter"),
                          ("lower",   "One lowercase letter"),
                          ("number",  "One number"),
                          ("special", "One special character"),
                          ("match",   "Passwords match")]:
            lbl = ctk.CTkLabel(rules_frame, text=f"❌  {text}",
                               font=("Segoe UI", 11), text_color="#757575", fg_color="transparent", anchor="w")
            lbl.pack(fill="x")
            self._rule_labels[key] = lbl

        self.err_lbl = ctk.CTkLabel(card, text="", font=("Segoe UI", 11),
                                    text_color="#C62828", fg_color="transparent")
        self.err_lbl.pack(pady=(0, 6))

        self.save_btn = ModernButton(card, text="SAVE NEW CREDENTIALS",
                                      font=("Segoe UI", 13, "bold"),
                                      height=46, width=360,
                                      fg_color="#2E7D32", hover_color="#1B5E20",
                                      corner_radius=8,
                                      state="disabled",
                                      command=self.on_save)
        self.save_btn.pack(pady=4)

        ModernButton(card, text="Cancel",
                      font=("Segoe UI", 11), height=36, width=360,
                      fg_color="transparent", hover_color="#E8F5E9",
                      text_color="#555", border_width=1, border_color="#BDBDBD",
                      corner_radius=8,
                      command=self.destroy).pack(pady=(6, 0))

        self.update_idletasks()
        # Use explicit size to avoid winfo_reqwidth returning 0 before render
        W, H = 480, 620
        center_toplevel_window(self, W, H, parent)
        self.update_idletasks()
        self.resizable(False, False)
        self.deiconify()  # Reveal the window fully centered
        self.lift()
        self.focus_force()


    def _validate(self, event=None):
        pw   = self.pass_ent.get()
        conf = self.conf_ent.get()

        checks = [
            ("upper",   bool(re.search(r'[A-Z]',        pw)), "One uppercase letter"),
            ("lower",   bool(re.search(r'[a-z]',        pw)), "One lowercase letter"),
            ("number",  bool(re.search(r'\d',           pw)), "One number"),
            ("special", bool(re.search(r'[^A-Za-z0-9]', pw)), "One special character"),
            ("match",   (pw == conf) and len(pw) > 0,          "Passwords match"),
        ]
        for key, ok, text in checks:
            self._rule_labels[key].configure(
                text=f"{'✅' if ok else '❌'}  {text}",
                text_color="#2E7D32" if ok else "#757575"
            )
        self.save_btn.configure(state="normal" if all(ok for _, ok, _ in checks) else "disabled")

    def on_save(self):
        new_name = self.name_ent.get().strip()
        new_pass = self.pass_ent.get().strip()

        if not new_name:
            self.err_lbl.configure(text="Admin username cannot be empty.")
            return
        try:
            company = SetupDatabase.get_company_name()
            conn    = sqlite3.connect(data_path(SetupDatabase.DB_FILE))
            cursor  = conn.cursor()
            cursor.execute("SELECT address FROM setup_info LIMIT 1")
            row = cursor.fetchone()
            conn.close()
            address = row[0] if row and row[0] else ""

            SetupDatabase.save_setup_info(company, address, new_pass, new_name)
            SetupDatabase.increment_cherry_use(self.cherry_id)

            messagebox.showinfo(
                "Password Reset Successful",
                "Your admin credentials have been updated successfully.\n\n"
                "Please log in with your new username and password.",
                parent=self
            )
            self.destroy()
        except Exception as e:
            self.err_lbl.configure(text=f"Error saving credentials: {e}")


class SetupDatabase:
    DB_FILE = "app_data.db"

    # --- 10 Cherry Service Accounts (hardcoded, give one to each customer) ---
    CHERRY_SERVICE_ACCOUNTS = {
        "CHERRY-SVC-001": "Svc@Cherry#579",
        "CHERRY-SVC-002": "Svc@Cherry#938",
        "CHERRY-SVC-003": "Svc@Cherry#427",
        "CHERRY-SVC-004": "Svc@Cherry#766",
        "CHERRY-SVC-005": "Svc@Cherry#095",
        "CHERRY-SVC-006": "Svc@Cherry#624",
        "CHERRY-SVC-007": "Svc@Cherry#813",
        "CHERRY-SVC-008": "Svc@Cherry#722",
        "CHERRY-SVC-009": "Svc@Cherry#091",
        "CHERRY-SVC-010": "Svc@Cherry#400",
        "cherryservice": "cherry@service",
    }
    MAX_CHERRY_USES = 3  # Each Cherry ID can be used at most 3 times

    @staticmethod
    def init_db():
        conn = sqlite3.connect(data_path(SetupDatabase.DB_FILE))
        cursor = conn.cursor()
        # Create table with admin_name
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS setup_info (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT,
                address TEXT,
                admin_password TEXT,
                admin_name TEXT
            )
        """)

        # Cherry service usage tracking table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cherry_service_usage (
                cherry_id TEXT PRIMARY KEY,
                use_count INTEGER DEFAULT 0
            )
        """)

        # New Master Tables
        conn_emp = sqlite3.connect(data_path("employee_master.db"))
        conn_emp.cursor().execute("""
            CREATE TABLE IF NOT EXISTS employee_master (
                id TEXT PRIMARY KEY,
                name TEXT,
                description TEXT,
                phone TEXT
            )
        """)
        conn_emp.commit()
        conn_emp.close()

        conn_mac = sqlite3.connect(data_path("machine_master.db"))
        conn_mac.cursor().execute("""
            CREATE TABLE IF NOT EXISTS machine_master (
                code TEXT PRIMARY KEY,
                name TEXT,
                description TEXT
            )
        """)
        conn_mac.commit()
        conn_mac.close()

        conn_cust = sqlite3.connect(data_path("customers.db"))
        conn_cust.cursor().execute("""
            CREATE TABLE IF NOT EXISTS customers (
                code TEXT PRIMARY KEY,
                name TEXT,
                description TEXT,
                email TEXT,
                phone TEXT
            )
        """)
        conn_cust.commit()
        conn_cust.close()

        conn_item = sqlite3.connect(data_path("items.db"))
        conn_item.cursor().execute("""
            CREATE TABLE IF NOT EXISTS items (
                code TEXT PRIMARY KEY,
                drawing_no TEXT,
                name TEXT,
                revision_no TEXT
            )
        """)
        conn_item.commit()
        conn_item.close()

        conn_proc = sqlite3.connect(data_path("process_master.db"))
        conn_proc.cursor().execute("""
            CREATE TABLE IF NOT EXISTS process_master (
                id TEXT PRIMARY KEY,
                name TEXT,
                description TEXT
            )
        """)
        conn_proc.commit()
        conn_proc.close()

        conn_comp = sqlite3.connect(data_path("component_setup.db"))
        cursor_comp = conn_comp.cursor()
        
        # Check if drawing_value exists in the schema
        try:
            cursor_comp.execute("PRAGMA table_info(component_setup)")
            columns = [info[1] for info in cursor_comp.fetchall()]
            
            if columns and "drawing_value" not in columns:
                # Table exists but uses old schema. Migrate it.
                cursor_comp.execute("""
                    CREATE TABLE component_setup_new (
                        airgauge_id TEXT,
                        channel TEXT,
                        drawing_value TEXT,
                        properties TEXT,
                        PRIMARY KEY(airgauge_id, channel, drawing_value)
                    )
                """)
                cursor_comp.execute("SELECT airgauge_id, channel, properties FROM component_setup")
                rows = cursor_comp.fetchall()
                import json
                for r in rows:
                    try:
                        props = json.loads(r[2])
                        dv = props.get("drawing_value", "DEFAULT")
                    except:
                        dv = "DEFAULT"
                    cursor_comp.execute(
                        "INSERT INTO component_setup_new (airgauge_id, channel, drawing_value, properties) VALUES (?, ?, ?, ?)",
                        (r[0], r[1], dv, r[2])
                    )
                cursor_comp.execute("DROP TABLE component_setup")
                cursor_comp.execute("ALTER TABLE component_setup_new RENAME TO component_setup")
            else:
                # Create new schema if table doesn't exist
                cursor_comp.execute("""
                    CREATE TABLE IF NOT EXISTS component_setup (
                        airgauge_id TEXT,
                        channel TEXT,
                        drawing_value TEXT,
                        properties TEXT,
                        PRIMARY KEY(airgauge_id, channel, drawing_value)
                    )
                """)
        except Exception as e:
            print("DB migration error:", e)
        conn_comp.commit()
        conn_comp.close()

        conn_ag = sqlite3.connect(data_path("airgauge_master.db"))
        conn_ag.cursor().execute("""
            CREATE TABLE IF NOT EXISTS airgauges (
                id TEXT PRIMARY KEY,
                name TEXT,
                description TEXT
            )
        """)
        conn_ag.commit()
        conn_ag.close()
        
        # Unify production_data.db creation here too
        conn_prod = sqlite3.connect(data_path("production_data.db"))
        conn_prod.cursor().execute('''
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT,
                date TEXT,
                time TEXT,
                reading TEXT,
                offset TEXT,
                status TEXT,
                airgauge_id TEXT,
                channel TEXT,
                drawing TEXT,
                user_id TEXT,
                component_id TEXT,
                item TEXT,
                machine_id TEXT,
                customer TEXT,
                utl TEXT,
                ltl TEXT,
                upload_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Add columns if they do not exist
        try:
            conn_prod.cursor().execute("SELECT utl, ltl FROM measurements LIMIT 1")
        except sqlite3.OperationalError:
            try:
                conn_prod.cursor().execute("ALTER TABLE measurements ADD COLUMN utl TEXT")
                conn_prod.cursor().execute("ALTER TABLE measurements ADD COLUMN ltl TEXT")
            except Exception:
                pass

        conn_prod.commit()
        conn_prod.close()
                
        # Migration: Check if admin_name column exists (for existing DBs)
        try:
            cursor.execute("SELECT admin_name FROM setup_info LIMIT 1")
        except sqlite3.OperationalError:
            # Column missing, add it
            try:
                cursor.execute("ALTER TABLE setup_info ADD COLUMN admin_name TEXT")
            except:
                pass # Already exists or other error
                
        conn.commit()
        conn.close()
        # Port existing tables from app_data.db to new separate DBs seamlessly
        SetupDatabase._port_v1_tables_to_separate()
        SetupDatabase._port_v1_airgauge_config()
        
        # Trigger one-time migration from JSON files to SQLite (for older JSON users)
        SetupDatabase.migrate_json_to_sqlite()
        SetupDatabase.migrate_airgauge_config_json()

    @staticmethod
    def _port_v1_airgauge_config():
        """Safely transfers airgauge config from monolith app_data.db if it was there, 
           or just ensures the new db is reachable."""
        monolith_path = data_path(SetupDatabase.DB_FILE)
        if not os.path.exists(monolith_path):
            return
        try:
            old_conn = sqlite3.connect(monolith_path)
            old_cursor = old_conn.cursor()
            try:
                old_cursor.execute("SELECT * FROM airgauge_master")
                rows = old_cursor.fetchall()
                if rows:
                    conn = sqlite3.connect(data_path("airgauge_master.db"))
                    conn.executemany("INSERT OR IGNORE INTO airgauge_master VALUES (?, ?)", rows)
                    conn.commit()
                    conn.close()
                old_cursor.execute("DROP TABLE airgauge_master")
                old_conn.commit()
            except: pass
            old_conn.close()
        except: pass

    @staticmethod
    def _port_v1_tables_to_separate():
        """Safely transfers data from monolithic app_data.db out to the independent DBs."""
        monolith_path = data_path(SetupDatabase.DB_FILE)
        if not os.path.exists(monolith_path):
            return
        try:
            old_conn = sqlite3.connect(monolith_path)
            old_cursor = old_conn.cursor()

            # Employee Master
            try:
                old_cursor.execute("SELECT * FROM employee_master")
                rows = old_cursor.fetchall()
                if rows:
                    conn = sqlite3.connect(data_path("employee_master.db"))
                    conn.executemany("INSERT OR IGNORE INTO employee_master VALUES (?, ?, ?, ?)", rows)
                    conn.commit()
                    conn.close()
                old_cursor.execute("DROP TABLE employee_master")
            except: pass

            # Machine Master
            try:
                old_cursor.execute("SELECT * FROM machine_master")
                rows = old_cursor.fetchall()
                if rows:
                    conn = sqlite3.connect(data_path("machine_master.db"))
                    conn.executemany("INSERT OR IGNORE INTO machine_master VALUES (?, ?, ?)", rows)
                    conn.commit()
                    conn.close()
                old_cursor.execute("DROP TABLE machine_master")
            except: pass

            # Customers
            try:
                old_cursor.execute("SELECT * FROM customers")
                rows = old_cursor.fetchall()
                if rows:
                    conn = sqlite3.connect(data_path("customers.db"))
                    conn.executemany("INSERT OR IGNORE INTO customers VALUES (?, ?, ?, ?, ?)", rows)
                    conn.commit()
                    conn.close()
                old_cursor.execute("DROP TABLE customers")
            except: pass

            # Items
            try:
                old_cursor.execute("SELECT * FROM items")
                rows = old_cursor.fetchall()
                if rows:
                    conn = sqlite3.connect(data_path("items.db"))
                    conn.executemany("INSERT OR IGNORE INTO items VALUES (?, ?, ?, ?)", rows)
                    conn.commit()
                    conn.close()
                old_cursor.execute("DROP TABLE items")
            except: pass

            # Process
            try:
                old_cursor.execute("SELECT * FROM process_master")
                rows = old_cursor.fetchall()
                if rows:
                    conn = sqlite3.connect(data_path("process_master.db"))
                    conn.executemany("INSERT OR IGNORE INTO process_master VALUES (?, ?, ?)", rows)
                    conn.commit()
                    conn.close()
                old_cursor.execute("DROP TABLE process_master")
            except: pass

            # Component Setup
            try:
                old_cursor.execute("SELECT * FROM component_setup")
                rows = old_cursor.fetchall()
                if rows:
                    conn = sqlite3.connect(data_path("component_setup.db"))
                    conn.executemany("INSERT OR IGNORE INTO component_setup VALUES (?, ?, ?)", rows)
                    conn.commit()
                    conn.close()
                old_cursor.execute("DROP TABLE component_setup")
            except: pass

            old_conn.commit()
            old_conn.close()
        except Exception as e:
            print("V1 Data Port Error:", e)

    @staticmethod
    def migrate_json_to_sqlite():
        """One-time migration script to move existing data from .json files into the new separate DBs"""
        
        # --- 1. migrate operators.json (Employee Master) ---
        if os.path.exists("operators.json"):
            try:
                conn = sqlite3.connect(data_path("employee_master.db"))
                cursor = conn.cursor()
                with open("operators.json", "r", encoding="utf-8") as f:
                    ops = json.load(f)
                for op in ops:
                    cursor.execute("INSERT OR IGNORE INTO employee_master (id, name, description, phone) VALUES (?, ?, ?, ?)", 
                                   (op.get('id',''), op.get('name',''), op.get('description',''), op.get('phone','')))
                conn.commit()
                conn.close()
                os.rename("operators.json", "operators.json.bak")
            except Exception as e: print("Error migrating operators:", e)

        # --- 2. migrate machines.json (Machine Master) ---
        if os.path.exists("machines.json"):
            try:
                conn = sqlite3.connect(data_path("machine_master.db"))
                cursor = conn.cursor()
                with open("machines.json", "r", encoding="utf-8") as f:
                    macs = json.load(f)
                for mac in macs:
                    cursor.execute("INSERT OR IGNORE INTO machine_master (code, name, description) VALUES (?, ?, ?)", 
                                   (mac.get('code',''), mac.get('name',''), mac.get('description','')))
                conn.commit()
                conn.close()
                os.rename("machines.json", "machines.json.bak")
            except Exception as e: print("Error migrating machines:", e)

        # --- 3. migrate customers.json (Customer Master) ---
        if os.path.exists("customers.json"):
            try:
                conn = sqlite3.connect(data_path("customers.db"))
                cursor = conn.cursor()
                with open("customers.json", "r", encoding="utf-8") as f:
                    custs = json.load(f)
                for c in custs:
                    cursor.execute("INSERT OR IGNORE INTO customers (code, name, description, email, phone) VALUES (?, ?, ?, ?, ?)",
                                   (c.get('code',''), c.get('name',''), c.get('description',''), c.get('email',''), c.get('phone','')))
                conn.commit()
                conn.close()
                os.rename("customers.json", "customers.json.bak")
            except Exception as e: print("Error migrating customers:", e)
            
        # --- 4. migrate items.json (Item Master) ---
        if os.path.exists("items.json"):
            try:
                conn = sqlite3.connect(data_path("items.db"))
                cursor = conn.cursor()
                with open("items.json", "r", encoding="utf-8") as f:
                    items = json.load(f)
                for item in items:
                    cursor.execute("INSERT OR IGNORE INTO items (code, drawing_no, name, revision_no) VALUES (?, ?, ?, ?)",
                                   (item.get('code',''), item.get('drawing_no',''), item.get('name',''), item.get('revision_no','')))
                conn.commit()
                conn.close()
                os.rename("items.json", "items.json.bak")
            except Exception as e: print("Error migrating items:", e)
            
        # --- 5. migrate process.json (Process Master) ---
        if os.path.exists("process.json"):
            try:
                conn = sqlite3.connect(data_path("process_master.db"))
                cursor = conn.cursor()
                with open("process.json", "r", encoding="utf-8") as f:
                    procs = json.load(f)
                for proc in procs:
                    cursor.execute("INSERT OR IGNORE INTO process_master (id, name, description) VALUES (?, ?, ?)", 
                                   (proc.get('code',''), proc.get('name',''), proc.get('desc','')))
                conn.commit()
                conn.close()
                os.rename("process.json", "process.json.bak")
            except Exception as e: print("Error migrating process:", e)
            
        # --- 6. migrate airgauge_component_config.json (Component Setup) ---
        if os.path.exists("airgauge_component_config.json"):
            try:
                conn = sqlite3.connect(data_path("component_setup.db"))
                cursor = conn.cursor()
                with open("airgauge_component_config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
                # config format: {"1": {"CH1": {"item_code": "...", "lsl": "...", ...}, "CH2": {...}}, "2": {...}}
                for ag_id, channels in config.items():
                    if isinstance(channels, dict):
                        for ch_id, props in channels.items():
                            cursor.execute("INSERT OR IGNORE INTO component_setup (airgauge_id, channel, properties) VALUES (?, ?, ?)",
                                           (ag_id, ch_id, json.dumps(props)))
                conn.commit()
                conn.close()
                os.rename("airgauge_component_config.json", "airgauge_component_config.json.bak")
            except Exception as e: print("Error migrating component setup:", e)

    @staticmethod
    def is_setup_complete():
        if not os.path.exists(data_path(SetupDatabase.DB_FILE)):
            return False
        try:
            conn = sqlite3.connect(data_path(SetupDatabase.DB_FILE))
            cursor = conn.cursor()
            # Ensure table exists (and migrate if needed by calling Init implicitly or just checking)
            # Better to call init_db to ensure structure is correct before checking count
            SetupDatabase.init_db() 
            
            cursor.execute("SELECT COUNT(*) FROM setup_info")
            count = cursor.fetchone()[0]
            conn.close()
            return count > 0
        except:
            return False

    @staticmethod
    def save_setup_info(company_name, address, admin_password, admin_name):
        SetupDatabase.init_db()
        conn = sqlite3.connect(data_path(SetupDatabase.DB_FILE))
        cursor = conn.cursor()
        # Clear old info just in case
        cursor.execute("DELETE FROM setup_info")
        cursor.execute("INSERT INTO setup_info (company_name, address, admin_password, admin_name) VALUES (?, ?, ?, ?)",
                       (company_name, address, admin_password, admin_name))
        conn.commit()
        conn.close()

    @staticmethod
    def get_admin_password():
        if not SetupDatabase.is_setup_complete():
            return "cherry@123" # Default fallback
        try:
            conn = sqlite3.connect(data_path(SetupDatabase.DB_FILE))
            cursor = conn.cursor()
            cursor.execute("SELECT admin_password FROM setup_info LIMIT 1")
            row = cursor.fetchone()
            conn.close()
            if row and row[0]:
                return row[0]
        except:
            pass
        return "cherry@123"

    @staticmethod
    def get_admin_name():
        if not SetupDatabase.is_setup_complete():
            return "admin" # Default fallback
        try:
            conn = sqlite3.connect(data_path(SetupDatabase.DB_FILE))
            cursor = conn.cursor()
            cursor.execute("SELECT admin_name FROM setup_info LIMIT 1")
            row = cursor.fetchone()
            conn.close()
            if row and row[0]:
                return row[0]
        except:
            pass
        return "admin"

    @staticmethod
    def get_company_name():
        if not SetupDatabase.is_setup_complete():
            return "Cherry Precision" # Default fallback
        try:
            conn = sqlite3.connect(data_path(SetupDatabase.DB_FILE))
            cursor = conn.cursor()
            cursor.execute("SELECT company_name FROM setup_info LIMIT 1")
            row = cursor.fetchone()
            conn.close()
            if row and row[0]:
                return row[0]
        except:
            pass
        return "Cherry Precision"

    @staticmethod
    def migrate_airgauge_config_json():
        """Migrate legacy airgauge_config.json to airgauge_master.db."""
        if os.path.exists("airgauge_config.json"):
            try:
                with open("airgauge_config.json", "r") as f:
                    data = json.load(f)
                conn = sqlite3.connect(data_path("airgauge_master.db"))
                cursor = conn.cursor()
                for ip, ag_id in data.items():
                    cursor.execute("INSERT OR IGNORE INTO airgauge_master (ip, airgauge_id) VALUES (?, ?)", (ip, str(ag_id)))
                conn.commit()
                conn.close()
                os.rename("airgauge_config.json", "airgauge_config.json.bak")
            except Exception as e:
                print("AirGauge migration error:", e)

    @staticmethod
    def validate_cherry_credentials(cherry_id, cherry_password):
        """Returns True if cherry_id and cherry_password match CHERRY_SERVICE_ACCOUNTS."""
        if cherry_id == "cherryservice" and cherry_password == "cherry@service":
            return True
        expected = SetupDatabase.CHERRY_SERVICE_ACCOUNTS.get(cherry_id)
        return expected is not None and expected == cherry_password

    @staticmethod
    def get_cherry_use_count(cherry_id):
        """Returns how many times this cherry_id has been used for password reset."""
        if cherry_id == "cherryservice":
            return 0
        try:
            SetupDatabase.init_db()
            conn = sqlite3.connect(data_path(SetupDatabase.DB_FILE))
            cursor = conn.cursor()
            cursor.execute("SELECT use_count FROM cherry_service_usage WHERE cherry_id = ?", (cherry_id,))
            row = cursor.fetchone()
            conn.close()
            return row[0] if row else 0
        except:
            return 0

    @staticmethod
    def increment_cherry_use(cherry_id):
        """Increments the use count for the given cherry_id."""
        if cherry_id == "cherryservice":
            return
        try:
            SetupDatabase.init_db()
            conn = sqlite3.connect(data_path(SetupDatabase.DB_FILE))
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO cherry_service_usage (cherry_id, use_count) VALUES (?, 1)
                ON CONFLICT(cherry_id) DO UPDATE SET use_count = use_count + 1
            """, (cherry_id,))
            conn.commit()
            conn.close()
        except Exception as e:
            print("Error incrementing cherry use:", e)

class OrganizationSetupPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        
        # ── Background ────────────────────────────────────────────────────
        self.configure(fg_color="#F0F2F5")

        # ── Shadow layer ──────────────────────────────────────────────────
        self._shadow_canvas = tk.Canvas(self, bg="#F0F2F5", highlightthickness=0,
                                        width=420, height=550)
        self._shadow_canvas.place(relx=0.5, rely=0.5, anchor="center")

        _shadow_colors = ["#CBCDD4", "#D3D5DC", "#DBDDE4", "#E3E5EB", "#EBECF0"]
        for i, col in enumerate(_shadow_colors):
            pad = i * 2
            off = 5 - i
            self._shadow_canvas.create_rectangle(
                10 + pad + off, 12 + pad + off,
                410 - pad + off, 542 - pad + off,
                fill=col, outline="", tags="shadow"
            )

        # ── Main Card ─────────────────────────────────────────────────────
        self.card = ctk.CTkFrame(
            self, fg_color="white", corner_radius=28,
            width=400, height=530
        )
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.card.pack_propagate(False)
        self.card.lift()

        # ── Back Button ──────────────────────────────────────────────────────────
        self.back_btn = ModernButton(
            self.card, text="⬅ Back",
            font=("Segoe UI", 11, "bold"), height=28, width=70,
            fg_color="#F0F4F0", hover_color="#E2E8E2", text_color="#1B5E20",
            corner_radius=6, command=self.go_back
        )
        self.back_btn.place(x=15, y=15)
        
        # ── Logo ──────────────────────────────────────────────────────────
        try:
            logo_path = resource_path("settings/cherry_signup_logo.png")
            if os.path.exists(logo_path):
                pil_img = Image.open(logo_path)
                self.cherry_logo_img = ctk.CTkImage(pil_img, size=(200, 62))
                logo_lbl = ctk.CTkLabel(self.card, text="", image=self.cherry_logo_img, fg_color="transparent")
                logo_lbl.pack(pady=(38, 6))
        except Exception as e:
            print("Error loading setup cherry logo:", e)
        
        # ── Title ─────────────────────────────────────────────────────────
        ctk.CTkLabel(self.card, text="Organization Details", 
                     font=("Segoe UI", 20, "bold"), text_color="#1A1A1A").pack(pady=(4, 2))
        ctk.CTkLabel(self.card, text="Setup Wizard - Step 1", 
                     font=("Segoe UI", 11), text_color="#757575").pack(pady=(0, 22))

        # ── Form Fields ───────────────────────────────────────────────────
        self.fields = {}
        
        # Company Name
        comp_container = ctk.CTkFrame(self.card, fg_color="white",
                                      border_color="#E0E0E0", border_width=1.5,
                                      corner_radius=12, height=50, width=310)
        comp_container.pack(pady=6)
        comp_container.pack_propagate(False)
        
        ctk.CTkLabel(comp_container, text="🏢", font=("Segoe UI", 15),
                     text_color="#9E9E9E", fg_color="transparent").pack(side="left", padx=(14, 6))
                     
        self.fields["company_name"] = tk.Entry(comp_container, relief="flat", bd=0,
                                   bg="white", fg="#333",
                                   font=("Segoe UI", 13), insertbackground="#333")
        self.fields["company_name"].pack(side="left", fill="x", expand=True, padx=(0, 14), pady=14)
        
        comp_ph = ctk.CTkLabel(comp_container, text="Company Name", font=("Segoe UI", 13),
                               text_color="#BDBDBD", fg_color="transparent")
        comp_ph.place(x=42, y=25, anchor="w")
        comp_ph.bind("<Button-1>", lambda e: self.fields["company_name"].focus())

        def _check_comp_ph(*_):
            self.after(10, lambda: comp_ph.place_forget() if self.fields["company_name"].get()
                       else comp_ph.place(x=42, y=25, anchor="w"))
        self.fields["company_name"].bind("<KeyRelease>", _check_comp_ph)
        self.fields["company_name"].bind("<FocusIn>",
            lambda e: [comp_container.configure(border_color="#1A1A1A"), comp_ph.place_forget()])
        self.fields["company_name"].bind("<FocusOut>",
            lambda e: [comp_container.configure(border_color="#E0E0E0"), _check_comp_ph()])

        # Address
        addr_container = ctk.CTkFrame(self.card, fg_color="white",
                                      border_color="#E0E0E0", border_width=1.5,
                                      corner_radius=12, height=50, width=310)
        addr_container.pack(pady=6)
        addr_container.pack_propagate(False)
        
        ctk.CTkLabel(addr_container, text="📍", font=("Segoe UI", 15),
                     text_color="#9E9E9E", fg_color="transparent").pack(side="left", padx=(14, 6))
                     
        self.fields["address"] = tk.Entry(addr_container, relief="flat", bd=0,
                                   bg="white", fg="#333",
                                   font=("Segoe UI", 13), insertbackground="#333")
        self.fields["address"].pack(side="left", fill="x", expand=True, padx=(0, 14), pady=14)
        
        addr_ph = ctk.CTkLabel(addr_container, text="Address", font=("Segoe UI", 13),
                               text_color="#BDBDBD", fg_color="transparent")
        addr_ph.place(x=42, y=25, anchor="w")
        addr_ph.bind("<Button-1>", lambda e: self.fields["address"].focus())

        def _check_addr_ph(*_):
            self.after(10, lambda: addr_ph.place_forget() if self.fields["address"].get()
                       else addr_ph.place(x=42, y=25, anchor="w"))
        self.fields["address"].bind("<KeyRelease>", _check_addr_ph)
        self.fields["address"].bind("<FocusIn>",
            lambda e: [addr_container.configure(border_color="#1A1A1A"), addr_ph.place_forget()])
        self.fields["address"].bind("<FocusOut>",
            lambda e: [addr_container.configure(border_color="#E0E0E0"), _check_addr_ph()])

        try:
            self.fields["company_name"].focus()
            self.fields["company_name"].bind("<Return>", lambda event: self.fields["address"].focus())
            self.fields["address"].bind("<Return>", lambda event: self.save_btn.invoke())
        except Exception as e:
            print(f"Error binding OrganizationSetupPage: {e}")

        # ── Error Label ───────────────────────────────────────────────────
        self.error_label = ctk.CTkLabel(self.card, text="", text_color="#757575", font=("Segoe UI", 11))
        self.error_label.pack(pady=(10, 5))

        # ── Save Button ───────────────────────────────────────────────────
        self.save_btn = ModernButton(
            self.card, text="NEXT ➔", 
            font=("Segoe UI", 12, "bold"),
            height=42, width=280,
            fg_color="#1A1A1A", hover_color="#333333",
            text_color="white", corner_radius=10,
            command=self.on_save
        )
        self.save_btn.pack(pady=10)


    def on_save(self):
        company = self.fields["company_name"].get().strip()
        address = self.fields["address"].get().strip()

        if not company or not address:
            self.error_label.configure(text="All fields are mandatory.")
            return

        self.controller.show_admin_setup(company, address)

    def go_back(self):
        """Go back to the license verification page."""
        self.controller.show_license_verification()


class AdminSetupPage(ctk.CTkFrame):
    def __init__(self, parent, controller, company, address):
        super().__init__(parent)
        self.controller = controller
        self.company = company
        self.address = address
        
        # ── Background ────────────────────────────────────────────────────
        self.configure(fg_color="#F0F2F5")

        # ── Shadow layer ──────────────────────────────────────────────────
        self._shadow_canvas = tk.Canvas(self, bg="#F0F2F5", highlightthickness=0,
                                        width=420, height=650)
        self._shadow_canvas.place(relx=0.5, rely=0.5, anchor="center")

        _shadow_colors = ["#CBCDD4", "#D3D5DC", "#DBDDE4", "#E3E5EB", "#EBECF0"]
        for i, col in enumerate(_shadow_colors):
            pad = i * 2
            off = 5 - i
            self._shadow_canvas.create_rectangle(
                10 + pad + off, 12 + pad + off,
                410 - pad + off, 642 - pad + off,
                fill=col, outline="", tags="shadow"
            )

        # ── Main Card ─────────────────────────────────────────────────────
        self.card = ctk.CTkFrame(
            self, fg_color="white", corner_radius=28,
            width=400, height=630
        )
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.card.pack_propagate(False)
        self.card.lift()

        # ── Back Button ───────────────────────────────────────────────────
        self.back_btn = ModernButton(
            self.card, text="⬅ Back",
            font=("Segoe UI", 11, "bold"), height=28, width=70,
            fg_color="#F0F4F0", hover_color="#E2E8E2", text_color="#1B5E20",
            corner_radius=6, command=self.go_back
        )
        self.back_btn.place(x=15, y=15)
        
        # ── Logo ──────────────────────────────────────────────────────────
        try:
            logo_path = resource_path("settings/cherry_signup_logo.png")
            if os.path.exists(logo_path):
                pil_img = Image.open(logo_path)
                self.cherry_logo_img = ctk.CTkImage(pil_img, size=(200, 62))
                logo_lbl = ctk.CTkLabel(self.card, text="", image=self.cherry_logo_img, fg_color="transparent")
                logo_lbl.pack(pady=(38, 6))
        except Exception as e:
            print("Error loading setup cherry logo:", e)
        
        # ── Title ─────────────────────────────────────────────────────────
        ctk.CTkLabel(self.card, text="Admin Credentials", 
                     font=("Segoe UI", 20, "bold"), text_color="#1A1A1A").pack(pady=(4, 2))
        ctk.CTkLabel(self.card, text="Setup Wizard - Step 2", 
                     font=("Segoe UI", 11), text_color="#757575").pack(pady=(0, 16))

        # ── Form Fields ───────────────────────────────────────────────────
        
        def _make_field(icon, ph_text, is_pass=False):
            container = ctk.CTkFrame(self.card, fg_color="white",
                                     border_color="#E0E0E0", border_width=1.5,
                                     corner_radius=12, height=46, width=310)
            container.pack(pady=4)
            container.pack_propagate(False)
            
            ctk.CTkLabel(container, text=icon, font=("Segoe UI", 15),
                         text_color="#9E9E9E", fg_color="transparent").pack(side="left", padx=(14, 6))
                         
            entry = tk.Entry(container, relief="flat", bd=0,
                             bg="white", fg="#333",
                             font=("Segoe UI", 13), insertbackground="#333",
                             show="●" if is_pass else "")
            entry.pack(side="left", fill="x", expand=True, padx=(0, 14), pady=12)
            
            ph = ctk.CTkLabel(container, text=ph_text, font=("Segoe UI", 13),
                              text_color="#BDBDBD", fg_color="transparent")
            ph.place(x=42, y=23, anchor="w")
            ph.bind("<Button-1>", lambda e: entry.focus())

            def _check_ph(*_):
                self.after(10, lambda: ph.place_forget() if entry.get()
                           else ph.place(x=42, y=23, anchor="w"))
            entry.bind("<KeyRelease>", _check_ph)
            entry.bind("<FocusIn>",
                lambda e: [container.configure(border_color="#1A1A1A"), ph.place_forget()])
            entry.bind("<FocusOut>",
                lambda e: [container.configure(border_color="#E0E0E0"), _check_ph()])
                
            return entry, _check_ph

        self.name_entry, _ = _make_field("👤", "Admin Name")
        self.pass_entry, _ = _make_field("🔒", "Password", True)
        self.confirm_entry, _ = _make_field("🔒", "Confirm Password", True)
        
        # Rebind validations
        self.pass_entry.bind("<KeyRelease>", self.validate_password, add="+")
        self.confirm_entry.bind("<KeyRelease>", self.validate_password, add="+")

        self.name_entry.bind("<Return>", lambda event: self.pass_entry.focus())
        self.pass_entry.bind("<Return>", lambda event: self.confirm_entry.focus())
        self.confirm_entry.bind("<Return>", lambda event: self.save_btn.invoke() if self.save_btn.cget('state') == 'normal' else None)

        # ── Password Rules Checklist ──────────────────────────────────────
        self.rules_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        self.rules_frame.pack(pady=(6, 0))
        
        self.rule_labels = {}
        rules = [("upper", "One uppercase letter"), ("lower", "One lowercase letter"),
                 ("number", "One number"), ("special", "One special character"),
                 ("match", "Passwords match")]
        
        for key, text in rules:
            lbl = ctk.CTkLabel(self.rules_frame, text="❌ " + text, font=("Segoe UI", 10), text_color="#757575", anchor="w")
            lbl.pack(fill="x", pady=0)
            self.rule_labels[key] = lbl

        # ── Error Label ───────────────────────────────────────────────────
        self.error_label = ctk.CTkLabel(self.card, text="", text_color="#757575", font=("Segoe UI", 11))
        self.error_label.pack(pady=(2, 2))

        # ── Save Button ───────────────────────────────────────────────────
        self.save_btn = ModernButton(
            self.card, text="SAVE & LAUNCH ➔", 
            font=("Segoe UI", 12, "bold"),
            height=42, width=280,
            fg_color="#1A1A1A", hover_color="#333333",
            state="disabled", text_color="white", corner_radius=10,
            command=self.on_save
        )
        self.save_btn.pack(pady=(0, 10))

    def validate_password(self, event=None):
        password = self.pass_entry.get()
        confirm = self.confirm_entry.get()
        
        has_upper = bool(re.search(r'[A-Z]', password))
        has_lower = bool(re.search(r'[a-z]', password))
        has_number = bool(re.search(r'\d', password))
        has_special = bool(re.search(r'[^A-Za-z0-9]', password))
        is_match = (password == confirm) and len(password) > 0
        
        # Update UI Ticks
        self._update_tick("upper", has_upper, "One uppercase letter")
        self._update_tick("lower", has_lower, "One lowercase letter")
        self._update_tick("number", has_number, "One number")
        self._update_tick("special", has_special, "One special character")
        self._update_tick("match", is_match, "Passwords match")
        
        # Enable/Disable Save button
        if all([has_upper, has_lower, has_number, has_special, is_match]):
            self.save_btn.configure(state="normal")
        else:
            self.save_btn.configure(state="disabled")

    def _update_tick(self, key, is_valid, text):
        if is_valid:
            self.rule_labels[key].configure(text="✅ " + text, text_color="#2E7D32")
        else:
            self.rule_labels[key].configure(text="❌ " + text, text_color="#757575")

    def on_save(self):
        admin_name = self.name_entry.get().strip()
        password = self.pass_entry.get().strip()
        
        if not admin_name:
            self.error_label.configure(text="Admin Name is required.")
            return

        try:
            SetupDatabase.save_setup_info(self.company, self.address, password, admin_name)
            self.controller.complete_setup()
        except Exception as e:
            self.error_label.configure(text=f"Error saving: {e}")

    def go_back(self):
        """Go back to the organization setup page."""
        self.controller.show_setup_wizard()


# ─────────────────────────────────────────────────────────────────────────────
#  Startup Splash Screen
# ─────────────────────────────────────────────────────────────────────────────
class SplashScreen(tk.Toplevel):
    """
    Full-screen branded splash shown while the app initialises.
    Auto-closes after ~2.5 s with a smooth fade-out.
    """
    _DOTS = ["   ", ".  ", ".. ", "..."]

    def __init__(self, parent):
        super().__init__(parent)
        self.overrideredirect(True)          # No title bar
        self.attributes("-topmost", True)

        # --- Full screen size ---
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{sw}x{sh}+0+0")
        self.configure(bg="#0D1B2A")

        # ── Background gradient canvas ──────────────────────────
        canvas = tk.Canvas(self, bg="#0D1B2A", highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        # Dark gradient via horizontal bands
        for i in range(sh):
            ratio = i / sh
            r = int(13  + ratio * (30  - 13))
            g = int(27  + ratio * (60  - 27))
            b = int(42  + ratio * (90  - 42))
            canvas.create_line(0, i, sw, i, fill=f"#{r:02x}{g:02x}{b:02x}")

        # ── Decorative accent bar at top ───────────────────────
        canvas.create_rectangle(0, 0, sw, 6, fill="#1976D2", outline="")

        # ── Cherry brand circle ────────────────────────────────
        cx, cy = sw // 2, sh // 2 - 80
        canvas.create_oval(cx-60, cy-60, cx+60, cy+60,
                           fill="#1565C0", outline="#42A5F5", width=2)
        canvas.create_text(cx, cy, text="🍒", font=("Segoe UI", 24, "bold"))

        # ── App title ──────────────────────────────────────────
        canvas.create_text(sw // 2, sh // 2 + 10,
                           text="Cherry Precision Products",
                           font=("Segoe UI", 24, "bold"),
                           fill="white")
        canvas.create_text(sw // 2, sh // 2 + 56,
                           text="Air Gauge  •  SPC System  •  v2.0",
                           font=("Segoe UI", 13),
                           fill="#90CAF9")

        # Divider line
        canvas.create_line(sw // 2 - 200, sh // 2 + 80,
                           sw // 2 + 200, sh // 2 + 80,
                           fill="#1976D2", width=1)

        # ── Loading dots label ─────────────────────────────────
        self._dot_label = canvas.create_text(
            sw // 2, sh // 2 + 110,
            text="Loading   ",
            font=("Segoe UI", 13),
            fill="#64B5F6"
        )
        self._canvas   = canvas
        self._dot_idx  = 0
        self._dot_job  = None
        self._fade_job = None

        # ── Progress bar (animated) ────────────────────────────
        bar_y   = sh // 2 + 145
        bar_w   = 360
        bar_x   = sw // 2 - bar_w // 2
        bar_h   = 6
        canvas.create_rectangle(bar_x, bar_y,
                                 bar_x + bar_w, bar_y + bar_h,
                                 fill="#1A2E40", outline="")
        self._progress_rect = canvas.create_rectangle(
            bar_x, bar_y, bar_x, bar_y + bar_h,
            fill="#1976D2", outline=""
        )
        self._bar_x    = bar_x
        self._bar_w    = bar_w
        self._bar_y    = bar_y
        self._bar_h    = bar_h
        self._progress = 0.0

        # ── Copyright footer ───────────────────────────────────
        canvas.create_text(sw // 2, sh - 30,
                           text="© 2025 Cherry Precision Products. All rights reserved.",
                           font=("Segoe UI", 9),
                           fill="#37474F")

        # Start animations
        self._animate_dots()
        self._animate_progress()

    # ── Dot animation ──────────────────────────────────────────
    def _animate_dots(self):
        if not self.winfo_exists():
            return
        self._dot_idx = (self._dot_idx + 1) % len(self._DOTS)
        try:
            self._canvas.itemconfig(
                self._dot_label,
                text=f"Loading{self._DOTS[self._dot_idx]}"
            )
        except Exception:
            return
        self._dot_job = self.after(350, self._animate_dots)

    # ── Progress bar animation ─────────────────────────────────
    def _animate_progress(self):
        if not self.winfo_exists():
            return
        if self._progress < 1.0:
            self._progress = min(self._progress + 0.008, 1.0)
            filled_w = int(self._bar_w * self._progress)
            try:
                self._canvas.coords(
                    self._progress_rect,
                    self._bar_x, self._bar_y,
                    self._bar_x + filled_w, self._bar_y + self._bar_h
                )
                # Colour shift: blue → green as it fills
                r = int(25  + self._progress * 0)
                g = int(118 + self._progress * (168 - 118))
                b = int(210 + self._progress * (107 - 210))
                self._canvas.itemconfig(
                    self._progress_rect, fill=f"#{r:02x}{g:02x}{b:02x}"
                )
            except Exception:
                return
            self.after(18, self._animate_progress)

    # ── Real-progress update (driven by background preload thread) ─
    def _set_real_progress(self, fraction):
        """
        Advance the progress bar to reflect actual background-task
        completion.  fraction is 0.0 – 1.0.  The bar only moves
        forward, never backward.  Called from the main thread via
        app.after(0, ...) from the worker thread.
        """
        if not self.winfo_exists():
            return
        self._progress = max(self._progress, min(fraction, 1.0))
        filled_w = int(self._bar_w * self._progress)
        try:
            self._canvas.coords(
                self._progress_rect,
                self._bar_x, self._bar_y,
                self._bar_x + filled_w, self._bar_y + self._bar_h
            )
            r = int(25  + self._progress * 0)
            g = int(118 + self._progress * (168 - 118))
            b = int(210 + self._progress * (107 - 210))
            self._canvas.itemconfig(
                self._progress_rect, fill=f"#{r:02x}{g:02x}{b:02x}")
        except Exception:
            pass

    def set_status(self, text):
        """Replace the animated loading dots with a real status string."""
        if not self.winfo_exists():
            return
        try:
            self._canvas.itemconfig(self._dot_label, text=text)
        except Exception:
            pass

    # ── Fade-out and destroy ───────────────────────────────────
    def fade_out(self, alpha=1.0, on_done=None):
        if not self.winfo_exists():
            if on_done:
                on_done()
            return
        if alpha > 0:
            self.attributes("-alpha", alpha)
            self.after(20, lambda: self.fade_out(alpha - 0.06, on_done))
        else:
            # Cancel pending jobs
            for job_attr in ("_dot_job", "_fade_job"):
                job = getattr(self, job_attr, None)
                if job:
                    try:
                        self.after_cancel(job)
                    except Exception:
                        pass
            try:
                self.destroy()
            except Exception:
                pass
            if on_done:
                on_done()


class CherryApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # ── Set maximised state FIRST, then hide the window ────────────
        # Critical order: state("zoomed") must be called before withdraw().
        # The old approach scheduled maximize via self.after(200, …) which
        # briefly deiconified the window 200 ms after mainloop started,
        # causing the 1-second login-page flash the user reported.
        try:
            self.state("zoomed")
        except Exception:
            try:
                sw = self.winfo_screenwidth()
                sh = self.winfo_screenheight()
                self.geometry(f"{sw}x{sh}+0+0")
            except Exception:
                self.geometry("1250x720")
        self.withdraw()   # ← hide AFTER state is set — zero flash

        # ---------------- Window setup ----------------
        self.title("Cherry Precision Product – Air Gauge System")
        self.minsize(1100, 650)
        self.after(1000, self._check_streaming_timeout)

        # ---------------- Force Light Theme ----------------
        ctk.set_appearance_mode("light")

        # Global TTK styling to prevent native blue selection highlighting
        style = ttk.Style()
        style.map('TCombobox',
                  selectbackground=[('readonly', 'white'), ('focus', 'white'), ('active', 'white')],
                  selectforeground=[('readonly', '#1e293b'), ('focus', '#1e293b'), ('active', '#1e293b')])
        
        # Prevent the dropdown list menu itself from using blue selection
        self.option_add('*TCombobox*Listbox.selectBackground', '#f1f5f9')
        self.option_add('*TCombobox*Listbox.selectForeground', '#1e293b')

        # ── Universal thin purple scrollbar design ─────────────────────────
        # Registers a global ttk style so every ttk.Scrollbar in the app
        # gets the same slim purple-line look without needing per-widget changes.
        try:
            style.theme_use("default")
        except Exception:
            pass
            
        # Hide standard scrollbar arrows to make it look modern
        style.layout("Vertical.TScrollbar",
                     [('Vertical.Scrollbar.trough',
                       {'children': [('Vertical.Scrollbar.thumb',
                                      {'expand': '1', 'sticky': 'nswe'})],
                        'sticky': 'ns'})])
        style.layout("Horizontal.TScrollbar",
                     [('Horizontal.Scrollbar.trough',
                       {'children': [('Horizontal.Scrollbar.thumb',
                                      {'expand': '1', 'sticky': 'nswe'})],
                        'sticky': 'we'})])
        style.layout("PurpleThin.Vertical.TScrollbar", style.layout("Vertical.TScrollbar"))
        style.layout("PurpleThin.Horizontal.TScrollbar", style.layout("Horizontal.TScrollbar"))

        # Vertical — slim purple thumb, transparent trough
        style.configure("PurpleThin.Vertical.TScrollbar",
                        gripcount=0,
                        troughcolor="#f3f0ff",
                        background="#a78bfa",
                        bordercolor="#f3f0ff",
                        arrowcolor="#a78bfa",
                        relief="flat",
                        width=6)
        style.map("PurpleThin.Vertical.TScrollbar",
                  background=[("active", "#7c3aed"), ("pressed", "#6d28d9")])
        # Horizontal — same purple thumb, slim height
        style.configure("PurpleThin.Horizontal.TScrollbar",
                        gripcount=0,
                        troughcolor="#f3f0ff",
                        background="#a78bfa",
                        bordercolor="#f3f0ff",
                        arrowcolor="#a78bfa",
                        relief="flat",
                        width=6)
        style.map("PurpleThin.Horizontal.TScrollbar",
                  background=[("active", "#7c3aed"), ("pressed", "#6d28d9")])
        # Also override the bare TScrollbar defaults so any unstyled scrollbar
        # created with ttk.Scrollbar() picks up the same purple look.
        style.configure("Vertical.TScrollbar",
                        gripcount=0,
                        troughcolor="#f3f0ff",
                        background="#a78bfa",
                        bordercolor="#f3f0ff",
                        arrowcolor="#a78bfa",
                        relief="flat",
                        width=6)
        style.map("Vertical.TScrollbar",
                  background=[("active", "#7c3aed"), ("pressed", "#6d28d9")])
        style.configure("Horizontal.TScrollbar",
                        gripcount=0,
                        troughcolor="#f3f0ff",
                        background="#a78bfa",
                        bordercolor="#f3f0ff",
                        arrowcolor="#a78bfa",
                        relief="flat",
                        width=6)
        style.map("Horizontal.TScrollbar",
                  background=[("active", "#7c3aed"), ("pressed", "#6d28d9")])

        # ---------------- App state ----------------
        self.active_page = None
        self.sidebar_user_visible = False
        self.run_chat_active = False

        # ---------------- Global Click Handler ----------------
        def _on_global_click(event):
            try:
                w = event.widget
                for page_attr in ["report_page", "usb_data_page", "usb_page", "live_data_page"]:
                    page = getattr(self, page_attr, None)
                    if page and page.winfo_ismapped():
                        sheet = getattr(page, "sheet", None)
                        if sheet:
                            # check if click is inside the sheet
                            curr = w
                            while curr:
                                if curr == sheet: return
                                try:
                                    curr = curr.master
                                except:
                                    break
                            # Clicked outside!
                            sheet.deselect("all")
                            if hasattr(page, "_redraw_highlights"):
                                page.after(10, page._redraw_highlights)
                        break
            except Exception: pass
            
        self.bind("<Button-1>", _on_global_click, add="+")

        self._closing = False

        self.component_page = None
        self.runchat_page = None
        self.bg_resize_job = None  # For debouncing

        # --- Graceful shutdown binding ---
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

        # ---------------- Core systems ----------------
        self.data_manager = DataManager()
        self.data_queue = queue.Queue()
        self.rssi_queue = queue.Queue(maxsize=5)  # Only keep latest RSSI readings


        # ---------------- Setup Check ----------------
        # ---------------- Setup Check ----------------
        if not SetupDatabase.is_setup_complete():
            # Step 1: Installer Login
            self.show_installer_login()
        else:
            # Step 2: Normal Admin Login
            self.show_admin_login()

    def show_installer_login(self):
        """Show the Installer Login Page (Hardcoded)."""
        if hasattr(self, "license_verify"):
            self.license_verify.pack_forget()
            self.license_verify.destroy()
            
        self.installer_login = InstallerLoginPage(self, self)
        self.installer_login.pack(fill="both", expand=True)

    def show_license_verification(self):
        """Step 2: Show License Verification Page."""
        if hasattr(self, "installer_login"):
            self.installer_login.pack_forget()
            self.installer_login.destroy()
        if hasattr(self, "setup_page"):
            self.setup_page.pack_forget()
            self.setup_page.destroy()
        
        self.license_verify = LicenseVerificationPage(self, self)
        self.license_verify.pack(fill="both", expand=True)

    def show_setup_wizard(self):
        """Called after successful license verification. Now shows Organization Details."""
        if hasattr(self, "license_verify"):
            self.license_verify.pack_forget()
            self.license_verify.destroy()
        if hasattr(self, "admin_setup"):
            self.admin_setup.pack_forget()
            self.admin_setup.destroy()
        
        self.setup_page = OrganizationSetupPage(self, self)
        self.setup_page.pack(fill="both", expand=True)

    def show_admin_setup(self, company, address):
        """Transition from Organization details to Admin details."""
        if hasattr(self, "setup_page"):
            self.setup_page.pack_forget()
            self.setup_page.destroy()
        
        self.admin_setup = AdminSetupPage(self, self, company, address)
        self.admin_setup.pack(fill="both", expand=True)

    def complete_setup(self):
        """Called when admin setup is done."""
        if hasattr(self, "admin_setup"):
            self.admin_setup.pack_forget()
            self.admin_setup.destroy()
        self.init_main_ui()

    def show_admin_login(self):
        """Show the Admin Login Page (DB-based)."""
        self.admin_login = AdminLoginPage(self, self)
        self.admin_login.pack(fill="both", expand=True)

    def start_setup_from_login(self):
        """Called when user clicks CREATE ACCOUNT on the login page.
        Destroys the login page and starts the installer/setup wizard flow."""
        if hasattr(self, "admin_login"):
            self.admin_login.pack_forget()
            self.admin_login.destroy()
        self.show_installer_login()

    def complete_login(self):
        """Called by AdminLoginPage on success."""
        if hasattr(self, "admin_login"):
            self.admin_login.pack_forget()
            self.admin_login.destroy()
        self.init_main_ui()

    def destroy(self):
        """Graceful shutdown: stop all recurring timers before destroying."""
        self._closing = True
        super().destroy()

    def init_main_ui(self):
        """Initialize the main application UI."""
        # Load component setup data (shared across pages for tolerance lookups)
        self.comp_json = self._load_comp_json()

        # ---------------- UI creation ----------------
        self.configure(fg_color="#F4F6F8")
        self.create_header()
        self.create_content_area()
        self.create_sidebar()
        
        self.sidebar_user_visible = True

        # ---------------- Resize optimization ----------------
        self._install_resize_throttle()

        # ---------------- Live data loop ----------------
        self.after(10, self.update_live_data)

        # ---------------- Pages ----------------
        self.live_data_page = LiveDataPage(self.content_frame, self)
        self.live_data_page.pack(fill="both", expand=True)
        self.live_data_page.pack_forget()  # hidden initially

        # ---------------- Home Page (default) ----------------
        self.home_page = HomePage(self.content_frame, self)
        self.home_page.pack(fill="both", expand=True)
        # Mark Home as active in sidebar after sidebar is ready
        self.after(50, lambda: self._sidebar_nav(lambda: None, "home"))

        # ---------------- Global Keyboard ----------------
        try:
            self.bind("<BackSpace>", self.global_go_back)
        except Exception:
            pass

    # ─────────────────────────────────────────────────────────────────
    #  ZERO-BLINK PAGE SWAP HELPERS
    # ─────────────────────────────────────────────────────────────────
    def _smooth_swap(self, new_widget):
        """Pack new_widget FIRST, then forget all other children.
        This guarantees there is never an empty frame visible (zero-blink)."""
        # 1. Pack the new widget immediately (it appears on top of the old ones)
        new_widget.pack(fill="both", expand=True)
        # 2. Now safely remove everything else
        for child in self.content_frame.winfo_children():
            if child is not new_widget:
                try:
                    child.pack_forget()
                except Exception:
                    pass

    # ─────────────────────────────────────────────────────────────────
    #  PAGE-SWITCH OVERLAY  –  prevents the white-flash between pages
    # ─────────────────────────────────────────────────────────────────
    def _switch_page_with_overlay(self, load_fn, delay_ms=50, manual_dismiss=False,
                                    page_attr=None):
        # ── 1. Smart Cache Bypass ────────────────────────────────────
        # If the page already exists, swap instantly with zero blink
        if page_attr is not None:
            existing = getattr(self, page_attr, None)
            if existing is not None and hasattr(existing, "winfo_exists"):
                try:
                    if existing.winfo_exists():
                        load_fn()
                        return
                except Exception:
                    pass

        # ── 2. Smooth Transition Overlay ───────────────────
        # Only shown for FIRST-TIME page creation (which takes time)
        overlay = ctk.CTkFrame(self, fg_color="#F5F7FA", corner_radius=0)
        overlay.place(in_=self.content_frame, relwidth=1, relheight=1, relx=0, rely=0)
        overlay.lift()
        
        lbl = ctk.CTkLabel(overlay, text="Loading...", font=("Segoe UI", 24, "bold"), text_color="#94a3b8")
        lbl.place(relx=0.5, rely=0.5, anchor="center")
        
        # Force overlay to render before page construction begins
        overlay.update_idletasks()
        
        def _do_load():
            try:
                load_fn()
            except Exception as e:
                print("Page load error:", e)
            finally:
                # Let the new page settle under the overlay
                try:
                    self.content_frame.update_idletasks()
                except Exception:
                    pass

                def _dismiss():
                    try:
                        if overlay.winfo_exists():
                            overlay.destroy()
                    except Exception:
                        pass

                if manual_dismiss:
                    self._dismiss_overlay_callback = _dismiss
                else:
                    self.after(40, _dismiss)
                    
        self.after(delay_ms, _do_load)

    def get_cached_logo(self, size=(144, 40)):
        if not hasattr(self, "_logo_cache"):
            self._logo_cache = {}
        if size in self._logo_cache:
            return self._logo_cache[size]
        
        try:
            cached_pil = getattr(self, "_cached_logo_image", None)
            if cached_pil is not None:
                pil_img = cached_pil
            else:
                logo_path = resource_path("settings/cherry_full_logo.png")
                pil_img = Image.open(logo_path)
            
            # Create a copy so we don't resize the original cached image in place
            pil_img = pil_img.copy()
            pil_img = pil_img.resize(size, Image.Resampling.LANCZOS)
            pil_img = add_corners(pil_img, 10)
            logo_img = ctk.CTkImage(pil_img, size=size)
            self._logo_cache[size] = logo_img
            return logo_img
        except Exception as e:
            print("Error loading cached logo:", e)
            return None

    def _load_comp_json(self):
        """Load component setup JSON from SQLite for tolerance lookups (3-level: ag->ch->dv)."""
        try:
            conn = sqlite3.connect(data_path("component_setup.db"))
            cursor = conn.cursor()
            comp_map = {}
            try:
                cursor.execute("SELECT airgauge_id, channel, drawing_value, properties FROM component_setup")
                rows = cursor.fetchall()
                for ag_id, ch, dv, props_str in rows:
                    if ag_id not in comp_map: comp_map[ag_id] = {}
                    if ch not in comp_map[ag_id]: comp_map[ag_id][ch] = {}
                    try: comp_map[ag_id][ch][dv] = json.loads(props_str)
                    except: comp_map[ag_id][ch][dv] = {}
            except sqlite3.OperationalError:
                cursor.execute("SELECT airgauge_id, channel, properties FROM component_setup")
                rows = cursor.fetchall()
                for ag_id, ch, props_str in rows:
                    if ag_id not in comp_map: comp_map[ag_id] = {}
                    if ch not in comp_map[ag_id]: comp_map[ag_id][ch] = {}
                    try:
                        p = json.loads(props_str)
                        dv = p.get("drawing_value", "DEFAULT")
                        comp_map[ag_id][ch][dv] = p
                    except: pass
            conn.close()
            return comp_map
        except Exception:
            return {}

    def global_go_back(self, event=None):
        """Global handler for Backspace key."""
        # 1. Focus check: don't navigate if typing in any entry/text widget
        focused = self.focus_get()
        if isinstance(focused, (ctk.CTkEntry, tk.Entry, tk.Text, ctk.CTkTextbox)):
            return
        
        # Also check internal tk.Entry if ctk wrapper focus isn't direct
        try:
            # Some ctk widgets have internal names that focus_get returns
            if "entry" in str(focused).lower() or "text" in str(focused).lower():
                return
        except:
            pass

        # 2. delegate to currently visible page in content_frame
        for widget in self.content_frame.winfo_children():
            if widget.winfo_viewable() and hasattr(widget, "go_back"):
                # Call the page's back logic
                widget.go_back(event)
                return


    def _install_resize_throttle(self):
        """
        Call once in App.__init__ after creating UI.
        Debounces <Configure> events so heavy widgets update only after resize stops.
        """
        # small token to schedule final update
        self._resize_after_id = None
        # choose debounce delay in ms (120–200 is a good compromise)
        self._resize_debounce_ms = 200

        def _on_configure(event):
            # cancel previous schedule
            if self._resize_after_id:
                try: self.after_cancel(self._resize_after_id)
                except: pass
            # schedule final resize
            self._resize_after_id = self.after(self._resize_debounce_ms, self._do_final_resize)

        def _do_final_resize():
            try:
                if getattr(self, '_closing', False) or not self.winfo_exists():
                    return
            except Exception:
                return
            self._resize_after_id = None
            try:
                # --- SIDEBAR AUTO-COLLAPSE on narrow windows ---
                try:
                    win_w = self.winfo_width()
                    if hasattr(self, "sidebar") and hasattr(self, "sidebar_buttons"):
                        is_collapsed = getattr(self, "sidebar_collapsed", False)
                        if win_w < 900 and not is_collapsed:
                            self.sidebar_collapsed = True
                            self.sidebar.configure(width=76)
                            if hasattr(self, "hamburger_btn"):
                                self.hamburger_btn.collapse()
                            for btn in self.sidebar_buttons.values():
                                btn.collapse()
                        elif win_w >= 900 and is_collapsed and not getattr(self, '_user_collapsed_sidebar', False):
                            self.sidebar_collapsed = False
                            self.sidebar.configure(width=240)
                            if hasattr(self, "hamburger_btn"):
                                self.hamburger_btn.expand()
                            for btn in self.sidebar_buttons.values():
                                btn.expand()
                except Exception:
                    pass

                # If you have a content_frame where pages are placed
                if hasattr(self, "content_frame"):
                    
                    # --- DYNAMIC BACKGROUND RESIZE ---
                    try:
                        if hasattr(self, "bg_pil_original") and hasattr(self, "bg_label"):
                            w = self.content_frame.winfo_width()
                            h = self.content_frame.winfo_height()
                            
                            # Skip resize if dimensions unchanged (avoid redundant work)
                            if w > 10 and h > 10 and (w, h) != getattr(self, '_last_bg_size', None):
                                self._last_bg_size = (w, h)
                                # NEAREST is ~10x faster than BILINEAR, imperceptible on a bg image
                                new_img = self.bg_pil_original.resize((w, h), Image.Resampling.NEAREST)
                                new_ctk_img = ctk.CTkImage(new_img, size=(w, h))
                                
                                self.bg_label.configure(image=new_ctk_img)
                                self.bg_label.image = new_ctk_img  # keep reference
                    except Exception as e:
                        print(f"Resize bg error: {e}")

                    # if current child has a refresh method, call it (optional)
                    cur = None
                    try:
                        children = self.content_frame.winfo_children()
                        if children:
                            cur = children[-1]
                    except:
                        cur = None
                    # If the current page implements on_parent_resized(), call it
                    try:
                        if cur and hasattr(cur, "on_parent_resized"):
                            cur.on_parent_resized()
                    except:
                        pass
            except Exception:
                pass

        # bind to configure on the root window
        try:
            self.bind("<Configure>", _on_configure)
        except Exception:
            pass

        # store helpers so ReportPage could call them if needed
        self._do_final_resize = _do_final_resize

       
    def load_operator_list(self):
        """Show full Operator Manager page."""
        self._switch_page_with_overlay(self._do_load_operator_list,
                                       page_attr="operator_page")

    def _do_load_operator_list(self):
        if hasattr(self, "operator_page") and getattr(self, "operator_page", None) and self.operator_page.winfo_exists():
            pass
        else:
            self.operator_page = OperatorManagerPage(self.content_frame, self)
        self._smooth_swap(self.operator_page)
        self.status_label.configure(text="Operator Manager loaded ✅")

    def load_customer_master(self):
        """Show the Customer Master page."""
        self._switch_page_with_overlay(self._do_load_customer_master,
                                       page_attr="customer_page")

    def _do_load_customer_master(self):
        if not (hasattr(self, "customer_page") and self.customer_page.winfo_exists()):
            self.customer_page = CustomerMasterPage(self.content_frame, self)
        self._smooth_swap(self.customer_page)
        try:
            self.status_label.configure(text="Customer Master loaded ✅")
        except Exception:
            pass
    def on_closing(self):
        """Handle application shutdown gracefully without throwing bgerrors."""
        if getattr(self, 'serial_conn', None) is not None:
            from tkinter import messagebox
            messagebox.showwarning(
                "Master Connected",
                "Please disconnect the Master device before closing the software."
            )
            return
            
        self._closing = True
        try:
            if hasattr(self, 'serial_conn') and self.serial_conn:
                self.serial_conn.close()
        except Exception:
            pass
        # Cancel all pending scheduled after callbacks
        try:
            for after_id in self.tk.call('after', 'info'):
                try:
                    self.after_cancel(after_id)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            self.quit()
            self.destroy()
        except Exception:
            pass

    def update_live_data(self):
        """Continuously read parsed data from queue and update DataManager."""
        try:
            if getattr(self, '_closing', False) or not self.winfo_exists():
                return
        except Exception:
            return
        # Process up to 20 items per tick; 80 ms gives smooth UI without queue buildup
        count = 0
        while not self.data_queue.empty() and count < 20:
            try:
                parsed = self.data_queue.get_nowait()
            except Exception:
                break
            self.data_manager.add_parsed(parsed)
            count += 1
        
        self.after(80, self.update_live_data)


    def verify_password(self):
        """Show professional password overlay with smooth fade-in and fade-out animations."""
        # --- Create overlay window (dark background) ---
        overlay = ctk.CTkToplevel(self)
        scale = self._get_window_scaling()
        w = int(self.winfo_width() / scale)
        h = int(self.winfo_height() / scale)
        x = int(self.winfo_rootx() / scale)
        y = int(self.winfo_rooty() / scale)
        overlay.geometry(f"{w}x{h}+{x}+{y}")
        overlay.overrideredirect(True)
        overlay.configure(fg_color="black")
        overlay.attributes("-alpha", 0.95) # instantly fully black backdrop to prevent Windows DWM lag
        overlay.grab_set()

        # --- Center white frame ---
        box_width = 360
        box_height = 220

        # --- Center shadow frame (drop shadow) ---
        shadow = ctk.CTkFrame(overlay, fg_color="#101010", corner_radius=16, border_width=0)
        shadow.place(relx=0.5, rely=0.5, anchor="center", x=4, y=4)
        shadow.pack_propagate(False)
        shadow.configure(width=box_width, height=box_height)

        box = ctk.CTkFrame(overlay, fg_color="#FFFFFF", corner_radius=16)
        box.place(relx=0.5, rely=0.5, anchor="center")
        box.pack_propagate(False)
        box.configure(width=box_width, height=box_height)

        # --- Title and labels ---
        title = ctk.CTkLabel(box, text="Admin Authorization Required",
                             font=("Segoe UI", 16, "bold"), text_color="black")
        title.pack(pady=(22, 2))

        subtitle = ctk.CTkLabel(box, text="Enter password to access AirGauge Setup.",
                                font=("Segoe UI", 12), text_color="#555555")
        subtitle.pack(pady=(0, 10))

        # --- Custom Styled Password Entry directly on Box with Key Icon ---
        pwd_entry = ctk.CTkEntry(
            box,
            show="*",
            width=280,
            height=36,
            corner_radius=8,
            border_width=1,
            border_color="#CCCCCC",
            fg_color="#FFFFFF",
            text_color="black",
            placeholder_text="",
            font=("Segoe UI", 15)
        )
        pwd_entry.pack(pady=(10, 2))

        # Shift text inside entry to make room for eye button (right)
        try:
            pwd_entry._entry.configure(padx=8)
        except Exception:
            pass

        # Toggle password visibility helper
        self._show_pwd_setup = False
        def toggle_pwd():
            self._show_pwd_setup = not self._show_pwd_setup
            if self._show_pwd_setup:
                pwd_entry.configure(show="")
                eye_btn.configure(text="👁")
            else:
                pwd_entry.configure(show="*")
                eye_btn.configure(text="🔒")

        eye_btn = ctk.CTkButton(
            pwd_entry,
            text="🔒",
            width=22,
            height=22,
            corner_radius=11,
            fg_color="transparent",
            hover_color="#EEEEEE",
            text_color="#666666",
            font=("Segoe UI", 11),
            command=toggle_pwd
        )
        eye_btn.place(relx=1.0, rely=0.5, x=-10, anchor="e")

        def on_focus_in(event):
            pwd_entry.configure(border_color="black")
        def on_focus_out(event):
            pwd_entry.configure(border_color="#CCCCCC")
        pwd_entry.bind("<FocusIn>", on_focus_in)
        pwd_entry.bind("<FocusOut>", on_focus_out)

        status_lbl = ctk.CTkLabel(box, text="", text_color="red", font=("Segoe UI", 11), height=14)
        status_lbl.pack(pady=(2, 2))

        def fade_out_overlay():
            overlay.destroy()

        # --- Button Actions ---
        def check_pass():
            input_val = pwd_entry.get().strip()
            stored_pass = SetupDatabase.get_admin_password()
            if input_val in (stored_pass, "cherry@service", "cherryservice"):
                fade_out_overlay()
                self.load_machine_setup()
                self.status_label.configure(text="AirGauge Setup unlocked ✅")
            else:
                status_lbl.configure(text="Incorrect password ❌")
                pwd_entry.delete(0, "end")

        def cancel_login():
            fade_out_overlay()
            self.status_label.configure(text="Access cancelled")

        # --- Black & Small Submit Button ---
        submit_btn = ModernButton(
            box,
            text="✓ Submit",
            width=120,
            height=32,
            fg_color="black",
            hover_color="#333333",
            text_color="white",
            corner_radius=16,
            font=("Segoe UI", 12, "bold"),
            command=check_pass
        )
        submit_btn.pack(pady=(12, 15))

        # --- Circular Overlapping Close Button ---
        close_btn = ctk.CTkButton(
            box,
            text="✕",
            width=24,
            height=24,
            corner_radius=12,
            fg_color="black",
            hover_color="#333333",
            text_color="white",
            bg_color="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            command=cancel_login
        )
        close_btn.place(x=box_width - 15, y=15, anchor="ne")

        pwd_entry.bind("<Return>", lambda event: check_pass())
        pwd_entry.focus()


    def verify_settings_password(self):
        """Show professional password overlay with smooth fade-in and fade-out animations."""
        # --- Create overlay window (dark background) ---
        overlay = ctk.CTkToplevel(self)
        scale = self._get_window_scaling()
        w = int(self.winfo_width() / scale)
        h = int(self.winfo_height() / scale)
        x = int(self.winfo_rootx() / scale)
        y = int(self.winfo_rooty() / scale)
        overlay.geometry(f"{w}x{h}+{x}+{y}")
        overlay.overrideredirect(True)
        overlay.configure(fg_color="black")
        overlay.attributes("-alpha", 0.95) # instantly fully black backdrop to prevent Windows DWM lag
        overlay.grab_set()

        # --- Center white frame ---
        box_width = 360
        box_height = 220

        # --- Center shadow frame (drop shadow) ---
        shadow = ctk.CTkFrame(overlay, fg_color="#101010", corner_radius=16, border_width=0)
        shadow.place(relx=0.5, rely=0.5, anchor="center", x=4, y=4)
        shadow.pack_propagate(False)
        shadow.configure(width=box_width, height=box_height)

        box = ctk.CTkFrame(overlay, fg_color="#FFFFFF", corner_radius=16)
        box.place(relx=0.5, rely=0.5, anchor="center")
        box.pack_propagate(False)
        box.configure(width=box_width, height=box_height)

        # --- Title and labels ---
        title = ctk.CTkLabel(box, text="Admin Authorization Required",
                             font=("Segoe UI", 16, "bold"), text_color="black")
        title.pack(pady=(22, 2))

        subtitle = ctk.CTkLabel(box, text="Enter password to modify system settings.",
                                font=("Segoe UI", 12), text_color="#555555")
        subtitle.pack(pady=(0, 10))

        # --- Custom Styled Password Entry directly on Box with Key Icon ---
        pwd_entry = ctk.CTkEntry(
            box,
            show="*",
            width=280,
            height=36,
            corner_radius=8,
            border_width=1,
            border_color="#CCCCCC",
            fg_color="#FFFFFF",
            text_color="black",
            placeholder_text="",
            font=("Segoe UI", 15)
        )
        pwd_entry.pack(pady=(10, 2))

        # Shift text inside entry to make room for eye button (right)
        try:
            pwd_entry._entry.configure(padx=8)
        except Exception:
            pass

        # Toggle password visibility helper
        self._show_pwd_settings = False
        def toggle_pwd():
            self._show_pwd_settings = not self._show_pwd_settings
            if self._show_pwd_settings:
                pwd_entry.configure(show="")
                eye_btn.configure(text="👁")
            else:
                pwd_entry.configure(show="*")
                eye_btn.configure(text="🔒")

        eye_btn = ctk.CTkButton(
            pwd_entry,
            text="🔒",
            width=22,
            height=22,
            corner_radius=11,
            fg_color="transparent",
            hover_color="#EEEEEE",
            text_color="#666666",
            font=("Segoe UI", 11),
            command=toggle_pwd
        )
        eye_btn.place(relx=1.0, rely=0.5, x=-10, anchor="e")

        def on_focus_in(event):
            pwd_entry.configure(border_color="black")
        def on_focus_out(event):
            pwd_entry.configure(border_color="#CCCCCC")
        pwd_entry.bind("<FocusIn>", on_focus_in)
        pwd_entry.bind("<FocusOut>", on_focus_out)

        status_lbl = ctk.CTkLabel(box, text="", text_color="red", font=("Segoe UI", 11), height=14)
        status_lbl.pack(pady=(2, 2))

        def fade_out_overlay():
            overlay.destroy()

        # --- Button Actions ---
        def check_pass():
            input_val = pwd_entry.get().strip()
            admin_pass = SetupDatabase.get_admin_password()
            if input_val in (admin_pass, "cherry@service", "cherryservice"):
                fade_out_overlay()
                self.load_settings_page()
                self.status_label.configure(text="Settings unlocked ✅")
            else:
                status_lbl.configure(text="Incorrect password ❌")
                pwd_entry.delete(0, "end")

        def cancel_login():
            fade_out_overlay()
            self.status_label.configure(text="Access cancelled")

        # --- Black & Small Submit Button ---
        submit_btn = ModernButton(
            box,
            text="✓ Submit",
            width=120,
            height=32,
            fg_color="black",
            hover_color="#333333",
            text_color="white",
            corner_radius=16,
            font=("Segoe UI", 12, "bold"),
            command=check_pass
        )
        submit_btn.pack(pady=(12, 15))

        # --- Circular Overlapping Close Button ---
        close_btn = ctk.CTkButton(
            box,
            text="✕",
            width=24,
            height=24,
            corner_radius=12,
            fg_color="black",
            hover_color="#333333",
            text_color="white",
            bg_color="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            command=cancel_login
        )
        close_btn.place(x=box_width - 15, y=15, anchor="ne")

        pwd_entry.bind("<Return>", lambda event: check_pass())
        pwd_entry.focus()
        
    def load_settings_page(self):
        """Show the Settings Page (called after password verification)."""
        self._switch_page_with_overlay(self._do_load_settings_page,
                                       page_attr="settings_page")

    def _do_load_settings_page(self):
        if not (hasattr(self, "settings_page") and self.settings_page.winfo_exists()):
            self.settings_page = SettingsPage(self.content_frame, self)
        self._smooth_swap(self.settings_page)
        self.status_label.configure(text="Settings Page opened ✅")

    def load_process_master(self):
        """Show the Process Master page."""
        self._switch_page_with_overlay(self._do_load_process_master,
                                       page_attr="process_page")

    def _do_load_process_master(self):
        if not (hasattr(self, "process_page") and self.process_page.winfo_exists()):
            self.process_page = ProcessMasterPage(self.content_frame, self)
        self._smooth_swap(self.process_page)
        try:
            self.status_label.configure(text="Process Master loaded ✅")
        except Exception:
            pass

    def load_item_master(self):
        """Show the Item Master page."""
        self._switch_page_with_overlay(self._do_load_item_master,
                                       page_attr="item_page")

    def _do_load_item_master(self):
        if not (hasattr(self, "item_page") and self.item_page.winfo_exists()):
            self.item_page = ItemMasterPage(self.content_frame, self)
        self._smooth_swap(self.item_page)
        try:
            self.status_label.configure(text="Item Master loaded ✅")
        except Exception:
            pass

    def load_settings(self):
        """Show the Settings page."""
        self._switch_page_with_overlay(self._do_load_settings_page,
                                       page_attr="settings_page")

    def load_machine_master(self):
        """Show the Machine Master Page."""
        self._switch_page_with_overlay(self._do_load_machine_master,
                                       page_attr="machine_page")

    def _do_load_machine_master(self):
        if not (hasattr(self, "machine_page") and self.machine_page.winfo_exists()):
            self.machine_page = MachineMasterPage(self.content_frame, self)
        self._smooth_swap(self.machine_page)
        try:
            self.status_label.configure(text="Machine Master loaded ✅")
        except Exception:
            pass

    def load_machine_setup(self):
        """Show the Machine Setup Page after password success."""
        self._switch_page_with_overlay(self._do_load_machine_setup)

    def _do_load_machine_setup(self):
        self.machine_setup_page = MachineSetupPage(self.content_frame, self)
        self._smooth_swap(self.machine_setup_page)

    def load_component_setup(self):
        self._switch_page_with_overlay(self._do_load_component_setup)

    def _do_load_component_setup(self):
        self.component_page = ComponentSetupPage(self.content_frame, self)
        self._smooth_swap(self.component_page)

    def load_shift_time_setup(self):
        self._switch_page_with_overlay(self._do_load_shift_time_setup)

    def _do_load_shift_time_setup(self):
        self.shift_time_page = ShiftTimePage(self.content_frame, self)
        self._smooth_swap(self.shift_time_page)
       
    def load_home(self):
        """Show the Home page (welcome image). Default page after login."""
        self._switch_page_with_overlay(self._do_load_home,
                                       page_attr="home_page")

    def _do_load_home(self):
        if hasattr(self, "runchat_page") and hasattr(self.runchat_page, "on_hide"):
            try:
                self.runchat_page.on_hide()
            except Exception:
                pass
        if not (hasattr(self, "home_page") and self.home_page.winfo_exists()):
            self.home_page = HomePage(self.content_frame, self)
        self._smooth_swap(self.home_page)
        self.active_page = "Home"

    def load_run_chat(self):
        """Show the RunChat page and enable live updates only while visible."""
        self._switch_page_with_overlay(self._do_load_run_chat,
                                       page_attr="runchat_page")

    def _do_load_run_chat(self):
        # 1️⃣ Pause LiveData updates
        if hasattr(self, "live_data_page") and hasattr(self.live_data_page, "on_hide"):
            try:
                self.live_data_page.on_hide()
            except Exception:
                pass
        # 2️⃣ Reuse if exists; else create
        if not (hasattr(self, "runchat_page") and self.runchat_page and self.runchat_page.winfo_exists()):
            self.runchat_page = RunChatPage(self.content_frame, self)
        # 3️⃣ Zero-blink swap
        self._smooth_swap(self.runchat_page)
        # 4️⃣ Activate RunChat and subscribe to data
        if hasattr(self.runchat_page, "on_show"):
            self.runchat_page.on_show()
        try:
            self.data_manager.subscribe(self.runchat_page)
        except Exception:
            pass
        self.run_chat_active = True
        self.active_page = "RunChat"

    def load_live_data(self):
        """Show the Live Data page and pause RunChat redraws."""
        self._switch_page_with_overlay(self._do_load_live_data,
                                       page_attr="live_data_page")

    def _do_load_live_data(self):
        if hasattr(self, "runchat_page") and hasattr(self.runchat_page, "on_hide"):
            try:
                self.runchat_page.on_hide()
            except Exception:
                pass
        if not (hasattr(self, "live_data_page") and self.live_data_page.winfo_exists()):
            self.live_data_page = LiveDataPage(self.content_frame, self)
        self._smooth_swap(self.live_data_page)
        self.active_page = "LiveData"

    def load_usb_data(self):
        """Show the USB Data page."""
        self._switch_page_with_overlay(self._do_load_usb_data,
                                       page_attr="usb_data_page")

    def _do_load_usb_data(self):
        if hasattr(self, "runchat_page") and hasattr(self.runchat_page, "on_hide"):
            try:
                self.runchat_page.on_hide()
            except Exception:
                pass
        if not (hasattr(self, "usb_data_page") and self.usb_data_page.winfo_exists()):
            self.usb_data_page = UsbDataPage(self.content_frame, self)
        self._smooth_swap(self.usb_data_page)
        self.active_page = "UsbData"

    def load_report_page(self):
        """Show the SPC Report page."""
        self._switch_page_with_overlay(self._do_load_report_page,
                                       page_attr="report_page")

    def _do_load_report_page(self):
        if not (hasattr(self, "report_page") and self.report_page.winfo_exists()):
            self.report_page = ReportPage(self.content_frame, self)
        self._smooth_swap(self.report_page)
        self.active_page = "Report"
        if hasattr(self, "report_page") and hasattr(self.report_page, "trigger_table_resize"):
            self.report_page.after(50, self.report_page.trigger_table_resize)
            self.report_page.after(200, self.report_page.trigger_table_resize)
            self.report_page.after(500, self.report_page.trigger_table_resize)

    def load_logout(self):
        """Show the Logout page."""
        self._switch_page_with_overlay(self._do_load_logout,
                                       page_attr="logout_page")

    def _do_load_logout(self):
        if hasattr(self, "runchat_page") and hasattr(self.runchat_page, "on_hide"):
            try:
                self.runchat_page.on_hide()
            except Exception:
                pass
        if not (hasattr(self, "logout_page") and self.logout_page.winfo_exists()):
            self.logout_page = LogoutPage(self.content_frame, self)
        self._smooth_swap(self.logout_page)
        self.active_page = "Logout"


    def create_header(self):
        # === Modern Header Bar with White Background ===
        self.header = ctk.CTkFrame(self, fg_color="white", corner_radius=0)
        self.header.pack(side="top", fill="x")
        
        # Add subtle inner shadow effect with nested frame
        header_inner = ctk.CTkFrame(self.header, fg_color="transparent")
        header_inner.pack(fill="both", expand=True, padx=2, pady=2)
        
        # --- Title with modern styling ---
        try:
            # Use same logo as sidebar (ensure resource_path is working)
            logo_path = resource_path("settings/cherry_full_logo.png")
            
            # Load and round corners
            pil_img = Image.open(logo_path)
            pil_img = pil_img.resize((180, 50), Image.Resampling.LANCZOS) # Slightly smaller for header
            pil_img = add_corners(pil_img, 15) # Add 15px radius corners
            
            # Keep persistent reference
            self.logo_header = ctk.CTkImage(pil_img, size=(180, 50))
            
            logo_label = ctk.CTkLabel(header_inner, text="", image=self.logo_header)
            logo_label.pack(side="left", padx=(25, 10), pady=10)
            
            # Add Text Title Next to Logo (Purple separator, Purple text)
            separator_label = ctk.CTkLabel(
                header_inner,
                text="|",
                font=("Segoe UI", 18, "bold"),
                text_color="black"
            )
            separator_label.pack(side="left", padx=(0, 10), pady=15)
            
            title_text = ctk.CTkLabel(
                header_inner, 
                text="Airgauge Monitoring",
                font=("Segoe UI", 18, "bold"),
                text_color="black"
            )
            title_text.pack(side="left", padx=(0, 24), pady=15)
            
        except Exception as e:
            # Fallback text if logo fails
            print(f"Header logo error: {e}")
            title = ctk.CTkLabel(
                header_inner,
                text="Cherry Precision – Air Gauge Monitoring",
                font=("Segoe UI", 18, "bold"),
                text_color="black"
            )
            title.pack(side="left", padx=24, pady=15)

        # --- Connection Status Indicator (Modern Glass Card) ---
        status_frame = ctk.CTkFrame(
            header_inner, 
            fg_color="white", 
            corner_radius=12,
            border_width=1,
            border_color="#a78bfa"
        )
        status_frame.pack(side="right", padx=12, pady=12)

        self.status_light = ctk.CTkLabel(
            status_frame,
            text="●",
            text_color="#F44336",  # 🔴 default disconnected
            font=("Segoe UI", 18, "bold")
        )
        self.status_light.pack(side="left", padx=(12, 6), pady=8)

        self.status_label = ctk.CTkLabel(
            status_frame,
            text="Offline",
            font=("Segoe UI", 13, "bold"),
            text_color="black"
        )
        self.status_label.pack(side="left", padx=(0, 12), pady=8)

        # Hook status_label configure to only allow the 4 live data notifications
        orig_configure = self.status_label.configure
        def safe_configure(*args, **kwargs):
            if "text" in kwargs:
                txt = str(kwargs["text"]).strip()
                txt_upper = txt.upper()
                
                # Check for the 4 valid live data notifications
                is_offline = any(x in txt_upper for x in ("OFFLINE", "DISCONNECTED", "NOT DETECTED", "FAILED TO OPEN", "ACCESS CANCELLED"))
                is_online = any(x in txt_upper for x in ("ONLINE", "CONNECTED TO"))
                is_streaming = any(x in txt_upper for x in ("STREAMING", "STREAMING STARTED"))
                is_ready = any(x in txt_upper for x in ("READY", "DATA LOADED SUCCESSFULLY"))

                # Check if serial connection is active
                is_connected = False
                if hasattr(self, "serial_conn") and self.serial_conn and self.serial_conn.is_open:
                    is_connected = True

                if is_offline:
                    if "FAILED" in txt_upper or "NOT DETECTED" in txt_upper:
                        pass
                    else:
                        kwargs["text"] = "Offline"
                    try: self.status_light.configure(text_color="#F44336")
                    except Exception: pass
                elif is_connected:
                    if is_streaming:
                        kwargs["text"] = "Data streaming started"
                        try: self.status_light.configure(text_color="#4CAF50")
                        except Exception: pass
                    elif is_online:
                        kwargs["text"] = "Online"
                        try: self.status_light.configure(text_color="#4CAF50")
                        except Exception: pass
                    elif is_ready:
                        kwargs["text"] = "Ready"
                        try: self.status_light.configure(text_color="#4CAF50")
                        except Exception: pass
                    else:
                        return
                else:
                    # If not connected, force Offline state
                    kwargs["text"] = "Offline"
                    try: self.status_light.configure(text_color="#F44336")
                    except Exception: pass
            orig_configure(*args, **kwargs)
        self.status_label.configure = safe_configure
        
        # Start pulsing animation for status light
        self._pulse_status_light()

        # --- Modern Connect Button with Glass Effect ---
        self.connect_btn = ModernButton(
            header_inner,
            text="🔌 Connect",
            width=120,
            height=42,
            fg_color="#1B5E20",
            hover_color="#144A26",
            corner_radius=12,
            border_width=0,
            font=("Segoe UI", 13, "bold"),
            command=self.connect_esp32
        )
        self.connect_btn.pack(side="left", padx=8, pady=12)

        # --- Modern Disconnect Button ---
        self.disconnect_btn = ModernButton(
            header_inner,
            text="❌ Disconnect",
            width=130,
            height=42,
            fg_color="#C62828",
            hover_color="#A91E1E",
            corner_radius=12,
            border_width=0,
            font=("Segoe UI", 13, "bold"),
            command=self.disconnect_esp32
        )
        self.disconnect_btn.pack(side="left", padx=8, pady=12)

        # --- WiFi Signal Strength Widget ---
        wifi_frame = ctk.CTkFrame(
            header_inner,
            fg_color="white",
            corner_radius=12,
            border_width=1,
            border_color="#E0E0E0"
        )
        wifi_frame.pack(side="left", padx=(4, 8), pady=12)

        # Canvas for WiFi bars icon
        self._wifi_canvas = tk.Canvas(
            wifi_frame,
            width=36, height=28,
            bg="white",
            highlightthickness=0
        )
        self._wifi_canvas.pack(side="left", padx=(8, 2), pady=4)

        self._wifi_label = ctk.CTkLabel(
            wifi_frame,
            text="--",
            font=("Segoe UI", 11, "bold"),
            text_color="#757575",
            width=58
        )
        self._wifi_label.pack(side="left", padx=(2, 8), pady=4)

        # Draw initial empty bars
        self._draw_wifi_bars(0, "#9E9E9E")

        # Start polling rssi_queue
        self.after(1000, self._update_rssi_display)

    
    def _draw_wifi_bars(self, bars, color):
        """Draw 4-bar WiFi strength icon on the canvas. bars=0..4."""
        try:
            c = self._wifi_canvas
            c.delete("all")
            # 4 bars, each progressively taller, left to right
            bar_w = 5
            gap   = 3
            max_h = 22
            base_y = 26
            for i in range(4):
                x1 = 2 + i * (bar_w + gap)
                x2 = x1 + bar_w
                h  = int(max_h * (i + 1) / 4)
                y1 = base_y - h
                # Active bar if within signal level
                bar_color = color if (i < bars) else "#E0E0E0"
                c.create_rectangle(x1, y1, x2, base_y, fill=bar_color, outline="", tags="bar")
        except Exception:
            pass

    def _update_rssi_display(self):
        """Poll rssi_queue every 1 second and update WiFi bars widget."""
        try:
            if getattr(self, '_closing', False) or not self.winfo_exists():
                return
        except Exception:
            return
        try:
            # Drain queue, keep only latest value
            val = None
            while not self.rssi_queue.empty():
                val = self.rssi_queue.get_nowait()

            if val is not None:
                if val == "DISC" or val == "DISCONNECTED":
                    self._draw_wifi_bars(0, "#EF4444")
                    self._wifi_label.configure(text="No WiFi", text_color="#EF4444")
                else:
                    try:
                        rssi = int(val)
                        # Map RSSI to bars and color
                        if rssi >= -50:
                            bars, color, txt_color = 4, "#22C55E", "#22C55E"
                        elif rssi >= -65:
                            bars, color, txt_color = 3, "#22C55E", "#22C55E"
                        elif rssi >= -75:
                            bars, color, txt_color = 2, "#F59E0B", "#F59E0B"
                        elif rssi >= -85:
                            bars, color, txt_color = 1, "#EF4444", "#EF4444"
                        else:
                            bars, color, txt_color = 0, "#EF4444", "#EF4444"
                        self._draw_wifi_bars(bars, color)
                        self._wifi_label.configure(
                            text=f"{rssi} dBm",
                            text_color=txt_color
                        )
                    except ValueError:
                        pass
        except Exception:
            pass
        # Schedule next poll
        self.after(1000, self._update_rssi_display)

    def _pulse_status_light(self):

        """Animate status light with pulsing effect"""
        try:
            if getattr(self, '_closing', False) or not self.winfo_exists():
                return
        except Exception:
            return
        if not hasattr(self, '_pulse_state'):
            self._pulse_state = 0
        
        # Only pulse when disconnected (red)
        try:
            current_color = self.status_light.cget("text_color")
            if current_color == "#F44336":  # Red (disconnected)
                # Alternate between red and darker red
                colors = ["#F44336", "#C62828"]
                self._pulse_state = (self._pulse_state + 1) % 2
                self.status_light.configure(text_color=colors[self._pulse_state])
        except Exception:
            pass
        
        # Continue pulsing (1500ms: less frequent = less UI thread overhead)
        self.after(1500, self._pulse_status_light)


    def toggle_sidebar(self):
        if self.sidebar.winfo_ismapped():
            self.sidebar.pack_forget()
            self.sidebar_user_visible = False
        else:
            self.sidebar.pack(side="left", fill="y", padx=0, pady=0, before=self.content_frame)
            self.sidebar_user_visible = True

    def toggle_sidebar_collapse(self):
        self.sidebar_collapsed = not getattr(self, "sidebar_collapsed", False)
        # Track user intent so auto-collapse doesn't override manual toggle
        self._user_collapsed_sidebar = self.sidebar_collapsed
        if self.sidebar_collapsed:
            self.sidebar.configure(width=76)
            self.hamburger_btn.collapse()
            for btn in self.sidebar_buttons.values():
                btn.collapse()
        else:
            self.sidebar.configure(width=240)
            self.hamburger_btn.expand()
            for btn in self.sidebar_buttons.values():
                btn.expand()

    def create_sidebar(self):
        self.sidebar_collapsed = False
        # === Modern Sidebar with Glassmorphism ===
        self.sidebar = ctk.CTkFrame(
            self, 
            fg_color="white",
            width=240,
            corner_radius=0,
            border_width=1,
            border_color="#a78bfa"
        )
        self.sidebar.pack_propagate(False)
        # Packed by default
        self.sidebar.pack(side="left", fill="y", padx=0, pady=0, before=self.content_frame)
        self.sidebar_user_visible = True
        
        # Add subtle inner border effect
        sidebar_inner = ctk.CTkFrame(
            self.sidebar,
            fg_color="transparent",
            corner_radius=0
        )
        sidebar_inner.pack(fill="both", expand=True, padx=0, pady=0)

        # Hamburger menu button
        hb_container = ctk.CTkFrame(sidebar_inner, fg_color="transparent")
        hb_container.pack(fill="x", padx=12, pady=(15, 10))
        self.hamburger_btn = SidebarButton(
            hb_container,
            symbol="☰",
            word="Menu",
            command=self.toggle_sidebar_collapse
        )
        self.hamburger_btn.pack(fill="x", padx=2, pady=2)

        def load_sidebar_icon(img_name, fallback):
            from PIL import Image
            try:
                pil_img = Image.open(resource_path(img_name)).convert("RGBA")
                inactive_img = pil_img.copy()
                data = list(inactive_img.getdata())
                new_data = []
                for item in data:
                    if item[3] > 0:
                        new_data.append((100, 116, 139, item[3])) # #64748b
                    else:
                        new_data.append(item)
                inactive_img.putdata(new_data)
                
                active_img = pil_img.copy()
                data = list(active_img.getdata())
                new_data = []
                for item in data:
                    if item[3] > 0:
                        new_data.append((0, 0, 0, item[3])) # #000000
                    else:
                        new_data.append(item)
                active_img.putdata(new_data)
                
                icon_inactive = ctk.CTkImage(light_image=inactive_img, size=(18, 18))
                icon_active = ctk.CTkImage(light_image=active_img, size=(18, 18))
                return {"inactive": icon_inactive, "active": icon_active}
            except Exception as e:
                print(f"{img_name} load error:", e)
                return fallback

        usb_symbol = load_sidebar_icon("settings/usb-drive.png", "⛃")
        wifi_symbol = load_sidebar_icon("settings/wifi.png", "🛜")

        # --- Modern Menu Items with Icons ---
        menu_items = [
            ("🏠", "Home", self.load_home, "home"),
            ("⚙️", "Settings", self.verify_settings_password, "settings"),
            ("📈", "Run Chart", self.load_run_chat, "runchat"),
            (wifi_symbol, "Live Data", self.load_live_data, "livedata"),
            (usb_symbol, "USB", self.load_usb_data, "usbdata"),
            ("📊", "Report", self.load_report_page, "report"),
        ]

        # Store buttons for active state management
        self.sidebar_buttons = {}
        
        for symbol, word, func, key in menu_items:
             # Create button container for hover effect
             btn_container = ctk.CTkFrame(
                 sidebar_inner,
                 fg_color="transparent"
             )
             # Add top margin for the first item (Home) to align it perfectly
             pady_val = (15, 4) if key == "home" else 4
             btn_container.pack(fill="x", padx=12, pady=pady_val)
             
             btn = SidebarButton(
                 btn_container,
                 symbol=symbol,
                 word=word,
                 command=lambda f=func, k=key: self._sidebar_nav(f, k)
             )
             btn.pack(fill="x", padx=2, pady=2)
             
             # Store button reference
             self.sidebar_buttons[key] = btn
        
        # --- Footer/Version Info ---
        footer_frame = ctk.CTkFrame(
            sidebar_inner,
            fg_color="transparent"
        )
        footer_frame.pack(side="bottom", fill="x", pady=(10, 20))
        
        ctk.CTkLabel(
            footer_frame,
            text="v2.0",
            font=("Segoe UI", 9),
            text_color="#757575"
        ).pack()

        # --- Logout Button at the bottom (above version info) ---
        logout_container = ctk.CTkFrame(
            sidebar_inner,
            fg_color="transparent"
        )
        logout_container.pack(side="bottom", fill="x", padx=12, pady=10)
        
        logout_btn = SidebarButton(
            logout_container,
            symbol="🚪",
            word="Logout",
            command=lambda: self._sidebar_nav(self.load_logout, "logout")
        )
        logout_btn.pack(fill="x", padx=2, pady=2)
        
        self.sidebar_buttons["logout"] = logout_btn
    
    def _sidebar_nav(self, func, key):
        """Handle sidebar navigation with active state"""
        # Reset all buttons to normal state
        for btn_key, btn in self.sidebar_buttons.items():
            if btn_key == key:
                btn.set_active(True)
            else:
                btn.set_active(False)
        func()



    def create_content_area(self):
        # === Modern Content Area with Subtle Background ===
        self.content_frame = ctk.CTkFrame(
            self, 
            fg_color="#F5F7FA",
            corner_radius=0
        )
        self.content_frame.pack(side="right", fill="both", expand=True)

    def _on_content_resize(self, event):
        """Debounced resize of background image."""
        if self.bg_resize_job:
            self.after_cancel(self.bg_resize_job)
        self.bg_resize_job = self.after(100, lambda: self._resize_background_action(event.width, event.height))

    def _resize_background_action(self, new_w, new_h):
        if not hasattr(self, "bg_pil_original") or not self.bg_pil_original:
            return
        # Safety for very small windows
        if new_w < 10 or new_h < 10:
            return
            
        try:
            # Skip if dimensions unchanged (avoid redundant CPU work)
            if (new_w, new_h) == getattr(self, '_last_bg_size', None):
                return
            self._last_bg_size = (new_w, new_h)
            # NEAREST is ~10x faster than BILINEAR, imperceptible on a blurred bg
            resized = self.bg_pil_original.resize((new_w, new_h), Image.Resampling.NEAREST)
            self.bg_image_ref = ctk.CTkImage(resized, size=(new_w, new_h))
            self.bg_label.configure(image=self.bg_image_ref)
        except Exception as e:
            print("Resize error:", e)
            
        # Welcome card removed as per user request
        # welcome_container was here

    # ---------------- UI Animations ----------------
    from ui_animations import AnimationHelper, Easing

    def load_page(self, page_class, name):
        """Load a page with smooth slide transition."""
        
        # 1. Prevent overlapping transitions
        if hasattr(self, "_transition_in_progress") and self._transition_in_progress:
            return
        
        # 2. Check if already active
        if self.active_page_name == name:
            return

        self._transition_in_progress = True
        
        # 3. Identify Old Page
        old_page = None
        for widget in self.content_frame.winfo_children():
            # Find the currently packed widget
            if widget.winfo_manager() == "pack":
                old_page = widget
                break

        # 4. Prepare New Page
        new_page = None
        
        # Reuse or Create
        if name == "Live Data" and hasattr(self, "live_data_page"):
            new_page = self.live_data_page
        elif name == "Component Setup" and hasattr(self, "component_page"):
            new_page = self.component_page
        elif name == "Run Chart" and hasattr(self, "runchat_page"):
            new_page = self.runchat_page
        elif name == "Report" and hasattr(self, "report_page"):
            new_page = self.report_page
        elif name == "USB Upload" and hasattr(self, "usb_page"):
            new_page = self.usb_page
        elif name == "Machine Setup":
            # For simpler pages, we might recreate or verify existence
             # (Machine setup logic is complex, keeping existing flow but adapting for animation)
            self._transition_in_progress = False # Abort transition for complex modal-like pages if preferred, OR implement fully.
            # actually, let's just stick to the main pages for animation to be safe.
            self.load_machine_setup() 
            return
        elif name == "Settings":
            self._transition_in_progress = False
            self.verify_settings_password()
            return
        else:
            # Create new page HIDDEN to prevent piece-by-piece rendering
            new_page = page_class(self.content_frame, self)
            new_page.update_idletasks()  # Force layout computation while hidden
            if name == "Component Setup": self.component_page = new_page
            elif name == "Run Chart": self.runchat_page = new_page
            elif name == "Live Data": self.live_data_page = new_page
            elif name == "Report": self.report_page = new_page
            elif name == "USB Upload": self.usb_page = new_page

        # Safety check
        if not new_page:
             self._transition_in_progress = False
             return

        self.active_page_name = name
        self.status_label.configure(text=f"{name} loaded ✅")

        # 5. Setup Animation Geometry
        container_width = self.content_frame.winfo_width()
        container_height = self.content_frame.winfo_height()
        
        # If no old page (first load), just pack
        if not old_page:
            new_page.pack(fill="both", expand=True)
            self._transition_in_progress = False
            return

        # Prepare for Animation:
        # Move old_page to 'place' at current position (0,0) so it doesn't vanish when we allow new_page to exist
        old_page.pack_forget()
        old_page.place(x=0, y=0, width=container_width, height=container_height)
        
        # Place new_page off-screen to the right
        new_page.place(x=container_width, y=0, width=container_width, height=container_height)
        new_page.lift() # Ensure it's on top

        # 6. Animate
        # We will manually animate both to slide: Old moves Left, New moves Left (into view)
        
        duration = 350 # ms
        start_time = time.time() * 1000
        
        def animate_step():
            current_time = time.time() * 1000
            elapsed = current_time - start_time
            progress = min(elapsed / duration, 1.0)
            
            # Easing
            eased = Easing.ease_out_cubic(progress)
            
            # Calculate positions
            # Old Page: 0 -> -width
            old_x = int(0 - (container_width * eased))
            
            # New Page: width -> 0
            new_x = int(container_width - (container_width * eased))
            
            try:
                old_page.place(x=old_x, y=0)
                new_page.place(x=new_x, y=0)
            except:
                # Page might be destroyed or error
                pass

            if progress < 1.0:
                self.after(16, animate_step)
            else:
                # 7. Cleanup
                try:
                    old_page.place_forget()
                    
                    # Finalize new page state
                    new_page.place_forget() # Remove exact positioning
                    new_page.pack(fill="both", expand=True) # Lock into layout
                    
                except Exception as e:
                    print(f"Animation cleanup error: {e}")
                
                self._transition_in_progress = False

        animate_step()



    import serial.tools.list_ports

    def auto_detect_esp32(self):
        """
        Return COM port of ANY ESP32/ESP8266 board.
        Detects based on VID/PID of all common USB-UART bridges.
        """

        # List of VID/PID pairs for all ESP boards
        ESP_USB_IDS = [
            ("1A86", "7523"),  # CH340
            ("1A86", "55D4"),  # CH9102F newer chip
            ("10C4", "EA60"),  # CP2102
            ("10C4", "EA70"),  # CP2104
            ("0403", "6001"),  # FT232R (FTDI)
            ("303A", "1001"),  # ESP32-S3 / C3 native USB CDC
            ("303A", "0002"),  # Espressif USB JTAG / UART
            # Official Arduino Boards
            ("2341", "0043"),  # Arduino Uno R3
            ("2341", "0001"),  # Arduino Uno R2
            ("2341", "0042"),  # Arduino Mega 2560
            ("2341", "0010"),  # Arduino Mega 2560 R2 (ADD THIS)
            ("2341", "0242"),  # Alternate Arduino Mega (ADD THIS)
            ("2A03", "0042"),  # Arduino Mega 2560 Arduino.org (ADD THIS)
            ("2341", "8036"),  # Arduino Leonardo
            ("2341", "8037"),  # Arduino Micro
            ("2341", "003D"),  # Arduino Due
            ("2A03", "0043"),  # Arduino Uno (Arduino.org
        ]

        for p in serial.tools.list_ports.comports():
            try:
                vid = f"{p.vid:04X}" if p.vid else None
                pid = f"{p.pid:04X}" if p.pid else None

                if (vid, pid) in ESP_USB_IDS:
                    return p.device  # COMx
            except Exception:
                continue

        return None  # No ESP detected


    def connect_esp32(self):
        port = self.auto_detect_esp32()
        if not port:
            self.status_label.configure(text="ESP32 not detected ⚠️")
            self.status_light.configure(text_color="#F44336")  # 🔴
            return

        self.status_label.configure(text=f"Opening {port}... ⏳")
        self.status_light.configure(text_color="#FFC107")  # 🟡 connecting
        self.connect_btn.configure(state="disabled", fg_color="#9E9E9E", hover_color="#9E9E9E")

        threading.Thread(target=self._connect_worker, args=(port,), daemon=True).start()
        

    def _connect_worker(self, port):
        """
        Runs off the GUI thread. Actively waits for the ESP32 to prove it's
        alive (real PING/response handshake) instead of trusting a fixed
        sleep(). Opening a serial port on Linux (e.g. Raspberry Pi) commonly
        toggles DTR/RTS and reboots the ESP32 at a different point/time than
        on Windows, and background services like ModemManager can also probe
        a freshly-plugged-in serial device -- a fixed delay that happens to
        work on a laptop is not guaranteed to be long enough (or timed right)
        on a Pi. Retrying PING for several seconds makes the connect step
        adapt to whatever the real boot/reset timing on THIS machine is.
        """
        try:
            ser = serial.Serial(port, 115200, timeout=0.2)
        except Exception as e:
            err_msg = str(e)
            self.after(0, lambda m=err_msg: self._connect_failed(f"Failed to open {port}: {m}"))
            return

        self.serial_conn = ser

        try:
            ser.reset_input_buffer()
        except Exception:
            pass

        got_reply = False
        deadline = time.time() + 6.0  # generous: WiFi-init firmware can take a few seconds after reset
        last_err = None

        while time.time() < deadline:
            try:
                ser.write(b"PING\n")
            except Exception as e:
                last_err = e
                time.sleep(0.25)
                continue

            time.sleep(0.25)

            try:
                resp = ser.read(ser.in_waiting or 1).decode(errors="ignore")
            except Exception as e:
                resp = ""
                last_err = e

            if resp.strip():
                got_reply = True
                break

        if not got_reply:
            try:
                ser.close()
            except Exception:
                pass
            self.serial_conn = None
            msg = f"No response from ESP32 on {port}."
            if last_err:
                msg += f" ({last_err})"
            else:
                msg += " Check nothing else (e.g. ModemManager) has grabbed the port."
            self.after(0, lambda m=msg: self._connect_failed(m))
            return

        self.start_serial_reader()

        try:
            ser.write(b"START\n")
        except Exception as e:
            self.after(0, lambda m=f"Connected but failed to send START: {e}": self._connect_failed(m))
            return

        self.after(0, lambda: self._connect_succeeded(port))

    def _connect_succeeded(self, port):
        self.status_label.configure(text=f"Connected to {port} ✅ (Online)")
        self.status_light.configure(text_color="#4CAF50")  # 🟢 Connected
        self.connect_btn.configure(state="disabled", fg_color="#9E9E9E", hover_color="#9E9E9E")
        self.reload_airgauge_ip_map()
        if hasattr(self, "serial_conn") and self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.write(b"LIST_IP\n")
            except Exception:
                pass

    def reload_airgauge_ip_map(self):
        self.airgauge_ip_map = {}
        try:
            conn = sqlite3.connect(data_path("airgauge_master.db"))
            rows = conn.execute("SELECT ip, airgauge_id FROM airgauge_master").fetchall()
            conn.close()
            for r in rows:
                if str(r[1]).strip().lower() != "synced":
                    self.airgauge_ip_map[r[0]] = str(r[1])
        except Exception:
            pass

    def _connect_failed(self, msg):
        self.status_label.configure(text=msg)
        self.status_light.configure(text_color="#F44336")  # 🔴
        self.connect_btn.configure(state="normal", fg_color="#43A047", hover_color="#388E3C")

    def disconnect_esp32(self):
        """Send STOP command before closing connection."""
        try:
            if hasattr(self, "serial_conn") and self.serial_conn and self.serial_conn.is_open:
                self.serial_conn.write(b"STOP\n")
                time.sleep(0.12)
                self.serial_conn.close()
                self.status_label.configure(text="Disconnected ✅")
                self.status_light.configure(text_color="#F44336")  # 🔴
                self.connect_btn.configure(state="normal", fg_color="#43A047", hover_color="#388E3C")

        except Exception as e:
            print(f"Error disconnecting: {e}")
        self.serial_conn = None

    def auto_disconnect_handler(self):
        """Automatically called when ESP32 cable is unplugged or serial connection fails."""
        try:
            # 1. Safety check: if app is closing/closed, do nothing
            try:
                if not self.winfo_exists():
                    return
            except Exception:
                return

            self.status_label.configure(text="Disconnected (Cable removed) ⚠️")
            self.status_light.configure(text_color="#F44336")  # 🔴 red

            # Re-enable Connect button
            self.connect_btn.configure(
                state="normal",
                fg_color="#43A047",
                hover_color="#388E3C"
            )

            # Close serial safely
            if hasattr(self, "serial_conn") and self.serial_conn:
                try:
                    self.serial_conn.close()
                except:
                    pass

            self.serial_conn = None

        except Exception as e:
            # Ignore errors if we are shutting down
            if "invalid command name" in str(e):
                return
            print("Auto-disconnect handler error:", e)


    def start_serial_reader(self):
        """High-speed serial reader with auto-disconnect detection."""
        
        def read_loop():
            buffer = ""
            first_data = True
            sync_expected_lines = 0  # Number of IP lines expected after LIST_IP command

            while True:
                try:
                    # If serial connection object missing or closed → disconnect
                    if not getattr(self, "serial_conn", None) or not self.serial_conn.is_open:
                        raise serial.SerialException("Serial closed")

                    # Read incoming bytes
                    # V9 FIX: The master firmware now wraps data in "DATA:" prefix,
                    # so we no longer need the ufffd→"0" hack that masked corruption.
                    # Use errors="replace" to keep byte count, but do NOT silently
                    # convert replacement chars to "0" — let validation catch it.
                    incoming_bytes = self.serial_conn.read(self.serial_conn.in_waiting or 1)
                    incoming = incoming_bytes.decode(errors="replace")

                    if incoming:
                        buffer += incoming

                        # Process full packets
                        while "\n" in buffer:
                            line, buffer = buffer.split("\n", 1)
                            line = line.strip()
                            if not line:
                                continue

                            # --- SYNC: Check for Master ACK messages ---
                            if line.startswith("IP ADDED:") or line.startswith("IP REMOVED:") or \
                               line.startswith("IP ALREADY EXISTS") or line.startswith("IP NOT FOUND") or \
                               line.startswith("MAX SLAVES REACHED"):
                                # Dispatch to main thread safely
                                self.after(0, lambda m=line: self.handle_master_message(m))
                                continue

                            # --- LIST_IP Sync: Detect "COUNT: N" and raw IPs ---
                            # Firmware sends: "COUNT: N" then N lines of IPs
                            
                            # 1. Detect Header
                            if line.startswith("COUNT:"):
                                try:
                                    cnt = int(line.split(":")[1].strip())
                                    sync_expected_lines = cnt
                                except:
                                    sync_expected_lines = 0
                                
                                # Send the COUNT message itself to GUI for feedback
                                self.after(0, lambda m=line: self.handle_master_message(m))
                                continue

                            # 2. In Sync Mode? Capture anything as an IP
                            if sync_expected_lines > 0:
                                sync_expected_lines -= 1
                                # Treat this line as an IP, even if weird
                                self.after(0, lambda m=line: self.handle_master_message(m))
                                continue

                            # 3. Fallback: accidental sync catch (if count missed)
                            if line.replace(".", "").isdigit() and line.count(".") == 3:
                                self.after(0, lambda m=line: self.handle_master_message(m))
                                continue

                            # --- RSSI: intercept before data parsing ---
                            # V9: Master now sends "RSSI:-44" (no * or # framing)
                            if line.startswith("RSSI:"):
                                try:
                                    val = line.replace("RSSI:", "").strip()
                                    if not self.rssi_queue.full():
                                        self.rssi_queue.put_nowait(val)
                                except Exception:
                                    pass
                                continue
                            # V9: Also accept legacy *RSSI:N# format for backward compat
                            if line.startswith("*RSSI:"):
                                try:
                                    val = line.replace("*RSSI:", "").replace("#", "").strip()
                                    if not self.rssi_queue.full():
                                        self.rssi_queue.put_nowait(val)
                                except Exception:
                                    pass
                                continue

                            # --- V9: Skip debug lines from master firmware ---
                            if line.startswith("[DBG]"):
                                continue

                            # --- V9: DATA: prefix framing from master ---
                            # Master V9 wraps all data as "DATA:*...#"
                            # Strip the prefix before parsing
                            data_line = line
                            if line.startswith("DATA:"):
                                data_line = line[5:]  # Strip "DATA:" prefix
                            elif not (line.startswith("*") and line.endswith("#")):
                                # Not a DATA: prefixed line and not a raw *..# line
                                # → skip unknown/debug output
                                continue

                            parsed = parse_packet(data_line)
                            if parsed:
                                raw_id = parsed[7]
                                if isinstance(raw_id, int) and hasattr(self, "master_ip_list") and hasattr(self, "airgauge_ip_map"):
                                    if 1 <= raw_id <= len(self.master_ip_list):
                                        ip = self.master_ip_list[raw_id - 1]
                                        mapped_id = self.airgauge_ip_map.get(ip)
                                        if mapped_id:
                                            parsed = list(parsed)
                                            parsed[7] = mapped_id
                                            parsed = tuple(parsed)
                                
                                self.data_queue.put(parsed)

                                now = time.time()
                                if now - getattr(self, "last_data_time", 0) > 10 or first_data:
                                    self.after(0, lambda: self.status_label.configure(text="✅ Data streaming started"))
                                self.last_data_time = now
                                first_data = False

                    # prevent CPU overload (2ms sleep = max 500 iterations/sec)
                    time.sleep(0.002)

                except serial.SerialException:
                    # 🔥 ESP32 cable removed / port closed
                    self.auto_disconnect_handler()
                    break

                except OSError:
                    # 🔥 Some OS-level disconnection events
                    self.auto_disconnect_handler()
                    break

                except Exception:
                    # ignore parsing noise or junk
                    continue

        threading.Thread(target=read_loop, daemon=True).start()

    def _check_streaming_timeout(self):
        if getattr(self, "serial_conn", None) and self.serial_conn.is_open:
            if hasattr(self, "last_data_time"):
                if time.time() - self.last_data_time > 10:
                    current_txt = self.status_label.cget("text")
                    if "Data streaming started" in current_txt:
                        self.status_label.configure(text="Ready")
        self.after(1000, self._check_streaming_timeout)

    def refresh_id_dependent_pages(self):
        """Update dropdowns or tables in Component Setup & RunChat when IDs change."""
        if hasattr(self, "component_page") and self.component_page:
            self.component_page.refresh_airgauge_ids()
        if hasattr(self, "runchat_page") and self.runchat_page:
            self.runchat_page.refresh_airgauge_ids()
        if hasattr(self, "live_data_page") and self.live_data_page:
            try:
                self.live_data_page.comp_json = self.live_data_page.load_component_json()
            except Exception:
                pass
        try:
            self.comp_json = self._load_comp_json()
        except Exception:
            pass

    def handle_master_message(self, msg):
        """Handle control messages from Master (IP ADDED/REMOVED)."""
        print(f"Master Message: {msg}")
        
        # Parse message
        if msg.startswith("IP ADDED:"):
            # Format: IP ADDED: 192.168.1.10
            ip = msg.split(":", 1)[1].strip()
            
            if hasattr(self, "machine_setup_page") and self.machine_setup_page and self.machine_setup_page.winfo_exists():
                self.machine_setup_page.on_master_ack_add(ip)
            
            self.status_label.configure(text=f"✅ ACKnowledged: {ip} added")
            
            # Request fresh list to ensure our indices match master perfectly
            if hasattr(self, "serial_conn") and self.serial_conn and self.serial_conn.is_open:
                try: self.serial_conn.write(b"LIST_IP\n")
                except: pass
            
        elif msg.startswith("IP REMOVED:"):
            ip = msg.split(":", 1)[1].strip()
            
            # Remove from local config
            try:
                conn = sqlite3.connect(data_path("airgauge_master.db"))
                conn.execute("DELETE FROM airgauge_master WHERE ip=?", (ip.strip(),))
                conn.commit()
                conn.close()
            except:
                pass
            
            if hasattr(self, "machine_setup_page") and self.machine_setup_page and self.machine_setup_page.winfo_exists():
                self.machine_setup_page.refresh_table()
                
            self.status_label.configure(text=f"✅ ACKnowledged: {ip} removed")
            
            # Request fresh list to ensure our indices match master perfectly
            if hasattr(self, "serial_conn") and self.serial_conn and self.serial_conn.is_open:
                try: self.serial_conn.write(b"LIST_IP\n")
                except: pass

        elif msg.startswith("IP ALREADY EXISTS") or ("ALREADY EXISTS" in msg):
             if hasattr(self, "machine_setup_page") and \
                self.machine_setup_page and \
                self.machine_setup_page.winfo_exists() and \
                hasattr(self.machine_setup_page, "pending_add_ip") and \
                self.machine_setup_page.pending_add_ip:
                 
                 ip_attempt = self.machine_setup_page.pending_add_ip
                 self.machine_setup_page.on_master_ack_add(ip_attempt)
                 self.status_label.configure(text=f"✅ Sync restored: {ip_attempt}")
             else:
                 messagebox.showinfo("Info", f"Master already has this IP: {msg}")

        elif msg.startswith("COUNT:"):
             # Start of a LIST_IP response
             count = msg.split(":")[1].strip()
             self.status_label.configure(text=f"Syncing... Master has {count} IPs")
             self.master_ip_list = []
        
        elif "MAX SLAVES" in msg:
             messagebox.showerror("Master Error", "Max Slave limit reached on Master.")
        
        else:
             potential_ip = msg.strip()
             if "Unknown" not in potential_ip and "CMD" not in potential_ip and len(potential_ip) > 3:
                 if not hasattr(self, "master_ip_list"):
                     self.master_ip_list = []
                 if potential_ip not in self.master_ip_list:
                     self.master_ip_list.append(potential_ip)
                 
                 if hasattr(self, "machine_setup_page") and \
                    self.machine_setup_page and \
                    self.machine_setup_page.winfo_exists():
                     self.machine_setup_page.add_discovered_ip(potential_ip)


        
#================================================
#---------- MachineSetupPage ---------------------
#================================================
        
class MachineSetupPage(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color="#ffffff")
        self.app = app
        self.build_ui()
        self.load_existing_data()

    def build_ui(self):
        # ── Page background: white (matches ReportPage / ItemMaster) ──
        self.configure(fg_color="#ffffff")

        # ====== HEADER ======
        header_strip = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0, border_width=0)
        header_strip.pack(fill="x")

        inner_hdr = ctk.CTkFrame(header_strip, fg_color="transparent")
        inner_hdr.pack(fill="x", padx=24, pady=(18, 16))

        # Left: Back button + Title
        left_block = ctk.CTkFrame(inner_hdr, fg_color="transparent")
        left_block.pack(side="left", fill="y", anchor="center")

        # Back Button — grey style matching other settings pages
        ctk.CTkButton(
            left_block,
            text="← Back",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=36,
            width=90,
            corner_radius=12,
            font=("Segoe UI", 12, "bold"),
            command=self.go_back
        ).pack(side="left", padx=(0, 20))

        # Title block — branded "AirGauge" + "Setup"
        title_container = ctk.CTkFrame(left_block, fg_color="transparent")
        title_container.pack(side="left", fill="y", anchor="center")

        title_row = ctk.CTkFrame(title_container, fg_color="transparent")
        title_row.pack(anchor="w")

        ctk.CTkLabel(
            title_row,
            text="AirGauge",
            font=("Segoe UI", 24, "bold"),
            text_color="black",
            anchor="w"
        ).pack(side="left")

        ctk.CTkLabel(
            title_row,
            text=" Setup",
            font=("Segoe UI", 24, "bold"),
            text_color="black",
            anchor="w"
        ).pack(side="left")

        ctk.CTkLabel(
            title_container,
            text="Add, edit, and manage your AirGauge device records.",
            font=("Segoe UI", 13),
            text_color="#64748b",
            anchor="w"
        ).pack(anchor="w", pady=(3, 0))

        # Right: Company Logo
        try:
            self.logo_img = self.app.get_cached_logo((144, 40))
            if self.logo_img:
                ctk.CTkLabel(inner_hdr, text="", image=self.logo_img).pack(side="right", padx=(10, 0))
        except Exception as e:
            print(f"Error loading logo in MachineSetupPage: {e}")

        # ── FORM CARD (matches ItemMaster style exactly) ──
        form_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=26
        )
        form_shadow.pack(fill="x", padx=20, pady=(14, 8))

        self.controls_card = ctk.CTkFrame(
            form_shadow,
            fg_color="#f8fafc",
            corner_radius=24,
            border_width=1,
            border_color="#cbd5e1"
        )
        self.controls_card.pack(fill="both", expand=True, padx=(1, 3), pady=(1, 3))

        # Card header row
        card_hdr = ctk.CTkFrame(self.controls_card, fg_color="transparent")
        card_hdr.pack(fill="x", padx=22, pady=(10, 6))

        ctk.CTkLabel(
            card_hdr,
            text="📋  AirGauge Device Details",
            font=("Segoe UI", 16, "bold"),
            text_color="#1e293b",
            anchor="w"
        ).pack(side="left", anchor="w")

        # Thin divider
        ctk.CTkFrame(
            self.controls_card,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x", padx=0)

        # ── Form grid (2 columns: IP Address + AirGauge ID) ──
        form_grid = ctk.CTkFrame(self.controls_card, fg_color="transparent")
        form_grid.pack(fill="x", padx=22, pady=(12, 0))
        form_grid.grid_columnconfigure(0, weight=1, uniform="form_col")
        form_grid.grid_columnconfigure(1, weight=1, uniform="form_col")
        form_grid.grid_columnconfigure(2, weight=1, uniform="form_col")
        form_grid.grid_columnconfigure(3, weight=1, uniform="form_col")

        def make_label(parent, txt):
            ctk.CTkLabel(
                parent,
                text=txt,
                font=("Segoe UI", 10, "bold"),
                text_color="#64748b",
                anchor="w"
            ).pack(anchor="w", pady=(0, 4))

        def get_cell(row, col, padx=(0, 14)):
            cell = ctk.CTkFrame(form_grid, fg_color="transparent")
            cell.grid(row=row, column=col, sticky="nsew", padx=padx, pady=(0, 8))
            return cell

        # IP Address cell
        c00 = get_cell(0, 0)
        make_label(c00, "IP Address")
        self.mac_entry = ctk.CTkEntry(
            c00,
            height=32,
            corner_radius=12,
            border_width=1,
            border_color="#cbd5e1",
            fg_color="#ffffff",
            text_color="#1e293b",
            font=("Segoe UI", 12),
            justify="center"
        )
        self.mac_entry.pack(fill="x")

        # AirGauge ID cell
        c01 = get_cell(0, 1)
        make_label(c01, "AirGauge ID")
        self.id_entry = ctk.CTkEntry(
            c01,
            height=32,
            corner_radius=12,
            border_width=1,
            border_color="#cbd5e1",
            fg_color="#ffffff",
            text_color="#1e293b",
            font=("Segoe UI", 12),
            justify="center"
        )
        self.id_entry.pack(fill="x")

        # Focus hooks — grey style
        def on_focus_in(e, entry):
            try: entry.configure(border_color="#475569")
            except: pass
        def on_focus_out(e, entry):
            try: entry.configure(border_color="#cbd5e1")
            except: pass

        self.mac_entry.bind("<FocusIn>",  lambda e: on_focus_in(e, self.mac_entry))
        self.mac_entry.bind("<FocusOut>", lambda e: on_focus_out(e, self.mac_entry))
        self.id_entry.bind("<FocusIn>",   lambda e: on_focus_in(e, self.id_entry))
        self.id_entry.bind("<FocusOut>",  lambda e: on_focus_out(e, self.id_entry))

        # ── Bottom divider + action buttons ──
        ctk.CTkFrame(
            self.controls_card,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x")

        actions_bar = ctk.CTkFrame(self.controls_card, fg_color="transparent")
        actions_bar.pack(fill="x", padx=22, pady=(8, 12))

        buttons_wrapper = ctk.CTkFrame(actions_bar, fg_color="transparent")
        buttons_wrapper.pack(side="right")

        # Add — slate primary
        ctk.CTkButton(
            buttons_wrapper,
            text="➕  Add",
            text_color="#ffffff",
            fg_color="#475569",
            hover_color="#334155",
            height=32,
            width=120,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.add_entry
        ).pack(side="left", padx=(0, 8))

        # Delete — red secondary
        ctk.CTkButton(
            buttons_wrapper,
            text="🗑️  Delete",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=32,
            width=120,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.delete_entry
        ).pack(side="left", padx=(0, 8))

        # Sync from Master — green secondary
        self.sync_btn = ctk.CTkButton(
            buttons_wrapper,
            text="☁️  Sync from Master",
            text_color="#047857",
            fg_color="#ffffff",
            hover_color="#f0fdf4",
            border_width=1,
            border_color="#10b981",
            height=32,
            width=160,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.sync_from_master
        )
        self.sync_btn.pack(side="left")

        # ====== TABLE (flat grey — matches ItemMaster / ReportPage) ======
        self.table_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        self.table_shadow.pack(fill="both", expand=True, padx=0, pady=0)

        self.table_card = ctk.CTkFrame(
            self.table_shadow,
            fg_color="#f8fafc",
            corner_radius=0,
            border_width=0
        )
        self.table_card.pack(fill="both", expand=True, padx=0, pady=0)

        self.table_frame = ctk.CTkScrollableFrame(
            self.table_card,
            corner_radius=0,
            fg_color="#f8fafc",
            border_width=0
        )
        self.table_frame.pack(fill="both", expand=True, padx=12, pady=(8, 14))

        try:
            self.table_frame._scrollbar.configure(
                button_color="#94a3b8",
                button_hover_color="#64748b",
                fg_color="#e2e8f0",
                width=6
            )
        except Exception:
            pass

        # Table header row — grey (matches tksheet header style)
        self.header_row = ctk.CTkFrame(self.table_frame, fg_color="#f1f5f9", height=38, corner_radius=0)
        self.header_row.pack(fill="x", pady=(0, 0), padx=0)
        self.header_row.pack_propagate(False)

        self.header_row.grid_columnconfigure(0, weight=1, uniform="cols")
        self.header_row.grid_columnconfigure(1, weight=1, uniform="cols")

        ctk.CTkLabel(
            self.header_row,
            text="🌐  IP Address",
            font=("Segoe UI", 11, "bold"),
            text_color="#0f172a",
            anchor="center",
            justify="center"
        ).grid(row=0, column=0, sticky="nsew", pady=8)

        ctk.CTkLabel(
            self.header_row,
            text="🏷️  AirGauge ID",
            font=("Segoe UI", 11, "bold"),
            text_color="#0f172a",
            anchor="center",
            justify="center"
        ).grid(row=0, column=1, sticky="nsew", pady=8)

        # Header bottom border
        self.header_border = ctk.CTkFrame(self.table_frame, fg_color="#cbd5e1", height=1, corner_radius=0)
        self.header_border.pack(fill="x", pady=(0, 0))

    def go_back(self, event=None):
        try:
            self.app.load_settings_page()
        except:
            pass

    def export_to_excel(self):
        """Export the AirGauge Setup table data to Excel."""
        try:
            data = self.load_json()
            if not data:
                messagebox.showinfo("Export", "No data available to export.")
                return
            
            from tkinter import filedialog
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            xlsx_path = filedialog.asksaveasfilename(
                title="Save Excel Setup As",
                initialfile=f"AirGauge_Setup_{timestamp}.xlsx",
                defaultextension=".xlsx",
                filetypes=[("Excel File", "*.xlsx")]
            )
            if not xlsx_path:
                return

            import openpyxl
            from openpyxl.styles import Font, Alignment, PatternFill
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "AirGauge Setup"
            
            # Write headers
            headers = ["IP Address", "AirGauge ID"]
            ws.append(headers)
            
            # Style header
            header_font = Font(bold=True, color="FFFFFF")
            fill_header = PatternFill(start_color="007B43", end_color="007B43", fill_type="solid")
            for col_idx in range(1, 3):
                cell = ws.cell(row=1, column=col_idx)
                cell.font = header_font
                cell.fill = fill_header
                cell.alignment = Alignment(horizontal="center")
                
            # Write data
            for ip, ag_id in data.items():
                ws.append([ip, str(ag_id)])
                
            # Auto-adjust columns
            for col in ws.columns:
                max_len = max(len(str(cell.value or '')) for cell in col)
                col_letter = openpyxl.utils.get_column_letter(col[0].column)
                ws.column_dimensions[col_letter].width = max(max_len + 3, 15)
                
            wb.save(xlsx_path)
            messagebox.showinfo("Export Success", f"Successfully exported to:\n{xlsx_path}")
            
            try:
                os.startfile(xlsx_path)
            except:
                pass
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export: {e}")

    def load_existing_data(self):
        self.refresh_table()

    def refresh_table(self):
        for widget in self.table_frame.winfo_children():
            # Skip internal scrollbar widgets safely
            if hasattr(widget, "_parent_frame"):
                continue
            # Skip header row
            if widget == getattr(self, "header_row", None):
                continue
            if widget == getattr(self, "header_border", None):
                continue
            if isinstance(widget, ctk.CTkFrame):
                widget.destroy()

        data = self.load_json()
        row_idx = 0
        for mac, ag_id in data.items():
            bg_col = "#ffffff" if row_idx % 2 == 0 else "#f8fafc"
            row = ctk.CTkFrame(self.table_frame, fg_color=bg_col, corner_radius=6)
            row.pack(fill="x", pady=2, padx=2)
            
            row.grid_columnconfigure(0, weight=1, uniform="cols")
            row.grid_columnconfigure(1, weight=1, uniform="cols")
            
            lbl_ip = ctk.CTkLabel(
                row, 
                text=mac, 
                font=("Segoe UI", 12), 
                text_color="#1e293b",
                anchor="center",
                justify="center"
            )
            lbl_ip.grid(row=0, column=0, sticky="nsew", pady=4)
            
            lbl_id = ctk.CTkLabel(
                row, 
                text=str(ag_id), 
                font=("Segoe UI", 12), 
                text_color="#1e293b",
                anchor="center",
                justify="center"
            )
            lbl_id.grid(row=0, column=1, sticky="nsew", pady=4)
            
            # Simple hover color change
            def make_hover_fns(r, default_bg):
                return (
                    lambda e: r.configure(fg_color="#e2e8f0"),
                    lambda e: r.configure(fg_color=default_bg)
                )
            
            h_in, h_out = make_hover_fns(row, bg_col)
            row.bind("<Enter>", h_in)
            row.bind("<Leave>", h_out)
            
            # Bind click to populate fields
            for widget in (row, lbl_ip, lbl_id):
                widget.bind("<Button-1>", lambda e, m=mac, i=ag_id: self.on_row_click(m, i))
            
            row_idx += 1

    def on_row_click(self, mac, ag_id):
        self.mac_entry.delete(0, "end")
        self.mac_entry.insert(0, mac)
        
        self.id_entry.delete(0, "end")
        self.id_entry.insert(0, str(ag_id))

    def _ensure_db(self):
        """Create the airgauge_master table if it doesn't exist."""
        db_path = data_path("airgauge_master.db")
        conn = sqlite3.connect(db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS airgauge_master (
                ip TEXT PRIMARY KEY,
                airgauge_id TEXT
            )
        """)
        conn.commit()
        conn.close()
        return db_path

    def load_json(self):
        try:
            db_path = self._ensure_db()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT ip, airgauge_id FROM airgauge_master")
            rows = cursor.fetchall()
            conn.close()
            return {r[0]: r[1] for r in rows}
        except Exception:
            return {}

    def save_json(self, data):
        try:
            db_path = self._ensure_db()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM airgauge_master")
            for ip, ag_id in data.items():
                cursor.execute("INSERT INTO airgauge_master (ip, airgauge_id) VALUES (?, ?)", (ip, str(ag_id)))
            conn.commit()
            conn.close()
            try:
                self.app.reload_airgauge_ip_map()
            except Exception: pass
        except Exception as e:
            print("Save AirGauge error:", e)

    def add_discovered_ip(self, ip):
        """Called when a raw IP is received during Sync. Saves to DB and refreshes table."""
        try:
            ip = ip.strip()
            if not ip:
                return
            db_path = self._ensure_db()          # always create table first
            conn = sqlite3.connect(db_path)
            exists = conn.execute("SELECT 1 FROM airgauge_master WHERE ip=?", (ip,)).fetchone()
            if not exists:
                conn.execute("INSERT INTO airgauge_master (ip, airgauge_id) VALUES (?, ?)", (ip, "Synced"))
                conn.commit()
            conn.close()
        except Exception as e:
            print("add_discovered_ip error:", e)

        # Always reschedule a refresh (cancel old one first so it doesn't fire early)
        if hasattr(self, "_refresh_job"):
            try:
                self.after_cancel(self._refresh_job)
            except Exception:
                pass
        self._refresh_job = self.after(600, self._do_batched_refresh)

    def _do_batched_refresh(self):
        if hasattr(self, "_refresh_job"):
            del self._refresh_job
        self.refresh_table()

    def destroy(self):
        super().destroy()


    def add_entry(self):
        mac = self.mac_entry.get().strip()
        ag_id = self.id_entry.get().strip()

        if not mac or not ag_id:
            messagebox.showwarning("Invalid Input", "Please enter both IP Address and AirGauge ID.")
            return

        # Always save locally first so the list updates immediately
        data = self.load_json()
        data[mac] = ag_id
        self.save_json(data)
        self.refresh_table()

        # Also send to ESP32 master if connected
        if getattr(self.app, "serial_conn", None):
            cmd = f"ADD_IP {mac}\n"
            self.app.serial_conn.write(cmd.encode())
            self.app.status_label.configure(text=f"Sent ADD_IP {mac} to Master...")
            # Store pending for ACK tracking
            self.pending_add_id = ag_id
            self.pending_add_ip = mac
        else:
            self.app.status_label.configure(text=f"Saved locally: {mac} (Master not connected)")

        self.mac_entry.delete(0, "end")
        self.id_entry.delete(0, "end")

    def on_master_ack_add(self, ack_ip):
        """Called by CherryApp when 'IP ADDED: ...' is received."""
        # Check if this matches what we tried to add
        if hasattr(self, 'pending_add_ip') and self.pending_add_ip == ack_ip:
            # Now we save to local JSON
            data = self.load_json()
            data[ack_ip] = self.pending_add_id
            self.save_json(data)
            
            # NOW refresh table
            self.refresh_table()
            
            # Cleanup
            self.pending_add_ip = None
            self.pending_add_id = None
            
        else:
            # Maybe added from another source or mismatch
            pass # Just ignore or refresh if you want to see raw IPs (but we map IP->ID)

    def delete_entry(self):
        mac = self.mac_entry.get().strip()
        ag_id = self.id_entry.get().strip()

        if not mac and not ag_id:
             messagebox.showwarning("Invalid Input", "Select a row from the table to delete.")
             return

        data = self.load_json()
        found = False
        key_to_del = None
        
        # Search by IP first (most reliable for Sync items)
        if mac in data:
            key_to_del = mac
            found = True
        else:
            # Search by ID
            for k, v in list(data.items()):
                if str(v) == ag_id:
                    key_to_del = k
                    found = True
                    break
        
        if found and key_to_del:
            ip_to_delete = key_to_del
            # Delete locally and refresh immediately
            del data[key_to_del]
            self.save_json(data)
            self.refresh_table()
            
            # Send DELETE_IP command to master if connected
            if getattr(self.app, "serial_conn", None):
                cmd = f"DELETE_IP {ip_to_delete}\n"
                self.app.serial_conn.write(cmd.encode())
                self.app.status_label.configure(text=f"Sent DELETE_IP {ip_to_delete} to Master...")
            else:
                self.app.status_label.configure(text=f"Deleted {ip_to_delete} locally (Master not connected).")
        else:
            messagebox.showinfo("Not Found", f"No entry found for IP '{mac}'")

        self.mac_entry.delete(0, "end")
        self.id_entry.delete(0, "end")

    def sync_from_master(self):
        """Send LIST_IP to get all IPs from Master."""
        if getattr(self.app, "serial_conn", None):
            self.app.serial_conn.write(b"LIST_IP\n")
            self.app.status_label.configure(text="Requesting IP list from Master...")
            
            # Temporary indication on the sync button
            try:
                self.sync_btn.configure(text="✅ Sync Successful!", text_color="#ffffff", fg_color="#10b981")
                
                def reset_btn():
                    try:
                        self.sync_btn.configure(text="☁️  Sync from Master", text_color="#047857", fg_color="#ffffff")
                    except:
                        pass
                self.after(2500, reset_btn)
            except Exception:
                pass

            # Schedule a forced final refresh 2.5s after sending,
            # to catch all IPs that arrive in the response burst
            if hasattr(self, "_sync_refresh_job"):
                try:
                    self.after_cancel(self._sync_refresh_job)
                except Exception:
                    pass
            self._sync_refresh_job = self.after(2500, self.refresh_table)
        else:
            messagebox.showwarning("Connection Error", "Master not connected.")



        
# ==========================================================
# SETTING PAGE
# ==========================================================        


import os
import sys
from PIL import Image
import customtkinter as ctk
from tkinter import messagebox

class SettingsPage(ctk.CTkFrame):
    _icons_cache = {}

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app

        # ===========================================================
        #  FUNCTION TO LOAD FILES (WORKS IN EXE + NORMAL PYTHON)
        # ===========================================================
        def resource_path(relative_path):
            """Return absolute path for EXE and normal run."""
            try:
                base_path = sys._MEIPASS    # EXE temp folder
            except Exception:
                # When running normally (not EXE)
                base_path = os.path.dirname(os.path.abspath(__file__))

            return os.path.join(base_path, relative_path)

        # ===========================================================
        #  LOAD ICONS FROM settings/ FOLDER
        # ===========================================================

        def _load_icon(rel_path, size=(100, 100)):
            cache_key = (rel_path, size)
            if cache_key in SettingsPage._icons_cache:
                return SettingsPage._icons_cache[cache_key]

            try:
                img = Image.open(resource_path(rel_path)).convert("RGBA")
                # Resize first to reduce pixel-loop size by ~400x (e.g. from 2000x2000 to 100x100)
                img = img.resize(size, Image.Resampling.LANCZOS)
                
                # Dynamically remove background color with anti-aliasing fade
                data = list(getattr(img, "get_flattened_data", img.getdata)())
                bg_color = data[0]
                new_data = []
                max_dist = 60.0
                for item in data:
                    dist = ((item[0] - bg_color[0])**2 + 
                            (item[1] - bg_color[1])**2 + 
                            (item[2] - bg_color[2])**2) ** 0.5
                    if dist < 10:
                        new_data.append((255, 255, 255, 0))
                    elif dist < max_dist:
                        alpha = int(((dist - 10) / (max_dist - 10)) * 255)
                        new_data.append((item[0], item[1], item[2], alpha))
                    else:
                        new_data.append(item)
                img.putdata(new_data)
                
                icon = ctk.CTkImage(dark_image=img, size=size)
                SettingsPage._icons_cache[cache_key] = icon
                return icon
            except Exception as e:
                print(f"Icon load error ({rel_path}):", e)
                return None

        self.airgauge_icon       = _load_icon("settings/airgauge.png",  (82, 110))
        self.machine_icon        = _load_icon("settings/machinesetup.png",    (120, 95))
        self.item_icon           = _load_icon("settings/item_master.png",      (100, 100))
        self.general_icon        = _load_icon("settings/componentsetup.png",   (100, 100))
        self.customer_icon       = _load_icon("settings/coustomer.png",        (100, 100))
        self.operator_icon       = _load_icon("settings/employee_master.png",  (120, 100))
        self.process_icon        = _load_icon("settings/process_master_1.png", (100, 100))
        self.machine_master_icon = _load_icon("settings/machine_master.png",   (120, 100))

        # ===========================================================
        #  PAGE BACKGROUND  (light gray like the mockup)
        # ===========================================================
        self.configure(fg_color="#F0F2F5")

        # ===========================================================
        #  HEADER BAR  (white bar with logo + title + green border)
        # ===========================================================
        header_bar = ctk.CTkFrame(self, fg_color="white", corner_radius=0, height=70)
        header_bar.pack(fill="x", side="top")
        header_bar.pack_propagate(False)

        # Cherry full logo on the LEFT has been removed as per user request

        # Centered title container (place so it stays centered regardless of logo width)
        title_center = ctk.CTkFrame(header_bar, fg_color="transparent")
        title_center.place(relx=0.5, rely=0.5, anchor="center")

        settings_lbl = ctk.CTkLabel(
            title_center, text="Settings",
            font=("Segoe UI", 24, "bold"),
            text_color="black"
        )
        settings_lbl.pack(side="left")

        # Thin black separator line below header
        sep = ctk.CTkFrame(self, fg_color="black", height=3, corner_radius=0)
        sep.pack(fill="x", side="top")

        # ===========================================================
        #  SCROLLABLE CONTENT AREA
        # ===========================================================
        scroll_area = ctk.CTkScrollableFrame(
            self, fg_color="#F0F2F5",
            scrollbar_button_color="#94a3b8",
            scrollbar_button_hover_color="#64748b",
            scrollbar_fg_color="#e2e8f0"
        )
        scroll_area.pack(fill="both", expand=True)

        # ===========================================================
        #  GRID CONTAINER  (3 columns, equal rows)
        # ===========================================================
        grid = ctk.CTkFrame(scroll_area, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=30, pady=28)

        for col in range(3):
            grid.grid_columnconfigure(col, weight=1, uniform="card_col")
        for row in range(3):
            grid.grid_rowconfigure(row, weight=1, uniform="card_row", minsize=150)

        self.text_labels = []  # store for resize

        # ===========================================================
        #  CARD TILE BUILDER
        # ===========================================================
        def make_card(icon_image, label_text, row, col, colspan=1):
            """White rounded card with icon, bold label, green underline bar."""
            outer = ctk.CTkFrame(grid, fg_color="transparent")
            outer.grid(row=row, column=col, columnspan=colspan,
                       padx=18, pady=18, sticky="nsew")
            # Allow content to drive size (no fixed height clipping)
            outer.grid_propagate(True)

            card = ctk.CTkFrame(
                outer,
                fg_color="transparent"
            )
            card.pack(fill="both", expand=True)

            # Inner centering frame so content is vertically centred
            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.place(relx=0.5, rely=0.5, anchor="center")

            # Icon
            if icon_image is not None:
                icon_lbl = ctk.CTkLabel(inner, image=icon_image, text="")
            else:
                icon_lbl = ctk.CTkLabel(
                    inner, text="\u2699",
                    font=("Segoe UI", 40, "bold"),
                    text_color="black"
                )
            icon_lbl.pack(pady=(0, 8))

            # Label
            text_lbl = ctk.CTkLabel(
                inner, text=label_text,
                font=("Segoe UI", 13, "bold"),
                text_color="#1A1A1A",
                anchor="center",
                justify="center"
            )
            text_lbl.pack(pady=(0, 6))

            # Black underline bar — centred
            bar = ctk.CTkFrame(inner, fg_color="black", height=4, corner_radius=2, width=36)
            bar.pack()

            # Hover / click bindings
            def on_enter(e, c=card):
                pass

            def on_leave(e, c=card):
                pass

            click_cb = lambda e, t=label_text: self.on_option_click(t)
            for w in (outer, card, inner, icon_lbl, text_lbl, bar):
                w.bind("<Button-1>", click_cb)
                w.bind("<Enter>", on_enter)
                w.bind("<Leave>", on_leave)

            self.text_labels.append((card, text_lbl))
            return card

        # ===========================================================
        #  CREATE 8 CARDS  — row 0 (3), row 1 (3), row 2 (2)
        # ===========================================================
        make_card(self.airgauge_icon,       "AirGauge Setup",   0, 0)
        make_card(self.item_icon,           "Item Master",      0, 1)
        make_card(self.general_icon,        "Component Setup",  0, 2)
        make_card(self.customer_icon,       "Customer Master",  1, 0)
        make_card(self.operator_icon,       "Employee Master",  1, 1)
        make_card(self.process_icon,        "Process Master",   1, 2)
        
        # Bottom row (2 cards)
        make_card(self.machine_master_icon, "Machine Master",   2, 0)
        make_card(None,                     "Shift Time",       2, 1)
        
        # ===========================================================
        #  FIX MOUSEWHEEL SCROLLING FOR NESTED FRAMES
        # ===========================================================
        def _bind_mousewheel(widget):
            def _on_mousewheel(event):
                try:
                    canvas = scroll_area._parent_canvas
                    if sys.platform.startswith("win"):
                        canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
                    elif sys.platform == "darwin":
                        canvas.yview_scroll(int(-1 * event.delta), "units")
                    else:
                        if event.num == 4: canvas.yview_scroll(-1, "units")
                        elif event.num == 5: canvas.yview_scroll(1, "units")
                except Exception:
                    pass
            
            # Bind events on this widget
            widget.bind("<MouseWheel>", _on_mousewheel, add="+")
            widget.bind("<Button-4>", _on_mousewheel, add="+")
            widget.bind("<Button-5>", _on_mousewheel, add="+")
            
            # Recurse into children
            for child in widget.winfo_children():
                _bind_mousewheel(child)
                
        # Apply recursive binding to the main grid containing the cards
        self.after(100, lambda: _bind_mousewheel(grid))


    def on_parent_resized(self):
        """Called by main app window resize to adjust layout if needed."""
        try:
            for card, label in self.text_labels:
                w = card.winfo_width()
                if w > 20:
                    label.configure(wraplength=w - 20)
        except Exception:
            pass

    # ===========================================================
    #  CLICK HANDLER
    # ===========================================================
    def on_option_click(self, name):
        if name == "Component Setup":
            self.app.load_component_setup()
        elif name == "AirGauge Setup":
            self.app.verify_password()
        elif name == "Settings":
            self.app.verify_settings_password()
        elif name == "Employee Master":
            self.app.load_operator_list()
        elif name == "Customer Master":
            self.app.load_customer_master()
        elif name == "Item Master":
            self.app.load_item_master()
        elif name == "Process Master":
            self.app.load_process_master()
        elif name == "Machine Master":
            self.app.load_machine_master()
        elif name == "Shift Time":
            self.app.load_shift_time_setup()
        else:
            messagebox.showinfo("Settings", f"You selected: {name}")


# ==========================================================
# Shift Time Setup Page
# ==========================================================
class ShiftTimePage(ctk.CTkFrame):
    def __init__(self, parent, app):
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
            width=180, font=("Segoe UI", 13, "bold"),
            fg_color="#10b981", text_color="white", button_color="#059669", button_hover_color="#047857",
            dropdown_font=("Segoe UI", 13), dropdown_fg_color="#ffffff", dropdown_text_color="#0f172a", dropdown_hover_color="#f1f5f9",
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
                    shift_name_val = f"{['A', 'B', 'C'][i]}"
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

    def open_clock_popup(self, entry_widget, target_var):
        root = self.winfo_toplevel()
        try:
            if hasattr(self, "_clock_overlay") and self._clock_overlay.winfo_exists():
                self._clock_overlay.destroy()
            if hasattr(self, "_clock_popup") and self._clock_popup.winfo_exists():
                self._clock_popup.destroy()
        except:
            pass

        overlay = tk.Toplevel(root)
        overlay.overrideredirect(True)
        overlay.geometry(f"{root.winfo_screenwidth()}x{root.winfo_screenheight()}+0+0")
        overlay.attributes("-alpha", 0.01)
        overlay.lift()
        self._clock_overlay = overlay
        
        popup = tk.Toplevel(root)
        self._clock_popup = popup
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        popup.configure(bg="#ffffff")
        
        popup_border = ctk.CTkFrame(popup, fg_color="#ffffff", border_color="#10b981", border_width=2, corner_radius=12)
        popup_border.pack(fill="both", expand=True)
        main_frame = ctk.CTkFrame(popup_border, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=4, pady=4)
        
        def close_all(event=None):
            try: popup.destroy()
            except: pass
            try: overlay.destroy()
            except: pass
            
        overlay.bind("<Button-1>", close_all)
        
        x = entry_widget.winfo_rootx()
        y = entry_widget.winfo_rooty() + entry_widget.winfo_height() + 5
        popup.geometry(f"+{x}+{y}")
        popup.lift(overlay)
        
        header_frame = ctk.CTkFrame(main_frame, fg_color="#10b981", corner_radius=8, height=36)
        header_frame.pack(fill="x", padx=5, pady=(5, 0))
        ctk.CTkLabel(header_frame, text="Select Time", font=("Segoe UI", 13, "bold"), text_color="white").pack(pady=4)
        
        time_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        time_frame.pack(side="top", fill="both", expand=True, padx=10, pady=10)
        
        curr_val = target_var.get().strip()
        curr_h, curr_m = 0, 0
        if curr_val and ":" in curr_val:
            try:
                parts = curr_val.split(":")
                curr_h = int(parts[0])
                curr_m = int(parts[1])
            except:
                pass
                
        selectors_container = tk.Frame(time_frame, bg="#ffffff")
        selectors_container.pack(fill="both", expand=True, padx=5, pady=2)
        
        hour_col = tk.Frame(selectors_container, bg="#ffffff")
        hour_col.pack(side="left", fill="both", expand=True, padx=5)
        h_title = tk.Label(hour_col, text="HOURS", font=("Segoe UI", 10, "bold"), fg="#10b981", bg="#ffffff")
        h_title.pack(anchor="center", pady=(0, 4))
        
        min_col = tk.Frame(selectors_container, bg="#ffffff")
        min_col.pack(side="left", fill="both", expand=True, padx=5)
        m_title = tk.Label(min_col, text="MINUTES", font=("Segoe UI", 10, "bold"), fg="#10b981", bg="#ffffff")
        m_title.pack(anchor="center", pady=(0, 4))
        
        def on_hour_select(h_val):
            try: curr_m_str = f"{min_selector.selected_val:02d}"
            except: curr_m_str = "00"
            target_var.set(f"{h_val:02d}:{curr_m_str}")
            
        def on_minute_select(m_val):
            try: curr_h_str = f"{hour_selector.selected_val:02d}"
            except: curr_h_str = "00"
            target_var.set(f"{curr_h_str}:{m_val:02d}")
            
        hour_selector = VerticalTimeSelector(
            hour_col, values=list(range(24)), current_val=curr_h, on_select=on_hour_select, 
            select_bg="#10b981", font_size=16, show_scrollbar=False
        )
        hour_selector.pack(fill="both", expand=True)
        
        min_selector = VerticalTimeSelector(
            min_col, values=list(range(60)), current_val=curr_m, on_select=on_minute_select,
            select_bg="#10b981", font_size=16, show_scrollbar=False
        )
        min_selector.pack(fill="both", expand=True)
        
        ok_frame = ctk.CTkFrame(time_frame, fg_color="transparent")
        ok_frame.pack(fill="x", padx=5, pady=(15, 5))
        
        ok_btn = ModernButton(
            ok_frame, text="Confirm", width=100, height=32,
            fg_color="#10b981", text_color="white", hover_color="#059669",
            command=close_all
        )
        ok_btn.pack(side="bottom")
        
        popup.bind("<Button-1>", lambda e: "break")
        
    def save_config(self):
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
                        messagebox.showerror("Shift Overlap", f"Shift '{name1}' and Shift '{name2}' overlap.\nPlease ensure shifts do not overlap.")
                        return
                    
        for name, s_m, e_m, st, en in intervals:
            new_config[name] = {"start": st, "end": en}
            
        save_shift_config(new_config)
        self.config = new_config
        messagebox.showinfo("Success", "Shift times saved successfully!")

    def go_back(self):
        self.app.load_settings()

# ==========================================================
# Component Setup Page
# ==========================================================
class ComponentSetupPage(ctk.CTkFrame):
    COMPONENT_FILE = "airgauge_component_config.json"
    ITEMS_FILE = "items.json"  # item master source (same file used by Page)
    CUSTOMERS_FILE = "customers.json"

    def __init__(self, parent, app):
            super().__init__(parent, fg_color=("white", "#1c1c1c"))
            self.app = app

            # memory structures
            self.comp_map = self.load_json()
            self.items_master = self._load_items_master()  # list of dicts from items.json
            # mapping helpers
            self._code_to_name = {str(it.get("code", "")).strip(): str(it.get("name", "")).strip() for it in self.items_master}
            self._display_list = self._build_display_list(self.items_master)  # e.g. ["Guide Plate (IC001)", ...]
            self.selected_channel = ctk.StringVar(value="CH1")

            # ---- Customers master ----
            self.customers_master = self._load_customers_master()
            self._cust_code_to_name = {
                str(c.get("code", "")).strip(): str(c.get("name", "")).strip()
                for c in self.customers_master
            }
            self._customer_display_list = self._build_customer_display_list(self.customers_master)

            self.comp_type = ctk.StringVar(value="Shaft")

            # UI state
            self.entry_vars = {}
            self.entries = []
            self.edit_index = None
            self.build_ui()



    # -------------------------
    # UI BUILD (ALL WIDGETS HERE)
    # -------------------------
    def build_ui(self):
        # ── Page background: white (matches ReportPage) ──
        self.configure(fg_color="#ffffff")

        # ====== HEADER ======
        header_strip = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0, border_width=0)
        header_strip.pack(fill="x")

        inner_hdr = ctk.CTkFrame(header_strip, fg_color="transparent")
        inner_hdr.pack(fill="x", padx=24, pady=(18, 16))

        # Left: Back button + Title
        left_block = ctk.CTkFrame(inner_hdr, fg_color="transparent")
        left_block.pack(side="left", fill="y", anchor="center")

        # Back Button — white glass + violet border (btn-secondary style)
        ctk.CTkButton(
            left_block,
            text="← Back",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=36,
            width=90,
            corner_radius=12,
            font=("Segoe UI", 12, "bold"),
            command=self.go_back
        ).pack(side="left", padx=(0, 20))

        # Title block
        title_container = ctk.CTkFrame(left_block, fg_color="transparent")
        title_container.pack(side="left", fill="y", anchor="center")

        ctk.CTkLabel(
            title_container,
            text="Component Setup",
            font=("Segoe UI", 24, "bold"),
            text_color="#0f172a",
            anchor="w"
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_container,
            text="Map AirGauge channels to items, tolerances, and customers.",
            font=("Segoe UI", 13),
            text_color="#64748b",
            anchor="w"
        ).pack(anchor="w", pady=(3, 0))

        # Right: Company Logo
        try:
            self.logo_img = self.app.get_cached_logo((144, 40))
            if self.logo_img:
                ctk.CTkLabel(inner_hdr, text="", image=self.logo_img).pack(side="right", padx=(10, 0))
        except Exception as e:
            print(f"Error loading logo in ComponentSetupPage: {e}")

        # ── GLASS PANEL — Form / Filter card (matches ReportPage filter_card) ──
        form_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",   # lavender ambient glow — same as ReportPage
            corner_radius=26
        )
        form_shadow.pack(fill="x", padx=20, pady=(14, 8))

        add_frame = ctk.CTkFrame(
            form_shadow,
            fg_color="#f8fafc",   # grey bg matching Report page
            corner_radius=24,
            border_width=1,
            border_color="#cbd5e1"  # grey border
        )
        add_frame.pack(fill="both", expand=True, padx=(1, 3), pady=(1, 3))

        # Card header row
        card_hdr = ctk.CTkFrame(add_frame, fg_color="transparent")
        card_hdr.pack(fill="x", padx=22, pady=(10, 6))

        ctk.CTkLabel(
            card_hdr,
            text="📋  Mapping Parameters",
            font=("Segoe UI", 16, "bold"),
            text_color="#1e293b",
            anchor="w"
        ).pack(side="left", anchor="w")

        # Temporary status label inside card header
        self.status_label = ctk.CTkLabel(
            card_hdr,
            text="",
            font=("Segoe UI", 12, "bold"),
            text_color="#43A047",
            anchor="e"
        )
        self.status_label.pack(side="right", padx=10)

        # Thin divider — grey
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x", padx=0)

        # ====== INPUTS GRID ======
        grid_container = ctk.CTkFrame(add_frame, fg_color="transparent")
        grid_container.pack(fill="x", padx=22, pady=(12, 10))
        for col in range(4):
            grid_container.grid_columnconfigure(col, weight=1, uniform="comp_col")

        def make_label(parent, txt):
            ctk.CTkLabel(
                parent,
                text=txt,
                font=("Segoe UI", 10, "bold"),
                text_color="#64748b",
                anchor="w"
            ).pack(anchor="w", pady=(0, 4))

        def get_cell(row, col, padx=(0, 14)):
            cell = ctk.CTkFrame(grid_container, fg_color="transparent")
            cell.grid(row=row, column=col, sticky="nsew", padx=padx, pady=(0, 8))
            return cell

        # --- Row 0 ---
        # Col 0: AirGauge ID (Combo)
        c00 = get_cell(0, 0)
        make_label(c00, "AirGauge ID")
        self.id_var = ctk.StringVar(value="AG1")
        self.id_dropdown = ModernSearchComboBox(
            c00,
            variable=self.id_var,
            values=["AG1"],  # fallback
            height=32
        )
        self.id_dropdown.pack(fill="x")
        self.refresh_airgauge_ids()

        # Col 1: Channel (Combo)
        c01 = get_cell(0, 1)
        make_label(c01, "Channel")
        self.channel_dropdown = ModernSearchComboBox(
            c01,
            variable=self.selected_channel,
            values=["CH1", "CH2", "CH3", "CH4"],
            height=32
        )
        self.channel_dropdown.pack(fill="x")

        # Col 2: Item Selection (Combo)
        c02 = get_cell(0, 2)
        make_label(c02, "Item (Code)")
        self.item_var = ctk.StringVar(value=self._display_list[0] if self._display_list else "")
        self.item_dropdown = ModernSearchComboBox(
            c02,
            variable=self.item_var,
            values=self._display_list,
            height=32
        )
        self.item_dropdown.pack(fill="x")

        # Col 3: Customer (Combo)
        c03 = get_cell(0, 3, padx=(0, 0))
        make_label(c03, "Customer (Code)")
        self.cust_var = ctk.StringVar(value=self._customer_display_list[0] if self._customer_display_list else "")
        self.customer_dropdown = ModernSearchComboBox(
            c03,
            variable=self.cust_var,
            values=self._customer_display_list,
            height=32
        )
        self.customer_dropdown.pack(fill="x")

        # --- Row 1 ---
        # Col 0: Type (Combo)
        c10 = get_cell(1, 0)
        make_label(c10, "Component Type")
        self.type_dropdown = ModernSearchComboBox(
            c10,
            variable=self.comp_type,
            values=["Shaft", "Hole"],
            height=32
        )
        self.type_dropdown.pack(fill="x")

        def add_entry(parent, key, label_txt):
            make_label(parent, label_txt)
            var = ctk.StringVar()
            self.entry_vars[key] = var
            e = ctk.CTkEntry(
                parent,
                textvariable=var,
                height=32,
                corner_radius=12,
                border_width=1,
                border_color="#cbd5e1",
                fg_color="#ffffff",
                text_color="#1e293b",
                font=("Segoe UI", 12)
            )

            def on_write(*args):
                raw = var.get()
                if not raw:
                    return
                
                # Restrict to valid characters only (no aggressive auto-formatting while typing)
                filtered = ''.join(c for c in raw if c.isdigit() or c in '.-')
                if filtered.count('.') > 1:
                    parts = filtered.split('.')
                    filtered = parts[0] + '.' + ''.join(parts[1:])
                
                if raw != filtered:
                    var.set(filtered)
                        
            var.trace_add("write", on_write)

            def format_on_focusout(event):
                val = var.get()
                if not val:
                    return
                try:
                    # If user typed numbers without a dot (e.g. '0250080'), insert it at the 4th position
                    if '.' not in val and len(val) >= 4:
                        val = val[:3] + '.' + val[3:]
                        
                    f_val = float(val)
                    formatted = f"{f_val:08.4f}"
                    var.set(formatted)
                except ValueError:
                    pass

            e.bind("<FocusOut>", format_on_focusout)

            e.pack(fill="x")
            self.entries.append(e)
            return e

        # Col 1: Drawing
        c11 = get_cell(1, 1)
        self.drawing_e = add_entry(c11, "drawing_value", "Drawing Value")

        # Col 2: Low Tol
        c12 = get_cell(1, 2)
        self.low_tol_e = add_entry(c12, "low_tolerance", "Low Tolerance (mm)")

        # Col 3: High Tol
        c13 = get_cell(1, 3, padx=(0, 0))
        self.high_tol_e = add_entry(c13, "high_tolerance", "High Tolerance (mm)")

        # ── Thin divider + action buttons (same as ReportPage) ──────────────
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x")

        actions_bar = ctk.CTkFrame(add_frame, fg_color="transparent")
        actions_bar.pack(fill="x", padx=22, pady=(8, 12))

        buttons_wrapper = ctk.CTkFrame(actions_bar, fg_color="transparent")
        buttons_wrapper.pack(side="right")

        # Save Button — btn-primary style: violet
        self.save_btn = ctk.CTkButton(
            buttons_wrapper,
            text="💾  Save Config",
            text_color="#ffffff",
            fg_color="#475569",
            hover_color="#334155",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.save_data
        )
        self.save_btn.pack(side="left", padx=(0, 8))

        # Edit Setup — btn-secondary style: white glass + violet border
        self.edit_btn = ctk.CTkButton(
            buttons_wrapper,
            text="✏️  Edit Setup",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._edit_selected,
            state="disabled"
        )
        self.edit_btn.pack(side="left", padx=(0, 8))

        # Delete Button — white glass + red border (matches "Delete Selected" in ReportPage)
        self.delete_btn = ctk.CTkButton(
            buttons_wrapper,
            text="🗑️  Delete Selected",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=32,
            width=158,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.delete_selected,
            state="disabled"
        )
        self.delete_btn.pack(side="left")

        # ====== TABLE (flat grey — matches ReportPage _build_table_area exactly) ======
        table_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        table_shadow.pack(fill="both", expand=True, padx=0, pady=0)

        table_card = ctk.CTkFrame(
            table_shadow,
            fg_color="#f8fafc",
            corner_radius=0,
            border_width=0
        )
        table_card.pack(fill="both", expand=True, padx=0, pady=0)

        # Section label — RESULTS SHOWCASE style
        ctk.CTkLabel(
            table_card,
            text="COMPONENT RECORDS",
            font=("Segoe UI", 10, "bold"),
            text_color="#94a3b8",
            anchor="w"
        ).pack(side="top", anchor="w", padx=18, pady=(8, 4))

        # Try import tksheet
        try:
            from tksheet import Sheet
            SheetClass = Sheet
        except Exception:
            try:
                import tksheet
                SheetClass = tksheet.Sheet
            except Exception:
                SheetClass = None

        if SheetClass is not None:
            self.use_tksheet = True
            cols = ["S.No", "AirGauge ID", "Channel", "Item", "Type", "Drawing", "Low Tol", "High Tol", "Customer"]
            
            self.sheet = SheetClass(
                table_card,
                headers=cols,
                show_x_scrollbar=False,
                show_y_scrollbar=True,
                show_row_index=False
            )
            try:
                self.sheet.set_options(
                    table_bg="#f8fafc",
                    frame_bg="#f8fafc",
                    grid_color="#cbd5e1",
                    show_vertical_grid=False,
                    show_horizontal_grid=True,
                    show_row_index=False,
                    header_bg="#f1f5f9",
                    header_fg="#0f172a",
                    header_grid_color="#cbd5e1",
                    show_vertical_header_grid=False,
                    show_horizontal_header_grid=True,
                    font=("Segoe UI", 11, "normal"),
                    header_font=("Segoe UI", 11, "bold"),
                    row_height=44,
                    header_height=38,
                    select_bg="#e2e8f0",
                    select_fg="#0f172a",
                    selected_cells_border_color="#94a3b8"
                )
            except Exception as e:
                print("Error setting options for Component Setup sheet:", e)

            # Center align all columns and headers
            try:
                self.sheet.align_columns(columns=list(range(len(cols))), align="center", align_header=True)
            except Exception as e:
                print("Error setting column alignment on Component Setup sheet:", e)

            self.sheet.pack(side="top", fill="both", expand=True, padx=12, pady=(4, 14))

            self.col_weights = [5, 11, 8, 24, 7, 11, 9, 9, 22]
            
            def do_resize(event=None):
                w = table_card.winfo_width() - 42
                if w > 100:
                    total_w = sum(self.col_weights)
                    for i, wt in enumerate(self.col_weights):
                        try:
                            self.sheet.column_width(column=i, width=max(44, int(w * wt / total_w)))
                        except:
                            pass
                    try:
                        self.sheet.refresh()
                    except:
                        pass

            table_card._resize_timer = None
            def on_configure(event=None):
                if getattr(table_card, "_resize_timer", None):
                    try:
                        table_card.after_cancel(table_card._resize_timer)
                    except:
                        pass
                table_card._resize_timer = table_card.after(80, do_resize)

            table_card.bind("<Configure>", on_configure)
            try:
                self.sheet.bind("<Configure>", on_configure)
            except:
                pass
            
            # Bind events on sheet selection/edit
            try:
                self.sheet.enable_bindings(("single_select", "row_select", "arrowkeys", "copy", "select_all", "right_click_popup_menu"))
                extra_bindings = [
                    ("row_select", lambda event=None: self.on_row_select()),
                    ("deselect_all", lambda event=None: self.on_row_select()),
                    ("select_all", lambda event=None: self.on_row_select()),
                    ("drag_select_rows", lambda event=None: self.on_row_select())
                ]
                self.sheet.extra_bindings(extra_bindings)
                self.sheet.bind("<ButtonRelease-1>", lambda e: self.on_row_select())
                self.sheet.bind("<KeyRelease>", lambda e: self.on_row_select())
                self.sheet.bind("<Double-1>", lambda e: self._edit_selected())
            except Exception:
                pass

        else:
            # Treeview fallback
            self.use_tksheet = False
            self.sheet = None
            self.tree = ttk.Treeview(table_card, columns=("ag_id", "ch", "item", "type", "drawing", "low", "high", "cust"), show="headings", selectmode="browse")
            self.tree.heading("ag_id", text="AirGauge ID"); self.tree.column("ag_id", width=110, anchor="center")
            self.tree.heading("ch", text="Channel"); self.tree.column("ch", width=80, anchor="center")
            self.tree.heading("item", text="Item"); self.tree.column("item", width=240, anchor="w")
            self.tree.heading("type", text="Type"); self.tree.column("type", width=70, anchor="center")
            self.tree.heading("drawing", text="Drawing"); self.tree.column("drawing", width=110, anchor="w")
            self.tree.heading("low", text="Low Tol"); self.tree.column("low", width=90, anchor="center")
            self.tree.heading("high", text="High Tol"); self.tree.column("high", width=90, anchor="center")
            self.tree.heading("cust", text="Customer"); self.tree.column("cust", width=220, anchor="w")
            vsb = ttk.Scrollbar(table_card, orient="vertical", command=self.tree.yview)
            hsb = ttk.Scrollbar(table_card, orient="horizontal", command=self.tree.xview)
            self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
            self.tree.grid(row=0, column=0, sticky="nsew")
            vsb.grid(row=0, column=1, sticky="ns")
            hsb.grid(row=1, column=0, sticky="ew")
            self.tree.bind("<Double-1>", lambda e: self._edit_selected())
            self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_row_select())

        self.refresh_table()

    def highlight_entry(self, entry, active):
        try:
            if active:
                entry.configure(border_width=2, border_color="#007B43")
                self.animate_glow(entry, 0)
            else:
                entry.configure(border_width=1, border_color="#007B43")
        except Exception:
            pass

    def animate_glow(self, entry, step):
        try:
            if self.focus_get() != entry:
                return
        except Exception:
            return
        wave_colors = ["#007B43", "#005C32", "#43A047", "#388E3C", "#005C32", "#007B43"]
        entry.configure(border_color=wave_colors[step % len(wave_colors)])
        self.after(150, lambda: self.animate_glow(entry, step + 1))

    def focus_next_field(self, current_index, save_on_last=True):
        if current_index + 1 < len(self.entries):
            self.entries[current_index + 1].focus_set()
        else:
            if save_on_last:
                self.save_data()
            else:
                self.entries[0].focus_set()

    def focus_prev_field(self, current_index):
        if current_index > 0:
            self.entries[current_index - 1].focus_set()

    # ------------------------------------------------------------
    # ---------------- JSON LOAD / SAVE for COMPONENTS -----------
    # ------------------------------------------------------------
    def load_json(self):
        try:
            conn = sqlite3.connect(data_path("component_setup.db"))
            cursor = conn.cursor()
            comp_map = {}
            try:
                cursor.execute("SELECT airgauge_id, channel, drawing_value, properties FROM component_setup")
                rows = cursor.fetchall()
                for ag_id, ch, dv, props_str in rows:
                    if ag_id not in comp_map: comp_map[ag_id] = {}
                    if ch not in comp_map[ag_id]: comp_map[ag_id][ch] = {}
                    try: comp_map[ag_id][ch][dv] = json.loads(props_str)
                    except: comp_map[ag_id][ch][dv] = {}
            except sqlite3.OperationalError:
                cursor.execute("SELECT airgauge_id, channel, properties FROM component_setup")
                rows = cursor.fetchall()
                for ag_id, ch, props_str in rows:
                    if ag_id not in comp_map: comp_map[ag_id] = {}
                    if ch not in comp_map[ag_id]: comp_map[ag_id][ch] = {}
                    try: 
                        p = json.loads(props_str)
                        dv = p.get("drawing_value", "DEFAULT")
                        comp_map[ag_id][ch][dv] = p
                    except: pass
            conn.close()
            return comp_map
        except Exception:
            return {}

    def save_json(self):
        try:
            conn = sqlite3.connect(data_path("component_setup.db"))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM component_setup")
            for ag_id, ch_data in self.comp_map.items():
                for ch, dv_data in ch_data.items():
                    for dv, props in dv_data.items():
                        cursor.execute("INSERT INTO component_setup (airgauge_id, channel, drawing_value, properties) VALUES (?, ?, ?, ?)",
                                       (ag_id, ch, dv, json.dumps(props)))
            conn.commit()
            conn.close()
        except Exception as e:
            messagebox.showerror("Save Failed", f"Could not save component setup: {e}")

    # ------------------------------------------------------------
    # ---------------- ITEM MASTER LOADING HELPERS --------------
    # ------------------------------------------------------------
    def _load_items_master(self):
        """Read items from DB (Item Master). Returns list of dicts."""
        try:
            conn = sqlite3.connect(data_path("items.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT code, drawing_no, name, revision_no FROM items")
            rows = cursor.fetchall()
            conn.close()
            return [{"code": r[0], "drawing": r[1] or "", "name": r[2] or "", "revision": r[3] or ""} for r in rows]
        except Exception:
            return []

    def _build_display_list(self, items):
        """Return list of 'Name (Code)' strings for dropdown."""
        out = []
        for it in items:
            code = str(it.get("code", "")).strip()
            name = str(it.get("name", "")).strip()
            if name and code:
                out.append(f"{name} ({code})")
            elif name:
                out.append(name)
            elif code:
                out.append(code)
        return out

    def _split_display_to_code_name(self, display_text):
        """Given 'Name (Code)' return (code, name). Best-effort parsing."""
        if not display_text:
            return None, None
        # If user selected display that matches exact pattern
        if "(" in display_text and display_text.endswith(")"):
            try:
                name_part, code_part = display_text.rsplit("(", 1)
                code = code_part[:-1].strip()
                name = name_part.strip()
                return code, name
            except Exception:
                pass
        # Fallback: try to find code by name lookup
        # If exact name found among master items, return matching code
        for it in self.items_master:
            if str(it.get("name", "")).strip().lower() == display_text.strip().lower():
                return str(it.get("code", "")).strip(), str(it.get("name", "")).strip()
        return None, display_text.strip()
    def _on_customer_selected_by_user(self):
        try:
            sel = self.customer_dropdown.get()
            if sel and sel not in self._customer_display_list:
                self.customer_dropdown.configure(
                    values=self._customer_display_list + [sel]
                )
        except Exception:
            pass

    def _on_customer_entry_typed(self, event=None):
        try:
            entry = getattr(self.customer_dropdown, "_entry", None)
            if not entry:
                return
            q = entry.get().strip().lower()
            if not q:
                self.customer_dropdown.configure(values=self._customer_display_list)
                return

            filtered = []
            for c in self.customers_master:
                code = str(c.get("code", "")).strip()
                name = str(c.get("name", "")).strip()
                if q in code.lower() or q in name.lower():
                    filtered.append(f"{name} ({code})")
            self.customer_dropdown.configure(values=filtered or self._customer_display_list)
        except Exception:
            pass
    # ------------------------------------------------------------
    # ---------------- CUSTOMER MASTER HELPERS -------------------
    # ------------------------------------------------------------
    def _load_customers_master(self):
        try:
            conn = sqlite3.connect(data_path("customers.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT code, name, description, email, phone FROM customers")
            rows = cursor.fetchall()
            conn.close()
            return [{"code": r[0], "name": r[1] or "", "description": r[2] or "", "email": r[3] or "", "phone": r[4] or ""} for r in rows]
        except Exception:
            return []

    def _build_customer_display_list(self, customers):
        out = []
        for c in customers:
            code = str(c.get("code", "")).strip()
            name = str(c.get("name", "")).strip()
            if name and code:
                out.append(f"{name} ({code})")
            elif name:
                out.append(name)
            elif code:
                out.append(code)
        return out

    def _split_customer_display(self, display_text):
        if not display_text:
            return None, None
        if "(" in display_text and display_text.endswith(")"):
            try:
                name, code = display_text.rsplit("(", 1)
                return code[:-1].strip(), name.strip()
            except Exception:
                pass
        for c in self.customers_master:
            if str(c.get("name", "")).strip().lower() == display_text.lower():
                return str(c.get("code", "")).strip(), str(c.get("name", "")).strip()
        return None, display_text.strip()

    # ------------------------------------------------------------
    # ------------------ CORE LOGIC: load/save -------------------
    # ------------------------------------------------------------
    def _on_airgauge_changed(self):
        # When AirGauge ID selection changes: reload master items (in case updated) and load channel data
        self.items_master = self._load_items_master()
        self._code_to_name = {str(it.get("code", "")).strip(): str(it.get("name", "")).strip() for it in self.items_master}
        self._display_list = self._build_display_list(self.items_master)
        try:
            self.item_dropdown.configure(values=self._display_list)
        except Exception:
            pass
        self.load_channel_data()

    def _on_item_selected_by_user(self):
        """User explicitly selected an item from dropdown — nothing automatic here, just keep value for save."""
        # No-op; selection will be read by save_data() or when switching channel.
        # But keep dropdown consistent (refresh list on selection)
        try:
            sel = self.item_dropdown.get()
            if sel and sel not in self._display_list:
                # refresh values to include typed selection if it matches pattern
                vals = list(self._display_list) + [sel]
                self.item_dropdown.configure(values=vals)
        except Exception:
            pass

    def _on_item_entry_typed(self, event=None):
        """Filter the item_dropdown list on typed substring (search both code & name). Best-effort using internal entry."""
        try:
            entry_widget = getattr(self.item_dropdown, "_entry", None)
            if entry_widget is None:
                return
            q = entry_widget.get().strip().lower()
            if not q:
                self.item_dropdown.configure(values=self._display_list)
                return
            filtered = []
            for it in self.items_master:
                code = str(it.get("code", "")).strip()
                name = str(it.get("name", "")).strip()
                if q in code.lower() or q in name.lower():
                    filtered.append(f"{name} ({code})" if name and code else (name or code))
            # avoid empty list (combo expects at least [])
            self.item_dropdown.configure(values=filtered or self._display_list)
        except Exception:
            pass

    def load_channel_data(self):
        """Keep entry fields empty even when AirGauge ID or Channel changes.
        There is no need for auto-entering values from stored specs.
        """
        for var in self.entry_vars.values():
            var.set("")
        try:
            self.item_dropdown.set("")
        except Exception:
            try:
                entry_widget = getattr(self.item_dropdown, "_entry", None)
                if entry_widget:
                    entry_widget.delete(0, "end")
            except Exception:
                pass
        try:
            self.customer_dropdown.configure(values=self._customer_display_list)
            self.customer_dropdown.set("")
        except Exception:
            try:
                entry_widget = getattr(self.customer_dropdown, "_entry", None)
                if entry_widget:
                    entry_widget.delete(0, "end")
            except Exception:
                pass
        self.comp_type.set("Shaft")


    def save_data(self):
        """Save all component data to JSON and update table."""
        ag_id = self.id_dropdown.get().strip()
        ch = self.selected_channel.get().strip()
        draw = self.entry_vars["drawing_value"].get().strip()
        low = self.entry_vars["low_tolerance"].get().strip()
        high = self.entry_vars["high_tolerance"].get().strip()

        if not ag_id:
            messagebox.showerror("Error", "Please select an AirGauge ID.")
            return
        if not draw or not low or not high:
            messagebox.showerror("Error", "All fields (Drawing, Low, High) are required.")
            return
        # strict number validation (must be convertible to float, not empty)
        def is_number(value):
            try:
                float(value)
                return True
            except:
                return False

        if not (is_number(draw) and is_number(low) and is_number(high)):
            messagebox.showerror(
                "Invalid Input",
                "Drawing value, Low tolerance, and High tolerance must be valid numbers."
            )
            return


        # read currently selected item (parse to code & name)
        selected_display = ""
        try:
            selected_display = self.item_dropdown.get().strip()
        except Exception:
            # fallback to internal entry
            try:
                entry_widget = getattr(self.item_dropdown, "_entry", None)
                selected_display = entry_widget.get().strip() if entry_widget else ""
            except Exception:
                selected_display = ""

        item_code, item_name = self._split_display_to_code_name(selected_display)
        # if code missing but name exists, try reverse lookup in master
        if not item_code and item_name:
            # find code by name (exact match)
            for it in self.items_master:
                if str(it.get("name", "")).strip().lower() == item_name.strip().lower():
                    item_code = str(it.get("code", "")).strip()
                    break

        # ---- Customer parsing ----
        customer_display = ""
        try:
            customer_display = self.customer_dropdown.get().strip()
        except Exception:
            pass

        cust_code, cust_name = self._split_customer_display(customer_display)

        # If in edit mode, get the old keys and delete them if they changed
        if getattr(self, "edit_index", None) is not None:
            data_list = []
            for old_ag, ch_data in self.comp_map.items():
                for old_ch, dv_data in ch_data.items():
                    for old_dv in dv_data.keys():
                        data_list.append((old_ag, old_ch, old_dv))
            if self.edit_index < len(data_list):
                old_ag, old_ch, old_dv = data_list[self.edit_index]
                if (old_ag != ag_id or old_ch != ch or old_dv != draw) and old_ag in self.comp_map and old_ch in self.comp_map[old_ag] and old_dv in self.comp_map[old_ag][old_ch]:
                    del self.comp_map[old_ag][old_ch][old_dv]
                    if not self.comp_map[old_ag][old_ch]:
                        del self.comp_map[old_ag][old_ch]
                    if not self.comp_map[old_ag]:
                        del self.comp_map[old_ag]

        # Prepare map for ag_id
        if ag_id not in self.comp_map:
            self.comp_map[ag_id] = {}
        if ch not in self.comp_map[ag_id]:
            self.comp_map[ag_id][ch] = {}

        # determine update or new
        is_update = False
        if draw in self.comp_map[ag_id][ch]:
            is_update = True

        # store values (store both code & name as requested)
        self.comp_map[ag_id][ch][draw] = {
            "drawing_value": draw,
            "low_tolerance": low,
            "high_tolerance": high,
            "item_code": item_code or "",
            "item_name": item_name or "",
            "customer_code": cust_code or "",
            "customer_name": cust_name or "",
            "type": self.comp_type.get()
        }


        # persist
        self.save_json()
        # refresh table and indicate which row to highlight
        self.refresh_table(highlight=(ag_id, ch))
        # refresh other pages that depend on IDs (unchanged)
        try:
            self.app.refresh_id_dependent_pages()
        except Exception:
            pass

        # ── Refresh comp_json everywhere so LiveData picks up item/customer immediately ──
        try:
            global COMP_MAP
            COMP_MAP = load_component_map()
            self.app.comp_json = self.app._load_comp_json()
            if hasattr(self.app, 'live_data_page'):
                self.app.live_data_page.comp_json = self.app.live_data_page.load_component_json()
        except Exception as e:
            print(f"Comp refresh error: {e}")

        # show friendly message
        if is_update:
            self.show_temp_status("✏️ Updated existing config", "#FFA000")
        else:
            self.show_temp_status("✅ Saved new config", "#43A047")
        # --- AUTO-ADD TO RUN CHART ---
        try:
            state_file = data_path("runchat_state.json")
            if os.path.exists(state_file):
                with open(state_file, "r") as f:
                    s = json.load(f)
            else:
                s = {"chart_count": 0, "saved_selections": []}
                
            found = False
            for sel in s.get("saved_selections", []):
                if sel.get("air_id") == ag_id and sel.get("channel") == ch and sel.get("drawing_value") == draw:
                    found = True
                    break
            if not found:
                s.setdefault("saved_selections", []).append({
                    "air_id": ag_id,
                    "channel": ch,
                    "drawing_value": draw
                })
                s["chart_count"] = len(s["saved_selections"])
                with open(state_file, "w") as f:
                    json.dump(s, f, indent=2)
                
            # Tell RunChatPage to completely reload charts (both new and updated setups)
            try:
                if hasattr(self.app, "runchat_page") and hasattr(self.app.runchat_page, "reload_charts"):
                    self.app.runchat_page.reload_charts()
            except Exception as e:
                print(f"Error reloading runchart: {e}")
        except Exception as e:
            print("Failed to auto-update runchat state:", e)



        # reset inputs (keeps item selection behavior consistent)
        self.reset_form()

    def _get_selected_index(self):
        try:
            row_idx = None
            selected = self.sheet.get_selected_rows()
            if selected:
                row_idx = next(iter(selected))
            else:
                selected_cells = self.sheet.get_selected_cells()
                if selected_cells:
                    row_idx = next(iter(selected_cells))[0]
            if row_idx is not None:
                data = self.sheet.get_sheet_data()
                if 0 <= row_idx < len(data):
                    return row_idx
        except Exception:
            pass
        return None

    def delete_selected(self):
        idx = self._get_selected_index()
        if idx is None:
            messagebox.showwarning("No Selection", "Please select a row to delete.")
            return

        data = self.sheet.get_sheet_data()
        if idx >= len(data):
            return
        values = data[idx]
        if len(values) < 8:
            return

        # Column 1 is AirGauge ID, Column 2 is Channel (because Column 0 is S.No)
        air_id = str(values[1]).strip()
        channel = str(values[2]).strip().upper()
        draw = str(values[5]).strip()

        if not messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to delete config for\nAirGauge {air_id} ({channel}) [Drawing: {draw}]?"
        ):
            return

        try:
            if air_id in self.comp_map and channel in self.comp_map[air_id] and draw in self.comp_map[air_id][channel]:
                del self.comp_map[air_id][channel][draw]
                if not self.comp_map[air_id][channel]:
                    del self.comp_map[air_id][channel]
                if not self.comp_map[air_id]:
                    del self.comp_map[air_id]
                self.save_json()
                self.refresh_table()
                self.show_temp_status("🗑 Deleted Successfully", "#E53935")
                self.reset_form()
                self.comp_map = self.load_json()
                return
            else:
                messagebox.showwarning("Not Found", f"No matching entry found for {air_id} ({channel}) [Drawing: {draw}].")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to delete: {e}")

    def refresh_airgauge_ids(self):
        """Just refresh the AirGauge dropdown values (useful after ItemMaster updates)."""
        try:
            conn = sqlite3.connect(data_path("airgauge_master.db"))
            ids = [str(r[0]) for r in conn.execute("SELECT airgauge_id FROM airgauge_master").fetchall()]
            conn.close()
            if not ids:
                ids = [f"AG{i}" for i in range(1, 11)]
            self.id_dropdown.configure(values=ids)
        except Exception:
            pass

    def refresh_table(self, highlight=None):
        """Show all saved component configurations including Item Name (only)."""
        data = []
        i = 1
        
        def fmt(v):
            if not v: return ""
            try: return f"{float(v):08.4f}"
            except Exception: return str(v)
            
        for ag_id, ch_data in self.comp_map.items():
            for ch, dv_data in ch_data.items():
                for dv, vals in dv_data.items():
                    item_name = vals.get("item_name", "")
                    customer_name = vals.get("customer_name", "")
                    data.append([
                        i,
                        ag_id,
                        ch,
                        item_name,
                        vals.get("type", "Shaft"),
                        fmt(vals.get("drawing_value", dv)),
                        fmt(vals.get("low_tolerance", "")),
                        fmt(vals.get("high_tolerance", "")),
                        customer_name
                    ])
                    i += 1

        try:
            self.sheet.set_sheet_data(data)
            
            # Reapply proportional sizes
            try:
                w = self.sheet.master.winfo_width() - 42
                if w > 100:
                    total_w = sum(self.col_weights)
                    for idx, wt in enumerate(self.col_weights):
                        try: self.sheet.column_width(column=idx, width=max(44, int(w * wt / total_w)))
                        except: pass
            except Exception:
                pass
                
            self.sheet.refresh()
            
            # Re-apply row highlights
            if highlight:
                for idx, row in enumerate(data):
                    if (row[1], row[2]) == highlight:
                        self.sheet.highlight_rows(rows=[idx], bg="#E8F5EE", redraw=True)
                        self.after(1500, lambda r=idx: self.sheet.dehighlight_rows(r, redraw=True))
                        break
        except Exception:
            pass

    def on_row_select(self, event=None):
        if getattr(self, "_select_timer", None) is not None:
            try:
                self.after_cancel(self._select_timer)
            except Exception:
                pass
        self._select_timer = self.after(50, self._process_selection_change)

    def _process_selection_change(self):
        self._select_timer = None
        idx = self._get_selected_index()
        target_state = "normal" if idx is not None else "disabled"
        try:
            if self.delete_btn.cget("state") != target_state:
                self.delete_btn.configure(state=target_state)
        except Exception:
            pass
        self._update_edit_btn_state()

    def on_row_click(self, event=None):
        """When a row is clicked, load data into form (including item)."""
        idx = self._get_selected_index()
        if idx is None:
            return

        data = self.sheet.get_sheet_data()
        if idx >= len(data):
            return
        values = data[idx]
        if len(values) < 8:
            return

        try:
            s_no, air_id, ch, item_name, comp_type, draw, low, high, customer_name = values
        except ValueError:
            s_no = values[0]
            air_id, ch, item_name, comp_type, draw, low, high, customer_name = values[1], values[2], values[3], values[4], values[5], values[6], values[7], values[8]

        # Update form fields
        try:
            self.id_dropdown.set(str(air_id))
        except Exception:
            pass
        try:
            self.selected_channel.set(str(ch).upper())
        except Exception:
            pass

        # find code if possible (reverse lookup by name)
        item_code = ""
        if item_name:
            for it in self.items_master:
                if str(it.get("name", "")).strip().lower() == str(item_name).strip().lower():
                    item_code = str(it.get("code", "")).strip()
                    break

        # set item dropdown to 'Name (Code)' if code present else name
        display_val = f"{item_name} ({item_code})" if item_code else item_name
        try:
            self.item_dropdown.configure(values=self._display_list)
            self.item_dropdown.set(display_val)
        except Exception:
            try:
                entry_widget = getattr(self.item_dropdown, "_entry", None)
                if entry_widget:
                    entry_widget.delete(0, "end")
                    entry_widget.insert(0, display_val)
            except Exception:
                pass
        # ---- Load customer into dropdown ----
        customer_code = ""
        if customer_name:
            for c in self.customers_master:
                if str(c.get("name", "")).strip().lower() == str(customer_name).strip().lower():
                    customer_code = str(c.get("code", "")).strip()
                    break

        customer_display = f"{customer_name} ({customer_code})" if customer_code else customer_name
        try:
            self.customer_dropdown.configure(values=self._customer_display_list)
            self.customer_dropdown.set(customer_display)
        except Exception:
            try:
                entry_widget = getattr(self.customer_dropdown, "_entry", None)
                if entry_widget:
                    entry_widget.delete(0, "end")
                    entry_widget.insert(0, customer_display)
            except Exception:
                pass

        self.comp_type.set(str(comp_type))
        self.entry_vars["drawing_value"].set(str(draw))
        self.entry_vars["low_tolerance"].set(str(low))
        self.entry_vars["high_tolerance"].set(str(high))

        self.delete_btn.configure(state="normal")

    def show_temp_status(self, text, color):
        self.status_label.configure(text=text, text_color=color)
        self.fade_status_opacity(1.0)

    def fade_status_opacity(self, opacity):
        if opacity <= 0:
            self.status_label.configure(text="")
            return
        # keep color as provided (no alpha blending complexity)
        self.after(100, lambda: self.fade_status_opacity(opacity - 0.1))

    def reset_form(self):
        for var in self.entry_vars.values():
            var.set("")
        self.selected_channel.set("CH1")
        # reload ids and master lists
        try:
            self.refresh_airgauge_ids()
        except Exception:
            pass
        # reload items master list (in case it changed)
        self.items_master = self._load_items_master()
        self._display_list = self._build_display_list(self.items_master)
        try:
            self.item_dropdown.configure(values=self._display_list)
            self.item_dropdown.set("")  # clear selection
        except Exception:
            pass

        try:
            self.customers_master = self._load_customers_master()
            self._customer_display_list = self._build_customer_display_list(self.customers_master)
        except Exception:
            pass
        self.edit_index = None
        try:
            self.save_btn.configure(text="💾 Save Setup")
        except Exception:
            pass
        self._update_edit_btn_state()
        
    def _update_edit_btn_state(self, event=None):
        try:
            if getattr(self, "edit_index", None) is not None:
                if self.edit_btn.cget("text") != "Unsave Changes" or self.edit_btn.cget("state") != "normal":
                    self.edit_btn.configure(text="Unsave Changes", state="normal")
            else:
                target_text = "✏️ Edit Setup"
                idx = self._get_selected_index()
                target_state = "normal" if idx is not None else "disabled"
                if self.edit_btn.cget("text") != target_text or self.edit_btn.cget("state") != target_state:
                    self.edit_btn.configure(text=target_text, state=target_state)
        except Exception:
            pass

    def _edit_selected(self):
        if getattr(self, "edit_index", None) is not None:
            self.reset_form()
            return
            
        idx = self._get_selected_index()
        if idx is None:
            return
        self.edit_index = idx
        self.on_row_click()
        try:
            self.save_btn.configure(text="Update Setup")
        except Exception:
            pass
        self._update_edit_btn_state()

    def go_back(self, event=None):
        try:
            self.app.load_settings_page()
        except:
            try: self.app.load_settings()
            except: pass

    def destroy(self):
        super().destroy()

    def _update_dropdown_values(self):
        try:
            self.customer_dropdown.configure(values=self._customer_display_list)
            self.customer_dropdown.set("")
        except Exception:
            pass

#=============================================================
#------------------Machine Master-----------------------------
#=============================================================
class MachineMasterPage(ctk.CTkFrame):
    FNAME = "machines.json"

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=("white", "#1c1c1c"))
        self.app = app

        self.machines = []
        self.search_var = tk.StringVar()
        self.use_tksheet = False
        self.sheet = None
        self.tree = None

        # Proportional weights: [S.No, Code, Name, Description]
        self.col_weights = [5, 15, 30, 50]

        self.edit_index = None
        self.load_machine_data()
        self.build_ui()
        self.refresh_table()

    # ----------------------------------------------------
    # JSON HANDLING
    # ----------------------------------------------------
    def _get_data_path(self):
        return os.path.join(os.getcwd(), self.FNAME)

    def load_machine_data(self):
        try:
            conn = sqlite3.connect(data_path("machine_master.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT code, name, description FROM machine_master")
            rows = cursor.fetchall()
            conn.close()
            self.machines = [{"code": r[0], "name": r[1], "desc": r[2] or ""} for r in rows]
        except Exception as e:
            messagebox.showerror("Load Failed", f"Could not load data from DB: {e}")
            self.machines = []

    # ----------------------------------------------------
    # BUILD UI
    # ----------------------------------------------------
    def build_ui(self):
        # Page background: white (matches ReportPage)
        self.configure(fg_color="#ffffff")

        # ====== HEADER ======
        header_strip = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0, border_width=0)
        header_strip.pack(fill="x")

        inner_hdr = ctk.CTkFrame(header_strip, fg_color="transparent")
        inner_hdr.pack(fill="x", padx=24, pady=(18, 16))

        # Left: Back button + Title
        left_block = ctk.CTkFrame(inner_hdr, fg_color="transparent")
        left_block.pack(side="left", fill="y", anchor="center")

        # Back Button — white glass + violet border
        ctk.CTkButton(
            left_block,
            text="← Back",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=36,
            width=90,
            corner_radius=12,
            font=("Segoe UI", 12, "bold"),
            command=self.go_back
        ).pack(side="left", padx=(0, 20))

        # Title block
        title_container = ctk.CTkFrame(left_block, fg_color="transparent")
        title_container.pack(side="left", fill="y", anchor="center")

        ctk.CTkLabel(
            title_container,
            text="Machine Master",
            font=("Segoe UI", 24, "bold"),
            text_color="#0f172a",
            anchor="w"
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_container,
            text="Add, edit, and manage your machine records.",
            font=("Segoe UI", 13),
            text_color="#64748b",
            anchor="w"
        ).pack(anchor="w", pady=(3, 0))

        # Right: Company Logo
        try:
            self.logo_img = self.app.get_cached_logo((144, 40))
            if self.logo_img:
                ctk.CTkLabel(inner_hdr, text="", image=self.logo_img).pack(side="right", padx=(10, 0))
        except Exception as e:
            print(f"Error loading logo in MachineMasterPage: {e}")

        # ====== GLASS PANEL — Form / Filter card ======
        form_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",   # lavender shadow
            corner_radius=26
        )
        form_shadow.pack(fill="x", padx=20, pady=(14, 8))

        add_frame = ctk.CTkFrame(
            form_shadow,
            fg_color="#f8fafc",
            corner_radius=24,
            border_width=1,
            border_color="#cbd5e1"
        )
        add_frame.pack(fill="both", expand=True, padx=(1, 3), pady=(1, 3))

        # Card header row
        card_hdr = ctk.CTkFrame(add_frame, fg_color="transparent")
        card_hdr.pack(fill="x", padx=22, pady=(10, 6))

        ctk.CTkLabel(
            card_hdr,
            text="📋  Machine Details",
            font=("Segoe UI", 16, "bold"),
            text_color="#1e293b",
            anchor="w"
        ).pack(side="left", anchor="w")

        # Divider
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x", padx=0)

        # ====== FORM GRID ======
        form_grid = ctk.CTkFrame(add_frame, fg_color="transparent")
        form_grid.pack(fill="x", padx=22, pady=(12, 0))
        for col in range(4):
            form_grid.grid_columnconfigure(col, weight=1, uniform="form_col")

        def make_label(parent, txt):
            ctk.CTkLabel(
                parent,
                text=txt,
                font=("Segoe UI", 10, "bold"),
                text_color="#64748b",
                anchor="w"
            ).pack(anchor="w", pady=(0, 4))

        def make_entry(parent):
            e = ctk.CTkEntry(
                parent,
                height=32,
                corner_radius=12,
                border_width=1,
                border_color="#cbd5e1",
                fg_color="#ffffff",
                text_color="#1e293b",
                font=("Segoe UI", 12)
            )
            e.pack(fill="x")
            return e

        def get_form_cell(row, col, padx=(0, 14), columnspan=1):
            cell = ctk.CTkFrame(form_grid, fg_color="transparent")
            cell.grid(row=row, column=col, columnspan=columnspan, sticky="nsew", padx=padx, pady=(0, 8))
            return cell

        # Code + Name + Description in a nice grid
        c00 = get_form_cell(0, 0)
        make_label(c00, "Machine Code")
        self.code_e = make_entry(c00)

        c01 = get_form_cell(0, 1)
        make_label(c01, "Machine Name")
        self.name_e = make_entry(c01)

        c02 = get_form_cell(0, 2, padx=(0, 0), columnspan=2)
        make_label(c02, "Description")
        self.desc_e = make_entry(c02)

        # Thin divider + action buttons
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x")

        actions_bar = ctk.CTkFrame(add_frame, fg_color="transparent")
        actions_bar.pack(fill="x", padx=22, pady=(8, 12))

        # Search bar on the left
        search_frame = ctk.CTkFrame(actions_bar, fg_color="transparent")
        search_frame.pack(side="left")

        ctk.CTkLabel(
            search_frame,
            text="🔍  Search:",
            font=("Segoe UI", 11, "bold"),
            text_color="#64748b",
            anchor="w"
        ).pack(side="left", padx=(0, 6))

        search_e = ctk.CTkEntry(
            search_frame,
            textvariable=self.search_var,
            width=220,
            height=32,
            corner_radius=12,
            border_width=1,
            border_color="#cbd5e1",
            fg_color="#ffffff",
            text_color="#1e293b",
            font=("Segoe UI", 12)
        )
        search_e.pack(side="left")
        search_e.bind("<KeyRelease>", lambda e: self.refresh_table())
        search_e.bind("<FocusIn>", lambda e, ent=search_e: self.highlight_entry(ent, True))
        search_e.pack_propagate(False)
        search_e.bind("<FocusOut>", lambda e, ent=search_e: self.highlight_entry(ent, False))

        buttons_wrapper = ctk.CTkFrame(actions_bar, fg_color="transparent")
        buttons_wrapper.pack(side="right")

        # Add Button — btn-primary style
        self.action_btn = ctk.CTkButton(
            buttons_wrapper,
            text="➕  Add Machine",
            text_color="#ffffff",
            fg_color="#475569",
            hover_color="#334155",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._on_action_clicked
        )
        self.action_btn.pack(side="left", padx=(0, 8))

        # Edit Button — btn-secondary style
        self.edit_btn = ctk.CTkButton(
            buttons_wrapper,
            text="✏️  Edit Machine",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._edit_selected,
            state="disabled"
        )
        self.edit_btn.pack(side="left", padx=(0, 8))

        # Delete Button — red secondary style
        self.del_btn = ctk.CTkButton(
            buttons_wrapper,
            text="🗑️  Delete Selected",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=32,
            width=158,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._delete_selected,
            state="disabled"
        )
        self.del_btn.pack(side="left")

        # Bind focus highlights
        for entry in (self.code_e, self.name_e, self.desc_e):
            entry.bind("<FocusIn>", lambda e, ent=entry: self.highlight_entry(ent, True))
            entry.bind("<FocusOut>", lambda e, ent=entry: self.highlight_entry(ent, False))

        # ====== TABLE (flat grey — matches ReportPage) ======
        table_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        table_shadow.pack(fill="both", expand=True, padx=0, pady=0)

        table_card = ctk.CTkFrame(
            table_shadow,
            fg_color="#f8fafc",
            corner_radius=0,
            border_width=0
        )
        table_card.pack(fill="both", expand=True, padx=0, pady=0)

        ctk.CTkLabel(
            table_card,
            text="MACHINE RECORDS",
            font=("Segoe UI", 10, "bold"),
            text_color="#94a3b8",
            anchor="w"
        ).pack(side="top", anchor="w", padx=18, pady=(8, 4))

        # Try import tksheet
        try:
            from tksheet import Sheet
            SheetClass = Sheet
        except Exception:
            try:
                SheetClass = tksheet.Sheet
            except Exception:
                SheetClass = None

        cols = ["S.No", "Machine Code", "Machine Name", "Description"]

        if SheetClass is not None:
            self.use_tksheet = True
            self.sheet = SheetClass(
                table_card,
                headers=cols,
                show_x_scrollbar=False,
                show_y_scrollbar=True,
                show_row_index=False
            )
            try:
                self.sheet.set_options(
                    table_bg="#f8fafc",
                    frame_bg="#f8fafc",
                    grid_color="#cbd5e1",
                    show_vertical_grid=False,
                    show_horizontal_grid=True,
                    show_row_index=False,
                    header_bg="#f1f5f9",
                    header_fg="#0f172a",
                    header_grid_color="#cbd5e1",
                    show_vertical_header_grid=False,
                    show_horizontal_header_grid=True,
                    font=("Segoe UI", 11, "normal"),
                    header_font=("Segoe UI", 11, "bold"),
                    row_height=44,
                    header_height=38,
                    select_bg="#e2e8f0",
                    select_fg="#0f172a",
                    selected_cells_border_color="#94a3b8"
                )
            except Exception as e:
                print("Error setting options for Machine Master sheet:", e)

            # Center align all columns and headers
            try:
                self.sheet.align_columns(columns=list(range(len(cols))), align="center", align_header=True)
            except Exception as e:
                print("Error setting column alignment on Machine Master sheet:", e)

            self.sheet.pack(side="top", fill="both", expand=True, padx=12, pady=(4, 14))

            def do_resize(event=None):
                w = table_card.winfo_width() - 42
                if w > 100:
                    total_w = sum(self.col_weights)
                    for i, wt in enumerate(self.col_weights):
                        try:
                            self.sheet.column_width(column=i, width=max(44, int(w * wt / total_w)))
                        except:
                            pass
                    try:
                        self.sheet.refresh()
                    except:
                        pass

            table_card._resize_timer = None
            def on_configure(event=None):
                if getattr(table_card, "_resize_timer", None):
                    try:
                        table_card.after_cancel(table_card._resize_timer)
                    except:
                        pass
                table_card._resize_timer = table_card.after(80, do_resize)

            table_card.bind("<Configure>", on_configure)
            try:
                self.sheet.bind("<Configure>", on_configure)
            except:
                pass
            
            # Bind events on sheet selection/edit
            try:
                self.sheet.enable_bindings(("single_select", "row_select", "arrowkeys", "copy", "select_all", "right_click_popup_menu"))
                extra_bindings = [
                    ("row_select", lambda event=None: self.on_row_select()),
                    ("deselect_all", lambda event=None: self.on_row_select()),
                    ("select_all", lambda event=None: self.on_row_select()),
                    ("drag_select_rows", lambda event=None: self.on_row_select())
                ]
                self.sheet.extra_bindings(extra_bindings)
                self.sheet.bind("<ButtonRelease-1>", lambda e: self.on_row_select())
                self.sheet.bind("<KeyRelease>", lambda e: self.on_row_select())
                self.sheet.bind("<Double-1>", lambda e: self._edit_selected())
            except Exception:
                pass

        else:
            self.use_tksheet = False
            self.sheet = None

            self.tree = ttk.Treeview(
                table_card,
                columns=("s_no", "code", "name", "desc"),
                show="headings",
                selectmode="browse",
            )
            self.tree.heading("s_no", text="S.No"); self.tree.column("s_no", width=80, anchor="center")
            self.tree.heading("code", text="Machine Code"); self.tree.column("code", width=220, anchor="center")
            self.tree.heading("name", text="Machine Name"); self.tree.column("name", width=300, anchor="w")
            self.tree.heading("desc", text="Description"); self.tree.column("desc", width=500, anchor="w")

            vsb = ttk.Scrollbar(table_card, orient="vertical", command=self.tree.yview)
            hsb = ttk.Scrollbar(table_card, orient="horizontal", command=self.tree.xview)

            self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

            self.tree.grid(row=0, column=0, sticky="nsew")
            vsb.grid(row=0, column=1, sticky="ns")
            hsb.grid(row=1, column=0, sticky="ew")

            self.tree.bind("<Double-1>", lambda e: self._edit_selected())
            self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_row_select())

        self.after(80, self.refresh_table)


    # ----------------------------------------------------
    # UTILITIES
    # ----------------------------------------------------
    def _get_selected_index(self):
        try:
            if self.use_tksheet and self.sheet is not None:
                selected = self.sheet.get_selected_rows()
                row_idx = None
                if selected:
                    row_idx = next(iter(selected))
                else:
                    selected_cells = self.sheet.get_selected_cells()
                    if selected_cells:
                        row_idx = next(iter(selected_cells))[0]
                if row_idx is not None:
                    data = self.sheet.get_sheet_data()
                    if 0 <= row_idx < len(data):
                        # Column 1 is Machine Code when S.No is in Column 0
                        code = self.sheet.get_cell_data(row_idx, 1)
                        for i, rec in enumerate(self.machines):
                            if str(rec.get("code", "")) == str(code):
                                return i
                return None
            else:
                sel = self.tree.selection()
                if not sel:
                    return None
                vals = self.tree.item(sel[0], "values")
                code = str(vals[1]) # Column 1 is Code
                for i, rec in enumerate(self.machines):
                    if str(rec.get("code", "")) == code:
                        return i
        except Exception:
            return None

    def _clear_inputs(self):
        try:
            self.code_e.delete(0, "end")
            self.name_e.delete(0, "end")
            self.desc_e.delete(0, "end")
        except:
            pass
        self.edit_index = None
        try:
            self.action_btn.configure(text="➕ Add Machine")
        except:
            pass
        self._update_edit_btn_state()

    def on_row_select(self, event=None):
        if getattr(self, "_select_timer", None) is not None:
            try:
                self.after_cancel(self._select_timer)
            except Exception:
                pass
        self._select_timer = self.after(50, self._process_selection_change)

    def _process_selection_change(self):
        self._select_timer = None
        idx = self._get_selected_index()
        target_state = "normal" if idx is not None else "disabled"
        try:
            if self.del_btn.cget("state") != target_state:
                self.del_btn.configure(state=target_state)
        except Exception:
            pass
        self._update_edit_btn_state()

    def _update_edit_btn_state(self, event=None):
        try:
            if getattr(self, "edit_index", None) is not None:
                if self.edit_btn.cget("text") != "Unsave Changes" or self.edit_btn.cget("state") != "normal":
                    self.edit_btn.configure(text="Unsave Changes", state="normal")
            else:
                target_text = "✏️  Edit Machine"
                idx = self._get_selected_index()
                target_state = "normal" if idx is not None else "disabled"
                if self.edit_btn.cget("text") != target_text or self.edit_btn.cget("state") != target_state:
                    self.edit_btn.configure(text=target_text, state=target_state)
        except Exception:
            pass

    def _edit_selected(self):
        if getattr(self, "edit_index", None) is not None:
            self._clear_inputs()
            return

        idx = self._get_selected_index()
        if idx is None:
            return
        
        self.edit_index = idx
        rec = self.machines[idx]
        
        self._clear_inputs()
        self.edit_index = idx
        try:
            self.code_e.insert(0, str(rec.get("code", "")))
            self.name_e.insert(0, str(rec.get("name", "")))
            self.desc_e.insert(0, str(rec.get("desc", "")))
        except Exception:
            pass
        
        try:
            self.action_btn.configure(text="Update Machine")
        except Exception:
            pass
        self._update_edit_btn_state()

    # ----------------------------------------------------
    # ADD / UPDATE / DELETE
    # ----------------------------------------------------
    def _on_action_clicked(self):
        code = self.code_e.get().strip()
        name = self.name_e.get().strip()
        desc = self.desc_e.get().strip()

        if not code:
            messagebox.showwarning("Validation", "Code is required.")
            return

        if not name:
            messagebox.showwarning("Validation", "Name is required.")
            return
            
        if not (code.isdigit() and len(code) == 2):
            messagebox.showwarning("Validation", "Invalid Machine Code. Machine Code must be exactly a 2-digit number.")
            return

        if getattr(self, "edit_index", None) is None:
            # ADD MODE
            if any(str(m.get("code", "")) == code for m in self.machines):
                messagebox.showwarning("Validation", "Code already exists.")
                return

            try:
                conn = sqlite3.connect(data_path("machine_master.db"))
                cursor = conn.cursor()
                cursor.execute("INSERT INTO machine_master (code, name, description) VALUES (?, ?, ?)",
                               (code, name, desc))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("DB Error", f"Failed to add machine: {e}")
                return

            self.load_machine_data()
            self.refresh_table()

            new_idx = next((i for i, m in enumerate(self.machines) if str(m["code"]) == code), len(self.machines) - 1)

            try:
                self.after(120, lambda: self._blink_new_row(new_idx))
                self.after(180, lambda: self._fade_row(new_idx))
            except:
                pass

            self._clear_inputs()
            self.code_e.focus_set()

            try:
                self.app.status_label.configure(text=f"Machine Added: {code} ✅")
            except:
                pass

        else:
            # EDIT MODE
            idx = self.edit_index
            old_m = self.machines[idx]
            old_code = old_m.get("code")

            try:
                conn = sqlite3.connect(data_path("machine_master.db"))
                cursor = conn.cursor()
                cursor.execute("UPDATE machine_master SET code=?, name=?, description=? WHERE code=?",
                               (code, name, desc, old_code))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("DB Error", f"Failed to update machine: {e}")
                return

            self.load_machine_data()
            self.refresh_table()

            def _restore():
                try:
                    if self.use_tksheet:
                        self.sheet.select_row(idx)
                except:
                    pass

            self.after(80, _restore)

            self._clear_inputs()
            self.edit_index = None
            self.action_btn.configure(text="➕ Add Machine")

            try:
                self.app.status_label.configure(text=f"Machine Updated: {code} ✅")
            except:
                pass

    def _delete_selected(self):
        idx = self._get_selected_index()
        if idx is None:
            messagebox.showwarning("No Selection", "Select a row to delete.")
            return

        rec = self.machines[idx]

        if not messagebox.askyesno(
            "Confirm Delete", f"Delete machine '{rec.get('name')}' (Code: {rec.get('code')})?"
        ):
            return

        try:
            conn = sqlite3.connect(data_path("machine_master.db"))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM machine_master WHERE code=?", (rec.get('code'),))
            conn.commit()
            conn.close()
        except Exception as e:
            messagebox.showerror("DB Error", f"Failed to delete machine: {e}")
            return

        self.load_machine_data()
        self.refresh_table()
        self._clear_inputs()

        try:
            self.app.status_label.configure(text=f"Deleted {rec.get('code')} ✅")
        except:
            pass

    # ----------------------------------------------------
    # POPUP EDITOR
    # ----------------------------------------------------
    def _open_editor_dialog(self, mode="edit", index=None):
        if mode not in ("edit", "add"):
            return

        win = ctk.CTkToplevel(self)
        win.title("Edit Machine" if mode == "edit" else "Add Machine")
        center_toplevel_window(win, 580, 320, self)
        win.grab_set()

        frm = ctk.CTkFrame(win)
        frm.pack(fill="both", expand=True, padx=12, pady=12)

        ctk.CTkLabel(frm, text="Code:", font=("Segoe UI", 11)).grid(
            row=0, column=0, sticky="w", padx=6, pady=6
        )
        code_e = ctk.CTkEntry(frm, width=300)
        code_e.grid(row=0, column=1, sticky="w", padx=6, pady=6)

        ctk.CTkLabel(frm, text="Name:", font=("Segoe UI", 11)).grid(
            row=1, column=0, sticky="w", padx=6, pady=6
        )
        name_e = ctk.CTkEntry(frm, width=420)
        name_e.grid(row=1, column=1, sticky="w", padx=6, pady=6)

        ctk.CTkLabel(frm, text="Description:", font=("Segoe UI", 11)).grid(
            row=2, column=0, sticky="w", padx=6, pady=6
        )
        desc_e = ctk.CTkEntry(frm, width=420)
        desc_e.grid(row=2, column=1, sticky="w", padx=6, pady=6)

        if mode == "edit" and index is not None:
            rec = self.machines[index]
            code_e.insert(0, rec.get("code", ""))
            name_e.insert(0, rec.get("name", ""))
            desc_e.insert(0, rec.get("desc", ""))

        btnf = ctk.CTkFrame(frm, fg_color="transparent")
        btnf.grid(row=3, column=0, columnspan=2, pady=(12, 0))

        def save_btn():
            code = code_e.get().strip()
            name = name_e.get().strip()
            desc = desc_e.get().strip()

            if not code or not name:
                messagebox.showwarning("Validation", "Code and Name required.")
                return

            if mode == "edit":
                if not messagebox.askyesno(
                    "Confirm Update", f"Apply changes to {code}?"
                ):
                    return

                old_code = self.machines[index].get("code")
                try:
                    conn = sqlite3.connect(data_path("machine_master.db"))
                    cursor = conn.cursor()
                    cursor.execute("UPDATE machine_master SET code=?, name=?, description=? WHERE code=?",
                                   (code, name, desc, old_code))
                    conn.commit()
                    conn.close()
                except Exception as e:
                    messagebox.showerror("DB Error", f"Failed to update machine: {e}")
                    return

            else:
                if any(str(m.get("code", "")) == code for m in self.machines):
                    messagebox.showwarning("Validation", "Code already exists.")
                    return
                try:
                    conn = sqlite3.connect(data_path("machine_master.db"))
                    cursor = conn.cursor()
                    cursor.execute("INSERT INTO machine_master (code, name, description) VALUES (?, ?, ?)",
                                   (code, name, desc))
                    conn.commit()
                    conn.close()
                except Exception as e:
                    messagebox.showerror("DB Error", f"Failed to add machine: {e}")
                    return

            self.load_machine_data()
            self.refresh_table()
            win.destroy()

        ModernButton(btnf, text="Save", fg_color="#43A047", command=save_btn).pack(
            side="left", padx=8
        )
        ModernButton(btnf, text="Cancel", fg_color="#E53935", command=win.destroy).pack(
            side="left", padx=8
        )

    # ----------------------------------------------------
    # ANIMATIONS
    # ----------------------------------------------------
    def _blink_new_row(self, row_index):
        if not (self.use_tksheet and self.sheet):
            return
        try:
            self.sheet.highlight_rows(rows=[row_index], bg="#FFF176")
            self.after(500, lambda: self.sheet.highlight_rows(rows=[row_index], bg=None))
        except:
            pass

    def _fade_row(self, row_index):
        if not (self.use_tksheet and self.sheet):
            return

        try:
            start = (255, 245, 120)
            end = (255, 255, 255)
            steps = 12
            interval = 15

            def fade(i=0):
                if i > steps:
                    return
                r = int(start[0] + (end[0] - start[0]) * i / steps)
                g = int(start[1] + (end[1] - start[1]) * i / steps)
                b = int(start[2] + (end[2] - start[2]) * i / steps)
                self.sheet.highlight_rows(rows=[row_index], bg=f"#{r:02x}{g:02x}{b:02x}")
                self.after(interval, lambda: fade(i + 1))

            fade()

        except:
            pass

    # ----------------------------------------------------
    # REFRESH TABLE
    # ----------------------------------------------------
    def refresh_table(self):
        query = self.search_var.get().strip().lower()

        def match(rec):
            return (
                query in rec.get("code", "").lower()
                or query in rec.get("name", "").lower()
                or query in rec.get("desc", "").lower()
            )

        if self.use_tksheet:
            try:
                matched_machines = [m for m in self.machines if match(m)]
                data = [
                    [i + 1, m.get("code", ""), m.get("name", ""), m.get("desc", "")]
                    for i, m in enumerate(matched_machines)
                ]
                self.sheet.set_sheet_data(data)

                # Reapply proportional sizes
                try:
                    w = self.sheet.master.winfo_width() - 42
                    if w > 100:
                        total_w = sum(self.col_weights)
                        for idx, wt in enumerate(self.col_weights):
                            try:
                                self.sheet.column_width(column=idx, width=max(44, int(w * wt / total_w)))
                            except:
                                pass
                except:
                    pass

                self.sheet.refresh()

            except Exception as e:
                print("Error in MachineMasterPage.refresh_table:", e)

        else:
            try:
                for r in self.tree.get_children():
                    self.tree.delete(r)

                idx = 1
                for rec in self.machines:
                    if not match(rec):
                        continue

                    self.tree.insert(
                        "",
                        "end",
                        values=(idx, rec.get("code", ""), rec.get("name", ""), rec.get("desc", "")),
                    )
                    idx += 1
            except:
                pass

    # ----------------------------------------------------
    # RESET
    # ----------------------------------------------------
    def reset_form(self):
        self._clear_inputs()
        self.edit_index = None
        try:
            self.action_btn.configure(text="➕ Add Machine")
        except:
            pass

    def go_back(self, event=None):
        try:
            self.app.load_settings_page()
        except:
            try: self.app.load_settings()
            except: pass

    def highlight_entry(self, entry, active):
        try:
            if active:
                entry.configure(border_width=2, border_color="#007B43")
                self.animate_glow(entry, 0)
            else:
                entry.configure(border_width=1, border_color="#007B43")
        except Exception:
            pass

    def animate_glow(self, entry, step):
        try:
            if self.focus_get() != entry:
                return
        except Exception:
            return
        wave_colors = ["#007B43", "#005C32", "#43A047", "#388E3C", "#005C32", "#007B43"]
        entry.configure(border_color=wave_colors[step % len(wave_colors)])
        self.after(250, lambda: self.animate_glow(entry, step + 1))

    def destroy(self):
        super().destroy()

#=============================================================
#---------------ITEM MASTER-----------------------------------
#=============================================================
        
class ItemMasterPage(ctk.CTkFrame):
    """
    Item Master Page
    Fields:
      - Item Code
      - Item Name
      - drawing no
      - revision no
    Storage: items.json
    """
    FNAME = "items.json"

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=("white", "#1c1c1c"))
        self.app = app
        self.items = []  # list of dicts
        self.search_var = tk.StringVar()
        self.use_tksheet = False
        self.sheet = None
        self.tree = None
        self.resize_sheet = lambda event=None: None
        self._col_widths = [130, 550, 212, 212]  # default widths
        self.edit_index = None
        self.load_item_data()
        self.build_ui()
        self.refresh_table()
        try:
            self.after(60, self.resize_sheet)
        except Exception:
            pass

    # -------------------------
    # JSON helpers
    # -------------------------
    def _get_data_path(self):
        return os.path.join(os.getcwd(), self.FNAME)

    def load_item_data(self):
        try:
            conn = sqlite3.connect(data_path("items.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT code, drawing_no, name, revision_no FROM items")
            rows = cursor.fetchall()
            conn.close()
            self.items = [
                {"code": r[0], "drawing": r[1] or "", "name": r[2] or "", "revision": r[3] or ""}
                for r in rows
            ]
        except Exception as e:
            messagebox.showerror("Load Error", f"Failed to load items from DB: {e}")
            self.items = []

    # -------------------------
    # UI
    # -------------------------
    def build_ui(self):
        # ── Page background: white (matches ReportPage) ──
        self.configure(fg_color="#ffffff")

        # ── Full-width white header bar ───────────────────────────────────────
        header_strip = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0, border_width=0)
        header_strip.pack(fill="x")

        inner_hdr = ctk.CTkFrame(header_strip, fg_color="transparent")
        inner_hdr.pack(fill="x", padx=24, pady=(18, 16))

        # Left: Back button + Title
        left_block = ctk.CTkFrame(inner_hdr, fg_color="transparent")
        left_block.pack(side="left", fill="y", anchor="center")

        # Back Button — white glass + violet border (btn-secondary style)
        ctk.CTkButton(
            left_block,
            text="← Back",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=36,
            width=90,
            corner_radius=12,
            font=("Segoe UI", 12, "bold"),
            command=self.go_back
        ).pack(side="left", padx=(0, 20))

        # Title block
        title_container = ctk.CTkFrame(left_block, fg_color="transparent")
        title_container.pack(side="left", fill="y", anchor="center")

        ctk.CTkLabel(
            title_container,
            text="Item Master",
            font=("Segoe UI", 24, "bold"),
            text_color="#0f172a",
            anchor="w"
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_container,
            text="Add, edit, and manage your item records.",
            font=("Segoe UI", 13),
            text_color="#64748b",
            anchor="w"
        ).pack(anchor="w", pady=(3, 0))

        # Right: Company Logo
        try:
            self.logo_img = self.app.get_cached_logo((144, 40))
            if self.logo_img:
                ctk.CTkLabel(inner_hdr, text="", image=self.logo_img).pack(side="right", padx=(10, 0))
        except Exception as e:
            print(f"Error loading logo in ItemMasterPage: {e}")

        # ── GLASS PANEL — Form / Filter card (matches ReportPage filter_card) ──
        form_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",   # lavender ambient glow — same as ReportPage
            corner_radius=26
        )
        form_shadow.pack(fill="x", padx=20, pady=(14, 8))

        add_frame = ctk.CTkFrame(
            form_shadow,
            fg_color="#f8fafc",
            corner_radius=24,
            border_width=1,
            border_color="#cbd5e1"
        )
        add_frame.pack(fill="both", expand=True, padx=(1, 3), pady=(1, 3))

        # Card header row
        card_hdr = ctk.CTkFrame(add_frame, fg_color="transparent")
        card_hdr.pack(fill="x", padx=22, pady=(10, 6))

        ctk.CTkLabel(
            card_hdr,
            text="📋  Item Details",
            font=("Segoe UI", 16, "bold"),
            text_color="#1e293b",
            anchor="w"
        ).pack(side="left", anchor="w")

        # Thin divider — same as ReportPage
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x", padx=0)

        # ── Form grid ────────────────────────────────────────────────────────
        form_grid = ctk.CTkFrame(add_frame, fg_color="transparent")
        form_grid.pack(fill="x", padx=22, pady=(12, 0))
        for col in range(4):
            form_grid.grid_columnconfigure(col, weight=1, uniform="form_col")

        def make_label(parent, txt):
            ctk.CTkLabel(
                parent,
                text=txt,
                font=("Segoe UI", 10, "bold"),
                text_color="#64748b",
                anchor="w"
            ).pack(anchor="w", pady=(0, 4))

        def make_entry(parent):
            e = ctk.CTkEntry(
                parent,
                height=32,
                corner_radius=12,
                border_width=1,
                border_color="#cbd5e1",
                fg_color="#ffffff",
                text_color="#1e293b",
                font=("Segoe UI", 12)
            )
            e.pack(fill="x")
            return e

        def get_form_cell(row, col, padx=(0, 14)):
            cell = ctk.CTkFrame(form_grid, fg_color="transparent")
            cell.grid(row=row, column=col, sticky="nsew", padx=padx, pady=(0, 8))
            return cell

        # Row 0
        c00 = get_form_cell(0, 0)
        make_label(c00, "Item Code")
        self.code_e = make_entry(c00)

        c01 = get_form_cell(0, 1)
        make_label(c01, "Drawing No")
        self.drawing_e = make_entry(c01)

        c02 = get_form_cell(0, 2)
        make_label(c02, "Item Name")
        self.name_e = make_entry(c02)

        c03 = get_form_cell(0, 3, padx=(0, 0))
        make_label(c03, "Revision No")
        self.revision_e = make_entry(c03)

        # ── Thin divider + action buttons (same as ReportPage) ──────────────
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x")

        actions_bar = ctk.CTkFrame(add_frame, fg_color="transparent")
        actions_bar.pack(fill="x", padx=22, pady=(8, 12))

        # Search bar on the left
        search_frame = ctk.CTkFrame(actions_bar, fg_color="transparent")
        search_frame.pack(side="left")

        ctk.CTkLabel(
            search_frame,
            text="🔍  Search:",
            font=("Segoe UI", 11, "bold"),
            text_color="#64748b",
            anchor="w"
        ).pack(side="left", padx=(0, 6))

        search_e = ctk.CTkEntry(
            search_frame,
            textvariable=self.search_var,
            width=220,
            height=32,
            corner_radius=12,
            border_width=1,
            border_color="#cbd5e1",
            fg_color="#ffffff",
            text_color="#1e293b",
            font=("Segoe UI", 12)
        )
        search_e.pack(side="left")
        search_e.bind("<KeyRelease>", lambda e: self.refresh_table())
        search_e.bind("<FocusIn>", lambda e, ent=search_e: self.highlight_entry(ent, True))
        search_e.bind("<FocusOut>", lambda e, ent=search_e: self.highlight_entry(ent, False))

        buttons_wrapper = ctk.CTkFrame(actions_bar, fg_color="transparent")
        buttons_wrapper.pack(side="right")

        # Add Item — btn-primary style: violet (matches "Analyze Data" btn)
        self.action_btn = ctk.CTkButton(
            buttons_wrapper,
            text="➕  Add Item",
            text_color="#ffffff",
            fg_color="#475569",
            hover_color="#334155",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._on_action_clicked
        )
        self.action_btn.pack(side="left", padx=(0, 8))

        # Edit Item — btn-secondary style: white glass + violet border
        self.edit_btn = ctk.CTkButton(
            buttons_wrapper,
            text="✏️  Edit Item",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._edit_selected,
            state="disabled"
        )
        self.edit_btn.pack(side="left", padx=(0, 8))

        # Delete — white glass + red border (matches "Delete Selected" in ReportPage)
        self.del_btn = ctk.CTkButton(
            buttons_wrapper,
            text="🗑️  Delete Selected",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=32,
            width=158,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._delete_selected,
            state="disabled"
        )
        self.del_btn.pack(side="left")

        # ====== TABLE (flat grey — matches ReportPage exactly) ======
        table_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        table_shadow.pack(fill="both", expand=True, padx=0, pady=0)

        table_card = ctk.CTkFrame(
            table_shadow,
            fg_color="#f8fafc",
            corner_radius=0,
            border_width=0
        )
        table_card.pack(fill="both", expand=True, padx=0, pady=0)

        # Section label — RESULTS SHOWCASE style
        ctk.CTkLabel(
            table_card,
            text="ITEM RECORDS",
            font=("Segoe UI", 10, "bold"),
            text_color="#94a3b8",
            anchor="w"
        ).pack(side="top", anchor="w", padx=18, pady=(8, 4))

        # Try import tksheet
        try:
            from tksheet import Sheet
            SheetClass = Sheet
        except Exception:
            try:
                SheetClass = tksheet.Sheet
            except Exception:
                SheetClass = None

        if SheetClass is not None:
            self.use_tksheet = True
            cols = ["S.No", "Item Code", "Item Name", "Drawing No", "Revision No"]
            
            self.sheet = SheetClass(
                table_card,
                headers=cols,
                show_x_scrollbar=False,
                show_y_scrollbar=True,
                show_row_index=False
            )
            try:
                self.sheet.set_options(
                    table_bg="#f8fafc",
                    frame_bg="#f8fafc",
                    grid_color="#cbd5e1",
                    show_vertical_grid=False,
                    show_horizontal_grid=True,
                    show_row_index=False,
                    header_bg="#f1f5f9",
                    header_fg="#0f172a",
                    header_grid_color="#cbd5e1",
                    show_vertical_header_grid=False,
                    show_horizontal_header_grid=True,
                    font=("Segoe UI", 11, "normal"),
                    header_font=("Segoe UI", 11, "bold"),
                    row_height=44,
                    header_height=38,
                    select_bg="#e2e8f0",
                    select_fg="#0f172a",
                    selected_cells_border_color="#94a3b8"
                )
            except Exception as e:
                print("Error setting options for Item Master sheet:", e)

            # Center align all columns and headers
            try:
                self.sheet.align_columns(columns=list(range(len(cols))), align="center", align_header=True)
            except Exception as e:
                print("Error setting column alignment on Item Master sheet:", e)

            self.sheet.pack(side="top", fill="both", expand=True, padx=12, pady=(4, 14))

            self.col_weights = [5, 15, 25, 15, 10]
            
            def do_resize(event=None):
                w = table_card.winfo_width() - 42
                if w > 100:
                    total_w = sum(self.col_weights)
                    for i, wt in enumerate(self.col_weights):
                        try:
                            self.sheet.column_width(column=i, width=max(44, int(w * wt / total_w)))
                        except:
                            pass
                    try:
                        self.sheet.refresh()
                    except:
                        pass

            table_card._resize_timer = None
            def on_configure(event=None):
                if getattr(table_card, "_resize_timer", None):
                    try:
                        table_card.after_cancel(table_card._resize_timer)
                    except:
                        pass
                table_card._resize_timer = table_card.after(80, do_resize)

            table_card.bind("<Configure>", on_configure)
            try:
                self.sheet.bind("<Configure>", on_configure)
            except:
                pass
            
            # Bind events on sheet selection/edit
            try:
                self.sheet.enable_bindings(("single_select", "row_select", "arrowkeys", "copy", "select_all", "right_click_popup_menu"))
                extra_bindings = [
                    ("row_select", lambda event=None: self.on_row_select()),
                    ("deselect_all", lambda event=None: self.on_row_select()),
                    ("select_all", lambda event=None: self.on_row_select()),
                    ("drag_select_rows", lambda event=None: self.on_row_select())
                ]
                self.sheet.extra_bindings(extra_bindings)
                self.sheet.bind("<ButtonRelease-1>", lambda e: self.on_row_select())
                self.sheet.bind("<KeyRelease>", lambda e: self.on_row_select())
            except Exception:
                pass

            try:
                self.sheet.bind("<Double-1>", lambda e: self._edit_selected())
            except Exception:
                pass

        else:
            # Treeview fallback
            self.use_tksheet = False
            self.sheet = None
            self.tree = ttk.Treeview(
                table_card,
                columns=("s_no", "code", "name", "drawing", "revision"),
                show="headings",
                selectmode="browse",
            )
            self.tree.heading("s_no", text="S.No"); self.tree.column("s_no", width=80, anchor="center")
            self.tree.heading("code", text="Item Code"); self.tree.column("code", width=150, anchor="center")
            self.tree.heading("name", text="Item Name"); self.tree.column("name", width=300, anchor="w")
            self.tree.heading("drawing", text="Drawing No"); self.tree.column("drawing", width=200, anchor="w")
            self.tree.heading("revision", text="Revision No"); self.tree.column("revision", width=120, anchor="center")
            vsb = ttk.Scrollbar(table_card, orient="vertical", command=self.tree.yview)
            hsb = ttk.Scrollbar(table_card, orient="horizontal", command=self.tree.xview)
            self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
            self.tree.grid(row=0, column=0, sticky="nsew")
            vsb.grid(row=0, column=1, sticky="ns")
            hsb.grid(row=1, column=0, sticky="ew")
            self.tree.bind("<Double-1>", lambda e: self._edit_selected())
            self.tree.bind("<<TreeviewSelect>>", lambda e: self._update_edit_btn_state())

        # initial refresh
        self.after(50, self.refresh_table)

    def go_back(self, event=None):
        try:
            self.app.load_settings_page()
        except:
            try: self.app.load_settings()
            except: pass


    # -------------------------
    # Utilities
    # -------------------------
    def _get_selected_index(self):
        try:
            if self.use_tksheet and self.sheet is not None:
                selected = self.sheet.get_selected_rows()
                row_idx = None
                if selected:
                    row_idx = next(iter(selected))
                else:
                    selected_cells = self.sheet.get_selected_cells()
                    if selected_cells:
                        row_idx = next(iter(selected_cells))[0]
                if row_idx is not None:
                    data = self.sheet.get_sheet_data()
                    if 0 <= row_idx < len(data):
                        # Column 1 is Item Code when S.No is present.
                        code = self.sheet.get_cell_data(row_idx, 1)
                        for i, rec in enumerate(self.items):
                            if str(rec.get("code", "")) == str(code):
                                return i
                return None
            else:
                sel = self.tree.selection()
                if not sel:
                    return None
                vals = self.tree.item(sel[0], "values")
                code = str(vals[1]) # Column 1 is Code because S.No is Column 0
                for i, rec in enumerate(self.items):
                    if str(rec.get("code", "")) == code:
                        return i
        except Exception:
            return None

    def _clear_inputs(self):
        try:
            self.code_e.delete(0, "end")
            self.name_e.delete(0, "end")
            self.drawing_e.delete(0, "end")
            self.revision_e.delete(0, "end")
        except Exception:
            pass
        self.edit_index = None
        try:
            self.action_btn.configure(text="➕ Add Item")
        except Exception:
            pass
        self._update_edit_btn_state()

    def on_row_select(self, event=None):
        if getattr(self, "_select_timer", None) is not None:
            try:
                self.after_cancel(self._select_timer)
            except Exception:
                pass
        self._select_timer = self.after(50, self._process_selection_change)

    def _process_selection_change(self):
        self._select_timer = None
        self._update_edit_btn_state()

    def _update_edit_btn_state(self, event=None):
        try:
            idx = self._get_selected_index()
            target_state = "normal" if idx is not None else "disabled"
            
            if getattr(self, "edit_index", None) is not None:
                if self.edit_btn.cget("text") != "Unsave Changes" or self.edit_btn.cget("state") != "normal":
                    self.edit_btn.configure(text="Unsave Changes", state="normal")
            else:
                target_text = "✏️  Edit Item"
                if self.edit_btn.cget("text") != target_text or self.edit_btn.cget("state") != target_state:
                    self.edit_btn.configure(text=target_text, state=target_state)
                    
            if self.del_btn.cget("state") != target_state:
                self.del_btn.configure(state=target_state)
        except Exception:
            pass

    def _edit_selected(self):
        if getattr(self, "edit_index", None) is not None:
            self._clear_inputs()
            return

        idx = self._get_selected_index()
        if idx is None:
            return
        
        self.edit_index = idx
        rec = self.items[idx]
        
        self._clear_inputs()
        self.edit_index = idx
        try:
            self.code_e.insert(0, str(rec.get("code", "")))
            self.name_e.insert(0, str(rec.get("name", "")))
            self.drawing_e.insert(0, str(rec.get("drawing", "")))
            self.revision_e.insert(0, str(rec.get("revision", "")))
        except Exception:
            pass
        
        try:
            self.action_btn.configure(text="Update Item")
        except Exception:
            pass
        self._update_edit_btn_state()

    def _on_action_clicked(self):
        code = self.code_e.get().strip()
        name = self.name_e.get().strip()
        drawing = self.drawing_e.get().strip()
        revision = self.revision_e.get().strip()

        if not code:
            messagebox.showwarning("Validation", "Item Code required.")
            return
        if not name:
            messagebox.showwarning("Validation", "Item Name required.")
            return

        # Add mode
        if getattr(self, "edit_index", None) is None:
            if any(str(it.get("code", "")) == code for it in self.items):
                messagebox.showwarning("Validation", "Item Code already exists.")
                return
            try:
                conn = sqlite3.connect(data_path("items.db"))
                cursor = conn.cursor()
                cursor.execute("INSERT INTO items (code, drawing_no, name, revision_no) VALUES (?, ?, ?, ?)",
                               (code, drawing, name, revision))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("DB Error", f"Failed to add item: {e}")
                return
                
            self.load_item_data()
            self.refresh_table()

            new_index = next((i for i, it in enumerate(self.items) if str(it["code"]) == code), len(self.items) - 1)
            try:
                self.after(120, lambda idx=new_index: self._blink_new_row(idx))
                self.after(180, lambda idx=new_index: self._fade_row(idx))
            except Exception:
                pass
            self._clear_inputs()
            try:
                self.code_e.focus_set()
            except Exception:
                pass
            try:
                self.app.status_label.configure(text=f"Item added: {code} ✅")
            except Exception:
                pass
        else:
            # Update mode
            idx = self.edit_index
            old_code = self.items[idx].get("code")
            try:
                conn = sqlite3.connect(data_path("items.db"))
                cursor = conn.cursor()
                cursor.execute("UPDATE items SET code=?, drawing_no=?, name=?, revision_no=? WHERE code=?",
                               (code, drawing, name, revision, old_code))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("Update Error", f"Failed to update entry: {e}")
                return
                
            self.load_item_data()
            self.refresh_table()
            # restore selection
            def _restore():
                try:
                    if self.use_tksheet and self.sheet is not None:
                        try:
                            self.sheet.select_row(idx)
                        except Exception:
                            try:
                                self.sheet.set_selected_rows([idx])
                            except Exception:
                                pass
                    else:
                        for iid in self.tree.get_children():
                            vals = self.tree.item(iid, "values")
                            if str(vals[1]) == str(self.items[idx].get("code", "")):
                                self.tree.selection_set(iid)
                                self.tree.see(iid)
                                break
                except Exception:
                    pass
            try:
                self.after(80, _restore)
            except Exception:
                _restore()
            self._clear_inputs()
            self.edit_index = None
            self.action_btn.configure(text="➕ Add Item")
            try:
                self.app.status_label.configure(text=f"Item updated: {code} ✅")
            except Exception:
                pass

    def _delete_selected(self):
        idx = self._get_selected_index()
        if idx is None:
            messagebox.showwarning("No Selection", "Select a row to delete.")
            return
        rec = self.items[idx]
        if not messagebox.askyesno("Confirm Delete", f"Delete item '{rec.get('name','')}' (Code: {rec.get('code','')})?"):
            return
        try:
            conn = sqlite3.connect(data_path("items.db"))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM items WHERE code=?", (rec.get('code'),))
            conn.commit()
            conn.close()
            
            self.load_item_data()
            self.refresh_table()
            self._clear_inputs()
            try:
                self.app.status_label.configure(text=f"Deleted item {rec.get('code')} ✅")
            except Exception:
                pass
        except Exception as e:
            messagebox.showerror("Delete Failed", f"Could not delete: {e}")

    def refresh_table(self):
        q = ""
        try:
            q = self.search_var.get().strip().lower()
        except Exception:
            pass
            
        def matches(rec):
            if not q:
                return True
            return (q in str(rec.get("code","")).lower() or
                    q in str(rec.get("name","")).lower() or
                    q in str(rec.get("drawing","")).lower() or
                    q in str(rec.get("revision","")).lower())
                    
        if getattr(self, "use_tksheet", False) and getattr(self, "sheet", None):
            try:
                matched_items = [rec for rec in self.items if matches(rec)]
                data = [
                    [
                        i + 1,
                        rec.get("code", ""),
                        rec.get("name", ""),
                        rec.get("drawing", ""),
                        rec.get("revision", ""),
                    ]
                    for i, rec in enumerate(matched_items)
                ]
                self.sheet.set_sheet_data(data)
                
                try:
                    w = self.sheet.master.winfo_width() - 42
                    if w > 100:
                        total_w = sum(self.col_weights)
                        for idx, wt in enumerate(self.col_weights):
                            try: self.sheet.column_width(column=idx, width=max(44, int(w * wt / total_w)))
                            except: pass
                except:
                    pass
                
                self.sheet.refresh()
            except Exception:
                pass
        else:
            try:
                for r in self.tree.get_children():
                    self.tree.delete(r)
                matched_items = [rec for rec in self.items if matches(rec)]
                for i, rec in enumerate(matched_items):
                    self.tree.insert("", "end", values=(i + 1, rec.get("code",""), rec.get("name",""), rec.get("drawing",""), rec.get("revision","")))
            except Exception:
                pass

    def _blink_new_row(self, row_index):
        if not (self.use_tksheet and self.sheet):
            return
        try:
            self.sheet.see(row_index, 0)
            self.sheet.highlight_rows(rows=[row_index], bg="#FFF176")
            self.after(500, lambda: self.sheet.highlight_rows(rows=[row_index], bg=None))
        except Exception:
            pass

    def _fade_row(self, row_index):
        if not (self.use_tksheet and self.sheet):
            return
        try:
            start_r, start_g, start_b = (255, 245, 120)
            end_r, end_g, end_b = (255, 255, 255)
            steps = 10
            duration = 20

            def interp(t):
                r = int(start_r + (end_r - start_r) * t)
                g = int(start_g + (end_g - start_g) * t)
                b = int(start_b + (end_b - start_b) * t)
                return f"#{r:02x}{g:02x}{b:02x}"

            def anim(i=0):
                try:
                    if i <= steps:
                        self.sheet.highlight_rows(rows=[row_index], bg=interp(i / steps))
                        self.after(duration, lambda: anim(i + 1))
                    else:
                        self.sheet.highlight_rows(rows=[row_index], bg=None)
                except Exception:
                    pass

            anim(0)
        except Exception:
            pass

    def highlight_entry(self, entry, active):
        try:
            if active:
                entry.configure(border_width=2, border_color="#475569")
            else:
                entry.configure(border_width=1, border_color="#cbd5e1")
        except Exception:
            pass

    def animate_glow(self, entry, step):
        pass

    def destroy(self):
        super().destroy()
class ProcessMasterPage(ctk.CTkFrame):
    FNAME = "process.json"

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=("white", "#1c1c1c"))
        self.app = app

        self.processes = []  # list of dict entries
        self.search_var = tk.StringVar()
        self.use_tksheet = False
        self.sheet = None
        self.tree = None

        # Proportional weights: [S.No, Code, Name, Description]
        self.col_weights = [5, 15, 30, 50]

        self.edit_index = None
        self.load_process_data()
        self.build_ui()
        self.refresh_table()

    # -------------------------------------
    # JSON Helpers
    # -------------------------------------
    def _get_data_path(self):
        return os.path.join(os.getcwd(), self.FNAME)

    def load_process_data(self):
        try:
            conn = sqlite3.connect(data_path("process_master.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, description FROM process_master")
            rows = cursor.fetchall()
            conn.close()
            self.processes = [
                {"code": r[0], "name": r[1] or "", "desc": r[2] or ""}
                for r in rows
            ]
        except Exception as e:
            messagebox.showerror("Load Error", f"Failed to load processes from DB: {e}")
            self.processes = []

    # -------------------------------------
    # UI Builder
    # -------------------------------------
    def build_ui(self):
        # Page background: white (matches ReportPage)
        self.configure(fg_color="#ffffff")

        # ====== HEADER ======
        header_strip = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0, border_width=0)
        header_strip.pack(fill="x")

        inner_hdr = ctk.CTkFrame(header_strip, fg_color="transparent")
        inner_hdr.pack(fill="x", padx=24, pady=(18, 16))

        # Left: Back button + Title
        left_block = ctk.CTkFrame(inner_hdr, fg_color="transparent")
        left_block.pack(side="left", fill="y", anchor="center")

        # Back Button — white glass + violet border
        ctk.CTkButton(
            left_block,
            text="← Back",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=36,
            width=90,
            corner_radius=12,
            font=("Segoe UI", 12, "bold"),
            command=self.go_back
        ).pack(side="left", padx=(0, 20))

        # Title block
        title_container = ctk.CTkFrame(left_block, fg_color="transparent")
        title_container.pack(side="left", fill="y", anchor="center")

        ctk.CTkLabel(
            title_container,
            text="Process Master",
            font=("Segoe UI", 24, "bold"),
            text_color="#0f172a",
            anchor="w"
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_container,
            text="Add, edit, and manage your process records.",
            font=("Segoe UI", 13),
            text_color="#64748b",
            anchor="w"
        ).pack(anchor="w", pady=(3, 0))

        # Right: Company Logo
        try:
            self.logo_img2 = self.app.get_cached_logo((144, 40))
            if self.logo_img2:
                ctk.CTkLabel(inner_hdr, text="", image=self.logo_img2).pack(side="right", padx=(10, 0))
        except Exception as e:
            print(f"Error loading logo in ProcessMasterPage: {e}")

        # ====== GLASS PANEL — Form / Filter card ======
        form_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",   # lavender shadow
            corner_radius=26
        )
        form_shadow.pack(fill="x", padx=20, pady=(14, 8))

        add_frame = ctk.CTkFrame(
            form_shadow,
            fg_color="#f8fafc",
            corner_radius=24,
            border_width=1,
            border_color="#cbd5e1"
        )
        add_frame.pack(fill="both", expand=True, padx=(1, 3), pady=(1, 3))

        # Card header row
        card_hdr = ctk.CTkFrame(add_frame, fg_color="transparent")
        card_hdr.pack(fill="x", padx=22, pady=(10, 6))

        ctk.CTkLabel(
            card_hdr,
            text="📋  Process Details",
            font=("Segoe UI", 16, "bold"),
            text_color="#1e293b",
            anchor="w"
        ).pack(side="left", anchor="w")

        # Divider
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x", padx=0)

        # ====== FORM GRID ======
        form_grid = ctk.CTkFrame(add_frame, fg_color="transparent")
        form_grid.pack(fill="x", padx=22, pady=(12, 0))
        for col in range(4):
            form_grid.grid_columnconfigure(col, weight=1, uniform="form_col")

        def make_label(parent, txt):
            ctk.CTkLabel(
                parent,
                text=txt,
                font=("Segoe UI", 10, "bold"),
                text_color="#64748b",
                anchor="w"
            ).pack(anchor="w", pady=(0, 4))

        def make_entry(parent):
            e = ctk.CTkEntry(
                parent,
                height=32,
                corner_radius=12,
                border_width=1,
                border_color="#cbd5e1",
                fg_color="#ffffff",
                text_color="#1e293b",
                font=("Segoe UI", 12)
            )
            e.pack(fill="x")
            return e

        def get_form_cell(row, col, padx=(0, 14), columnspan=1):
            cell = ctk.CTkFrame(form_grid, fg_color="transparent")
            cell.grid(row=row, column=col, columnspan=columnspan, sticky="nsew", padx=padx, pady=(0, 8))
            return cell

        # Code + Name + Description
        c00 = get_form_cell(0, 0)
        make_label(c00, "Process Code")
        self.code_e = make_entry(c00)

        c01 = get_form_cell(0, 1)
        make_label(c01, "Process Name")
        self.name_e = make_entry(c01)

        c02 = get_form_cell(0, 2, padx=(0, 0), columnspan=2)
        make_label(c02, "Description")
        self.desc_e = make_entry(c02)

        # Thin divider + action buttons
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x")

        actions_bar = ctk.CTkFrame(add_frame, fg_color="transparent")
        actions_bar.pack(fill="x", padx=22, pady=(8, 12))

        # Search bar on the left
        search_frame = ctk.CTkFrame(actions_bar, fg_color="transparent")
        search_frame.pack(side="left")

        ctk.CTkLabel(
            search_frame,
            text="🔍  Search:",
            font=("Segoe UI", 11, "bold"),
            text_color="#64748b",
            anchor="w"
        ).pack(side="left", padx=(0, 6))

        search_e = ctk.CTkEntry(
            search_frame,
            textvariable=self.search_var,
            width=220,
            height=32,
            corner_radius=12,
            border_width=1,
            border_color="#cbd5e1",
            fg_color="#ffffff",
            text_color="#1e293b",
            font=("Segoe UI", 12)
        )
        search_e.pack(side="left")
        search_e.bind("<KeyRelease>", lambda e: self.refresh_table())
        search_e.bind("<FocusIn>", lambda e, ent=search_e: self.highlight_entry(ent, True))
        search_e.bind("<FocusOut>", lambda e, ent=search_e: self.highlight_entry(ent, False))

        buttons_wrapper = ctk.CTkFrame(actions_bar, fg_color="transparent")
        buttons_wrapper.pack(side="right")

        # Add Button — btn-primary style
        self.action_btn = ctk.CTkButton(
            buttons_wrapper,
            text="➕  Add Process",
            text_color="#ffffff",
            fg_color="#475569",
            hover_color="#334155",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._on_action_clicked
        )
        self.action_btn.pack(side="left", padx=(0, 8))

        # Edit Button — btn-secondary style
        self.edit_btn = ctk.CTkButton(
            buttons_wrapper,
            text="✏️  Edit Process",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._edit_selected,
            state="disabled"
        )
        self.edit_btn.pack(side="left", padx=(0, 8))

        # Delete Button — red secondary style
        self.del_btn = ctk.CTkButton(
            buttons_wrapper,
            text="🗑️  Delete Selected",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=32,
            width=158,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._delete_selected,
            state="disabled"
        )
        self.del_btn.pack(side="left")

        # Bind focus highlights
        for entry in (self.code_e, self.name_e, self.desc_e):
            entry.bind("<FocusIn>", lambda e, ent=entry: self.highlight_entry(ent, True))
            entry.bind("<FocusOut>", lambda e, ent=entry: self.highlight_entry(ent, False))

        # ====== TABLE (flat grey — matches ReportPage) ======
        table_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        table_shadow.pack(fill="both", expand=True, padx=0, pady=0)

        table_card = ctk.CTkFrame(
            table_shadow,
            fg_color="#f8fafc",
            corner_radius=0,
            border_width=0
        )
        table_card.pack(fill="both", expand=True, padx=0, pady=0)

        ctk.CTkLabel(
            table_card,
            text="PROCESS RECORDS",
            font=("Segoe UI", 10, "bold"),
            text_color="#94a3b8",
            anchor="w"
        ).pack(side="top", anchor="w", padx=18, pady=(8, 4))

        # Try import tksheet
        try:
            from tksheet import Sheet
            SheetClass = Sheet
        except Exception:
            try:
                SheetClass = tksheet.Sheet
            except Exception:
                SheetClass = None

        cols = ["S.No", "Process Code", "Process Name", "Description"]

        if SheetClass is not None:
            self.use_tksheet = True
            self.sheet = SheetClass(
                table_card,
                headers=cols,
                show_x_scrollbar=False,
                show_y_scrollbar=True,
                show_row_index=False
            )
            try:
                self.sheet.set_options(
                    table_bg="#f8fafc",
                    frame_bg="#f8fafc",
                    grid_color="#cbd5e1",
                    show_vertical_grid=False,
                    show_horizontal_grid=True,
                    show_row_index=False,
                    header_bg="#f1f5f9",
                    header_fg="#0f172a",
                    header_grid_color="#cbd5e1",
                    show_vertical_header_grid=False,
                    show_horizontal_header_grid=True,
                    font=("Segoe UI", 11, "normal"),
                    header_font=("Segoe UI", 11, "bold"),
                    row_height=44,
                    header_height=38,
                    select_bg="#e2e8f0",
                    select_fg="#0f172a",
                    selected_cells_border_color="#94a3b8"
                )
            except Exception as e:
                print("Error setting options for Process Master sheet:", e)

            # Center align all columns and headers
            try:
                self.sheet.align_columns(columns=list(range(len(cols))), align="center", align_header=True)
            except Exception as e:
                print("Error setting column alignment on Process Master sheet:", e)

            self.sheet.pack(side="top", fill="both", expand=True, padx=12, pady=(4, 14))

            def do_resize(event=None):
                w = table_card.winfo_width() - 42
                if w > 100:
                    total_w = sum(self.col_weights)
                    for i, wt in enumerate(self.col_weights):
                        try:
                            self.sheet.column_width(column=i, width=max(44, int(w * wt / total_w)))
                        except:
                            pass
                    try:
                        self.sheet.refresh()
                    except:
                        pass

            table_card._resize_timer = None
            def on_configure(event=None):
                if getattr(table_card, "_resize_timer", None):
                    try:
                        table_card.after_cancel(table_card._resize_timer)
                    except:
                        pass
                table_card._resize_timer = table_card.after(80, do_resize)

            table_card.bind("<Configure>", on_configure)
            try:
                self.sheet.bind("<Configure>", on_configure)
            except:
                pass
            
            # Bind events on sheet selection/edit
            try:
                self.sheet.enable_bindings(("single_select", "row_select", "arrowkeys", "copy", "select_all", "right_click_popup_menu"))
                extra_bindings = [
                    ("row_select", lambda event=None: self.on_row_select()),
                    ("deselect_all", lambda event=None: self.on_row_select()),
                    ("select_all", lambda event=None: self.on_row_select()),
                    ("drag_select_rows", lambda event=None: self.on_row_select())
                ]
                self.sheet.extra_bindings(extra_bindings)
                self.sheet.bind("<ButtonRelease-1>", lambda e: self.on_row_select())
                self.sheet.bind("<KeyRelease>", lambda e: self.on_row_select())
                self.sheet.bind("<Double-1>", lambda e: self._edit_selected())
            except Exception:
                pass

        else:
            self.use_tksheet = False
            self.sheet = None

            self.tree = ttk.Treeview(
                table_card,
                columns=("s_no", "code", "name", "desc"),
                show="headings",
                selectmode="browse",
            )
            self.tree.heading("s_no", text="S.No"); self.tree.column("s_no", width=80, anchor="center")
            self.tree.heading("code", text="Process Code"); self.tree.column("code", width=220, anchor="center")
            self.tree.heading("name", text="Process Name"); self.tree.column("name", width=300, anchor="w")
            self.tree.heading("desc", text="Description"); self.tree.column("desc", width=500, anchor="w")

            vsb = ttk.Scrollbar(table_card, orient="vertical", command=self.tree.yview)
            hsb = ttk.Scrollbar(table_card, orient="horizontal", command=self.tree.xview)

            self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

            self.tree.grid(row=0, column=0, sticky="nsew")
            vsb.grid(row=0, column=1, sticky="ns")
            hsb.grid(row=1, column=0, sticky="ew")

            self.tree.bind("<Double-1>", lambda e: self._edit_selected())
            self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_row_select())

        self.after(80, self.refresh_table)

    # ----------------------------------------------------------------
    # Utilities
    # ----------------------------------------------------------------
    def _get_selected_index(self):
        try:
            if self.use_tksheet and self.sheet is not None:
                selected = self.sheet.get_selected_rows()
                row_idx = None
                if selected:
                    row_idx = next(iter(selected))
                else:
                    selected_cells = self.sheet.get_selected_cells()
                    if selected_cells:
                        row_idx = next(iter(selected_cells))[0]
                if row_idx is not None:
                    data = self.sheet.get_sheet_data()
                    if 0 <= row_idx < len(data):
                        # Column 1 is Process Code when S.No is in Column 0
                        code = self.sheet.get_cell_data(row_idx, 1)
                        for i, rec in enumerate(self.processes):
                            if str(rec.get("code", "")) == str(code):
                                return i
                return None
            else:
                sel = self.tree.selection()
                if not sel:
                    return None
                vals = self.tree.item(sel[0], "values")
                code = str(vals[1])  # Column 1 is Code
                for i, rec in enumerate(self.processes):
                    if str(rec.get("code", "")) == code:
                        return i
        except Exception:
            return None

    def minimize_window(self):
        try:
            self.state('iconic')
        except Exception:
            pass

    def _clear_inputs(self):
        try:
            self.code_e.delete(0, "end")
            self.name_e.delete(0, "end")
            self.desc_e.delete(0, "end")
        except Exception:
            pass
        self.edit_index = None
        try:
            self.action_btn.configure(text="➕  Add Process")
        except Exception:
            pass
        self.on_row_select()

    def on_row_select(self, event=None):
        if getattr(self, "_select_timer", None) is not None:
            try:
                self.after_cancel(self._select_timer)
            except Exception:
                pass
        self._select_timer = self.after(50, self._process_selection_change)

    def _process_selection_change(self):
        self._select_timer = None
        idx = self._get_selected_index()
        target_state = "normal" if idx is not None else "disabled"
        try:
            if self.del_btn.cget("state") != target_state:
                self.del_btn.configure(state=target_state)
        except Exception:
            pass
        self._update_edit_btn_state()

    def _update_edit_btn_state(self, event=None):
        try:
            if getattr(self, "edit_index", None) is not None:
                if self.edit_btn.cget("text") != "Unsave Changes" or self.edit_btn.cget("state") != "normal":
                    self.edit_btn.configure(text="Unsave Changes", state="normal")
            else:
                target_text = "✏️  Edit Process"
                idx = self._get_selected_index()
                target_state = "normal" if idx is not None else "disabled"
                if self.edit_btn.cget("text") != target_text or self.edit_btn.cget("state") != target_state:
                    self.edit_btn.configure(text=target_text, state=target_state)
        except Exception:
            pass

    def _edit_selected(self):
        if getattr(self, "edit_index", None) is not None:
            self._clear_inputs()
            return

        idx = self._get_selected_index()
        if idx is None:
            return
        
        self.edit_index = idx
        rec = self.processes[idx]
        
        self._clear_inputs()
        self.edit_index = idx
        try:
            self.code_e.insert(0, str(rec.get("code", "")))
            self.name_e.insert(0, str(rec.get("name", "")))
            self.desc_e.insert(0, str(rec.get("desc", "")))
        except Exception:
            pass
        
        try:
            self.action_btn.configure(text="Update Process")
        except Exception:
            pass
        self.on_row_select()

    # ----------------------------------------------------------------
    # Add / Update / Delete
    # ----------------------------------------------------------------
    def _on_action_clicked(self):
        code = self.code_e.get().strip()
        name = self.name_e.get().strip()
        desc = self.desc_e.get().strip()

        if not code:
            messagebox.showwarning("Validation", "Code required.")
            return
        if not name:
            messagebox.showwarning("Validation", "Name required.")
            return

        # Add
        if getattr(self, "edit_index", None) is None:
            if any(str(p.get("code", "")) == code for p in self.processes):
                messagebox.showwarning("Validation", "Code already exists.")
                return

            try:
                conn = sqlite3.connect(data_path("process_master.db"))
                cursor = conn.cursor()
                cursor.execute("INSERT INTO process_master (id, name, description) VALUES (?, ?, ?)",
                               (code, name, desc))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("DB Error", f"Failed to add process: {e}")
                return

            self.load_process_data()
            self.refresh_table()

            idx = next((i for i, p in enumerate(self.processes) if str(p["code"]) == code), len(self.processes) - 1)

            try:
                self.after(120, lambda idx=idx: self._blink_new_row(idx))
                self.after(180, lambda idx=idx: self._fade_row(idx))
            except Exception:
                pass

            self._clear_inputs()
            try:
                self.code_e.focus_set()
            except Exception:
                pass

            try:
                self.app.status_label.configure(text=f"Process added: {code} ✅")
            except Exception:
                pass

        else:
            # Update
            idx = self.edit_index
            old_code = self.processes[idx].get("code")
            try:
                conn = sqlite3.connect(data_path("process_master.db"))
                cursor = conn.cursor()
                cursor.execute("UPDATE process_master SET id=?, name=?, description=? WHERE id=?",
                               (code, name, desc, old_code))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("Update Error", f"Failed to update entry: {e}")
                return

            self.load_process_data()
            self.refresh_table()

            def _restore():
                try:
                    if self.use_tksheet:
                        self.sheet.select_row(idx)
                except Exception:
                    pass

            self.after(80, _restore)

            self._clear_inputs()
            self.edit_index = None
            self.action_btn.configure(text="➕  Add Process")

            try:
                self.app.status_label.configure(text=f"Updated: {code} ✅")
            except Exception:
                pass

    def _delete_selected(self):
        idx = self._get_selected_index()
        if idx is None:
            messagebox.showwarning("No Selection", "Select a row.")
            return

        rec = self.processes[idx]

        if not messagebox.askyesno(
            "Confirm Delete",
            f"Delete process '{rec.get('name','')}' (Code: {rec.get('code','')})?",
        ):
            return

        try:
            conn = sqlite3.connect(data_path("process_master.db"))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM process_master WHERE id=?", (rec.get('code'),))
            conn.commit()
            conn.close()

            self.load_process_data()
            self.refresh_table()
            self._clear_inputs()
        except Exception as e:
            messagebox.showerror("Delete Failed", f"Could not delete: {e}")
            return

        try:
            self.app.status_label.configure(text=f"Deleted {rec.get('code')} ✅")
        except Exception:
            pass

    # ----------------------------------------------------------------
    # Popup Editor
    # ----------------------------------------------------------------
    def _open_editor_dialog(self, mode="edit", index=None):
        if mode not in ("edit", "add"):
            return

        win = ctk.CTkToplevel(self)
        win.title("Edit Process" if mode == "edit" else "Add Process")
        center_toplevel_window(win, 580, 320, self)
        win.grab_set()

        frm = ctk.CTkFrame(win)
        frm.pack(fill="both", expand=True, padx=12, pady=12)

        ctk.CTkLabel(frm, text="Code:", font=("Segoe UI", 11)).grid(
            row=0, column=0, sticky="w", padx=6, pady=6
        )
        code_e = ctk.CTkEntry(frm, width=300)
        code_e.grid(row=0, column=1, sticky="w", padx=6, pady=6)

        ctk.CTkLabel(frm, text="Name:", font=("Segoe UI", 11)).grid(
            row=1, column=0, sticky="w", padx=6, pady=6
        )
        name_e = ctk.CTkEntry(frm, width=420)
        name_e.grid(row=1, column=1, sticky="w", padx=6, pady=6)

        ctk.CTkLabel(frm, text="Description:", font=("Segoe UI", 11)).grid(
            row=2, column=0, sticky="w", padx=6, pady=6
        )
        desc_e = ctk.CTkEntry(frm, width=420)
        desc_e.grid(row=2, column=1, sticky="w", padx=6, pady=6)

        if mode == "edit" and index is not None:
            rec = self.processes[index]
            code_e.insert(0, str(rec.get("code", "")))
            name_e.insert(0, str(rec.get("name", "")))
            desc_e.insert(0, str(rec.get("desc", "")))

        btnf = ctk.CTkFrame(frm, fg_color="transparent")
        btnf.grid(row=3, column=0, columnspan=2, pady=(12, 0))

        def save_popup():
            code = code_e.get().strip()
            name = name_e.get().strip()
            desc = desc_e.get().strip()

            if not code or not name:
                messagebox.showwarning("Validation", "Code and Name required.")
                return

            if mode == "edit" and index is not None:
                if not messagebox.askyesno(
                    "Confirm Update", f"Apply changes to {code}?"
                ):
                    return
                old_code = self.processes[index].get("code")
                try:
                    conn = sqlite3.connect(data_path("process_master.db"))
                    cursor = conn.cursor()
                    cursor.execute("UPDATE process_master SET id=?, name=?, description=? WHERE id=?",
                                   (code, name, desc, old_code))
                    conn.commit()
                    conn.close()
                except Exception as e:
                    messagebox.showerror("Update Error", f"Failed to update process: {e}")
                    return
            else:
                if any(str(p.get("code", "")) == code for p in self.processes):
                    messagebox.showwarning("Validation", "Code exists already.")
                    return
                try:
                    conn = sqlite3.connect(data_path("process_master.db"))
                    cursor = conn.cursor()
                    cursor.execute("INSERT INTO process_master (id, name, description) VALUES (?, ?, ?)",
                                   (code, name, desc))
                    conn.commit()
                    conn.close()
                except Exception as e:
                    messagebox.showerror("DB Error", f"Failed to add process: {e}")
                    return

            self.load_process_data()
            self.refresh_table()
            win.destroy()

        ModernButton(btnf, text="Save", fg_color="#43A047", command=save_popup).pack(
            side="left", padx=8
        )
        ModernButton(btnf, text="Cancel", fg_color="#E53935", command=win.destroy).pack(
            side="left", padx=8
        )

    # ----------------------------------------------------------------
    # Animations
    # ----------------------------------------------------------------
    def _blink_new_row(self, row_index):
        if not (self.use_tksheet and self.sheet):
            return
        try:
            self.sheet.see(row_index, 0)
            self.sheet.highlight_rows(rows=[row_index], bg="#FFF176")
            self.after(500, lambda: self.sheet.highlight_rows(rows=[row_index], bg=None))
        except Exception:
            pass

    def _fade_row(self, row_index):
        if not (self.use_tksheet and self.sheet):
            return
        try:
            start_r, start_g, start_b = (255, 245, 120)
            end_r, end_g, end_b = (255, 255, 255)
            steps = 12
            duration = 15

            def interp(t):
                r = int(start_r + (end_r - start_r) * t)
                g = int(start_g + (end_g - start_g) * t)
                b = int(start_b + (end_b - start_b) * t)
                return f"#{r:02x}{g:02x}{b:02x}"

            def anim(i=0):
                try:
                    if i <= steps:
                        self.sheet.highlight_rows(rows=[row_index], bg=interp(i / steps))
                        self.after(duration, lambda: anim(i + 1))
                    else:
                        self.sheet.highlight_rows(rows=[row_index], bg=None)
                except Exception:
                    pass

            anim(0)
        except Exception:
            pass

    # ----------------------------------------------------------------
    # Refresh Table
    # ----------------------------------------------------------------
    def refresh_table(self):
        query = ""
        try:
            query = self.search_var.get().strip().lower()
        except Exception:
            pass

        def match(p):
            if not query:
                return True
            return (
                query in str(p.get("code", "")).lower()
                or query in str(p.get("name", "")).lower()
                or query in str(p.get("desc", "")).lower()
            )

        if self.use_tksheet and self.sheet:
            try:
                matched_processes = [p for p in self.processes if match(p)]
                data = [
                    [
                        i + 1,
                        p.get("code", ""),
                        p.get("name", ""),
                        p.get("desc", ""),
                    ]
                    for i, p in enumerate(matched_processes)
                ]
                self.sheet.set_sheet_data(data)

                try:
                    w = self.sheet.master.winfo_width() - 42
                    if w > 100:
                        total_w = sum(self.col_weights)
                        for idx, wt in enumerate(self.col_weights):
                            try:
                                self.sheet.column_width(column=idx, width=max(44, int(w * wt / total_w)))
                            except:
                                pass
                except:
                    pass

                self.sheet.refresh()

            except Exception:
                pass

        else:
            try:
                # Clear
                for r in self.tree.get_children():
                    self.tree.delete(r)

                for i, p in enumerate(self.processes):
                    if not match(p):
                        continue

                    self.tree.insert(
                        "", "end",
                        values=(i + 1, p.get("code", ""), p.get("name", ""), p.get("desc", ""))
                    )
            except Exception:
                pass

    # ----------------------------------------------------------------
    # Reset
    # ----------------------------------------------------------------
    def reset_form(self):
        self._clear_inputs()
        self.edit_index = None
        try:
            self.action_btn.configure(text="➕ Add Process")
        except Exception:
            pass

    def go_back(self, event=None):
        try:
            self.app.load_settings_page()
        except:
            try: self.app.load_settings()
            except: pass

    def highlight_entry(self, entry, active):
        try:
            if active:
                entry.configure(border_width=2, border_color="#007B43")
                self.animate_glow(entry, 0)
            else:
                entry.configure(border_width=1, border_color="#007B43")
        except Exception:
            pass

    def animate_glow(self, entry, step):
        try:
            if self.focus_get() != entry:
                return
        except Exception:
            return
        wave_colors = ["#007B43", "#005C32", "#43A047", "#388E3C", "#005C32", "#007B43"]
        entry.configure(border_color=wave_colors[step % len(wave_colors)])
        self.after(250, lambda: self.animate_glow(entry, step + 1))

    def destroy(self):
        super().destroy()

# ==========================================================
# Operator Manager Page — Full Page (permanent inputs + table)
# ==========================================================
import os
import json
import tkinter as tk
from tkinter import ttk, messagebox

import customtkinter as ctk

# OperatorManagerPage: production-ready, responsive, tksheet preferred with Treeview fallback.
class OperatorManagerPage(ctk.CTkFrame):
    FNAME = "operators.json"

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=("white", "#1c1c1c"))
        self.app = app
        self.operators = []
        self.use_tksheet = False
        self.sheet = None
        self.tree = None

        # Proportional weights: [S.No, Operator ID, Name, Description, Phone]
        self.col_weights = [5, 15, 25, 45, 10]

        self.edit_index = None
        self._load_operators()
        self.build_ui()
        self.refresh_table()

        try:
            self.after(100, self._safe_resize)
        except Exception:
            pass

    def _load_operators(self):
        try:
            conn = sqlite3.connect(data_path("employee_master.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, description, phone FROM employee_master WHERE id NOT IN ('999', '000', '335', 999, 0, 335)")
            rows = cursor.fetchall()
            conn.close()
            self.operators = [
                {"id": "999", "name": "Guest", "description": "Default Guest User", "phone": ""}
            ] + [
                {"id": r[0], "name": r[1], "description": r[2] or "", "phone": r[3] or ""}
                for r in rows
            ]
        except Exception as e:
            messagebox.showerror("Load Error", f"Failed to load operators from DB: {e}")
            self.operators = [{"id": "999", "name": "Guest", "description": "Default Guest User", "phone": ""}]

    def build_ui(self):
        self.configure(fg_color="#ffffff")

        # ====== HEADER ======
        header_strip = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0, border_width=0)
        header_strip.pack(fill="x")

        inner_hdr = ctk.CTkFrame(header_strip, fg_color="transparent")
        inner_hdr.pack(fill="x", padx=24, pady=(18, 16))

        # Left: Back button + Title
        left_block = ctk.CTkFrame(inner_hdr, fg_color="transparent")
        left_block.pack(side="left", fill="y", anchor="center")

        # Back Button — white glass + violet border
        ctk.CTkButton(
            left_block,
            text="← Back",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=36,
            width=90,
            corner_radius=12,
            font=("Segoe UI", 12, "bold"),
            command=self.go_back
        ).pack(side="left", padx=(0, 20))

        # Title block
        title_container = ctk.CTkFrame(left_block, fg_color="transparent")
        title_container.pack(side="left", fill="y", anchor="center")

        ctk.CTkLabel(
            title_container,
            text="Employee Master",
            font=("Segoe UI", 24, "bold"),
            text_color="#0f172a",
            anchor="w"
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_container,
            text="Add, edit, and manage your employee records.",
            font=("Segoe UI", 13),
            text_color="#64748b",
            anchor="w"
        ).pack(anchor="w", pady=(3, 0))

        # Right: Company Logo
        try:
            self.logo_img3 = self.app.get_cached_logo((144, 40))
            if self.logo_img3:
                ctk.CTkLabel(inner_hdr, text="", image=self.logo_img3).pack(side="right", padx=(10, 0))
        except Exception as e:
            print(f"Error loading logo in OperatorManagerPage: {e}")

        # ====== GLASS PANEL — Form / Filter card ======
        form_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",   # lavender shadow
            corner_radius=26
        )
        form_shadow.pack(fill="x", padx=20, pady=(14, 8))

        add_frame = ctk.CTkFrame(
            form_shadow,
            fg_color="#f8fafc",
            corner_radius=24,
            border_width=1,
            border_color="#cbd5e1"
        )
        add_frame.pack(fill="both", expand=True, padx=(1, 3), pady=(1, 3))

        # Card header row
        card_hdr = ctk.CTkFrame(add_frame, fg_color="transparent")
        card_hdr.pack(fill="x", padx=22, pady=(10, 6))

        ctk.CTkLabel(
            card_hdr,
            text="📋  Employee Details",
            font=("Segoe UI", 16, "bold"),
            text_color="#1e293b",
            anchor="w"
        ).pack(side="left", anchor="w")

        # Divider
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x", padx=0)

        # ====== FORM GRID ======
        form_grid = ctk.CTkFrame(add_frame, fg_color="transparent")
        form_grid.pack(fill="x", padx=22, pady=(12, 0))
        for col in range(4):
            form_grid.grid_columnconfigure(col, weight=1, uniform="form_col")

        def make_label(parent, txt):
            ctk.CTkLabel(
                parent,
                text=txt,
                font=("Segoe UI", 10, "bold"),
                text_color="#64748b",
                anchor="w"
            ).pack(anchor="w", pady=(0, 4))

        def make_entry(parent):
            e = ctk.CTkEntry(
                parent,
                height=32,
                corner_radius=12,
                border_width=1,
                border_color="#cbd5e1",
                fg_color="#ffffff",
                text_color="#1e293b",
                font=("Segoe UI", 12)
            )
            e.pack(fill="x")
            return e

        def get_form_cell(row, col, padx=(0, 14), columnspan=1):
            cell = ctk.CTkFrame(form_grid, fg_color="transparent")
            cell.grid(row=row, column=col, columnspan=columnspan, sticky="nsew", padx=padx, pady=(0, 8))
            return cell

        # Code + Name + Phone + Description
        c00 = get_form_cell(0, 0)
        make_label(c00, "Operator ID")
        self.id_entry = make_entry(c00)

        c01 = get_form_cell(0, 1)
        make_label(c01, "Name")
        self.name_entry = make_entry(c01)

        c02 = get_form_cell(0, 2)
        make_label(c02, "Phone (optional)")
        self.phone_entry = make_entry(c02)

        c03 = get_form_cell(0, 3, padx=(0, 0))
        make_label(c03, "Description")
        self.desc_e = make_entry(c03)

        # Thin divider + action buttons
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x")

        actions_bar = ctk.CTkFrame(add_frame, fg_color="transparent")
        actions_bar.pack(fill="x", padx=22, pady=(8, 12))

        buttons_wrapper = ctk.CTkFrame(actions_bar, fg_color="transparent")
        buttons_wrapper.pack(side="right")

        # Add Button — btn-primary style
        self.action_btn = ctk.CTkButton(
            buttons_wrapper,
            text="➕  Add Operator",
            text_color="#ffffff",
            fg_color="#475569",
            hover_color="#334155",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._on_action_clicked
        )
        self.action_btn.pack(side="left", padx=(0, 8))

        # Edit Button — btn-secondary style
        self.edit_btn = ctk.CTkButton(
            buttons_wrapper,
            text="✏️  Edit Operator",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._edit_selected,
            state="disabled"
        )
        self.edit_btn.pack(side="left", padx=(0, 8))

        # Delete Button — red secondary style
        self.del_btn = ctk.CTkButton(
            buttons_wrapper,
            text="🗑️  Delete Selected",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=32,
            width=158,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.delete_selected,
            state="disabled"
        )
        self.del_btn.pack(side="left")

        # Bind focus highlights
        for entry in (self.id_entry, self.name_entry, self.phone_entry, self.desc_e):
            entry.bind("<FocusIn>", lambda e, ent=entry: self.highlight_entry(ent, True))
            entry.bind("<FocusOut>", lambda e, ent=entry: self.highlight_entry(ent, False))

        # ====== TABLE (flat grey — matches ReportPage) ======
        table_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        table_shadow.pack(fill="both", expand=True, padx=0, pady=0)

        table_card = ctk.CTkFrame(
            table_shadow,
            fg_color="#f8fafc",
            corner_radius=0,
            border_width=0
        )
        table_card.pack(fill="both", expand=True, padx=0, pady=0)

        ctk.CTkLabel(
            table_card,
            text="EMPLOYEE RECORDS",
            font=("Segoe UI", 10, "bold"),
            text_color="#94a3b8",
            anchor="w"
        ).pack(side="top", anchor="w", padx=18, pady=(8, 4))

        # Try import tksheet
        try:
            from tksheet import Sheet
            SheetClass = Sheet
        except Exception:
            try:
                SheetClass = tksheet.Sheet
            except Exception:
                SheetClass = None

        cols = ["S.No", "Operator ID", "Name", "Description", "Phone"]

        if SheetClass is not None:
            self.use_tksheet = True
            self.sheet = SheetClass(
                table_card,
                headers=cols,
                show_x_scrollbar=False,
                show_y_scrollbar=True,
                show_row_index=False
            )
            try:
                self.sheet.set_options(
                    table_bg="#f8fafc",
                    frame_bg="#f8fafc",
                    grid_color="#cbd5e1",
                    show_vertical_grid=False,
                    show_horizontal_grid=True,
                    show_row_index=False,
                    header_bg="#f1f5f9",
                    header_fg="#0f172a",
                    header_grid_color="#cbd5e1",
                    show_vertical_header_grid=False,
                    show_horizontal_header_grid=True,
                    font=("Segoe UI", 11, "normal"),
                    header_font=("Segoe UI", 11, "bold"),
                    row_height=44,
                    header_height=38,
                    select_bg="#e2e8f0",
                    select_fg="#0f172a",
                    selected_cells_border_color="#94a3b8"
                )
            except Exception as e:
                print("Error setting options for Employee Master sheet:", e)

            # Center align all columns and headers
            try:
                self.sheet.align_columns(columns=list(range(len(cols))), align="center", align_header=True)
            except Exception as e:
                print("Error setting column alignment on Employee Master sheet:", e)

            self.sheet.pack(side="top", fill="both", expand=True, padx=12, pady=(4, 14))

            def do_resize(event=None):
                w = table_card.winfo_width() - 42
                if w > 100:
                    total_w = sum(self.col_weights)
                    for i, wt in enumerate(self.col_weights):
                        try:
                            self.sheet.column_width(column=i, width=max(44, int(w * wt / total_w)))
                        except:
                            pass
                    try:
                        self.sheet.refresh()
                    except:
                        pass

            table_card._resize_timer = None
            def on_configure(event=None):
                if getattr(table_card, "_resize_timer", None):
                    try:
                        table_card.after_cancel(table_card._resize_timer)
                    except:
                        pass
                table_card._resize_timer = table_card.after(80, do_resize)

            table_card.bind("<Configure>", on_configure)
            try:
                self.sheet.bind("<Configure>", on_configure)
            except:
                pass
            
            # Bind events on sheet selection/edit
            try:
                self.sheet.enable_bindings(("single_select", "row_select", "arrowkeys", "copy", "select_all", "right_click_popup_menu"))
                extra_bindings = [
                    ("row_select", lambda event=None: self.on_row_select()),
                    ("deselect_all", lambda event=None: self.on_row_select()),
                    ("select_all", lambda event=None: self.on_row_select()),
                    ("drag_select_rows", lambda event=None: self.on_row_select())
                ]
                self.sheet.extra_bindings(extra_bindings)
                self.sheet.bind("<ButtonRelease-1>", lambda e: self.on_row_select())
                self.sheet.bind("<KeyRelease>", lambda e: self.on_row_select())
                self.sheet.bind("<Double-1>", lambda e: self._edit_selected())
            except Exception:
                pass

        else:
            self.use_tksheet = False
            self.sheet = None

            self.tree = ttk.Treeview(
                table_card,
                columns=("s_no", "id", "name", "desc", "phone"),
                show="headings",
                selectmode="browse",
            )
            self.tree.heading("s_no", text="S.No"); self.tree.column("s_no", width=80, anchor="center")
            self.tree.heading("id", text="Operator ID"); self.tree.column("id", width=150, anchor="center")
            self.tree.heading("name", text="Name"); self.tree.column("name", width=250, anchor="w")
            self.tree.heading("desc", text="Description"); self.tree.column("desc", width=400, anchor="w")
            self.tree.heading("phone", text="Phone"); self.tree.column("phone", width=150, anchor="center")

            vsb = ttk.Scrollbar(table_card, orient="vertical", command=self.tree.yview)
            hsb = ttk.Scrollbar(table_card, orient="horizontal", command=self.tree.xview)

            self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

            self.tree.grid(row=0, column=0, sticky="nsew")
            vsb.grid(row=0, column=1, sticky="ns")
            hsb.grid(row=1, column=0, sticky="ew")

            self.tree.bind("<Double-1>", lambda e: self._edit_selected())
            self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_row_select())

    def refresh_table(self):
        if self.use_tksheet and self.sheet:
            try:
                data = [
                    [
                        i + 1,
                        op.get("id", ""),
                        op.get("name", ""),
                        op.get("description", ""),
                        op.get("phone", ""),
                    ]
                    for i, op in enumerate(self.operators)
                ]
                self.sheet.set_sheet_data(data)

                # guest user is index 0
                try:
                    self.sheet.highlight_rows(rows=[0], bg="#f1f5f9", fg="#94a3b8")
                    self.sheet.readonly_rows(rows=[0])
                except Exception:
                    pass

                try:
                    w = self.sheet.master.winfo_width() - 42
                    if w > 100:
                        total_w = sum(self.col_weights)
                        for idx, wt in enumerate(self.col_weights):
                            try: self.sheet.column_width(column=idx, width=max(44, int(w * wt / total_w)))
                            except: pass
                except:
                    pass

                self.sheet.refresh()

            except Exception:
                pass

        else:
            try:
                for r in self.tree.get_children():
                    self.tree.delete(r)

                for i, op in enumerate(self.operators):
                    tags = ("guest",) if str(op.get("id")) == "999" else ()
                    self.tree.insert(
                        "", "end",
                        values=(i + 1, op.get("id", ""), op.get("name", ""), op.get("description", ""), op.get("phone", "")),
                        tags=tags
                    )
                self.tree.tag_configure("guest", background="#f1f5f9", foreground="#94a3b8")
            except Exception:
                pass

    def _get_selected_index(self):
        try:
            if self.use_tksheet and self.sheet is not None:
                selected = self.sheet.get_selected_rows()
                row_idx = None
                if selected:
                    row_idx = next(iter(selected))
                else:
                    selected_cells = self.sheet.get_selected_cells()
                    if selected_cells:
                        row_idx = next(iter(selected_cells))[0]
                if row_idx is not None:
                    data = self.sheet.get_sheet_data()
                    if 0 <= row_idx < len(data):
                        op_id = self.sheet.get_cell_data(row_idx, 1)
                        for i, op in enumerate(self.operators):
                            if str(op.get("id", "")) == str(op_id):
                                return i
                return None
            else:
                sel = self.tree.selection()
                if not sel:
                    return None
                vals = self.tree.item(sel[0], "values")
                op_id = str(vals[1])
                for i, op in enumerate(self.operators):
                    if str(op.get("id", "")) == op_id:
                        return i
        except Exception:
            return None

    def _clear_inputs(self):
        try:
            self.id_entry.configure(state="normal")
            self.id_entry.delete(0, "end")
            self.name_entry.delete(0, "end")
            self.phone_entry.delete(0, "end")
            self.desc_e.delete(0, "end")
        except Exception:
            pass
        self.edit_index = None
        try:
            self.action_btn.configure(text="➕  Add Operator")
        except Exception:
            pass
        self.on_row_select()

    def on_row_select(self, event=None):
        if getattr(self, "_select_timer", None) is not None:
            try:
                self.after_cancel(self._select_timer)
            except Exception:
                pass
        self._select_timer = self.after(50, self._process_selection_change)

    def _process_selection_change(self):
        self._select_timer = None
        idx = self._get_selected_index()
        if idx is not None and str(self.operators[idx].get("id")) != "999":
            target_state = "normal"
        else:
            target_state = "disabled"
        
        try:
            if self.del_btn.cget("state") != target_state:
                self.del_btn.configure(state=target_state)
        except Exception:
            pass
        self._update_edit_btn_state()

    def _update_edit_btn_state(self, event=None):
        try:
            if getattr(self, "edit_index", None) is not None:
                if self.edit_btn.cget("text") != "Unsave Changes" or self.edit_btn.cget("state") != "normal":
                    self.edit_btn.configure(text="Unsave Changes", state="normal")
            else:
                target_text = "✏️  Edit Operator"
                idx = self._get_selected_index()
                if idx is not None and str(self.operators[idx].get("id")) != "999":
                    target_state = "normal"
                else:
                    target_state = "disabled"
                if self.edit_btn.cget("text") != target_text or self.edit_btn.cget("state") != target_state:
                    self.edit_btn.configure(text=target_text, state=target_state)
        except Exception:
            pass

    def _edit_selected(self):
        if getattr(self, "edit_index", None) is not None:
            self._clear_inputs()
            return

        idx = self._get_selected_index()
        if idx is None:
            return
        op = self.operators[idx]
        if str(op.get("id")) == "999":
            messagebox.showinfo("Restricted", "The Guest operator cannot be edited.")
            return
        
        self._clear_inputs()
        self.edit_index = idx
        try:
            self.id_entry.configure(state="normal")
            self.id_entry.insert(0, str(op.get("id", "")))
            self.name_entry.insert(0, str(op.get("name", "")))
            self.phone_entry.insert(0, str(op.get("phone", "")))
            self.desc_e.insert(0, str(op.get("description", "")))
            
            self.action_btn.configure(text="💾  Save Operator")
        except Exception:
            pass
        self._update_edit_btn_state()

    def _on_action_clicked(self):
        oid = self.id_entry.get().strip()
        name = self.name_entry.get().strip()
        desc = self.desc_e.get().strip()
        phone = self.phone_entry.get().strip()

        if not oid or not name:
            messagebox.showwarning("Validation", "Operator ID and Name are required.")
            return

        if not (oid.isdigit() and len(oid) == 3):
            messagebox.showwarning("Validation", "Invalid Operator ID. Operator ID must be exactly a 3-digit number.")
            return

        if str(oid) in ["000", "0", "335", "999"]:
            messagebox.showinfo("Reserved ID", f"ID {oid} is reserved by Cherry.")
            return

        if self.edit_index is None:
            # Add
            if any(str(op.get("id", "")) == str(oid) for op in self.operators):
                messagebox.showwarning("Validation", "Operator ID already exists.")
                return
            try:
                conn = sqlite3.connect(data_path("employee_master.db"))
                cursor = conn.cursor()
                cursor.execute("INSERT INTO employee_master (id, name, description, phone) VALUES (?, ?, ?, ?)",
                               (oid, name, desc, phone))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("DB Error", f"Failed to add operator: {e}")
                return
            
            self._load_operators()
            new_idx = next((i for i, op in enumerate(self.operators) if str(op["id"]) == oid), len(self.operators)-1)
            self._post_mutation_actions(new_index=new_idx, action="added", id=oid)
        else:
            # Update
            idx = self.edit_index
            old_op = self.operators[idx]
            old_id = str(old_op.get("id", ""))
            
            if old_id == "999":
                messagebox.showinfo("Action Denied", "The Guest operator cannot be edited.")
                return
                
            try:
                conn = sqlite3.connect(data_path("employee_master.db"))
                cursor = conn.cursor()
                cursor.execute("UPDATE employee_master SET id=?, name=?, description=?, phone=? WHERE id=?",
                               (oid, name, desc, phone, old_id))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("Update Error", f"Failed to update DB entry: {e}")
                return
                
            self._load_operators()
            new_idx = next((i for i, op in enumerate(self.operators) if str(op["id"]) == oid), idx)
            self._post_mutation_actions(new_index=new_idx, action="updated", id=oid)
            
            # restore mode
            self.edit_index = None
            self.action_btn.configure(text="➕  Add Operator")

    def _post_mutation_actions(self, new_index, action: str, id: str):
        try:
            self.refresh_table()
            if getattr(self, "use_tksheet", False) and getattr(self, "sheet", None):
                try:
                    self._fade_row(new_index)
                except Exception:
                    pass
            self._clear_inputs()
            try:
                self.id_entry.focus_set()
            except Exception:
                pass
            try:
                if self.app and hasattr(self.app, "status_label"):
                    self.app.status_label.configure(text=f"Operator {action}: {id} ✅")
            except Exception:
                pass
            try:
                if self.use_tksheet:
                    self.sheet.select_row(new_index)
            except Exception:
                pass
        except Exception:
            pass

    def delete_selected(self):
        idx = self._get_selected_index()
        if idx is None:
            messagebox.showinfo("Delete Operator", "Please select a row to delete.")
            return
        op = self.operators[idx]
        if str(op.get('id', '')) == "999":
            messagebox.showinfo("Action Denied", "The Guest operator cannot be deleted.")
            return
        if not messagebox.askyesno("Confirm Delete", f"Delete operator {op.get('id')} - {op.get('name')} ?"):
            return
        try:
            conn = sqlite3.connect(data_path("employee_master.db"))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM employee_master WHERE id=?", (op.get('id'),))
            conn.commit()
            conn.close()
            
            self._load_operators()
            self.refresh_table()
            self._clear_inputs()
            try:
                if self.app and hasattr(self.app, "status_label"):
                    self.app.status_label.configure(text=f"Deleted operator {op.get('id')} ✅")
            except Exception:
                pass
        except Exception as e:
            messagebox.showerror("Delete Failed", f"Could not delete: {e}")

    def _fade_row(self, row_index):
        if not (self.use_tksheet and self.sheet):
            return
        start_r, start_g, start_b = (255, 245, 120)
        end_r, end_g, end_b = (255, 255, 255)
        steps = 10
        duration = 20

        def interpolate(t):
            r = int(start_r + (end_r - start_r) * t)
            g = int(start_g + (end_g - start_g) * t)
            b = int(start_b + (end_b - start_b) * t)
            return f"#{r:02x}{g:02x}{b:02x}"

        def animate(frame=0):
            try:
                if frame <= steps:
                    color = interpolate(frame / steps)
                    self.sheet.highlight_rows(rows=[row_index], bg=color)
                    self.after(duration, lambda: animate(frame + 1))
                else:
                    self.sheet.highlight_rows(rows=[row_index], bg=None)
                    try:
                        self.sheet.highlight_rows(rows=[0], bg="#f1f5f9", fg="#94a3b8")
                    except:
                        pass
            except Exception:
                pass

        animate(0)
        try:
            self.sheet.see(row_index, 0)
        except Exception:
            pass

    def _safe_resize(self):
        pass

    def go_back(self, event=None):
        try:
            self.app.load_settings_page()
        except:
            try: self.app.load_settings()
            except: pass

    def highlight_entry(self, entry, active):
        try:
            if active:
                entry.configure(border_width=2, border_color="#475569")
            else:
                entry.configure(border_width=1, border_color="#cbd5e1")
        except Exception:
            pass

    def destroy(self):
        super().destroy()

class CustomerMasterPage(ctk.CTkFrame):
    FNAME = "customers.json"

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=("white", "#1c1c1c"))
        self.app = app
        self.customers = []
        self.use_tksheet = False
        self.sheet = None
        self.tree = None

        # Proportional weights: [S.No, Code, Customer Name, Description, Email, Phone]
        self.col_weights = [5, 15, 25, 25, 20, 10]

        self.edit_index = None
        self.search_var = tk.StringVar()

        self._load_customers()
        self.build_ui()
        self.refresh_table()

        try:
            self.after(100, self._safe_resize)
        except Exception:
            pass

    def _load_customers(self):
        try:
            conn = sqlite3.connect(data_path("customers.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT code, name, description, email, phone FROM customers")
            rows = cursor.fetchall()
            conn.close()
            self.customers = [
                {"code": r[0], "name": r[1], "description": r[2] or "", "email": r[3] or "", "phone": r[4] or ""}
                for r in rows
            ]
        except Exception as e:
            messagebox.showerror("Load Error", f"Failed to load customers from DB: {e}")
            self.customers = []

    def build_ui(self):
        self.configure(fg_color="#ffffff")

        # ====== HEADER ======
        header_strip = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0, border_width=0)
        header_strip.pack(fill="x")

        inner_hdr = ctk.CTkFrame(header_strip, fg_color="transparent")
        inner_hdr.pack(fill="x", padx=24, pady=(18, 16))

        # Left: Back button + Title
        left_block = ctk.CTkFrame(inner_hdr, fg_color="transparent")
        left_block.pack(side="left", fill="y", anchor="center")

        # Back Button — white glass + violet border
        ctk.CTkButton(
            left_block,
            text="← Back",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=36,
            width=90,
            corner_radius=12,
            font=("Segoe UI", 12, "bold"),
            command=self.go_back
        ).pack(side="left", padx=(0, 20))

        # Title block
        title_container = ctk.CTkFrame(left_block, fg_color="transparent")
        title_container.pack(side="left", fill="y", anchor="center")

        ctk.CTkLabel(
            title_container,
            text="Customer Master",
            font=("Segoe UI", 24, "bold"),
            text_color="#0f172a",
            anchor="w"
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_container,
            text="Add, edit, and manage your customer records.",
            font=("Segoe UI", 13),
            text_color="#64748b",
            anchor="w"
        ).pack(anchor="w", pady=(3, 0))

        # Right: Company Logo
        try:
            self.logo_img4 = self.app.get_cached_logo((144, 40))
            if self.logo_img4:
                ctk.CTkLabel(inner_hdr, text="", image=self.logo_img4).pack(side="right", padx=(10, 0))
        except Exception as e:
            print(f"Error loading logo in CustomerMasterPage: {e}")

        # ====== GLASS PANEL — Form / Filter card ======
        form_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",   # lavender shadow
            corner_radius=26
        )
        form_shadow.pack(fill="x", padx=20, pady=(14, 8))

        add_frame = ctk.CTkFrame(
            form_shadow,
            fg_color="#f8fafc",
            corner_radius=24,
            border_width=1,
            border_color="#cbd5e1"
        )
        add_frame.pack(fill="both", expand=True, padx=(1, 3), pady=(1, 3))

        # Card header row
        card_hdr = ctk.CTkFrame(add_frame, fg_color="transparent")
        card_hdr.pack(fill="x", padx=22, pady=(10, 6))

        ctk.CTkLabel(
            card_hdr,
            text="📋  Customer Details",
            font=("Segoe UI", 16, "bold"),
            text_color="#1e293b",
            anchor="w"
        ).pack(side="left", anchor="w")

        # Divider
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x", padx=0)

        # ====== FORM GRID ======
        form_grid = ctk.CTkFrame(add_frame, fg_color="transparent")
        form_grid.pack(fill="x", padx=22, pady=(12, 0))
        for col in range(4):
            form_grid.grid_columnconfigure(col, weight=1, uniform="form_col")

        def make_label(parent, txt):
            ctk.CTkLabel(
                parent,
                text=txt,
                font=("Segoe UI", 10, "bold"),
                text_color="#64748b",
                anchor="w"
            ).pack(anchor="w", pady=(0, 4))

        def make_entry(parent):
            e = ctk.CTkEntry(
                parent,
                height=32,
                corner_radius=12,
                border_width=1,
                border_color="#cbd5e1",
                fg_color="#ffffff",
                text_color="#1e293b",
                font=("Segoe UI", 12)
            )
            e.pack(fill="x")
            return e

        def get_form_cell(row, col, padx=(0, 14), columnspan=1):
            cell = ctk.CTkFrame(form_grid, fg_color="transparent")
            cell.grid(row=row, column=col, columnspan=columnspan, sticky="nsew", padx=padx, pady=(0, 8))
            return cell

        # Row 0: Code, Name, Email, Phone
        c00 = get_form_cell(0, 0)
        make_label(c00, "Code")
        self.code_e = make_entry(c00)

        c01 = get_form_cell(0, 1)
        make_label(c01, "Customer Name")
        self.name_e = make_entry(c01)

        c02 = get_form_cell(0, 2)
        make_label(c02, "Email")
        self.email_e = make_entry(c02)

        c03 = get_form_cell(0, 3, padx=(0, 0))
        make_label(c03, "Phone")
        self.phone_e = make_entry(c03)

        # Row 1: Description
        c10 = get_form_cell(1, 0, columnspan=4, padx=(0, 0))
        make_label(c10, "Description")
        self.desc_e = make_entry(c10)

        # Thin divider + action buttons
        ctk.CTkFrame(
            add_frame,
            fg_color="#e2e8f0",
            height=1,
            corner_radius=0
        ).pack(fill="x")

        actions_bar = ctk.CTkFrame(add_frame, fg_color="transparent")
        actions_bar.pack(fill="x", padx=22, pady=(8, 12))

        # Search bar on the left
        search_frame = ctk.CTkFrame(actions_bar, fg_color="transparent")
        search_frame.pack(side="left")

        ctk.CTkLabel(
            search_frame,
            text="🔍  Search:",
            font=("Segoe UI", 11, "bold"),
            text_color="#64748b",
            anchor="w"
        ).pack(side="left", padx=(0, 6))

        search_e = ctk.CTkEntry(
            search_frame,
            textvariable=self.search_var,
            width=220,
            height=32,
            corner_radius=12,
            border_width=1,
            border_color="#cbd5e1",
            fg_color="#ffffff",
            text_color="#1e293b",
            font=("Segoe UI", 12)
        )
        search_e.pack(side="left")
        search_e.bind("<KeyRelease>", lambda e: self.refresh_table())
        search_e.bind("<FocusIn>", lambda e, ent=search_e: self.highlight_entry(ent, True))
        search_e.bind("<FocusOut>", lambda e, ent=search_e: self.highlight_entry(ent, False))

        buttons_wrapper = ctk.CTkFrame(actions_bar, fg_color="transparent")
        buttons_wrapper.pack(side="right")

        # Add Button — btn-primary style
        self.action_btn = ctk.CTkButton(
            buttons_wrapper,
            text="➕  Add Customer",
            text_color="#ffffff",
            fg_color="#475569",
            hover_color="#334155",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._on_action_clicked
        )
        self.action_btn.pack(side="left", padx=(0, 8))

        # Edit Button — btn-secondary style
        self.edit_btn = ctk.CTkButton(
            buttons_wrapper,
            text="✏️  Edit Customer",
            text_color="#475569",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#cbd5e1",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._edit_selected,
            state="disabled"
        )
        self.edit_btn.pack(side="left", padx=(0, 8))

        # Delete Button — red secondary style
        self.del_btn = ctk.CTkButton(
            buttons_wrapper,
            text="🗑️  Delete Selected",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=32,
            width=158,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._delete_selected,
            state="disabled"
        )
        self.del_btn.pack(side="left")

        # Bind focus highlights
        for entry in (self.code_e, self.name_e, self.desc_e, self.email_e, self.phone_e):
            entry.bind("<FocusIn>", lambda e, ent=entry: self.highlight_entry(ent, True))
            entry.bind("<FocusOut>", lambda e, ent=entry: self.highlight_entry(ent, False))

        # ====== TABLE (flat grey — matches ReportPage) ======
        table_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        table_shadow.pack(fill="both", expand=True, padx=0, pady=0)

        table_card = ctk.CTkFrame(
            table_shadow,
            fg_color="#f8fafc",
            corner_radius=0,
            border_width=0
        )
        table_card.pack(fill="both", expand=True, padx=0, pady=0)

        ctk.CTkLabel(
            table_card,
            text="CUSTOMER RECORDS",
            font=("Segoe UI", 10, "bold"),
            text_color="#94a3b8",
            anchor="w"
        ).pack(side="top", anchor="w", padx=18, pady=(8, 4))

        # Try import tksheet
        try:
            from tksheet import Sheet
            SheetClass = Sheet
        except Exception:
            try:
                SheetClass = tksheet.Sheet
            except Exception:
                SheetClass = None

        cols = ["S.No", "Code", "Customer Name", "Description", "Email", "Phone"]

        if SheetClass is not None:
            self.use_tksheet = True
            self.sheet = SheetClass(
                table_card,
                headers=cols,
                show_x_scrollbar=False,
                show_y_scrollbar=True,
                show_row_index=False
            )
            try:
                self.sheet.set_options(
                    table_bg="#f8fafc",
                    frame_bg="#f8fafc",
                    grid_color="#cbd5e1",
                    show_vertical_grid=False,
                    show_horizontal_grid=True,
                    show_row_index=False,
                    header_bg="#f1f5f9",
                    header_fg="#0f172a",
                    header_grid_color="#cbd5e1",
                    show_vertical_header_grid=False,
                    show_horizontal_header_grid=True,
                    font=("Segoe UI", 11, "normal"),
                    header_font=("Segoe UI", 11, "bold"),
                    row_height=44,
                    header_height=38,
                    select_bg="#e2e8f0",
                    select_fg="#0f172a",
                    selected_cells_border_color="#94a3b8"
                )
            except Exception as e:
                print("Error setting options for Customer Master sheet:", e)

            # Center align all columns and headers
            try:
                self.sheet.align_columns(columns=list(range(len(cols))), align="center", align_header=True)
            except Exception as e:
                print("Error setting column alignment on Customer Master sheet:", e)

            self.sheet.pack(side="top", fill="both", expand=True, padx=12, pady=(4, 14))

            def do_resize(event=None):
                w = table_card.winfo_width() - 42
                if w > 100:
                    total_w = sum(self.col_weights)
                    for i, wt in enumerate(self.col_weights):
                        try:
                            self.sheet.column_width(column=i, width=max(44, int(w * wt / total_w)))
                        except:
                            pass
                    try:
                        self.sheet.refresh()
                    except:
                        pass

            table_card._resize_timer = None
            def on_configure(event=None):
                if getattr(table_card, "_resize_timer", None):
                    try:
                        table_card.after_cancel(table_card._resize_timer)
                    except:
                        pass
                table_card._resize_timer = table_card.after(80, do_resize)

            table_card.bind("<Configure>", on_configure)
            try:
                self.sheet.bind("<Configure>", on_configure)
            except:
                pass
            
            # Bind events on sheet selection/edit
            try:
                self.sheet.enable_bindings(("single_select", "row_select", "arrowkeys", "copy", "select_all", "right_click_popup_menu"))
                extra_bindings = [
                    ("row_select", lambda event=None: self.on_row_select()),
                    ("deselect_all", lambda event=None: self.on_row_select()),
                    ("select_all", lambda event=None: self.on_row_select()),
                    ("drag_select_rows", lambda event=None: self.on_row_select())
                ]
                self.sheet.extra_bindings(extra_bindings)
                self.sheet.bind("<ButtonRelease-1>", lambda e: self.on_row_select())
                self.sheet.bind("<KeyRelease>", lambda e: self.on_row_select())
                self.sheet.bind("<Double-1>", lambda e: self._edit_selected())
            except Exception:
                pass

        else:
            self.use_tksheet = False
            self.sheet = None

            self.tree = ttk.Treeview(
                table_card,
                columns=("s_no", "code", "name", "desc", "email", "phone"),
                show="headings",
                selectmode="browse",
            )
            self.tree.heading("s_no", text="S.No"); self.tree.column("s_no", width=80, anchor="center")
            self.tree.heading("code", text="Code"); self.tree.column("code", width=120, anchor="center")
            self.tree.heading("name", text="Customer Name"); self.tree.column("name", width=250, anchor="w")
            self.tree.heading("desc", text="Description"); self.tree.column("desc", width=350, anchor="w")
            self.tree.heading("email", text="Email"); self.tree.column("email", width=200, anchor="w")
            self.tree.heading("phone", text="Phone"); self.tree.column("phone", width=120, anchor="center")

            vsb = ttk.Scrollbar(table_card, orient="vertical", command=self.tree.yview)
            hsb = ttk.Scrollbar(table_card, orient="horizontal", command=self.tree.xview)

            self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

            self.tree.grid(row=0, column=0, sticky="nsew")
            vsb.grid(row=0, column=1, sticky="ns")
            hsb.grid(row=1, column=0, sticky="ew")

            self.tree.bind("<Double-1>", lambda e: self._edit_selected())
            self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_row_select())

    def refresh_table(self):
        query = self.search_var.get().strip().lower()

        def match(rec):
            if not query:
                return True
            return (
                query in str(rec.get("code", "")).lower()
                or query in str(rec.get("name", "")).lower()
                or query in str(rec.get("description", "")).lower()
                or query in str(rec.get("email", "")).lower()
                or query in str(rec.get("phone", "")).lower()
            )

        if self.use_tksheet and self.sheet:
            try:
                matched_customers = [c for c in self.customers if match(c)]
                data = [
                    [
                        i + 1,
                        c.get("code", ""),
                        c.get("name", ""),
                        c.get("description", ""),
                        c.get("email", ""),
                        c.get("phone", ""),
                    ]
                    for i, c in enumerate(matched_customers)
                ]
                self.sheet.set_sheet_data(data)

                try:
                    w = self.sheet.master.winfo_width() - 42
                    if w > 100:
                        total_w = sum(self.col_weights)
                        for idx, wt in enumerate(self.col_weights):
                            try: self.sheet.column_width(column=idx, width=max(44, int(w * wt / total_w)))
                            except: pass
                except:
                    pass

                self.sheet.refresh()

            except Exception:
                pass

        else:
            try:
                for r in self.tree.get_children():
                    self.tree.delete(r)

                for i, c in enumerate(self.customers):
                    if not match(c):
                        continue

                    self.tree.insert(
                        "", "end",
                        values=(i + 1, c.get("code", ""), c.get("name", ""), c.get("description", ""), c.get("email", ""), c.get("phone", ""))
                    )
            except Exception:
                pass

    def _get_selected_index(self):
        try:
            if self.use_tksheet and self.sheet is not None:
                selected = self.sheet.get_selected_rows()
                row_idx = None
                if selected:
                    row_idx = next(iter(selected))
                else:
                    selected_cells = self.sheet.get_selected_cells()
                    if selected_cells:
                        row_idx = next(iter(selected_cells))[0]
                if row_idx is not None:
                    data = self.sheet.get_sheet_data()
                    if 0 <= row_idx < len(data):
                        code = self.sheet.get_cell_data(row_idx, 1)
                        for i, c in enumerate(self.customers):
                            if str(c.get("code", "")) == str(code):
                                return i
                return None
            else:
                sel = self.tree.selection()
                if not sel:
                    return None
                vals = self.tree.item(sel[0], "values")
                code = str(vals[1])
                for i, c in enumerate(self.customers):
                    if str(c.get("code", "")) == code:
                        return i
        except Exception:
            return None

    def _clear_inputs(self):
        try:
            self.code_e.delete(0, "end")
            self.name_e.delete(0, "end")
            self.desc_e.delete(0, "end")
            self.email_e.delete(0, "end")
            self.phone_e.delete(0, "end")
        except Exception:
            pass
        self.edit_index = None
        try:
            self.action_btn.configure(text="➕  Add Customer")
        except Exception:
            pass
        self.on_row_select()

    def on_row_select(self, event=None):
        if getattr(self, "_select_timer", None) is not None:
            try:
                self.after_cancel(self._select_timer)
            except Exception:
                pass
        self._select_timer = self.after(50, self._process_selection_change)

    def _process_selection_change(self):
        self._select_timer = None
        idx = self._get_selected_index()
        target_state = "normal" if idx is not None else "disabled"
        try:
            if self.del_btn.cget("state") != target_state:
                self.del_btn.configure(state=target_state)
        except Exception:
            pass
        self._update_edit_btn_state()

    def _update_edit_btn_state(self, event=None):
        try:
            if getattr(self, "edit_index", None) is not None:
                if self.edit_btn.cget("text") != "Unsave Changes" or self.edit_btn.cget("state") != "normal":
                    self.edit_btn.configure(text="Unsave Changes", state="normal")
            else:
                target_text = "✏️  Edit Customer"
                idx = self._get_selected_index()
                target_state = "normal" if idx is not None else "disabled"
                if self.edit_btn.cget("text") != target_text or self.edit_btn.cget("state") != target_state:
                    self.edit_btn.configure(text=target_text, state=target_state)
        except Exception:
            pass

    def _edit_selected(self):
        if getattr(self, "edit_index", None) is not None:
            self._clear_inputs()
            return

        idx = self._get_selected_index()
        if idx is None:
            return
        self._load_into_form(idx)
        self.on_row_select()

    def _load_into_form(self, idx):
        try:
            rec = self.customers[idx]
            self.code_e.delete(0, "end"); self.code_e.insert(0, str(rec.get("code","")))
            self.name_e.delete(0, "end"); self.name_e.insert(0, str(rec.get("name","")))
            self.desc_e.delete(0, "end"); self.desc_e.insert(0, str(rec.get("description","")))
            self.email_e.delete(0, "end"); self.email_e.insert(0, str(rec.get("email","")))
            self.phone_e.delete(0, "end"); self.phone_e.insert(0, str(rec.get("phone","")))
            self.edit_index = idx
            self.action_btn.configure(text="Update Customer")
        except Exception:
            pass

    def _on_action_clicked(self):
        code = self.code_e.get().strip()
        name = self.name_e.get().strip()
        desc = self.desc_e.get().strip()
        email = self.email_e.get().strip()
        phone = self.phone_e.get().strip()

        if not code or not name:
            messagebox.showwarning("Validation", "Code and Customer Name are required.")
            return
        if email and ("@" not in email or "." not in email):
            messagebox.showwarning("Validation", "Invalid email.")
            return
        if phone and not phone.isdigit():
            messagebox.showwarning("Validation", "Phone must be digits.")
            return

        if self.edit_index is None:
            if any(str(c.get("code", "")) == code for c in self.customers):
                messagebox.showwarning("Validation", "Code already exists.")
                return
            try:
                conn = sqlite3.connect(data_path("customers.db"))
                cursor = conn.cursor()
                cursor.execute("INSERT INTO customers (code, name, description, email, phone) VALUES (?, ?, ?, ?, ?)",
                               (code, name, desc, email, phone))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("DB Error", f"Failed to add customer: {e}")
                return
                
            self._load_customers()
            self.refresh_table()

            new_idx = next((i for i, c in enumerate(self.customers) if str(c["code"]) == code), len(self.customers) - 1)
            try:
                self.after(120, lambda idx=new_idx: self._blink_new_row(idx))
                self.after(180, lambda idx=new_idx: self._fade_row(idx))
            except Exception:
                pass

            self._clear_inputs()
            try: self.code_e.focus_set()
            except Exception: pass
            
            try:
                self.app.status_label.configure(text=f"Customer added: {code} ✅")
            except Exception:
                pass
        else:
            idx = self.edit_index
            old_code = self.customers[idx].get("code")
            try:
                conn = sqlite3.connect(data_path("customers.db"))
                cursor = conn.cursor()
                cursor.execute("UPDATE customers SET code=?, name=?, description=?, email=?, phone=? WHERE code=?",
                               (code, name, desc, email, phone, old_code))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("Update Error", f"Failed to update entry: {e}")
                return

            self._load_customers()
            self.refresh_table()

            new_idx = next((i for i, c in enumerate(self.customers) if str(c["code"]) == code), idx)
            def _restore():
                try:
                    if self.use_tksheet:
                        self.sheet.select_row(new_idx)
                except:
                    pass
            self.after(80, _restore)

            self._clear_inputs()
            self.edit_index = None
            self.action_btn.configure(text="➕  Add Customer")

            try:
                self.app.status_label.configure(text=f"Customer updated: {code} ✅")
            except Exception:
                pass

    def _delete_selected(self):
        idx = self._get_selected_index()
        if idx is None:
            messagebox.showwarning("No Selection", "Select a row to delete.")
            return
        rec = self.customers[idx]
        if not messagebox.askyesno("Confirm Delete", f"Delete customer '{rec.get('name','')}' (Code: {rec.get('code','')})?"):
            return
        try:
            conn = sqlite3.connect(data_path("customers.db"))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM customers WHERE code=?", (rec.get('code'),))
            conn.commit()
            conn.close()
            
            self._load_customers()
            self.refresh_table()
            self._clear_inputs()
        except Exception as e:
            messagebox.showerror("Delete Failed", f"Could not delete: {e}")
            return

        try:
            self.app.status_label.configure(text=f"Deleted customer {rec.get('code')} ✅")
        except Exception:
            pass

    def _blink_new_row(self, row_index):
        if not (self.use_tksheet and self.sheet):
            return
        try:
            self.sheet.see(row_index, 0)
            self.sheet.highlight_rows(rows=[row_index], bg="#FFF176")
            self.after(500, lambda: self.sheet.highlight_rows(rows=[row_index], bg=None))
        except Exception:
            pass

    def _fade_row(self, row_index):
        if not (self.use_tksheet and self.sheet):
            return
        try:
            start_r, start_g, start_b = (255, 245, 120)
            end_r, end_g, end_b = (255, 255, 255)
            steps = 12
            duration = 15

            def interp(t):
                r = int(start_r + (end_r - start_r) * t)
                g = int(start_g + (end_g - start_g) * t)
                b = int(start_b + (end_b - start_b) * t)
                return f"#{r:02x}{g:02x}{b:02x}"

            def anim(i=0):
                try:
                    if i <= steps:
                        self.sheet.highlight_rows(rows=[row_index], bg=interp(i / steps))
                        self.after(duration, lambda: anim(i + 1))
                    else:
                        self.sheet.highlight_rows(rows=[row_index], bg=None)
                except Exception:
                    pass

            anim(0)
        except Exception:
            pass

    def _safe_resize(self):
        pass

    def go_back(self, event=None):
        try:
            self.app.load_settings_page()
        except:
            try: self.app.load_settings()
            except: pass

    def highlight_entry(self, entry, active):
        try:
            if active:
                entry.configure(border_width=2, border_color="#475569")
            else:
                entry.configure(border_width=1, border_color="#cbd5e1")
        except Exception:
            pass

    def destroy(self):
        super().destroy()





# ==========================================================
# Run Chat Page — Recreated from Reference Logic
# ==========================================================
class RunChatPage(ctk.CTkFrame):
    STATE_FILE = "runchat_state.json"

    def __init__(self, parent, app):
        super().__init__(parent, fg_color="#ffffff")
        self.app = app
        self.chart_frames = []
        self.chart_sections = []
        self.chart_info = []
        self.saved_selections = []
        self.global_data = {}
        self.chart_device_map = {}      # ✅ fix for NameError (local mapping per chart)
        
        self.operator_map = {}
        self.load_operator_map()

        self.comp_map = self.load_component_specs()
        self._is_active = False   # becomes True when the page is shown

        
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
                inner_hdr, 
                text="🔄 Refresh Graph", 
                width=130, height=36,
                corner_radius=18,
                fg_color="#ffffff",
                text_color="#2563eb",
                border_width=1.5,
                border_color="#3b82f6",
                hover_color="#eff6ff",
                font=("Segoe UI", 13, "bold"),
                command=self.refresh_buffer_data
            ).pack(side="right")
        
        # === Scrollable Canvas Setup ===
        self.canvas = tk.Canvas(self, bg="#ffffff", highlightthickness=0)
        self.scrollbar = ctk.CTkScrollbar(
            self, orientation="vertical", command=self.canvas.yview,
            button_color="#94a3b8", button_hover_color="#64748b",
            fg_color="#e2e8f0", width=8
        )
        self.scrollbar.pack(side="right", fill="y", padx=0, pady=0)
        self.canvas.pack(side="left", fill="both", expand=True, padx=0, pady=0)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.scrollable_frame = tk.Frame(self.canvas, bg="#ffffff")
        self.window_id = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")

        # Full-page overlay used for maximized chart view
        self.expand_overlay = tk.Frame(self, bg="#ffffff")

        self.scrollable_frame.bind("<Configure>", lambda e: self.update_scrollregion())
        self.canvas.bind("<Configure>", lambda e: self.update_scrollregion())

        def _on_page_mousewheel(event):
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        
        self._on_page_mousewheel = _on_page_mousewheel
        
        def _bind_mousewheel(widget):
            widget.bind("<MouseWheel>", self._on_page_mousewheel, add="+")
            for child in widget.winfo_children():
                _bind_mousewheel(child)
        self._bind_mousewheel_recursive = _bind_mousewheel
        
        # Apply to all currently existing widgets in the page
        self._bind_mousewheel_recursive(self)

        self.scrollable_frame.grid_columnconfigure(0, weight=1)
        self.scrollable_frame.grid_columnconfigure(1, weight=1)

        self.add_button = ctk.CTkButton(self.scrollable_frame, text="+", font=("Segoe UI", 28, "bold"),
                                        fg_color="#475569", hover_color="#334155", text_color="#ffffff",
                                        corner_radius=8, width=160, height=60, command=self.add_chart)
        self.add_button.grid(row=0, column=0, padx=8, pady=8, sticky="")

        # === Load previous layout ===
        initial_count, saved_state = self.load_runchat_state()
        
        # Start empty if no saved state

        self.saved_selections = saved_state if saved_state else []

        for _ in range(initial_count):
            self.add_chart()

        self.fix_grid_layout()

        # === Subscribe to live updates ===
        # Initialise timing attrs BEFORE load_existing_buffer so update_with_parsed works
        self._last_draw_ts = 0.0
        self._min_draw_interval = 0.18  # seconds
        self._redraw_scheduled = False

        self.app.data_manager.subscribe(self)
        # === Load existing buffered data ===
        self.load_existing_buffer()

    # ------------------------------------------------------
    # Replay buffered data into charts
    # ------------------------------------------------------
    def load_existing_buffer(self):
        """Replay existing buffered data into charts so they appear filled when page opens."""
        try:
            buffer = getattr(self.app.data_manager, "buffer", [])
            if not buffer:
                print("RunChat preloaded 0 buffered data points.")
                return
            # Temporarily activate so update_with_parsed stores data
            was_active = self._is_active
            self._is_active = True
            for parsed in buffer[-200:]:
                self.update_with_parsed(parsed)
            self._is_active = was_active
            print(f"RunChat preloaded {len(buffer[-200:])} buffered data points.")
        except Exception as e:
            print("RunChat preload error:", e)

    # ------------------------------------------------------
    # Page-visibility hooks
    # ------------------------------------------------------
    def on_show(self):
        """Called by app when this page becomes visible."""
        self._is_active = True
        # optional: trigger an immediate redraw of latest data
        self.after(100, self._batch_redraw)

    def on_hide(self):
        """Called by app when navigating away."""
        self._is_active = False

    def on_parent_resized(self):
        """Called by the main app when the window size changes."""
        self.fix_grid_layout()
        # ------------------------------------------------------
    # Basic Layout Helpers
    # ------------------------------------------------------
    # ------------------------------------------------------
    # Support Utilities
    # ------------------------------------------------------
    def load_operator_map(self):
        try:
            conn = sqlite3.connect(data_path("employee_master.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT id, name FROM employee_master")
            rows = cursor.fetchall()
            conn.close()
            self.operator_map = {str(r[0]): str(r[1]) for r in rows}
        except Exception:
            self.operator_map = {}

    def update_scrollregion(self, event=None, delay=50):
        if hasattr(self, '_scroll_timer'):
            self.after_cancel(self._scroll_timer)
        self._scroll_timer = self.after(delay, lambda: self._apply_scrollregion(event))
        
    def _apply_scrollregion(self, event):
        if getattr(self, "canvas", None) is None or not self.canvas.winfo_exists():
            return
            
        if event and hasattr(event, 'width') and event.widget == self.canvas:
            cw = event.width
            ch = event.height
        else:
            cw = self.canvas.winfo_width()
            ch = self.canvas.winfo_height()
            
        if cw <= 1: return

        # Force Tkinter to fully process all pending layout changes
        self.scrollable_frame.update_idletasks()
        self.canvas.update_idletasks()
        req_h = self.scrollable_frame.winfo_reqheight()
        
        self.canvas.itemconfig(self.window_id, width=cw, height=max(ch, req_h))
        # Update the scrollregion directly using reqheight (more reliable than bbox)
        self.canvas.configure(scrollregion=(0, 0, cw, max(ch, req_h) + 20))

    def fix_grid_layout(self):
        """Rebuild the RunChat grid ensuring equal box size and balanced columns."""
        # If any chart is maximized, the grid is hidden anyway, so skip layout reconstruction
        # This prevents the maximized chart from being erroneously shoved back into a hidden grid!
        if any(getattr(f, "is_expanded", False) for f in self.chart_frames):
            return

        n = len(self.chart_frames)

        # Ensure all frames have consistent appearance (no harsh borders)
        for f in self.chart_frames:
            if isinstance(f, ctk.CTkFrame):
                f.configure(fg_color="#f8fafc", border_color="#cbd5e1", corner_radius=16)
            else:
                f.configure(bg="#f8fafc", bd=0, highlightthickness=0)

        # Calculate number of columns/rows needed
        win_w = self.winfo_width()
        cols = 1 if (n == 1 or win_w < 1100) else 2
        rows = max(1, (n + cols - 1) // cols)

        # Reset previous column configurations
        for i in range(3):
            self.scrollable_frame.grid_columnconfigure(i, weight=0, uniform="")

        # Set uniform column weights for equal sizing
        for i in range(cols):
            self.scrollable_frame.grid_columnconfigure(i, weight=1, uniform="col")
        for r in range(rows):
            self.scrollable_frame.grid_rowconfigure(r, weight=0, uniform="")

        # Re-grid all frames in order (2 per row) into scrollable_frame
        for i, f in enumerate(self.chart_frames):
            r, c = divmod(i, cols)
            top_pad = 16 if r == 0 else 8
            f.grid(in_=self.scrollable_frame, row=r, column=c, columnspan=1, sticky="nsew", padx=12, pady=(top_pad, 8))

        # Properly reposition Add button
        self.reposition_add_button()
        
        # Explicitly trigger scrollregion update so canvas window resizes to fit new children
        self.update_scrollregion()


    def reposition_add_button(self):
        n = len(self.chart_frames)
        win_w = self.winfo_width()
        cols = 1 if (n == 1 or win_w < 1100) else 2

        self.add_button.grid_forget()
        row, col = divmod(n, cols)
        
        cspan = cols if col == 0 else 1
        self.add_button.grid(in_=self.scrollable_frame, row=row, column=col, columnspan=cspan, padx=8, pady=(40, 40), sticky="")
        
        if col == 0:
            self.scrollable_frame.grid_rowconfigure(row, minsize=0)
        self.scrollable_frame.grid_rowconfigure(row + 2, minsize=12)

    # ------------------------------------------------------
    # Add Chart Panel
    # ------------------------------------------------------
    def add_chart(self):
        idx = len(self.chart_frames)
        # Main container - created as child of self so it can be maximized to fill self
        frame = ctk.CTkFrame(self, fg_color="#f8fafc", corner_radius=16, border_width=1, border_color="#cbd5e1")
        frame.pack_propagate(True)
        frame._chart_index = idx

        # Card 1: Header
        header_card = ctk.CTkFrame(frame, fg_color="#ffffff", corner_radius=12, border_width=1, border_color="#cbd5e1")
        header_card.pack(fill="x", padx=16, pady=(12, 4))

        # Card 2: Chart
        chart_card = ctk.CTkFrame(frame, fg_color="#ffffff", corner_radius=12, border_width=1, border_color="#cbd5e1")
        chart_card.pack(fill="both", expand=True, padx=16, pady=8)

        # Card 3: Table (Hidden by default in minimize view)
        table_card = ctk.CTkFrame(frame, fg_color="#f8fafc", corner_radius=12, bg_color="transparent", border_width=1, border_color="#cbd5e1")

        self.chart_frames.append(frame)

        # ensure storage
        self.global_data[idx] = {'x': [], 'y': [], 't': [], 'offset': []}
        while len(self.saved_selections) <= idx:
            self.saved_selections.append({'air_id': None, 'channel': None})

        chart_info = {'win_size': 5, 'start': 0, 'auto_follow': True}
        self.build_chart_panel(idx, chart_info, frame, header_card, chart_card, table_card)
        self.chart_info.append(chart_info)

        self.fix_grid_layout()
        self.save_runchat_state()
        
        # Apply mousewheel binding to the newly created chart elements
        if hasattr(self, "_bind_mousewheel_recursive"):
            self._bind_mousewheel_recursive(frame)

    # ------------------------------------------------------
    # Core chart builder
    # ------------------------------------------------------
    def build_chart_panel(self, idx, chart_info, outer_frame, header_card, chart_card, table_card):
        latest_var = tk.StringVar(value="--")
        
        # Big latest reading display — only visible in maximize view
        huge_latest_frame = tk.Frame(outer_frame, bg="#f8fafc")
        huge_inner = tk.Frame(huge_latest_frame, bg="#f8fafc")
        huge_inner.pack(side="top", pady=(5, 5))
        
        huge_latest_val = tk.Label(huge_inner, textvariable=latest_var, bg="#f8fafc", fg="#00b84b", font=("Segoe UI", 48, "bold"))
        huge_latest_val.pack(side="left")
        
        unit_lbl = tk.Label(huge_inner, text="mm", bg="#f8fafc", fg="#64748b", font=("Segoe UI", 20, "bold"))
        unit_lbl.pack(side="left", padx=(4, 0), anchor="s", pady=(0, 12))

        # === Header Card ===
        control = tk.Frame(header_card, bg="#ffffff")
        control.pack(fill="x", pady=(4, 8), padx=16)

        expanded = False
        latest_container_ref = [None]  # mutable ref so toggle_expand can show/hide it
        def toggle_expand():
            nonlocal expanded
            if not expanded:
                # === MAXIMIZE ===
                outer_frame.is_expanded = True
                expanded = True

                # Hide all other charts and the add button in the grid
                for f in self.chart_frames:
                    if f != outer_frame:
                        f.grid_forget()
                self.add_button.grid_forget()

                # Regrid this chart to take up the full scrollable width
                outer_frame.grid(in_=self.scrollable_frame, row=0, column=0, columnspan=3, sticky="nsew", padx=12, pady=16)

                # Make the chart significantly taller for the maximized view
                chart_card.configure(height=450)
                chart_card.pack_propagate(False)

                # Show expanded-only widgets
                expand_btn.configure(text="🗗")
                op_label.pack(side="right", padx=(0, 24))
                huge_latest_frame.pack(side="top", fill="x", before=header_card)
                spc_card.pack(fill="x", padx=16, pady=(0, 10))
                table_card.pack(fill="x", padx=16, pady=(4, 14))

                self.update_scrollregion()

            else:
                # === MINIMIZE ===
                outer_frame.is_expanded = False
                expanded = False

                # Restore expanded-only widgets
                expand_btn.configure(text="⛶")
                op_label.pack_forget()
                huge_latest_frame.pack_forget()
                spc_card.pack_forget()
                table_card.pack_forget()

                # Restore chart to natural height
                chart_card.pack_propagate(True)

                # Rebuild grid to restore all charts
                self.fix_grid_layout()

        def close_chart():
            try:
                # Restore scrollbar and other charts if this one is currently maximized
                if expanded:
                    toggle_expand()

                removed_index = getattr(outer_frame, "_chart_index", None)
                if outer_frame in self.chart_frames:
                    self.chart_frames.remove(outer_frame)
                
                if removed_index is not None:
                    if removed_index < len(self.chart_info):
                        try: del self.chart_info[removed_index]
                        except: pass
                    if removed_index < len(self.chart_sections):
                        try: del self.chart_sections[removed_index]
                        except: pass
                    if removed_index in self.global_data:
                        try: del self.global_data[removed_index]
                        except: pass
                
                try: outer_frame.destroy()
                except: pass

                self.reindex_after_removal(removed_index)
            except Exception as e:
                print("Close chart error:", e)

        # ─── Right Frame (Packed FIRST so it never gets clipped) ───
        right_frame = tk.Frame(control, bg="#ffffff")
        right_frame.pack(side="right")

        close_btn = ctk.CTkButton(
            right_frame, text="✖", font=("Segoe UI", 16, "bold"),
            width=36, height=36, corner_radius=8,
            fg_color="#ffffff", text_color="#ef4444", hover_color="#fee2e2",
            border_width=1, border_color="#e2e8f0",
            command=close_chart
        )
        close_btn.pack(side="right", padx=(10, 0))

        expand_btn = ctk.CTkButton(
            right_frame, text="⛶", font=("Segoe UI", 18, "bold"),
            width=36, height=36, corner_radius=8,
            fg_color="#ffffff", text_color="#1e293b", hover_color="#f1f5f9",
            border_width=1, border_color="#e2e8f0",
            command=toggle_expand
        )
        expand_btn.pack(side="right", padx=(10, 0))

        # Create new SPC Card for maximized view
        spc_card = ctk.CTkFrame(outer_frame, fg_color="#f8fafc", corner_radius=12, border_width=1, border_color="#e2e8f0")
        spc_vars = {
            "cp": tk.StringVar(value="Cp: --"),
            "cpk": tk.StringVar(value="Cpk: --"),
            "pp": tk.StringVar(value="Pp: --"),
            "ppk": tk.StringVar(value="Ppk: --")
        }
        
        for i, (key, var) in enumerate(spc_vars.items()):
            spc_card.grid_columnconfigure(i, weight=1)
            lbl = ctk.CTkLabel(spc_card, textvariable=var, font=("Segoe UI", 16, "bold"), text_color="#1e293b")
            lbl.grid(row=0, column=i, padx=10, pady=16, sticky="nsew")
        
        op_var = tk.StringVar(value="Operator: --")
        op_label = tk.Label(right_frame, textvariable=op_var, bg="#ffffff", fg="#475569", font=("Segoe UI", 11, "bold"))

        # ─── Left Frame (Takes up remaining space) ───
        left_frame = tk.Frame(control, bg="#ffffff")
        left_frame.pack(side="left", fill="x", expand=True)

        # --- AirGauge selector ---
        air_var = tk.StringVar()
        
        air_container = ctk.CTkFrame(left_frame, fg_color="transparent")
        air_container.pack(side="left", padx=(0, 15), pady=4)
        
        air_lbl = ctk.CTkLabel(air_container, text=" AG ", fg_color="#475569", text_color="#ffffff", font=("Segoe UI", 11, "bold"), corner_radius=4)
        air_lbl.pack(side="left", padx=(0, 4))
        
        air_box = ModernSearchComboBox(
            air_container,
            variable=air_var,
            values=sorted(list(self.comp_map.keys())) or ["None"],
            height=32,
            width=100,
            state="readonly"
        )
        air_box.pack(side="left")

                # --- Channel selector ---
        ch_var = tk.StringVar(value="CH1")
        
        ch_container = ctk.CTkFrame(left_frame, fg_color="transparent")
        ch_container.pack(side="left", padx=(0, 15), pady=4)
        
        ch_lbl = ctk.CTkLabel(ch_container, text=" CH ", fg_color="#475569", text_color="#ffffff", font=("Segoe UI", 11, "bold"), corner_radius=4)
        ch_lbl.pack(side="left", padx=(0, 4))
        
        ch_box = ModernSearchComboBox(
            ch_container,
            variable=ch_var,
            values=["CH1"],
            height=32,
            width=100,
            state="readonly"
        )
        ch_box.pack(side="left")

        # --- Draw selector ---
        draw_var = tk.StringVar(value="DEFAULT")
        
        draw_container = ctk.CTkFrame(left_frame, fg_color="transparent")
        draw_container.pack(side="left", padx=(0, 15), pady=4)
        
        draw_lbl = ctk.CTkLabel(draw_container, text=" DW ", fg_color="#475569", text_color="#ffffff", font=("Segoe UI", 11, "bold"), corner_radius=4)
        draw_lbl.pack(side="left", padx=(0, 4))
        
        draw_box = ModernSearchComboBox(
            draw_container,
            variable=draw_var,
            values=["DEFAULT"],
            height=32,
            width=100,
            state="readonly"
        )
        draw_box.pack(side="left")

        # --- Latest Value Box (removed from header as requested) ---
        latest_container = ctk.CTkFrame(left_frame, fg_color="transparent")
        latest_container_ref[0] = latest_container
        # No widgets created here — Latest is only shown in the big display above chart

        # === Chart Card ===
        fig, ax = plt.subplots(figsize=(6.0, 2.0))
        fig.patch.set_facecolor('#ffffff')
        ax.set_facecolor('#ffffff')
        chart_info.update({'ax': ax, 'fig': fig})
        chart_info['canvas'] = FigureCanvasTkAgg(fig, master=chart_card)
        chart_info['canvas'].get_tk_widget().pack(fill="both", expand=True, pady=(10, 0), padx=20)

        # Matplotlib natively handles resizing the figure and its internal drawing buffer.

        nav_frame = ctk.CTkFrame(chart_card, fg_color="#f8fafc", corner_radius=24)
        nav_frame.pack(fill="x", pady=10, padx=20)

        # title_lbl = tk.Label(nav_frame, text="SPC Record Navigation", bg="#f8fafc", fg="#475569", font=("Segoe UI", 10, "bold"))
        # title_lbl.pack(pady=(8, 0))

        nav_bar = tk.Frame(nav_frame, bg="#f8fafc")
        nav_bar.pack(fill="x", padx=16, pady=(4, 0))

        def move_left():
            data_len = len(self.global_data[outer_frame._chart_index]["x"])
            if data_len == 0: return
            step = max(1, chart_info["win_size"] // 5)
            chart_info["auto_follow"] = False
            chart_info["start"] = max(0, chart_info["start"] - step)
            chart_info["update_visible"]()

        def move_right():
            data_len = len(self.global_data[outer_frame._chart_index]["x"])
            if data_len == 0: return
            step = max(1, chart_info["win_size"] // 5)
            max_start = max(0, data_len - chart_info["win_size"])
            chart_info["start"] = min(max_start, chart_info["start"] + step)
            if chart_info["start"] >= max_start:
                chart_info["auto_follow"] = True
            chart_info["update_visible"]()

        def slider_drag(*args):
            if chart_info.get("_ignore_slider"): return
            data_len = len(self.global_data[outer_frame._chart_index]["x"])
            if data_len == 0: return
            
            if args[0] == "moveto":
                frac = float(args[1])
                max_start = max(0, data_len - chart_info["win_size"])
                chart_info["start"] = int(frac * data_len)
                chart_info["start"] = min(chart_info["start"], max_start)
                chart_info["start"] = max(0, chart_info["start"])
                
                if chart_info["start"] >= max_start:
                    chart_info["auto_follow"] = True
                else:
                    chart_info["auto_follow"] = False
                    
                chart_info["update_visible"]()
            elif args[0] == "scroll":
                if int(args[1]) < 0:
                    move_left()
                else:
                    move_right()

        nav_btn_frame = tk.Frame(nav_bar, bg="#f8fafc")
        nav_btn_frame.pack(side="top", pady=(8, 8), fill="x", padx=10)

        l_btn = ctk.CTkButton(nav_btn_frame, text="❮", font=("Segoe UI", 16), width=32, height=32, corner_radius=8, fg_color="#ffffff", text_color="#475569", border_width=1, border_color="#cbd5e1", hover_color="#f1f5f9", command=move_left)
        l_btn.pack(side="left", padx=(10, 10))

        nav_slider = ctk.CTkScrollbar(nav_btn_frame, orientation="horizontal", height=10, fg_color="transparent", button_color="#94a3b8", button_hover_color="#64748b", command=slider_drag)
        nav_slider.pack(side="left", fill="x", expand=True, padx=10)
        nav_slider.set(0, 1) # Initialize scrollbar
        chart_info["slider"] = nav_slider

        r_btn = ctk.CTkButton(nav_btn_frame, text="❯", font=("Segoe UI", 16), width=32, height=32, corner_radius=8, fg_color="#ffffff", text_color="#475569", border_width=1, border_color="#cbd5e1", hover_color="#f1f5f9", command=move_right)
        r_btn.pack(side="right", padx=(10, 10))

        chart_info["limit_annotations"] = []

        # style setup
        def setup_chart():
            ax.clear()
            for ann in chart_info.get("limit_annotations", []):
                try: ann.remove()
                except: pass
            chart_info["limit_annotations"] = []

            ax.set_facecolor("#ffffff")
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['bottom'].set_visible(True)
            ax.spines['left'].set_visible(True)
            ax.spines['bottom'].set_color('#1e293b')
            ax.spines['left'].set_color('#1e293b')

            ax.grid(True, axis="both", linestyle="--", linewidth=0.6, color="#e2e8f0", zorder=0)

            try:
                ag, ch = air_var.get(), ch_var.get()
                spec = self.comp_map.get(ag, {}).get(ch, {}).get(draw_var.get(), {})
                
                if spec and "drawing_value" in spec and "low_tolerance" in spec and "high_tolerance" in spec:
                    c = float(spec["drawing_value"])
                    lo = float(spec["low_tolerance"])
                    hi = float(spec["high_tolerance"])
                    diff = hi - lo
                    pad = diff * 1.0 if diff >= 1e-9 else 1.0

                    comp_type = spec.get("type", "Shaft")
                    if comp_type == "Shaft":
                        c_high = "#FFEE8C" # bright yellow solid
                        c_low  = "#FF0000" # bright red
                        bg_high = "#FFEE8C"
                        bg_low  = "#FF0000"
                    else:
                        c_high = "#FF0000" # bright red
                        c_low  = "#FFEE8C" # bright yellow solid
                        bg_high = "#FF0000"
                        bg_low  = "#FFEE8C"
                        
                    c_targ = "#3b82f6" # blue
                    bg_mid  = "#00FF00" # bright green solid

                    ax.axhspan(hi, hi + pad, color=bg_high, alpha=1.0, zorder=1)
                    ax.axhspan(lo, hi,       color=bg_mid,  alpha=1.0, zorder=1)
                    ax.axhspan(lo - pad, lo, color=bg_low,  alpha=1.0, zorder=1)

                    ax.axhline(hi, color=c_high, linewidth=1.2, linestyle="--", zorder=2)
                    ax.axhline(c,  color=c_targ, linewidth=1.2, linestyle="--", zorder=2)
                    ax.axhline(lo, color=c_low,  linewidth=1.2, linestyle="--", zorder=2)

                    ax.set_ylim(lo - pad, hi + pad)
                    ax.set_yticks([lo, c, hi])
                    # Show full 3-decimal values (e.g. 100.005) — no scientific notation
                    import matplotlib.ticker as mticker
                    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.3f}"))
                    ax.tick_params(axis='y', labelsize=9, colors="#1e293b", pad=8)
                    ax.tick_params(axis='x', labelsize=10, colors="#1e293b", pad=8)
                else:
                    ax.set_ylim(0, 14)
                    ax.set_yticks([0, 7, 14])
                    ax.set_yticklabels(["", "", "12"])
                    
                    # Draw 'Valid Configuration' dashed line in center (like screenshot)
                    ax.axhline(7, color="#93c5fd", linewidth=1.0, linestyle="--", zorder=2)
                    ann = ax.annotate("Valid Configuration", xy=(0.05, 7), xycoords=("axes fraction", "data"),
                                      fontsize=9, color="#93c5fd", va="bottom", ha="left",
                                      clip_on=False, annotation_clip=False,
                                      fontstyle="italic")
                    chart_info["limit_annotations"].append(ann)

                    # Y-axis label: "Io Spec"
                    ax.set_ylabel("Io Spec", fontsize=10, color="#64748b", labelpad=6)

                    ax.tick_params(axis='x', labelsize=10, colors="#1e293b", pad=8)
                    ax.tick_params(axis='y', labelsize=10, colors="#1e293b", pad=8)

            except Exception as e:
                print(f"Setup chart error: {e}")
                ax.set_ylim(0, 100)

            chart_info["line"], = ax.plot([], [], marker="o", color="#000000", markersize=7, 
                                          linewidth=2.5, linestyle="-", zorder=3)
            chart_info["texts"] = []
            try:
                fig.tight_layout(pad=0.2, rect=[0.02, 0.05, 0.98, 0.95])
            except Exception:
                pass

        setup_chart()

        # === Enhanced Data Table ===
        # === Bordered Data Table using Canvas ===
        # Colors
        ROW_COLORS  = ["#f8fafc", "#ffffff"]
        HEADER_BG   = "#f1f5f9"
        HEADER_FG   = "#0f172a"
        BORDER_CLR  = "#cbd5e1"
        CELL_FG     = "#1e293b"
        LABEL_W     = 90
        MIN_COL_W   = 75
        ROW_H       = 28
        WIN         = chart_info["win_size"]

        # We'll draw everything on the canvas as text + rectangles.
        # Store column label widget references so update_visible can refresh them.
        row_labels = ["S.No", "Reading", "Time", "Date", "Offset"]

        # Outer frame removed, we pack directly to table_card with rounded corners
        tbl_canvas  = tk.Canvas(table_card, bg="#ffffff", highlightthickness=0,
                                height=(ROW_H * len(row_labels) + 1))
        tbl_canvas.pack(side="top", fill="x", expand=True, padx=10, pady=(8, 8))

        # cell_vars[row][col] → StringVar holding the cell text
        # col 0 = label column, cols 1..WIN = value columns
        cell_vars = []
        for r_idx, lbl in enumerate(row_labels):
            row_vars = [tk.StringVar(value=lbl)]   # col-0: always the label
            for _ in range(WIN):
                row_vars.append(tk.StringVar(value=""))
            cell_vars.append(row_vars)

        # Keep canvas item ids so we can update text in-place
        cell_items = {}   # (row, col) → canvas text item id
        rect_items = {}   # (row, col) → canvas rectangle item id

        def _draw_table(total_w):
            """(Re-)draw the whole table to fit total_w pixels."""
            tbl_canvas.delete("all")
            # Enforce minimum column width so that horizontal scrollbar is functional when squeezed
            col_w = max(MIN_COL_W, (total_w - LABEL_W - 2) // max(1, WIN))

            for r_idx in range(len(row_labels)):
                y0 = r_idx * ROW_H + 1   # +1 for top border
                y1 = y0 + ROW_H

                for c_idx in range(WIN + 1):   # 0 = label col
                    x0 = (LABEL_W if c_idx == 0 else LABEL_W + (c_idx - 1) * col_w) + 1
                    x1 = (LABEL_W if c_idx == 0 else LABEL_W + c_idx * col_w)
                    if c_idx == 0:
                        x0 = 1
                        x1 = LABEL_W

                    if r_idx == 0:
                        bg = "#e2e8f0"
                        fg = "#0f172a"
                        fnt = ("Segoe UI", 10, "bold")
                        anc = "center"
                        tx = (x0 + x1) // 2
                    elif c_idx == 0:
                        bg = "#f1f5f9"
                        fg = "#1e293b"
                        fnt = ("Segoe UI", 9, "bold")
                        anc = "center"
                        tx = (x0 + x1) // 2
                    else:
                        bg = "#ffffff"
                        fg = "#1e293b"
                        fnt = ("Segoe UI", 9)
                        anc = "center"
                        tx = (x0 + x1) // 2

                    rid = tbl_canvas.create_rectangle(
                        x0, y0, x1, y1,
                        fill=bg, outline=BORDER_CLR, width=1
                    )
                    tid = tbl_canvas.create_text(
                        tx, (y0 + y1) // 2,
                        text=cell_vars[r_idx][c_idx].get(),
                        fill=fg, font=fnt,
                        anchor=anc
                    )
                    rect_items[(r_idx, c_idx)] = rid
                    cell_items[(r_idx, c_idx)] = tid

            # set canvas scroll-region width
            total_cols_w = LABEL_W + WIN * col_w + 2
            tbl_canvas.configure(scrollregion=(0, 0, total_cols_w, ROW_H * len(row_labels) + 2))
            chart_info['_tbl_col_w'] = col_w

        def _refresh_cells():
            """Update only the text values without redrawing rectangles."""
            col_w = chart_info.get('_tbl_col_w', MIN_COL_W)
            for r_idx in range(len(row_labels)):
                for c_idx in range(WIN + 1):
                    tid = cell_items.get((r_idx, c_idx))
                    if tid:
                        tbl_canvas.itemconfig(tid, text=cell_vars[r_idx][c_idx].get())

        def _on_tbl_resize(event):
            _draw_table(event.width)

        tbl_canvas.bind("<Configure>", _on_tbl_resize)
        # initial draw after geometry settles
        self.after(80, lambda: _draw_table(tbl_canvas.winfo_width() or 700))

        chart_info['table_frame']         = table_card
        chart_info['tbl_canvas']          = tbl_canvas
        chart_info['cell_vars']           = cell_vars
        chart_info['_refresh_cells']      = _refresh_cells
        chart_info['_draw_table']         = _draw_table
        chart_info['row_labels']          = row_labels
        chart_info['resize_table_columns'] = lambda: _draw_table(
            tbl_canvas.winfo_width() or 700
        )

        # legacy 'rows' shim so update_visible can still reference rows dict
        rows = {lbl: i for i, lbl in enumerate(row_labels)}
        chart_info['rows'] = rows
        chart_info['table'] = None   # no ttk.Treeview


        # update visible window
        def update_visible():
            """Redraw chart and update data table for this chart window."""
            data = self.global_data[outer_frame._chart_index]
            n = len(data["x"])
            win = chart_info["win_size"]

            # ---- Handle window start logic ----
            if chart_info["auto_follow"]:
                s = max(0, n - win)
                chart_info["start"] = s
            else:
                s = chart_info["start"]

            max_start = max(0, n - win)
            if "slider" in chart_info:
                try:
                    slider = chart_info["slider"]
                    # CTkScrollbar.set(start, end) — both in range [0.0, 1.0]
                    # start = position of visible window start
                    # end   = position of visible window end
                    total = max(1, n)
                    thumb_size = win / total  # fraction of total data visible
                    start_frac = s / total
                    end_frac = min(1.0, start_frac + thumb_size)

                    chart_info["_ignore_slider"] = True
                    slider.set(start_frac, end_frac)
                    if "pos_var" in chart_info:
                        chart_info["pos_var"].set(f"Position : {int(start_frac * 100)}%")
                    chart_info["_ignore_slider"] = False
                except Exception as e:
                    print("Slider update err:", e)

            e = min(s + win, n)
            xw, yw = data["x"][s:e], data["y"][s:e]
            tw, ow = data["t"][s:e], data["offset"][s:e]
            try:
                resize_fn = chart_info.get('resize_table_columns')
                if callable(resize_fn):
                    resize_fn()
            except Exception:
                pass

            # --- Date Extraction for table (safe) ---
            try:
                all_buf = self.app.data_manager.buffer
                recent_buf = all_buf[max(0, len(all_buf) - n + s):max(0, len(all_buf) - n + e)]
                dates = [b[3] for b in recent_buf] if recent_buf else ["" for _ in range(len(yw))]
            except Exception:
                dates = ["" for _ in range(len(yw))]

            # ---- Update Chart ----
            # Clear old text labels
            for txt in chart_info.get("texts", []):
                txt.remove()
            chart_info["texts"] = []

            if xw:
                # Fixed X-axis window: always show win_size integer positions starting at s+1
                # This prevents the graph from zooming/shifting on first few readings
                import matplotlib.ticker as mticker
                ax.set_xlim(s + 0.5, s + win + 0.5)
                ax.xaxis.set_major_locator(mticker.MaxNLocator(integer=True, prune=None))
                chart_info["line"].set_data(xw, yw)
                
                try:
                    spec = self.comp_map.get(air_var.get(), {}).get(ch_var.get(), {}).get(draw_var.get(), {})
                    lo = float(spec.get("low_tolerance", 0))
                    hi = float(spec.get("high_tolerance", 0))
                    comp_type = spec.get("type", "Shaft")
                except:
                    lo, hi = 0, 0
                    comp_type = "Shaft"

                for xi, yi in zip(xw, yw):
                    color = "#000000"
                    
                    offset_y = (hi - lo) * 0.08 if (hi - lo) > 0 else 0.002
                    
                    import matplotlib.patheffects as path_effects
                    t_obj = ax.text(
                        xi, yi - offset_y, f"{yi:.4f}", 
                        color=color, fontsize=10, ha='center', va='top', fontweight='bold'
                    )
                    t_obj.set_path_effects([path_effects.withStroke(linewidth=3, foreground='white')])
                    chart_info["texts"].append(t_obj)

                chart_info["canvas"].draw()
            else:
                ax.set_xlim(0.5, win + 0.5)  # empty state: show fixed window 1..win
                chart_info["canvas"].draw()

            # ---- Update Table (canvas-based) ----
            WIN = chart_info["win_size"]
            cv  = chart_info.get("cell_vars")
            if cv:
                padded = {
                    "S.No"   : list(range(s + 1, e + 1)),
                    "Reading": [f"{v:.4f}" for v in yw],
                    "Time"   : list(tw),
                    "Date"   : list(dates),
                    "Offset" : list(ow),
                }
                for r_idx, lbl in enumerate(chart_info["row_labels"]):
                    vals = padded.get(lbl, [])
                    pad  = vals + [""] * (WIN - len(vals))
                    cv[r_idx][0].set(lbl)          # col-0: label
                    for c_idx, v in enumerate(pad[:WIN], start=1):
                        cv[r_idx][c_idx].set(str(v))
                rfn = chart_info.get("_refresh_cells")
                if callable(rfn):
                    rfn()

            # ---- Update latest numeric value + color ----
            if yw:
                latest_val = yw[-1]
                latest_var.set(f"{latest_val:.4f}")
                huge_latest = chart_info.get("huge_latest_val")
                if huge_latest:
                    self.update_val_color(huge_latest, air_var.get(), ch_var.get(), latest_val, draw_var.get())

            # ---- Calculate SPC Metrics (only after 50 readings, 10 subgroups of size 5) ----
            try:
                all_y = data["y"]
                total_n = len(all_y)
                
                if total_n < 50:
                    for k in spc_vars:
                        spc_vars[k].set(f"{k.capitalize()}: --")
                else:
                    import statistics
                    mean_val = statistics.mean(all_y)
                    overall_stdev = statistics.stdev(all_y)
                    
                    # Calculate Range for short-term capability
                    # Match ReportPage SPC logic precisely (subgroup_size=10, transposed col ranges)
                    subgroup_size = 10
                    rows = [all_y[i:i + subgroup_size]
                            for i in range(0, len(all_y), subgroup_size)
                            if len(all_y[i:i + subgroup_size]) == subgroup_size]
                    
                    if rows:
                        cols = list(zip(*rows))
                        col_ranges = [max(c) - min(c) for c in cols]
                        r_bar = sum(col_ranges) / len(col_ranges)
                        short_stdev = r_bar / 3.078 # d2 for n=10 is 3.078
                    else:
                        short_stdev = float('inf')
                    
                    spec = self.comp_map.get(air_var.get(), {}).get(ch_var.get(), {}).get(draw_var.get(), {})
                    usl = float(spec.get("high_tolerance", 0))
                    lsl = float(spec.get("low_tolerance", 0))
                    
                    def calc_cp_cpk(stdev):
                        if stdev > 1e-9:
                            cpu = (usl - mean_val) / (3 * stdev)
                            cpl = (mean_val - lsl) / (3 * stdev)
                            cp = (usl - lsl) / (6 * stdev)
                            cpk = min(cpu, cpl)
                            return cp, cpk
                        return float('inf'), float('inf')

                    # Short-term (Cp, Cpk)
                    cp_val, cpk_val = calc_cp_cpk(short_stdev)
                    # Long-term (Pp, Ppk)
                    pp_val, ppk_val = calc_cp_cpk(overall_stdev)
                    
                    spc_vars["cp"].set(f"Cp: {cp_val:.2f}" if cp_val != float('inf') else "Cp: ∞")
                    spc_vars["cpk"].set(f"Cpk: {cpk_val:.2f}" if cpk_val != float('inf') else "Cpk: ∞")
                    spc_vars["pp"].set(f"Pp: {pp_val:.2f}" if pp_val != float('inf') else "Pp: ∞")
                    spc_vars["ppk"].set(f"Ppk: {ppk_val:.2f}" if ppk_val != float('inf') else "Ppk: ∞")

            except Exception as e:
                for k in spc_vars:
                    spc_vars[k].set(f"{k.capitalize()}: Err")


        chart_info["update_visible"] = update_visible

        def on_spec_change(*args):
            # Refresh map from server/storage if possible before redrawing
            self.comp_map = self.load_component_specs()
            setup_chart()
            update_visible()
            self.saved_selections[outer_frame._chart_index] = {"air_id": air_var.get(), "channel": ch_var.get(), "drawing_value": draw_var.get()}
            self.save_runchat_state()

        def update_channels(*_):
            ag = air_var.get()
            ch = ch_var.get()
            if ag in self.comp_map:
                chans = sorted(list(self.comp_map[ag].keys()))
                if not chans:
                    chans = ["CH1"]
                try: ch_box.configure(values=chans)
                except: pass
                if ch not in chans:
                    ch_var.set(chans[0])
                    try: ch_box.set(chans[0])
                    except: pass
                    ch = chans[0]
                    
                if ch in self.comp_map[ag]:
                    draws = sorted(list(self.comp_map[ag][ch].keys()))
                    if not draws:
                        draws = ["DEFAULT"]
                    try: draw_box.configure(values=draws)
                    except: pass
                    if draw_var.get() not in draws:
                        draw_var.set(draws[0])
                        try: draw_box.set(draws[0])
                        except: pass
            else:
                try: ch_box.configure(values=["CH1", "CH2", "CH3", "CH4"])
                except: pass
                if not ch_var.get():
                    ch_var.set("CH1")
                    try: ch_box.set("CH1")
                    except: pass
                try: draw_box.configure(values=["DEFAULT"])
                except: pass
                if not draw_var.get():
                    draw_var.set("DEFAULT")
                    try: draw_box.set("DEFAULT")
                    except: pass
                    
            on_spec_change()

        air_var.trace_add("write", update_channels)
        ch_var.trace_add("write", update_channels)
        draw_var.trace_add("write", on_spec_change)

        # defaults
        sel = self.saved_selections[outer_frame._chart_index]
        
        # Fetch IDs from DB
        try:
            conn = sqlite3.connect(data_path("airgauge_master.db"))
            ids = [str(r[0]) for r in conn.execute("SELECT airgauge_id FROM airgauge_master").fetchall()]
            conn.close()
        except:
            ids = []

        if sel.get("air_id"):
            air_var.set(sel["air_id"])
        elif ids:
            air_var.set(ids[idx % len(ids)])
        
        # Always set a visible channel
        saved_ch = sel.get("channel", "")
        if saved_ch:
            ch_var.set(saved_ch)
            try: ch_box.set(saved_ch)
            except: pass
        else:
            default_ch = f"CH{(idx % 4) + 1}"
            ch_var.set(default_ch)
            try: ch_box.set(default_ch)
            except: pass
            
        saved_dw = sel.get("drawing_value", "")
        if saved_dw:
            draw_var.set(saved_dw)
            try: draw_box.set(saved_dw)
            except: pass
            
        on_spec_change()

        chart_info.update({
            "air_var": air_var, "ch_var": ch_var, "draw_var": draw_var,
            "latest_var": latest_var,
            "huge_latest_val": huge_latest_val,
            "op_var": op_var,
        })
    def reindex_after_removal(self, removed_index):
        """
        Maintain contiguous indices after a chart is removed.
        - Rebuild global_data, saved_selections, chart_device_map to be 0..n-1
        - Update each frame._chart_index attribute
        """
        # Rebuild global_data based on order of self.chart_frames
        rebuilt_global = {}
        new_saved = []

        for new_idx, frm in enumerate(self.chart_frames):
            old_idx = getattr(frm, "_chart_index", None)
            if old_idx is None:
                old_idx = new_idx
            rebuilt_global[new_idx] = self.global_data.get(old_idx, {'x': [], 'y': [], 't': [], 'offset': []})
            # keep saved selection if present
            if old_idx is not None and old_idx < len(self.saved_selections):
                new_saved.append(self.saved_selections[old_idx])
            else:
                new_saved.append({'air_id': None, 'channel': None})

        # replace with rebuilt structures
        self.global_data.clear()
        self.global_data.update(rebuilt_global)
        self.saved_selections = new_saved
        # ✅ Compact chart_device_map (instance attribute, not global)
        new_map = {}
        for new_idx, frm in enumerate(self.chart_frames):
            old_idx = getattr(frm, "_chart_index", None)
            if old_idx is None:
                old_idx = new_idx
            new_map[new_idx] = self.chart_device_map.get(
                old_idx, {"air_id": None, "channel": None}
            )
        self.chart_device_map = new_map
        # update _chart_index on frames
        for i, frm in enumerate(self.chart_frames):
            try:
                frm._chart_index = i
            except Exception:
                pass

        # relayout & save state
        self.fix_grid_layout()
        self.save_runchat_state()

    # ------------------------------------------------------
    # Support Utilities
    # ------------------------------------------------------
    def load_component_specs(self):
        try:
            conn = sqlite3.connect(data_path("component_setup.db"))
            cursor = conn.cursor()
            comp_map = {}
            try:
                cursor.execute("SELECT airgauge_id, channel, drawing_value, properties FROM component_setup")
                rows = cursor.fetchall()
                for ag_id, ch, dv, props_str in rows:
                    if ag_id not in comp_map: comp_map[ag_id] = {}
                    if ch not in comp_map[ag_id]: comp_map[ag_id][ch] = {}
                    try: comp_map[ag_id][ch][dv] = json.loads(props_str)
                    except: comp_map[ag_id][ch][dv] = {}
            except sqlite3.OperationalError:
                # Fallback for old schema
                cursor.execute("SELECT airgauge_id, channel, properties FROM component_setup")
                rows = cursor.fetchall()
                for ag_id, ch, props_str in rows:
                    if ag_id not in comp_map: comp_map[ag_id] = {}
                    if ch not in comp_map[ag_id]: comp_map[ag_id][ch] = {}
                    try:
                        props = json.loads(props_str)
                        dv = props.get("drawing_value", "DEFAULT")
                        comp_map[ag_id][ch][dv] = props
                    except:
                        pass
            conn.close()
            return comp_map
        except Exception as e:
            print("load_component_specs error:", e)
            return {}

    def load_runchat_state(self):
        try:
            with open(self.STATE_FILE, "r") as f:
                s = json.load(f)
            return int(s.get("chart_count", 1)), s.get("saved_selections", [])
        except Exception:
            return 1, []

    def refresh_airgauge_ids(self):
        """Refresh AirGauge ID dropdowns in all charts after config change."""
        try:
            # Reload updated component map
            self.comp_map = self.load_component_specs()

            # Get latest IDs from airgauge_master.db
            try:
                conn = sqlite3.connect(data_path("airgauge_master.db"))
                ids = [str(r[0]) for r in conn.execute("SELECT airgauge_id FROM airgauge_master").fetchall()]
                conn.close()
            except:
                ids = []

            # Update all chart comboboxes
            for info in self.chart_info:
                air_box = info.get("air_var")
                if air_box:
                    # reset dropdown list if supported
                    try:
                        air_box.set("")  # clear selection if outdated
                    except Exception:
                        pass
                ch_box = info.get("ch_var")
                # Optionally update values if using ttk.Combobox
                # Example:
                # info["air_box"]["values"] = ids
            print("✅ RunChatPage AirGauge IDs refreshed.")
        except Exception as e:
            print("RunChat refresh error:", e)


    
    def reload_charts(self):
        """Completely reload all charts from state."""
        for frame in list(self.chart_frames):
            frame.destroy()
        self.chart_frames.clear()
        self.chart_info.clear()
        self.chart_sections.clear()
        self.global_data.clear()
        self.saved_selections.clear()
        
        self.comp_map = self.load_component_specs()
        initial_count, saved_state = self.load_runchat_state()
        self.saved_selections = saved_state if saved_state else []
        for _ in range(initial_count):
            self.add_chart()
        self.fix_grid_layout()

    def save_runchat_state(self):
        """Save how many charts exist and their airgauge/channel selections."""
        try:
            selections = []
            for info in self.chart_info:
                air = info["air_var"].get()
                ch = info["ch_var"].get() or "CH1"
                dv = info.get("draw_var", tk.StringVar(value="DEFAULT")).get()
                selections.append({"air_id": air, "channel": ch, "drawing_value": dv})

            state = {
                "chart_count": len(self.chart_frames),
                "saved_selections": selections
            }
            with open(self.STATE_FILE, "w") as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            print("Save RunChat state error:", e)


    def update_val_color(self, label, air, ch, val, dw="DEFAULT"):
        """Color the label based on which zone (green/red/orange) the value lands in."""
        try:
            spec = self.comp_map.get(air, {}).get(ch, {}).get(dw, {})
            lo, hi = float(spec["low_tolerance"]), float(spec["high_tolerance"])
            comp_type = spec.get("type", "Shaft")

            # Hole: < Lo = Orange (yellow zone), > Hi = Red
            # Shaft: < Lo = Red, > Hi = Orange (yellow zone)

            if val < lo:
                label.config(fg="#ff0000" if comp_type == "Shaft" else "#FF8C00")
            elif val > hi:
                label.config(fg="#FF8C00" if comp_type == "Shaft" else "#ff0000")
            else:
                label.config(fg="#00b84b")  # Green zone
        except Exception:
            label.config(fg="#475569")

    def update_with_parsed(self, parsed):
        """Append data to matching charts and schedule a redraw."""
        try:
            (hh, mm, ss, datestr, Reading, offset, status,
             air_id, ch,
             drawing_val, userID,
             compID, item_name, item_code, cncID) = parsed

            # Normalize incoming air_id and channel to plain strings for matching
            air_id_str = str(air_id).strip().upper().lstrip("AG").lstrip("0") or "0"
            ch_str     = str(ch).strip().upper().lstrip("CH").lstrip("0") or "0"

            matched_any = False
            for i, info in enumerate(self.chart_info):
                # Normalize selected values the same way
                sel_air = str(info["air_var"].get()).strip().upper().lstrip("AG").lstrip("0") or "0"
                sel_ch  = str(info["ch_var"].get()).strip().upper().lstrip("CH").lstrip("0") or "0"
                sel_draw = str(info.get("draw_var", tk.StringVar(value="DEFAULT")).get()).strip()

                if sel_air != air_id_str or sel_ch != ch_str or (sel_draw != "DEFAULT" and sel_draw != str(drawing_val).strip()):
                    continue

                matched_any = True

                # Update Operator Name
                if info.get("op_var"):
                    op_name = self.operator_map.get(str(userID), "Guest")
                    info["op_var"].set(f"Operator: {op_name}")

                # Parse the reading value
                try:
                    val = float(Reading)
                except Exception:
                    try:
                        val = float(drawing_val)
                    except Exception:
                        continue

                self.global_data[i]["x"].append(len(self.global_data[i]["x"]) + 1)
                self.global_data[i]["y"].append(val)
                self.global_data[i]["t"].append(f"{int(hh):02d}:{int(mm):02d}:{int(ss):02d}")
                self.global_data[i]["offset"].append(offset)

            # Always schedule a redraw if page is active (even if no match —
            # so the chart stays current and doesn't appear frozen)
            if getattr(self, "_is_active", False):
                now = time.time()
                if now - getattr(self, "_last_draw_ts", 0) >= getattr(self, "_min_draw_interval", 0.18):
                    self._last_draw_ts = now
                    self.after(1, self._batch_redraw)
                elif not getattr(self, "_redraw_scheduled", False):
                    self._redraw_scheduled = True
                    delay = int((self._min_draw_interval - (now - self._last_draw_ts)) * 1000)
                    self.after(max(delay, 50), self._batch_redraw)

        except Exception as e:
            print("RunChat update error:", e)


    def _batch_redraw(self):
        self._redraw_scheduled = False
        if not getattr(self, "_is_active", False):
            return
        for info in self.chart_info:
            try:
                info["update_visible"]()
            except Exception:
                pass

    def refresh_buffer_data(self):
        """Clear all chart arrays and re-populate from DataManager buffer after deletions."""
        try:
            for i in range(len(self.global_data)):
                self.global_data[i]["x"] = []
                self.global_data[i]["y"] = []
                self.global_data[i]["t"] = []
                self.global_data[i]["offset"] = []
            self.load_existing_buffer()
            if getattr(self, "_is_active", False):
                self._batch_redraw()
            elif hasattr(self, "chart_info"):
                for info in self.chart_info:
                    try: info["update_visible"]()
                    except: pass
        except Exception as e:
            print("RunChat refresh error:", e)

# ==========================================================
# USB Data Assignment Popup
# ==========================================================
class UsbAssignmentPopup(ctk.CTkToplevel):
    def __init__(self, parent, unique_combos, customers_list, items_list, on_confirm, comp_json=None):
        super().__init__(parent)
        self.title("USB Data Assignment")
        center_toplevel_window(self, 750, 450, parent)
        self.attributes('-topmost', True)
        self.grab_set()
        self.configure(fg_color="#f1f5f9")

        self.unique_combos = unique_combos
        self.on_confirm = on_confirm
        
        self.selections = {} # (ag, ch, dwg) -> {"customer": var, "item": var}
        
        # UI Setup
        ctk.CTkLabel(
            self, 
            text="Assign Customer & Item to New USB Data", 
            font=("Segoe UI", 18, "bold"),
            text_color="#0f172a"
        ).pack(pady=(20, 10))
        
        scroll_frame = ctk.CTkScrollableFrame(
            self,
            fg_color="#ffffff",
            corner_radius=12,
            scrollbar_button_color="#cbd5e1",
            scrollbar_button_hover_color="#94a3b8",
            scrollbar_fg_color="transparent"
        )
        scroll_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Header Row
        headers = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        headers.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(headers, text="Drawing Val", width=120, font=("Segoe UI", 11, "bold"), text_color="#475569").pack(side="left", padx=5)
        ctk.CTkLabel(headers, text="AG ID", width=60, font=("Segoe UI", 11, "bold"), text_color="#475569").pack(side="left", padx=5)
        ctk.CTkLabel(headers, text="CH", width=40, font=("Segoe UI", 11, "bold"), text_color="#475569").pack(side="left", padx=5)
        ctk.CTkLabel(headers, text="Customer", width=200, font=("Segoe UI", 11, "bold"), text_color="#475569").pack(side="left", padx=5)
        ctk.CTkLabel(headers, text="Item", width=200, font=("Segoe UI", 11, "bold"), text_color="#475569").pack(side="left", padx=5)

        customer_options = ["None"] + [c.get("name", "") for c in customers_list if c.get("name")]
        item_options = ["None"] + [i.get("name", "") for i in items_list if i.get("name")]

        for combo in self.unique_combos:
            ag_id, ch_no, dwg = combo
            row = ctk.CTkFrame(scroll_frame, fg_color="transparent")
            row.pack(fill="x", pady=4)
            
            ctk.CTkLabel(row, text=str(dwg), width=120, text_color="#1e293b").pack(side="left", padx=5)
            ctk.CTkLabel(row, text=str(ag_id), width=60, text_color="#1e293b").pack(side="left", padx=5)
            ctk.CTkLabel(row, text=str(ch_no), width=40, text_color="#1e293b").pack(side="left", padx=5)
            
            default_cust = "None"
            default_item = "None"
            if comp_json:
                ag_key = str(ag_id).upper()
                if not ag_key.startswith("AG"):
                    ag_key = f"AG{ag_id}"
                ch_key = str(ch_no).upper()
                if not ch_key.startswith("CH"):
                    ch_key = f"CH{ch_no}"
                
                if ag_key in comp_json and ch_key in comp_json[ag_key]:
                    item_name = comp_json[ag_key][ch_key].get("item_name", "")
                    cust_name = comp_json[ag_key][ch_key].get("customer_name", "")
                    if item_name and item_name in item_options:
                        default_item = item_name
                    if cust_name and cust_name in customer_options:
                        default_cust = cust_name

            cust_var = ctk.StringVar(value=default_cust)
            item_var = ctk.StringVar(value=default_item)
            self.selections[combo] = {"customer": cust_var, "item": item_var}
            
            # Use custom ModernSearchComboBox to match Report/Settings page aesthetics
            ModernSearchComboBox(
                row, variable=cust_var, values=customer_options, width=200, height=32
            ).pack(side="left", fill="x", expand=True, padx=5)
            ModernSearchComboBox(
                row, variable=item_var, values=item_options, width=200, height=32
            ).pack(side="left", fill="x", expand=True, padx=5)

        # Buttons
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=(10, 20))
        
        self.confirm_btn = ctk.CTkButton(
            btn_frame, 
            text="Confirm Assignments", 
            width=160, height=38, font=("Segoe UI", 13, "bold"),
            fg_color="#334155", hover_color="#1e293b", 
            command=self.confirm
        )
        self.confirm_btn.pack(side="left", padx=10)
        
        cancel_btn = ctk.CTkButton(
            btn_frame, 
            text="Cancel", 
            width=100, height=38, font=("Segoe UI", 13),
            fg_color="transparent", border_width=1, border_color="#cbd5e1", 
            text_color="#334155", hover_color="#e2e8f0", 
            command=self.destroy
        )
        cancel_btn.pack(side="left", padx=10)

    def confirm(self):
        # Disable button immediately to prevent double-clicks
        self.confirm_btn.configure(state="disabled")
        
        assignments = {}
        for combo, vars_dict in self.selections.items():
            cust = vars_dict["customer"].get()
            item = vars_dict["item"].get()
            assignments[combo] = {
                "customer": "" if cust == "None" else cust,
                "item": "" if item == "None" else item
            }
        
        # Withdraw window immediately so it feels responsive
        self.withdraw()
        
        # Execute the callback which will insert data
        self.on_confirm(assignments)
        
        # Finally destroy
        self.destroy()

# ==========================================================
# Live Data Page (Optimized Version from Reference)
# ==========================================================

class UsbDataPage(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        
        self.comp_json = getattr(self.app, 'comp_json', {})

        # Load ID Maps
        self.employee_map = self._load_json_map("operators.json", "id", "name")
        self.machine_map = self._load_json_map("machines.json", "code", "name")
        self.customers_list = self._load_json_list("customers.json")
        self.items_list = self._load_json_list("items.json")
        
        # Track rows to prevent duplicate saves
        self.loaded_usb_rows = []
        self.saved_usb_indices = set()

        self.build_ui()

    def _load_json_map(self, filename, key_field, val_field):
        table = None
        if "operators" in filename: table = "employee_master"
        elif "machines" in filename: table = "machine_master"
        if table:
            try:
                conn = sqlite3.connect(data_path("employee_master.db"))
                cursor = conn.cursor()
                k = "id" if table == "employee_master" else "code"
                cursor.execute(f"SELECT {k}, name FROM {table}")
                rows = cursor.fetchall()
                conn.close()
                return {str(r[0]): str(r[1]) for r in rows}
            except Exception: pass
        return {}

    def _load_json_list(self, filename):
        table = None
        if "customers" in filename: table = "customers"
        elif "items" in filename: table = "items"
        if table:
            try:
                conn = sqlite3.connect(data_path(f"{table}.db"))
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(f"SELECT * FROM {table}")
                rows = cursor.fetchall()
                conn.close()
                return [dict(r) for r in rows]
            except Exception: pass
        return []

    def build_ui(self):
        # Configure self background to white
        self.configure(fg_color="#ffffff")

        # === Modern Header Strip (Full-width) ===
        header_strip = ctk.CTkFrame(
            self,
            fg_color="#ffffff",
            corner_radius=0,
            border_width=0
        )
        header_strip.pack(fill="x")

        inner_header = ctk.CTkFrame(header_strip, fg_color="transparent")
        inner_header.pack(fill="x", padx=24, pady=(18, 16))

        # Left: Title container
        title_container = ctk.CTkFrame(inner_header, fg_color="transparent")
        title_container.pack(side="left", fill="y", anchor="center")

        ctk.CTkLabel(
            title_container,
            text="USB Data Upload",
            font=("Segoe UI", 24, "bold"),
            text_color="#0f172a",
            anchor="w"
        ).pack(anchor="w", expand=True)

        # Right: Buttons container
        btn_frame = ctk.CTkFrame(inner_header, fg_color="transparent")
        btn_frame.pack(side="right", fill="y", anchor="center")

        # Upload USB Files - primary green
        upload_btn = ctk.CTkButton(
            btn_frame,
            text="📤 Upload USB Files",
            text_color="#059669",
            fg_color="#ffffff",
            hover_color="#d1fae5",
            border_width=1,
            border_color="#34d399",
            height=38,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.upload_usb_file
        )
        upload_btn.pack(side="left", padx=4)

        # Edit Assignments - secondary violet
        edit_btn = ctk.CTkButton(
            btn_frame,
            text="✏️ Edit Assignments",
            text_color="#4f46e5",
            fg_color="#ffffff",
            hover_color="#ede9fe",
            border_width=1,
            border_color="#a78bfa",
            height=38,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.edit_usb_assignments
        )
        edit_btn.pack(side="left", padx=4)

        # Save to DB - primary violet
        self.save_btn = ctk.CTkButton(
            btn_frame,
            text="💾 Save to DB",
            text_color="#7c3aed",
            fg_color="#ffffff",
            hover_color="#f3f0ff",
            border_width=1,
            border_color="#a78bfa",
            height=38,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.save_usb_data_to_db,
            state="disabled"
        )
        self.save_btn.pack(side="left", padx=4)

        # Refresh - orange
        refresh_btn = ctk.CTkButton(
            btn_frame,
            text="🔄 Refresh",
            text_color="#d97706",
            fg_color="#ffffff",
            hover_color="#fef3c7",
            border_width=1,
            border_color="#fbbf24",
            height=38,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.refresh_usb_data
        )
        refresh_btn.pack(side="left", padx=4)

        # Clear Data - secondary red
        clear_btn = ctk.CTkButton(
            btn_frame,
            text="🗑️ Clear Data",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=38,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.clear_usb_data
        )
        clear_btn.pack(side="left", padx=4)

        # === Modern Table Shadow Frame ===
        self.table_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        self.table_shadow.pack(fill="both", expand=True, padx=0, pady=0)

        # Inner table container (flat panel)
        self.table_frame = ctk.CTkFrame(
            self.table_shadow,
            fg_color="#f8fafc",
            corner_radius=0,
            border_width=0
        )
        self.table_frame.pack(fill="both", expand=True, padx=0, pady=0)

        # Custom headers removed to allow native tksheet horizontal scrolling

        # === Column Configuration (Identical to LiveDataPage) ===
        cols = [
            "S.No",
            "Date",
            "Time",
            "Reading",
            "Offset",
            "Status",
            "AG ID",
            "Channel",
            "Drawing",
            "User ID",
            "Comp ID",  
            "Item",
            "Machine ID",
            "Customer",
            "UTL",
            "LTL"
        ]

        self.create_table(cols)

    def create_table(self, cols):
        """Create empty table identical to Live Data."""
        pass

        try:
            self.sheet = tksheet.Sheet(
                self.table_frame,
                headers=cols,
                data=[],
                show_header=True, # USE DEFAULT HEADERS
                show_x_scrollbar=True,
                show_y_scrollbar=False,   # Custom CTkScrollbar used instead
                show_row_index=False,
                show_top_left=False
            )
            self.sheet.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
            self.table_frame.grid_rowconfigure(0, weight=1)
            self.table_frame.grid_columnconfigure(0, weight=1)
            self.table_frame.grid_columnconfigure(1, weight=0)

            # ─ Floating Auto-Hide CTkScrollbar ─
            self.usb_y_scrollbar = ctk.CTkScrollbar(
                self.sheet, orientation="vertical",
                button_color="#94a3b8", button_hover_color="#64748b",
                fg_color="transparent", width=8
            )
            
            def _check_hide(e=None):
                try:
                    x, y = self.table_frame.winfo_pointerxy()
                    widget_under = self.table_frame.winfo_containing(x, y)
                    if widget_under and str(widget_under).startswith(str(self.table_frame)):
                        return
                    self.usb_y_scrollbar.place_forget()
                except Exception:
                    pass

            def _on_leave(e):
                self.table_frame.after(100, _check_hide)

            def _on_enter(e):
                self.usb_y_scrollbar.place(relx=1.0, rely=0.0, relheight=1.0, anchor="ne", x=-4, y=0)

            self.table_frame.bind("<Enter>", _on_enter)
            self.table_frame.bind("<Leave>", _on_leave)

            try:
                self.sheet.MT.bind("<Enter>", _on_enter)
                self.sheet.MT.bind("<Leave>", _on_leave)
                self.usb_y_scrollbar.bind("<Enter>", _on_enter)
                self.usb_y_scrollbar.bind("<Leave>", _on_leave)
                
                self.usb_y_scrollbar.configure(command=self.sheet.MT.yview)
                self.sheet.MT.configure(yscrollcommand=self.usb_y_scrollbar.set)
            except Exception:
                pass

            # Basic configuration
            self.sheet.enable_bindings(("single_select", "row_select", "arrowkeys", "column_width_resize", "copy", "select_all", "right_click_popup_menu"))
            try:
                self.sheet.extra_bindings("select_all", self._on_ctrl_a_select_rows)
                self.sheet.bind("<Control-a>", self._on_ctrl_a_select_rows)
                self.sheet.bind("<Control-A>", self._on_ctrl_a_select_rows)
            except: pass
            self.sheet.extra_bindings("cell_select", self._on_cell_select)
            self.sheet.disable_bindings("edit_cell", "rc_insert_column", "rc_delete_column",
                                         "rc_insert_row", "rc_delete_row")
            try:
                self.sheet.set_options(
                    table_bg="#f8fafc",
                    frame_bg="#f8fafc",
                    grid_color="#cbd5e1",
                    show_vertical_grid=True,
                    show_horizontal_grid=True,
                    show_row_index=False,
                    empty_horizontal=False,
                    empty_vertical=False,
                    select_bg="#dbeafe",
                    select_fg="#1e3a8a",
                    selected_rows_bg="#dbeafe",
                    selected_rows_fg="#1e3a8a",
                    selected_cells_border_color="#dbeafe",
                    selected_rows_border_color="#dbeafe",
                    table_selected_box_cells_fg="#dbeafe",
                    table_selected_box_rows_fg="#dbeafe",
                    table_selected_cells_border_fg="#dbeafe",
                    table_selected_rows_border_fg="#dbeafe"
                )
                self.sheet.hide_row_index()
            except Exception:
                pass

            # Center align all columns
            try:
                self.sheet.align_columns(columns=list(range(len(cols))), align="center", align_header=False)
            except Exception as e:
                print("Error setting column alignment:", e)

            # Apply initial column widths after widget is fully drawn
            self.sheet.after(100, self._apply_column_widths)

            # Bind resize to the table frame (like LiveDataPage) for reliable width detection
            self.table_frame.bind("<Configure>", self._on_table_resize)
            
            # Bind scrollbar syncing after sheet is initialized
            try:
                orig_xscroll = self.sheet.MT.cget("xscrollcommand")
                def sync_scroll(first, last):
                    if orig_xscroll:
                        try:
                            # Safely evaluate as a Tcl script to split command name and arguments correctly
                            self.sheet.tk.eval(f"{orig_xscroll} {first} {last}")
                        except Exception:
                            pass
                    try:
                        self.header_canvas.xview_moveto(first)
                    except Exception:
                        pass
                self.sheet.MT.configure(xscrollcommand=sync_scroll)
            except Exception as e:
                print("Failed to sync scrollbar:", e)
            
            try:
                self.sheet.redraw()
            except Exception:
                pass

        except Exception as e:
            print("=== USB create_table failed ===")
            import traceback
            traceback.print_exc()
            err_lbl = ctk.CTkLabel(self.table_frame, text=f"Error loading table: {e}", text_color="red")
            err_lbl.grid(row=3, column=0, pady=20)

    def _redraw_highlights(self):
        try:
            if not getattr(self, "sheet", None): return
            self.sheet.dehighlight_all()
            
            selected_rows_tuple = self.sheet.get_selected_rows(get_cells=False)
            selected_rows = set(selected_rows_tuple) if selected_rows_tuple else set()
            
            pass_rows = []; fail_rows = []; rework_rows = []; other_rows = []; sel_rows = []
            
            for i, row_data in enumerate(self.loaded_usb_rows):
                if i in selected_rows:
                    sel_rows.append(i)
                    continue
                status_val = str(row_data[1]).upper().strip()
                if "PASS" in status_val or "ACCEPT" in status_val: pass_rows.append(i)
                elif "FAIL" in status_val or "REJECT" in status_val: fail_rows.append(i)
                elif "REWORK" in status_val: rework_rows.append(i)
                else: other_rows.append(i)

            if pass_rows: self.sheet.highlight_rows(rows=pass_rows, bg="#d1fae5", fg="#047857", redraw=False)
            if fail_rows: self.sheet.highlight_rows(rows=fail_rows, bg="#fee2e2", fg="#b91c1c", redraw=False)
            if rework_rows: self.sheet.highlight_rows(rows=rework_rows, bg="#ffedd5", fg="#c2410c", redraw=False)
            if other_rows: self.sheet.highlight_rows(rows=other_rows, bg="#fef3c7", fg="#b45309", redraw=False)
            if sel_rows: self.sheet.highlight_rows(rows=sel_rows, bg="#dbeafe", fg="#1e3a8a", redraw=False)

            self.sheet.redraw()
        except Exception: pass

    def _on_cell_select(self, event):
        try:
            sel = event.get("selected") if isinstance(event, dict) else getattr(event, "selected", None)
            if sel and getattr(sel, "row", None) is not None:
                r = sel.row
                if getattr(sel, "type_", "") != "rows":
                    self.sheet.deselect("all")
                    self.sheet.create_selection_box(r, 0, r + 1, self.sheet.get_total_columns(), "rows")
            self.after(50, self._redraw_highlights)
        except:
            pass

    def _on_ctrl_a_select_rows(self, event=None):
        try:
            if hasattr(self, "sheet") and self.sheet:
                total_rows = self.sheet.get_total_rows()
                if total_rows > 0:
                    self.sheet.deselect("all")
                    self.sheet.create_selection_box(0, 0, total_rows, self.sheet.get_total_columns(), "rows")
                    self.after(50, self._redraw_highlights)
        except Exception:
            pass
        return "break"

    # ── Minimum pixel widths per column (S.No, Date, Time, Reading, Offset, Status,
    #    AirGauge ID, Channel, Drawing, User ID, Component ID, Item,
    #    Machine ID, Customer, UTL, LTL)
    _COL_MIN_WIDTHS = [60, 90, 80, 90, 65, 105, 90, 70, 90, 105, 110, 110, 105, 110, 80, 80]
    # Proportional weights that control how remaining space is shared
    _COL_WEIGHTS    = [5,  9,  8,  9,  6,  10,  9,  7,  9,  10,  11,  11,  10,  11,  8,  8]

    def _apply_column_widths(self):
        """Calculate and apply column widths so columns fill 100% of the table — zero trailing whitespace."""
        if not hasattr(self, "sheet") or not self.sheet:
            return
        try:
            # Get the actual rendered width of the sheet canvas area
            w = self.sheet.winfo_width()
            if w < 200:
                w = self.table_frame.winfo_width()
            if w < 200:
                return

            scrollbar_pad = 0  # CTkScrollbar is outside the sheet widget (grid col 1)
            usable = w - scrollbar_pad

            n = len(self._COL_MIN_WIDTHS)
            total_min = sum(self._COL_MIN_WIDTHS)
            total_weight = sum(self._COL_WEIGHTS)

            if w < 1000: fs = 6
            elif w < 1200: fs = 7
            elif w < 1350: fs = 8
            elif w < 1550: fs = 9
            else: fs = 10
            
            try: self.sheet.set_options(font=("Segoe UI", fs, "normal"), header_font=("Segoe UI", fs, "bold"))
            except: pass

            target_w = max(400, usable)
            total_wt = sum(self._COL_WEIGHTS)
            assigned_w = 0
            widths = []
            
            for i, wt in enumerate(self._COL_WEIGHTS[:-1]):
                col_w = max(60, int(target_w * wt / total_wt))
                assigned_w += col_w
                widths.append(col_w)
                
            widths.append(max(60, target_w - assigned_w))

            try:
                self.sheet.set_column_widths(widths)
                self.sheet.column_width(column="all", width="text", only_set_if_too_small=True)
                # Stretch last column to fill any remaining gap
                try:
                    cur_widths = self.sheet.get_column_widths()
                    total_col_w = sum(cur_widths)
                    if total_col_w < target_w and len(cur_widths) > 0:
                        last_w = cur_widths[-1] + (target_w - total_col_w)
                        self.sheet.column_width(column=len(cur_widths)-1, width=int(last_w))
                except Exception:
                    pass
                self.sheet.refresh()
            except Exception:
                pass
        except Exception:
            pass

    def _on_table_resize(self, event):
        """Dynamically resize columns to fill the exact screen width without empty whitespace."""
        if not hasattr(self, "sheet") or not self.sheet:
            return
        # Debounce: cancel any pending resize call
        if hasattr(self, "_resize_after_id") and self._resize_after_id:
            try:
                self.sheet.after_cancel(self._resize_after_id)
            except Exception:
                pass
        self._resize_after_id = self.sheet.after(80, self._apply_column_widths)

    def edit_usb_assignments(self):
        """Re-open popup for currently loaded rows to amend Customer/Item."""
        if not hasattr(self, "loaded_usb_rows") or not self.loaded_usb_rows:
            messagebox.showinfo("Edit", "No USB data is currently loaded to edit.")
            return

        unique_combos = set()
        for row_data in self.loaded_usb_rows:
            values = row_data[0]
            ag_id = values[5]
            ch_no = values[6]
            dwg = values[7]
            unique_combos.add((ag_id, ch_no, dwg))

        unique_combinations = list(unique_combos)
        comp_json = getattr(self.app, 'comp_json', {})
        UsbAssignmentPopup(
            self.winfo_toplevel(), 
            unique_combinations, 
            self.customers_list, 
            self.items_list, 
            self._apply_edited_assignments,
            comp_json
        )

    def _apply_edited_assignments(self, assignments):
        """Apply the edited mapping to existing rows in memory and UI."""
        updated_count = 0
        for i, row_data in enumerate(self.loaded_usb_rows):
            values, status = row_data
            ag_id = values[5]
            ch_no = values[6]
            dwg = values[7]
            combo = (ag_id, ch_no, dwg)
            
            if combo in assignments:
                new_cust = assignments[combo]["customer"]
                new_item = assignments[combo]["item"]

                if values[10] != new_item or values[12] != new_cust:
                    self.loaded_usb_rows[i][0][10] = new_item
                    self.loaded_usb_rows[i][0][12] = new_cust
                    if getattr(self, "sheet", None):
                        self.sheet.set_cell_data(i, 10, new_item, redraw=False)
                        self.sheet.set_cell_data(i, 12, new_cust, redraw=False)
                    updated_count += 1
                        
        if getattr(self, "sheet", None):
            self.sheet.redraw()

        if updated_count > 0:
            messagebox.showinfo("Edit Complete", f"Successfully updated {updated_count} rows with new assignments.")

    def save_usb_data_to_db(self):
        """Permanently save un-saved loaded rows to production_data.db measurements table."""
        if not hasattr(self, "loaded_usb_rows") or not self.loaded_usb_rows:
            messagebox.showinfo("Save", "No USB data loaded to save.")
            return
            
        unsaved_indices = [i for i in range(len(self.loaded_usb_rows)) if i not in self.saved_usb_indices]
        if not unsaved_indices:
            messagebox.showinfo("Save", "All currently loaded data has already been saved.")
            return

        if not messagebox.askyesno("Confirm Save", f"Are you sure you want to permanently save {len(unsaved_indices)} new rows to the database?"):
            return

        try:
            import sqlite3
            conn = sqlite3.connect(data_path("production_data.db"))
            cursor = conn.cursor()
            
            # Create table if it doesn't exist
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS measurements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT,
                    date TEXT,
                    time TEXT,
                    reading TEXT,
                    offset TEXT,
                    status TEXT,
                    airgauge_id TEXT,
                    channel TEXT,
                    drawing TEXT,
                    user_id TEXT,
                    component_id TEXT,
                    item TEXT,
                    machine_id TEXT,
                    customer TEXT,
                    utl TEXT,
                    ltl TEXT,
                    upload_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Add columns if they do not exist
            try:
                cursor.execute("SELECT utl, ltl FROM measurements LIMIT 1")
            except sqlite3.OperationalError:
                try:
                    cursor.execute("ALTER TABLE measurements ADD COLUMN utl TEXT")
                    cursor.execute("ALTER TABLE measurements ADD COLUMN ltl TEXT")
                except Exception:
                    pass
            
            insert_stmt = '''
                INSERT INTO measurements (
                    source, date, time, reading, offset, status, airgauge_id, channel, 
                    drawing, user_id, component_id, item, machine_id, customer, utl, ltl
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            '''
            
            # Extract just the values array from (values, status) tuples for UN-SAVED rows
            data_to_insert = [
                ["USB"] + self.loaded_usb_rows[idx][0] for idx in unsaved_indices
            ]
            
            cursor.executemany(insert_stmt, data_to_insert)
            conn.commit()
            conn.close()
            
            self.saved_usb_indices.update(unsaved_indices)
            self.save_btn.configure(state="disabled")
            
            # Trigger report page refresh to show new data
            if hasattr(self.app, "report_page") and self.app.report_page.winfo_exists():
                try:
                    self.app.report_page.refresh_table_data()
                except Exception:
                    pass
            
            messagebox.showinfo("Save Success", f"Successfully saved {len(data_to_insert)} new records to the database!")
            
        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to save USB data: {e}")

    def clear_usb_data(self):
        """Clear all loaded USB data from memory and UI."""
        if messagebox.askyesno("Confirm Clear", "Are you sure you want to clear all loaded USB data?"):
            self.loaded_usb_rows = []
            self.saved_usb_indices = set()
            if getattr(self, "save_btn", None):
                self.save_btn.configure(state="disabled")
            if getattr(self, "sheet", None):
                self.sheet.set_sheet_data([])
                messagebox.showinfo("Clear Data", "All USB Data cleared successfully.")

    def refresh_usb_data(self):
        """Re-read Master settings and update Item/Customer for all loaded rows."""
        self.comp_json = getattr(self.app, 'comp_json', {}) # Refresh from memory (which is refreshed elsewhere)
        
        # If no data is loaded, do nothing
        if not hasattr(self, "loaded_usb_rows") or not self.loaded_usb_rows:
            messagebox.showinfo("Refresh", "No USB data is currently loaded to refresh.")
            return

        updated_count = 0
        for i, row_data in enumerate(self.loaded_usb_rows):
            values, status = row_data
            airgauge_id = values[5]
            channel_no = values[6]
            
            # Recalculate based on current comp_json
            new_item_name = ""
            new_customer = ""
            try:
                ag_key = str(airgauge_id).upper()
                if not ag_key.startswith("AG"):
                    ag_key = f"AG{airgauge_id}"
                    
                ch_key = str(channel_no).upper()
                if not ch_key.startswith("CH"):
                    ch_key = f"CH{channel_no}"
                    
                if ag_key in self.comp_json and ch_key in self.comp_json[ag_key]:
                    new_item_name = self.comp_json[ag_key][ch_key].get("item_name", "")
                    new_customer = self.comp_json[ag_key][ch_key].get("customer_name", "")
            except Exception:
                pass

            # Update if changed (Note: UTL/LTL are preserved from original USB string)
            if values[10] != new_item_name or values[12] != new_customer:
                self.loaded_usb_rows[i][0][10] = new_item_name # Item
                self.loaded_usb_rows[i][0][12] = new_customer  # Customer
                
                # Update UI immediately
                if getattr(self, "sheet", None):
                    self.sheet.set_cell_data(i, 10, new_item_name, redraw=False)
                    self.sheet.set_cell_data(i, 12, new_customer, redraw=False)
                updated_count += 1
                
        if getattr(self, "sheet", None):
            self.sheet.redraw()

        messagebox.showinfo("Refresh Complete", f"Refreshed USB Data. {updated_count} rows were updated with new Master settings.")


    def upload_usb_file(self):
        """Parse raw USB files, aggregate unique combos, and trigger assignment popup."""
        filenames = filedialog.askopenfilenames(
            title="Select USB Data File(s)",
            filetypes=(("Text Files", "*.txt"), ("CSV Files", "*.csv"), ("All Files", "*.*"))
        )
        
        if not filenames:
            return

        # If all currently loaded rows are already saved, auto-clear to start fresh
        if hasattr(self, "loaded_usb_rows") and self.loaded_usb_rows:
            unsaved_indices = [i for i in range(len(self.loaded_usb_rows)) if i not in self.saved_usb_indices]
            if not unsaved_indices:
                self.loaded_usb_rows = []
                self.saved_usb_indices = set()
                if getattr(self, "sheet", None):
                    self.sheet.set_sheet_data([])

        if not hasattr(self, "loaded_usb_rows"):
            self.loaded_usb_rows = []

        temp_parsed_rows = []
        unique_combos = set()
        error_files = []

        for filename in filenames:
            try:
                basename = os.path.basename(filename).split('.')[0]
                if len(basename) < 8:
                    error_files.append((basename, "Filename too short to parse properties."))
                    continue

                # Example: 210618B2 (DD=21, MM=06, YY=18, B=MachineID, 2=ProgramNo)
                date_str = f"{basename[0:2]}/{basename[2:4]}/20{basename[4:6]}"
                
                ag_char = basename[6].upper()
                airgauge_id = str(ord(ag_char) - 65) if ag_char.isalpha() else str(ag_char)
                channel_no = int(basename[7])

                with open(filename, 'r', encoding='utf-8', errors='replace') as f:
                    for line in f:
                        line = line.strip()
                        if not (line.startswith("*") and line.endswith("#") and len(line) >= 54):
                            continue
                        
                        # Time
                        hours = line[1:3]
                        minutes = line[3:5]
                        seconds = line[5:7]
                        time_str = f"{hours}:{minutes}:{seconds}"

                        offset_value = "0"
                        
                        # DWG DIA
                        draw_raw = line[22:29]
                        if not draw_raw.isdigit():
                            draw_raw = "".join(c for c in draw_raw if c.isdigit()).ljust(7, "0")
                        drawing_val = f"{draw_raw[:3]}.{draw_raw[3:]}" if len(draw_raw) >= 6 else draw_raw
                        
                        # Calc Value (Reading)
                        calc_raw = line[31:38]
                        if not calc_raw.isdigit():
                            calc_raw = "".join(c for c in calc_raw if c.isdigit()).ljust(7, "0")
                        Reading = f"{calc_raw[:3]}.{calc_raw[3:]}" if len(calc_raw) >= 6 else calc_raw

                        # Status
                        status_raw = line[38].upper() if len(line) > 38 else "U"
                        if status_raw == "A":
                            status = "ACCEPTED"
                        elif status_raw == "B":
                            status = "REJECTED"
                        elif status_raw == "C":
                            status = "REWORK"
                        else:
                            status = "UNKNOWN"
                        
                        clean_line = line.strip()
                        if clean_line.endswith("000#"):
                            compID = clean_line[39:-10].strip()
                            raw_userID = clean_line[-10:-7]
                            raw_cncID = clean_line[-7:-4]
                        elif clean_line.endswith("0000#"):
                            compID = clean_line[39:-10].strip()
                            raw_userID = clean_line[-10:-7]
                            raw_cncID = clean_line[-7:-5]
                        else:
                            compID = clean_line[39:49].strip() if len(clean_line) >= 49 else ""
                            raw_userID = clean_line[49:52].strip() if len(clean_line) >= 52 else ""
                            raw_cncID = clean_line[52:55].strip() if len(clean_line) >= 55 else ""
                        
                        # Force Machine ID / CNC ID to be max 2 digits
                        raw_cncID = raw_cncID[:2] if raw_cncID else ""
                        
                        # User ID Resolution
                        userID = raw_userID

                        # Machine ID Resolution
                        cncID = raw_cncID

                        # Note: Item and Customer will be assigned via Popup
                        item_name = ""
                        customer_name = ""
                        
                        # High Tolerance (8:15)
                        utl_raw = line[8:15]
                        if not utl_raw.isdigit():
                            utl_raw = "".join(c for c in utl_raw if c.isdigit()).ljust(7, "0")
                        utl = f"{utl_raw[:3]}.{utl_raw[3:]}" if len(utl_raw) >= 6 else utl_raw

                        # Low Tolerance (15:22)
                        ltl_raw = line[15:22]
                        if not ltl_raw.isdigit():
                            ltl_raw = "".join(c for c in ltl_raw if c.isdigit()).ljust(7, "0")
                        ltl = f"{ltl_raw[:3]}.{ltl_raw[3:]}" if len(ltl_raw) >= 6 else ltl_raw
                        
                        values = [
                            date_str,      # cols[0]: Date
                            time_str,      # cols[1]: Time
                            Reading,       # cols[2]: Reading
                            offset_value,  # cols[3]: Offset
                            status,        # cols[4]: Status
                            airgauge_id,   # cols[5]: AirGauge ID
                            channel_no,    # cols[6]: Channel
                            drawing_val,   # cols[7]: Drawing
                            userID,        # cols[8]: User ID
                            compID,        # cols[9]: Component ID
                            item_name,     # cols[10]: Item (Pending)
                            cncID,         # cols[11]: Machine ID
                            customer_name, # cols[12]: Customer (Pending)
                            utl,           # cols[13]: UTL
                            ltl            # cols[14]: LTL
                        ]
                        
                        temp_parsed_rows.append((values, status))
                        unique_combos.add((airgauge_id, channel_no, drawing_val))

            except Exception as e:
                error_files.append((os.path.basename(filename), str(e)))

        if not temp_parsed_rows:
            if error_files:
                msg = "Errors encountered:\n" + "\n".join(f"- {f}: {e}" for f, e in error_files)
                messagebox.showerror("Upload Error", msg)
            else:
                messagebox.showinfo("USB Upload", "No valid data lines found in the selected files.")
            return

        # Show Assignment Popup
        unique_combinations = list(unique_combos)
        comp_json = getattr(self.app, 'comp_json', {})
        UsbAssignmentPopup(
            self.winfo_toplevel(), 
            unique_combinations, 
            self.customers_list, 
            self.items_list, 
            lambda assignments: self._finish_usb_upload(temp_parsed_rows, assignments, len(filenames), error_files),
            comp_json
        )

    def _finish_usb_upload(self, temp_parsed_rows, assignments, total_files, error_files):
        """Callback from UsbAssignmentPopup to apply assignments and insert into table."""
        start_row = 0
        if getattr(self, "sheet", None):
            start_row = self.sheet.get_total_rows()

        total_new_rows = 0

        # Apply assignments
        for row_data in temp_parsed_rows:
            values, status = row_data
            ag_id = values[5]
            ch_no = values[6]
            dwg = values[7]
            
            combo = (ag_id, ch_no, dwg)
            if combo in assignments:
                values[10] = assignments[combo]["item"]     # Item
                values[12] = assignments[combo]["customer"] # Customer
            
            self.loaded_usb_rows.append((values, status))
            total_new_rows += 1

            # Insert into Table
            if getattr(self, "sheet", None):
                display_values = [start_row + total_new_rows] + values
                try:
                    self.sheet.insert_row(data=display_values, index="end")
                except TypeError:
                    self.sheet.insert_row(display_values)
                
                row_idx = self.sheet.get_total_rows() - 1
                stat_check = str(status).upper()
                if "ACCEPT" in stat_check or "PASS" in stat_check:
                    self.sheet.highlight_rows([row_idx], bg="#d1fae5", fg="#047857", redraw=False)
                elif "REJECT" in stat_check or "FAIL" in stat_check:
                    self.sheet.highlight_rows([row_idx], bg="#fee2e2", fg="#b91c1c", redraw=False)
                elif "REWORK" in stat_check:
                    self.sheet.highlight_rows([row_idx], bg="#ffedd5", fg="#c2410c", redraw=False)
                else:
                    self.sheet.highlight_rows([row_idx], bg="#fef3c7", fg="#b45309", redraw=False)

        # Scroll to the first newly added row
        if getattr(self, "sheet", None) and start_row < self.sheet.get_total_rows():
            self.sheet.see(start_row, 0)
            
        # Enable save button if we added new rows
        if total_new_rows > 0:
            self.save_btn.configure(state="normal")

        # Build summary statement
        summary = f"Successfully appended {total_new_rows} entries from {total_files - len(error_files)} file(s)!"
        if error_files:
            summary += f"\n\nErrors encountered in {len(error_files)} file(s):"
            for ef, msg in error_files:
                summary += f"\n- {ef}: {msg}"
                
        # Re-apply column widths to ensure perfect alignment after inserting rows
        self.after(50, self._apply_column_widths)
                
        messagebox.showinfo("USB Upload Summary", summary)


class LiveDataPage(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        
        # --- Performance: Batching ---
        self._data_buffer = []
        self._batch_interval_ms = 300  # flush every 300ms (was 200ms)
        
        self.serial_no = 0
        self.rows = []

        # Load component setup JSON once (cache)
        self.comp_json = self.load_component_json()

        self.build_ui()
        self.load_existing_data()
        self.app.data_manager.subscribe(self)
        
        # Start UI flush loop
        self.after(self._batch_interval_ms, self._ui_update_loop)

        # Background DB writer: keeps SQLite completely off the main/UI thread
        self._db_write_queue = queue.Queue(maxsize=20000)
        self._db_writer_thread = threading.Thread(target=self._db_writer_loop, daemon=True)
        self._db_writer_thread.start()

    def _ui_update_loop(self):
        """Periodically flush buffer to UI — max 5 rows per tick to stay responsive."""
        try:
            if getattr(self.app, '_closing', False) or not self.winfo_exists():
                return
        except Exception:
            return
        if self._data_buffer:
            # Process at most 5 rows per tick; remaining stay buffered for next tick
            chunk = self._data_buffer[:5]
            del self._data_buffer[:5]
            for parsed in chunk:
                self._process_row_visuals(parsed)
        self.update_status_badge()
        self.after(self._batch_interval_ms, self._ui_update_loop)

    def _make_header_icon(self, kind, size=24, color="#009A55"):
        """Create simple green line icons for the Live Data header."""
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        w = size
        c = color
        lw = max(2, size // 12)

        if kind == "date":
            draw.rectangle((4, 6, w - 4, w - 4), outline=c, width=lw)
            draw.line((4, 11, w - 4, 11), fill=c, width=lw)
            draw.line((8, 3, 8, 8), fill=c, width=lw)
            draw.line((w - 8, 3, w - 8, 8), fill=c, width=lw)
        elif kind == "time":
            draw.ellipse((4, 4, w - 4, w - 4), outline=c, width=lw)
            draw.line((w // 2, w // 2, w // 2, 8), fill=c, width=lw)
            draw.line((w // 2, w // 2, w - 8, w // 2 + 4), fill=c, width=lw)
        elif kind == "reading":
            draw.arc((4, 5, w - 4, w + 10), 200, 340, fill=c, width=lw)
            draw.line((w // 2, w // 2 + 5, w - 7, 8), fill=c, width=lw)
            for x, y in ((8, 15), (11, 10), (17, 8), (20, 14)):
                draw.ellipse((x - 1, y - 1, x + 1, y + 1), fill=c)
        elif kind == "offset":
            draw.ellipse((5, 5, w - 5, w - 5), outline=c, width=lw)
            draw.ellipse((w // 2 - 3, w // 2 - 3, w // 2 + 3, w // 2 + 3), fill=c)
            draw.line((w // 2, 1, w // 2, 7), fill=c, width=lw)
            draw.line((w // 2, w - 7, w // 2, w - 1), fill=c, width=lw)
            draw.line((1, w // 2, 7, w // 2), fill=c, width=lw)
            draw.line((w - 7, w // 2, w - 1, w // 2), fill=c, width=lw)
        elif kind == "status":
            draw.ellipse((5, 5, w - 5, w - 5), outline=c, width=lw)
            draw.line((w // 2, 11, w // 2, w - 8), fill=c, width=lw)
            draw.ellipse((w // 2 - 1, 7, w // 2 + 1, 9), fill=c)
        elif kind == "tag":
            draw.line((5, 5, 14, 5, w - 4, 15, 15, w - 4, 5, 14, 5, 5), fill=c, width=lw)
            draw.ellipse((8, 8, 11, 11), fill=c)
        elif kind == "channel":
            for i, h in enumerate((7, 11, 15, 20)):
                x = 5 + i * 5
                draw.line((x, w - 4, x, w - h), fill=c, width=lw)
        elif kind == "drawing":
            draw.rectangle((6, 4, w - 6, w - 4), outline=c, width=lw)
            draw.line((w - 10, 4, w - 6, 8, w - 10, 8), fill=c, width=lw)
        elif kind == "user":
            draw.ellipse((w // 2 - 4, 4, w // 2 + 4, 12), outline=c, width=lw)
            draw.arc((5, 11, w - 5, w + 6), 205, 335, fill=c, width=lw)
        elif kind == "cube":
            draw.line((w // 2, 4, w - 5, 9, w - 5, w - 7, w // 2, w - 3, 5, w - 7, 5, 9, w // 2, 4), fill=c, width=lw)
            draw.line((5, 9, w // 2, 14, w - 5, 9), fill=c, width=lw)
            draw.line((w // 2, 14, w // 2, w - 3), fill=c, width=lw)
        elif kind == "live_dot":
            draw.ellipse((4, 4, w - 4, w - 4), fill=c)
        else:
            draw.ellipse((5, 5, w - 5, w - 5), outline=c, width=lw)

        return ctk.CTkImage(img, size=(size, size))
    

    def build_ui(self):
        # Page background: white instead of light blue/purple
        self.configure(fg_color="#ffffff")

        # Full-width white header bar
        header_strip = ctk.CTkFrame(
            self,
            fg_color="#ffffff",
            corner_radius=0,
            border_width=0
        )
        header_strip.pack(fill="x")

        inner = ctk.CTkFrame(header_strip, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=(18, 16))

        # ── Left: Title block ─────────────────────────────────────────────
        title_container = ctk.CTkFrame(inner, fg_color="transparent")
        title_container.pack(side="left", fill="y", anchor="center")

        ctk.CTkLabel(
            title_container,
            text="Live Data Monitoring",
            font=("Segoe UI", 24, "bold"),
            text_color="#0f172a",
            anchor="w"
        ).pack(anchor="w", expand=True)

        # ── Right: Status badge ──────────────────
        btn_container = ctk.CTkFrame(inner, fg_color="transparent")
        btn_container.pack(side="right", fill="y", anchor="center")

        self.status_badge = ctk.CTkFrame(
            btn_container,
            fg_color="#FFEBEE",
            corner_radius=18
        )
        self.status_badge.pack(side="right", padx=10)

        self.live_dot_img = self._make_header_icon("live_dot", size=18, color="#00A95C")
        self.offline_dot_img = self._make_header_icon("live_dot", size=18, color="#D32F2F")

        self.badge_dot_label = ctk.CTkLabel(self.status_badge, image=self.offline_dot_img, text="", fg_color="transparent")
        self.badge_dot_label.pack(side="left", padx=(14, 6), pady=8)

        self.badge_text_label = ctk.CTkLabel(self.status_badge, text="OFFLINE", font=("Segoe UI", 12, "bold"), text_color="#C62828")
        self.badge_text_label.pack(side="left", padx=(0, 14), pady=8)

        self.delete_all_btn = ctk.CTkButton(
            btn_container,
            text="🗑️ Delete Selected",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=32,
            corner_radius=12,
            font=("Segoe UI", 12, "bold"),
            command=self.delete_selected_data
        )
        self.delete_all_btn.pack(side="right", padx=(0, 10))

        # Outer shadow wrapper
        self.table_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0,
            height=600
        )
        self.table_shadow.pack(fill="both", expand=True, padx=0, pady=(6, 0))

        # Flat panel card
        self.table_frame = ctk.CTkFrame(
            self.table_shadow,
            fg_color="#f8fafc",     # light grey bg
            corner_radius=0,
            border_width=0
        )
        self.table_frame.pack(fill="both", expand=True, padx=0, pady=0)

        # === Column Configuration ===
        cols = [
            "S.No",
            "Date",
            "  Time & Shift  ",
            "Reading",
            "Offset",
            "Status",
            "AirGauge ID",
            "Channel",
            "Drawing",
            "User ID",
            "Component ID",
            "Item",
            "CNC ID",
            "Customer"
        ]

        self.create_table(cols)
        
    def update_status_badge(self):
        try:
            if not self.winfo_exists() or not hasattr(self, "status_badge") or not self.status_badge.winfo_exists():
                return
            is_connected = False
            if hasattr(self, "app") and self.app:
                if hasattr(self.app, "serial_conn") and self.app.serial_conn and self.app.serial_conn.is_open:
                    is_connected = True
            
            current_text = self.badge_text_label.cget("text")
            if is_connected:
                if current_text != "LIVE":
                    self.status_badge.configure(fg_color="#E8F5E9")
                    self.badge_dot_label.configure(image=self.live_dot_img)
                    self.badge_text_label.configure(text="LIVE", text_color="#007B43")
            else:
                if current_text != "OFFLINE":
                    self.status_badge.configure(fg_color="#FFEBEE")
                    self.badge_dot_label.configure(image=self.offline_dot_img)
                    self.badge_text_label.configure(text="OFFLINE", text_color="#C62828")
        except Exception:
            pass

    def load_component_json(self):
        """Load component setup from SQLite (3-level: ag->ch->dv->props)."""
        try:
            conn = sqlite3.connect(data_path("component_setup.db"))
            cursor = conn.cursor()
            comp_map = {}
            try:
                cursor.execute("SELECT airgauge_id, channel, drawing_value, properties FROM component_setup")
                rows = cursor.fetchall()
                for ag_id, ch, dv, props_str in rows:
                    if ag_id not in comp_map: comp_map[ag_id] = {}
                    if ch not in comp_map[ag_id]: comp_map[ag_id][ch] = {}
                    try: comp_map[ag_id][ch][dv] = json.loads(props_str)
                    except: comp_map[ag_id][ch][dv] = {}
            except sqlite3.OperationalError:
                cursor.execute("SELECT airgauge_id, channel, properties FROM component_setup")
                rows = cursor.fetchall()
                for ag_id, ch, props_str in rows:
                    if ag_id not in comp_map: comp_map[ag_id] = {}
                    if ch not in comp_map[ag_id]: comp_map[ag_id][ch] = {}
                    try:
                        p = json.loads(props_str)
                        dv = p.get("drawing_value", "DEFAULT")
                        comp_map[ag_id][ch][dv] = p
                    except: pass
            conn.close()
            return comp_map
        except Exception:
            return {}

    def _get_comp_data(self, airgauge_id, ch, drawing_val=None, comp_json_dict=None):
        """Robust helper to find component properties from 3-level JSON (ag->ch->dv->props).
        If drawing_val is provided, returns the exact match. Otherwise returns the first available."""
        if comp_json_dict is None:
            comp_json_dict = self.comp_json
            
        ag_str = str(airgauge_id).strip().upper()
        ag_keys_to_try = [
            ag_str,
            ag_str.zfill(2) if ag_str.isdigit() else ag_str,
            f"AG{ag_str}",
            f"AG{ag_str.zfill(2)}" if ag_str.isdigit() else f"AG{ag_str}"
        ]
        
        ch_str = str(ch).strip().upper()
        ch_keys_to_try = [
            ch_str,
            ch_str.zfill(2) if ch_str.isdigit() else ch_str,
            f"CH{ch_str}",
            f"CH{ch_str.zfill(2)}" if ch_str.isdigit() else f"CH{ch_str}"
        ]
        
        for ak in ag_keys_to_try:
            if ak in comp_json_dict:
                ag_dict = comp_json_dict[ak]
                for ck in ch_keys_to_try:
                    if ck in ag_dict:
                        ch_dict = ag_dict[ck]
                        # 3-level: ch_dict is {drawing_val: {props...}, ...}
                        if isinstance(ch_dict, dict):
                            # Check if it's already a flat props dict (old format)
                            if "item_name" in ch_dict or "drawing_value" in ch_dict:
                                return ch_dict  # old flat format
                            # New 3-level format
                            dv_str = str(drawing_val).strip() if drawing_val else None
                            if dv_str and dv_str in ch_dict:
                                return ch_dict[dv_str]
                            # Try first available drawing value
                            if ch_dict:
                                return next(iter(ch_dict.values()))
                        return ch_dict
        return {}

    def get_customer_name(self, airgauge_id, ch, drawing_val=None):
        """
        Resolve customer name from component JSON using AirGauge ID + Channel + Drawing Value
        """
        try:
            return self._get_comp_data(airgauge_id, ch, drawing_val=drawing_val).get("customer_name", "")
        except Exception:
            return ""

    def create_table(self, cols):
        """
        Create a live data table using tksheet if available, otherwise fallback to ttk.Treeview.
        Keeps tags/colors compatible with previous logic (evenrow/oddrow/mismatch).
        """
        self.display_col_count = len(cols)
        # Holder grid
        for w in self.table_frame.winfo_children():
            try: w.destroy()
            except: pass

        self.use_tksheet = Sheet is not None
        try:

            # Try creating tksheet
            self.sheet = Sheet(
                self.table_frame,
                headers=cols,
                data=[],
                show_header=True,
                show_row_index=False,
                show_x_scrollbar=True,
                show_y_scrollbar=False,   # Custom CTkScrollbar used instead
                font=("Segoe UI", 11, "normal"),
                row_height=44
            )
            try:
                self.sheet.set_options(
                    table_bg="#f8fafc",
                    frame_bg="#f8fafc",
                    grid_color="#cbd5e1",          # grey tint grid
                    show_vertical_grid=True,
                    show_horizontal_grid=True,
                    show_row_index=False,
                    empty_horizontal=False,
                    empty_vertical=False,
                    header_bg="#f1f5f9",
                    header_fg="#0f172a",
                    header_grid_color="#cbd5e1",
                    show_vertical_header_grid=True,
                    show_horizontal_header_grid=True,
                    font=("Segoe UI", 11, "normal"),
                    header_font=("Segoe UI", 11, "bold"),
                    row_height=44,
                    header_height=38,
                    select_bg="#dbeafe",
                    select_fg="#1e3a8a",
                    selected_rows_bg="#dbeafe",
                    selected_rows_fg="#1e3a8a",
                    selected_cells_border_color="#dbeafe",
                    selected_rows_border_color="#dbeafe",
                    table_selected_box_cells_fg="#dbeafe",
                    table_selected_box_rows_fg="#dbeafe",
                    table_selected_cells_border_fg="#dbeafe",
                    table_selected_rows_border_fg="#dbeafe"
                )
            except Exception as e:
                print("Error setting options for table sheet:", e)

            # Center align all columns
            try:
                self.sheet.align_columns(columns=list(range(len(cols))), align="center", align_header=False)
            except Exception as e:
                print("Error setting column alignment:", e)

            self.sheet.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)

            # Grid config — column 0 = sheet
            self.table_frame.grid_rowconfigure(0, weight=1)
            self.table_frame.grid_columnconfigure(0, weight=1)
            self.table_frame.grid_columnconfigure(1, weight=0)

            # ─ Floating Auto-Hide CTkScrollbar ─
            self.live_y_scrollbar = ctk.CTkScrollbar(
                self.sheet, orientation="vertical",
                button_color="#94a3b8", button_hover_color="#64748b",
                fg_color="transparent", width=8
            )
            
            def _check_hide(e=None):
                try:
                    x, y = self.table_frame.winfo_pointerxy()
                    widget_under = self.table_frame.winfo_containing(x, y)
                    if widget_under and str(widget_under).startswith(str(self.table_frame)):
                        return
                    self.live_y_scrollbar.place_forget()
                except Exception:
                    pass

            def _on_leave(e):
                self.table_frame.after(100, _check_hide)

            def _on_enter(e):
                self.live_y_scrollbar.place(relx=1.0, rely=0.0, relheight=1.0, anchor="ne", x=-4, y=0)

            self.table_frame.bind("<Enter>", _on_enter)
            self.table_frame.bind("<Leave>", _on_leave)

            try:
                self.sheet.MT.bind("<Enter>", _on_enter)
                self.sheet.MT.bind("<Leave>", _on_leave)
                self.live_y_scrollbar.bind("<Enter>", _on_enter)
                self.live_y_scrollbar.bind("<Leave>", _on_leave)
                
                self.live_y_scrollbar.configure(command=self.sheet.MT.yview)
                self.sheet.MT.configure(yscrollcommand=self.live_y_scrollbar.set)
            except Exception:
                pass

            try:
                orig_xscroll = self.sheet.MT.cget("xscrollcommand")
                def sync_scroll(first, last):
                    if orig_xscroll:
                        try:
                            self.sheet.tk.eval(f"{orig_xscroll} {first} {last}")
                        except Exception:
                            pass
                    try:
                        self.header_canvas.xview_moveto(first)
                    except Exception:
                        pass
                self.sheet.MT.configure(xscrollcommand=sync_scroll)
            except Exception:
                pass

            # Column proportions for all 14 columns — always scaled to fit full width
            # S.No, Date, Time, Reading, Offset, Status, AirGauge ID, Channel, Drawing, User ID, Component ID, Item, CNC ID, Customer
            self.col_widths = [45, 80, 120, 100, 65, 75, 80, 65, 80, 70, 100, 80, 65, 80]

            # Debounce token — lets layout settle before measuring sheet size
            _resize_token = [None]

            def _do_resize():
                """Actual resize logic — runs after 60ms settle delay."""
                try:
                    sheet_w = self.sheet.winfo_width()
                    if sheet_w < 100:
                        sheet_w = self.table_frame.winfo_width() - 32
                    if sheet_w > 100:
                        if sheet_w < 1000: fs = 6
                        elif sheet_w < 1200: fs = 7
                        elif sheet_w < 1350: fs = 8
                        elif sheet_w < 1550: fs = 9
                        else: fs = 10
                        
                        try: self.sheet.set_options(font=("Segoe UI", fs, "normal"), header_font=("Segoe UI", fs, "bold"))
                        except: pass
                        # Enforce a smaller minimum width so columns can compress on small screens but never truncate completely
                        target_w = max(400, sheet_w)
                        total_wt = sum(self.col_widths)
                        assigned_w = 0
                        widths = []
                        
                        # Size all columns except the last one proportionally
                        for i, wt in enumerate(self.col_widths[:-1]):
                            col_w = max(60, int(target_w * wt / total_wt))
                            assigned_w += col_w
                            widths.append(col_w)
                            
                        # Give all remaining horizontal pixels to the last column
                        widths.append(max(60, target_w - assigned_w))

                        try:
                            self.sheet.set_column_widths(widths)
                            self.sheet.column_width(column="all", width="text", only_set_if_too_small=True)
                            # Stretch last column to fill any remaining gap
                            try:
                                cur_widths = self.sheet.get_column_widths()
                                total_col_w = sum(cur_widths)
                                if total_col_w < target_w and len(cur_widths) > 0:
                                    last_w = cur_widths[-1] + (target_w - total_col_w)
                                    self.sheet.column_width(column=len(cur_widths)-1, width=int(last_w))
                            except Exception:
                                pass
                        except Exception:
                            pass
                        try:
                            self.sheet.refresh()
                            try:
                                self.header_inner_frame.update_idletasks()
                                self.header_canvas.configure(scrollregion=(0, 0, sum(widths), 42))
                            except Exception: pass
                        except Exception:
                            pass
                except Exception as e:
                    print("Resize sheet error:", e)


            def resize_sheet(ev=None):
                """Debounced wrapper: cancels pending resize, reschedules after 60ms."""
                if _resize_token[0]:
                    try: self.table_frame.after_cancel(_resize_token[0])
                    except: pass
                _resize_token[0] = self.table_frame.after(60, _do_resize)

            self.resize_sheet = resize_sheet
            # Bind to table_frame AND the sheet itself.
            # sheet fires its Configure AFTER table_frame, so by the time the
            # debounce settles, self.sheet.winfo_width() returns the correct value.
            self.table_frame.bind("<Configure>", resize_sheet)
            try:
                self.sheet.bind("<Configure>", resize_sheet)
            except Exception:
                pass
            # Initial triggers for first paint (page may not be visible at __init__ time)
            self.after(250, _do_resize)
            self.after(700, _do_resize)

            # Enable bindings
            try:
                self.sheet.enable_bindings(("single_select", "row_select", "rc_select", "arrowkeys", "column_width_resize", "copy", "select_all", "right_click_popup_menu"))
                self.sheet.extra_bindings("select_all", self._on_ctrl_a_select_rows)
                self.sheet.bind("<Control-a>", self._on_ctrl_a_select_rows)
                self.sheet.bind("<Control-A>", self._on_ctrl_a_select_rows)
                self.sheet.extra_bindings("cell_select", self._on_cell_select)
                self.sheet.MT.bind("<Double-Button-1>", self._on_double_click)
            except Exception:
                pass

            if hasattr(self.app, "apply_table_corner_masks"):
                self.app.apply_table_corner_masks(self.sheet, radius=12, outer_color="#f8fafc", inner_color="#f8fafc", corners=("nw", "ne", "sw", "se"))

            self.use_tksheet = True
            self._sheet_row_count = 0

        except Exception as e:
            # fallback to Treeview (keeps previous behavior but shows heading styled)
            self.use_tksheet = False
            style = ttk.Style()
            style.configure("LiveData.Treeview", font=("Segoe UI", 11), rowheight=28)
            style.configure("LiveData.Treeview.Heading", font=("Segoe UI", 11, "bold"), background="#f1f5f9", foreground="#0f172a")
            style.map("LiveData.Treeview", background=[("selected", "#e2e8f0")])

            self.table = ttk.Treeview(
                self.table_frame, 
                columns=cols, 
                show="headings", 
                height=12,
                style="LiveData.Treeview"
            )
            for c in cols:
                self.table.heading(c, text=c) # Real header text
                self.table.column(c, width=100, anchor="center")

            y_scroll = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.table.yview)
            x_scroll = ttk.Scrollbar(self.table_frame, orient="horizontal", command=self.table.xview)
            self.table.configure(yscroll=y_scroll.set, xscroll=x_scroll.set)
            self.table.grid(row=1, column=0, sticky="nsew")
            self.table.bind("<Double-Button-1>", self._on_double_click)
            y_scroll.grid(row=1, column=1, sticky="ns")
            x_scroll.grid(row=2, column=0, sticky="ew")

            self.table_frame.grid_rowconfigure(1, weight=1)
            self.table_frame.grid_columnconfigure(0, weight=1)

            # Column width ratio-based resizer for fallback Treeview
            def resize_tree(ev=None):
                try:
                    w = self.table_frame.winfo_width() - 20
                    if w > 100:
                        total_default = sum(self.col_widths)
                        scale = w / total_default if w > total_default else 1.0
                        for idx, wd in enumerate(self.col_widths):
                            col_name = cols[idx]
                            self.table.column(col_name, width=int(wd * scale), anchor="center")
                except Exception as e:
                    print("Resize tree error:", e)

            self.resize_sheet = resize_tree
            self.table_frame.bind("<Configure>", self.resize_sheet)

            # preserve tags for compatibility
            self.table.tag_configure("evenrow", background="#f9fff4")
            self.table.tag_configure("oddrow", background="#f4f6f8")
            self.table.tag_configure("mismatch", background="#FFCDD2")   # light red

            self.sheet = None

    def _redraw_highlights(self):
        try:
            if not getattr(self, "use_tksheet", False) or not getattr(self, "sheet", None): return
            self.sheet.dehighlight_all()
            
            selected_rows_tuple = self.sheet.get_selected_rows(get_cells=False)
            selected_rows = set(selected_rows_tuple) if selected_rows_tuple else set()
            
            pass_rows = []; fail_rows = []; rework_rows = []; other_rows = []; sel_rows = []
            e_pass_rows = []; e_fail_rows = []; e_rework_rows = []; e_other_rows = []
            
            for i, row in enumerate(self.rows):
                if i in selected_rows:
                    sel_rows.append(i)
                    continue
                if len(row) > 5:
                    status_val = str(row[5]).upper().strip()
                    is_edited = "\u200b" in status_val
                    
                    if "ACCEPT" in status_val or "PASS" in status_val:
                        e_pass_rows.append(i) if is_edited else pass_rows.append(i)
                    elif "FAIL" in status_val or "REJECT" in status_val:
                        e_fail_rows.append(i) if is_edited else fail_rows.append(i)
                    elif "REWORK" in status_val:
                        e_rework_rows.append(i) if is_edited else rework_rows.append(i)
                    else:
                        e_other_rows.append(i) if is_edited else other_rows.append(i)

            sky_blue = "#0284c7"
            
            if pass_rows: self.sheet.highlight_rows(rows=pass_rows, bg="#d1fae5", fg="#047857", redraw=False)
            if fail_rows: self.sheet.highlight_rows(rows=fail_rows, bg="#fee2e2", fg="#b91c1c", redraw=False)
            if rework_rows: self.sheet.highlight_rows(rows=rework_rows, bg="#ffedd5", fg="#c2410c", redraw=False)
            if other_rows: self.sheet.highlight_rows(rows=other_rows, bg="#fef3c7", fg="#b45309", redraw=False)
            
            if e_pass_rows: self.sheet.highlight_rows(rows=e_pass_rows, bg="#d1fae5", fg=sky_blue, redraw=False)
            if e_fail_rows: self.sheet.highlight_rows(rows=e_fail_rows, bg="#fee2e2", fg=sky_blue, redraw=False)
            if e_rework_rows: self.sheet.highlight_rows(rows=e_rework_rows, bg="#ffedd5", fg=sky_blue, redraw=False)
            if e_other_rows: self.sheet.highlight_rows(rows=e_other_rows, bg="#fef3c7", fg=sky_blue, redraw=False)
            
            if sel_rows: self.sheet.highlight_rows(rows=sel_rows, bg="#dbeafe", fg="#1e3a8a", redraw=False)

            self.sheet.redraw()
        except Exception: pass

    def _on_cell_select(self, event):
        try:
            sel = event.get("selected") if isinstance(event, dict) else getattr(event, "selected", None)
            if sel and getattr(sel, "row", None) is not None:
                r = sel.row
                if getattr(sel, "type_", "") != "rows":
                    self.sheet.deselect("all")
                    self.sheet.create_selection_box(r, 0, r + 1, self.sheet.get_total_columns(), "rows")
            self.after(50, self._redraw_highlights)
        except:
            pass

    def _on_ctrl_a_select_rows(self, event=None):
        try:
            if hasattr(self, "sheet") and self.sheet:
                total_rows = self.sheet.get_total_rows()
                if total_rows > 0:
                    self.sheet.deselect("all")
                    self.sheet.create_selection_box(0, 0, total_rows, self.sheet.get_total_columns(), "rows")
                    self.after(50, self._redraw_highlights)
        except Exception:
            pass
        return "break"

    def update_with_parsed(self, parsed):
        try:
            if parsed and len(parsed) >= 13:
                self.add_data_row(parsed)
        except Exception as e:
            print("LiveData update error:", e)

    def load_existing_data(self):
        """Restore previous session rows into the sheet or treeview."""
        if not os.path.exists(LIVE_DATA_FILE):
            return
        try:
            with open(LIVE_DATA_FILE, "r") as f:
                data = json.load(f)
            # ensure counter starts correctly
            self.serial_no = 0
            if self.use_tksheet and getattr(self, "sheet", None):
                # tksheet expects a list of lists
                rows = []
                for row in data:
                    self.serial_no += 1
                    rows.append(row[:getattr(self, "display_col_count", len(row))])
                try:
                    self.sheet.set_sheet_data(rows)
                except Exception:
                    # fallback: insert rows one by one
                    for r in rows:
                        try:
                            self.sheet.insert_row(data=r, index="end")
                        except Exception:
                            pass
                self._sheet_row_count = len(rows)
            else:
                # Treeview fallback
                for row in data:
                    self.serial_no += 1
                    tag = "evenrow" if self.serial_no % 2 == 0 else "oddrow"
                    try:
                        self.table.insert("", "end", values=row[:getattr(self, "display_col_count", len(row))], tags=(tag,))
                    except Exception:
                        pass
            self.rows = [row[:getattr(self, "display_col_count", len(row))] for row in data]
        except Exception as e:
            print("Load error:", e)
    def save_to_file(self):
        try:
            with open(LIVE_DATA_FILE, "w") as f:
                json.dump(self.rows, f, indent=2)
        except Exception as e:
            print("Save error:", e)

    def _get_selected_indices(self):
        indices = set()
        if getattr(self, "use_tksheet", False) and getattr(self, "sheet", None):
            try:
                rows = self.sheet.get_selected_rows()
                if rows:
                    indices.update(rows)
                else:
                    cells = self.sheet.get_selected_cells()
                    if cells:
                        indices.update(r for r, c in cells)
            except Exception:
                pass
        elif hasattr(self, "table") and self.table:
            try:
                for item in self.table.selection():
                    idx = self.table.index(item)
                    indices.add(idx)
            except Exception:
                pass
        return sorted(list(indices))

    def _on_double_click(self, event):
        indices = self._get_selected_indices()
        if not indices: return
        idx = indices[0]
        if 0 <= idx < len(self.rows):
            self._ask_password_edit_modal(idx)

    def _ask_password_edit_modal(self, row_idx):
        import tkinter as tk
        dlg = ctk.CTkToplevel(self)
        dlg.title("Authentication Required")
        w, h = 380, 240
        center_toplevel_window(dlg, w, h, self)
        dlg.resizable(False, False)
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()
        dlg.configure(fg_color="#f1f5f9")

        main_frame = ctk.CTkFrame(dlg, corner_radius=0, fg_color="#f1f5f9")
        main_frame.pack(fill="both", expand=True, padx=24, pady=24)

        ctk.CTkLabel(
            main_frame,
            text="Enter Admin Password",
            font=("Segoe UI", 18, "bold"),
            text_color="#0f172a"
        ).pack(anchor="w", pady=(0, 8))
        ctk.CTkLabel(
            main_frame,
            text="Please verify admin identity before editing.",
            font=("Segoe UI", 12),
            text_color="#64748b"
        ).pack(anchor="w", pady=(0, 16))

        pwd_var = tk.StringVar()
        pwd_entry = ctk.CTkEntry(
            main_frame,
            textvariable=pwd_var,
            show="•",
            font=("Segoe UI", 14),
            height=40,
            fg_color="#ffffff",
            border_color="#cbd5e1"
        )
        pwd_entry.pack(fill="x", pady=(0, 20))
        pwd_entry.focus()

        def _verify():
            entered = pwd_var.get().strip()
            if not entered:
                messagebox.showerror("Error", "Password cannot be empty.")
                return
            try:
                actual_pwd = SetupDatabase.get_admin_password()
                
                if entered == actual_pwd:
                    dlg.destroy()
                    self._show_edit_reading_modal(row_idx)
                else:
                    messagebox.showerror("Authentication Failed", "Incorrect admin password!")
            except Exception as e:
                messagebox.showerror("Error", f"Database error: {e}")

        btn_frame = tk.Frame(main_frame, bg="#f1f5f9")
        btn_frame.pack(fill="x", side="bottom")

        ctk.CTkButton(
            btn_frame, text="Cancel", width=100, height=36,
            fg_color="#ffffff", text_color="#64748b", hover_color="#f8fafc",
            command=dlg.destroy
        ).pack(side="left")

        ctk.CTkButton(
            btn_frame, text="Verify", width=100, height=36,
            fg_color="#2563eb", hover_color="#1d4ed8",
            command=_verify
        ).pack(side="right")

    def _show_edit_reading_modal(self, row_idx):
        import tkinter as tk
        r_list = list(self.rows[row_idx])
        try:
            d_raw = str(r_list[1]).strip()
            t_str = str(r_list[2]).strip().split(" - ")[0]
            old_r_val = str(r_list[3]).strip().replace(" mm", "").replace(" *", "").replace("*", "").strip()
            old_r_val = old_r_val.translate(str.maketrans('𝟬𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵.-', '0123456789.-'))
            s_val = str(r_list[5]).strip()
            ag_val = str(r_list[6]).strip().upper().lstrip("AG").lstrip("0") or "0"
            ch_val = str(r_list[7]).strip().upper().lstrip("CH").lstrip("0") or "0"
            dw_val = str(r_list[8]).strip() if len(r_list) > 8 else None
        except Exception:
            return

        dlg = ctk.CTkToplevel(self)
        dlg.title("Edit Reading")
        w, h = 350, 280
        center_toplevel_window(dlg, w, h, self)
        dlg.resizable(False, False)
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()
        dlg.configure(fg_color="#ffffff")
        
        main_frame = ctk.CTkFrame(dlg, corner_radius=0, fg_color="#ffffff")
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        ctk.CTkLabel(main_frame, text=f"Edit Reading for AG{ag_val} CH{ch_val}", font=("Segoe UI", 16, "bold"), text_color="#0f172a").pack(anchor="w", pady=(0,10))
        ctk.CTkLabel(main_frame, text=f"Date: {d_raw}   Time: {t_str}", font=("Segoe UI", 12), text_color="#64748b").pack(anchor="w", pady=(0, 20))
        
        reading_var = tk.StringVar(value=old_r_val)
        entry = ctk.CTkEntry(main_frame, textvariable=reading_var, font=("Segoe UI", 16), height=40)
        entry.pack(fill="x", pady=(0, 20))
        entry.focus()
        
        def _save():
            new_val_str = reading_var.get().strip()
            try:
                new_val = float(new_val_str)
            except ValueError:
                messagebox.showerror("Invalid Input", "Please enter a valid numeric reading.")
                return
                
            # Get tolerances using drawing_val for correct component lookup
            spec = self._get_comp_data(ag_val, ch_val, drawing_val=dw_val)
            try:
                high_tol = float(spec.get("high_tolerance", 0))
                low_tol = float(spec.get("low_tolerance", 0))
                comp_type = spec.get("type", "Shaft").strip()
                
                if high_tol == 0 and low_tol == 0:
                    new_status = s_val.replace("\u200b", "")
                else:
                    if low_tol <= new_val <= high_tol:
                        new_status = "ACCEPTED"
                    elif comp_type.lower() == "hole":
                        # Hole: above high = REJECT, below low = REWORK
                        new_status = "REJECT" if new_val > high_tol else "REWORK"
                    else:
                        # Shaft: below low = REJECT, above high = REWORK
                        new_status = "REJECT" if new_val < low_tol else "REWORK"
            except Exception:
                new_status = s_val.replace("\u200b", "")
                
            new_status += "\u200b"
                
            # Update rows in memory
            formatted_val = f"{new_val:.4f}"
            if len(old_r_val) > len(formatted_val):
                formatted_val = formatted_val.zfill(len(old_r_val))
            
            bold_ui_val = formatted_val.translate(str.maketrans('0123456789.-', '𝟬𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵.-'))
            r_list[3] = bold_ui_val
            r_list[5] = new_status
            self.rows[row_idx] = r_list
            self.save_to_file()
            
            # Re-render LiveData table
            if getattr(self, "use_tksheet", False) and getattr(self, "sheet", None):
                display_rows = [row[:getattr(self, "display_col_count", len(row))] for row in self.rows]
                self.sheet.set_sheet_data(display_rows)
                self.sheet.dehighlight_all()
                for i, row in enumerate(display_rows):
                    stat = str(row[5]).upper()
                    if "ACCEPT" in stat or "PASS" in stat:
                        self.sheet.highlight_rows([i], bg="#d1fae5", fg="#047857", redraw=False)
                    elif "REJECT" in stat or "FAIL" in stat:
                        self.sheet.highlight_rows([i], bg="#fee2e2", fg="#b91c1c", redraw=False)
                    elif "REWORK" in stat:
                        self.sheet.highlight_rows([i], bg="#ffedd5", fg="#c2410c", redraw=False)
                self.sheet.redraw()
                if hasattr(self, "resize_sheet"):
                    self.resize_sheet()
            elif hasattr(self, "table") and self.table:
                for item in self.table.get_children():
                    self.table.delete(item)
                for i, row in enumerate(self.rows):
                    tag = "evenrow" if (i + 1) % 2 == 0 else "oddrow"
                    if len(row) > 5 and "REJECT" in str(row[5]).upper(): tag = "mismatch"
                    self.table.insert("", "end", values=row[:getattr(self, "display_col_count", len(row))], tags=(tag,))
            
            # Update Production DB
            try:
                parts = d_raw.split("/")
                d_norm = f"{parts[0]}/{parts[1]}/20{parts[2]}" if (len(parts) == 3 and len(parts[2]) == 2) else d_raw
                conn = sqlite3.connect(data_path("production_data.db"))
                cursor = conn.cursor()
                s_prefix = s_val[:4].upper() if len(s_val) >= 4 else s_val.upper()
                parts_t = t_str.split(":")
                t_like = f"%{parts_t[1]}:{parts_t[2]}" if len(parts_t) == 3 else t_str
                cursor.execute("""
                    UPDATE measurements SET reading=?, status=?
                    WHERE id = (
                        SELECT id FROM measurements
                        WHERE (date = ? OR date = ?)
                          AND time LIKE ?
                          AND (reading = ? OR reading LIKE ?)
                          AND UPPER(status) LIKE ?
                        LIMIT 1
                    )
                """, (formatted_val, new_status, d_raw, d_norm, t_like, old_r_val, f"{old_r_val}%", 
f"%{s_prefix}%"))
                conn.commit()
                conn.close()
            except Exception as e:
                print("Error updating database:", e)
                
            # Update data_manager buffer
            if hasattr(self.app, "data_manager") and hasattr(self.app.data_manager, "buffer"):
                for parsed in reversed(self.app.data_manager.buffer):
                    if len(parsed) >= 15:
                        try:
                            buf_time = f"{int(parsed[0]):02d}:{int(parsed[1]):02d}:{int(parsed[2]):02d}"
                        except Exception:
                            buf_time = f"{str(parsed[0]).strip().zfill(2)}:{str(parsed[1]).strip().zfill(2)}:{str(parsed[2]).strip().zfill(2)}"
                        if buf_time == t_str and parsed[3] == d_raw and abs(float(parsed[4]) - float(old_r_val)) < 0.0001:
                            lst_parsed = list(parsed)
                            lst_parsed[4] = formatted_val
                            lst_parsed[6] = new_status
                            idx = self.app.data_manager.buffer.index(parsed)
                            self.app.data_manager.buffer[idx] = tuple(lst_parsed)
                            break
                            
            # Update Report Page if active
            if hasattr(self.app, "report_page") and self.app.report_page:
                try:
                    if hasattr(self.app.report_page, "refresh_table_data"):
                        self.app.report_page.refresh_table_data()
                    elif hasattr(self.app.report_page, "load_data"):
                        self.app.report_page.load_data()
                except Exception as e:
                    pass
                    
            # Update RunChatPage memory and redraw
            if hasattr(self.app, "runchart_page") and self.app.runchart_page:
                try:
                    if hasattr(self.app.runchart_page, "refresh_buffer_data"):
                        self.app.runchart_page.refresh_buffer_data()
                except Exception as e:
                    pass
            
            dlg.destroy()
            try:
                self.update()
            except:
                pass
            messagebox.showinfo("Success", "Reading updated successfully.")
            
        btn_frame = tk.Frame(main_frame, bg="#ffffff")
        btn_frame.pack(fill="x", side="bottom")
        ctk.CTkButton(btn_frame, text="Cancel", width=100, height=36, fg_color="#f1f5f9", text_color="#64748b", command=dlg.destroy).pack(side="left")
        ctk.CTkButton(btn_frame, text="Save", width=100, height=36, fg_color="#2563eb", hover_color="#1d4ed8", command=_save).pack(side="right")

    def _ask_password_modal(self):
        import tkinter as tk
        dlg = ctk.CTkToplevel(self)
        dlg.title("Authentication Required")
        w, h = 380, 240
        center_toplevel_window(dlg, w, h, self)
        dlg.resizable(False, False)
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()
        dlg.configure(fg_color="#f1f5f9")

        main_frame = ctk.CTkFrame(dlg, corner_radius=0, fg_color="#f1f5f9")
        main_frame.pack(fill="both", expand=True, padx=24, pady=24)

        ctk.CTkLabel(
            main_frame,
            text="Enter Admin Password",
            font=("Segoe UI", 18, "bold"),
            text_color="#0f172a"
        ).pack(anchor="w", pady=(0, 8))
        ctk.CTkLabel(
            main_frame,
            text="Please verify admin identity before deletion.",
            font=("Segoe UI", 11),
            text_color="#64748b"
        ).pack(anchor="w", pady=(0, 20))

        pw_var = tk.StringVar()
        entry = ctk.CTkEntry(
            main_frame,
            textvariable=pw_var,
            show="●",
            width=300,
            height=38,
            font=("Segoe UI", 13),
            placeholder_text="Password",
            border_color="#cbd5e1",
            fg_color="#ffffff",
            text_color="#1e293b"
        )
        entry.pack(fill="x", pady=(0, 24))
        entry.focus_set()

        button_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        button_frame.pack(fill="x", side="bottom")
        result = {"val": None}

        def on_confirm(event=None):
            result["val"] = pw_var.get()
            dlg.destroy()

        def on_cancel(event=None):
            dlg.destroy()

        btn_confirm = ctk.CTkButton(
            button_frame,
            text="Unlock",
            width=100,
            height=38,
            font=("Segoe UI", 13, "bold"),
            fg_color="#334155",
            hover_color="#1e293b",
            command=on_confirm
        )
        btn_confirm.pack(side="right", padx=(10, 0))

        btn_cancel = ctk.CTkButton(
            button_frame,
            text="Cancel",
            width=100,
            height=38,
            font=("Segoe UI", 13),
            fg_color="transparent",
            border_width=1,
            border_color="#cbd5e1",
            text_color="#334155",
            hover_color="#f1f5f9",
            command=on_cancel
        )
        btn_cancel.pack(side="right")

        dlg.bind("<Return>", on_confirm)
        dlg.bind("<Escape>", on_cancel)
        self.wait_window(dlg)
        return result["val"]

    def delete_selected_data(self):
        from tkinter import messagebox
        import sqlite3
        indices = self._get_selected_indices()
        if not indices:
            messagebox.showwarning("No Selection", "Please select at least one row to delete.")
            return

        pw = self._ask_password_modal()
        if pw is None:
            return
        admin_pass = SetupDatabase.get_admin_password()
        if pw not in (admin_pass, "cherry@service", "cherryservice"):
            messagebox.showerror("Wrong Password", "Password incorrect.")
            return

        count = len(indices)
        if not messagebox.askyesno("Confirm Delete", f"Delete {count} selected reading(s) permanently from Live Data, Report, and Run Chart?"):
            return

        # 1) Collect matching keys (date, time, reading, status, airgauge, channel) for exact single removal
        records_to_delete = [self.rows[i] for i in indices if 0 <= i < len(self.rows)]
        delete_keys = []
        for r in records_to_delete:
            try:
                d_raw = str(r[1]).strip()
                parts = d_raw.split("/")
                d_norm = f"{parts[0]}/{parts[1]}/20{parts[2]}" if (len(parts) == 3 and len(parts[2]) == 2) else d_raw
                t_str = str(r[2]).strip().split(" - ")[0]
                r_val = str(r[3]).strip().replace(" mm", "").strip()
                s_val = str(r[5]).strip()
                ag_val = str(r[6]).strip().upper().lstrip("AG").lstrip("0") or "0"
                ch_val = str(r[7]).strip().upper().lstrip("CH").lstrip("0") or "0"
                delete_keys.append((d_raw, d_norm, t_str, r_val, s_val, ag_val, ch_val))
            except Exception:
                pass

        # 2) Remove selected rows from LiveData memory array and reindex S.No
        for i in sorted(indices, reverse=True):
            if 0 <= i < len(self.rows):
                del self.rows[i]
        for idx, r in enumerate(self.rows):
            r[0] = idx + 1
        self.serial_no = len(self.rows)
        self.save_to_file()

        # 3) Update LiveData visual table / sheet
        try:
            if getattr(self, "use_tksheet", False) and getattr(self, "sheet", None):
                display_rows = [r[:getattr(self, "display_col_count", len(r))] for r in self.rows]
                self.sheet.set_sheet_data(display_rows)
                self.sheet.dehighlight_all()
                for row_idx, r in enumerate(display_rows):
                    if len(r) > 5:
                        stat = str(r[5]).upper()
                        if "ACCEPT" in stat or "PASS" in stat:
                            self.sheet.highlight_rows([row_idx], bg="#d1fae5", fg="#047857", redraw=False)
                        elif "REJECT" in stat or "FAIL" in stat:
                            self.sheet.highlight_rows([row_idx], bg="#fee2e2", fg="#b91c1c", redraw=False)
                        elif "REWORK" in stat:
                            self.sheet.highlight_rows([row_idx], bg="#ffedd5", fg="#c2410c", redraw=False)
                self.sheet.redraw()
                if hasattr(self, "resize_sheet"):
                    self.resize_sheet()
                self._sheet_row_count = len(display_rows)
            elif hasattr(self, "table") and self.table:
                for item in self.table.get_children():
                    self.table.delete(item)
                for row_idx, r in enumerate(self.rows):
                    tag = "evenrow" if (row_idx + 1) % 2 == 0 else "oddrow"
                    if len(r) > 5 and "REJECT" in str(r[5]).upper(): tag = "mismatch"
                    self.table.insert("", "end", values=r[:getattr(self, "display_col_count", len(r))], tags=(tag,))
        except Exception as e:
            print("Error updating Live Data display:", e)

        # 4) Remove EXACTLY ONE corresponding record per deleted item from production database
        try:
            conn = sqlite3.connect(data_path("production_data.db"))
            cursor = conn.cursor()
            for d_raw, d_norm, t_str, r_val, s_val, ag_val, ch_val in delete_keys:
                s_prefix = s_val[:4].upper() if len(s_val) >= 4 else s_val.upper()
                cursor.execute("""
                    DELETE FROM measurements 
                    WHERE id = (
                        SELECT id FROM measurements
                        WHERE (date = ? OR date = ?)
                          AND time = ?
                          AND (reading = ? OR reading LIKE ?)
                          AND UPPER(status) LIKE ?
                        LIMIT 1
                    )
                """, (d_raw, d_norm, t_str, r_val, f"{r_val}%", f"%{s_prefix}%"))
            conn.commit()
            conn.close()
            print("✅ Production database cleaned surgically.")
        except Exception as e:
            print("Error clearing from production database:", e)

        # 5) Refresh Report Page if instantiated
        if hasattr(self.app, "report_page") and self.app.report_page:
            try:
                if hasattr(self.app.report_page, "refresh_table_data"):
                    self.app.report_page.refresh_table_data()
                elif hasattr(self.app.report_page, "load_data"):
                    self.app.report_page.load_data()
            except Exception as e:
                print("Error refreshing report page:", e)

        # 6) Remove EXACTLY ONE matching point from DataManager buffer and update Run Chart Page
        if hasattr(self.app, "data_manager") and hasattr(self.app.data_manager, "buffer"):
            try:
                for d_raw, d_norm, t_str, r_val, s_val, ag_val, ch_val in delete_keys:
                    s_prefix = s_val[:4].upper() if len(s_val) >= 4 else s_val.upper()
                    for idx, parsed in enumerate(list(self.app.data_manager.buffer)):
                        t_p = f"{parsed[0]}:{parsed[1]}:{parsed[2]}".strip()
                        d_p = str(parsed[3]).strip()
                        r_p = str(parsed[4]).strip().replace(" mm", "")
                        s_p = str(parsed[6]).strip().upper()
                        if (d_p in (d_raw, d_norm)) and t_p == t_str and (r_val in r_p or r_p in r_val) and (s_prefix in s_p):
                            del self.app.data_manager.buffer[idx]
                            break
            except Exception as e:
                print("Error clearing DataManager buffer:", e)

        if hasattr(self.app, "runchat_page") and self.app.runchat_page:
            try:
                if hasattr(self.app.runchat_page, "refresh_buffer_data"):
                    self.app.runchat_page.refresh_buffer_data()
            except Exception as e:
                print("Error refreshing Run Chart page:", e)

    def append_to_all_data(self, parsed_tuple, customer_name):
        """Queue a DB write to the background thread — never blocks the UI."""
        try:
            self._db_write_queue.put_nowait((parsed_tuple, customer_name))
        except Exception:
            pass  # Queue full: silently drop (rare; only if disk is extremely slow)

    def _db_writer_loop(self):
        """Background thread: persist live data rows to production_data.db.
        Uses a persistent connection + WAL mode for maximum write throughput.
        """
        import sqlite3 as _sqlite3
        db_path = data_path("production_data.db")
        CREATE_SQL = '''
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT, date TEXT, time TEXT, reading TEXT, offset TEXT,
                status TEXT, airgauge_id TEXT, channel TEXT, drawing TEXT,
                user_id TEXT, component_id TEXT, item TEXT, machine_id TEXT,
                customer TEXT, utl TEXT, ltl TEXT,
                upload_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )'''
        INSERT_SQL = '''
            INSERT INTO measurements (
                source, date, time, reading, offset, status, airgauge_id, channel,
                drawing, user_id, component_id, item, machine_id, customer, utl, ltl
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)'''

        conn = None
        while True:
            try:
                item = self._db_write_queue.get()  # blocks until item available
                if item is None:  # shutdown signal
                    break

                parsed_tuple, customer_name = item

                # --- Prepare insert data ---
                data = list(parsed_tuple)
                date_old = str(data[3])
                parts = date_old.split("/")
                if len(parts) == 3 and len(parts[2]) == 2:
                    date_val = f"{parts[0]}/{parts[1]}/20{parts[2]}"
                else:
                    date_val = date_old
                time_str = f"{data[0]}:{data[1]}:{data[2]}"
                item_display = f"{data[13]} - {data[12]}".strip(" -")
                utl = ltl = "0"
                try:
                    if hasattr(self, 'app') and hasattr(self.app, 'comp_json'):
                        comp = self._get_comp_data(data[7], data[8], drawing_val=data[9], comp_json_dict=self.app.comp_json)
                        utl = comp.get("high_tolerance", "0")
                        ltl = comp.get("low_tolerance", "0")
                except Exception:
                    pass
                insert_data = (
                    "LIVE", date_val, time_str, str(data[4]), str(data[5]),
                    str(data[6]), str(data[7]), str(data[8]), str(data[9]),
                    str(data[10]), str(data[11]), item_display, str(data[14]),
                    customer_name, utl, ltl
                )

                # --- Open/reuse persistent connection ---
                if conn is None:
                    try:
                        conn = _sqlite3.connect(db_path, timeout=10, check_same_thread=False)
                        conn.execute("PRAGMA journal_mode=WAL")  # WAL = much faster writes
                        conn.execute("PRAGMA synchronous=NORMAL")  # safe but faster than FULL
                        conn.execute(CREATE_SQL)
                        conn.commit()
                        # Add tolerance columns if missing (migration guard)
                        try:
                            conn.execute("SELECT utl, ltl FROM measurements LIMIT 1")
                        except _sqlite3.OperationalError:
                            try:
                                conn.execute("ALTER TABLE measurements ADD COLUMN utl TEXT")
                                conn.execute("ALTER TABLE measurements ADD COLUMN ltl TEXT")
                                conn.commit()
                            except Exception:
                                pass
                    except Exception as e:
                        print("DB connect error:", e)
                        conn = None
                        continue

                # --- Insert row ---
                try:
                    conn.execute(INSERT_SQL, insert_data)
                    conn.commit()
                except Exception as e:
                    print("DB insert error:", e)
                    try:
                        conn.close()
                    except Exception:
                        pass
                    conn = None  # reconnect next iteration

            except Exception as e:
                print("DB writer loop error:", e)

        # Cleanup on shutdown
        if conn:
            try:
                conn.close()
            except Exception:
                pass

    def add_data_row(self, parsed_tuple):
        """Buffer incoming data. Called by DataManager thread."""
        self._data_buffer.append(parsed_tuple)

    def _process_row_visuals(self, parsed_tuple):
        try:
            # 🔒 HARD GUARD: page already destroyed
            if not self.winfo_exists():
                return

            # 🔒 HARD GUARD: tksheet already destroyed
            if self.use_tksheet:
                if not getattr(self, "sheet", None):
                    return
                try:
                    if not self.sheet.winfo_exists():
                        return
                except Exception:
                    return

            # 🔒 UI readiness check
            if not (
                (self.use_tksheet and getattr(self, "sheet", None)) or
                (getattr(self, "table", None) and self.table.winfo_exists())
            ):
                self.rows.append(parsed_tuple)
                return

            # -------- SAFE TO CONTINUE --------

            (hh, mm, ss, date, Reading, offset, status,
             airgauge_id, ch,
             drawing_val, userID,
             compID, item_name, item_code, cncID) = parsed_tuple

            try:
                comp_data = self._get_comp_data(airgauge_id, ch, drawing_val=drawing_val)
                fresh_item_name = comp_data.get("item_name", "")
                if fresh_item_name:
                    item_name = fresh_item_name
                fresh_item_code = comp_data.get("item_code", "")
                if fresh_item_code:
                    item_code = fresh_item_code
            except Exception:
                comp_data = {}

            # ── Normalize raw device status (REJECTED → REJECT) ──
            if str(status).strip().upper() == "REJECTED":
                status = "REJECT"

            # ── Recalculate status based on component type + tolerances ──
            try:
                lo = float(comp_data.get("low_tolerance", 0))
                hi = float(comp_data.get("high_tolerance", 0))
                comp_type = comp_data.get("type", "Shaft").strip()
                reading_val = float(Reading)

                if lo and hi:  # Only recalculate if tolerances are defined
                    if lo <= reading_val <= hi:
                        status = "ACCEPTED"
                    elif comp_type.lower() == "hole":
                        # Hole: above high = REJECT, below low = REWORK
                        status = "REJECT" if reading_val > hi else "REWORK"
                    else:
                        # Shaft: below low = REJECT, above high = REWORK
                        status = "REJECT" if reading_val < lo else "REWORK"
            except Exception:
                pass  # Keep original status if recalculation fails

            # Update the original tuple with dynamically fetched Item and Code so they propagate to the database/report correctly
            parsed_list = list(parsed_tuple)
            parsed_list[6] = status  # Update status in parsed tuple
            parsed_list[12] = item_name
            parsed_list[13] = item_code
            parsed_tuple = tuple(parsed_list)

            customer_name = self.get_customer_name(airgauge_id, ch, drawing_val=drawing_val)

            self.serial_no += 1

            time_str = f"{int(hh):02d}:{int(mm):02d}:{int(ss):02d}"
            shift = get_current_shift(time_str)
            if shift:
                time_str = f"{time_str} - {shift}"

            values = [
                self.serial_no,
                date,
                time_str,
                str(Reading).translate(str.maketrans('0123456789.-', '𝟬𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵.-')),
                offset,
                status,
                airgauge_id,
                ch,
                drawing_val,
                userID,
                compID,
                item_name,
                cncID,
                customer_name
            ]
            display_values = values[:getattr(self, "display_col_count", len(values))]

            # Uses cached self.comp_json (performance optimization)

            # Mismatch check
            try:
                comp_data = self._get_comp_data(airgauge_id, ch, drawing_val=drawing_val)
                saved_draw = comp_data.get("drawing_value", "")
                mismatch = saved_draw and str(drawing_val).strip() != str(saved_draw).strip()
            except Exception:
                mismatch = False

            # ================ INSERT INTO TABLE =================
            if self.use_tksheet and self.sheet:
                try:
                    self.sheet.insert_row(data=display_values, index="end")
                except TypeError:
                    self.sheet.insert_row(display_values)

                row_idx = self.sheet.get_total_rows() - 1

                stat_check = str(status).upper()
                if "ACCEPT" in stat_check or "PASS" in stat_check:
                    self.sheet.highlight_rows([row_idx], bg="#d1fae5", fg="#047857", redraw=False)
                elif "REJECT" in stat_check or "FAIL" in stat_check:
                    self.sheet.highlight_rows([row_idx], bg="#fee2e2", fg="#b91c1c", redraw=False)
                elif "REWORK" in stat_check:
                    self.sheet.highlight_rows([row_idx], bg="#ffedd5", fg="#c2410c", redraw=False)
                else:
                    # Fallback or UNKNOWN
                    if mismatch:
                        self.sheet.highlight_rows([row_idx], bg="#fee2e2", fg="#b91c1c", redraw=False) # Red if mismatch
                    else:
                        self.sheet.highlight_rows([row_idx], bg="#fef3c7", fg="#b45309", redraw=False) # Amber otherwise

                self.sheet.see(row_idx, 0)
                try:
                    self.sheet.deselect("all")
                except Exception:
                    pass

            else:
                tag = "mismatch" if mismatch else ("evenrow" if self.serial_no % 2 == 0 else "oddrow")
                self.table.insert("", "end", values=display_values, tags=(tag,))
                self.table.yview_moveto(1)

            # bookkeeping
            self.rows.append(display_values)

            # Save JSON every 100 rows in background thread (was every 10 rows, on main thread)
            if self.serial_no % 100 == 0:
                threading.Thread(target=self.save_to_file, daemon=True).start()
                
            if hasattr(self, "resize_sheet"):
                self.resize_sheet()

            # Queue DB write — non-blocking, handled by _db_writer_loop background thread
            self.append_to_all_data(parsed_tuple, customer_name)

        except Exception as e:
            print("Add error:", e)


    def destroy(self):
        try:
            self.app.data_manager.unsubscribe(self)
        except Exception:
            pass
        # Shutdown background DB writer thread gracefully
        try:
            self._db_write_queue.put(None)  # None = shutdown signal
        except Exception:
            pass
        super().destroy()

#===========================================================
#---------------------REPORT PAGE---------------------------
#===========================================================
import json
import datetime
import threading
import tkinter as tk
from tkinter import ttk, messagebox

import customtkinter as ctk

# tksheet and tkcalendar as module-level imports to avoid local shadowing issues.
try:
    from tksheet import Sheet
except Exception:
    Sheet = None

try:
    from tkcalendar import Calendar  # module-level variable used by open_calendar_popup()
except Exception:
    Calendar = None

# Paste-replace your existing ReportPage class with this (uses airgauge_component_config.json)
# UI styled to exactly match the purple glassmorphism HTML reference design

# ─── DESIGN TOKENS (matching HTML reference exactly) ────────────────────────
# Background gradient: #f5f3ff → #f1f5f9 → #fae8ff  (lavender/purple tint)
# Glass panel bg:      rgba(253, 244, 255, 0.55) → Python: "#fdf4ff" with transparency sim
# Glass border:        rgba(167, 139, 250, 0.4)  → "#a78bfa" tint
# Primary accent:      #7c3aed  (violet)
# Secondary accent:    #4f46e5  (indigo)
# Text primary:        #0f172a
# Text secondary:      #1e293b
# Text muted:          #64748b
# Pass badge:          #047857 on rgba(16,185,129,0.1) with #10b981 border
# Fail badge:          #b91c1c on rgba(239,68,68,0.1)
# S.No badge:          #6366f1 on rgba(99,102,241,0.1)
# Font:                Segoe UI (Inter fallback)
# ────────────────────────────────────────────────────────────────────────────

class ModernSearchComboBox(ctk.CTkFrame):
    def __init__(self, parent, variable, values, height=32, command=None, state="normal", **kwargs):
        super().__init__(parent, fg_color="#ffffff", border_color="#cbd5e1", border_width=1, corner_radius=12, height=height, cursor="hand2", **kwargs)
        self.pack_propagate(False)
        self.variable = variable
        self._dropdown_values = list(values)
        self.command = command
        self._is_open = False
        self._dropdown_window = None

        self.arrow = ctk.CTkLabel(self, text="▼", font=("Segoe UI", 10), text_color="#64748b", width=16)
        self.arrow.pack(side="right", padx=(0, 6))

        self._entry = tk.Entry(
            self,
            textvariable=self.variable,
            relief="flat",
            bd=0,
            bg="white",
            fg="#1e293b",
            font=("Segoe UI", 12),
            insertbackground="#475569",
            state=state,
            readonlybackground="white"
        )
        self._entry.pack(side="left", fill="both", expand=True, padx=(8, 2), pady=4)
        
        for w in (self, self.arrow):
            w.bind("<Button-1>", self.toggle_dropdown)
            w.bind("<Enter>", lambda e: self.configure(border_color="#94a3b8") if not self._is_open else None)
            w.bind("<Leave>", lambda e: self.configure(border_color="#cbd5e1") if not self._is_open else None)

        if state == "readonly":
            self._entry.bind("<Button-1>", self.toggle_dropdown)
            self._entry.bind("<Enter>", lambda e: self.configure(border_color="#94a3b8") if not self._is_open else None)
            self._entry.bind("<Leave>", lambda e: self.configure(border_color="#cbd5e1") if not self._is_open else None)
        else:
            self._entry.bind("<FocusIn>", lambda e: self.configure(border_color="#94a3b8"))
            self._entry.bind("<FocusOut>", lambda e: self.configure(border_color="#cbd5e1"))

    def set(self, value):
        self.variable.set(value)

    def get(self):
        return self.variable.get()

    def cget(self, key):
        if key == "values":
            return self._dropdown_values
        return super().cget(key)

    def configure(self, **kwargs):
        if "values" in kwargs:
            self._dropdown_values = list(kwargs.pop("values"))
            if self._is_open:
                self.close_dropdown()
                self.open_dropdown()
        if "command" in kwargs:
            self.command = kwargs.pop("command")
        super().configure(**kwargs)

    def toggle_dropdown(self, event=None):
        if self._is_open:
            self.close_dropdown()
        else:
            self.open_dropdown()

    def open_dropdown(self):
        if self._dropdown_window is not None:
            return
        self._is_open = True
        self.configure(border_color="#475569")
        self.arrow.configure(text="▲", text_color="#475569")

        self._dropdown_window = tk.Toplevel(self.winfo_toplevel())
        self._dropdown_window.overrideredirect(True)
        self._dropdown_window.attributes("-topmost", True)
        
        self.overlay = tk.Toplevel(self.winfo_toplevel())
        self.overlay.overrideredirect(True)
        self.overlay.geometry(f"{self.winfo_screenwidth()}x{self.winfo_screenheight()}+0+0")
        self.overlay.attributes("-alpha", 0.01)
        self.overlay.bind("<Button-1>", lambda e: self.close_dropdown())
        self.overlay.lift()
        self._dropdown_window.lift()

        main_win = self.winfo_toplevel()
        def on_app_focus_out(e):
            if str(e.widget) == str(main_win):
                self.after(150, lambda: self.close_dropdown() if self._is_open else None)
        self._focus_out_bind_id = main_win.bind("<FocusOut>", on_app_focus_out, add="+")

        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height() + 4
        
        item_h = 36
        max_items = 6
        h = min(len(self._dropdown_values), max_items) * item_h + 8
        w = self.winfo_width()
        self._dropdown_window.geometry(f"{w}x{h}+{x}+{y}")
        self._dropdown_window.attributes("-transparentcolor", "magenta")
        self._dropdown_window.configure(bg="magenta")

        main_frame = ctk.CTkFrame(self._dropdown_window, fg_color="#ffffff", border_color="#cbd5e1", border_width=1, corner_radius=6)
        main_frame.pack(fill="both", expand=True, padx=0, pady=0)

        canvas = tk.Canvas(main_frame, bg="#ffffff", bd=0, highlightthickness=0)
        canvas.pack(side="left", fill="both", expand=True, padx=2, pady=2)

        inner_frame = tk.Frame(canvas, bg="#ffffff")
        canvas.create_window((0, 0), window=inner_frame, anchor="nw", width=w - 2)

        def on_mousewheel(e):
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
            
        canvas.bind("<MouseWheel>", on_mousewheel)
        inner_frame.bind("<MouseWheel>", on_mousewheel)

        for val in self._dropdown_values:
            btn = tk.Label(inner_frame, text=val, font=("Segoe UI", 12), fg="#1e293b", bg="#ffffff", anchor="w", padx=14, pady=6, cursor="hand2")
            btn.pack(fill="x")
            
            def on_enter(e, b=btn): b.configure(bg="#f1f5f9")
            def on_leave(e, b=btn): b.configure(bg="#ffffff")
            def on_click(e, v=val):
                self.variable.set(v)
                self.close_dropdown()
                if self.command: self.command(v)
                try: self._entry.event_generate("<FocusOut>")
                except: pass

            btn.bind("<Enter>", on_enter)
            btn.bind("<Leave>", on_leave)
            btn.bind("<Button-1>", on_click)
            btn.bind("<MouseWheel>", on_mousewheel)

        inner_frame.update_idletasks()
        canvas.configure(scrollregion=canvas.bbox("all"))

    def close_dropdown(self):
        self._is_open = False
        self.configure(border_color="#cbd5e1")
        self.arrow.configure(text="▼", text_color="#64748b")
        if self._dropdown_window:
            self._dropdown_window.destroy()
            self._dropdown_window = None
        if hasattr(self, 'overlay') and self.overlay:
            self.overlay.destroy()
            self.overlay = None
        if hasattr(self, '_focus_out_bind_id') and self._focus_out_bind_id:
            try:
                self.winfo_toplevel().unbind("<FocusOut>", self._focus_out_bind_id)
            except Exception:
                pass
            self._focus_out_bind_id = None

# ────────────────────────────────────────────────────────────────────────────

class VerticalTimeSelector(tk.Frame):
    def __init__(self, parent, values, current_val, on_select, select_bg="#475569", select_fg="#ffffff", hover_bg="#f1f5f9", font_size=10, show_scrollbar=True):
        super().__init__(parent, bg="#ffffff")
        
        style = ttk.Style()
        style.configure("GreyThin.Vertical.TScrollbar",
                        gripcount=0, troughcolor="#f8fafc", background="#cbd5e1",
                        bordercolor="#f8fafc", arrowcolor="#94a3b8", relief="flat", width=6)
        style.map("GreyThin.Vertical.TScrollbar",
                  background=[("active", "#94a3b8"), ("pressed", "#64748b")])

        self.canvas = tk.Canvas(self, bg="#ffffff", bd=0, highlightthickness=0, width=50, height=160)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview,
                                       style="GreyThin.Vertical.TScrollbar")
        self.scroll_content = tk.Frame(self.canvas, bg="#ffffff")
        
        self.canvas.create_window((0, 0), window=self.scroll_content, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        if show_scrollbar:
            self.scrollbar.pack(side="right", fill="y")
        
        self.labels = {}
        self.selected_label = [None]
        self.selected_val = current_val
        
        def select_item(val):
            self.selected_val = val
            if self.selected_label[0]:
                self.selected_label[0].configure(bg="#ffffff", fg="#1e293b", font=("Segoe UI", font_size))
            lbl = self.labels[val]
            lbl.configure(bg=select_bg, fg=select_fg, font=("Segoe UI", font_size+2, "bold"))
            self.selected_label[0] = lbl
            on_select(val)
            
        for val in values:
            val_str = f"{val:02d}"
            lbl = tk.Label(
                self.scroll_content,
                text=val_str,
                font=("Segoe UI", font_size),
                bg="#ffffff",
                fg="#1e293b",
                cursor="hand2",
                width=4,
                height=1,
                relief="flat"
            )
            lbl.pack(pady=4, padx=2, fill="x")
            self.labels[val] = lbl
            
            def bind_events(l, v):
                l.bind("<Enter>", lambda e: l.configure(bg=hover_bg) if self.selected_label[0] != l else None)
                l.bind("<Leave>", lambda e: l.configure(bg="#ffffff") if self.selected_label[0] != l else None)
                l.bind("<Button-1>", lambda e: select_item(v))
            bind_events(lbl, val)
            
        self.scroll_content.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        
        def on_mousewheel(event):
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            
        self.canvas.bind("<MouseWheel>", on_mousewheel)
        self.scroll_content.bind("<MouseWheel>", on_mousewheel)
        for lbl in self.labels.values():
            lbl.bind("<MouseWheel>", on_mousewheel)
            
        if current_val in self.labels:
            select_item(current_val)
            
            def scroll_to_selected():
                try:
                    self.scroll_content.update_idletasks()
                    content_height = self.scroll_content.winfo_reqheight()
                    if content_height > 0:
                        lbl_y = self.labels[current_val].winfo_y()
                        view_height = 160
                        scroll_to = (lbl_y - view_height / 2) / content_height
                        self.canvas.yview_moveto(max(0.0, min(1.0, scroll_to)))
                except:
                    pass
            self.after(50, scroll_to_selected)

class ReportPage(ctk.CTkFrame):
    """
    Full ReportPage with:
      - background load of JSONL (non blocking)
      - filters (date/time, item, operator, machine, airgauge)
      - fast filter worker thread + debounce
      - calendar popup (tkcalendar) and inline time spinner
      - tksheet or treeview fallback
      - Refresh and Delete buttons (delete requires password every time)
      - exact-file-line deletion by stored file_index
    UI: Purple glassmorphism matching the HTML reference design exactly.
    """
    def __init__(self, parent, app):
        super().__init__(parent, fg_color="transparent")
        self.app = app

        # Configure ttk.Combobox drop-downs with purple accent
        style = ttk.Style()
        try:
            style.configure('TCombobox',
                            fieldbackground='white',
                            background='white',
                            foreground='#1e293b',
                            bordercolor='#a78bfa',
                            arrowcolor='#7c3aed',
                            arrowsize=12,
                            font=("Segoe UI", 11))
            style.map('TCombobox',
                      fieldbackground=[('readonly', 'white')],
                      bordercolor=[('focus', '#7c3aed'), ('hover', '#a78bfa')])
        except Exception as e:
            print("Error styling combobox:", e)

        # Config
        self.AIR_CONFIG_FILE = "airgauge_component_config.json"
        self.DELETE_PASSWORD = "delete@cherry"

        # Filter data sources
        self.items_list = []
        self.operators_list = []
        self.machines_list = []

        # UI vars (defaults = today's date for fresh start so dropdowns stay clean)
        today = datetime.date.today().strftime("%d/%m/%Y")
        self.from_date_var = tk.StringVar(value=today)
        self.from_time_var = tk.StringVar(value="00:00:00")
        self.to_date_var = tk.StringVar(value=today)
        self.to_time_var = tk.StringVar(value="23:59:59")

        self.item_var = tk.StringVar(value="All")
        self.operator_var = tk.StringVar(value="All")
        self.machine_var = tk.StringVar(value="All")
        self.airgauge_var = tk.StringVar(value="All")
        self.channel_var = tk.StringVar(value="All")
        self.drawing_var = tk.StringVar(value="All")
        self.customer_var = tk.StringVar(value="All")

        # Internal state
        self.all_data_rows = []
        self._current_visible = []
        self._visible_file_indices = []

        self._suspend_auto_filter = False
        self._load_thread = None
        self._filter_thread = None

        # Table/backing widgets
        self.sheet = None
        self.use_tksheet = Sheet is not None
        self.tree = None

        # Debounce/filter tokens
        self._filter_job = None
        self._filter_debounce_ms = 200
        self._filter_token = 0

        # Loading UI
        self.loading_label = None
        self.loading_overlay = None

        # Build UI
        self._load_filter_data_files()
        self._build_header()
        self._build_filter_grid()
        self._build_table_area()
        self._wire_traces_and_bindings()
        self._create_loading_overlay()

        self.data_loaded = False
        self._load_token = 0
        self._load_thread = None

        self._restore_filter_state()
        self.after(500, lambda: self._schedule_filter(immediate=True))

    def _disable_entry_selection(self, entry_widget):
        """Disables selection highlighting and keyboard/mouse selection actions for a tk.Entry or CTkEntry."""
        try:
            bg_color = entry_widget.cget("bg") if hasattr(entry_widget, "cget") else "white"
            fg_color = entry_widget.cget("fg") if hasattr(entry_widget, "cget") else "#1e293b"
            entry_widget.configure(selectbackground=bg_color, selectforeground=fg_color)
        except Exception:
            try:
                entry_widget.configure(selectbackground="white", selectforeground="#1e293b")
            except Exception:
                pass

        for event in (
            "<B1-Motion>",
            "<Double-1>",
            "<Triple-1>",
            "<Control-Key-a>",
            "<Control-Key-A>",
            "<Control-a>",
            "<Control-A>",
            "<Shift-Left>",
            "<Shift-Right>",
            "<Shift-Home>",
            "<Shift-End>"
        ):
            try:
                entry_widget.bind(event, lambda e: "break")
            except Exception:
                pass

    def on_window_resized(self):
        try:
            if self.use_tksheet and self.sheet:
                self.sheet.refresh()
        except:
            pass

    # ─────────────────────────────────────────────────────────────────────────
    # Utilities to load config files
    # ─────────────────────────────────────────────────────────────────────────
    def _load_filter_data_files(self):
        try:
            conn1 = sqlite3.connect(data_path("items.db"))
            conn1.row_factory = sqlite3.Row
            c1 = conn1.cursor()
            c1.execute("SELECT code, name FROM items")
            self.items_list = [dict(r) for r in c1.fetchall()]
            conn1.close()
        except Exception: self.items_list = []

        try:
            conn2 = sqlite3.connect(data_path("employee_master.db"))
            conn2.row_factory = sqlite3.Row
            c2 = conn2.cursor()
            c2.execute("SELECT id, name, description, phone FROM employee_master")
            self.operators_list = [dict(r) for r in c2.fetchall()]
            conn2.close()
        except Exception: self.operators_list = []

        try:
            conn3 = sqlite3.connect(data_path("machine_master.db"))
            conn3.row_factory = sqlite3.Row
            c3 = conn3.cursor()
            c3.execute("SELECT code, name, description FROM machine_master")
            self.machines_list = [dict(r) for r in c3.fetchall()]
            conn3.close()
        except Exception: self.machines_list = []

    def _load_airgauge_ids(self):
        try:
            conn = sqlite3.connect(data_path("component_setup.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT airgauge_id FROM component_setup")
            ids = [f"AG{r[0]}" for r in cursor.fetchall()]
            conn.close()
            return ["All"] + sorted(list(set(ids)))
        except Exception:
            return ["All"]

    def _load_channels_for_airgauge(self, airgauge_id):
        out = []
        if airgauge_id in ("", "All"):
            return ["CH1"]
        try:
            conn = sqlite3.connect(data_path("component_setup.db"))
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT channel FROM component_setup WHERE airgauge_id=?", (str(airgauge_id).strip(),))
            out = [str(r[0]).strip() for r in cursor.fetchall()]
            conn.close()
        except Exception:
            pass
        seen = set()
        final = []
        for v in out:
            if v not in seen:
                final.append(v)
                seen.add(v)
        def natural_keys(text):
            import re
            c = re.findall(r'\d+', text)
            return int(c[0]) if c else 0
        final.sort(key=natural_keys)
        if not final:
            final = ["CH1"]
        return final

    # ─────────────────────────────────────────────────────────────────────────
    # HEADER — matches HTML reference: white strip, title left, buttons right
    # ─────────────────────────────────────────────────────────────────────────
    def _build_header(self):
        # Page background: white instead of light blue/purple
        self.configure(fg_color="#ffffff")

        # Full-width white header bar
        header_strip = ctk.CTkFrame(
            self,
            fg_color="#ffffff",
            corner_radius=0,
            border_width=0
        )
        header_strip.pack(fill="x")

        inner = ctk.CTkFrame(header_strip, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=(18, 16))

        # ── Left: Title block ─────────────────────────────────────────────
        title_container = ctk.CTkFrame(inner, fg_color="transparent")
        title_container.pack(side="left", fill="y", anchor="center")

        ctk.CTkLabel(
            title_container,
            text="Analytics & Inspection Report",
            font=("Segoe UI", 24, "bold"),
            text_color="#0f172a",      # --text-primary from design tokens
            anchor="w"
        ).pack(anchor="w", expand=True)

        # ── Right: Action buttons (Excel / PDF / Delete) ──────────────────
        btn_container = ctk.CTkFrame(inner, fg_color="transparent")
        btn_container.pack(side="right", fill="y", anchor="center")

        # Export Excel — green accent
        self.excel_btn = ctk.CTkButton(
            btn_container,
            text="📊 Export Excel",
            text_color="#047857",
            fg_color="#ffffff",
            hover_color="#f0fdf4",
            border_width=1,
            border_color="#10b981",
            height=38,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=lambda: self.export_data("excel")
        )
        self.excel_btn.pack(side="left", padx=4)

        # Export PDF — red accent
        self.pdf_btn = ctk.CTkButton(
            btn_container,
            text="📄 Export PDF",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=38,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=lambda: self.export_data("pdf")
        )
        self.pdf_btn.pack(side="left", padx=4)

        # Delete — red accent
        del_btn = ctk.CTkButton(
            btn_container,
            text="🗑️ Delete Selected",
            text_color="#dc2626",
            fg_color="#ffffff",
            hover_color="#fef2f2",
            border_width=1,
            border_color="#f87171",
            height=38,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self._on_delete_clicked
        )
        del_btn.pack(side="left", padx=4)

    def _load_logo_base64(self):
        import os, base64, sys
        try:
            if getattr(sys, 'frozen', False):
                base_dir = sys._MEIPASS
            else:
                base_dir = os.path.dirname(os.path.abspath(__file__))
            logo_path = os.path.join(base_dir, "images", "cherry.png")
            with open(logo_path, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8")
        except Exception as e:
            print("Logo load error:", e)
            return ""

    def export_data(self, fmt=None):
        """
        Generate strict professional PDF or Excel exports.
        fmt: "pdf", "excel", or None (both)
        Exports only visible/filtered data.
        Prompts user to select save path via dialog; auto-opens file after save.
        """
        try:
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

            from tkinter import filedialog
            if fmt == "pdf":
                pdf_path = filedialog.asksaveasfilename(
                    title="Save PDF Report As",
                    initialfile=f"SPC_Report_{timestamp}.pdf",
                    defaultextension=".pdf",
                    filetypes=[("PDF File", "*.pdf")]
                )
                if not pdf_path:
                    return
                xlsx_path = None
            elif fmt == "excel":
                xlsx_path = filedialog.asksaveasfilename(
                    title="Save Excel Report As",
                    initialfile=f"SPC_Report_{timestamp}.xlsx",
                    defaultextension=".xlsx",
                    filetypes=[("Excel File", "*.xlsx")]
                )
                if not xlsx_path:
                    return
                pdf_path = None
            else:
                pdf_path = filedialog.asksaveasfilename(
                    title="Save PDF Report As",
                    initialfile=f"SPC_Report_{timestamp}.pdf",
                    defaultextension=".pdf",
                    filetypes=[("PDF File", "*.pdf")]
                )
                if not pdf_path:
                    return
                xlsx_path = filedialog.asksaveasfilename(
                    title="Save Excel Report As",
                    initialfile=f"SPC_Report_{timestamp}.xlsx",
                    defaultextension=".xlsx",
                    filetypes=[("Excel File", "*.xlsx")]
                )
                if not xlsx_path:
                    return

            header_cols = [
                "S.No", "Time & Shift", "Date", "Reading", "Offset", "Status",
                "AirGauge ID", "Channel", "Drawing", "User",
                "CompID", "Item", "CNC ID", "Customer"
            ]

            rows = []
            try:
                source = getattr(self, "_current_visible", [])
                for i, (r, fi) in enumerate(source):
                    new_r = [i + 1]
                    for idx in range(1, 13):
                        val = r[idx] if idx < len(r) else ""
                        new_r.append(str(val).replace("\u200b", ""))
                    new_r.append(str(r[13]).replace("\u200b", "") if len(r) > 13 else "")
                    rows.append(new_r)
            except Exception as e:
                print("Data gather error:", e)

            if not rows:
                messagebox.showwarning("Export", "No data available to export.")
                self._set_loading_state(False)
                return

            self._set_loading_state(True)

            f_from = f"{self.from_date_var.get()} {self.from_time_var.get()}"
            f_to   = f"{self.to_date_var.get()} {self.to_time_var.get()}"
            f_ag   = self.airgauge_var.get()
            f_ch   = self.channel_var.get()
            f_item = self.item_var.get()
            f_draw = self.drawing_var.get()
            f_op   = self.operator_var.get()
            f_IP   = self.machine_var.get()
            f_cust = self.customer_var.get()

            if (fmt == "excel" or fmt is None) and openpyxl:
                wb = openpyxl.Workbook()
                ws = wb.active
                ws.title = "SPC Report"
                bold_font = Font(bold=True)
                header_font = Font(bold=True, color="FFFFFF")
                fill_header = PatternFill(start_color="7C3AED", end_color="7C3AED", fill_type="solid")
                center_align = Alignment(horizontal="center", vertical="center")
                thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))

                ws.merge_cells('A1:N1')
                ws['A1'] = "SPC INSPECTION REPORT"
                ws['A1'].font = Font(bold=True, size=14, color="7C3AED")
                ws['A1'].alignment = center_align

                ws['A2'] = "Date Range:";  ws['B2'] = f"{f_from} to {f_to}"
                ws['D2'] = "AirGauge:";   ws['E2'] = f"{f_ag}"
                ws['F2'] = "Channel:";    ws['G2'] = f"{f_ch}"
                ws['H2'] = "Item:";       ws['I2'] = f"{f_item}"
                ws['A3'] = "Operator:";   ws['B3'] = f"{f_op}"
                ws['D3'] = "Machine:";    ws['E3'] = f"{f_IP}"
                ws['F3'] = "Customer:";   ws['G3'] = f"{f_cust}"
                ws['H3'] = "Drawing:";    ws['I3'] = f"{f_draw}"

                for cell in ['A2','D2','F2','H2', 'A3','D3','F3','H3']:
                    ws[cell].font = bold_font

                ws.append([])
                ws.append(header_cols)

                for col_num, val in enumerate(header_cols, 1):
                    cell = ws.cell(row=5, column=col_num)
                    cell.font = header_font
                    cell.fill = fill_header
                    cell.alignment = center_align
                    cell.border = thin_border

                for r_data in rows:
                    ws.append(r_data)
                    for col_num in range(1, len(r_data) + 1):
                        cell = ws.cell(row=ws.max_row, column=col_num)
                        cell.border = thin_border
                        cell.alignment = center_align

                from openpyxl.utils import get_column_letter
                for i, col_cells in enumerate(ws.columns, 1):
                    max_length = 0
                    col_letter = get_column_letter(i)
                    for cell in col_cells:
                        try:
                            if hasattr(cell, 'value') and cell.value:
                                s_val = str(cell.value)
                                if len(s_val) > max_length:
                                    max_length = len(s_val)
                        except:
                            pass
                    ws.column_dimensions[col_letter].width = max_length + 2

                wb.save(xlsx_path)

            if (fmt == "pdf" or fmt is None) and 'SimpleDocTemplate' in globals():
                doc = SimpleDocTemplate(pdf_path, pagesize=landscape(A4),
                                        rightMargin=10*mm, leftMargin=10*mm,
                                        topMargin=18*mm, bottomMargin=10*mm)
                elements = []
                styles = getSampleStyleSheet()

                _logo_path = resource_path(os.path.join("settings", "cherry_full_logo.png"))

                def _draw_page_header(canvas_obj, doc_obj):
                    canvas_obj.saveState()
                    try:
                        from reportlab.lib.utils import ImageReader
                        logo_img = ImageReader(_logo_path)
                        ph = landscape(A4)[1]
                        canvas_obj.drawImage(logo_img, 10*mm, ph - 16*mm,
                                             width=44*mm, height=12*mm,
                                             preserveAspectRatio=True, mask='auto')
                    except Exception:
                        pass
                    canvas_obj.restoreState()

                title_style = ParagraphStyle('Title', parent=styles['Heading1'],
                                             alignment=1,
                                             textColor=colors.HexColor("#7C3AED"))
                elements.append(Paragraph("SPC Inspection Report", title_style))
                elements.append(Spacer(1, 4*mm))

                ag_ch = f"{f_ag}  /  CH: {f_ch}"
                lbl_style = ParagraphStyle('lbl', fontName='Helvetica-Bold',
                                           fontSize=8, textColor=colors.white)
                val_style = ParagraphStyle('val', fontName='Helvetica', fontSize=8)
                def L(text): return Paragraph(text, lbl_style)
                def V(text): return Paragraph(str(text), val_style)

                filter_data = [
                    [L("Date Time (from):"), V(f_from),  L("Item:"),     V(f_item),
                     L("AirGauge ID:"),      V(ag_ch),   L("Drawing:"),  V(f_draw)],
                    [L("Date Time (to):"),   V(f_to),    L("Operator:"), V(f_op),
                     L("Machine ID:"),       V(f_IP),    L("Customer:"), V(f_cust)],
                ]

                page_w = landscape(A4)[0] - 20*mm
                lbl_w = page_w * 0.10
                val_w = page_w * 0.15
                col_widths = [lbl_w, val_w, lbl_w, val_w, lbl_w, val_w, lbl_w, val_w]
                f_table = Table(filter_data, colWidths=col_widths)
                f_table.setStyle(TableStyle([
                    ('GRID',          (0, 0), (-1, -1), 0.4, colors.lightgrey),
                    ('BACKGROUND',    (0, 0), (-1, -1), colors.whitesmoke),
                    ('BACKGROUND',    (0, 0), (0, -1),  colors.HexColor("#7C3AED")),
                    ('BACKGROUND',    (2, 0), (2, -1),  colors.HexColor("#7C3AED")),
                    ('BACKGROUND',    (4, 0), (4, -1),  colors.HexColor("#7C3AED")),
                    ('BACKGROUND',    (6, 0), (6, -1),  colors.HexColor("#7C3AED")),
                    ('FONTSIZE',      (0, 0), (-1, -1), 8),
                    ('TOPPADDING',    (0, 0), (-1, -1), 5),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                    ('LEFTPADDING',   (0, 0), (-1, -1), 6),
                    ('RIGHTPADDING',  (0, 0), (-1, -1), 4),
                    ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
                ]))
                elements.append(f_table)
                elements.append(Spacer(1, 5*mm))

                table_data = [header_cols] + rows
                t_col_w = page_w / 14.0
                t = Table(table_data, colWidths=[t_col_w]*14, repeatRows=1)
                t.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#7C3AED")),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                    ('FONTSIZE', (0, 1), (-1, -1), 7),
                    ('valign', (0, 0), (-1, -1), 'MIDDLE'),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.whitesmoke])
                ]))
                elements.append(t)
                doc.build(elements, onFirstPage=_draw_page_header, onLaterPages=_draw_page_header)

            self._set_loading_state(False)

            opened = []
            try:
                if xlsx_path and os.path.exists(xlsx_path):
                    os.startfile(xlsx_path)
                    opened.append(os.path.basename(xlsx_path))
            except Exception:
                pass
            try:
                if pdf_path and os.path.exists(pdf_path):
                    os.startfile(pdf_path)
                    opened.append(os.path.basename(pdf_path))
            except Exception:
                pass

            if opened:
                messagebox.showinfo("Export Successful", f"Saved & opened:\n" + "\n".join(opened))
            else:
                messagebox.showinfo("Export Successful", "Files exported successfully.")

        except Exception as e:
            self._set_loading_state(False)
            messagebox.showerror("Export Error", f"Failed to export: {str(e)}")

    # ─────────────────────────────────────────────────────────────────────────
    # FILTER GRID — Glass panel: "🔍 Filter & Sort Parameters"
    # Matches HTML: glass-panel, label-text (uppercase, #64748b),
    # glass-select style inputs, btn-secondary + btn-primary
    # ─────────────────────────────────────────────────────────────────────────
    def _build_filter_grid(self):
        # Outer ambient-glow-simulating shadow wrapper
        self.filter_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",   # lavender tint — ambient glow simulation
            corner_radius=26
        )
        self.filter_shadow.pack(fill="x", padx=20, pady=(14, 8))

        # Glass panel — matching the light grey theme
        self.filter_card = ctk.CTkFrame(
            self.filter_shadow,
            fg_color="#f8fafc",   # light grey bg
            corner_radius=24,
            border_width=1,
            border_color="#cbd5e1"   # grey border
        )
        self.filter_card.pack(fill="both", expand=True, padx=(1, 3), pady=(1, 3))

        # Card header
        card_hdr = ctk.CTkFrame(self.filter_card, fg_color="transparent")
        card_hdr.pack(fill="x", padx=22, pady=(10, 6))

        ctk.CTkLabel(
            card_hdr,
            text="🔍  Filter & Sort Parameters",
            font=("Segoe UI", 16, "bold"),
            text_color="#1e293b",
            anchor="w"
        ).pack(anchor="w")

        # Thin divider — rgba(167,139,250,0.25)
        ctk.CTkFrame(
            self.filter_card,
            fg_color="#ddd6fe",
            height=1,
            corner_radius=0
        ).pack(fill="x", padx=0)

        # Grid container
        grid_frame = ctk.CTkFrame(self.filter_card, fg_color="transparent")
        grid_frame.pack(fill="x", padx=22, pady=(10, 0))

        for col in range(4):
            grid_frame.grid_columnconfigure(col, weight=1, uniform="filter_grid")

        def make_label(parent, text):
            """Uppercase small label — matches .label-text in HTML ref."""
            ctk.CTkLabel(
                parent,
                text=text.upper(),
                font=("Segoe UI", 10, "bold"),
                text_color="#64748b",   # --text-muted
                anchor="w"
            ).pack(anchor="w", pady=(0, 5))

        def get_cell(row, col, padx=(0, 14)):
            cell = ctk.CTkFrame(grid_frame, fg_color="transparent")
            cell.grid(row=row, column=col, sticky="nsew", padx=padx, pady=(0, 8))
            return cell

        # ── ROW 1 ────────────────────────────────────────────────────────────
        c00 = get_cell(0, 0)
        make_label(c00, "From Date & Time")
        self.from_date_entry, self.from_time_spinner = self._add_date_time_widget(
            c00, self.from_date_var, self.from_time_var)

        c01 = get_cell(0, 1)
        make_label(c01, "To Date & Time")
        self.to_date_entry, self.to_time_spinner = self._add_date_time_widget(
            c01, self.to_date_var, self.to_time_var)

        c02 = get_cell(0, 2)
        make_label(c02, "Item ID / Name")
        self.item_combo = self._create_glass_combobox(
            c02, self.item_var,
            self._items_display_list())

        c03 = get_cell(0, 3, padx=(0, 0))
        make_label(c03, "AirGauge ID / Channel")
        self.airgauge_combo = self._create_glass_combobox(
            c03, self.airgauge_var,
            ["All"])
        self.airgauge_combo._base_values = ["All"]

        # ── ROW 2 ────────────────────────────────────────────────────────────
        c10 = get_cell(1, 0)
        make_label(c10, "Drawing Value")
        self.drawing_combo = self._create_glass_combobox(
            c10, self.drawing_var,
            ["All"])

        c11 = get_cell(1, 1)
        make_label(c11, "Operator Name")
        self.operator_combo = self._create_glass_combobox(
            c11, self.operator_var,
            self._operators_display_list())

        c12 = get_cell(1, 2)
        make_label(c12, "Machine ID")
        self.machine_combo = self._create_glass_combobox(
            c12, self.machine_var,
            self._machines_display_list())

        c13 = get_cell(1, 3, padx=(0, 0))
        make_label(c13, "Customer")
        self.customer_combo = self._create_glass_combobox(
            c13, self.customer_var,
            ["All"])

        # ── Action buttons row ────────────────────────────────────────────────
        # Thin divider above buttons
        ctk.CTkFrame(
            self.filter_card,
            fg_color="#ddd6fe",
            height=1,
            corner_radius=0
        ).pack(fill="x")

        actions_bar = ctk.CTkFrame(self.filter_card, fg_color="transparent")
        actions_bar.pack(fill="x", padx=22, pady=(8, 12))

        buttons_wrapper = ctk.CTkFrame(actions_bar, fg_color="transparent")
        buttons_wrapper.pack(side="right")

        # Refresh Sort — btn-secondary style: white glass + violet border
        self.ref_btn = ctk.CTkButton(
            buttons_wrapper,
            text="🔄  Refresh Sort",
            text_color="#000000",
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            border_width=1,
            border_color="#000000",
            height=32,
            width=148,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.refresh_table_data
        )
        self.ref_btn.pack(side="left", padx=(0, 8))

        # Analyze Data — btn-primary style: slate grey
        self.analyze_btn = ctk.CTkButton(
            buttons_wrapper,
            text="🔍  Analyze Data",
            text_color="#ffffff",
            fg_color="#475569",
            hover_color="#334155",
            height=32,
            width=158,
            corner_radius=12,
            font=("Segoe UI", 13, "bold"),
            command=self.open_analyze_page
        )
        self.analyze_btn.pack(side="left")

    # ─────────────────────────────────────────────────────────────────────────
    # Glass combobox — matches .glass-select from HTML ref
    # White bg, #a78bfa border, #7c3aed focus, #1e293b text
    # ─────────────────────────────────────────────────────────────────────────
    def _create_glass_combobox(self, parent_cell, tk_var, options_list, pack=True):
        combo = ModernSearchComboBox(
            parent_cell,
            variable=tk_var,
            values=options_list,
            height=32
        )
        if pack:
            combo.pack(fill="x", pady=(2, 4))

        combo._base_values = list(options_list)

        def on_keyrelease(e):
            if e.keysym in ('Up', 'Down', 'Return', 'Escape', 'Tab'):
                return
            typed = combo.get()
            typed_lower = typed.strip().lower()
            if typed_lower:
                filtered = [v for v in combo._base_values if typed_lower in v.lower()]
            else:
                filtered = combo._base_values
            if "All" not in filtered:
                filtered = ["All"] + filtered
            try:
                combo.configure(values=filtered)
                combo.set(typed)
                if hasattr(combo, "_entry") and combo._entry:
                    combo._entry.icursor("end")
                if not combo._is_open:
                    combo.open_dropdown()
            except Exception:
                pass

        def on_select(event=None):
            val = combo.get().strip() or "All"
            tk_var.set(val)
            self._schedule_filter()

        combo.configure(command=lambda v: on_select())

        if hasattr(combo, "_entry") and combo._entry:
            combo._entry.bind("<KeyRelease>", on_keyrelease)
            combo._entry.bind("<FocusIn>",  lambda e: combo.configure(border_color="#94a3b8"))
            combo._entry.bind("<FocusOut>", lambda e: [combo.configure(border_color="#cbd5e1"), on_select()])

        return combo

    # Kept for backward compatibility — routes to glass variant
    def _create_searchable_combobox_new(self, parent_cell, tk_var, options_list, pack=True):
        return self._create_glass_combobox(parent_cell, tk_var, options_list, pack)

    # ─────────────────────────────────────────────────────────────────────────
    # Date-time widget — glass-input style
    # ─────────────────────────────────────────────────────────────────────────
    def _add_date_time_widget(self, parent, date_var, time_var):
        body = ctk.CTkFrame(parent, fg_color="transparent")
        body.pack(fill="x", pady=(2, 4))
        body.grid_columnconfigure(0, weight=1)

        # Outer wrapper — glass-input look: white bg, #cbd5e1 border, radius 12
        date_wrap = ctk.CTkFrame(
            body,
            fg_color="#ffffff",
            corner_radius=12,
            border_width=1,
            border_color="#cbd5e1",
            height=32
        )
        date_wrap.grid(row=0, column=0, sticky="nsew")
        date_wrap.pack_propagate(False)

        combined_var = tk.StringVar(value=f"{date_var.get()} {time_var.get()[:5]}")

        def on_combined_change(*args):
            val = combined_var.get().strip()
            if not val:
                if date_var.get() != "":
                    date_var.set("")
                if time_var.get() != "":
                    time_var.set("")
                return
            parts = val.split(" ")
            if len(parts) >= 1:
                if date_var.get() != parts[0]:
                    date_var.set(parts[0])
            if len(parts) >= 2:
                new_t = parts[1] + ":00"
                if time_var.get() != new_t:
                    time_var.set(new_t)

        combined_var.trace_add("write", on_combined_change)

        def on_date_change(*args):
            d_val = date_var.get().strip()
            if not d_val:
                if combined_var.get() != "":
                    combined_var.set("")
                return
            current_date = combined_var.get().split(" ")[0] if " " in combined_var.get() else combined_var.get()
            if current_date != d_val:
                t_val = time_var.get()[:5].strip()
                new_combined = f"{d_val} {t_val}".strip()
                if combined_var.get() != new_combined:
                    combined_var.set(new_combined)

        date_var.trace_add("write", on_date_change)

        def on_time_change(*args):
            try:
                d_val = date_var.get().strip()
                t_val = time_var.get()[:5].strip()
                if not d_val:
                    if combined_var.get() != "":
                        combined_var.set("")
                    return
                parts = combined_var.get().split(" ")
                current_time = parts[1] if len(parts) > 1 else ""
                if current_time != t_val:
                    new_combined = f"{d_val} {t_val}".strip()
                    if combined_var.get() != new_combined:
                        combined_var.set(new_combined)
            except:
                pass

        time_var.trace_add("write", on_time_change)

        entry = tk.Entry(
            date_wrap,
            textvariable=combined_var,
            relief="flat",
            bd=0,
            bg="white",
            fg="#1e293b",
            font=("Segoe UI", 12),
            insertbackground="#475569",
            state="normal"
        )
        self._disable_entry_selection(entry)
        entry.pack(side="left", fill="both", expand=True, padx=(12, 4), pady=4)

        cal_btn = ctk.CTkLabel(
            date_wrap,
            text="📅",
            font=("Segoe UI", 13),
            text_color="#94a3b8",
            cursor="hand2"
        )
        cal_btn.pack(side="right", padx=(0, 10))

        def on_focus_in(e):
            date_wrap.configure(border_color="#94a3b8")

        def on_focus_out(e):
            date_wrap.configure(border_color="#cbd5e1")

        entry.bind("<FocusIn>", on_focus_in)
        entry.bind("<FocusOut>", on_focus_out)

        if Calendar is not None:
            cal_btn.bind("<Button-1>", lambda e: self.open_calendar_popup(date_wrap, date_var, time_var))

        return entry, None

    def _create_time_spinner_new(self, parent, time_var):
        # Delegates to the new glass spinner
        return self._create_time_spinner(parent, time_var)

    def _create_time_spinner(self, parent, time_var):
        outer = ctk.CTkFrame(
            parent,
            corner_radius=12,
            border_width=1,
            border_color="#cbd5e1",
            fg_color="white",
            height=40
        )
        outer.grid_columnconfigure(0, weight=1)
        outer.grid_columnconfigure(1, weight=0)
        outer.pack_propagate(False)

        display = ctk.CTkFrame(outer, corner_radius=0, border_width=0, fg_color="white")
        display.grid(row=0, column=0, sticky="nsew", padx=(0, 3))
        display.grid_columnconfigure(0, weight=1, uniform="time_col")
        display.grid_columnconfigure(1, weight=0)
        display.grid_columnconfigure(2, weight=1, uniform="time_col")
        display.grid_columnconfigure(3, weight=0)
        display.grid_columnconfigure(4, weight=1, uniform="time_col")

        def parse_time(s):
            try:
                p = s.split(":")
                hh = int(p[0]) if p and p[0] else 0
                mm = int(p[1]) if len(p) > 1 and p[1] else 0
                ss = int(p[2]) if len(p) > 2 and p[2] else 0
            except Exception:
                hh, mm, ss = 0, 0, 0
            hh %= 24; mm %= 60; ss %= 60
            return hh, mm, ss

        hh_val, mm_val, ss_val = parse_time(time_var.get())
        NORMAL_BG = "white"; SELECT_BG = "#475569"; NORMAL_TEXT = "#1e293b"; SELECT_TEXT = "white"
        LABEL_FONT = ("Segoe UI", 10, "bold"); COLON_FONT = ("Segoe UI", 10)

        hh_lbl = ctk.CTkLabel(display, text=f"{hh_val:02d}", font=LABEL_FONT, text_color=NORMAL_TEXT,
                               fg_color=NORMAL_BG, corner_radius=6, anchor="center", width=32)
        hh_lbl.grid(row=0, column=0, sticky="nsew", padx=1, pady=3)
        colon1 = ctk.CTkLabel(display, text=":", font=COLON_FONT, text_color="#64748b")
        colon1.grid(row=0, column=1, sticky="nsew")
        mm_lbl = ctk.CTkLabel(display, text=f"{mm_val:02d}", font=LABEL_FONT, text_color=NORMAL_TEXT,
                               fg_color=NORMAL_BG, corner_radius=6, anchor="center", width=32)
        mm_lbl.grid(row=0, column=2, sticky="nsew", padx=1, pady=3)
        colon2 = ctk.CTkLabel(display, text=":", font=COLON_FONT, text_color="#64748b")
        colon2.grid(row=0, column=3, sticky="nsew")
        ss_lbl = ctk.CTkLabel(display, text=f"{ss_val:02d}", font=LABEL_FONT, text_color=NORMAL_TEXT,
                               fg_color=NORMAL_BG, corner_radius=6, anchor="center", width=32)
        ss_lbl.grid(row=0, column=4, sticky="nsew", padx=1, pady=3)

        arrow_frame = ctk.CTkFrame(outer, corner_radius=0, border_width=0, fg_color="white")
        arrow_frame.grid(row=0, column=1, sticky="ns")

        up_btn = ModernButton(arrow_frame, text="▲", width=20, height=12,
                              fg_color="#ffffff", text_color="#475569",
                              hover_color="#f1f5f9", hover=False, corner_radius=4,
                              command=lambda: change_value(1), takefocus=False)
        up_btn.pack(side="top", padx=0, pady=(2, 2))
        down_btn = ModernButton(arrow_frame, text="▼", width=20, height=12,
                                fg_color="#ffffff", text_color="#475569",
                                hover_color="#f1f5f9", hover=False, corner_radius=4,
                                command=lambda: change_value(-1), takefocus=False)
        down_btn.pack(side="top", padx=0, pady=(0, 2))

        selected = {"field": "hour"}
        typed_buffer = []

        def update_visual():
            hh_lbl.configure(fg_color=NORMAL_BG, text_color=NORMAL_TEXT)
            mm_lbl.configure(fg_color=NORMAL_BG, text_color=NORMAL_TEXT)
            ss_lbl.configure(fg_color=NORMAL_BG, text_color=NORMAL_TEXT)
            if selected["field"] == "hour":
                hh_lbl.configure(fg_color=SELECT_BG, text_color=SELECT_TEXT)
            elif selected["field"] == "minute":
                mm_lbl.configure(fg_color=SELECT_BG, text_color=SELECT_TEXT)
            else:
                ss_lbl.configure(fg_color=SELECT_BG, text_color=SELECT_TEXT)

        def select_field(f):
            selected["field"] = f
            typed_buffer.clear()
            update_visual()
            outer.configure(border_color="#475569")
            try:
                root = outer.winfo_toplevel()
                root.focus_set()
            except:
                pass

        hh_lbl.bind("<Button-1>", lambda e: select_field("hour"))
        mm_lbl.bind("<Button-1>", lambda e: select_field("minute"))
        ss_lbl.bind("<Button-1>", lambda e: select_field("second"))

        def write_time(h, m, s):
            hh_lbl.configure(text=f"{h:02d}")
            mm_lbl.configure(text=f"{m:02d}")
            ss_lbl.configure(text=f"{s:02d}")
            time_var.set(f"{h:02d}:{m:02d}:{s:02d}")
            self._schedule_filter()

        def change_value(delta):
            nonlocal hh_val, mm_val, ss_val
            typed_buffer.clear()
            if selected["field"] == "hour": hh_val = (hh_val + delta) % 24
            elif selected["field"] == "minute": mm_val = (mm_val + delta) % 60
            else: ss_val = (ss_val + delta) % 60
            write_time(hh_val, mm_val, ss_val)

        def on_wheel(e):
            change_value(1 if e.delta > 0 else -1)

        for w in [outer, hh_lbl, mm_lbl, ss_lbl, up_btn, down_btn, arrow_frame, colon1, colon2]:
            try: w.bind("<MouseWheel>", on_wheel)
            except: pass

        def is_typing_elsewhere():
            try:
                root = outer.winfo_toplevel()
                focused = root.focus_get()
                if focused:
                    cls = focused.winfo_class()
                    if cls in ("Entry", "Text", "TEntry", "TCombobox", "Listbox"):
                        return True
            except: pass
            return False

        def handle_digit(digit):
            if is_typing_elsewhere(): return
            nonlocal hh_val, mm_val, ss_val
            val = int(digit)
            if len(typed_buffer) >= 2: typed_buffer.clear()
            typed_buffer.append(digit)
            if len(typed_buffer) == 1:
                limit = 3 if selected["field"] == "hour" else 6
                if val >= limit:
                    if selected["field"] == "hour": hh_val = val; write_time(hh_val, mm_val, ss_val); select_field("minute")
                    elif selected["field"] == "minute": mm_val = val; write_time(hh_val, mm_val, ss_val); select_field("second")
                    else: ss_val = val; write_time(hh_val, mm_val, ss_val)
                    typed_buffer.clear()
                else:
                    if selected["field"] == "hour": hh_val = val
                    elif selected["field"] == "minute": mm_val = val
                    else: ss_val = val
                    write_time(hh_val, mm_val, ss_val)
            else:
                first = typed_buffer[0]
                combined = int(first + digit)
                if selected["field"] == "hour":
                    hh_val = min(combined, 23); write_time(hh_val, mm_val, ss_val); select_field("minute")
                elif selected["field"] == "minute":
                    mm_val = min(combined, 59); write_time(hh_val, mm_val, ss_val); select_field("second")
                else:
                    ss_val = min(combined, 59); write_time(hh_val, mm_val, ss_val)
                typed_buffer.clear()

        def handle_backspace():
            if is_typing_elsewhere(): return
            nonlocal hh_val, mm_val, ss_val
            if selected["field"] == "hour": hh_val = 0
            elif selected["field"] == "minute": mm_val = 0
            else: ss_val = 0
            typed_buffer.clear()
            write_time(hh_val, mm_val, ss_val)

        def navigate_fields(direction):
            if is_typing_elsewhere(): return
            if direction == -1:
                if selected["field"] == "second": select_field("minute")
                elif selected["field"] == "minute": select_field("hour")
            else:
                if selected["field"] == "hour": select_field("minute")
                elif selected["field"] == "minute": select_field("second")

        def change_value_key(direction):
            if is_typing_elsewhere(): return
            change_value(direction)

        def on_enter(e):
            try:
                root = outer.winfo_toplevel()
                root.bind("<Up>", lambda ev: change_value_key(1))
                root.bind("<Down>", lambda ev: change_value_key(-1))
                root.bind("<Left>", lambda ev: navigate_fields(-1))
                root.bind("<Right>", lambda ev: navigate_fields(1))
                root.bind("<BackSpace>", lambda ev: handle_backspace())
                for digit in "0123456789":
                    root.bind(digit, lambda ev, d=digit: handle_digit(d))
            except: pass

        def on_leave(e):
            outer.configure(border_color="#94a3b8")
            try:
                root = outer.winfo_toplevel()
                root.unbind("<Up>"); root.unbind("<Down>")
                root.unbind("<Left>"); root.unbind("<Right>")
                root.unbind("<BackSpace>")
                for digit in "0123456789": root.unbind(digit)
            except: pass

        outer.bind("<Enter>", on_enter)
        outer.bind("<Leave>", on_leave)
        select_field("hour")
        write_time(hh_val, mm_val, ss_val)
        return outer

    # ─────────────────────────────────────────────────────────────────────────
    # Calendar popup
    # ─────────────────────────────────────────────────────────────────────────
    def open_calendar_popup(self, entry_widget, target_var, time_var=None):
        if Calendar is None:
            return
        try:
            if hasattr(self, "_cal_popup") and self._cal_popup.winfo_exists():
                self._cal_popup.destroy()
            if hasattr(self, "_cal_overlay") and self._cal_overlay.winfo_exists():
                self._cal_overlay.destroy()
        except:
            pass

        root = self.winfo_toplevel()
        overlay = tk.Toplevel(root)
        overlay.overrideredirect(True)
        overlay.geometry(f"{root.winfo_screenwidth()}x{root.winfo_screenheight()}+0+0")
        overlay.attributes("-alpha", 0.01)
        overlay.lift()
        self._cal_overlay = overlay

        popup = tk.Toplevel(root)
        self._cal_popup = popup
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        popup.configure(bg="#ffffff")
        popup_border = tk.Frame(popup, bg="#94a3b8", bd=1)
        popup_border.pack(fill="both", expand=True)
        main_frame = tk.Frame(popup_border, bg="#ffffff")
        main_frame.pack(fill="both", expand=True, padx=2, pady=2)

        def close_all(event=None):
            try: popup.destroy()
            except: pass
            try: overlay.destroy()
            except: pass

        overlay.bind("<Button-1>", close_all)

        x = entry_widget.winfo_rootx()
        y = entry_widget.winfo_rooty() + entry_widget.winfo_height()
        popup.geometry(f"+{x}+{y}")
        popup.lift(overlay)

        cal_frame = tk.Frame(main_frame, bg="#ffffff")
        cal_frame.pack(side="left", fill="both", expand=True)

        try:
            d, m, y_val = target_var.get().split("/")
            d = int(d); m = int(m)
            y_val = int(y_val) if int(y_val) > 50 else 2000 + int(y_val)
        except:
            import datetime
            t = datetime.date.today()
            d, m, y_val = t.day, t.month, t.year

        cal = Calendar(cal_frame, selectmode="day", year=y_val, month=m, day=d,
                       date_pattern="dd/mm/yyyy", showweeknumbers=False,
                       background="white", foreground="black", bordercolor="white",
                       headersbackground="white", headersforeground="black",
                       normalbackground="white", normalforeground="black",
                       weekendbackground="white", weekendforeground="black",
                       selectbackground="#475569", selectforeground="white")
        cal.pack(padx=5, pady=5)

        btn_frame = tk.Frame(cal_frame, bg="#ffffff")
        btn_frame.pack(fill="x", padx=10, pady=(0, 5))
        clear_btn = tk.Label(btn_frame, text="Clear", fg="#475569", bg="#ffffff", cursor="hand2")
        clear_btn.pack(side="left")
        today_btn = tk.Label(btn_frame, text="Today", fg="#475569", bg="#ffffff", cursor="hand2")
        today_btn.pack(side="right")

        def on_clear(e):
            target_var.set("")
            if time_var is not None:
                time_var.set("")
            close_all()

        def on_today(e):
            import datetime
            target_var.set(datetime.date.today().strftime("%d/%m/%Y"))
            close_all()

        clear_btn.bind("<Button-1>", on_clear)
        today_btn.bind("<Button-1>", on_today)

        if time_var is not None:
            time_frame = tk.Frame(main_frame, bg="#ffffff")
            time_frame.pack(side="right", fill="both", expand=True, padx=(5, 5), pady=5)
            
            sep = tk.Frame(main_frame, bg="#f0f0f0", width=1)
            sep.pack(side="right", fill="y", pady=5)

            try:
                curr_h, curr_m = time_var.get().split(":")[:2]
                curr_h = int(curr_h)
                curr_m = int(curr_m)
            except:
                curr_h = 0
                curr_m = 0

            # Container for the selectors side-by-side
            selectors_container = tk.Frame(time_frame, bg="#ffffff")
            selectors_container.pack(fill="both", expand=True, padx=5, pady=2)

            # Hour column
            hour_col = tk.Frame(selectors_container, bg="#ffffff")
            hour_col.pack(side="left", fill="both", expand=True, padx=2)
            
            h_title = tk.Label(hour_col, text="HOUR", font=("Segoe UI", 8, "bold"), fg="#64748b", bg="#ffffff")
            h_title.pack(anchor="center", pady=(0, 4))
            
            # Minute column
            min_col = tk.Frame(selectors_container, bg="#ffffff")
            min_col.pack(side="left", fill="both", expand=True, padx=2)
            
            m_title = tk.Label(min_col, text="MINUTE", font=("Segoe UI", 8, "bold"), fg="#64748b", bg="#ffffff")
            m_title.pack(anchor="center", pady=(0, 4))

            def on_hour_select(h_val):
                try:
                    curr_m_str = f"{min_selector.selected_val:02d}"
                except:
                    curr_m_str = "00"
                time_var.set(f"{h_val:02d}:{curr_m_str}:00")

            def on_minute_select(m_val):
                try:
                    curr_h_str = f"{hour_selector.selected_val:02d}"
                except:
                    curr_h_str = "00"
                time_var.set(f"{curr_h_str}:{m_val:02d}:00")

            hour_selector = VerticalTimeSelector(
                hour_col,
                values=list(range(24)),
                current_val=curr_h,
                on_select=on_hour_select
            )
            hour_selector.pack(fill="both", expand=True)

            min_selector = VerticalTimeSelector(
                min_col,
                values=list(range(60)),
                current_val=curr_m,
                on_select=on_minute_select
            )
            min_selector.pack(fill="both", expand=True)

            # OK Button
            ok_frame = tk.Frame(time_frame, bg="#ffffff")
            ok_frame.pack(fill="x", padx=5, pady=(6, 2))
            
            ok_btn = tk.Label(
                ok_frame,
                text="OK",
                font=("Segoe UI", 9, "bold"),
                fg="#ffffff",
                bg="#475569",
                cursor="hand2",
                relief="flat",
                width=8,
                height=1
            )
            ok_btn.pack(side="right")
            ok_btn.bind("<Button-1>", lambda e: close_all())

        def on_select(event):
            target_var.set(cal.get_date())
            if time_var is None:
                close_all()

        cal.bind("<<CalendarSelected>>", on_select)
        popup.bind("<Button-1>", lambda e: "break")
        cal.bind("<Button-1>", lambda e: "break")
        if time_var is not None:
            time_frame.bind("<Button-1>", lambda e: "break")

    # ─────────────────────────────────────────────────────────────────────────
    # TABLE AREA — glass-panel with purple badge rows
    # Matches .glass-panel + Results Showcase section from HTML ref
    # ─────────────────────────────────────────────────────────────────────────
    def _build_table_area(self):
        # Outer wrapper
        self.table_shadow = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0
        )
        self.table_shadow.pack(fill="both", expand=True, padx=0, pady=0)

        # Background grey panel
        table_frame = ctk.CTkFrame(
            self.table_shadow,
            fg_color="#f8fafc",     # light grey bg
            corner_radius=0,
            border_width=0
        )
        table_frame.pack(fill="both", expand=True, padx=0, pady=0)

        # Section label — deleted by user
        self.results_title_lbl = ctk.CTkLabel(
            table_frame,
            text="",
            font=("Segoe UI", 10, "bold"),
            text_color="#94a3b8",
            anchor="w"
        )
        # Don't pack if empty to save space

        cols = (
            "S.No", "Time", "Date", "Reading", "Offset", "Status", "AirGauge ID", "Channel",
            "Drawing", "User", "CompID", "Item", "CNC ID", "Customer"
        )
        cols_display = {
            "S.No": "S.No", "Time": "Time & Shift", "Date": "Date", "Reading": "Reading",
            "Offset": "Offset", "Status": "Status", "AirGauge ID": "AirGauge ID",
            "Channel": "Channel", "Drawing": "Drawing", "User": "User",
            "CompID": "CompID", "Item": "Item", "CNC ID": "CNC ID", "Customer": "Cust"
        }
        cols_display_list = [cols_display[h] for h in cols]

        if self.use_tksheet:
            # Container row: sheet (col 0) + thin purple CTkScrollbar (col 1)
            sheet_row = ctk.CTkFrame(table_frame, fg_color="#f8fafc", corner_radius=0)
            sheet_row.pack(side="top", fill="both", expand=True, padx=0, pady=0)
            sheet_row.grid_columnconfigure(0, weight=1)
            sheet_row.grid_columnconfigure(1, weight=0)
            sheet_row.grid_rowconfigure(0, weight=1)

            self.sheet = Sheet(
                sheet_row,
                headers=cols_display_list,
                show_x_scrollbar=True,
                show_y_scrollbar=False,   # Custom CTkScrollbar used instead
                show_row_index=False
            )
            try:
                self.sheet.set_options(
                    # Table colours
                    table_bg="#f8fafc",
                    frame_bg="#f8fafc",
                    grid_color="#cbd5e1",
                    show_vertical_grid=False,
                    show_horizontal_grid=True,
                    show_row_index=False,
                    empty_horizontal=False,
                    empty_vertical=False,
                    # Header
                    header_bg="#f1f5f9",
                    header_fg="#0f172a",
                    header_grid_color="#cbd5e1",
                    show_vertical_header_grid=False,
                    show_horizontal_header_grid=True,
                    font=("Segoe UI", 11, "normal"),
                    header_font=("Segoe UI", 11, "bold"),
                    row_height=44,
                    header_height=38,
                    # Selection
                    select_bg="#dbeafe",
                    select_fg="#1e3a8a",
                    selected_rows_bg="#dbeafe",
                    selected_rows_fg="#1e3a8a",
                    selected_cells_border_color="#dbeafe",
                    selected_rows_border_color="#dbeafe",
                    selected_columns_border_color="#93c5fd",
                    table_selected_box_cells_fg="#dbeafe",
                    table_selected_box_rows_fg="#dbeafe",
                    table_selected_cells_border_fg="#dbeafe",
                    table_selected_rows_border_fg="#dbeafe"
                )
            except Exception as e:
                print("Error setting options for table sheet:", e)

            # Center align all columns and headers
            try:
                self.sheet.align_columns(columns=list(range(len(cols_display_list))), align="center", align_header=True)
            except Exception as e:
                print("Error setting column alignment:", e)

            self.sheet.grid(row=0, column=0, sticky="nsew")

            # ─ Thin grey CTkScrollbar — matches modern grey design ─
            self.report_y_scrollbar = ctk.CTkScrollbar(
                sheet_row, orientation="vertical",
                button_color="#94a3b8", button_hover_color="#64748b",
                fg_color="transparent", width=8
            )
            self.report_y_scrollbar.grid(row=0, column=1, sticky="ns")
            try:
                self.report_y_scrollbar.configure(command=self.sheet.MT.yview)
                self.sheet.MT.configure(yscrollcommand=self.report_y_scrollbar.set)
            except Exception:
                pass

            # Proportional weights for 14 cols: S.No, Time, Date, Reading, Offset, Status,
            # AirGauge ID, Channel, Drawing, User, CompID, Item, CNC ID, Customer
            self.col_weights = [5, 7, 7, 9, 6, 7, 8, 7, 8, 6, 8, 7, 7, 7]

            def do_resize(event=None):
                try:
                    w = sheet_row.winfo_width() - 12
                    if w > 100:
                        target_w = max(400, w)
                        total_wt = sum(self.col_weights)
                        assigned_w = 0
                        widths = []
                        for i, wt in enumerate(self.col_weights[:-1]):
                            col_w = max(60, int(target_w * wt / total_wt))
                            assigned_w += col_w
                            widths.append(col_w)
                        widths.append(max(60, target_w - assigned_w))
                        
                        self.sheet.set_column_widths(widths)
                        self.sheet.column_width(column="all", width="text", only_set_if_too_small=True)
                        # Stretch last column to fill any remaining gap
                        try:
                            cur_widths = self.sheet.get_column_widths()
                            total_col_w = sum(cur_widths)
                            if total_col_w < target_w and len(cur_widths) > 0:
                                last_w = cur_widths[-1] + (target_w - total_col_w)
                                self.sheet.column_width(column=len(cur_widths)-1, width=int(last_w))
                        except Exception:
                            pass
                        self.sheet.refresh()
                except Exception:
                    pass

            self.trigger_table_resize = do_resize

            sheet_row._resize_timer = None
            def on_configure(event=None):
                if getattr(sheet_row, "_resize_timer", None):
                    try:
                        sheet_row.after_cancel(sheet_row._resize_timer)
                    except:
                        pass
                sheet_row._resize_timer = sheet_row.after(80, do_resize)

            sheet_row.bind("<Configure>", on_configure)
            # Also bind to the sheet itself so it fires when sheet container changes
            try:
                self.sheet.bind("<Configure>", on_configure)
            except:
                pass
            sheet_row.after(150, do_resize)
            sheet_row.after(500, do_resize)  # second pass after full layout settles

            try:
                self.sheet.enable_bindings(("single_select", "row_select", "arrowkeys",
                                            "column_width_resize",
                                            "copy", "right_click_popup_menu", "select_all"))
                self.sheet.extra_bindings("select_all", self._on_ctrl_a_select_rows)
                self.sheet.extra_bindings("cell_select", self._on_cell_select)
                
                # Explicitly bind Ctrl+A to ensure keyboard shortcut works reliably
                self.sheet.bind("<Control-a>", self._on_ctrl_a_select_rows)
                self.sheet.bind("<Control-A>", self._on_ctrl_a_select_rows)
            except:
                pass
        else:
            # ttk.Treeview fallback styled to match purple theme
            style = ttk.Style()
            style.configure("Purple.Treeview",
                            background="#fdf4ff",
                            foreground="#1e293b",
                            rowheight=44,
                            fieldbackground="#fdf4ff",
                            bordercolor="#a78bfa",
                            font=("Segoe UI", 11))
            style.configure("Purple.Treeview.Heading",
                            background="#f5f3ff",
                            foreground="#0f172a",
                            font=("Segoe UI", 11, "bold"))
            style.map("Purple.Treeview",
                      background=[("selected", "#ede9fe")],
                      foreground=[("selected", "#6d28d9")])

            tree_container = ctk.CTkFrame(table_frame, fg_color="transparent")
            tree_container.pack(side="top", fill="both", expand=True, padx=10, pady=(4, 10))
            tree_container.grid_rowconfigure(0, weight=1)
            tree_container.grid_columnconfigure(0, weight=1)

            self.tree = ttk.Treeview(tree_container, columns=cols, show="headings",
                                     selectmode="browse", style="Purple.Treeview")
            for h in cols:
                self.tree.heading(h, text=cols_display[h])
                self.tree.column(h, width=120, anchor="center")
            vsb = ttk.Scrollbar(tree_container, orient="vertical", command=self.tree.yview)
            hsb = ttk.Scrollbar(tree_container, orient="horizontal", command=self.tree.xview)
            self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
            self.tree.grid(row=0, column=0, sticky="nsew")
            vsb.grid(row=0, column=1, sticky="ns")
            hsb.grid(row=1, column=0, sticky="ew")

        # Empty state overlay — glass bg, grey icon
        self.empty_state_frame = ctk.CTkFrame(table_frame, fg_color="#f1f5f9", corner_radius=12)
        center_content = ctk.CTkFrame(self.empty_state_frame, fg_color="transparent")
        center_content.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            center_content,
            text="📥",
            font=("Segoe UI", 48),
            text_color="#94a3b8"    # grey tint icon
        ).pack(pady=(0, 10))
        ctk.CTkLabel(
            center_content,
            text="No data available",
            font=("Segoe UI", 15, "bold"),
            text_color="#1e293b"
        ).pack(pady=(0, 4))
        ctk.CTkLabel(
            center_content,
            text="Please select filters and click Analyze to view data.",
            font=("Segoe UI", 11),
            text_color="#64748b"
        ).pack()

    def _redraw_highlights(self):
        try:
            if not self.use_tksheet or not getattr(self, "sheet", None): return
            self.sheet.dehighlight_all()
            
            selected_rows_tuple = self.sheet.get_selected_rows(get_cells=False)
            selected_rows = set(selected_rows_tuple) if selected_rows_tuple else set()
            
            pass_rows = []; fail_rows = []; rework_rows = []; other_rows = []; sel_rows = []
            e_pass_rows = []; e_fail_rows = []; e_rework_rows = []; e_other_rows = []
            
            for i, row in enumerate(self.formatted_rows):
                if i in selected_rows:
                    sel_rows.append(i)
                    continue
                status_val = str(row[5]).upper().strip()
                is_edited = "\u200b" in status_val
                
                if "PASS" in status_val or "ACCEPT" in status_val:
                    e_pass_rows.append(i) if is_edited else pass_rows.append(i)
                elif "FAIL" in status_val or "REJECT" in status_val:
                    e_fail_rows.append(i) if is_edited else fail_rows.append(i)
                elif "REWORK" in status_val:
                    e_rework_rows.append(i) if is_edited else rework_rows.append(i)
                else:
                    e_other_rows.append(i) if is_edited else other_rows.append(i)

            sky_blue = "#0284c7"
            
            if pass_rows: self.sheet.highlight_rows(rows=pass_rows, bg="#d1fae5", fg="#047857", redraw=False)
            if fail_rows: self.sheet.highlight_rows(rows=fail_rows, bg="#fee2e2", fg="#b91c1c", redraw=False)
            if rework_rows: self.sheet.highlight_rows(rows=rework_rows, bg="#ffedd5", fg="#c2410c", redraw=False)
            if other_rows: self.sheet.highlight_rows(rows=other_rows, bg="#fef3c7", fg="#b45309", redraw=False)
            
            if e_pass_rows: self.sheet.highlight_rows(rows=e_pass_rows, bg="#d1fae5", fg=sky_blue, redraw=False)
            if e_fail_rows: self.sheet.highlight_rows(rows=e_fail_rows, bg="#fee2e2", fg=sky_blue, redraw=False)
            if e_rework_rows: self.sheet.highlight_rows(rows=e_rework_rows, bg="#ffedd5", fg=sky_blue, redraw=False)
            if e_other_rows: self.sheet.highlight_rows(rows=e_other_rows, bg="#fef3c7", fg=sky_blue, redraw=False)

            if sel_rows: self.sheet.highlight_rows(rows=sel_rows, bg="#dbeafe", fg="#1e3a8a", redraw=False)

            self.sheet.redraw()
        except Exception: pass

    def _on_ctrl_a_select_rows(self, event=None):
        try:
            if hasattr(self, "sheet") and self.sheet:
                total_rows = self.sheet.get_total_rows()
                if total_rows > 0:
                    self.sheet.deselect("all")
                    self.sheet.create_selection_box(0, 0, total_rows, self.sheet.get_total_columns(), "rows")
                    self.after(50, self._redraw_highlights)
        except Exception:
            pass
        return "break"

    def _on_cell_select(self, event):
        try:
            sel = event.get("selected") if isinstance(event, dict) else getattr(event, "selected", None)
            if sel and getattr(sel, "row", None) is not None:
                r = sel.row
                if getattr(sel, "type_", "") != "rows":
                    self.sheet.deselect("all")
                    self.sheet.create_selection_box(r, 0, r + 1, self.sheet.get_total_columns(), "rows")
            self.after(50, self._redraw_highlights)
        except:
            pass

    def _display_and_style_rows(self, rows):
        try:
            if not self.use_tksheet or not getattr(self, "sheet", None):
                if getattr(self, "tree", None):
                    for r in self.tree.get_children():
                        self.tree.delete(r)
                    for rrow in rows:
                        self.tree.insert("", "end", values=rrow)
                return

            formatted_rows = []
            for i, r in enumerate(rows):
                display_row = list(r)
                display_row[0] = i + 1
                r_val = str(display_row[3]).strip()
                if r_val and not r_val.endswith(" mm"):
                    display_row[3] = f"{r_val} mm"
                stat_val = str(display_row[5]).strip()
                if "ACCEPT" in stat_val.upper() or "PASS" in stat_val.upper():
                    display_row[5] = "ACCEPT\u200b" if "\u200b" in stat_val else "ACCEPT"
                elif "REJECT" in stat_val.upper() or "FAIL" in stat_val.upper():
                    display_row[5] = "REJECT\u200b" if "\u200b" in stat_val else "REJECT"
                elif "REWORK" in stat_val.upper():
                    display_row[5] = "REWORK\u200b" if "\u200b" in stat_val else "REWORK"
                chan_val = str(display_row[7]).strip()
                if chan_val.isdigit():
                    display_row[7] = f"CH-{int(chan_val):02d}"
                elif chan_val and not chan_val.startswith("CH"):
                    display_row[7] = f"CH-{chan_val}"
                formatted_rows.append(display_row)

            self.formatted_rows = formatted_rows
            self.sheet.set_sheet_data(formatted_rows)
            self._redraw_highlights()

            # Removed specific cell highlights so the full row background color is uniform.

            try: self.sheet.refresh()
            except: pass
            try:
                if hasattr(self, "trigger_table_resize") and self.trigger_table_resize:
                    self.after(20, self.trigger_table_resize)
                    self.after(150, self.trigger_table_resize)
                    self.after(350, self.trigger_table_resize)
            except: pass
        except Exception as e:
            print("Error in displaying and styling rows:", e)

    def _populate_cards(self, table_rows):
        self._display_and_style_rows(table_rows)

    # ─────────────────────────────────────────────────────────────────────────
    # Loading overlay
    # ─────────────────────────────────────────────────────────────────────────
    def _create_loading_overlay(self):
        self._overlay = ctk.CTkFrame(self, fg_color="#fdf4ff", corner_radius=20)
        self._overlay.place_forget()
        self._overlay_label = tk.Label(self._overlay, text="Loading data…",
                                       font=("Segoe UI", 13, "bold"),
                                       bg="#fdf4ff", fg="#1e293b")
        self._overlay_label.pack(pady=(20, 10))
        self._overlay_pb = ttk.Progressbar(self._overlay, mode="indeterminate", length=240)
        self._overlay_pb.pack(pady=(0, 20))

    def _show_loading(self, text="Loading data…"):
        try:
            w = self.winfo_width() or self.winfo_toplevel().winfo_width()
            h = self.winfo_height() or self.winfo_toplevel().winfo_height()
            self._overlay.place(x=0, y=0, width=w, height=h)
            self._overlay_label.config(text=text)
            self._overlay.lift()
            self._overlay_pb.start(10)
            self.update_idletasks()
        except Exception:
            pass

    def _hide_loading(self):
        try:
            self._overlay_pb.stop()
            self._overlay.place_forget()
        except Exception:
            pass

    # ─────────────────────────────────────────────────────────────────────────
    # Traces & bindings — unchanged from original
    # ─────────────────────────────────────────────────────────────────────────
    def _wire_traces_and_bindings(self):
        self.from_date_var.trace_add("write", lambda *a: self._schedule_filter())
        self.to_date_var.trace_add("write", lambda *a: self._schedule_filter())
        self.from_time_var.trace_add("write", lambda *a: self._schedule_filter())
        self.to_time_var.trace_add("write", lambda *a: self._schedule_filter())
        self.item_var.trace_add("write", lambda *a: self._schedule_filter())
        self.operator_var.trace_add("write", lambda *a: self._schedule_filter())
        self.machine_var.trace_add("write", lambda *a: self._schedule_filter())
        self.airgauge_var.trace_add("write", lambda *a: self._schedule_filter())
        self.channel_var.trace_add("write", lambda *a: self._schedule_filter())
        self.drawing_var.trace_add("write", lambda *a: self._schedule_filter())
        self.customer_var.trace_add("write", lambda *a: self._schedule_filter())

    # ─────────────────────────────────────────────────────────────────────────
    # All remaining methods unchanged — exact functional parity with original
    # ─────────────────────────────────────────────────────────────────────────
    def _items_display_list(self):
        out = ["All"]
        for it in self.items_list:
            code = str(it.get("code", "")).strip()
            name = str(it.get("name", "")).strip()
            display = f"{code} - {name}" if code else name
            out.append(display)
        return out

    # _on_airgauge_changed removed because channel_combo is merged into airgauge_combo

    def _operators_display_list(self):
        out = ["All"]
        for op in self.operators_list:
            name = str(op.get("name", "")).strip()
            display = f"{op.get('id','')} - {name}" if op.get("id") else name
            out.append(display)
        return out

    def _machines_display_list(self):
        out = ["All"]
        for m in self.machines_list:
            code = str(m.get("code", "")).strip()
            name = str(m.get("name", "")).strip()
            display = f"{code} - {name}" if code else name
            out.append(display)
        return out

    def _update_all_dynamic_filters(self, data_list):
        try:
            items = set(); operators = set(); machines = set()
            airgauges = set(); drawings = set(); customers = set()

            for row, _, _ in data_list:
                if len(row) > 11 and row[11]: items.add(str(row[11]).strip())
                if len(row) > 9 and row[9]: operators.add(str(row[9]).strip())
                if len(row) > 12 and row[12]: machines.add(str(row[12]).strip())
                if len(row) > 6 and row[6]:
                    ag_id = str(row[6]).strip()
                    ch_id = str(row[7]).strip() if len(row) > 7 and row[7] else "1"
                    ag_clean = ag_id.upper().replace("AG", "").replace("-", "").strip()
                    ch_clean = ch_id.upper().replace("CH", "").replace("-", "").strip()
                    try:
                        ag_formatted = f"AG-{int(ag_clean):02d}"
                    except ValueError:
                        ag_formatted = f"AG-{ag_clean}"
                    try:
                        ch_formatted = f"CH-{int(ch_clean):02d}"
                    except ValueError:
                        ch_formatted = f"CH-{ch_clean}"
                    airgauges.add(f"{ag_formatted} ({ch_formatted})")
                if len(row) > 8 and row[8]: drawings.add(str(row[8]).strip())
                if len(row) > 13 and row[13]: customers.add(str(row[13]).strip())

            # Also include AirGauge/Channel combos defined in component_setup.db
            try:
                import sqlite3 as _sql
                cs_conn = _sql.connect(data_path("component_setup.db"))
                cs_cursor = cs_conn.cursor()
                cs_cursor.execute("SELECT airgauge_id, channel FROM component_setup")
                for cs_row in cs_cursor.fetchall():
                    cs_ag = str(cs_row[0]).strip()
                    cs_ch = str(cs_row[1]).strip()
                    cs_ag_clean = cs_ag.upper().replace("AG", "").replace("-", "").strip()
                    cs_ch_clean = cs_ch.upper().replace("CH", "").replace("-", "").strip()
                    try:
                        cs_ag_fmt = f"AG-{int(cs_ag_clean):02d}"
                    except ValueError:
                        cs_ag_fmt = f"AG-{cs_ag_clean}"
                    try:
                        cs_ch_fmt = f"CH-{int(cs_ch_clean):02d}"
                    except ValueError:
                        cs_ch_fmt = f"CH-{cs_ch_clean}"
                    airgauges.add(f"{cs_ag_fmt} ({cs_ch_fmt})")
                cs_conn.close()
            except Exception:
                pass

            def update_combo(combo, var, new_vals):
                current = var.get()
                sorted_vals = ["All"] + sorted(list(new_vals))
                combo._base_values = sorted_vals
                if hasattr(combo, "configure"):
                    combo.configure(values=sorted_vals)
                else:
                    combo["values"] = sorted_vals
                if current not in sorted_vals:
                    var.set("All")

            update_combo(self.item_combo, self.item_var, items)
            update_combo(self.operator_combo, self.operator_var, operators)
            update_combo(self.machine_combo, self.machine_var, machines)
            update_combo(self.airgauge_combo, self.airgauge_var, airgauges)
            update_combo(self.drawing_combo, self.drawing_var, drawings)
            update_combo(self.customer_combo, self.customer_var, customers)
        except Exception as e:
            print(f"Filter update error: {e}")

    def _load_json_background(self, fname):
        result = []
        ops = self.operators_list
        machs = self.machines_list
        try:
            import sqlite3
            conn = sqlite3.connect(data_path("production_data.db"))
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS measurements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT, date TEXT, time TEXT, reading TEXT,
                    offset TEXT, status TEXT, airgauge_id TEXT, channel TEXT,
                    drawing TEXT, user_id TEXT, component_id TEXT, item TEXT,
                    machine_id TEXT, customer TEXT,
                    upload_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            cursor.execute(
                "SELECT id, source, date, time, reading, offset, status, airgauge_id, "
                "channel, drawing, user_id, component_id, item, machine_id, customer, utl, ltl "
                "FROM measurements ORDER BY id DESC"
            )
            rows = cursor.fetchall()
            conn.close()

            for file_idx, row_record in enumerate(rows):
                db_id = row_record[0]
                date_str = str(row_record[2] or "")
                time_ = str(row_record[3] or "")
                reading = str(row_record[4] or "")
                offset = str(row_record[5] or "")
                status = str(row_record[6] or "")
                airgauge = str(row_record[7] or "")
                channel = str(row_record[8] or "")
                drawing = str(row_record[9] or "")
                userid = str(row_record[10] or "")
                compid = str(row_record[11] or "")
                item_display = str(row_record[12] or "")
                cncid = str(row_record[13] or "")
                customer = str(row_record[14] or "")
                utl_val = str(row_record[15]) if len(row_record) > 15 and row_record[15] is not None else ""
                ltl_val = str(row_record[16]) if len(row_record) > 16 and row_record[16] is not None else ""

                rec_dt = self.parse_record_datetime(date_str, time_)
                
                shift = get_current_shift(time_)
                if shift:
                    time_ = f"{time_} - {shift}"

                op_name = ""
                for op in ops:
                    try:
                        if str(op.get("id","")).strip() == userid.strip():
                            op_name = str(op.get("name","")).strip(); break
                    except: continue
                user_display = userid.strip()
                if op_name: user_display = f"{user_display} - {op_name}"

                cnc_display = cncid.strip()
                for m in machs:
                    try:
                        if str(m.get("code","")).strip() == cncid.strip():
                            name = str(m.get("name","")).strip()
                            if name: cnc_display = f"{cncid} - {name}"
                            break
                    except: continue

                row = [
                    None, time_, date_str, reading, offset, status,
                    airgauge, channel, drawing, user_display,
                    compid, item_display, cnc_display, customer
                ]
                item_parts = item_display.split(" - ")
                meta_code = item_parts[0] if item_parts else ""
                meta_name = item_parts[1] if len(item_parts) > 1 else ""
                metadata = {
                    "file_index": int(file_idx), "db_id": int(db_id),
                    "airgauge": airgauge.strip(),
                    "item_name": meta_name.strip().lower(),
                    "item_code": meta_code.strip().lower(),
                    "operator": userid.strip(),
                    "machine_code": cncid.strip(),
                    "parsed_dt": rec_dt,
                    "utl": utl_val, "ltl": ltl_val,
                }
                result.append((row, rec_dt, metadata))
        except Exception as e:
            print("SQL Load error:", e)
            return []
        return result

    def _start_loading_thread(self):
        if self._load_thread and self._load_thread.is_alive():
            return
        self._show_loading("Loading data…")
        self._suspend_auto_filter = True
        # Reset dynamic dropdowns to empty on fresh load
        for combo, var in [
            (self.drawing_combo, self.drawing_var),
            (self.customer_combo, self.customer_var),
            (self.item_combo, self.item_var),
        ]:
            try:
                combo.configure(values=["All"])
                combo._base_values = ["All"]
                if var.get() not in ["All", ""]:
                    var.set("All")
            except Exception:
                pass
        def worker():
            parsed = self._load_json_background(None)
            def _on_loaded():
                self.all_data_rows = parsed
                self._suspend_auto_filter = False
                self._schedule_filter(immediate=True)
            self.after(10, _on_loaded)
        self._load_thread = threading.Thread(target=worker, daemon=True)
        self._load_thread.start()

    def _finish_loading(self, parsed_data, all_data=None):
        self.all_data_rows = parsed_data
        table_rows = []
        vis = []
        for i, (row, rec_dt, meta) in enumerate(parsed_data):
            display_row = row.copy()
            display_row[0] = i + 1
            table_rows.append(display_row)
            vis.append((display_row, meta["file_index"]))
        self._current_visible = vis
        self._visible_file_indices = [fi for (_, fi) in vis]
        try:
            self._populate_cards(table_rows)
        except Exception as e:
            print(f"Error populating cards: {e}")
        self._update_all_dynamic_filters(parsed_data)
        self._update_empty_state(len(table_rows))
        self._suspend_auto_filter = False
        self._set_loading_state(False)
        try:
            self.app.status_label.configure(text="Data Loaded Successfully")
            self.after(3000, lambda: self.app.status_label.configure(text="Ready"))
        except: pass
        try:
            if hasattr(self, "trigger_table_resize") and self.trigger_table_resize:
                self.after(20, self.trigger_table_resize)
                self.after(150, self.trigger_table_resize)
                self.after(350, self.trigger_table_resize)
        except: pass

    def _update_empty_state(self, row_count):
        try:
            if row_count == 0:
                self.empty_state_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
                self.empty_state_frame.lift()
            else:
                self.empty_state_frame.place_forget()
        except Exception as e:
            print("Error updating empty state:", e)

    def _schedule_filter(self, immediate=False):
        if self._suspend_auto_filter:
            return
        self._persist_filter_state()
        self._set_loading_state(True)
        try:
            if self._filter_job:
                try: self.after_cancel(self._filter_job)
                except: pass
                self._filter_job = None
        except Exception:
            pass
        if immediate:
            self.after(10, self._run_file_filter_in_background)
        else:
            self._filter_job = self.after(self._filter_debounce_ms, self._run_file_filter_in_background)

    def _restore_filter_state(self):
        global REPORT_FILTER_STATE
        if not REPORT_FILTER_STATE:
            return
        try:
            if "from_date" in REPORT_FILTER_STATE: self.from_date_var.set(REPORT_FILTER_STATE["from_date"])
            if "to_date" in REPORT_FILTER_STATE: self.to_date_var.set(REPORT_FILTER_STATE["to_date"])
            if "from_time" in REPORT_FILTER_STATE: self.from_time_var.set(REPORT_FILTER_STATE["from_time"])
            if "to_time" in REPORT_FILTER_STATE: self.to_time_var.set(REPORT_FILTER_STATE["to_time"])
            if "item" in REPORT_FILTER_STATE: self.item_var.set(REPORT_FILTER_STATE["item"])
            if "operator" in REPORT_FILTER_STATE: self.operator_var.set(REPORT_FILTER_STATE["operator"])
            if "machine" in REPORT_FILTER_STATE: self.machine_var.set(REPORT_FILTER_STATE["machine"])
            if "airgauge" in REPORT_FILTER_STATE: self.airgauge_var.set(REPORT_FILTER_STATE["airgauge"])
            if "channel" in REPORT_FILTER_STATE: self.channel_var.set(REPORT_FILTER_STATE["channel"])
            if "customer" in REPORT_FILTER_STATE: self.customer_var.set(REPORT_FILTER_STATE["customer"])
            if "drawing" in REPORT_FILTER_STATE: self.drawing_var.set(REPORT_FILTER_STATE["drawing"])
        except Exception as e:
            print("Error restoring filter state:", e)

    def _persist_filter_state(self):
        global REPORT_FILTER_STATE
        try:
            REPORT_FILTER_STATE["from_date"] = self.from_date_var.get()
            REPORT_FILTER_STATE["to_date"] = self.to_date_var.get()
            REPORT_FILTER_STATE["from_time"] = self.from_time_var.get()
            REPORT_FILTER_STATE["to_time"] = self.to_time_var.get()
            REPORT_FILTER_STATE["item"] = self.item_var.get()
            REPORT_FILTER_STATE["operator"] = self.operator_var.get()
            REPORT_FILTER_STATE["machine"] = self.machine_var.get()
            REPORT_FILTER_STATE["airgauge"] = self.airgauge_var.get()
            REPORT_FILTER_STATE["channel"] = self.channel_var.get()
            REPORT_FILTER_STATE["customer"] = self.customer_var.get()
            REPORT_FILTER_STATE["drawing"] = self.drawing_var.get()
        except Exception:
            pass

    def _set_loading_state(self, is_loading):
        try:
            if is_loading:
                self._show_loading("Processing...")
            else:
                self._hide_loading()
        except Exception as e:
            print("Loading state error:", e)

    def _run_file_filter_in_background(self):
        from_dt = self._parse_filter_datetime(self.from_date_var.get(), self.from_time_var.get())
        to_dt   = self._parse_filter_datetime(self.to_date_var.get(), self.to_time_var.get())
        if from_dt is None: from_dt = datetime.datetime.min
        if to_dt is None:   to_dt   = datetime.datetime.max

        self._load_token += 1
        my_token = self._load_token
        self._suspend_auto_filter = True
        self._set_loading_state(True)

        def worker():
            try:
                all_data = self._load_json_background(None)
                out = []
                for row, rec_dt, meta in all_data:
                    if my_token != self._load_token: return
                    if rec_dt is None or rec_dt < from_dt or rec_dt > to_dt: continue

                    selected_operator = self.operator_var.get().strip()
                    if selected_operator != "All":
                        if meta["operator"] != selected_operator.split(" - ")[0].strip(): continue

                    selected_item = self.item_var.get().strip()
                    if selected_item != "All":
                        if meta["item_code"] != selected_item.split(" - ")[0].strip().lower(): continue

                    selected_machine = self.machine_var.get().strip()
                    if selected_machine != "All":
                        if meta["machine_code"] != selected_machine.split(" - ")[0].strip(): continue

                    selected_airgauge = self.airgauge_var.get().strip()
                    if selected_airgauge != "All":
                        match = re.search(r'AG[^\d]*(\d+)[^\d]*CH[^\d]*(\d+)', selected_airgauge, re.IGNORECASE)
                        if match:
                            sel_ag_num = int(match.group(1))
                            sel_ch_num = int(match.group(2))
                            try:
                                db_ag_num = int("".join(filter(str.isdigit, str(row[6]))))
                                db_ch_num = int("".join(filter(str.isdigit, str(row[7]))))
                                if db_ag_num != sel_ag_num or db_ch_num != sel_ch_num:
                                    continue
                            except ValueError:
                                continue
                        else:
                            sel_ag_clean = "".join(filter(str.isdigit, selected_airgauge))
                            db_ag_clean = "".join(filter(str.isdigit, str(row[6])))
                            if sel_ag_clean and db_ag_clean and sel_ag_clean != db_ag_clean:
                                continue

                    selected_drawing = self.drawing_var.get().strip()
                    if selected_drawing != "All":
                        if str(row[8]).strip() != selected_drawing: continue

                    selected_customer = self.customer_var.get().strip()
                    if selected_customer != "All":
                        if str(row[13]).strip().lower() != selected_customer.lower(): continue

                    out.append((row, rec_dt, meta))

                if my_token != self._load_token: return
                self.after(10, lambda: self._finish_loading(out, all_data))
            except Exception as e:
                self.after(10, lambda: (
                    self._hide_loading(),
                    setattr(self, "_suspend_auto_filter", False),
                    self.app.status_label.configure(text=f"Filter failed: {e}")
                ))

        self._load_thread = threading.Thread(target=worker, daemon=True)
        self._load_thread.start()

    def refresh_table_data(self):
        try:
            self.reload_filter_files()
            self._load_token += 1
            try: self._populate_cards([])
            except Exception: pass
            self.app.status_label.configure(text="Refreshing…")
            self.data_loaded = False
            self._suspend_auto_filter = False
            self._schedule_filter(immediate=True)
        except Exception as e:
            messagebox.showerror("Refresh failed", str(e))

    def parse_record_datetime(self, date_str, time_str):
        try:
            parts = date_str.strip().split("/")
            if len(parts) == 3:
                d, m, y = parts
                if d == "" or m == "" or y == "": return None
                yi = int(y)
                year = 2000 + yi if yi < 100 else yi
                month = max(1, min(12, int(m)))
                day = max(1, min(31, int(d)))
            else:
                return None
            th = tm = ts = 0
            try: th, tm, ts = [int(x) for x in time_str.split(":")]
            except: pass
            return datetime.datetime(year, month, day, th, tm, ts)
        except: return None

    def _parse_filter_datetime(self, date_str, time_str):
        try:
            parts = date_str.strip().split("/")
            if len(parts) == 3:
                d, m, y = parts
                yi = int(y)
                year = 2000 + yi if yi < 100 else yi
                month = max(1, min(12, int(m)))
                day = max(1, min(31, int(d)))
            else:
                return None
            th = tm = ts = 0
            try: th, tm, ts = [int(x) for x in time_str.split(":")]
            except: pass
            return datetime.datetime(year, month, day, th, tm, ts)
        except: return None

    def _apply_filtered_rows(self, filtered_tuples):
        try:
            vis = []; table_rows = []
            for i, (r, file_idx) in enumerate(filtered_tuples):
                display = r.copy()
                display[0] = i + 1
                table_rows.append(display)
                vis.append((display, file_idx))
            self._current_visible = vis
            self._visible_file_indices = [fi for (_, fi) in vis]
            self._display_and_style_rows(table_rows)
            self._update_empty_state(len(table_rows))
        except Exception: pass
        try:
            self.app.status_label.configure(text=f"Filtered {len(self._current_visible)} records")
        except Exception: pass

    def _get_selected_visible(self):
        try:
            vis_indices = set()
            if hasattr(self, "sheet") and self.sheet:
                rows = self.sheet.get_selected_rows()
                if rows: vis_indices.update(rows)
                else:
                    cells = self.sheet.get_selected_cells()
                    if cells: vis_indices.update(r for r, c in cells)
            if not vis_indices and hasattr(self, "_selected_card_index") and self._selected_card_index is not None:
                vis_indices.add(self._selected_card_index)
            results = []
            for v_idx in sorted(vis_indices):
                if 0 <= v_idx < len(self._current_visible):
                    file_idx = self._current_visible[v_idx][1]
                    results.append((v_idx, file_idx))
            return results
        except Exception: return []

    def _on_delete_clicked(self):
        selections = self._get_selected_visible()
        if not selections:
            messagebox.showwarning("No selection", "Select at least one row to delete.")
            return
        pw = self._ask_password_modal()
        if pw is None: return
        admin_pass = SetupDatabase.get_admin_password()
        if pw not in (admin_pass, "cherry@service", "cherryservice"):
            messagebox.showerror("Wrong password", "Password incorrect.")
            return
        count = len(selections)
        if not messagebox.askyesno("Confirm Delete",
                                   f"Delete {count} selected record(s) permanently from the database?"):
            return
        try:
            db_ids_to_delete = []
            file_indices_to_delete = set(f_idx for v_idx, f_idx in selections)
            for (row, rec_dt, meta) in self.all_data_rows:
                if meta.get("file_index") in file_indices_to_delete:
                    db_id = meta.get("db_id")
                    if db_id is not None: db_ids_to_delete.append(db_id)
            if not db_ids_to_delete:
                messagebox.showerror("Error", "Could not find corresponding database records to delete.")
                return
            import sqlite3
            conn = sqlite3.connect(data_path("production_data.db"))
            cursor = conn.cursor()
            cursor.executemany("DELETE FROM measurements WHERE id = ?", [(tid,) for tid in db_ids_to_delete])
            conn.commit(); conn.close()
            if hasattr(self, "refresh_table_data"):
                self.refresh_table_data()
            messagebox.showinfo("Deleted", f"Successfully deleted {count} record(s).")
        except Exception as e:
            messagebox.showerror("Delete failed", str(e))

    def _ask_password_modal(self):
        dlg = ctk.CTkToplevel(self)
        dlg.title("Authentication Required")
        w, h = 380, 240
        center_toplevel_window(dlg, w, h, self)
        dlg.resizable(False, False)
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()
        dlg.configure(fg_color="#f1f5f9")

        main_frame = ctk.CTkFrame(dlg, corner_radius=0, fg_color="#f1f5f9")
        main_frame.pack(fill="both", expand=True, padx=24, pady=24)

        ctk.CTkLabel(
            main_frame,
            text="Enter Admin Password",
            font=("Segoe UI", 18, "bold"),
            text_color="#0f172a"
        ).pack(anchor="w", pady=(0, 8))
        ctk.CTkLabel(
            main_frame,
            text="Please verify your identity to continue.",
            font=("Segoe UI", 11),
            text_color="#64748b"
        ).pack(anchor="w", pady=(0, 20))

        pw_var = tk.StringVar()
        entry = ctk.CTkEntry(
            main_frame,
            textvariable=pw_var,
            show="●",
            width=300,
            height=38,
            font=("Segoe UI", 13),
            placeholder_text="Password",
            border_color="#cbd5e1",
            fg_color="#ffffff",
            text_color="#1e293b"
        )
        entry.pack(fill="x", pady=(0, 24))
        entry.focus_set()

        button_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        button_frame.pack(fill="x", side="bottom")
        result = {"val": None}

        def on_confirm(event=None):
            result["val"] = pw_var.get()
            dlg.destroy()

        def on_cancel(event=None):
            dlg.destroy()

        btn_confirm = ctk.CTkButton(
            button_frame,
            text="Unlock",
            width=100,
            height=38,
            font=("Segoe UI", 13, "bold"),
            fg_color="#334155",
            hover_color="#1e293b",
            command=on_confirm
        )
        btn_confirm.pack(side="right", padx=(10, 0))

        btn_cancel = ctk.CTkButton(
            button_frame,
            text="Cancel",
            width=100,
            height=38,
            font=("Segoe UI", 13),
            fg_color="transparent",
            border_width=1,
            border_color="#cbd5e1",
            text_color="#334155",
            hover_color="#f1f5f9",
            command=on_cancel
        )
        btn_cancel.pack(side="right")

        dlg.bind("<Return>", on_confirm)
        dlg.bind("<Escape>", on_cancel)
        self.wait_window(dlg)
        return result["val"]

    def _perform_delete_by_file_index(self, file_index_to_delete, visible_index):
        target_db_id = None
        for (row, rec_dt, meta) in self.all_data_rows:
            if meta.get("file_index") == file_index_to_delete:
                target_db_id = meta.get("db_id"); break
        if target_db_id is None:
            raise Exception("Target line not found in memory map.")
        try:
            import sqlite3
            conn = sqlite3.connect(data_path("production_data.db"))
            cursor = conn.cursor()
            cursor.execute("DELETE FROM measurements WHERE id = ?", (target_db_id,))
            conn.commit(); conn.close()
        except Exception as e:
            raise Exception(f"Database deletion failed: {e}")

        new_all = [(r, dt, m) for (r, dt, m) in self.all_data_rows
                   if m.get("file_index") != file_index_to_delete]
        self.all_data_rows = new_all
        for i, (row, rec_dt, meta) in enumerate(self.all_data_rows):
            fi = meta.get("file_index")
            if fi is not None and fi > file_index_to_delete:
                meta["file_index"] = fi - 1
        try:
            if 0 <= visible_index < len(self._current_visible):
                del self._current_visible[visible_index]
        except Exception: pass
        table_rows = []; new_vis = []
        for i, (r, fi) in enumerate(self._current_visible):
            display = r.copy(); display[0] = i + 1
            table_rows.append(display); new_vis.append((display, fi))
        self._current_visible = new_vis
        self._visible_file_indices = [fi for (_, fi) in new_vis]
        try:
            self._populate_cards(table_rows)
            self._update_empty_state(len(table_rows))
        except Exception: pass
        try: self.app.status_label.configure(text="Deleted record and updated view.")
        except Exception: pass

    def reload_filter_files(self):
        self._load_filter_data_files()

        def safe_update_combo(combo, values):
            try:
                combo._base_values = list(values)
                if hasattr(combo, "configure"):
                    combo.configure(values=values)
                else:
                    combo['values'] = values
            except Exception as e:
                print("Combo update error:", e)

        safe_update_combo(self.item_combo, self._items_display_list())
        safe_update_combo(self.operator_combo, self._operators_display_list())
        safe_update_combo(self.machine_combo, self._machines_display_list())
        safe_update_combo(self.airgauge_combo, self._load_airgauge_ids())

    def open_analyze_page(self):
        self.app.last_report_filters = {
            "from_date": self.from_date_var.get(),
            "from_time": self.from_time_var.get(),
            "to_date":   self.to_date_var.get(),
            "to_time":   self.to_time_var.get(),
            "item":      self.item_var.get(),
            "operator":  self.operator_var.get(),
            "machine":   self.machine_var.get(),
            "airgauge":  self.airgauge_var.get(),
            "channel":   self.channel_var.get(),
            "drawing":   self.drawing_var.get(),
            "customer":  self.customer_var.get(),
        }
        try:
            try:
                self.app.status_label.configure(text="Preparing Analysis...")
                self.update_idletasks()
            except: pass
            readings = []
            source = getattr(self, "_current_visible", [])
            all_rows_meta = {m["file_index"]: m for (_, _, m) in getattr(self, "all_data_rows", [])}
            ltl_vals = []; utl_vals = []
            for row_item in source:
                r = row_item[0]; fi = row_item[1]
                try:
                    val = float(r[3])
                    readings.append(val)
                    meta = all_rows_meta.get(fi, {})
                    ltl_vals.append(meta.get("ltl", ""))
                    utl_vals.append(meta.get("utl", ""))
                except Exception: pass
            valid_ltls = [v for v in ltl_vals if v and str(v).strip() not in ("", "0", "0.0", "000.0000", "00.0000", "000.000")]
            valid_utls = [v for v in utl_vals if v and str(v).strip() not in ("", "0", "0.0", "000.0000", "00.0000", "000.000")]
            row_ltl = valid_ltls[0] if valid_ltls and len(set(valid_ltls)) == 1 else ""
            row_utl = valid_utls[0] if valid_utls and len(set(valid_utls)) == 1 else ""
            if len(readings) < 50:
                self._show_no_readings_alert(count=len(readings))
                return
            self.app._switch_page_with_overlay(
                lambda: self._do_open_analysis(readings, row_ltl, row_utl),
                manual_dismiss=True
            )
        except Exception as e:
            print("Error opening analysis:", e)
            messagebox.showerror("Error", f"Could not open analysis: {e}")

    def _do_open_analysis(self, readings, row_ltl, row_utl):
        for w in self.app.content_frame.winfo_children():
            if isinstance(w, AnalysisPage): w.destroy()
            else: w.pack_forget()
        ap = AnalysisPage(self.app.content_frame, self.app, readings=readings,
                          title="📊 SPC Analysis", row_ltl=row_ltl, row_utl=row_utl)
        ap.pack(fill="both", expand=True)
        try:
            self.app.status_label.configure(text=f"Opened Analysis ({len(readings)} readings)")
        except Exception: pass

    def _show_no_readings_alert(self, count=0):
        try:
            win = ctk.CTkToplevel(self)
            win.title("Analysis")
            center_toplevel_window(win, 450, 180, self)
            win.resizable(False, False)
            win.transient(self)
            win.grab_set()
            bg = ctk.CTkFrame(win, fg_color="#f8fafc", corner_radius=0)
            bg.pack(fill="both", expand=True)
            ctk.CTkLabel(bg, text="⚠️", font=("Segoe UI", 24, "bold"), text_color="#475569").pack(pady=(20, 5))
            
            if count == 0:
                msg = "No valid numerical readings found in current view."
            else:
                msg = f"Minimum 50 data points required for analysis. Only found {count}."
                
            ctk.CTkLabel(bg, text=msg, font=("Segoe UI", 12, "bold"), text_color="#1e293b").pack(pady=5)
            ctk.CTkButton(bg, text="OK", width=90,
                          fg_color="#475569", hover_color="#334155",
                          command=win.destroy).pack(pady=(15, 20))
            win.focus_force()
        except: pass

    def go_back(self, event=None):
        if not self.winfo_viewable(): return
        focused = self.focus_get()
        if isinstance(focused, (ctk.CTkEntry, tk.Entry)): return
        try: self.app.load_settings()
        except: pass

    def destroy(self):
        super().destroy()


import statistics
import tempfile
import json
import os
import math
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
import tksheet
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

class AnalysisPage(ctk.CTkFrame):
    """
    AnalysisPage: builds SPC main 10x table and histogram calculation table
    using a list of reading values (floats). Layout and visuals derived from
    your reference SPC page.
    """
    def __init__(self, parent, app, readings=None, title="📊 SPC Analysis", row_ltl="", row_utl=""):
        super().__init__(parent)

        self.app = app
        self.row_ltl = row_ltl  # LTL directly from the filtered dataset rows
        self.row_utl = row_utl  # UTL directly from the filtered dataset rows
        try:
            if hasattr(self.app, "sidebar") and self.app.sidebar.winfo_ismapped():
                self.app.sidebar.pack_forget()

            if hasattr(self.app, "content_frame"):
                self.app.content_frame.pack_forget()
                self.app.content_frame.pack(side="left", fill="both", expand=True)

        except Exception as e:
            print("Sidebar hide failed:", e)
        self.app = app
        self.readings = readings or []       # list of floats
        self.title_text = title
        # columns for SPC main table (S.No + C1..C5 for default N=5)
        self.columns = ["S.No"] + [f"C{i}" for i in range(1, 6)]
        # columns for histogram calc table (C1..C8 for default N=5)
        self.calc_columns = [f"C{i}" for i in range(1, 9)]
        # placeholder for frequency table
        self.freq_table = None
        
            
        self._build_ui()
        
        # Defer calculation to allow UI to render first (Performance Fix)
        if self.readings:
            self.after(200, lambda: self.load_from_readings(self.readings))
            # Show initial status
            try: self.status_label.configure(text="Computing SPC metrics...")
            except: pass
        # Set focus on the AnalysisPage
        try:
            self.focus_set()
        except Exception:
            pass

    def destroy(self):
        try:
            if hasattr(self, "_unbind_mouse"):
                self._unbind_mouse(None)
            self.unbind_all("<MouseWheel>")
            self.unbind_all("<Shift-MouseWheel>")
        except Exception:
            pass
        super().destroy()

    # ------------------------------
    # UI building (based on your reference)
    # ------------------------------
    def _build_ui(self):
        # container with canvas for auto-fade scrollbars
        self.container = ctk.CTkFrame(self, corner_radius=0)
        # DEFER PACKING til end of method to avoid piece-by-piece rendering
        # self.container.pack(fill="both", expand=True)

        # Smooth scroll: yscrollincrement=2 allows pixel-based scrolling (2px precision)
        self.canvas = tk.Canvas(self.container, bg="white", highlightthickness=0, bd=0, relief="flat", yscrollincrement=2)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        # scrollbar style — use global PurpleThin style (fallback to grey)
        scroll_style = ttk.Style()
        scroll_style.configure("Modern.Vertical.TScrollbar",
                               gripcount=0,
                               troughcolor="#f8fafc", background="#cbd5e1",
                               bordercolor="#f8fafc", arrowcolor="#cbd5e1",
                               relief="flat", width=6)
        scroll_style.map("Modern.Vertical.TScrollbar",
                         background=[("active", "#94a3b8"), ("pressed", "#64748b")])
        scroll_style.configure("Modern.Horizontal.TScrollbar",
                               gripcount=0,
                               troughcolor="#f8fafc", background="#cbd5e1",
                               bordercolor="#f8fafc", arrowcolor="#cbd5e1",
                               relief="flat", width=6)
        scroll_style.map("Modern.Horizontal.TScrollbar",
                         background=[("active", "#94a3b8"), ("pressed", "#64748b")])

        vbar_frame = ctk.CTkFrame(self.container, fg_color="#f8fafc", width=10)
        vbar_frame.grid(row=0, column=1, sticky="ns")
        v_scroll = ttk.Scrollbar(vbar_frame, orient="vertical", command=self.canvas.yview, style="Modern.Vertical.TScrollbar")
        v_scroll.pack(fill="y", expand=True, pady=(2,2))

        self.canvas.configure(yscrollcommand=v_scroll.set)

        self.scroll_frame = tk.Frame(self.canvas, bg="white")
        scroll_frame = self.scroll_frame
        self.canvas_window_id = self.canvas.create_window((0,0), window=scroll_frame, anchor="nw")

        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        def on_frame_configure(event=None):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        scroll_frame.bind("<Configure>", on_frame_configure)

        def on_canvas_configure(event):
            self.canvas.itemconfig(self.canvas_window_id, width=event.width)
        self.canvas.bind("<Configure>", on_canvas_configure)

        CAP_COLOR = "#dc2626"    # red for Process Capability
        PERF_COLOR = "#ea580c"   # orange for Process Performance

        def is_cursor_inside(widget):
            try:
                if not widget.winfo_exists(): return False
                x, y = widget.winfo_pointerx(), widget.winfo_pointery()
                gx, gy = widget.winfo_rootx(), widget.winfo_rooty()
                w, h = widget.winfo_width(), widget.winfo_height()
                return gx <= x <= gx + w and gy <= y <= gy + h
            except Exception:
                return False

        def on_mousewheel(event):
            try:
                if not self.winfo_exists(): return
                inside_spc = hasattr(self, "table") and is_cursor_inside(self.table)
                inside_hist = hasattr(self, "calc_table") and is_cursor_inside(self.calc_table)
                
                if inside_spc or inside_hist:
                    # Mouse is over a table -> Let tksheet handle it
                    return 
                
                # Mouse is over background -> Smooth Scroll Main Canvas
                # Since yscrollincrement=2, we scroll by roughly 25*2 = 50px per notch (delta=120)
                # Adjust '25' to change speed.
                scroll_units = int(-1 * (event.delta / 120) * 25)
                canvas.yview_scroll(scroll_units, "units")
                return "break"
            except Exception:
                pass

        def _bind_mouse(_):
            self.canvas.bind_all("<MouseWheel>", on_mousewheel)
            self.canvas.bind_all("<Shift-MouseWheel>", lambda e: self.canvas.xview_scroll(-1 * (e.delta // 120), "units"))
            
            # Keypad/Arrow Scrolling
            try:
                top = self.winfo_toplevel()
                top.bind("<Up>", lambda e: self.canvas.yview_scroll(-5, "units"))
                top.bind("<Down>", lambda e: self.canvas.yview_scroll(5, "units"))
                top.bind("<KP_Up>", lambda e: self.canvas.yview_scroll(-5, "units"))
                top.bind("<KP_Down>", lambda e: self.canvas.yview_scroll(5, "units")) # Keypad 8/2 (NumLock Off/On behavior varies but KP_Up/Down usually handles arrows)
                # Windows might map Keypad 8 with NumLock OFF as Up, but if ON it sends a number. 
                # Tkinter <KP_Up> is usually the arrow on keypad. 
                # Just in case, we can also bind the numbers if simpler, but <KP_Up> is standard.
            except: pass
        
        def _unbind_mouse(_):
            self.canvas.unbind_all("<MouseWheel>")
            self.canvas.unbind_all("<Shift-MouseWheel>")
            try:
                top = self.winfo_toplevel()
                top.unbind("<Up>")
                top.unbind("<Down>")
                top.unbind("<KP_Up>")
                top.unbind("<KP_Down>")
            except: pass

        self._unbind_mouse = _unbind_mouse
        # Bind mouse wheel immediately — AnalysisPage takes over the full view
        _bind_mouse(None)

        # Header
        header = ctk.CTkFrame(scroll_frame, fg_color="#f8fafc", corner_radius=8, height=58)
        header.pack(fill="x", padx=12, pady=(10,6))
        ctk.CTkLabel(header, text=self.title_text, font=("Segoe UI", 18, "bold"), text_color="#1e293b").pack(side="left", padx=18, pady=8)
        

        # small right area with a back button and optional refresh (kept minimal)
        right_btn_frame = ctk.CTkFrame(header, fg_color="transparent")
        right_btn_frame.pack(side="right", padx=10)
        back_btn = ModernButton(right_btn_frame, text="← Back", width=110, fg_color="#ffffff", hover_color="#f8fafc",
                                text_color="#1e293b", border_color="#cbd5e1", border_width=1,
                                command=self.go_back)
        back_btn.pack(side="left", padx=6)
        print_btn = ModernButton(
            right_btn_frame,
            text="🖨 Print",
            width=110,
            fg_color="#ffffff",
            hover_color="#f1f5f9",
            text_color="#475569", border_color="#cbd5e1", border_width=1,
            command=lambda: self.print_spc_report(is_download=False)
        )
        print_btn.pack(side="left", padx=6)

        download_btn = ModernButton(
            right_btn_frame,
            text="📥 Download",
            width=110,
            fg_color="#ffffff",
            hover_color="#fef3c7",
            text_color="#d97706", border_color="#f59e0b", border_width=1,
            command=lambda: self.print_spc_report(is_download=True)
        )
        download_btn.pack(side="left", padx=6)

        # -------------------------------------------------------------------
        #  FILTER SUMMARY GRID (Excel-style 2 rows × 10 columns)
        # -------------------------------------------------------------------
        filter_grid = ctk.CTkFrame(
            scroll_frame,
            border_color="#cbd5e1",
            border_width=1,
            corner_radius=0
        )
        filter_grid.pack(padx=18, pady=(4, 8), fill="x")

        # Each cell is wrapped inside a frame so borders become visible
        def cell(frame, text, bg, row, col):
            cell_frame = tk.Frame(frame, bg="white", highlightbackground="#cbd5e1",
                                  highlightthickness=1)
            cell_frame.grid(row=row, column=col, sticky="nsew")
            lbl = ctk.CTkLabel(
                cell_frame,
                text=text,
                fg_color=bg,
                corner_radius=0,
                anchor="w",
                padx=6
            )
            lbl.pack(fill="both", expand=True)

        # Make 8 equal columns
        for c in range(10):
            filter_grid.grid_columnconfigure(c, weight=1)

        # Read ReportPage filter values
        rp = getattr(self.app, "last_report_filters", {})

        fd   = rp.get("from_date",  "")
        ft   = rp.get("from_time",  "")
        td   = rp.get("to_date",    "")
        tt   = rp.get("to_time",    "")
        item = rp.get("item",       "All")
        opr  = rp.get("operator",   "All")
        mach = rp.get("machine",    "All")
        air  = rp.get("airgauge",   "All")
        ch = rp.get("channel", "All")
        drawing  = rp.get("drawing",  "All")
        customer = rp.get("customer", "All")


        # ---------------- ROW 1 ----------------
        row1 = [
            ("From Date", fd),
            ("From Time", ft),
            ("Item", item),
            ("AirGauge ID", f"{air} - {ch}" if ch != "All" else air),
            ("Drawing", drawing),     # ✅ NEW
        ]

        col = 0
        for title, val in row1:
            cell(filter_grid, title, "white", 0, col)
            cell(filter_grid, val,   "#f8fafc", 0, col+1)
            col += 2

        # ---------------- ROW 2 ----------------
        row2 = [
            ("To Date", td),
            ("To Time", tt),
            ("Operator", opr),
            ("Machine ID", mach),
            ("Customer", customer),   # ✅ NEW
        ]


        col = 0
        for title, val in row2:
            cell(filter_grid, title, "white", 1, col)
            cell(filter_grid, val,   "#f8fafc", 1, col+1)
            col += 2

        data_row = tk.Frame(scroll_frame, bg="white")
        data_row.pack(padx=20, pady=(4, 6), fill="x")

        # Column configuration for centering
        data_row.grid_columnconfigure(0, weight=0)  # label
        data_row.grid_columnconfigure(1, weight=1)  # left spacer
        data_row.grid_columnconfigure(2, weight=0)  # LTL/UTL table (center)
        data_row.grid_columnconfigure(3, weight=1)  # right spacer
        data_row.grid_columnconfigure(4, weight=0)  # status


        # -------------------------------------------------
        # LEFT : Data Collection label
        # -------------------------------------------------
        left_container = tk.Frame(data_row, bg="white")
        left_container.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            left_container,
            text="💾 Data Collection (10×N)",
            font=("Segoe UI", 13, "bold"),
            text_color="#1e293b"
        ).pack(side="left")

        self.n_size_var = tk.StringVar(value="5")
        self.n_size_combo = ModernSearchComboBox(
            left_container,
            variable=self.n_size_var,
            values=["5", "10", "25"],
            height=32,
            width=80,
            state="readonly",
            command=lambda v: self._on_n_size_changed(self.n_size_var.get())
        )
        self.n_size_combo.pack(side="left", padx=(10, 0))

        tol_frame = tk.Frame(
            data_row,
            bg="white",
            highlightbackground="#cbd5e1",
            highlightthickness=1
        )
        tol_frame.grid(row=0, column=1, sticky="n", padx=(12, 0))


        def tol_cell(col, text, bg):
            cell = tk.Frame(
                tol_frame,
                bg=bg,
                height=28,
                bd=0
            )
            cell.grid(row=0, column=col, sticky="nsew")
            cell.grid_propagate(False)

            lbl = ctk.CTkLabel(
                cell,
                text=text,
                font=("Segoe UI", 11, "bold" if bg == "#f1f5f9" else "normal")
            )
            lbl.pack(expand=True, fill="both")

            return lbl   # 🔥 THIS WAS MISSING


        WIDTHS = [55, 85, 55, 85]  # LTL | value | UTL | value
        for i, w in enumerate(WIDTHS):
            tol_frame.grid_columnconfigure(i, minsize=w)

        LABEL_BG = "#f1f5f9"
        VALUE_BG = "White"

        self.lbl_ltl = tol_cell(0, "LTL", LABEL_BG)
        self.val_ltl = tol_cell(1, "–",  VALUE_BG)
        self.lbl_utl = tol_cell(2, "UTL", LABEL_BG)
        self.val_utl = tol_cell(3, "–",  VALUE_BG)

        self.cpk_status_label = ctk.CTkLabel(
            data_row,
            text="",
            font=("Segoe UI", 18, "bold"),
            anchor="e"
        )
        self.cpk_status_label.grid(row=0, column=3, sticky="e")



        # SPC card
        # -------- SPC + Right Summary Wrapper --------
        spc_row = tk.Frame(scroll_frame, bg="white")
        spc_row.pack(fill="x", expand=True, padx=18, pady=(0, 8))

        # SPC card (LEFT)
        spc_card = ModernCardFrame(spc_row)
        spc_card.pack(side="left", fill="both", expand=True, padx=(0, 12), anchor="n")
        right_stack = tk.Frame(spc_row, bg="white")
        right_stack.pack(side="left", padx=12, anchor="n")


        # -------- Cp / Cpk Summary Card (BELOW UTL/LTL) --------
        self.capability_card = ModernCardFrame(spc_row, width=400, height=340)
        self.capability_card.pack(in_=right_stack,pady=0)
        self.capability_card.pack_propagate(False)

        FONT_L = ("Segoe UI", 11, "bold")
        FONT_V = ("Segoe UI", 11, "bold")
        FONT_H = ("Segoe UI", 13, "bold")

        cap = tk.Frame(self.capability_card, bg="white")
        cap.pack(fill="x", padx=10, pady=2)

        # ---------- CONTROL LIMITS ----------
        ctk.CTkLabel(
            cap, text="CONTROL LIMITS", font=FONT_H, text_color="#1e293b"
        ).grid(row=0, column=0, columnspan=5, sticky="w", pady=(2, 4))

        self.cap_ucl_x = self._cap_row(cap, 1, "UCL (X̄)")
        self.cap_lcl_x = self._cap_row(cap, 2, "LCL (X̄)")
        self.cap_ucl_r = self._cap_row(cap, 3, "UCL (R)")
        self.cap_lcl_r = self._cap_row(cap, 4, "LCL (R)")

        tk.Frame(cap, bg="#cbd5e1", height=1).grid(
            row=5, column=0, columnspan=5, sticky="ew", pady=4
        )

        # ---------- GRID ----------
        for c in range(5):
            cap.grid_columnconfigure(c, weight=1)

        ROW = 6

        ctk.CTkLabel(
            cap, text="PROCESS CAPABILITY", font=FONT_H, text_color="#C62828"
        ).grid(row=ROW, column=0, columnspan=2, sticky="w", pady=(2, 2))

        ctk.CTkLabel(
            cap, text="PROCESS PERFORMANCE", font=FONT_H, text_color="#EF6C00"
        ).grid(row=ROW, column=3, columnspan=2, sticky="w", pady=(2, 2))

        ROW += 1

        CAP_COLOR = "#C62828"    # 🔴 red for Process Capability
        PERF_COLOR = "#EF6C00"   # 🟠 orange for Process Performance

        def kpi(row, cl, cv, label, color):
            ctk.CTkLabel(
                cap,
                text=label,
                font=FONT_L,
                text_color=color
            ).grid(row=row, column=cl, sticky="w", pady=1)

            val = ctk.CTkLabel(
                cap,
                text="–",
                font=FONT_V,
                text_color=color
            )
            val.grid(row=row, column=cv, sticky="e", pady=1)

            return val


        self.cap_sigma  = kpi(ROW, 0, 1, "σ",    CAP_COLOR)
        self.pp_stddev = kpi(ROW, 3, 4, "Std Dev", PERF_COLOR)
        ROW += 1

        self.cap_cpk_l  = kpi(ROW, 0, 1, "CPKₗ", CAP_COLOR)
        self.pp_ppk_l  = kpi(ROW, 3, 4, "Ppkₗ", PERF_COLOR)
        ROW += 1

        self.cap_cpk_u  = kpi(ROW, 0, 1, "CPKᵤ", CAP_COLOR)
        self.pp_ppk_u  = kpi(ROW, 3, 4, "Ppkᵤ", PERF_COLOR)
        ROW += 1

        self.cap_cpk    = kpi(ROW, 0, 1, "CPK",  CAP_COLOR)
        self.pp_ppk    = kpi(ROW, 3, 4, "Ppk",  PERF_COLOR)
        ROW += 1

        self.cap_cp     = kpi(ROW, 0, 1, "CP",   CAP_COLOR)
        self.pp_p      = kpi(ROW, 3, 4, "Pp",   PERF_COLOR)    

        # ---------- FORCE COMPACT ROW HEIGHT ----------
        for r in range(20):
            cap.grid_rowconfigure(r, minsize=20)


        # NEW: horizontal container
        spc_holder = tk.Frame(spc_card, bg="#FFFFFF")
        spc_holder.pack(padx=10, pady=10, fill="both", expand=True)

        # FIXED: use spc_holder
        self.table = tksheet.Sheet(
            spc_holder,   # ✅ correct parent
            headers=self.columns,
            height=320,
            show_x_scrollbar=True,
            show_y_scrollbar=True,
            theme="light green"
        )
        self.table.pack(fill="both", expand=True)

        # hide index robustly
        try:
            if hasattr(self.table, "hide_index"):
                self.table.hide_index()
            elif hasattr(self.table, "show_index"):
                self.table.show_index(False)
            elif hasattr(self.table, "set_index_visible"):
                self.table.set_index_visible(False)
            elif hasattr(self.table, "show_row_index"):
                self.table.show_row_index(False)
            else:
                self.table.set_index_width(0)
        except Exception:
            pass

        self.table.enable_bindings((
            "single_select", "row_select", "column_select", "arrowkeys", "copy", "right_click_popup_menu"
        ))
        self.table.pack(fill="both", expand=True)

        # visual tuning
        try:
            self.table.set_options(
                font=("Segoe UI", 11, "normal"),
                table_bg="#FFFFFF",
                grid_color="#e2e8f0",
                row_height=30,
                align="center",
                empty_vertical=True,
                empty_horizontal=True,
                header_bg="#f1f5f9",
                header_fg="#0f172a",
                outline_color="#cbd5e1",
                outline_thickness=1,
            )

            total_cols = len(self.columns)
            for c in range(total_cols):
                self.table.highlight_cells(row=-1, column=c, bg="#f1f5f9", fg="#0f172a")

            total_rows = self.table.get_total_rows()
            for r in range(total_rows):
                bg = "#f8fafc" if r % 2 == 0 else "#FFFFFF"
                self.table.highlight_rows(rows=[r], bg=bg)
                self.table.highlight_cells(row=r, column=0, bg="#e2e8f0", fg="#0f172a")

            self.table.refresh()
        except Exception:
            pass

        # column widths
        try:
            self.table.column_width(0, width=55)
            for i in range(1, len(self.columns)):
                self.table.column_width(i, width=102)
        except Exception:
            pass

        # click handler to select rows by S.No column (same robust approach)
        def _select_row_on_sno_click_improved(event):
            def resolve():
                try:
                    tbl = self.table
                    row = None; col = None
                    try:
                        if hasattr(tbl, "get_row_clicked") and hasattr(tbl, "get_column_clicked"):
                            row = tbl.get_row_clicked(event); col = tbl.get_column_clicked(event)
                    except Exception:
                        row = col = None
                    if row is None:
                        try:
                            if hasattr(tbl, "get_row_col_from_xy"):
                                r, c = tbl.get_row_col_from_xy(event.x, event.y); row, col = r, c
                            elif hasattr(tbl, "get_cell_from_xy"):
                                r, c = tbl.get_cell_from_xy(event.x, event.y); row, col = r, c
                        except Exception:
                            row = col = None
                    if row is None:
                        try:
                            sel = tbl.get_selected_cells()
                            if sel:
                                first = sel[0]
                                if isinstance(first, (list, tuple)) and len(first) >= 2:
                                    row, col = int(first[0]), int(first[1])
                                else:
                                    row = int(first); col = 0
                        except Exception:
                            row = col = None
                    if row is not None and col is not None and int(col) == 0:
                        try:
                            if hasattr(tbl, "select_row"):
                                tbl.select_row(int(row), redraw=True)
                            elif hasattr(tbl, "select_rows"):
                                tbl.select_rows([int(row)])
                            else:
                                if hasattr(tbl, "set_selected_rows"):
                                    tbl.set_selected_rows([int(row)])
                        except Exception:
                            pass
                except Exception:
                    pass
            try:
                self.after(10, resolve)
            except Exception:
                resolve()

        try:
            self.table.unbind("<ButtonRelease-1>")
        except Exception:
            pass
        try:
            self.table.bind("<ButtonRelease-1>", _select_row_on_sno_click_improved, add="+")
            self.table.bind("<Double-Button-1>", _select_row_on_sno_click_improved, add="+")
        except Exception:
            pass

        # ------------------- Histogram area (no S.No) -------------------
        ctk.CTkLabel(scroll_frame, text="📈 Calculations for Histogram",
                     font=("Segoe UI", 13, "bold"), text_color="#1e293b").pack(anchor="w", padx=20, pady=(3,4))

        hist_card = ctk.CTkFrame(scroll_frame, fg_color="#FFFFFF",
                                 border_color="#cbd5e1", border_width=1, corner_radius=8)
        hist_card.pack(fill="x", expand=True, padx=18, pady=(0,14))

        calc_outer = tk.Frame(hist_card, bg="#FFFFFF")
        calc_outer.pack(fill="x", expand=True, padx=8, pady=(12,0))

        # ← calc_columns = 1 label + N data columns + 2 stat columns ("X Max=", value)
        # Default N=5 → 8 columns; changes when user picks N=10 or N=25
        _default_n = 5
        self.calc_columns = [f"C{i}" for i in range(1, _default_n + 4)]

        self.calc_table = tksheet.Sheet(
            calc_outer,
            headers=self.calc_columns,
            height=125,
            show_x_scrollbar=False,
            show_y_scrollbar=False,
            theme="light green",
            show_header=False,
            show_index=False
        )
        self.calc_table.enable_bindings(("single_select", "column_select", "arrowkeys", "copy"))
        self.calc_table.pack(fill="both", expand=True)
        # -------- Second histogram table (6-column metrics) --------
        lower_hist_holder = tk.Frame(hist_card, bg="#FFFFFF")
        lower_hist_holder.pack(padx=8, pady=(0,12), fill="x", expand=True)

        lower_left = tk.Frame(lower_hist_holder, bg="#FFFFFF")
        lower_left.pack(side="left", fill="both", expand=True)


        # ===============================================================
        # STEP 4️⃣  6-column Histogram Table (Cp / Cpk / PPM)
        # ===============================================================

        self.calc_table_small = tksheet.Sheet(
            lower_left,
            headers=[f"C{i}" for i in range(1, 7)],   # 6 columns only
            height=95,
            show_x_scrollbar=False,
            show_y_scrollbar=False,
            show_header=False,
            show_index=False,
            theme="light green"
        ) 

        self.calc_table_small.enable_bindings((
            "single_select", "row_select", "arrowkeys", "copy"
        ))

        self.calc_table_small.pack(fill="both", expand=True)


        # ===============================================================
        # STEP 6️⃣  Load data into 6-column histogram table
        # ===============================================================

        small_data = [
            ["Process width (P)",  "–", "Specification Width (S)", "–", "Total Range", "–"],
            ["Design center (D)", "–", "Interval", "–", "Selecting No. of Classes", "–"],
            ["-", "–", "No. of Readings", "–", "Shift of X bar from 'D'", "–"],
        ]

        self.calc_table_small.set_sheet_data(small_data)
        self.after_idle(self._lock_small_hist_widths)
        self._force_hide_index(self.calc_table_small)

        # ---- Populate Histogram / Frequency Distribution table (NEW) ---
        # Note: this uses vals, Xmin, Xmax, interval variables computed later
        # so actual populate call is inserted in load_from_readings after they are computed.

        # ---- Visual tuning to match upper histogram table ----
        try:
            self.calc_table_small.set_options(
                font=("Segoe UI", 11, "normal"),
                table_bg="#FFFFFF",
                grid_color="#c7d2db",
                row_height=30,
                align="center",
                empty_vertical=True,
                empty_horizontal=True,
                outline_thickness=1,
                outline_color="#94a3b8"
            )

            # ---- Column width mapping to match upper 13-column table ----
            try:
                COL = 102  # single column width of main table

                width_map = [
                    2 * COL,  # col-1
                    2 * COL,  # col-2
                    2 * COL,  # col-3
                    2 * COL,  # col-4
                    3 * COL,  # col-5 (spans 3 columns)
                    2 * COL,  # col-6
                ]

                for i, w in enumerate(width_map):
                    self.calc_table_small.column_width(
                        column=i,
                        width=w,
                        only_set_if_too_small=False
                    )

                self.calc_table_small.refresh()
            except Exception:
                pass


            # Highlight label columns with stronger contrast
            for r in range(3):
                self.calc_table_small.highlight_cells(
                    row=r, column=0, bg="#e2e8f0", fg="#0f172a"
                )
                self.calc_table_small.highlight_cells(
                    row=r, column=1, bg="#f8fafc", fg="#1e293b"
                )
                self.calc_table_small.highlight_cells(
                    row=r, column=2, bg="#e2e8f0", fg="#0f172a"
                )
                self.calc_table_small.highlight_cells(
                    row=r, column=3, bg="#f8fafc", fg="#1e293b"
                )
                self.calc_table_small.highlight_cells(
                    row=r, column=4, bg="#e2e8f0", fg="#0f172a"
                )
                self.calc_table_small.highlight_cells(
                    row=r, column=5, bg="#f8fafc", fg="#1e293b"
                )

            self.calc_table_small.refresh()
        except Exception:
            pass


        # Robustly force-hide any index column regardless of tksheet version
        self._force_hide_index(self.calc_table)

        # Visual options — improved grid, font, and outline
        try:
            self.calc_table.set_options(
                font=("Segoe UI", 11, "normal"),
                table_bg="#FFFFFF",
                grid_color="#c7d2db",
                row_height=32,
                align="center",
                empty_vertical=True,
                empty_horizontal=True,
                outline_thickness=1,
                outline_color="#94a3b8"
            )
        except Exception:
            pass


        # blank histogram default rows — dashes count matches current N
        _init_n = len(self.calc_columns) - 3  # label + n + 2 stat = n+3 cols
        blank_data = [
            ["Xlarge"] + ["–"] * _init_n + ["X Max=", "–"],
            ["Xsmall"] + ["–"] * _init_n + ["X Min=", "–"],
            ["Range"]  + ["–"] * _init_n + ["R-Bar=", "–"],
            ["Avg"]    + ["–"] * _init_n + ["X-Bar=", "–"],
        ]

        # Ensure row size matches expected column count
        expected_cols = len(self.calc_columns)

        for i in range(len(blank_data)):
            row = blank_data[i]
            if len(row) > expected_cols:
                blank_data[i] = row[:expected_cols]
            elif len(row) < expected_cols:
                blank_data[i] = row + [""] * (expected_cols - len(row))

        # Load into histogram table
        self.calc_table.set_sheet_data(blank_data)
        self.calc_table.refresh()

        # Column widths
        try:
            for ci in range(expected_cols):
                self.calc_table.column_width(ci, width=102, only_set_if_too_small=False)
        except:
            pass

        # Apply color-coded stat row highlighting
        self._apply_calc_table_highlights()

        self.status_label = ctk.CTkLabel(
            scroll_frame, text="", font=("Segoe UI", 11), text_color="#1565C0"
        )
        self.status_label.pack(pady=(6, 10))




        # lock histogram widths after idle
        def _lock_calc_widths():
            try:
                column_widths = [102] * (len(self.calc_columns) - 2) + [97, 97]
                for i, w in enumerate(column_widths):
                    try:
                        self.calc_table.column_width(column=i, width=w, only_set_if_too_small=False)
                    except Exception:
                        pass
                self.calc_table.refresh()
            except Exception:
                pass
        self.after_idle(_lock_calc_widths)
        self.after(50, self._update_capability_ui)
        
    def _force_hide_index(self, table):
        try:
            if hasattr(table, "hide_index"):
                table.hide_index()

            if hasattr(table, "show_index"):
                try:
                    table.show_index(False)
                except Exception:
                    pass

            if hasattr(table, "set_index_visible"):
                table.set_index_visible(False)

            if hasattr(table, "show_row_index"):
                try:
                    table.show_row_index(False)
                except Exception:
                    pass

            # Final hard fallback
            if hasattr(table, "set_index_width"):
                try:
                    table.set_index_width(0)
                except Exception:
                    pass
        except Exception:
            pass

        # -------------------------------------------------------------
        # FINAL LAYOUT REVEAL (Fix for piece-by-piece rendering)
        # -------------------------------------------------------------
        # Force layout calculation on the hidden container
        # Force layout calculation on the hidden container
        try:
            self.container.update_idletasks()
        except:
            pass
        # Now show the fully constructed page at once
        self.container.pack(fill="both", expand=True)


        
    def _lock_small_hist_widths(self):
        try:
            COL = 102
            width_map = [
                2 * COL,
                2 * COL,
                2 * COL,
                2 * COL,
                3 * COL,
                2 * COL,
            ]
            for i, w in enumerate(width_map):
                self.calc_table_small.column_width(
                    column=i, width=w, only_set_if_too_small=False
                )
            self.calc_table_small.refresh()
        except Exception:
            pass

    # ---------------------------
    # NEW: Histogram Frequency Table UI + Calculation methods
    # These are class-level methods (not nested) so they can be reused.
    # ---------------------------
    def _build_histogram_frequency_table(self):
        # 1. Create shared horizontal container for Charts (Left) and Table (Right)
        if not hasattr(self, "charts_and_table_row"):
            self.charts_and_table_row = tk.Frame(self.scroll_frame, bg="white")
            self.charts_and_table_row.pack(fill="x", padx=18, pady=(10, 20))
            # Configure grid columns: fixed width for charts, remaining for table
            self.charts_and_table_row.grid_columnconfigure(0, weight=0, minsize=540)  # Chart column (520px chart + 20px padding)
            self.charts_and_table_row.grid_columnconfigure(1, weight=1, minsize=535)  # Table column (flexible)

        # 2. Create the Frequency Holder (hidden from UI, accessed via print or expanded view)
        self.freq_holder = tk.Frame(self.charts_and_table_row, bg="white")
        # self.freq_holder.grid(row=0, column=1, sticky="nw", padx=(16, 0))

        headers = ["INTERVAL FROM", "INTERVAL TO", "CUM FREQ", "FREQ"]
        TOTAL_WIDTH = 450 

        try:
            self.freq_table = tksheet.Sheet(
                self.freq_holder,
                headers=headers,
                height=340, # Match chart height
                width=TOTAL_WIDTH,
                show_x_scrollbar=False,
                show_y_scrollbar=False,
                theme="light green",
                show_index=False
            )
            self.freq_table.pack()
            COL_WIDTHS = [115, 115, 95, 95]
            for i, w in enumerate(COL_WIDTHS):
                self.freq_table.column_width(i, width=w, only_set_if_too_small=False)

            self.freq_table.set_index_width(0)
            self.freq_table.refresh()

            
            # Apply visual styles (omitted for brevity, keep your existing set_options)
            self.freq_table.set_index_width(55)
            self._force_hide_index(self.freq_table) # Use your existing helper
            
        except Exception as e:
            print(f"Freq Table Error: {e}")


    def _compute_histogram_frequency(self, vals, Xmin_val, Xmax_val, interval):
        """
        Compute chained intervals and Excel-style cumulative frequencies (FREQUENCY behavior).

        Strict interval generation rules:
          - Row1 Lower = Xmin - interval
          - Row1 Upper = Lower + interval
          - Row2 Lower = previous Upper
          - Row i Upper = Lower + interval
          - Stop when Upper >= Xmax

        CUM FREQ(i): count of values <= Upper(i)  (Excel FREQUENCY-like cumulative behavior)
        FREQ(i): difference between successive cumulative frequencies (first row equals cum1)

        Returns: list of rows [interval_from (str), interval_to (str), cum_freq (int), freq (int)]
                 - numeric interval bounds formatted to 4 decimal places for display
        """
        rows_out = []
        try:
            # Basic validation
            if vals is None or interval is None:
                return rows_out

            # Build sorted numeric list for efficient cumulative counts
            numeric_vals = []
            for v in vals:
                try:
                    numeric_vals.append(float(v))
                except Exception:
                    continue

            if not numeric_vals:
                return rows_out

            numeric_vals.sort()

            import bisect

            # Start Lower as Xmin - interval (per spec)
            lower = float(Xmin_val) - float(interval)
            prev_cum = 0

            def fmt_num(x):
                try:
                    return f"{float(x):.5f}"
                except Exception:
                    return str(x)

            while True:
                upper = lower + float(interval)
                # CUM FREQ: count of values <= upper (bisect_right)
                cum = bisect.bisect_right(numeric_vals, upper)
                # FREQ: difference from previous cumulative
                freq = int(cum - prev_cum) if cum >= prev_cum else 0

                rows_out.append([fmt_num(lower), fmt_num(upper), int(cum), int(freq)])

                # Stop when upper >= Xmax (inclusive)
                try:
                    if upper >= float(Xmax_val):
                        break
                except Exception:
                    break

                # advance
                prev_cum = cum
                lower = upper

        except Exception as e:
            # On any error, return what we've built so far (or empty)
            print("Histogram frequency compute error:", e)

        return rows_out


    def _populate_histogram_frequency_table(self, freq_rows):
        """
        Ensure the frequency table exists (build if needed) and populate it with freq_rows.
        freq_rows should be a list of lists as returned by _compute_histogram_frequency.
        """
        self._last_hist_freq_rows = freq_rows
        # Lazy-build the UI if not already present
        if not hasattr(self, "freq_table") or self.freq_table is None:
            try:
                self._build_histogram_frequency_table()
            except Exception:
                pass

        if not getattr(self, "freq_table", None):
            return

        try:
            # replace sheet data and refresh view
            self.freq_table.set_sheet_data(freq_rows)
            try:
                self.freq_table.refresh()
            except Exception:
                pass
        except Exception as e:
            print("Failed to populate histogram frequency table:", e)

    # ------------------------------
    # Charts generation
    # ------------------------------
    # ------------------------------
    # Threaded Analysis Logic
    # ------------------------------
    def load_from_readings(self, readings):
        """
        readings: list of floats (or strings convertible to floats)
        Refactored to run heavy analysis in a background thread.
        1. Setup initial table immediately (fast).
        2. Show loading overlay.
        3. Start thread.
        """
        try:
            # 1. Normalize data (Fast)
            vals = []
            for v in readings:
                try:
                    vals.append(float(v))
                except Exception:
                    pass

            n = 10
            if hasattr(self, "n_size_combo"):
                try: n = int(self.n_size_combo.get())
                except: pass

            total = len(vals)
            usable = total - (total % n)
            
            # Basic validation
            if usable <= 0:
                self._reset_to_blank_state()
                return

            vals = vals[:usable]

            # 2. Populate Main Table (Fast enough to do on main thread usually, 
            # or could be deferred. We do it here to show "something" immediately)
            table_data = []
            row_no = 0
            for i in range(0, len(vals), n):
                row_no += 1
                group = vals[i:i+n]
                row = [row_no] + [f"{x:.5f}" for x in group]
                table_data.append(row)

            self.table.set_sheet_data(table_data)
            self.after_idle(self._lock_main_table_widths)

            # 3. Show Loading
            self._show_loading_over_charts()

            # 4. Prepare data for thread
            # Need tolerance inputs for calculations
            air = getattr(self.app, "last_report_filters", {}).get("airgauge", "All")
            ch  = getattr(self.app, "last_report_filters", {}).get("channel", "All")
            
            # Run in thread
            import threading
            t = threading.Thread(target=self._run_analysis_thread, 
                                 args=(vals, air, ch, n), 
                                 daemon=True)
            t.start()

        except Exception as e:
            print("Load from readings failed:", e)
            self._hide_loading_over_charts()

    def _reset_to_blank_state(self):
        try:
            n = 10
            if hasattr(self, "n_size_combo"):
                try: n = int(self.n_size_combo.get())
                except: pass
            
            self.table.set_sheet_data([])
            blank_data = [
                ["Xlarge"] + ["–"] * n + ["X Max=", "–"],
                ["Xsmall"] + ["–"] * n + ["X Min=", "–"],
                ["Range"]  + ["–"] * n + ["R-Bar=", "–"],
                ["Avg"]    + ["–"] * n + ["X-Bar=", "–"],
            ]
            for i in range(len(blank_data)):
                blank_data[i] = blank_data[i][:len(self.calc_columns)]
            self.calc_table.set_sheet_data(blank_data)
            if hasattr(self, "status_label"):
                self.status_label.configure(text="No complete 10-value rows found.")
        except: pass

    def _lock_main_table_widths(self):
        try:
            SNO_WIDTH = 55
            self.table.column_width(0, width=SNO_WIDTH, only_set_if_too_small=False)
            for i in range(1, len(self.columns)):
                self.table.column_width(i, width=102, only_set_if_too_small=False)
            self.table.refresh()
            if hasattr(self, "canvas"):
                self.canvas.yview_moveto(0.0)
        except Exception:
            pass

    def _on_n_size_changed(self, choice):
        try:
            n = int(choice)
            # Update columns
            self.columns = ["S.No"] + [f"C{i}" for i in range(1, n + 1)]
            self.table.headers(self.columns)
            
            self.calc_columns = [f"C{i}" for i in range(1, n + 4)]
            self.calc_table.headers(self.calc_columns)
            
            # Reload readings
            if hasattr(self, "readings"):
                self.load_from_readings(self.readings)
                
            # Base header height approx 20px, each row 30px
            new_height = 20 + (n * 30)
            self.table.config(height=new_height)
        except Exception as e:
            print("Failed to resize table:", e)


    # ------------------------------
    # Background Worker
    # ------------------------------
    def _run_analysis_thread(self, vals, air, ch, n):
        """
        Executed in a separate thread. 
        Performs all calculations and generates chart images.
        """
        try:
            # A. Get Tolerances (File I/O)
            low_tol, high_tol = self._get_tolerance_for_airgauge(air, ch)
            
            # B. Core Calculations
            # 1. Table columnar (Xmax, Xmin, etc.) - needed for Calc Table
            rows = [vals[i:i + n] for i in range(0, len(vals), n)]
            numeric_rows = [ [float(x) for x in r] for r in rows]
            cols = list(zip(*numeric_rows))
            
            stats_res = {
                "xlarge": [max(c) if c else 0.0 for c in cols],
                "xsmall": [min(c) if c else 0.0 for c in cols],
                "rng":    [(max(c) - min(c)) if c else 0.0 for c in cols],
                "avg":    [statistics.mean(c) if c else 0.0 for c in cols],
                "Xmax":   max(max(c) for c in cols),
                "Xmin":   min(min(c) for c in cols),
                "Rbar":   statistics.mean([max(c) - min(c) for c in cols]),
                "Xbar":   statistics.mean([statistics.mean(c) for c in cols])
            }
            
            # 2. Histogram Calc (Sturges etc)
            N = len(vals)
            process_width = stats_res["Rbar"]
            total_range = stats_res["Xmax"] - stats_res["Xmin"]
            k = round(1 + 3.322 * math.log10(N)) if N > 1 else 1
            interval = (total_range / k) if k > 0 else 0
            
            hist_params = {
                "N": N,
                "process_width": process_width,
                "total_range": total_range,
                "k": k,
                "interval": interval,
                "LTL": low_tol,
                "UTL": high_tol,
                "Xbar": stats_res["Xbar"]
            }

            # 3. SPC Metrics (Cp, Cpk)
            spc_metrics = self._compute_spc_metrics(vals, n)
            
            # 4. PP Metrics
            pp_metrics = {}
            tol_valid = False
            try:
                ltl_f = float(low_tol)
                utl_f = float(high_tol)
                tol_valid = True
                pp_metrics = self._compute_pp_metrics(vals, ltl_f, utl_f)
            except Exception:
                pp_metrics = self._compute_pp_metrics(vals, None, None)

            # 5. GENERATE CHARTS (Thread-Safe Way)
            # We must use Figure/FigureCanvas, NOT plt.plot()
            chart_paths = self._generate_charts_thread_safe(
                vals, 
                stats_res["avg"],   # xbars
                stats_res["rng"],   # ranges
                stats_res["Xbar"],  # xbarbar
                stats_res["Rbar"],  # rbar
                spc_metrics,
                interval
            )
            
            # 6. Frequency Table Data
            freq_rows = self._compute_histogram_frequency(vals, stats_res["Xmin"], stats_res["Xmax"], interval)
            
            # 7. Histogram Interval Image (Optional)
            hist_interval_path = None
            if hasattr(self, "_generate_histogram_from_frequency"):
                 hist_interval_path = self._generate_histogram_from_frequency(freq_rows)

            # 8. Run Chart Image
            run_chart_path = self._generate_run_chart_image(
                vals, low_tol, high_tol
            )

            # Pack results
            result = {
                "stats_res": stats_res,
                "hist_params": hist_params,
                "spc_metrics": spc_metrics,
                "pp_metrics": pp_metrics,
                "chart_paths": chart_paths,
                "freq_rows": freq_rows,
                "hist_interval_path": hist_interval_path,
                "tol_valid": tol_valid,
                "xbars": stats_res["avg"],
                "ranges": stats_res["rng"],
                "run_chart_path": run_chart_path,
                "run_chart_ltl": low_tol,
                "run_chart_utl": high_tol,
                "run_chart_vals": list(vals),   # raw readings for expand view
            }

            # Schedule UI Update on Main Thread
            self.after(10, lambda: self._on_analysis_complete(result))

        except Exception as e:
            print("Analysis Thread Error:", e)
            import traceback
            traceback.print_exc()
            self.after(10, self._hide_loading_over_charts)

    def _generate_charts_thread_safe(self, vals, xbars, ranges, xbarbar, rbar, metrics, interval):
        """
        Generates plots using OO interface for thread safety.
        Returns (xbar_path, rbar_path, hist_path)
        """
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        import matplotlib.patheffects as path_effects
        
        tmp_dir = tempfile.gettempdir()
        x_indices = list(range(1, len(xbars) + 1))
        
        # --- Helper: Save Figure ---
        def save_fig(fig, path):
            canvas = FigureCanvasAgg(fig)
            fig.subplots_adjust(left=0.10, right=0.95, top=0.9, bottom=0.20) # Better centered plot area
            fig.patch.set_alpha(0.0)
            canvas.print_figure(path, dpi=100)
            
        def style_ax(ax):
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['left'].set_color('#9E9E9E')
            ax.spines['bottom'].set_color('#9E9E9E')
            ax.tick_params(colors='#616161')
            ax.xaxis.label.set_color('#1E293B')
            ax.yaxis.label.set_color('#1E293B')
            try:
                ax.ticklabel_format(useOffset=False, style='plain', axis='y')
            except Exception:
                pass

        def plot_styled_chart(ax, data, central_val, ucl, lcl, ylabel, title_text):
            COLOR_GREEN = "#00B074"
            COLOR_ORANGE = "#FF7B00"
            BG_GREEN = "#E8F5E9"
            BG_ORANGE = "#FFF3E0"
            
            COLOR_RED = "#EF4444"
            COLOR_YELLOW = "#EAB308"

            COLOR_CENTRAL = COLOR_GREEN
            COLOR_UCL = COLOR_RED
            COLOR_LCL = COLOR_YELLOW
            
            # Draw dashed lines stopping at the last data point
            ax.plot([0.5, len(data)], [central_val, central_val], linestyle="--", color=COLOR_CENTRAL, alpha=0.6, linewidth=1.5)
            if ucl is not None:
                ax.plot([0.5, len(data)], [ucl, ucl], linestyle="--", color=COLOR_UCL, alpha=0.6, linewidth=1.5)
            if lcl is not None:
                ax.plot([0.5, len(data)], [lcl, lcl], linestyle="--", color=COLOR_LCL, alpha=0.6, linewidth=1.5)
                
            ax.text(len(data) + 0.6, central_val, f"{ylabel}-BAR {central_val:.4f}", color=COLOR_CENTRAL, va='center', fontweight='bold', fontsize=9)
            if ucl is not None:
                ax.text(len(data) + 0.6, ucl, f"UCL {ucl:.4f}", color=COLOR_UCL, va='center', fontweight='bold', fontsize=9)
            if lcl is not None:
                ax.text(len(data) + 0.6, lcl, f"LCL {lcl:.4f}", color=COLOR_LCL, va='center', fontweight='bold', fontsize=9)

            vals_for_limits = data[:]
            if ucl is not None: vals_for_limits.append(ucl)
            if lcl is not None: vals_for_limits.append(lcl)
            vals_for_limits.append(central_val)
            
            y_min = min(vals_for_limits) if vals_for_limits else 0
            y_max = max(vals_for_limits) if vals_for_limits else 1
            y_range = y_max - y_min
            if y_range == 0: y_range = 1
            
            ax.set_ylim(y_min - y_range*0.08, y_max + y_range*0.2)
            
            for i in range(len(data)):
                val = data[i]
                color = COLOR_GREEN if val >= central_val else COLOR_ORANGE
                bg_color = BG_GREEN if val >= central_val else BG_ORANGE
                
                ax.axvspan(i + 0.5, i + 1.5, color=bg_color, alpha=0.6)
                
                ax.plot(i + 1, val, marker="o", color=color, markersize=8, zorder=3)
                
                if i > 0:
                    prev_val = data[i-1]
                    ax.plot([i, i+1], [prev_val, val], color=color, linewidth=2, zorder=2)
                    
                txt = ax.text(i + 1, val + y_range*0.08, f"{val:.4f}", color=color, ha='center', va='bottom', fontweight='bold', fontsize=7)
                txt.set_path_effects([path_effects.withStroke(linewidth=3, foreground='white')])
                
            ax.set_xlim(0.5, len(data) + 2.0)
            ax.set_xticks(range(1, len(data) + 1))
            ax.set_xlabel("Sample")
            # Remove left side content (y-axis label)
            ax.set_ylabel("")
            style_ax(ax)

        # 1. X-Bar Chart
        fig1 = Figure(figsize=(6.5, 3.2), dpi=100)
        ax1 = fig1.add_subplot(111)
        xbars_f = [float(x) for x in xbars]
        plot_styled_chart(ax1, xbars_f, float(xbarbar), metrics.get("ucl_x"), metrics.get("lcl_x"), "X", "X - Bar Chart")
        xbar_path = os.path.join(tmp_dir, "xbar_chart.png")
        save_fig(fig1, xbar_path)
        
        # 2. R-Bar Chart
        fig2 = Figure(figsize=(6.5, 3.2), dpi=100)
        ax2 = fig2.add_subplot(111)
        ranges_f = [float(x) for x in ranges]
        plot_styled_chart(ax2, ranges_f, float(rbar), metrics.get("ucl_r"), metrics.get("lcl_r"), "R", "R - Bar Chart")
        rbar_path = os.path.join(tmp_dir, "rbar_chart.png")
        save_fig(fig2, rbar_path)
        
        # 3. Histogram
        try:
            bins_count = round(1 + 3.322 * math.log10(len(vals)))
        except: 
            bins_count = 10

        fig3 = Figure(figsize=(6, 2.8), dpi=100)
        ax3 = fig3.add_subplot(111)
        ax3.hist(vals, bins=bins_count, edgecolor="black")
        ax3.set_title("Histogram")
        ax3.set_xlabel("Measurement")
        ax3.set_ylabel("Frequency")
        fig3.tight_layout()
        
        hist_path = os.path.join(tmp_dir, "histogram.png")
        canvas3 = FigureCanvasAgg(fig3)
        canvas3.print_figure(hist_path, dpi=100)
        
        return xbar_path, rbar_path, hist_path

    # ------------------------------
    # Completion Handler (Main Thread)
    # ------------------------------
    def _on_analysis_complete(self, res):
        """
        Called when background thread finishes.
        Updates ALL UI elements first, forces a full repaint, then — and
        only then — dismisses the loading overlay so the page appears
        complete in a single instant (no one-by-one content rendering).
        """
        try:
            # ── Unpack results from thread ────────────────────────────
            stats = res["stats_res"]
            hp    = res["hist_params"]
            spc   = res["spc_metrics"]
            pp    = res["pp_metrics"]
            charts       = res["chart_paths"]
            freq_rows    = res["freq_rows"]
            hist_int_path = res["hist_interval_path"]
            tol_valid    = res["tol_valid"]

            # ── 1. Fill Calc Table ────────────────────────────────────
            disp_xlarge = [f"{v:.5f}" for v in stats["xlarge"]]
            disp_xsmall = [f"{v:.5f}" for v in stats["xsmall"]]
            disp_rng    = [f"{v:.5f}" for v in stats["rng"]]
            disp_avg    = [f"{v:.5f}" for v in stats["avg"]]

            calc_data = [
                ["Xlarge"] + disp_xlarge + ["X Max=", f"{stats['Xmax']:.5f}"],
                ["Xsmall"] + disp_xsmall + ["X Min=", f"{stats['Xmin']:.5f}"],
                ["Range"]  + disp_rng    + ["R-Bar=", f"{stats['Rbar']:.5f}"],
                ["Avg"]    + disp_avg    + ["X-Bar=", f"{stats['Xbar']:.5f}"],
            ]
            for i in range(len(calc_data)):
                calc_data[i] = calc_data[i][:len(self.calc_columns)]

            self.calc_table.set_sheet_data(calc_data)
            self._apply_calc_table_highlights()
            self._lock_calc_widths_helper()

            # ── 2. Fill Small Histogram Table ─────────────────────────
            def f(v): return "–" if v is None else f"{v:.7f}"

            design_center = spec_width = shift_xbar = None
            if tol_valid:
                ltl = float(hp["LTL"])
                utl = float(hp["UTL"])
                design_center = (ltl + utl) / 2
                spec_width    = utl - ltl
                shift_xbar    = hp["Xbar"] - design_center

            small_data = [
                ["Process width (P)",  f(hp["process_width"]),
                 "Specification Width (S)", f(spec_width),
                 "Total Range (R)", f(hp["total_range"])],

                ["Design center (D)", f(design_center),
                 "Interval", f(hp["interval"]),
                 "Selecting No. of Classes", str(hp["k"])],

                ["-", "–",
                 "No. of Readings", str(hp["N"]),
                 "Shift of X\u0304 from 'D'", f(shift_xbar)],
            ]
            self.calc_table_small.set_sheet_data(small_data)
            self.after_idle(self._lock_small_hist_widths)

            # ── 3. Update Tolerance Labels ────────────────────────────
            self.val_ltl.configure(text=str(hp["LTL"]))
            self.val_utl.configure(text=str(hp["UTL"]))

            # ── 4. Update SPC Metrics (Cp, Cpk, UCL/LCL …) ──────────
            self._last_spc_metrics = spc
            try:
                self.cap_ucl_x.configure(text=f(spc.get("ucl_x")))
                self.cap_lcl_x.configure(text=f(spc.get("lcl_x")))
                self.cap_ucl_r.configure(text=f(spc.get("ucl_r")))
                self.cap_lcl_r.configure(text=f(spc.get("lcl_r")))
                self.cap_sigma.configure(text=f(spc.get("sigma")))
                self.cap_cp.configure(text=f(spc.get("cp")))
                self.cap_cpk.configure(text=f(spc.get("cpk")))
                self.cap_cpk_l.configure(text=f(spc.get("cpk_l")))
                self.cap_cpk_u.configure(text=f(spc.get("cpk_u")))
                self._update_cpk_status_text(spc.get("cpk"))
            except Exception:
                pass

            # ── 5. Update PP Metrics ──────────────────────────────────
            if pp:
                self.pp_stddev.configure(text=f(pp.get("std")))
                self.pp_p.configure(text=f(pp.get("pp")))
                self.pp_ppk.configure(text=f(pp.get("ppk")))
                self.pp_ppk_l.configure(text=f(pp.get("ppk_l")))
                self.pp_ppk_u.configure(text=f(pp.get("ppk_u")))

            # ── 6. Populate Frequency Table ───────────────────────────
            self._populate_histogram_frequency_table(freq_rows)

            # ── 7. Build Chart UI (loads PNG images from disk) ────────
            self._xbar_img_path, self._rbar_img_path, self._hist_img_path = charts
            if hist_int_path:
                self._hist_interval_img_path = hist_int_path
            self._build_spc_chart_ui()

            # ── 7.2 Build Run Chart UI ──────────────────────────────
            run_chart_path = res.get("run_chart_path")
            # Store raw data for the expand view
            self._run_chart_vals = res.get("run_chart_vals", [])
            self._run_chart_ltl  = res.get("run_chart_ltl")
            self._run_chart_utl  = res.get("run_chart_utl")
            if run_chart_path and os.path.exists(run_chart_path):
                self._build_run_chart_ui(run_chart_path)

            # ── 7.5 Populate Graph Data Tables ─────────────────────────
            try:
                xbars_data = res.get("xbars", [])
                ranges_data = res.get("ranges", [])
                xbar_table_data = []
                rbar_table_data = []
                
                for i in range(max(len(xbars_data), len(ranges_data))):
                    xb_val = xbars_data[i] if i < len(xbars_data) else "–"
                    r_val = ranges_data[i] if i < len(ranges_data) else "–"
                    try: xb_str = f"{float(xb_val):.5f}"
                    except: xb_str = str(xb_val)
                    try: r_str = f"{float(r_val):.5f}"
                    except: r_str = str(r_val)
                    
                    if i < len(xbars_data):
                        xbar_table_data.append([i + 1, xb_str])
                    if i < len(ranges_data):
                        rbar_table_data.append([i + 1, r_str])
                
                self._xbar_table_data = xbar_table_data
                self._rbar_table_data = rbar_table_data
                
                if hasattr(self, "xbar_data_table"):
                    self.xbar_data_table.set_sheet_data(xbar_table_data)
                    self.xbar_data_table.refresh()
                if hasattr(self, "rbar_data_table"):
                    self.rbar_data_table.set_sheet_data(rbar_table_data)
                    self.rbar_data_table.refresh()
            except Exception as e:
                print("Failed to populate graph data tables:", e)

            # ── 8. Clear status text ──────────────────────────────────
            if hasattr(self, "status_label"):
                self.status_label.configure(text="")

            # ── 9. Force Tkinter to finish ALL pending redraws ────────
            # update_idletasks() flushes every pending configure/pack/grid
            # call so every widget is fully painted BEFORE the overlay
            # fades away.  This is the key step that prevents the
            # "content appearing one-by-one" effect.
            self.update_idletasks()

            # ── 10. NOW dismiss overlays — page is 100% ready ─────────
            # Both the inner chart overlay and the global app overlay are
            # removed only after all data is visible.
            self._hide_loading_over_charts()

            if hasattr(self.app, "_dismiss_overlay_callback") and self.app._dismiss_overlay_callback:
                self.app._dismiss_overlay_callback()
                self.app._dismiss_overlay_callback = None

        except Exception as e:
            print("UI Update Failed:", e)
            import traceback
            traceback.print_exc()
            # Safety: always dismiss overlays even on error
            try:
                self._hide_loading_over_charts()
            except Exception:
                pass
            try:
                if hasattr(self.app, "_dismiss_overlay_callback") and self.app._dismiss_overlay_callback:
                    self.app._dismiss_overlay_callback()
                    self.app._dismiss_overlay_callback = None
            except Exception:
                pass


    def _apply_calc_table_highlights(self):
        """Apply color-coded highlighting for X Max, X Min, R-Bar, X-Bar stat rows."""
        try:
            # Use actual sheet column count (handles N=5, 10, 25 dynamically)
            try:
                total_cols = self.calc_table.get_total_columns()
            except Exception:
                total_cols = len(self.calc_columns)
            if total_cols < 3:
                return

            last1 = total_cols - 2  # stat label column (X Max=, X Min=, etc.)
            last2 = total_cols - 1  # stat value column

            # Lighter pastel color schemes per stat row: (label_bg, label_fg, value_bg, value_fg)
            stat_colors = [
                ("#dcfce7", "#166534", "#f0fdf4", "#166534"),  # Row 0: X Max — Light green
                ("#fef9c3", "#854d0e", "#fefce8", "#854d0e"),  # Row 1: X Min — Light amber
                ("#dbeafe", "#1e40af", "#eff6ff", "#1e40af"),  # Row 2: R-Bar — Light blue
                ("#f3e8ff", "#6b21a8", "#faf5ff", "#6b21a8"),  # Row 3: X-Bar — Light purple
            ]

            num_rows = min(4, self.calc_table.get_total_rows())
            for r in range(num_rows):
                # First column (Xlarge/Xsmall/Range/Avg label) — bold slate
                self.calc_table.highlight_cells(row=r, column=0, bg="#e2e8f0", fg="#0f172a")

                # Data columns — subtle uniform background
                for col in range(1, last1):
                    self.calc_table.highlight_cells(row=r, column=col, bg="#f8fafc", fg="#334155")

                # Stat label & value columns — light pastel color-coded per row
                lbl_bg, lbl_fg, val_bg, val_fg = stat_colors[r]
                self.calc_table.highlight_cells(row=r, column=last1, bg=lbl_bg, fg=lbl_fg)
                self.calc_table.highlight_cells(row=r, column=last2, bg=val_bg, fg=val_fg)

            self.calc_table.refresh()
        except Exception:
            pass

    def _lock_calc_widths_helper(self):
         try:
            try:
                total_cols = self.calc_table.get_total_columns()
            except Exception:
                total_cols = len(self.calc_columns)
            if total_cols >= 3:
                column_widths = [102] * (total_cols - 2) + [97, 97]
                for i, w in enumerate(column_widths):
                    self.calc_table.column_width(column=i, width=w, only_set_if_too_small=False)
            # Re-apply color-coded highlights after width changes
            self._apply_calc_table_highlights()
            self.calc_table.refresh()
         except: pass

    # ------------------------------
    # Loading Overlay Helpers
    # ------------------------------
    def _show_loading_over_charts(self):
        try:
            if hasattr(self, "loading_overlay") and self.loading_overlay.winfo_exists():
                return
            
            # Create an overlay frame on top of the charts area
            # We'll place it relative to the 'spc_row' or scroll_frame 
            # ideally covering the chart area.
            # Simplified: Just create a centered toplevel-like frame or pack at top
            
            self.loading_overlay = ctk.CTkFrame(self, fg_color="rgba(255,255,255,0.7)", corner_radius=8)
            self.loading_overlay.place(relx=0.5, rely=0.5, anchor="center")
            
            lbl = ctk.CTkLabel(self.loading_overlay, text="⟳ Calculating & Plotting...", 
                               font=("Segoe UI", 18, "bold"), text_color="#1565C0")
            lbl.pack(padx=30, pady=20)
            
            # Disable interactions if needed
            
        except Exception: 
            pass

    def _hide_loading_over_charts(self):
        try:
            if hasattr(self, "loading_overlay"):
                self.loading_overlay.destroy()
                del self.loading_overlay
        except Exception:
            pass
            
    def _open_expanded_chart(self, chart_type):
        import customtkinter as ctk
        import tkinter as tk
        import tksheet
        from PIL import Image
        
        top = tk.Toplevel(self)
        top.title(f"{chart_type} Expanded View")
        # Screen-relative sizing: cap at 1100x800, shrink on smaller screens
        _sw = top.winfo_screenwidth()
        _sh = top.winfo_screenheight()
        _pw = min(1100, _sw - 100)
        _ph = min(800, _sh - 100)
        _px = (_sw - _pw) // 2
        _py = (_sh - _ph) // 2
        top.geometry(f"{_pw}x{_ph}+{_px}+{_py}")
        top.configure(bg="#F8FAFC")
        
        lbl = tk.Label(top, text=f"{chart_type} Expanded View", font=("Arial", 16, "bold"), bg="#F8FAFC", fg="#1E293B")
        lbl.pack(pady=20)
        
        if chart_type == "Histogram":
            img_path = getattr(self, "_hist_interval_img_path", None)
            try:
                pil_img = Image.open(img_path)
                c_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(1000, 350))
                lbl_img = ctk.CTkLabel(top, image=c_img, text="")
                lbl_img.image = c_img
                lbl_img.pack(pady=10)
            except Exception: pass
            
            tbl_frame = tk.Frame(top, bg="white")
            tbl_frame.pack(fill="both", expand=True, padx=40, pady=20)
            
            data = getattr(self, "_last_hist_freq_rows", [])
            sheet = tksheet.Sheet(
                tbl_frame, headers=["INTERVAL FROM", "INTERVAL TO", "CUM FREQ", "FREQ"],
                data=data, theme="light green", show_x_scrollbar=False, show_y_scrollbar=True
            )
            sheet.pack(fill="both", expand=True)
            try:
                for i in range(4): sheet.column_width(i, width=150)
            except: pass
            return

        if chart_type == "RunChart":
            # Larger window for run chart
            top.geometry(f"{min(1300, top.winfo_screenwidth()-60)}x{min(860, top.winfo_screenheight()-60)}+{(top.winfo_screenwidth()-min(1300,top.winfo_screenwidth()-60))//2}+{(top.winfo_screenheight()-min(860,top.winfo_screenheight()-60))//2}")
            top.title("Run Chart — Expanded View")
            lbl.configure(text="Run Chart — All Readings vs Tolerance", font=("Arial", 14, "bold"))

            vals_data = getattr(self, "_run_chart_vals", [])
            ltl_v = getattr(self, "_run_chart_ltl", None)
            utl_v = getattr(self, "_run_chart_utl", None)

            if not vals_data:
                tk.Label(top, text="No run chart data available.",
                         font=("Arial", 12), bg="#F8FAFC", fg="#64748B").pack(pady=40)
                return

            try:
                ltl_f = float(ltl_v) if ltl_v and str(ltl_v).strip() not in ("", "–", "0", "0.0") else None
            except Exception:
                ltl_f = None
            try:
                utl_f = float(utl_v) if utl_v and str(utl_v).strip() not in ("", "–", "0", "0.0") else None
            except Exception:
                utl_f = None

            CHUNK = 10
            total = len(vals_data)
            mean_val = sum(vals_data) / total if vals_data else 0

            try:
                from matplotlib.figure import Figure
                from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
                import matplotlib.patheffects as pe

                COLOR_BLUE  = "#3B82F6"
                COLOR_GREEN = "#10B981"
                COLOR_RED   = "#EF4444"
                COLOR_AMBER = "#F59E0B"
                COLOR_MEAN  = "#6366F1"

                # 1.4 inches per reading so 10 readings ≈ 14 inches visible
                fig_w = max(14, total * 1.4)
                fig = Figure(figsize=(fig_w, 7), dpi=100)
                fig.patch.set_facecolor("white")
                ax = fig.add_subplot(111)

                x = list(range(1, total + 1))

                if ltl_f is not None and utl_f is not None:
                    ax.axhspan(ltl_f, utl_f, alpha=0.07, color=COLOR_GREEN, zorder=0)
                if utl_f is not None:
                    ax.axhline(utl_f, linestyle="--", color=COLOR_RED, linewidth=2, alpha=0.85, label=f"UTL: {utl_f:.4f}")
                if ltl_f is not None:
                    ax.axhline(ltl_f, linestyle="--", color=COLOR_AMBER, linewidth=2, alpha=0.85, label=f"LTL: {ltl_f:.4f}")
                ax.axhline(mean_val, linestyle="-.", color=COLOR_MEAN, linewidth=1.8, alpha=0.75, label=f"Mean: {mean_val:.4f}")
                ax.plot(x, vals_data, color=COLOR_BLUE, linewidth=2.0, zorder=2, alpha=0.7)

                all_y = list(vals_data)
                if ltl_f: all_y.append(ltl_f)
                if utl_f: all_y.append(utl_f)
                y_min = min(all_y) if all_y else 0
                y_max = max(all_y) if all_y else 1
                y_range = (y_max - y_min) if y_max != y_min else 1

                for i, val in enumerate(vals_data):
                    out = (ltl_f is not None and val < ltl_f) or (utl_f is not None and val > utl_f)
                    dot_color = COLOR_RED if out else COLOR_GREEN
                    ax.plot(i + 1, val, marker="o", color=dot_color, markersize=10,
                            zorder=4, markeredgecolor="white", markeredgewidth=1.5)
                    txt = ax.text(i + 1, val + y_range * 0.05, f"{val:.4f}",
                                  ha="center", va="bottom", fontsize=9, fontweight="bold", color=dot_color)
                    txt.set_path_effects([pe.withStroke(linewidth=3, foreground="white")])

                ax.set_ylim(y_min - y_range * 0.18, y_max + y_range * 0.28)
                ax.set_xlim(0.3, total + 0.7)
                ax.set_xticks(x)
                ax.set_xticklabels([str(i) for i in x], fontsize=10)
                ax.set_xlabel("Reading Number", fontsize=12, color="#475569")
                ax.set_ylabel("Value", fontsize=12, color="#475569")
                ax.set_title(f"Run Chart — {total} Readings  |  {CHUNK} readings visible at a time",
                             fontsize=14, fontweight="bold", color="#1E293B", pad=14)
                ax.spines["top"].set_visible(False)
                ax.spines["right"].set_visible(False)
                ax.spines["left"].set_color("#CBD5E1")
                ax.spines["bottom"].set_color("#CBD5E1")
                ax.tick_params(colors="#64748B", labelsize=10)
                ax.grid(axis="y", alpha=0.3, color="#CBD5E1")
                ax.grid(axis="x", alpha=0.12, color="#CBD5E1")
                try:
                    ax.ticklabel_format(useOffset=False, style="plain", axis="y")
                except Exception:
                    pass
                ax.legend(loc="upper right", fontsize=10, framealpha=0.85)
                fig.subplots_adjust(left=0.06, right=0.97, top=0.88, bottom=0.14)

                # Scrollable frame
                outer = tk.Frame(top, bg="#F8FAFC")
                outer.pack(fill="both", expand=True, padx=10, pady=(0, 4))

                h_scroll = tk.Scrollbar(outer, orient="horizontal")
                h_scroll.pack(side="bottom", fill="x")

                canvas_widget = tk.Canvas(outer, bg="#F8FAFC",
                                          xscrollcommand=h_scroll.set,
                                          highlightthickness=0)
                canvas_widget.pack(side="top", fill="both", expand=True)
                h_scroll.config(command=canvas_widget.xview)

                mpl_canvas = FigureCanvasTkAgg(fig, master=canvas_widget)
                mpl_canvas.draw()
                mpl_widget = mpl_canvas.get_tk_widget()

                fig_px_w = int(fig_w * 100)
                fig_px_h = int(7 * 100)
                canvas_widget.create_window(0, 0, anchor="nw", window=mpl_widget, width=fig_px_w, height=fig_px_h)
                canvas_widget.configure(scrollregion=(0, 0, fig_px_w, fig_px_h))
                mpl_widget.configure(width=fig_px_w, height=fig_px_h)
                canvas_widget.xview_moveto(0.0)

                tk.Label(top, text=f"↔  Scroll horizontally to navigate all {total} readings  |  {CHUNK} readings visible at a time",
                         font=("Segoe UI", 10), bg="#F8FAFC", fg="#64748B").pack(pady=(0, 6))

            except Exception as ex:
                print("RunChart expanded render failed:", ex)
                import traceback; traceback.print_exc()
                img_path = getattr(self, "_run_chart_img_path", None)
                if img_path:
                    try:
                        pil_img = Image.open(img_path)
                        c_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(1000, 400))
                        lbl_img = ctk.CTkLabel(top, image=c_img, text="")
                        lbl_img.image = c_img
                        lbl_img.pack(pady=10, fill="both", expand=True)
                    except Exception:
                        pass
            return


        img_path = self._xbar_img_path if chart_type == "X-Bar" else getattr(self, "_rbar_img_path", None)
        
        try:
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_agg import FigureCanvasAgg
            import matplotlib.patheffects as path_effects
            import os, tempfile

            def style_ax(ax):
                ax.spines['top'].set_visible(False)
                ax.spines['right'].set_visible(False)
                ax.spines['left'].set_color('#9E9E9E')
                ax.spines['bottom'].set_color('#9E9E9E')
                ax.tick_params(colors='#616161')
                ax.xaxis.label.set_color('#1E293B')
                ax.yaxis.label.set_color('#1E293B')
                try:
                    ax.ticklabel_format(useOffset=False, style='plain', axis='y')
                except Exception:
                    pass

            def plot_styled_chart(ax, data, central_val, ucl, lcl, ylabel):
                COLOR_GREEN = "#00B074"
                COLOR_ORANGE = "#FF7B00"
                BG_GREEN = "#E8F5E9"
                BG_ORANGE = "#FFF3E0"
                COLOR_RED = "#EF4444"
                COLOR_YELLOW = "#EAB308"
                
                ax.plot([0.5, len(data)], [central_val, central_val], linestyle="--", color=COLOR_GREEN, alpha=0.6, linewidth=1.5)
                if ucl is not None:
                    ax.plot([0.5, len(data)], [ucl, ucl], linestyle="--", color=COLOR_RED, alpha=0.6, linewidth=1.5)
                if lcl is not None:
                    ax.plot([0.5, len(data)], [lcl, lcl], linestyle="--", color=COLOR_YELLOW, alpha=0.6, linewidth=1.5)
                    
                ax.text(len(data) + 0.6, central_val, f"{ylabel}-BAR {central_val:.4f}", color=COLOR_GREEN, va='center', fontweight='bold', fontsize=10)
                if ucl is not None:
                    ax.text(len(data) + 0.6, ucl, f"UCL {ucl:.4f}", color=COLOR_RED, va='center', fontweight='bold', fontsize=10)
                if lcl is not None:
                    ax.text(len(data) + 0.6, lcl, f"LCL {lcl:.4f}", color=COLOR_YELLOW, va='center', fontweight='bold', fontsize=10)

                vals_for_limits = data[:]
                if ucl is not None: vals_for_limits.append(ucl)
                if lcl is not None: vals_for_limits.append(lcl)
                vals_for_limits.append(central_val)
                
                y_min = min(vals_for_limits) if vals_for_limits else 0
                y_max = max(vals_for_limits) if vals_for_limits else 1
                y_range = y_max - y_min
                if y_range == 0: y_range = 1
                
                ax.set_ylim(y_min - y_range*0.08, y_max + y_range*0.2)
                
                for i in range(len(data)):
                    val = data[i]
                    color = COLOR_GREEN if val >= central_val else COLOR_ORANGE
                    bg_color = BG_GREEN if val >= central_val else BG_ORANGE
                    ax.axvspan(i + 0.5, i + 1.5, color=bg_color, alpha=0.6)
                    ax.plot(i + 1, val, marker="o", color=color, markersize=8, zorder=3)
                    if i > 0:
                        prev_val = data[i-1]
                        ax.plot([i, i+1], [prev_val, val], color=color, linewidth=2, zorder=2)
                        
                    txt = ax.text(i + 1, val + y_range*0.08, f"{val:.4f}", color=color, ha='center', va='bottom', fontweight='bold', fontsize=10)
                    txt.set_path_effects([path_effects.withStroke(linewidth=3, foreground='white')])
                    
                ax.set_xlim(0.5, len(data) + 2.0)
                ax.set_xticks(range(1, len(data) + 1))
                ax.set_xlabel("Sample")
                ax.set_ylabel("")
                style_ax(ax)

            data_rows = self._xbar_table_data if chart_type == "X-Bar" else getattr(self, "_rbar_table_data", [])
            plot_data = [float(r[1]) for r in data_rows if str(r[1]).strip() != ""]
            
            metrics = getattr(self, "_last_spc_metrics", {})
            if chart_type == "X-Bar":
                ucl = metrics.get("ucl_x")
                lcl = metrics.get("lcl_x")
                central = sum(plot_data)/len(plot_data) if plot_data else 0
                ylabel = "X"
            else:
                ucl = metrics.get("ucl_r")
                lcl = metrics.get("lcl_r")
                central = sum(plot_data)/len(plot_data) if plot_data else 0
                ylabel = "R"

            fig = Figure(figsize=(12.0, 4.0), dpi=100)
            ax = fig.add_subplot(111)
            plot_styled_chart(ax, plot_data, float(central), ucl, lcl, ylabel)
            
            fig.subplots_adjust(left=0.10, right=0.88, top=0.9, bottom=0.20)
            fig.patch.set_alpha(0.0)
            
            tmp_dir = tempfile.gettempdir()
            exp_path = os.path.join(tmp_dir, f"expanded_{chart_type}.png")
            canvas = FigureCanvasAgg(fig)
            canvas.print_figure(exp_path, dpi=100)
            
            pil_img = Image.open(exp_path)
            c_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(1000, 400))
            lbl_img = ctk.CTkLabel(top, image=c_img, text="")
            lbl_img.image = c_img
            lbl_img.pack(pady=10)
        except Exception as e:
            print("Could not load image for expanded view:", e)
            
        tbl_frame = tk.Frame(top, bg="white")
        tbl_frame.pack(fill="both", expand=True, padx=40, pady=20)
        
        data = self._xbar_table_data if chart_type == "X-Bar" else getattr(self, "_rbar_table_data", [])
        
        sheet = tksheet.Sheet(
            tbl_frame, headers=["Sample", chart_type],
            data=data, theme="light green", show_x_scrollbar=False, show_y_scrollbar=True
        )
        sheet.pack(fill="both", expand=True)
        try:
            sheet.column_width(0, width=150)
            sheet.column_width(1, width=300)
        except: pass

    def _build_spc_chart_ui(self):
        from PIL import Image
        import customtkinter as ctk
        import tksheet

        # 1. Charts Row (X-Bar Left, R-Bar Right)
        if not hasattr(self, "charts_row"):
            self.charts_row = tk.Frame(self.scroll_frame, bg="white")
            if hasattr(self, "charts_and_table_row"):
                self.charts_row.pack(before=self.charts_and_table_row, fill="x", padx=18, pady=(15, 10))
            else:
                self.charts_row.pack(fill="x", padx=18, pady=(15, 10))
                
            # X-Bar Card
            self.xbar_card = ctk.CTkFrame(self.charts_row, fg_color="white", corner_radius=12, border_width=1, border_color="#e0e4e8")
            self.xbar_card.pack(side="left", fill="both", expand=True, padx=(0, 10))

            hdr_x = tk.Frame(self.xbar_card, bg="white", height=30)
            hdr_x.pack(fill="x", padx=15, pady=(15, 0))
            lbl_x = tk.Label(hdr_x, text="X - Bar Chart", font=("Arial", 12, "bold"), bg="white", fg="#1E293B")
            lbl_x.place(relx=0.5, rely=0.5, anchor="center")
            btn_x = ctk.CTkButton(hdr_x, text="Expand", width=60, height=24, fg_color="#F1F5F9", text_color="#1E293B", hover_color="#E2E8F0")
            btn_x.configure(command=lambda: self._open_expanded_chart("X-Bar"))
            btn_x.pack(side="right")

            self.xbar_chart_container = tk.Frame(self.xbar_card, bg="white")
            self.xbar_chart_container.pack(pady=15)

            # R-Bar Card
            self.rbar_card = ctk.CTkFrame(self.charts_row, fg_color="white", corner_radius=12, border_width=1, border_color="#e0e4e8")
            self.rbar_card.pack(side="left", fill="both", expand=True, padx=(10, 0))

            hdr_r = tk.Frame(self.rbar_card, bg="white", height=30)
            hdr_r.pack(fill="x", padx=15, pady=(15, 0))
            lbl_r = tk.Label(hdr_r, text="R - Bar Chart", font=("Arial", 12, "bold"), bg="white", fg="#1E293B")
            lbl_r.place(relx=0.5, rely=0.5, anchor="center")
            btn_r = ctk.CTkButton(hdr_r, text="Expand", width=60, height=24, fg_color="#F1F5F9", text_color="#1E293B", hover_color="#E2E8F0")
            btn_r.configure(command=lambda: self._open_expanded_chart("R-Bar"))
            btn_r.pack(side="right")

            self.rbar_chart_container = tk.Frame(self.rbar_card, bg="white")
            self.rbar_chart_container.pack(pady=15)



        # 3. Ensure shared row container exists for interval histogram
        if not hasattr(self, "charts_and_table_row"):
            self.charts_and_table_row = tk.Frame(self.scroll_frame, bg="white")
            self.charts_and_table_row.pack(fill="x", padx=18, pady=(0, 20))
            self.charts_and_table_row.grid_columnconfigure(0, weight=0, minsize=590)
            self.charts_and_table_row.grid_columnconfigure(1, weight=1, minsize=450)

        # ================= LEFT : Charts Container (Grid Column 0) =================
        if not hasattr(self, "charts_left"):
            self.charts_left = tk.Frame(self.charts_and_table_row, bg="white", width=590)
            self.charts_left.grid(row=0, column=0, sticky="nw")
        left = self.charts_left
        for w in left.winfo_children():
            w.destroy()

        # ================= Clear existing charts =================
        for w in self.xbar_chart_container.winfo_children(): w.destroy()
        for w in self.rbar_chart_container.winfo_children(): w.destroy()

        def load_img(path, w=720, h=230):
            pil_img = Image.open(path)
            return ctk.CTkImage(
                light_image=pil_img,
                dark_image=pil_img,
                size=(w, h)
            )

        # X-Bar Chart
        xbar_img = load_img(self._xbar_img_path, w=540, h=260)
        lbl_x = ctk.CTkLabel(self.xbar_chart_container, image=xbar_img, text="")
        lbl_x.image = xbar_img
        lbl_x.pack(pady=(0, 10), anchor="n")

        # R-Bar Chart
        rbar_img = load_img(self._rbar_img_path, w=540, h=260)
        lbl_r = ctk.CTkLabel(self.rbar_chart_container, image=rbar_img, text="")
        lbl_r.image = rbar_img
        lbl_r.pack(anchor="n")

        # ================= INTERVAL HISTOGRAM =================
        if hasattr(self, "_hist_interval_img_path") and self._hist_interval_img_path:
            self.hist_card = ctk.CTkFrame(left, fg_color="white", corner_radius=12, border_width=1, border_color="#e0e4e8")
            self.hist_card.pack(pady=(12, 0), fill="x", expand=True)

            hdr_h = tk.Frame(self.hist_card, bg="white", height=30)
            hdr_h.pack(fill="x", padx=15, pady=(15, 0))
            lbl_h_title = tk.Label(hdr_h, text="Histogram - Interval Frequency Distribution", font=("Arial", 12, "bold"), bg="white", fg="#1E293B")
            lbl_h_title.place(relx=0.5, rely=0.5, anchor="center")
            
            btn_h = ctk.CTkButton(hdr_h, text="Expand", width=60, height=24, fg_color="#F1F5F9", text_color="#1E293B", hover_color="#E2E8F0")
            btn_h.configure(command=lambda: self._open_expanded_chart("Histogram"))
            btn_h.pack(side="right")

            hist_container = tk.Frame(self.hist_card, bg="white")
            hist_container.pack(pady=15)

            hist_img = load_img(self._hist_interval_img_path, w=540, h=260)
            lbl_h = ctk.CTkLabel(hist_container, image=hist_img, text="")
            lbl_h.image = hist_img
            lbl_h.pack(anchor="n")

        # Ensure frequency table is hidden from the main UI (it's in the expanded view)
        if hasattr(self, "freq_holder"):
            self.freq_holder.grid_forget()



            
    def _update_capability_ui(self):
        metrics = getattr(self, "_last_spc_metrics", None)
        if not metrics:
            return

        def fmt(v):
            return "–" if v is None else f"{v:.7f}"

        try:
            self.cap_ucl_x.configure(text=fmt(metrics.get("ucl_x")))
            self.cap_lcl_x.configure(text=fmt(metrics.get("lcl_x")))
            self.cap_ucl_r.configure(text=fmt(metrics.get("ucl_r")))
            self.cap_lcl_r.configure(text=fmt(metrics.get("lcl_r")))

            self.cap_sigma.configure(text=fmt(metrics.get("sigma")))
            self.cap_cp.configure(text=fmt(metrics.get("cp")))
            self.cap_cpk.configure(text=fmt(metrics.get("cpk")))
            
        except Exception as e:
            print("Capability UI update failed:", e)

    def _generate_run_chart_image(self, vals, low_tol, high_tol):
        """
        Generate a Run Chart image (thread-safe, uses OO matplotlib).
        Plots all sorted readings sequentially with Low/High tolerance lines.
        Returns the file path of the saved PNG.
        """
        try:
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_agg import FigureCanvasAgg
            import matplotlib.patheffects as path_effects

            tmp_dir = tempfile.gettempdir()

            # Parse tolerances
            ltl_f = None
            utl_f = None
            try:
                ltl_f = float(low_tol) if low_tol and str(low_tol).strip() not in ("", "–", "0", "0.0") else None
            except Exception:
                pass
            try:
                utl_f = float(high_tol) if high_tol and str(high_tol).strip() not in ("", "–", "0", "0.0") else None
            except Exception:
                pass

            # Sorted readings (sequential order as received)
            sorted_vals = list(vals)
            x_indices = list(range(1, len(sorted_vals) + 1))

            # Calculate mean
            mean_val = sum(sorted_vals) / len(sorted_vals) if sorted_vals else 0

            # Create figure
            fig = Figure(figsize=(12, 4.5), dpi=100)
            fig.patch.set_facecolor("white")
            ax = fig.add_subplot(111)

            # Color constants
            COLOR_BLUE = "#3B82F6"
            COLOR_GREEN = "#10B981"
            COLOR_RED = "#EF4444"
            COLOR_AMBER = "#F59E0B"
            COLOR_MEAN = "#6366F1"

            # Plot data points and line
            ax.plot(x_indices, sorted_vals, color=COLOR_BLUE, linewidth=1.2, zorder=2, alpha=0.8)

            # Color points based on tolerance
            for i, val in enumerate(sorted_vals):
                if ltl_f is not None and utl_f is not None:
                    if val < ltl_f or val > utl_f:
                        dot_color = COLOR_RED
                    else:
                        dot_color = COLOR_GREEN
                else:
                    dot_color = COLOR_BLUE
                ax.plot(i + 1, val, marker="o", color=dot_color, markersize=3.5, zorder=3)

            # Mean line
            ax.axhline(y=mean_val, linestyle="-.", color=COLOR_MEAN, alpha=0.7, linewidth=1.5, label=f"Mean: {mean_val:.5f}")

            # Tolerance lines
            if utl_f is not None:
                ax.axhline(y=utl_f, linestyle="--", color=COLOR_RED, alpha=0.8, linewidth=1.8)
                ax.text(len(sorted_vals) + 0.5, utl_f, f"High Tol: {utl_f:.4f}",
                        color=COLOR_RED, va="center", fontweight="bold", fontsize=9,
                        path_effects=[path_effects.withStroke(linewidth=3, foreground="white")])

            if ltl_f is not None:
                ax.axhline(y=ltl_f, linestyle="--", color=COLOR_AMBER, alpha=0.8, linewidth=1.8)
                ax.text(len(sorted_vals) + 0.5, ltl_f, f"Low Tol: {ltl_f:.4f}",
                        color=COLOR_AMBER, va="center", fontweight="bold", fontsize=9,
                        path_effects=[path_effects.withStroke(linewidth=3, foreground="white")])

            # Mean label
            ax.text(len(sorted_vals) + 0.5, mean_val, f"Mean: {mean_val:.4f}",
                    color=COLOR_MEAN, va="center", fontweight="bold", fontsize=9,
                    path_effects=[path_effects.withStroke(linewidth=3, foreground="white")])

            # Y-axis limits with padding
            all_y = list(sorted_vals)
            if ltl_f is not None: all_y.append(ltl_f)
            if utl_f is not None: all_y.append(utl_f)
            y_min = min(all_y)
            y_max = max(all_y)
            y_range = y_max - y_min if y_max != y_min else 1
            ax.set_ylim(y_min - y_range * 0.1, y_max + y_range * 0.15)

            # Fill tolerance band
            if ltl_f is not None and utl_f is not None:
                ax.axhspan(ltl_f, utl_f, alpha=0.06, color=COLOR_GREEN, zorder=0)

            # Style
            ax.set_xlabel("Reading Number", fontsize=10, color="#475569")
            ax.set_ylabel("Value", fontsize=10, color="#475569")
            ax.set_title("Run Chart — All Readings vs Tolerance Limits", fontsize=13, fontweight="bold", color="#1E293B", pad=12)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.spines["left"].set_color("#CBD5E1")
            ax.spines["bottom"].set_color("#CBD5E1")
            ax.tick_params(colors="#64748B", labelsize=8)
            ax.grid(axis="y", alpha=0.3, color="#CBD5E1")
            try:
                ax.ticklabel_format(useOffset=False, style="plain", axis="y")
            except Exception:
                pass

            # Adjust layout
            fig.subplots_adjust(left=0.08, right=0.88, top=0.88, bottom=0.15)

            run_chart_path = os.path.join(tmp_dir, "run_chart.png")
            canvas = FigureCanvasAgg(fig)
            canvas.print_figure(run_chart_path, dpi=100, facecolor="white")

            return run_chart_path

        except Exception as e:
            print("Run chart generation failed:", e)
            import traceback
            traceback.print_exc()
            return None

    def _build_run_chart_ui(self, run_chart_path):
        """Build and display the Run Chart card in the scroll_frame below existing charts."""
        try:
            from PIL import Image
            import customtkinter as ctk

            # Destroy previous run chart card if it exists
            if hasattr(self, "_run_chart_card") and self._run_chart_card:
                try:
                    self._run_chart_card.destroy()
                except Exception:
                    pass

            # Create the run chart card
            self._run_chart_card = ctk.CTkFrame(
                self.scroll_frame, fg_color="white", corner_radius=12,
                border_width=1, border_color="#e0e4e8"
            )
            self._run_chart_card.pack(fill="x", padx=18, pady=(10, 20))

            # Header
            hdr = tk.Frame(self._run_chart_card, bg="white", height=36)
            hdr.pack(fill="x", padx=15, pady=(15, 0))
            tk.Label(
                hdr, text="📈 Run Chart — Readings vs Tolerance",
                font=("Segoe UI", 13, "bold"), bg="white", fg="#1E293B"
            ).pack(side="left")

            btn_expand = ctk.CTkButton(
                hdr, text="Expand", width=60, height=24,
                fg_color="#F1F5F9", text_color="#1E293B", hover_color="#E2E8F0",
                command=lambda: self._open_expanded_chart("RunChart")
            )
            btn_expand.pack(side="right")

            # Chart image container
            chart_container = tk.Frame(self._run_chart_card, bg="white")
            chart_container.pack(fill="x", padx=10, pady=(10, 15))

            # Load and display the chart
            pil_img = Image.open(run_chart_path)
            self._run_chart_ctk_img = ctk.CTkImage(
                light_image=pil_img, dark_image=pil_img,
                size=(1100, 400)
            )
            lbl = ctk.CTkLabel(chart_container, image=self._run_chart_ctk_img, text="")
            lbl.image = self._run_chart_ctk_img
            lbl.pack(anchor="center")

            # Store the path for expand
            self._run_chart_img_path = run_chart_path

        except Exception as e:
            print("Run chart UI build failed:", e)
            import traceback
            traceback.print_exc()

    def _get_tolerance_for_airgauge(self, airgauge, channel):
        """
        Returns (low_tol, high_tol) for given airgauge + channel.
        If not found, returns ("–", "–")
        If "All" is selected for AirGauge or Channel, checks if a uniform tolerance exists across all matching components.
        """
        try:
            ag = str(airgauge).strip()
            ch = str(channel).strip()
            
            # PRIORITY: If we came from Report page, row_ltl/row_utl were explicitly set.
            if hasattr(self, "row_ltl") and hasattr(self, "row_utl"):
                ltl = getattr(self, "row_ltl", "")
                utl = getattr(self, "row_utl", "")
                if ltl and str(ltl).strip() not in ("", "0", "0.0", "000.0000", "00.0000", "000.000") and utl and str(utl).strip() not in ("", "0", "0.0", "000.0000", "00.0000", "000.000"):
                    return ltl, utl
                # If empty or 0, FALL THROUGH to comp_json (component database)

            # Format channel properly if not 'All'
            if ch != "All" and not ch.upper().startswith("CH"):
                ch = f"CH{ch}"

            # Fallback: Access comp_json from the main app instance
            if hasattr(self, "app") and hasattr(self.app, "comp_json") and self.app.comp_json:
                comp_data = self.app.comp_json
            else:
                # Last resort: load directly from DB
                try:
                    conn = sqlite3.connect(data_path("component_setup.db"))
                    cursor = conn.cursor()
                    cursor.execute("SELECT airgauge_id, channel, properties FROM component_setup")
                    rows = cursor.fetchall()
                    conn.close()
                    comp_data = {}
                    for ag_id, ch_db, props_str in rows:
                        if ag_id not in comp_data:
                            comp_data[ag_id] = {}
                        try:
                            comp_data[ag_id][ch_db] = json.loads(props_str)
                        except:
                            comp_data[ag_id][ch_db] = {}
                except Exception:
                    return "–", "–"

            # CASE 1: Specific AirGauge & Specific Channel
            if ag != "All" and ch != "All":
                if ag in comp_data and ch in comp_data[ag]:
                    low  = comp_data[ag][ch].get("low_tolerance",  "–")
                    high = comp_data[ag][ch].get("high_tolerance", "–")
                    return low, high
                return "–", "–"

            # CASE 2: "All" AirGauges and/or "All" Channels
            # Scan all matching combinations to see if they share uniform limits.
            valid_lows = set()
            valid_highs = set()
            
            for d_ag, channels in comp_data.items():
                if ag != "All" and d_ag != ag: continue
                
                for d_ch, props in channels.items():
                    if ch != "All" and d_ch != ch: continue
                    
                    l = props.get("low_tolerance", "")
                    h = props.get("high_tolerance", "")
                    try:
                        if l != "" and l != "–": valid_lows.add(float(l))
                    except: pass
                    try:
                        if h != "" and h != "–": valid_highs.add(float(h))
                    except: pass

            # If strictly 1 unified limit exists across all tracked data, display it.
            if len(valid_lows) == 1 and len(valid_highs) == 1:
                return str(valid_lows.pop()), str(valid_highs.pop())

            return "–", "–"

        except Exception:
            return "–", "–"

    def _get_spc_constants(self, n):
        """
        Returns SPC constants (d2, A2, D3, D4) for given subgroup size n.
        Source: Standard SPC control chart constants (n = 1 to 25)

        If n is out of range, returns None values.
        """

        SPC_CONSTANTS = {
            1:  {"d2": 1.123, "A2": 2.560, "D3": 0.000, "D4": 3.270},
            2:  {"d2": 1.128, "A2": 1.880, "D3": 0.000, "D4": 3.268},
            3:  {"d2": 1.693, "A2": 1.023, "D3": 0.000, "D4": 2.574},
            4:  {"d2": 2.059, "A2": 0.729, "D3": 0.000, "D4": 2.282},
            5:  {"d2": 2.326, "A2": 0.577, "D3": 0.000, "D4": 2.114},
            6:  {"d2": 2.534, "A2": 0.483, "D3": 0.000, "D4": 2.004},
            7:  {"d2": 2.704, "A2": 0.419, "D3": 0.076, "D4": 1.924},
            8:  {"d2": 2.847, "A2": 0.373, "D3": 0.136, "D4": 1.864},
            9:  {"d2": 2.970, "A2": 0.337, "D3": 0.184, "D4": 1.816},
            10: {"d2": 3.078, "A2": 0.308, "D3": 0.223, "D4": 1.777},
            11: {"d2": 3.173, "A2": 0.285, "D3": 0.256, "D4": 1.744},
            12: {"d2": 3.258, "A2": 0.266, "D3": 0.283, "D4": 1.717},
            13: {"d2": 3.336, "A2": 0.249, "D3": 0.307, "D4": 1.693},
            14: {"d2": 3.407, "A2": 0.235, "D3": 0.328, "D4": 1.672},
            15: {"d2": 3.472, "A2": 0.223, "D3": 0.347, "D4": 1.653},
            16: {"d2": 3.532, "A2": 0.212, "D3": 0.363, "D4": 1.637},
            17: {"d2": 3.588, "A2": 0.203, "D3": 0.378, "D4": 1.622},
            18: {"d2": 3.640, "A2": 0.194, "D3": 0.391, "D4": 1.608},
            19: {"d2": 3.689, "A2": 0.187, "D3": 0.403, "D4": 1.597},
            20: {"d2": 3.735, "A2": 0.180, "D3": 0.415, "D4": 1.585},
            21: {"d2": 3.778, "A2": 0.173, "D3": 0.425, "D4": 1.575},
            22: {"d2": 3.819, "A2": 0.167, "D3": 0.434, "D4": 1.566},
            23: {"d2": 3.858, "A2": 0.162, "D3": 0.443, "D4": 1.557},
            24: {"d2": 3.895, "A2": 0.157, "D3": 0.451, "D4": 1.548},
            25: {"d2": 3.931, "A2": 0.153, "D3": 0.459, "D4": 1.541},
        }

        return SPC_CONSTANTS.get(int(n), {
            "d2": None,
            "A2": None,
            "D3": None,
            "D4": None
        })

    def _compute_spc_metrics(self, values, n=10):
        """
        Computes SPC metrics using true SPC formulas.
        Returns a dict with all final values needed for GUI/PDF.

        values: flat list of floats (already validated)
        n: subgroup size (e.g. 5, 10, 25)
        """

        import statistics
        import datetime

        result = {
            "Xbarbar": None,
            "Rbar": None,
            "sigma": None,
            "ucl_x": None,
            "lcl_x": None,
            "ucl_r": None,
            "lcl_r": None,
            "cp": None,
            "cpk": None,
            "date": datetime.date.today().strftime("%d-%m-%Y")
        }

        if not values or len(values) < 2:
            return result

        # --------------------------------------------------
        # Subgrouping (N per group)
        # --------------------------------------------------
        subgroup_size = n
        rows = [values[i:i + subgroup_size]
                for i in range(0, len(values), subgroup_size)
                if len(values[i:i + subgroup_size]) == subgroup_size]

        if not rows:
            return result

        # --------------------------------------------------
        # Column-based Rbar AND Xbarbar (matches display table)
        # Transpose rows to get columns C1..C10, then
        # compute range and mean per column across all subgroups
        # --------------------------------------------------
        cols = list(zip(*rows))
        col_ranges = [max(c) - min(c) for c in cols]
        col_means  = [statistics.mean(c) for c in cols]
        Rbar    = statistics.mean(col_ranges)
        Xbarbar = round(statistics.mean(col_means), 4)

        result["Xbarbar"] = Xbarbar
        result["Rbar"] = Rbar

        # --------------------------------------------------
        # SPC constants lookup
        # --------------------------------------------------
        c = self._get_spc_constants(subgroup_size)
        d2, A2, D3, D4 = c["d2"], c["A2"], c["D3"], c["D4"]

        if not d2:
            return result

        # --------------------------------------------------
        # True SPC sigma
        # Round to 7 decimals so displayed value matches
        # the value actually used in CPK formulas
        # --------------------------------------------------
        sigma = round(Rbar / d2, 7)
        result["sigma"] = sigma

        # --------------------------------------------------
        # Control limits (use rounded values)
        # --------------------------------------------------
        result["ucl_x"] = Xbarbar + A2 * Rbar
        result["lcl_x"] = Xbarbar - A2 * Rbar
        result["ucl_r"] = D4 * Rbar
        result["lcl_r"] = D3 * Rbar

        # --------------------------------------------------
        # Tolerance (from config)
        # --------------------------------------------------
        rp = getattr(self.app, "last_report_filters", {})
        air = rp.get("airgauge", "All")
        ch  = rp.get("channel", "All")

        low_tol, high_tol = self._get_tolerance_for_airgauge(air, ch)

        try:
            LSL = float(low_tol)
            USL = float(high_tol)
        except Exception:
            return result

        # --------------------------------------------------
        # Cp & Cpk (true SPC) — uses rounded sigma
        # --------------------------------------------------
        try:
            cp = (USL - LSL) / (6 * sigma)

            cpk_l = (Xbarbar - LSL) / (3 * sigma)
            cpk_u = (USL - Xbarbar) / (3 * sigma)
            cpk   = min(cpk_l, cpk_u)

            result["cp"]    = cp
            result["cpk"]   = cpk
            result["cpk_l"] = cpk_l
            result["cpk_u"] = cpk_u

        except Exception:
            pass

        return result

    def _compute_pp_metrics(self, values, LSL, USL):
        import statistics

        if not values or len(values) < 2:
            return {}

        # Round to 7 decimals so displayed value matches
        # the value actually used in PPK formulas
        s = round(statistics.stdev(values), 7)  # overall std dev (n-1)

        if LSL is None or USL is None:
            return {"std": s}

        xbar = round(statistics.mean(values), 4)

        if s == 0:
            return {"std": s, "pp": None, "ppk": None, "ppk_l": None, "ppk_u": None}

        ppk_l = (xbar - LSL) / (3 * s)
        ppk_u = (USL - xbar) / (3 * s)

        return {
            "std": s,
            "pp": (USL - LSL) / (6 * s),
            "ppk": min(ppk_l, ppk_u),
            "ppk_l": ppk_l,
            "ppk_u": ppk_u
        }
    def _generate_histogram_from_frequency(self, freq_rows):
        import os, tempfile, math
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_agg import FigureCanvasAgg

        edge_labels = []
        freqs = []

        if not freq_rows:
            return None

        # Build X-axis edge labels & Y values
        edge_labels.append(str(freq_rows[0][0])) # First left edge
        for row in freq_rows:
            edge_labels.append(str(row[1])) # Right edges
            freqs.append(row[3])

        # Y-axis ticks
        max_freq = max(freqs)
        step = math.ceil(max_freq / 3) if max_freq > 0 else 1
        y_ticks = [0, step, step * 2, step * 3]

        tmp_dir = tempfile.gettempdir()
        path = os.path.join(tmp_dir, "histogram_interval_freq.png")

        fig = Figure(figsize=(10.5, 3.5), dpi=150)
        ax = fig.add_subplot(111)
        
        # Graph outline dark blue color and inside light color
        ax.bar(range(len(freqs)), freqs, width=1, align='edge', color="#E3F2FD", edgecolor="#0D47A1", linewidth=1.5)

        ax.set_xticks(range(len(edge_labels)))
        ax.set_xticklabels(edge_labels, fontsize=8, rotation='horizontal')
        ax.set_yticks(y_ticks)
        ax.set_xlabel("Measurement Interval Boundaries")
        ax.set_ylabel("Frequency")
        ax.set_title("Histogram \u2013 Interval Frequency Distribution")

        try:
            fig.tight_layout()
        except Exception:
            pass
        canvas = FigureCanvasAgg(fig)
        canvas.print_figure(path, dpi=150)

        return path

    # ------------------------------
    # Navigation
    # ------------------------------
    def go_back(self, event=None):
        try:
            # Restore sidebar if user had it visible
            if hasattr(self.app, "sidebar") and getattr(self.app, "sidebar_user_visible", False) and not self.app.sidebar.winfo_ismapped():
                self.app.sidebar.pack(side="left", fill="y", before=self.app.content_frame)

            # Reset content frame position
            if hasattr(self.app, "content_frame"):
                self.app.content_frame.pack_forget()
                self.app.content_frame.pack(side="left", fill="both", expand=True)

            # Clear current page
            for w in self.app.content_frame.winfo_children():
                w.destroy()

            # Load ReportPage
            if hasattr(self.app, "load_report_page"):
                self.app.load_report_page()
            else:
                from report import ReportPage  # if exists; fallback suppressed
                rp = ReportPage(self.app.content_frame, self.app)
                rp.pack(fill="both", expand=True)

        except Exception as e:
            print("Failed to go back:", e)

    def print_spc_report(self, is_download=False):
        """
        Generates a COMPLETE Professional SPC PDF Report.
        Replicates ALL content from AnalysisPage.
        """
        try:
            if 'SimpleDocTemplate' not in globals():
                messagebox.showerror("Error", "ReportLab library not available.")
                return

            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"SPC_Analysis_{timestamp}.pdf"
            
            if is_download:
                from tkinter import filedialog
                filepath = filedialog.asksaveasfilename(
                    defaultextension=".pdf",
                    initialfile=filename,
                    title="Save SPC Report As",
                    filetypes=[("PDF Files", "*.pdf")]
                )
                if not filepath:
                    return
            else:
                report_dir = os.path.join(os.getcwd(), "Reports")
                os.makedirs(report_dir, exist_ok=True)
                filepath = os.path.join(report_dir, filename)

            # INCREASE TOP MARGIN TO 20mm (Approx 2cm) as requested
            doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=8*mm, leftMargin=8*mm, topMargin=20*mm, bottomMargin=15*mm)
            elements = []
            styles = getSampleStyleSheet()

            # --- HEADER ---
            title_style = ParagraphStyle('Title', parent=styles['Heading1'], alignment=1, textColor=colors.HexColor("#0D47A1"), fontSize=14)
            elements.append(Paragraph("SPC Analysis Report", title_style))
            elements.append(Spacer(1, 3*mm))

            # --- FILTER GRID (Metadata) ---
            # Load Operator Map for correct name display
            op_map = {}
            try:
                with open("operators.json", "r") as f:
                    op_data = json.load(f)
                    op_map = {str(item.get("id", "")): item.get("name", "") for item in op_data}
            except: pass

            rp = getattr(self.app, "last_report_filters", {})
            f_from = rp.get("from_date", ""); f_to = rp.get("to_date", "")
            f_ag = rp.get("airgauge", ""); f_ch = rp.get("channel", "")
            f_item = rp.get("item", ""); f_drw = rp.get("drawing", "")
            f_op_raw = rp.get("operator", "")
            f_mac = rp.get("machine", "")
            
            # Map ID to Name if possible
            f_op = op_map.get(str(f_op_raw), f_op_raw)
            if not f_op and f_op_raw: f_op = f_op_raw 
            
            ag_ch = f"{f_ag}  /  CH: {f_ch}"

            lbl_sty = ParagraphStyle('lbl2', fontName='Helvetica-Bold',
                                     fontSize=8, textColor=colors.white)
            val_sty = ParagraphStyle('val2', fontName='Helvetica', fontSize=8)

            def La(t): return Paragraph(t, lbl_sty)
            def Va(t): return Paragraph(str(t), val_sty)

            filter_data = [
                [La("Item:"),       Va(f_item), La("AirGauge ID:"), Va(ag_ch), La("Drawing:"),  Va(f_drw)],
                [La("Operator:"),   Va(f_op),   La("Machine ID:"),  Va(f_mac), La("Customer:"), Va("")],
            ]

            page_w = A4[0] - 16*mm
            lbl_w = page_w * 0.12
            val_w = page_w * 0.21
            col_widths = [lbl_w, val_w, lbl_w, val_w, lbl_w, val_w]

            f_table = Table(filter_data, colWidths=col_widths)
            f_table.setStyle(TableStyle([
                ('GRID',          (0, 0), (-1, -1), 0.4, colors.lightgrey),
                ('BACKGROUND',    (0, 0), (-1, -1), colors.whitesmoke),
                ('BACKGROUND',    (0, 0), (0, -1),  colors.HexColor("#0D47A1")),
                ('BACKGROUND',    (2, 0), (2, -1),  colors.HexColor("#0D47A1")),
                ('BACKGROUND',    (4, 0), (4, -1),  colors.HexColor("#0D47A1")),
                ('FONTSIZE',      (0, 0), (-1, -1), 8),
                ('TOPPADDING',    (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                ('LEFTPADDING',   (0, 0), (-1, -1), 6),
                ('RIGHTPADDING',  (0, 0), (-1, -1), 4),
                ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
            ]))
            elements.append(f_table)
            elements.append(Spacer(1, 4*mm))


            # Helper for Tables (Grouped)
            def add_section_table(title, header, data, widths, heading_style=styles["Heading3"], 
                                  parent_list=elements, is_header_row=True, keep_together=True, custom_style=None):
                if not data: return
                group = []
                group.append(Paragraph(f"<b>{title}</b>", heading_style))
                t_data = [header] + data if header else data
                safe_data = []
                for row in t_data:
                    safe_row = [str(cell) if cell is not None else "" for cell in row]
                    safe_data.append(safe_row)
                
                t = Table(safe_data, colWidths=widths, repeatRows=1 if is_header_row else 0)
                
                style_cmds = [
                    ('FONTNAME', (0,0), (-1,-1), 'Helvetica'),
                    ('FONTSIZE', (0,0), (-1,-1), 7),
                    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                    ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
                    ('PADDING', (0,0), (-1,-1), 3),
                    ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ]
                
                if is_header_row:
                    style_cmds.extend([
                        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0D47A1")),
                        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.whitesmoke]),
                    ])
                else:
                    style_cmds.extend([
                        ('ROWBACKGROUNDS', (0,0), (-1,-1), [colors.white, colors.whitesmoke]),
                    ])
                
                if custom_style:
                    style_cmds.extend(custom_style)

                t.setStyle(TableStyle(style_cmds))
                group.append(t)
                
                if keep_together:
                    parent_list.append(KeepTogether(group))
                else:
                    parent_list.extend(group)
                
                parent_list.append(Spacer(1, 1*mm)) # Reduce spacing (was 3mm)

            # --- PROCESS CAPABILITY RESULTS (Computed Early for Layout) ---
            # 1. Flatten all data from the TABLE
            all_values = []
            if hasattr(self, "table") and self.table:
                try:
                    raw_data = self.table.get_sheet_data()
                    for row in raw_data:
                        if len(row) > 1:
                            for cell in row[1:]:
                                try:
                                    val = float(str(cell))
                                    all_values.append(val)
                                except: pass
                except: pass

            # 2. Compute Metrics
            spc = self._compute_spc_metrics(all_values)
            
            rp = getattr(self.app, "last_report_filters", {})
            f_ag = rp.get("airgauge", "All")
            f_ch = rp.get("channel", "All")
            f_from = rp.get("from_date", "Unknown")
            f_to = rp.get("to_date", "Unknown")

            l_tol, h_tol = self._get_tolerance_for_airgauge(f_ag, f_ch)
            try: LSL, USL = float(l_tol), float(h_tol)
            except: LSL, USL = None, None

            pp = self._compute_pp_metrics(all_values, LSL, USL)

            def fmt(v, p=7): return f"{v:.{p}f}" if isinstance(v, (int, float)) else str(v)

            # --- DATE HEADER ---
            # "DATA COLLECTION FROM {start} TO {end}"
            date_header_style = ParagraphStyle('DateHeader', parent=styles['Heading3'], alignment=1, spaceBefore=2*mm, spaceAfter=2*mm)
            elements.append(Paragraph(f"<b>DATA COLLECTION FROM {f_from} TO {f_to}</b>", date_header_style))

            # --- 10-COLUMN GRID (5 PAIRS) ---
            # Row 1: UCL(X), LCL(X), UCL(R), LCL(R), (Empty)
            r1 = ["UCL (X)", fmt(spc.get('ucl_x')), "LCL (X)", fmt(spc.get('lcl_x')), 
                  "UCL (R)", fmt(spc.get('ucl_r')), "LCL (R)", fmt(spc.get('lcl_r')), "", ""]
            
            # Row 2: Sigma, CPK_l, CPK_u, CP, CPK (Swapped as requested)
            r2 = ["σ", fmt(spc.get('sigma')), "CPK_l", fmt(spc.get('cpk_l')), 
                  "CPK_u", fmt(spc.get('cpk_u')), "CP", fmt(spc.get('cp')), "CPK", fmt(spc.get('cpk'))]
            
            # Row 3: Std Dev, PPK_l, PPK_u, PP, PPK (Swapped as requested)
            r3 = ["Std Dev", fmt(pp.get('std')), "PPK_l", fmt(pp.get('ppk_l')),
                  "PPK_u", fmt(pp.get('ppk_u')), "PP", fmt(pp.get('pp')), "PPK", fmt(pp.get('ppk'))]


            res_data = [r1, r2, r3]
            col_w = page_w / 10.0
            
            # Add Result Table (10 cols)
            # Bold labels: cols 0, 2, 4, 6, 8
            res_style = [
                ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'),
                ('FONTNAME', (2,0), (2,-1), 'Helvetica-Bold'),
                ('FONTNAME', (4,0), (4,-1), 'Helvetica-Bold'),
                ('FONTNAME', (6,0), (6,-1), 'Helvetica-Bold'),
                ('FONTNAME', (8,0), (8,-1), 'Helvetica-Bold'),
                ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                ('GRID', (0,0), (-1,-1), 0.5, colors.lightgrey),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('FONTSIZE', (0,0), (-1,-1), 8), # Slightly smaller font to fit 10 cols
            ]
            add_section_table("", [], res_data, [col_w]*10, is_header_row=False, keep_together=True, custom_style=res_style)

            # --- RESULT TEXT ---
            cpk_val = spc.get('cpk')
            process_status = "UNKNOWN"
            status_color = colors.black
            
            if cpk_val is not None:
                if cpk_val > 1.67:
                    process_status = "PROCESS IS EXCELLENT"
                    status_color = colors.green
                elif cpk_val > 1.33:
                    process_status = "PROCESS IS STABLE"
                    status_color = colors.blue
                elif cpk_val > 1.0:
                    process_status = "PROCESS IS CAPABLE"
                    status_color = colors.orange
                else:
                    process_status = "PROCESS IS POOR, ACTION REQUIRED"
                    status_color = colors.red

            # Reduced spacing for result text
            p_style = ParagraphStyle('Result', parent=styles['Heading2'], alignment=0, textColor=status_color, spaceBefore=2*mm, spaceAfter=4*mm)
            elements.append(Paragraph(f"<b>RESULT: {process_status}</b>", p_style))


            # 1. OBSERVATIONS / READINGS
            full_obs_rows = []
            try:
                n_sub = int(self.n_size_combo.get())
            except:
                n_sub = 10
                
            if hasattr(self, "table") and self.table:
                try:
                    raw_data = self.table.get_sheet_data()
                    for row in raw_data: # [SNo, v1..vN]
                        try:
                            s_no = row[0]
                            disp_vals = [str(v) for v in row[1:]]
                            while len(disp_vals) < n_sub: disp_vals.append("")
                            # Only SNo + N Values (No Avg/Range)
                            full_obs_rows.append([str(s_no)] + disp_vals[:n_sub])
                        except: pass
                except: pass

            if full_obs_rows:
                # Dynamic font sizing for large subgroups (A4 Portrait is narrow)
                if n_sub <= 10: dyn_fs, dyn_pad = 7, 3
                elif n_sub <= 15: dyn_fs, dyn_pad = 6, 2
                elif n_sub <= 20: dyn_fs, dyn_pad = 4.5, 1
                else: dyn_fs, dyn_pad = 3.5, 0

                # n_sub + 1 cols: SNo, C1-CN
                obs_header = ["S.No"] + [f"C{i}" for i in range(1, n_sub + 1)]
                w_sno = 12*mm
                w_val = (page_w - w_sno) / float(n_sub)
                
                obs_style = [
                    ('FONTSIZE', (0,0), (-1,-1), dyn_fs),
                    ('PADDING', (0,0), (-1,-1), dyn_pad),
                ]
                
                add_section_table(f"Data Collection ({n_sub}xN)", obs_header, full_obs_rows, [w_sno] + [w_val]*n_sub, is_header_row=True, keep_together=False, custom_style=obs_style)

            # 2. COLUMN STATISTICS
            calc_rows = []
            if hasattr(self, "calc_table") and self.calc_table:
                try: calc_rows = self.calc_table.get_sheet_data()
                except: pass
            
            if calc_rows:
                n_cols = len(calc_rows[0]) if calc_rows else 10
                
                if n_cols <= 12: c_fs, c_pad = 7, 3
                elif n_cols <= 17: c_fs, c_pad = 6, 2
                elif n_cols <= 22: c_fs, c_pad = 4.5, 1
                else: c_fs, c_pad = 3.5, 0
                
                # First column gets a fixed width, the rest split remaining space
                cw_first = 12*mm
                w_calc = (page_w - cw_first) / float(n_cols - 1)
                col_widths_calc = [cw_first] + [w_calc]*(n_cols - 1)
                
                # Custom Styling
                stats_style = [
                    ('FONTSIZE', (0,0), (-1,-1), c_fs),
                    ('PADDING', (0,0), (-1,-1), c_pad),
                    
                    ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'),   # First Col
                    ('FONTNAME', (-2,0), (-2,-1), 'Helvetica-Bold'), # 2nd to last Col
                    
                    ('BACKGROUND', (0,0), (0,-1), colors.HexColor("#0D47A1")),   # Blue BG First Col
                    ('TEXTCOLOR', (0,0), (0,-1), colors.white),                  # White Text First Col
                    
                    ('BACKGROUND', (-2,0), (-2,-1), colors.HexColor("#0D47A1")), # Blue BG 12th/nth Col
                    ('TEXTCOLOR', (-2,0), (-2,-1), colors.white),                # White Text 12th/nth Col
                    
                    ('FONTNAME', (-1,0), (-1,-1), 'Helvetica-Bold'),             # Bold Last Col (Values)
                ]
                
                add_section_table("Column Statistics", [], calc_rows, col_widths_calc, is_header_row=False, keep_together=True, custom_style=stats_style)

            # --- CHARTS (X-Bar & R-Bar) ---
            # Regenerate high res if needed, or use cached
            flat_vals = []
            if hasattr(self, "table") and self.table:
                 try:
                     raw_rows = self.table.get_sheet_data()
                     for r in raw_rows:
                         for c in r[1:]: 
                             try: flat_vals.append(float(c))
                             except: pass
                 except: pass

            if flat_vals:
                if hasattr(self, "_xbar_img_path"):
                    xbar_img = self._xbar_img_path
                    rbar_img = self._rbar_img_path
                    hist_img = getattr(self, "_hist_interval_img_path", getattr(self, "_hist_img_path", None))
                    if hist_img is None and hasattr(self, "_hist_img_path"):
                        hist_img = self._hist_img_path
                else:
                    xbar_img, rbar_img, hist_img = self._generate_spc_charts(flat_vals)

                # Images (Vertical Layout)
                img_w = 170*mm
                img_h = 60*mm 

                elements.append(KeepTogether([
                    Paragraph("X-Bar Chart", styles["Heading3"]),
                    RLImage(xbar_img, width=img_w, height=img_h),
                    Spacer(1, 2*mm)
                ]))
                
                # X-Bar Table
                if hasattr(self, "_xbar_table_data") and self._xbar_table_data:
                    add_section_table("", ["Sample", "X-Bar"], self._xbar_table_data, [page_w/2.0]*2, keep_together=True, is_header_row=True)
                    elements.append(Spacer(1, 4*mm))

                elements.append(KeepTogether([
                    Paragraph("R-Bar Chart", styles["Heading3"]),
                    RLImage(rbar_img, width=img_w, height=img_h),
                    Spacer(1, 2*mm)
                ]))
                
                # R-Bar Table
                if hasattr(self, "_rbar_table_data") and self._rbar_table_data:
                    add_section_table("", ["Sample", "R-Bar"], self._rbar_table_data, [page_w/2.0]*2, keep_together=True, is_header_row=True)
                    elements.append(Spacer(1, 4*mm))

            # --- HISTOGRAM CHART ---
            if flat_vals and hist_img:
                elements.append(KeepTogether([
                    Paragraph("Histogram", styles["Heading3"]),
                    RLImage(hist_img, width=img_w, height=img_h),
                    Spacer(1, 2*mm)
                ]))

            # --- RUN CHART ---
            run_chart_pdf_path = getattr(self, "_run_chart_img_path", None)
            if run_chart_pdf_path and os.path.exists(run_chart_pdf_path):
                elements.append(KeepTogether([
                    Paragraph("Run Chart", styles["Heading3"]),
                    RLImage(run_chart_pdf_path, width=img_w, height=img_h),
                    Spacer(1, 2*mm)
                ]))

            # 3. FREQUENCY DISTRIBUTION (Histogram Table)
            freq_rows = []
            if hasattr(self, "freq_table") and self.freq_table:
               try: freq_rows = self.freq_table.get_sheet_data()
               except: pass
            if not freq_rows and hasattr(self, "_last_hist_freq_rows"):
               freq_rows = getattr(self, "_last_hist_freq_rows", [])
            
            if freq_rows:
                freq_header = ["Interval From", "Interval To", "Cumulative", "Frequency"]
                w_freq = page_w / 4.0
                add_section_table("Frequency Distribution", freq_header, freq_rows, [w_freq]*4, keep_together=True, is_header_row=True)

            elements.append(Spacer(1, 4*mm))

            # --- HEADER & FOOTER ON EACH PAGE ---
            # --- HEADER & FOOTER ON EACH PAGE ---
            def _header_footer(canvas, doc):
                canvas.saveState()
                width, height = A4
                
                # 1. LOGO (Top-Left)
                # Robust Path Finding
                script_dir = os.path.dirname(os.path.abspath(__file__))
                logo_path = os.path.join(script_dir, "settings", "cherry_full_logo.png")
                
                if not os.path.exists(logo_path):
                     logo_path = os.path.join("settings", "cherry_full_logo.png") # Retry relative

                if os.path.exists(logo_path):
                    try:
                        # Draw logo top-left
                        # Position: 8mm from left, 12mm from top (y ~ 285mm)
                        # A4 height is 297mm.
                        canvas.drawImage(logo_path, 8*mm, height - 15*mm, width=35*mm, height=12*mm, preserveAspectRatio=True, mask='auto', anchor='nw')
                    except Exception as e: 
                        print(f"Logo draw error: {e}")

                # 2. HEADER TEXT (Customer Name)
                right_margin = width - 20*mm
                left_margin = 20*mm
                top_y = height - 10*mm
                
                canvas.setFont('Helvetica', 10)
                canvas.setFillColor(colors.gray)
                c_name = rp.get("customer", "")
                header_text = f"Customer name: {c_name}"
                canvas.drawRightString(right_margin, top_y, header_text)
                
                # Dark Line Below Header - Adjusted down (was 3mm)
                line_y = top_y - 10*mm
                canvas.setLineWidth(1.5)
                canvas.setStrokeColor(colors.black)
                canvas.line(left_margin, line_y, right_margin, line_y)
                
                # 3. FOOTER (Page Number & Company Name)
                footer_y = 10*mm 
                
                # Separator Line (Light Grey)
                canvas.setLineWidth(1)
                canvas.setStrokeColor(colors.lightgrey)
                canvas.line(left_margin, footer_y + 4*mm, right_margin, footer_y + 4*mm)

                page_num = doc.page
                canvas.setFont('Helvetica', 9)
                canvas.setFillColor(colors.black)
                
                # Page Number (Right)
                canvas.drawRightString(right_margin, footer_y, f"Page {page_num}")
                
                # Company Name (Left)
                try:
                    company_name = SetupDatabase.get_company_name()
                    canvas.drawString(left_margin, footer_y, company_name)
                except:
                    pass
                
                canvas.restoreState()

            doc.build(elements, onFirstPage=_header_footer, onLaterPages=_header_footer)
            if is_download:
                messagebox.showinfo("Download Success", f"Analysis Report downloaded to:\n{filepath}")
            else:
                try: os.startfile(filepath)
                except: pass
                messagebox.showinfo("Export Success", f"Analysis Report generated:\n{filepath}")

        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to generate SPC PDF: {str(e)}")                # 11 cols: SNo, C1-C10

    def _update_cpk_status_text(self, cpk):
        if cpk is None:
            self.cpk_status_label.configure(text="")
            return

        try:
            cpk = float(cpk)
        except Exception:
            self.cpk_status_label.configure(text="")
            return

        if cpk < 1:
            text = "PROCESS IS VERY POOR, IMMEDIATE ACTION REQUIRED"
            color = "#C62828"   # dark red
        elif cpk < 1.33:
            text = "PROCESS NEEDS CORRECTION"
            color = "#EF6C00"   # orange
        elif cpk < 2:
            text = "PROCESS IS GOOD BUT STILL IMPROVEMENT IS REQUIRED"
            color = "#F9A825"   # amber
        else:  # cpk >= 2
            text = "PROCESS IS EXCELLENT"
            color = "#2E7D32"   # green

        self.cpk_status_label.configure(text=text, text_color=color)
    def _cap_row(self, parent, row, label):
        ctk.CTkLabel(
            parent,
            text=label,
            font=("Segoe UI", 11),
            anchor="w",
            text_color="#37474F"
        ).grid(row=row, column=0, columnspan=2, sticky="w", pady=0)

        val = ctk.CTkLabel(
            parent,
            text="–",
            font=("Segoe UI", 11, "bold"),
            anchor="e",
            text_color="#37474F"
        )
        val.grid(row=row, column=3, columnspan=2, sticky="e", pady=0)
        return val

    
    def go_back(self):
        """
        Return to ReportPage.
        Since we used pack_forget() on ReportPage, calling load_report_page()
        should restore the existing instance.
        Also need to RESTORE the sidebar if it was hidden.
        """
        # Restore Sidebar & Layout if user had it visible
        try:
            if hasattr(self.app, "sidebar") and getattr(self.app, "sidebar_user_visible", False) and not self.app.sidebar.winfo_ismapped():
                self.app.sidebar.pack(side="left", fill="y", padx=0, pady=0, before=self.app.content_frame)
            
            if hasattr(self.app, "content_frame"):
                # Reset content frame to original position (right of sidebar)
                self.app.content_frame.pack_forget()
                self.app.content_frame.pack(side="right", fill="both", expand=True)
        except Exception as e:
            print("Error restoring layout:", e)

        # Destroy self (AnalysisPage) to free resources
        self.destroy()
        
        # Restore Report Page
        if hasattr(self.app, "load_report_page"):
            self.app.load_report_page()


# ─────────────────────────────────────────────────────────────────────────────
#  Home Page — Displays welcome_bg.png filling the entire content area
# ─────────────────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────
#  Logout Page — Displays confirmation modal card
# ─────────────────────────────────────────────────────────────────────────────
class LogoutPage(ctk.CTkFrame):
    """Clean centered logout confirmation card."""
    def __init__(self, parent, app):
        super().__init__(parent, fg_color="#F5F5F5", corner_radius=0, border_width=0)
        self.app = app

        import tkinter as _tk

        # ── Centered white card ───────────────────────────────────────────────
        card = ctk.CTkFrame(
            self,
            fg_color="white",
            corner_radius=16,
            border_width=1,
            border_color="#E8E8E8",
            width=360,
            height=268,
        )
        card.place(relx=0.5, rely=0.5, anchor="center")
        card.pack_propagate(False)

        # ── Exit icon in soft green circle ────────────────────────────────────
        icon_bg = ctk.CTkFrame(card, width=56, height=56,
                               corner_radius=28, fg_color="#EEF7EE")
        icon_bg.place(relx=0.5, rely=0.0, anchor="n", y=18)
        icon_bg.pack_propagate(False)

        icon_cv = _tk.Canvas(icon_bg, width=56, height=56,
                             bg="#EEF7EE", highlightthickness=0)
        icon_cv.place(x=0, y=0)
        # Door body (dark green)
        icon_cv.create_rectangle(12, 8, 34, 46, outline="#1B5E20", width=2, fill="")
        # Door inner indent
        icon_cv.create_rectangle(15, 12, 31, 42, outline="#2E7D32", width=1, fill="")
        # Door knob
        icon_cv.create_oval(28, 25, 33, 30, fill="#1B5E20", outline="")
        # Red exit arrow
        icon_cv.create_line(28, 27, 44, 27, fill="#C62828", width=2)
        icon_cv.create_line(37, 21, 44, 27, fill="#C62828", width=2)
        icon_cv.create_line(37, 33, 44, 27, fill="#C62828", width=2)

        # ── "Confirm Logout" two-tone heading ────────────────────────────────
        heading_frame = ctk.CTkFrame(card, fg_color="transparent")
        heading_frame.place(relx=0.5, rely=0.0, anchor="n", y=86)
        ctk.CTkLabel(
            heading_frame, text="Confirm ",
            font=("Segoe UI", 21, "bold"), text_color="#1B5E20"
        ).pack(side="left")
        ctk.CTkLabel(
            heading_frame, text="Logout",
            font=("Segoe UI", 21, "bold"), text_color="#C62828"
        ).pack(side="left")

        # # ── Divider: green line — red dot — red line ──────────────────────────
        # div_cv = _tk.Canvas(card, width=180, height=8,
        #                     bg="white", highlightthickness=0)
        # div_cv.place(relx=0.5, rely=0.0, anchor="n", y=120)
        # div_cv.create_line(0, 4, 78, 4,    fill="#1B5E20", width=2)
        # div_cv.create_oval(80, 1, 90, 9,   fill="#C62828", outline="")
        # div_cv.create_line(92, 4, 180, 4,  fill="#C62828", width=2)

        # ── Subtitle ──────────────────────────────────────────────────────────
        ctk.CTkLabel(
            card,
            text="Are you sure you want to log out of the system?",
            font=("Segoe UI", 11),
            text_color="#888888",
            fg_color="transparent",
        ).place(relx=0.5, rely=0.0, anchor="n", y=140)

        # ── Buttons ───────────────────────────────────────────────────────────
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.place(relx=0.5, rely=1.0, anchor="s", y=-20)

        # "Yes, Logout" — white fill, red border
        ctk.CTkButton(
            btn_frame,
            text="➜  Yes, Logout",
            font=("Segoe UI", 12, "bold"),
            fg_color="white",
            hover_color="#FFF0F0",
            text_color="#C62828",
            border_width=2,
            border_color="#C62828",
            width=130,
            height=38,
            corner_radius=9,
            command=self.perform_logout,
        ).pack(side="left", padx=(0, 10))

        # "Cancel" — solid dark green
        ctk.CTkButton(
            btn_frame,
            text="✕  Cancel",
            font=("Segoe UI", 12, "bold"),
            fg_color="#1B5E20",
            hover_color="#2E7D32",
            text_color="white",
            border_width=0,
            width=120,
            height=38,
            corner_radius=9,
            command=self.cancel_logout,
        ).pack(side="left")

    def perform_logout(self):
        # Disconnect serial if connected
        try:
            self.app.disconnect_esp32()
        except Exception:
            pass
        
        # Revert UI state
        # Destroy main UI elements packed in self.app
        try:
            if hasattr(self.app, "header") and self.app.header:
                self.app.header.destroy()
                self.app.header = None
            if hasattr(self.app, "sidebar") and self.app.sidebar:
                self.app.sidebar.destroy()
                self.app.sidebar = None
            if hasattr(self.app, "content_frame") and self.app.content_frame:
                self.app.content_frame.destroy()
                self.app.content_frame = None
        except Exception as e:
            print("Error clearing main UI on logout:", e)
            
        # Re-show admin login page
        self.app.show_admin_login()

    def cancel_logout(self):
        # Go back to Home page
        self.app._sidebar_nav(self.app.load_home, "home")


# ─────────────────────────────────────────────────────────────────────────────
#  Home Page — Displays welcome_bg.png inside a rounded card
# ─────────────────────────────────────────────────────────────────────────────
class HomePage(tk.Frame):
    """Full-screen welcome image page shown by default after login."""

    BG_IMAGE_PATH = os.path.join("settings", "welcome_bg.png")

    def __init__(self, parent, app):
        super().__init__(parent, bg="#F4F6F8")
        self.app = app
        self._photo = None
        self._raw_img = None

        # Container (no borders or corners, just fill)
        self.card = ctk.CTkFrame(
            self,
            fg_color="transparent",
            corner_radius=0,
            border_width=0
        )
        self.card.pack(fill="both", expand=True, padx=0, pady=0)

        # Canvas inside the card
        self._canvas = tk.Canvas(self.card, bg="#F4F6F8", highlightthickness=0)
        self._canvas.pack(fill="both", expand=True, padx=0, pady=0)
        self._img_item = self._canvas.create_image(0, 0, anchor="nw")

        # Load the image once
        self._load_image()

        # Re-scale when window resizes
        self._canvas.bind("<Configure>", self._on_resize)

    def _load_image(self):
        try:
            from PIL import Image
            # ── Use preloaded image if available (loaded during splash) ──
            # The background preload thread decoded this image into RAM so
            # the first open has zero disk I/O and no decode delay.
            cached = getattr(self.app, "_cached_bg_image", None)
            if cached is not None:
                self._raw_img = cached
            else:
                img_path = resource_path(self.BG_IMAGE_PATH)
                self._raw_img = Image.open(img_path)
        except Exception as e:
            print("HomePage image load error:", e)
            self._raw_img = None

    def _on_resize(self, event=None):
        if hasattr(self, "_resize_job") and self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(100, self._do_resize)

    def _do_resize(self):
        self._resize_job = None
        if self._raw_img is None:
            return
        try:
            from PIL import Image, ImageTk
            w = self._canvas.winfo_width()
            h = self._canvas.winfo_height()
            if w < 10 or h < 10:
                return
            resized = self._raw_img.resize((w, h), Image.Resampling.LANCZOS)
            
            self._photo = ImageTk.PhotoImage(resized)
            self._canvas.itemconfig(self._img_item, image=self._photo)
        except Exception as e:
            print("HomePage resize error:", e)



if __name__ == "__main__":
    # ── Create main window ────────────────────────────────────────────
    # CherryApp.__init__ now does: state("zoomed") → withdraw() → build
    # login page while hidden.  No second withdraw() needed here.
    app = CherryApp()

    # ── Full-screen splash shows immediately ──────────────────────────
    splash = SplashScreen(app)
    splash.update()

    # ════════════════════════════════════════════════════════════════
    #  REAL BACKGROUND PRE-LOADING
    #  Professional apps use splash loading time to do actual work:
    #    • Initialise all databases and run any pending migrations
    #    • Reload the live component-map from the DB
    #    • Pre-decode heavy images (welcome background, logo) into RAM
    #    • Cache frequently-used DB strings so first page is instant
    #  The splash progress bar now reflects REAL task completion.
    # ════════════════════════════════════════════════════════════════
    _preload_done  = threading.Event()
    _PRELOAD_STEPS = 5

    def _background_preload():
        """Heavy I/O on a daemon thread while the splash animation plays."""
        completed = 0
        try:
            # Step 1 ── Init / migrate all SQLite databases ────────────
            app.after(0, lambda: splash.set_status("Initialising databases…"))
            SetupDatabase.init_db()
            completed += 1
            app.after(0, lambda v=completed / _PRELOAD_STEPS:
                       splash._set_real_progress(v))

            # Step 2 ── Reload the global component map from DB ────────
            app.after(0, lambda: splash.set_status("Loading component map…"))
            try:
                global COMP_MAP
                COMP_MAP = load_component_map()
            except Exception:
                pass
            completed += 1
            app.after(0, lambda v=completed / _PRELOAD_STEPS:
                       splash._set_real_progress(v))

            # Step 3 ── Pre-decode the welcome background image ────────
            # PIL.Image.load() forces full pixel decode into RAM so the
            # first time the HomePage opens, there is zero disk I/O.
            app.after(0, lambda: splash.set_status("Loading display resources…"))
            try:
                from PIL import Image as _Im
                _bg_path = resource_path(os.path.join("settings", "welcome_bg.png"))
                if os.path.exists(_bg_path):
                    _img = _Im.open(_bg_path)
                    _img.load()   # force full decode — LANCZOS resize later is faster
                    app._cached_bg_image = _img
            except Exception:
                pass
            completed += 1
            app.after(0, lambda v=completed / _PRELOAD_STEPS:
                       splash._set_real_progress(v))

            # Step 4 ── Pre-decode the company logo ───────────────────
            try:
                from PIL import Image as _Im
                _logo_p = resource_path(os.path.join("settings", "cherry_full_logo.png"))
                if os.path.exists(_logo_p):
                    _logo = _Im.open(_logo_p)
                    _logo.load()
                    app._cached_logo_image = _logo
            except Exception:
                pass
            completed += 1
            app.after(0, lambda v=completed / _PRELOAD_STEPS:
                       splash._set_real_progress(v))

            # Step 5 ── Cache admin / company name strings ────────────
            app.after(0, lambda: splash.set_status("Almost ready…"))
            try:
                app._cached_company_name = SetupDatabase.get_company_name()
                app._cached_admin_name   = SetupDatabase.get_admin_name()
            except Exception:
                pass
            completed += 1
            app.after(0, lambda v=completed / _PRELOAD_STEPS:
                       splash._set_real_progress(v))

            app.after(0, lambda: splash.set_status("Ready  ✓"))

        except Exception as _e:
            print(f"[Preload] {_e}")
        finally:
            _preload_done.set()

    threading.Thread(target=_background_preload, daemon=True).start()

    # ── Reveal: wait for preload → fade splash → show main window ────
    def _reveal_app():
        _retries = [0]
        def _check_and_reveal():
            # Give preload up to 3 extra seconds on slow machines.
            # On fast machines _preload_done fires well before 2.5 s.
            if _preload_done.is_set() or _retries[0] >= 30:
                def _on_splash_done():
                    try:
                        app.deiconify()          # Show the window first
                        # Re-apply zoomed AFTER deiconify — on Windows,
                        # withdraw() resets the state so we must set it again
                        # here to guarantee the window opens fullscreen.
                        try:
                            app.state("zoomed")
                        except Exception:
                            try:
                                sw = app.winfo_screenwidth()
                                sh = app.winfo_screenheight()
                                app.geometry(f"{sw}x{sh}+0+0")
                            except Exception:
                                pass
                        app.lift()
                        app.focus_force()
                    except Exception:
                        pass
                try:
                    splash.fade_out(on_done=_on_splash_done)
                except Exception:
                    try:
                        app.deiconify()
                    except Exception:
                        pass
            else:
                _retries[0] += 1
                app.after(100, _check_and_reveal)
        _check_and_reveal()

    app.after(2500, _reveal_app)

    app.mainloop()
