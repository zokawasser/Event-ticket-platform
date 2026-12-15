import tkinter as tk
from tkinter import messagebox

from database import get_ticket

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
TABLE_LINE = "#b8c0cc"
TABLE_HEAD = "#e8ebf1"
DL_BG, DL_BORDER = "#e1e5ec", "#cdd3dd"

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


class YourTicket(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="white")
        self.controller = controller
        self.current_ticket = None

        # top navy strip
        tk.Frame(self, bg=NAVY, height=8).pack(fill="x")

        # card
        card = tk.Frame(self, bg="white", highlightbackground="#cfd6e0", highlightthickness=1)
        card.place(x=4, y=44, width=352, height=494)
        self.card = card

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
        tk.Label(card, text="Your ticket", bg="white", fg=DARK, font=("Segoe UI", 14, "bold")).place(
            x=PAD, y=50
        )
        tk.Frame(card, bg=LINE_GREEN, height=2).place(x=PAD, y=91, width=CW)

        # code + status pill
        self.code_label = tk.Label(
            card, text="TIX-XXXXXX", bg="white", fg=DARK, font=("Segoe UI", 10, "bold")
        )
        self.code_label.place(x=PAD, y=101)

        self.status_canvas = tk.Canvas(card, width=156, height=26, bg="white", highlightthickness=0)
        self.status_canvas.place(x=PAD + CW - 156, y=100)
        self._draw_status("Valid")

        # table area (scrollable علشان لو عدد المقاعد كبير)
        table_wrap = tk.Frame(card, bg="white")
        table_wrap.place(x=PAD, y=138, width=CW, height=96)

        self.table_canvas = tk.Canvas(table_wrap, width=CW - 14, height=96, bg="white", highlightthickness=0)
        table_scroll = tk.Scrollbar(table_wrap, orient="vertical", command=self.table_canvas.yview)
        self.table_canvas.configure(yscrollcommand=table_scroll.set)
        self.table_canvas.pack(side="left", fill="both", expand=True)
        table_scroll.pack(side="right", fill="y")

        def _on_table_wheel(event):
            bbox = self.table_canvas.bbox("all")
            if bbox and bbox[3] > self.table_canvas.winfo_height():
                delta = event.delta
                if delta:
                    self.table_canvas.yview_scroll(int(-1 * (delta / 120)), "units")

        self._bind_table_wheel = lambda _e: self.table_canvas.bind_all("<MouseWheel>", _on_table_wheel)
        self._unbind_table_wheel = lambda _e: self.table_canvas.unbind_all("<MouseWheel>")
        self.table_canvas.bind("<Enter>", self._bind_table_wheel)
        self.table_canvas.bind("<Leave>", self._unbind_table_wheel)

        # stat boxes
        bw = 156
        self.paid_canvas = self._stat(card, PAD, 248, bw, "$0", "Paid")
        self.qty_canvas = self._stat(card, PAD + CW - bw, 248, bw, "0", "Qty")

        # copy + download buttons
        half_w = (CW - 10) // 2

        copy_btn = tk.Canvas(card, width=half_w, height=30, bg="white", highlightthickness=0, cursor="hand2")
        copy_btn.place(x=PAD, y=316)
        rounded(copy_btn, 0, 0, half_w, 30, 8, fill=GREEN_BTN, outline=GREEN_BTN)
        copy_btn.create_text(half_w // 2, 15, text="Copy code", fill=DARK, font=("Segoe UI", 9, "bold"))
        copy_btn.bind("<Button-1>", lambda e: self.copy_code())

        dl_btn = tk.Canvas(card, width=half_w, height=30, bg="white", highlightthickness=0, cursor="hand2")
        dl_btn.place(x=PAD + half_w + 10, y=316)
        rounded(dl_btn, 0, 0, half_w, 30, 8, fill=DL_BG, outline=DL_BORDER)
        dl_btn.create_text(half_w // 2, 15, text="Download", fill=DARK, font=("Segoe UI", 9, "bold"))
        dl_btn.bind("<Button-1>", lambda e: self.download_ticket())

        # (caption removed)

    def _draw_status(self, status):
        self.status_canvas.delete("all")
        if status == "Valid":
            bg, fg = "#dcf5e3", "#1e7a3c"
        elif status == "Used":
            bg, fg = "#fff3cd", "#8a6d1d"
        else:
            bg, fg = "#fde2e2", "#b42318"
        rounded(self.status_canvas, 0, 0, 156, 26, 13, fill=bg, outline="")
        self.status_canvas.create_text(78, 13, text=status, fill=fg, font=("Segoe UI", 8, "bold"))

    def _stat(self, parent, x, y, w, value, label):
        h = 55
        c = tk.Canvas(parent, width=w, height=h, bg="white", highlightthickness=0)
        c.place(x=x, y=y)
        rounded(c, 0, 0, w, h, 8, fill=BOX_BG, outline=BOX_BORDER)
        c.create_text(w // 2, 20, text=value, fill=DARK, font=("Segoe UI", 15, "bold"), tags=("value",))
        c.create_text(w // 2, 43, text=label, fill=GRAY, font=("Segoe UI", 8), tags=("label",))
        return c

    def _update_stat(self, canvas, value):
        canvas.delete("value")
        w = int(canvas["width"])
        canvas.create_text(w // 2, 20, text=value, fill=DARK, font=("Segoe UI", 15, "bold"), tags=("value",))

    def _draw_table(self, event_title, seats):
        self.table_canvas.delete("all")
        rows = [("Event", "Seat")] + [(event_title, seat) for seat in seats]
        rh = 21
        total_h = rh * len(rows) + 1
        draw_w = max(CW - 14, 1)
        self.table_canvas.config(scrollregion=(0, 0, draw_w, total_h))

        # background/borders
        self.table_canvas.create_rectangle(0, 0, draw_w - 1, rh, fill=TABLE_HEAD, outline=TABLE_LINE)
        self.table_canvas.create_rectangle(0, rh, draw_w - 1, total_h - 1, fill="white", outline=TABLE_LINE)

        # horizontal lines
        for i in range(2, len(rows)):
            y = i * rh
            self.table_canvas.create_line(0, y, draw_w - 1, y, fill=TABLE_LINE)

        # vertical line
        mid = draw_w // 2
        self.table_canvas.create_line(mid, 0, mid, total_h - 1, fill=TABLE_LINE)

        # text
        for i, (a, b) in enumerate(rows):
            f = ("Segoe UI", 8, "bold") if i == 0 else ("Segoe UI", 8)
            self.table_canvas.create_text(5, i * rh + rh // 2 + 1, text=a, anchor="w", fill=DARK, font=f)
            self.table_canvas.create_text(mid + 5, i * rh + rh // 2 + 1, text=b, anchor="w", fill=DARK, font=f)

    def refresh(self):
        code = getattr(self.controller, "current_ticket_code", "")
        if not code:
            self.current_ticket = None
            self.code_label.config(text="No ticket selected")
            self._draw_status("Invalid")
            self._draw_table("-", ["-"])
            self._update_stat(self.paid_canvas, "$0")
            self._update_stat(self.qty_canvas, "0")
            return

        ticket = get_ticket(code)
        self.current_ticket = ticket
        if ticket is None:
            self.code_label.config(text=code)
            self._draw_status("Invalid")
            self._draw_table("Not found", ["-"])
            self._update_stat(self.paid_canvas, "$0")
            self._update_stat(self.qty_canvas, "0")
            return

        self.code_label.config(text=ticket["code"])
        self._draw_status(ticket["status"])

        seats = ticket.get("seats") or ["-"]
        event_title = ticket.get("event_title", "Event")
        self._draw_table(event_title, seats)

        total_paid = ticket.get("total_paid", 0)
        paid_text = f"${int(total_paid)}" if float(total_paid).is_integer() else f"${total_paid:.2f}"
        self._update_stat(self.paid_canvas, paid_text)
        self._update_stat(self.qty_canvas, str(ticket.get("qty", 0)))

    def copy_code(self):
        code = ""
        if self.current_ticket:
            code = self.current_ticket.get("code", "")
        else:
            code = getattr(self.controller, "current_ticket_code", "")

        code = str(code).strip()
        if not code:
            messagebox.showinfo("Copy code", "No ticket code to copy.")
            return

        # لا نملأ scanner تلقائياً إلا بعد الضغط على Copy code
        if hasattr(self.controller, "copied_ticket_code"):
            self.controller.copied_ticket_code = code
        if hasattr(self.controller, "current_ticket_code"):
            self.controller.current_ticket_code = code

        # نسخ إلى Clipboard داخل Tk
        try:
            self.clipboard_clear()
            self.clipboard_append(code)
            self.update()  # يساعد على بقاء النسخ في الـ clipboard
        except Exception:
            pass

        # نسخ على مستوى ويندوز أيضًا بشكل غير معطل (حتى لا تتأخر الرسالة)
        try:
            import subprocess
            p = subprocess.Popen(
                ["clip"],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            try:
                if p.stdin:
                    p.stdin.write(code)
                    p.stdin.close()
            except Exception:
                pass
        except Exception:
            pass

        # إظهار الرسالة فورًا
        messagebox.showinfo("Copied", f"Ticket code copied:\n{code}")

    def download_ticket(self):
        if not self.current_ticket:
            messagebox.showinfo("Download", "No ticket to download.")
            return
        # Demo: في مشروع بسيط نعرض رسالة بدل إنشاء PDF
        t = self.current_ticket
        messagebox.showinfo(
            "Download (demo)",
            f"Ticket: {t['code']}\nEvent: {t['event_title']}\nSeats: {t['seats_text']}\nStatus: {t['status']}",
        )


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
        current_ticket_code = "TIX-7F3K-92"

    page = YourTicket(root, _Controller())
    page.pack(fill="both", expand=True)
    page.refresh()
    root.mainloop()
