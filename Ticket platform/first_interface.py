import tkinter as tk
from tkinter import messagebox

from database import get_event_data, book_tickets, create_event, reset_event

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
SEAT_OK_BG, SEAT_OK_BORDER, SEAT_OK_TXT = "#dcf5e3", "#b9e6c6", "#2a6b43"
SEAT_OFF_BG, SEAT_OFF_BORDER, SEAT_OFF_TXT = "#e6e9ef", "#d5dae2", "#a8b0bc"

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


class EventPage(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg="white")
        self.controller = controller

        self.selected_seats = []
        self.tickets = tk.StringVar(value="2")
        self.seat_states = {}
        self.seat_canvas = {}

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
        tk.Label(card, text="Event page", bg="white", fg=DARK, font=("Segoe UI", 14, "bold")).place(
            x=PAD, y=50
        )
        tk.Frame(card, bg=LINE_GREEN, height=2).place(x=PAD, y=91, width=CW)

        # event name + badge pill
        self.event_name_label = tk.Label(
            card, text="Cairo Tech Night", bg="white", fg=DARK, font=("Segoe UI", 10, "bold")
        )
        self.event_name_label.place(x=PAD, y=101)

        self.badge_canvas = tk.Canvas(card, width=156, height=26, bg="white", highlightthickness=0)
        self.badge_canvas.place(x=PAD + CW - 156, y=100)
        self._draw_badge("Early bird")

        # stat boxes
        bw = 156
        self.left_stat_canvas = self._stat(card, PAD, 138, bw, "82/200", "Left")
        self.price_stat_canvas = self._stat(card, PAD + CW - bw, 138, bw, "$12", "From")

        # منطقة المقاعد (Scrollable) - تدعم 8 مقاعد أو 100 مقعد بدون تكسير الواجهة
        seats_wrap = tk.Frame(card, bg="white")
        seats_wrap.place(x=PAD, y=203, width=CW, height=150)

        self.seats_canvas = tk.Canvas(seats_wrap, bg="white", highlightthickness=0, width=CW - 14, height=150)
        seats_scroll = tk.Scrollbar(seats_wrap, orient="vertical", command=self.seats_canvas.yview)
        self.seats_canvas.configure(yscrollcommand=seats_scroll.set)

        self.seats_canvas.pack(side="left", fill="both", expand=True)
        seats_scroll.pack(side="right", fill="y")

        self.seats_area = tk.Frame(self.seats_canvas, bg="white")
        self.seats_window = self.seats_canvas.create_window((0, 0), window=self.seats_area, anchor="nw")

        def _on_seats_configure(_event=None):
            self.seats_canvas.configure(scrollregion=self.seats_canvas.bbox("all"))
            self.seats_canvas.itemconfigure(self.seats_window, width=self.seats_canvas.winfo_width())

        self.seats_area.bind("<Configure>", _on_seats_configure)
        self.seats_canvas.bind("<Configure>", _on_seats_configure)

        # تمرير الماوس (wheel) داخل منطقة المقاعد
        def _on_mousewheel(event):
            bbox = self.seats_canvas.bbox("all")
            if bbox and bbox[3] > self.seats_canvas.winfo_height():
                delta = event.delta
                if delta == 0:
                    return
                self.seats_canvas.yview_scroll(int(-1 * (delta / 120)), "units")

        self._bind_seat_wheel = lambda _e: self.seats_canvas.bind_all("<MouseWheel>", _on_mousewheel)
        self._unbind_seat_wheel = lambda _e: self.seats_canvas.unbind_all("<MouseWheel>")
        self.seats_canvas.bind("<Enter>", self._bind_seat_wheel)
        self.seats_canvas.bind("<Leave>", self._unbind_seat_wheel)

        # عناصر التحكم أسفل منطقة المقاعد (تظل ظاهرة دائمًا)
        controls = tk.Frame(card, bg="white")
        controls.place(x=PAD, y=362, width=CW, height=126)

        tk.Label(controls, text="Tickets", bg="white", fg=GRAY, font=("Segoe UI", 8)).place(x=0, y=0)
        dd = tk.Canvas(controls, width=CW, height=25, bg="white", highlightthickness=0, cursor="hand2")
        dd.place(x=0, y=18)
        dd.create_rectangle(0, 0, CW - 1, 24, fill="white", outline="#cfd6e0")
        self.dd_text = dd.create_text(8, 13, text="2", anchor="w", fill=DARK, font=("Segoe UI", 9))
        dd.create_text(CW - 10, 13, text="v", fill=GRAY, font=("Segoe UI", 8, "bold"))
        menu = tk.Menu(self, tearoff=0)
        for n in range(1, 11):
            menu.add_command(label=str(n), command=lambda n=n: self.set_tickets(dd, n))
        dd.bind("<Button-1>", lambda e: menu.tk_popup(e.x_root, e.y_root))

        btn = tk.Canvas(controls, width=CW, height=30, bg="white", highlightthickness=0, cursor="hand2")
        btn.place(x=0, y=54)
        rounded(btn, 0, 0, CW, 30, 8, fill=GREEN_BTN, outline="")
        btn.create_text(CW // 2, 15, text="Buy tickets", fill=DARK, font=("Segoe UI", 10, "bold"))
        btn.bind("<Button-1>", lambda e: self.buy_tickets())

        action_w = (CW - 8) // 2
        reset_btn = tk.Canvas(controls, width=action_w, height=28, bg="white", highlightthickness=0, cursor="hand2")
        reset_btn.place(x=0, y=92)
        rounded(reset_btn, 0, 0, action_w, 28, 8, fill="#fff3cd", outline="#e7d48a")
        reset_btn.create_text(action_w // 2, 14, text="Reset event", fill=DARK, font=("Segoe UI", 9, "bold"))
        reset_btn.bind("<Button-1>", lambda e: self.reset_current_event())

        new_btn = tk.Canvas(controls, width=action_w, height=28, bg="white", highlightthickness=0, cursor="hand2")
        new_btn.place(x=action_w + 8, y=92)
        rounded(new_btn, 0, 0, action_w, 28, 8, fill="#eef2f7", outline="#d5dbe5")
        new_btn.create_text(action_w // 2, 14, text="Create event", fill=DARK, font=("Segoe UI", 9, "bold"))
        new_btn.bind("<Button-1>", lambda e: self.open_new_event_dialog())

        # (caption removed)

    def _draw_badge(self, text):
        self.badge_canvas.delete("all")
        rounded(self.badge_canvas, 0, 0, 156, 26, 13, fill=PILL_BG, outline="")
        self.badge_canvas.create_text(78, 13, text=text, fill=PILL_TXT, font=("Segoe UI", 8, "bold"))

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

    def refresh(self):
        """تحميل بيانات الفعالية من قاعدة البيانات."""
        event = get_event_data(self.controller.current_event_id)
        if not event:
            messagebox.showerror("Error", "Event not found.")
            return

        self.event_name_label.config(text=event["title"])
        self._draw_badge(event.get("badge") or "Early bird")
        self._update_stat(self.left_stat_canvas, f"{event['seats_left']}/{event['total_seats']}")
        self._update_stat(self.price_stat_canvas, f"${int(event['price']) if event['price'] % 1 == 0 else event['price']}")

        # تحديث المقاعد
        self.seat_states = {s["seat_code"]: ("off" if s["is_booked"] else "ok") for s in event["seats"]}
        # إزالة أي مقاعد مختارة لم تعد متاحة
        self.selected_seats = [s for s in self.selected_seats if self.seat_states.get(s) == "ok"]
        self._render_seats()

    def _render_seats(self):
        for widget in self.seats_area.winfo_children():
            widget.destroy()
        self.seat_canvas = {}

        seat_names = list(self.seat_states.keys())
        sw, sh, gap = 76, 24, 6
        for i, name in enumerate(seat_names):
            row, col = divmod(i, 4)
            c = tk.Canvas(self.seats_area, width=sw, height=sh, bg="white", highlightthickness=0)
            c.grid(row=row, column=col, padx=(0, gap if col < 3 else 0), pady=(0, 4))
            c.bind("<Button-1>", lambda e, n=name: self.pick_seat(n))
            self.seat_canvas[name] = c
        self.draw_seats()

    def draw_seats(self):
        for name, c in self.seat_canvas.items():
            c.delete("all")
            state = self.seat_states.get(name, "ok")
            if state == "off":
                fill, border, txt = SEAT_OFF_BG, SEAT_OFF_BORDER, SEAT_OFF_TXT
            elif name in self.selected_seats:
                fill, border, txt = GREEN_BTN, GREEN_BTN, DARK
            else:
                fill, border, txt = SEAT_OK_BG, SEAT_OK_BORDER, SEAT_OK_TXT

            rounded(c, 1, 1, 75, 23, 6, fill=fill, outline=border)
            c.create_text(
                38,
                12,
                text=name,
                fill=txt,
                font=("Segoe UI", 8, "bold" if name in self.selected_seats else "normal"),
            )
            c.configure(cursor="hand2" if state == "ok" else "arrow")

    def pick_seat(self, name):
        if self.seat_states.get(name) != "ok":
            return

        if name in self.selected_seats:
            self.selected_seats.remove(name)
        else:
            max_seats = int(self.tickets.get())
            if len(self.selected_seats) >= max_seats:
                # استبدال أقدم اختيار لتبسيط التجربة
                self.selected_seats.pop(0)
            self.selected_seats.append(name)
        self.draw_seats()

    def set_tickets(self, dd, n):
        self.tickets.set(str(n))
        dd.itemconfigure(self.dd_text, text=str(n))
        # إذا قلل العدد، نحافظ على آخر المقاعد المختارة
        if len(self.selected_seats) > n:
            self.selected_seats = self.selected_seats[-n:]
            self.draw_seats()

    def buy_tickets(self):
        qty = int(self.tickets.get())
        if len(self.selected_seats) != qty:
            messagebox.showwarning(
                "Select seats",
                f"Please select exactly {qty} seat(s). Currently selected: {len(self.selected_seats)}.",
            )
            return

        try:
            result = book_tickets(self.controller.current_event_id, list(self.selected_seats))
        except Exception as e:
            messagebox.showerror("Booking failed", str(e))
            self.refresh()
            return

        messagebox.showinfo("Ticket created", f"Ticket created: {result['code']}\nSeats: {result['seats_text']}")
        self.selected_seats = []
        self.refresh()
        self.controller.open_ticket(result["code"])

    def open_new_event_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("Create new event")
        dialog.geometry("320x260")
        dialog.resizable(False, False)
        dialog.configure(bg="white")
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        tk.Label(dialog, text="New Event", bg="white", fg=DARK, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=16, pady=(14, 8))

        form = tk.Frame(dialog, bg="white")
        form.pack(fill="x", padx=16)

        tk.Label(form, text="Event name", bg="white", fg=GRAY, font=("Segoe UI", 9)).grid(row=0, column=0, sticky="w")
        name_var = tk.StringVar(value="New Event")
        tk.Entry(form, textvariable=name_var, relief="solid", bd=1).grid(row=1, column=0, sticky="ew", pady=(2, 10))

        tk.Label(form, text="Price ($)", bg="white", fg=GRAY, font=("Segoe UI", 9)).grid(row=2, column=0, sticky="w")
        price_var = tk.StringVar(value="12")
        tk.Entry(form, textvariable=price_var, relief="solid", bd=1).grid(row=3, column=0, sticky="ew", pady=(2, 10))

        tk.Label(form, text="Number of seats", bg="white", fg=GRAY, font=("Segoe UI", 9)).grid(row=4, column=0, sticky="w")
        seats_var = tk.StringVar(value="8")
        tk.Entry(form, textvariable=seats_var, relief="solid", bd=1).grid(row=5, column=0, sticky="ew", pady=(2, 10))

        form.grid_columnconfigure(0, weight=1)

        btns = tk.Frame(dialog, bg="white")
        btns.pack(fill="x", padx=16, pady=(6, 14))

        def submit():
            try:
                event = create_event(
                    title=name_var.get(),
                    price=price_var.get(),
                    total_seats=seats_var.get(),
                    badge="New event",
                )
            except Exception as e:
                messagebox.showerror("Create event failed", str(e), parent=dialog)
                return

            # ننتقل للفعالية الجديدة
            self.controller.current_event_id = event["id"]
            self.controller.current_ticket_code = ""
            self.controller.copied_ticket_code = ""
            self.selected_seats = []
            self.refresh()
            messagebox.showinfo("Event created", f"Event created: {event['title']}", parent=dialog)
            dialog.destroy()

        tk.Button(btns, text="Cancel", command=dialog.destroy, relief="flat", bg="#eef2f7").pack(side="right")
        tk.Button(btns, text="Create", command=submit, relief="flat", bg=GREEN_BTN, fg=DARK, font=("Segoe UI", 9, "bold")).pack(
            side="right", padx=(0, 8)
        )

    def reset_current_event(self):
        try:
            result = reset_event(self.controller.current_event_id)
        except Exception as e:
            messagebox.showerror("Reset failed", str(e))
            return

        self.selected_seats = []
        self.controller.current_ticket_code = ""
        self.controller.copied_ticket_code = ""
        self.refresh()
        messagebox.showinfo(
            "Event reset",
            f"Event reset done.\nAvailable seats: {result['available_seats']}/{result['total_seats']}",
        )


if __name__ == "__main__":
    # تشغيل مستقل للتجربة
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

        def open_ticket(self, code):
            print("Open ticket:", code)
            

    page = EventPage(root, _Controller())
    page.pack(fill="both", expand=True)
    page.refresh()
    root.mainloop()
