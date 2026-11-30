"""JARVIS-inspired Tkinter widgets for VICE; no third-party UI dependencies."""
import tkinter as tk
from tkinter import ttk


class JarvisTranscript(tk.Frame):
    """Scrollable chat transcript with left/right message bubbles and safe Markdown subset."""
    def __init__(self, master, background="#050b13", **kwargs):
        super().__init__(master, background=background, **kwargs)
        self.background = background
        self.canvas = tk.Canvas(self, background=background, highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.body = tk.Frame(self.canvas, background=background)
        self.window_id = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._sync_scroll)
        self.canvas.bind("<Configure>", self._resize_body)
        self.canvas.bind_all("<MouseWheel>", self._mousewheel)

    def _sync_scroll(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize_body(self, event):
        self.canvas.itemconfigure(self.window_id, width=event.width)

    def _mousewheel(self, event):
        if self.winfo_exists():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def add_message(self, who, content, segments):
        is_user = str(who).lower() in {"you", "user"}
        row = tk.Frame(self.body, background=self.background)
        row.pack(fill="x", padx=18, pady=7)
        bubble_bg = "#07334a" if is_user else "#111d2b"
        bubble = tk.Frame(row, background=bubble_bg, highlightthickness=1,
                          highlightbackground="#087b9e" if is_user else "#183b50")
        bubble.pack(side="right" if is_user else "left", padx=(70, 0) if is_user else (0, 70))
        label = tk.Label(bubble, text="YOU" if is_user else "VICE",
                         background=bubble_bg, foreground="#35d7ff" if is_user else "#55c9e8",
                         font=("Segoe UI", 8, "bold"), anchor="w")
        label.pack(fill="x", padx=13, pady=(9, 1))
        text = tk.Text(bubble, wrap="word", height=1, width=58, padx=13, pady=5,
                       bd=0, relief="flat", background=bubble_bg, foreground="#e5f3fb",
                       insertbackground="#e5f3fb", font=("Segoe UI", 10),
                       highlightthickness=0, spacing1=2, spacing3=3)
        text.tag_configure("heading", foreground="#75e5ff", font=("Segoe UI", 11, "bold"))
        text.tag_configure("bold", font=("Segoe UI", 10, "bold"))
        text.tag_configure("italic", font=("Segoe UI", 10, "italic"))
        text.tag_configure("inline_code", foreground="#a5e9ff", background="#092537", font=("Consolas", 9))
        text.tag_configure("code", foreground="#d4f1ff", background="#092537", font=("Consolas", 9))
        text.tag_configure("muted", foreground="#8da8b8")
        text.tag_configure("message", foreground="#e5f3fb")
        for chunk, tag in segments:
            text.insert("end", chunk, tag)
        text.configure(state="disabled")
        text.pack(fill="both", expand=True)
        self.update_idletasks()
        display_lines = text.count("1.0", "end", "displaylines")
        lines = max(1, int(display_lines[0] if display_lines else 1))
        text.configure(height=min(lines, 24))
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def clear(self):
        for child in self.body.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0.0)


class JarvisOrb(tk.Canvas):
    """Animated cyan reactor orb with explicit idle/listening/thinking/speaking states."""
    COLORS = {"idle": "#087ba8", "listening": "#25e6ff",
              "thinking": "#438dff", "speaking": "#19d6c5"}

    def __init__(self, master, background="#050b13", **kwargs):
        super().__init__(master, height=142, background=background,
                         highlightthickness=0, bd=0, **kwargs)
        self.mode = "idle"
        self.phase = 0
        self.bind("<Configure>", lambda _e: self.draw())
        self.after(80, self._animate)

    def set_mode(self, mode):
        if mode not in self.COLORS:
            mode = "idle"
        self.mode = mode
        self.draw()

    def _animate(self):
        if not self.winfo_exists():
            return
        self.phase = (self.phase + (5 if self.mode in {"listening", "speaking"} else 2)) % 360
        self.draw()
        self.after(80, self._animate)

    def draw(self):
        self.delete("all")
        w, h = max(self.winfo_width(), 300), max(self.winfo_height(), 100)
        cx, cy = w / 2, h / 2
        color = self.COLORS[self.mode]
        pulse = (self.phase % 40) / 40
        radius = 36 + (5 * pulse if self.mode != "idle" else 0)
        for r, width, shade in ((radius + 23, 2, "#07364c"), (radius + 14, 2, "#075577"),
                                (radius, 3, color), (radius - 12, 1, "#0d9bc1")):
            self.create_oval(cx-r, cy-r, cx+r, cy+r, outline=shade, width=width)
        self.create_oval(cx-9, cy-9, cx+9, cy+9, fill=color, outline="")
        self.create_text(cx, cy + 65, text=self.mode.upper(), fill="#8bdff4",
                         font=("Segoe UI", 8, "bold"))


