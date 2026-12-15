import tkinter as tk

from database import get_door_stats, scan_code

NAVY = "#1f3a63"
GREEN_TXT = "#7ee05a"
GREEN_BTN = "#8be04e"
PILL_BG = "#dcf5e3"
PILL_TXT = "#1e7a3c"
BOX_BG = "#f0f3f8"
BOX_BORDER = "#e1e6ee"
LINE_GREEN = "#7ed957"
GRAY = "#8a94a3"
DARK = "#1c2430"

W, H = 360, 580
PAD = 14
CW = 322  # content width inside the card


def rounded(canvas, x1, y1, x2, y2, r, **kw):
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kw)


class DoorScanner(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="white")
        self.controller = controller

        # top navy strip
        tk.Frame(self, bg=NAVY, height=8).pack(fill="x")

        # card
        card = tk.Frame(self, bg="white", highlightbackground="#cfd6e0", highlightthickness=1)
        card.place(x=4, y=44, width=352, height=494)

        # header
        header = tk.Frame(card, bg=NAVY, height=38)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(
            header, text="TixGate", bg=NAVY, fg=GREEN_TXT, font=("Segoe UI", 11, "bold")
        ).pack(side="left", padx=12)
        tk.Label(header, text="☰ ☰ ☰ ☰", bg=NAVY, fg="#aab4c5", font=("Segoe UI", 9)).pack(
            side="right", padx=12
        )

        # title
        tk.Label(card, text="Door scanner", bg="white", fg=DARK, font=("Segoe UI", 14, "bold")).place(
            x=PAD, y=50
        )
        tk.Frame(card, bg=LINE_GREEN, height=2).place(x=PAD, y=91, width=CW)

        # code label + entry
        tk.Label(card, text="Code", bg="white", fg=GRAY, font=("Segoe UI", 8)).place(x=PAD, y=102)
        self.code = tk.StringVar(value="")
        entry = tk.Entry(
            card,
            textvariable=self.code,
            font=("Segoe UI", 10),
            fg=DARK,
            bg="white",
            relief="flat",
            highlightbackground="#cfd6e0",
            highlightthickness=1,
            highlightcolor="#cfd6e0",
        )
        entry.place(x=PAD, y=124, width=CW, height=27)
        entry.bind("<Return>", lambda e: self.scan_current_code())

        # result pill
        self.result_canvas = tk.Canvas(card, width=CW, height=27, bg="white", highlightthickness=0)
        self.result_canvas.place(x=PAD, y=165)
        self._set_result("Ready to scan", ok=None)

        # stat boxes
        bw = 156
        self.in_canvas = self._stat(card, PAD, 202, bw, "0", "In")
        self.left_canvas = self._stat(card, PAD + CW - bw, 202, bw, "0", "Left")

        # scan next button
        btn = tk.Canvas(card, width=CW, height=31, bg="white", highlightthickness=0, cursor="hand2")
        btn.place(x=PAD, y=274)
        rounded(btn, 0, 0, CW, 31, 8, fill=GREEN_BTN, outline="")
        btn.create_text(CW // 2, 16, text="Scan next", fill=DARK, font=("Segoe UI", 10, "bold"))
        btn.bind("<Button-1>", lambda e: self.scan_current_code())

        # (caption removed)

    def _stat(self, parent, x, y, w, value, label):
        h = 55
        c = tk.Canvas(parent, width=w, height=h, bg="white", highlightthickness=0)
        c.place(x=x, y=y)
        rounded(c, 0, 0, w, h, 8, fill=BOX_BG, outline=BOX_BORDER)
        c.create_text(w // 2, 20, text=str(value), fill=DARK, font=("Segoe UI", 15, "bold"), tags=("value",))
        c.create_text(w // 2, 43, text=label, fill=GRAY, font=("Segoe UI", 8), tags=("label",))
        return c

    def _update_stat(self, canvas, value):
        canvas.delete("value")
        w = int(canvas["width"])
        canvas.create_text(w // 2, 20, text=str(value), fill=DARK, font=("Segoe UI", 15, "bold"), tags=("value",))

    def _set_result(self, message, ok=None):
        self.result_canvas.delete("all")
        if ok is True:
            bg, fg = "#dcf5e3", "#1e7a3c"
        elif ok is False:
            bg, fg = "#fde2e2", "#b42318"
        else:
            bg, fg = "#eef2f7", "#5f6b7a"

        rounded(self.result_canvas, 0, 0, CW, 27, 13, fill=bg, outline="")
        self.result_canvas.create_text(CW // 2, 14, text=message, fill=fg, font=("Segoe UI", 8, "bold"))

    def refresh(self):
        stats = get_door_stats(self.controller.current_event_id)
        if not stats:
            self._set_result("Invalid: event not found", ok=False)
            self._update_stat(self.in_canvas, 0)
            self._update_stat(self.left_canvas, 0)
            return

        self._update_stat(self.in_canvas, stats["in_count"])
        self._update_stat(self.left_canvas, stats["left_count"])

        # املأ خانة الكود فقط إذا المستخدم ضغط Copy code في شاشة التذكرة
        copied_code = str(getattr(self.controller, "copied_ticket_code", "") or "").strip()
        if copied_code:
            self.code.set(copied_code)
            # نستهلكه مرة واحدة حتى لا يُعاد تعبئته كل مرة
            self.controller.copied_ticket_code = ""
        else:
            # لو ما ضغطش Copy code نخلي الخانة فاضية
            self.code.set("")
        # لا نغير الرسالة هنا حتى لا نمسح نتيجة آخر مسح

    def scan_current_code(self):
        code = self.code.get().strip()
        result = scan_code(code, self.controller.current_event_id)

        self._set_result(result["message"], ok=result["allowed"])
        self._update_stat(self.in_canvas, result["in_count"])
        self._update_stat(self.left_canvas, result["left_count"])

        # بعد المسح الناجح أو الفاشل نترك الكود كما هو/أو نفرغه؟ 
        # لتجربة أسرع في المسح التالي نفرغه عند النجاح فقط.
        if result["allowed"]:
            self.code.set("")


if __name__ == "__main__":
    from database import init_db, seed_demo

    root = tk.Tk()
    root.title("TixGate")
    root.geometry("360x620")
    root.configure(bg="white")
    init_db()
    seed_demo()

    class _Controller:
        current_event_id = 1

    page = DoorScanner(root, _Controller())
    page.pack(fill="both", expand=True)
    page.refresh()
    root.mainloop()
