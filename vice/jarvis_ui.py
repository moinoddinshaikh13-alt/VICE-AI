"""Responsive black-and-emerald desktop widgets for VICE."""
import math
import tkinter as tk
from tkinter import ttk


def _fit_text_widget_height(widget):
    """Expand a wrapped message Text widget to its full rendered content height."""
    display_lines = widget.count("1.0", "end", "displaylines")
    lines = max(1, int(display_lines[0] if display_lines else 1))
    widget.configure(height=lines)


class JarvisTranscript(tk.Frame):
    """Scrollable transcript; supports batched history rendering to keep Tk responsive."""
    def __init__(self, master, background="#050806", **kwargs):
        super().__init__(master, background=background, **kwargs)
        self.background = background
        self._stream_text = None
        self._batch_depth = 0
        self.canvas = tk.Canvas(self, background=background, highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.body = tk.Frame(self.canvas, background=background)
        self.window_id = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._sync_scroll)
        self.body.bind("<MouseWheel>", self._mousewheel)
        # Bind at the toplevel so wheel input also works over nested message
        # labels/frames, not only over the canvas or Text widgets.
        self.bind_all("<MouseWheel>", self._mousewheel, add="+")
        self.bind_all("<Button-4>", self._mousewheel, add="+")
        self.bind_all("<Button-5>", self._mousewheel, add="+")
        self.canvas.bind("<Configure>", self._resize_body)
        self.canvas.bind("<MouseWheel>", self._mousewheel)

    def _sync_scroll(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize_body(self, event):
        self.canvas.itemconfigure(self.window_id, width=event.width)

    def _mousewheel(self, event):
        widget = getattr(event, "widget", None)
        while widget is not None and widget is not self:
            widget = getattr(widget, "master", None)
        if widget is not self:
            return None
        if self.winfo_exists() and self.winfo_ismapped():
            number = getattr(event, "num", None)
            if number == 4:
                units = -1
            elif number == 5:
                units = 1
            else:
                delta = int(getattr(event, "delta", 0) or 0)
                units = int(-delta / 120)
                if units == 0 and delta:
                    units = -1 if delta > 0 else 1
            if units:
                self.canvas.yview_scroll(units, "units")

    def begin_batch(self):
        """Defer expensive geometry/scroll work while loading many stored messages."""
        self._batch_depth += 1

    def end_batch(self):
        if self._batch_depth:
            self._batch_depth -= 1
        if not self._batch_depth:
            # First let Tk calculate wrapped line counts at the final widget width.
            self.update_idletasks()
            for row in self.body.winfo_children():
                for bubble in row.winfo_children():
                    for widget in bubble.winfo_children():
                        if isinstance(widget, tk.Text) and widget.winfo_exists():
                            _fit_text_widget_height(widget)
            # Recalculate the canvas after expanding every batched message widget.
            self.update_idletasks()
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self.canvas.yview_moveto(1.0)

    def begin_stream_message(self):
        row = tk.Frame(self.body, background=self.background)
        row.pack(fill="x", padx=12, pady=6)
        bubble = tk.Frame(row, background="#0B1710", highlightthickness=1,
                          highlightbackground="#17613F")
        bubble.pack(side="left", fill="x", expand=True, padx=(0, 12))
        tk.Label(bubble, text="VICE", background="#0B1710", foreground="#00E88A",
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x", padx=12, pady=(8, 1))
        text = tk.Text(bubble, wrap="word", height=1, width=44, padx=12, pady=5,
                       bd=0, relief="flat", background="#0B1710", foreground="#E5F2E9",
                       insertbackground="#E5F2E9", font=("Segoe UI", 10), highlightthickness=0)
        text.pack(fill="both", expand=True)
        text.bind("<MouseWheel>", self._mousewheel)
        self._stream_text = text
        if not self._batch_depth:
            self.canvas.yview_moveto(1.0)

    def append_stream_message(self, chunk):
        if self._stream_text is None or not self._stream_text.winfo_exists():
            self.begin_stream_message()
        self._stream_text.configure(state="normal")
        self._stream_text.insert("end", str(chunk))
        self._stream_text.see("end")
        if not self._batch_depth:
            self._stream_text.update_idletasks()
            lines = self._stream_text.count("1.0", "end", "displaylines")
            self._stream_text.configure(height=max(1, int(lines[0] if lines else 1)))
            self.canvas.yview_moveto(1.0)

    def finish_stream_message(self):
        if self._stream_text is not None and self._stream_text.winfo_exists():
            self._stream_text.configure(state="disabled")
        self._stream_text = None

    def add_message(self, who, content, segments):
        is_user = str(who).lower() in {"you", "user"}
        row = tk.Frame(self.body, background=self.background)
        row.pack(fill="x", padx=12, pady=6)
        bubble_bg = "#103B29" if is_user else "#0B1710"
        bubble = tk.Frame(row, background=bubble_bg, highlightthickness=1,
                          highlightbackground="#17613F" if is_user else "#174D35")
        bubble.pack(side="right" if is_user else "left", fill="x", expand=True,
                    padx=(44, 0) if is_user else (0, 12))
        tk.Label(bubble, text="YOU" if is_user else "VICE",
                 background=bubble_bg, foreground="#00FF88" if is_user else "#00D982",
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(fill="x", padx=12, pady=(8, 1))
        text = tk.Text(bubble, wrap="word", height=1, width=44, padx=12, pady=5,
                       bd=0, relief="flat", background=bubble_bg, foreground="#E5F2E9",
                       insertbackground="#E5F2E9", font=("Segoe UI", 10),
                       highlightthickness=0, spacing1=2, spacing3=3)
        text.bind("<MouseWheel>", self._mousewheel)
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
        if not self._batch_depth:
            self.update_idletasks()
            _fit_text_widget_height(text)
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self.canvas.yview_moveto(1.0)

    def clear(self):
        self._stream_text = None
        for child in self.body.winfo_children():
            child.destroy()
        if not self._batch_depth:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self.canvas.yview_moveto(0.0)


class JarvisOrb(tk.Canvas):
    """Modern responsive reactor orb with state-aware motion and clean typography."""
    COLORS = {"idle": "#00D982", "listening": "#00FF9D",
              "thinking": "#B4F34A", "speaking": "#42E6B5"}

    def __init__(self, master, background="#050806", **kwargs):
        super().__init__(master, background=background, highlightthickness=0, bd=0, **kwargs)
        self.mode = "idle"
        self.phase = 0.0
        self.bind("<Configure>", lambda _event: self.draw())
        self.after(50, self._animate)

    def set_mode(self, mode):
        self.mode = mode if mode in self.COLORS else "idle"
        self.draw()

    def _animate(self):
        if not self.winfo_exists():
            return
        self.phase = (self.phase + (4.2 if self.mode in {"listening", "speaking"} else 1.7)) % 360
        self.draw()
        self.after(50, self._animate)

    def draw(self):
        self.delete("all")
        width = max(1, self.winfo_width())
        height = max(1, self.winfo_height())
        cx, cy = width / 2, height / 2
        radius = max(48, min(width, height) * 0.285)
        color = self.COLORS[self.mode]
        pulse = 0.5 + 0.5 * math.sin(math.radians(self.phase * 2.0))
        glow = 5 + 5 * pulse if self.mode != "idle" else 2 + 2 * pulse

        # Soft layered halo, kept inside the canvas at every window size.
        for index in range(8, 0, -1):
            r = radius + 5 + index * 2
            self.create_oval(cx-r, cy-r, cx+r, cy+r,
                             outline="#092719", width=1)
        self.create_oval(cx-radius-12, cy-radius-12, cx+radius+12, cy+radius+12,
                         outline="#0B5B3A", width=1)
        self.create_oval(cx-radius-glow, cy-radius-glow, cx+radius+glow, cy+radius+glow,
                         outline=color, width=2)
        self.create_oval(cx-radius+7, cy-radius+7, cx+radius-7, cy+radius-7,
                         outline="#087A4B", width=1)
        self.create_oval(cx-radius+17, cy-radius+17, cx+radius-17, cy+radius-17,
                         outline="#0C4D34", width=1)

        # Rotating light arcs and particles give the orb motion without a dated dotted cage.
        for offset, shade, extent in ((0, "#00FF9D", 82), (135, "#16B981", 56), (250, "#70F0C0", 38)):
            self.create_arc(cx-radius-5, cy-radius-5, cx+radius+5, cy+radius+5,
                            start=(self.phase * 1.5 + offset) % 360, extent=extent,
                            style="arc", outline=shade, width=3)
        particle_count = 48
        for index in range(particle_count):
            angle = (2 * math.pi * index / particle_count) + math.radians(self.phase * 0.32)
            orbit = radius + 5 + 2.5 * math.sin(angle * 3 + self.phase * 0.025)
            x, y = cx + math.cos(angle) * orbit, cy + math.sin(angle) * orbit
            dot = 1.5 + (1.1 if index % 6 == 0 else 0)
            self.create_oval(x-dot, y-dot, x+dot, y+dot,
                             fill="#75F6C4" if index % 4 else color, outline="")

        core = max(27, radius * 0.22)
        self.create_oval(cx-core-5, cy-core-5, cx+core+5, cy+core+5,
                         outline="#0C6A45", width=2)
        self.create_oval(cx-core, cy-core, cx+core, cy+core,
                         fill="#07150D", outline=color, width=2)
        self.create_text(cx, cy-5, text="VICE", fill="#F0FFF7",
                         font=("Segoe UI", max(10, int(core * 0.43)), "bold"))
        self.create_text(cx, cy+int(core * 0.48), text="LOCAL AI", fill="#6AF0B6",
                         font=("Segoe UI", max(6, int(core * 0.18)), "bold"))
        self.create_text(cx, cy+radius+27, text=self.mode.upper(), fill="#9BFFC7",
                         font=("Segoe UI", 8, "bold"))
