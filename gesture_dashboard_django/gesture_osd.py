"""
gesture_osd.py — a small on-screen "toast" popup that looks like the
native Windows volume/brightness overlay. Used for BOTH brightness and
volume, with a matching look (icon + progress bar) for each.

WHY WE DRAW OUR OWN POPUP (rather than only relying on Windows):
  Windows has a real, public virtual-key for volume (VK_VOLUME_UP /
  VK_VOLUME_DOWN). Sending that key is exactly what your volume keys do,
  so Windows' OWN volume icon+bar appears automatically for volume — no
  drawing needed from us for that part. gesture_control.py still sends
  that key.

  There is NO equivalent public key for brightness — the brightness OSD
  you see when you press a laptop's Fn+brightness keys is drawn by the
  laptop maker's own hotkey software (Acer/Dell/Lenovo/etc.), not by a
  generic Windows API — so a script can't "ask" Windows to show that
  exact popup.

  This module draws our OWN small popup for both, so you always get the
  same consistent visual feedback in the same place regardless of which
  gesture you used, styled to look similar to the native ones.

USAGE:
    osd = OSD()
    osd.show("BRIGHTNESS", 72, kind="brightness")
    osd.show("VOLUME", 40, kind="volume")
    ...
    osd.pump()                  # call this once per loop iteration,
                                 # every frame, even when not showing
                                 # anything — it drives the fade-out timer
    ...
    osd.destroy()                # call once when your program exits
"""

import time
import tkinter as tk


class OSD:
    def __init__(self, hide_after=1.1):
        self.hide_after = hide_after
        self._visible = False
        self._hide_at = 0.0

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.overrideredirect(True)          # no titlebar/border
        self.root.attributes("-topmost", True)     # always on top
        try:
            self.root.attributes("-alpha", 0.90)    # slight transparency
        except tk.TclError:
            pass

        self.width, self.height = 260, 64
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = (screen_w - self.width) // 2
        y = int(screen_h * 0.85)
        self.root.geometry(f"{self.width}x{self.height}+{x}+{y}")

        self.canvas = tk.Canvas(
            self.root, width=self.width, height=self.height,
            bg="#202020", highlightthickness=0,
        )
        self.canvas.pack(fill="both", expand=True)

    def _draw_sun_icon(self, cx, cy, r=8):
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                 outline="white", width=2)
        for dx, dy in ((0, -14), (0, 14), (-14, 0), (14, 0),
                       (-10, -10), (10, -10), (-10, 10), (10, 10)):
            self.canvas.create_line(cx, cy, cx + dx, cy + dy,
                                     fill="white", width=1)

    def _draw_speaker_icon(self, cx, cy):
        # speaker body (a little box + triangle "cone")
        box_w, box_h = 6, 10
        self.canvas.create_rectangle(
            cx - 14, cy - box_h // 2, cx - 14 + box_w, cy + box_h // 2,
            fill="white", outline="white",
        )
        self.canvas.create_polygon(
            cx - 14 + box_w, cy - box_h // 2,
            cx - 14 + box_w, cy + box_h // 2,
            cx - 2, cy + 12,
            cx - 2, cy - 12,
            fill="white", outline="white",
        )
        # sound waves (two small arcs)
        self.canvas.create_arc(cx + 1, cy - 9, cx + 13, cy + 9,
                                start=300, extent=120, style="arc",
                                outline="white", width=2)
        self.canvas.create_arc(cx + 6, cy - 13, cx + 22, cy + 13,
                                start=300, extent=120, style="arc",
                                outline="white", width=2)

    def show(self, label, percent, kind="brightness"):
        """Show/update the popup.
        label: short text, e.g. 'BRIGHTNESS' or 'VOLUME'.
        percent: 0-100.
        kind: 'brightness' (sun icon) or 'volume' (speaker icon).
        """
        percent = max(0, min(100, int(percent)))
        self.canvas.delete("all")

        cx, cy = 28, 24
        if kind == "volume":
            self._draw_speaker_icon(cx, cy)
        else:
            self._draw_sun_icon(cx, cy)

        # small caption
        self.canvas.create_text(20, 46, anchor="w", text=label,
                                 fill="#bbbbbb", font=("Segoe UI", 8))

        # track + fill bar
        bar_x0, bar_x1, bar_y = 56, self.width - 40, 24
        self.canvas.create_line(bar_x0, bar_y, bar_x1, bar_y,
                                 fill="#4d4d4d", width=6, capstyle="round")
        fill_x1 = bar_x0 + (bar_x1 - bar_x0) * (percent / 100)
        if fill_x1 > bar_x0:
            self.canvas.create_line(bar_x0, bar_y, fill_x1, bar_y,
                                     fill="#4da3ff", width=6, capstyle="round")

        self.canvas.create_text(self.width - 20, bar_y, text=str(percent),
                                 fill="white", font=("Segoe UI", 10))

        if not self._visible:
            self.root.deiconify()
            self._visible = True
        self._hide_at = time.time() + self.hide_after

    def flash_text(self, label):
        """Show/update the popup with just a short, big centered label and
        no icon or progress bar — used for one-shot actions that don't
        have a 0-100 level to show (e.g. slide navigation), for example:
            osd.flash_text("NEXT SLIDE")
        """
        self.canvas.delete("all")
        self.canvas.create_text(
            self.width // 2, self.height // 2, text=label,
            fill="white", font=("Segoe UI", 14, "bold"),
        )
        if not self._visible:
            self.root.deiconify()
            self._visible = True
        self._hide_at = time.time() + self.hide_after

    def pump(self):
        """Call once per loop iteration. Non-blocking — just services the
        fade-out timer and lets Tk process its window without a full
        mainloop, so it can share the loop with OpenCV."""
        try:
            if self._visible and time.time() > self._hide_at:
                self.root.withdraw()
                self._visible = False
            self.root.update_idletasks()
            self.root.update()
        except tk.TclError:
            pass

    def destroy(self):
        try:
            self.root.destroy()
        except tk.TclError:
            pass