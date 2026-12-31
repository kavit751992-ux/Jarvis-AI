import colorsys
import math
import os
import queue
import socket
import sys
import threading
import time
import tkinter as tk
from tkinter import simpledialog

if sys.stdout is None:  # no CMD window
    sys.stdout = sys.stderr = open(os.devnull, "w")

# only one Jarvis: a second launch just shows the first one
server = socket.socket()
try:
    server.bind(("127.0.0.1", 50737))
    server.listen()
except OSError:
    if "--hidden" not in sys.argv:
        socket.create_connection(("127.0.0.1", 50737), timeout=2).close()
    sys.exit()

import jarvis

BG, PANEL, BLUE, WHITE = "#050b14", "#0b1726", "#35d0ff", "#dff6ff"
events = queue.Queue()  # worker -> window
typed = queue.Queue()   # window -> worker


def log(*parts):
    events.put(("log", " ".join(str(p) for p in parts)))


def ask_number(prompt):
    reply = queue.Queue()
    events.put(("ask", (prompt, reply)))
    return reply.get()


jarvis.print = log
jarvis.ask_number = ask_number


woken = 0  # until this time, no need to say "Jarvis"


def wait_for_show():
    while True:
        server.accept()[0].close()
        events.put(("show", True))


def wait_for_hotkey():
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    if not user32.RegisterHotKey(None, 1, 0x4003, 0x4A):  # Ctrl+Alt+J
        log("Ctrl+Alt+J is used by another app.")
        return
    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == 0x0312:
            events.put(("hotkey", None))


def worker():
    global woken
    try:
        import comtypes
        comtypes.CoInitialize()  # voice needs this in a thread
        jarvis.greet()
    except Exception as error:
        log("Error:", error)
    while True:
        try:
            if not typed.empty():
                heard = "jarvis " + typed.get()
            elif mic_on.is_set():
                events.put(("state", "LISTENING"))
                heard = jarvis.listen()
                if heard and time.time() < woken and "jarvis" not in heard:
                    heard = "jarvis " + heard
            else:
                events.put(("state", "MIC OFF"))
                heard = "jarvis " + typed.get(timeout=1)
            if "jarvis" in heard:
                woken = 0
                events.put(("show", False))
                events.put(("state", "WORKING"))
            if heard and not jarvis.handle(heard):
                events.put(("quit", None))
                return
        except queue.Empty:
            pass
        except Exception as error:
            log("Microphone problem:", error)
            mic_on.clear()


def hexagon(x, y, r, turn, wave=0, phase=0):
    points = []
    for i in range(6):
        d = r + wave * math.sin(phase + i * 2.1)  # each corner breathes on its own
        points += [x + d * math.cos(turn + i * math.pi / 3),
                   y + d * math.sin(turn + i * math.pi / 3)]
    return points


def shade(hue, light, sat=0.85):
    r, g, b = colorsys.hls_to_rgb(hue % 1, light, sat)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def animate(tick=0):
    canvas.delete("all")
    mode = state.cget("text")
    speed, wave = {"WORKING": (3.0, 14), "LISTENING": (1.4, 9)}.get(mode, (0.5, 3))
    move = animate.phase = animate.phase + 0.08 * speed
    base = 0.52 + 0.08 * math.sin(tick / 45)  # shimmers between cyan and blue
    for i in range(14):  # soft glow, dark outside to bright inside
        canvas.create_polygon(hexagon(150, 130, 112 - i * 6, move / 4 + i * 0.09, wave, move + i * 0.4),
                              fill=shade(base + i * 0.008, 0.07 + i * 0.045), outline="", smooth=False)
    for k in range(3):  # moving light edges
        canvas.create_polygon(hexagon(150, 130, 100 - k * 14, -move / (3 + k) + k, wave, move * 1.3 + k * 2),
                              fill="", outline=shade(base + k * 0.06, 0.65), width=2)
    # a glint that travels around the logo
    gx, gy = 150 + 52 * math.cos(move), 130 + 52 * math.sin(move)
    for r, light in ((11, 0.6), (7, 0.78), (3, 0.97)):
        canvas.create_oval(gx - r, gy - r, gx + r, gy + r, fill=shade(base, light), outline="")
    r = 22 + wave * 0.6 * math.sin(move * 2)
    canvas.create_polygon(150, 130 - r, 150 + r, 130, 150, 130 + r, 150 - r, 130, fill=WHITE)
    root.after(40, animate, tick + 1)


