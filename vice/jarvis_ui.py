"""Black-and-emerald desktop widgets for VICE; no third-party UI dependencies."""
import math
import tkinter as tk
from tkinter import ttk


class JarvisTranscript(tk.Frame):
    """Scrollable chat transcript with left/right message bubbles and safe Markdown subset."""
    def __init__(self, master, background="#050806", **kwargs):
        super().__init__(master, background=background, **kwargs)
        self.background = background
        self._stream_text = None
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
        if self.winfo_exists() and self.winfo_ismapped():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def begin_stream_message(self):
        """Create a VICE bubble that can be filled as local model tokens arrive."""
        row = tk.Frame(self.body, background=self.background)
        row.pack(fill="x", padx=18, pady=7)
        bubble = tk.Frame(row, background="#0B120D", highlightthickness=1, highlightbackground="#174D35")
        bubble.pack(side="left", padx=(0, 70))
        tk.Label(bubble, text="VICE", background="#0B120D", foreground="#00D982",
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x", padx=13, pady=(9, 1))
        text = tk.Text(bubble, wrap="word", height=1, width=58, padx=13, pady=5,
                       bd=0, relief="flat", background="#0B120D", foreground="#E5F2E9",
                       insertbackground="#E5F2E9", font=("Segoe UI", 10), highlightthickness=0)
        text.pack(fill="both", expand=True)
        self._stream_text = text
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def append_stream_message(self, chunk):
        """Append a model token chunk to the active streaming bubble."""
        if self._stream_text is None or not self._stream_text.winfo_exists():
            self.begin_stream_message()
        self._stream_text.configure(state="normal")
        self._stream_text.insert("end", str(chunk))
        self._stream_text.see("end")
        self._stream_text.configure(state="disabled")
        self._stream_text.configure(state="normal")
        self._stream_text.update_idletasks()
        lines = self._stream_text.count("1.0", "end", "displaylines")
        self._stream_text.configure(height=max(1, min(int(lines[0] if lines else 1), 24)), state="disabled")
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def finish_stream_message(self):
        if self._stream_text is not None and self._stream_text.winfo_exists():
            self._stream_text.configure(state="disabled")
        self._stream_text = None

    def add_message(self, who, content, segments):
        is_user = str(who).lower() in {"you", "user"}
        row = tk.Frame(self.body, background=self.background)
        row.pack(fill="x", padx=18, pady=7)
        bubble_bg = "#103B29" if is_user else "#0B120D"
        bubble = tk.Frame(row, background=bubble_bg, highlightthickness=1,
                          highlightbackground="#17613F" if is_user else "#174D35")
        bubble.pack(side="right" if is_user else "left", padx=(70, 0) if is_user else (0, 70))
        label = tk.Label(bubble, text="YOU" if is_user else "VICE",
                         background=bubble_bg, foreground="#00FF88" if is_user else "#00D982",
                         font=("Segoe UI", 8, "bold"), anchor="w")
        label.pack(fill="x", padx=13, pady=(9, 1))
        text = tk.Text(bubble, wrap="word", height=1, width=58, padx=13, pady=5,
                       bd=0, relief="flat", background=bubble_bg, foreground="#E5F2E9",
                       insertbackground="#E5F2E9", font=("Segoe UI", 10),
                       highlightthickness=0, spacing1=2, spacing3=3)
        text.tag_configure("heading", foreground="#00FF88", font=("Segoe UI", 11, "bold"))
        text.tag_configure("bold", font=("Segoe UI", 10, "bold"))
        text.tag_configure("italic", font=("Segoe UI", 10, "italic"))
        text.tag_configure("inline_code", foreground="#9BFFC7", background="#07150D", font=("Consolas", 9))
        text.tag_configure("code", foreground="#C9F7DA", background="#07150D", font=("Consolas", 9))
        text.tag_configure("muted", foreground="#8FA79A")
        text.tag_configure("message", foreground="#E5F2E9")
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
    """Animated emerald reactor orb with explicit voice-processing states."""
    COLORS = {"idle": "#00A86B", "listening": "#00FF88",
              "thinking": "#A3E635", "speaking": "#34D399"}

    def __init__(self, master, background="#050806", **kwargs):
        super().__init__(master, height=280, background=background,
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
        w, h = max(self.winfo_width(), 360), max(self.winfo_height(), 220)
        cx, cy = w / 2, h / 2 - 5
        color = self.COLORS[self.mode]
        pulse = (self.phase % 40) / 40
        radius = 90 + (8 * pulse if self.mode != "idle" else 2 * pulse)

        # Dark core with layered emerald reactor rings.
        for r, width, shade in (
            (radius + 39, 1, "#103B29"),
            (radius + 29, 2, "#174D35"),
            (radius + 18, 1, "#087A49"),
            (radius, 3, color),
            (radius - 13, 1, "#00C978"),
        ):
            self.create_oval(cx-r, cy-r, cx+r, cy+r, outline=shade, width=width)

        # Three moving arc segments create the rotating reactor effect.
        for offset, shade in ((0, "#00FF88"), (120, "#00A86B"), (240, "#34D399")):
            self.create_arc(
                cx-radius-29, cy-radius-29, cx+radius+29, cy+radius+29,
                start=(self.phase * 2 + offset) % 360, extent=48,
                style="arc", outline=shade, width=2
            )

        # Neural particles orbit the centre and react to the active voice state.
        for index in range(72):
            angle = index * 6.283185307179586 / 72 + self.phase * 0.008
            wobble = 5 * math.sin(angle * 4 + self.phase * 0.035)
            orbit = radius + 20 + wobble
            x = cx + math.cos(angle) * orbit
            y = cy + __import__("math").sin(angle) * orbit
            dot = 3 if index % 6 == 0 else 2
            particle = "#00FF88" if index % 3 else "#34D399"
            self.create_oval(x-dot, y-dot, x+dot, y+dot, fill=particle, outline="")

        self.create_oval(cx-19, cy-19, cx+19, cy+19,
                         fill="#07150D", outline="#00FF88", width=2)
        self.create_oval(cx-7, cy-7, cx+7, cy+7, fill=color, outline="")
        self.create_text(cx, cy-5, text="VICE", fill="#E5F2E9",
                         font=("JetBrains Mono", 11, "bold"))
        self.create_text(cx, cy+13, text="LOCAL AI", fill="#00FF88",
                         font=("JetBrains Mono", 6, "bold"))
        self.create_text(cx, cy + 119, text=self.mode.upper(), fill="#9BFFC7",
                         font=("Segoe UI", 8, "bold"))