animate.phase = 0.0


hide_job = None


def hide():
    global hide_job
    hide_job = None
    # stay open while you are typing or Jarvis is working
    if entry.get() or state.cget("text") == "WORKING":
        later()
    else:
        root.withdraw()


def later():
    global hide_job
    if hide_job:
        root.after_cancel(hide_job)
    hide_job = root.after(12000, hide)


def show(take_focus):
    hidden = root.state() != "normal"
    before = None
    if os.name == "nt" and not take_focus:
        import ctypes
        before = ctypes.windll.user32.GetForegroundWindow()
    if hidden:
        root.deiconify()
    root.lift()
    if take_focus:
        root.focus_force()
        entry.focus_set()
    elif before and hidden:  # keep your app active, so "close tab" still works
        root.after(100, lambda: ctypes.windll.user32.SetForegroundWindow(before))
    later()


def poll():
    global woken
    while not events.empty():
        kind, data = events.get()
        if kind == "log":
            box.config(state="normal")
            box.insert("end", data + "\n")
            box.see("end")
            box.config(state="disabled")
        elif kind == "state":
            state.config(text=data)
        elif kind == "show":
            show(data)
        elif kind == "hotkey":
            woken = time.time() + 15
            show(True)
        elif kind == "ask":
            prompt, reply = data
            reply.put(simpledialog.askstring("JARVIS", prompt, parent=root) or "")
        else:
            root.destroy()
            return
    root.after(100, poll)


def send(_=None):
    if entry.get().strip():
        typed.put(entry.get().strip().lower())
        entry.delete(0, "end")


def toggle():
    if mic_on.is_set():
        mic_on.clear()
    else:
        mic_on.set()
    button.config(text="Mic: ON" if mic_on.is_set() else "Mic: OFF")


root = tk.Tk()
root.title("JARVIS")
root.geometry(f"360x560+{root.winfo_screenwidth() - 380}+20")  # top right, like Siri
root.attributes("-topmost", True)
root.protocol("WM_DELETE_WINDOW", root.withdraw)  # X only hides it
root.configure(bg=BG)
icon = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "logo.ico")
if os.path.exists(icon):
    root.iconbitmap(icon)

mic_on = threading.Event()
mic_on.set()
canvas = tk.Canvas(root, width=300, height=260, bg=BG, highlightthickness=0)
canvas.pack(pady=(10, 0))
state = tk.Label(root, text="STARTING", fg=BLUE, bg=BG, font=("Segoe UI", 12, "bold"))
state.pack()
box = tk.Text(root, height=12, bg=PANEL, fg=WHITE, relief="flat", wrap="word",
              font=("Consolas", 10), state="disabled", padx=10, pady=8)
box.pack(fill="both", expand=True, padx=14, pady=10)
row = tk.Frame(root, bg=BG)
row.pack(fill="x", padx=14, pady=(0, 14))
button = tk.Button(row, text="Mic: ON", command=toggle, bg=PANEL, fg=BLUE, relief="flat")
button.pack(side="right", padx=(8, 0), ipadx=6)
entry = tk.Entry(row, bg=PANEL, fg=WHITE, insertbackground=WHITE, relief="flat", font=("Segoe UI", 11))
entry.pack(side="left", fill="x", expand=True, ipady=6)
entry.bind("<Return>", send)

threading.Thread(target=worker, daemon=True).start()
threading.Thread(target=wait_for_show, daemon=True).start()
if os.name == "nt":
    threading.Thread(target=wait_for_hotkey, daemon=True).start()
if "--hidden" in sys.argv:
    root.withdraw()
else:
    later()
animate()
poll()
root.mainloop()
