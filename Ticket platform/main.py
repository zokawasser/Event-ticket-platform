import tkinter as tk

from database import init_db, seed_demo
from first_interface import EventPage
from Second_interface import YourTicket
from third_interface import DoorScanner


class TixGateApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TixGate")
        self.geometry("360x620")
        self.resizable(False, False)
        self.configure(bg="white")

        # تجهيز قاعدة البيانات والبيانات التجريبية
        init_db()
        seed_demo()

        # حالة مشتركة بين الشاشات
        self.current_event_id = 1
        self.current_ticket_code = "TIX-7F3K-92"  # تذكرة تجريبية للعرض
        self.copied_ticket_code = ""  # لا يتم تعبئته إلا عند الضغط على Copy code

        # مكان الشاشات
        container = tk.Frame(self, bg="white")
        container.pack(fill="both", expand=True)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        self.frames = {}
        for screen_class in (EventPage, YourTicket, DoorScanner):
            frame = screen_class(container, self)
            self.frames[screen_class.__name__] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        # شريط تنقل بسيط بين الواجهات
        nav = tk.Frame(self, bg="#f7f8fb", highlightbackground="#d9e1ec", highlightthickness=1)
        nav.pack(fill="x", side="bottom")

        nav_style = {
            "bg": "#f7f8fb",
            "fg": "#1c2430",
            "activebackground": "#eaf2ff",
            "activeforeground": "#1c2430",
            "relief": "flat",
            "bd": 0,
            "font": ("Segoe UI", 9, "bold"),
            "padx": 8,
            "pady": 8,
            "cursor": "hand2",
        }

        tk.Button(nav, text="Event", command=lambda: self.show_frame("EventPage"), **nav_style).pack(
            side="left", expand=True, fill="x"
        )
        tk.Button(nav, text="Ticket", command=lambda: self.show_frame("YourTicket"), **nav_style).pack(
            side="left", expand=True, fill="x"
        )
        tk.Button(nav, text="Scanner", command=lambda: self.show_frame("DoorScanner"), **nav_style).pack(
            side="left", expand=True, fill="x"
        )

        self.show_frame("EventPage")

    def show_frame(self, name):
        """عرض شاشة معينة وتحديث بياناتها."""
        frame = self.frames[name]
        if hasattr(frame, "refresh"):
            frame.refresh()
        frame.tkraise()

    def open_ticket(self, ticket_code):
        """حفظ كود التذكرة ثم فتح شاشة التذكرة."""
        self.current_ticket_code = ticket_code
        self.show_frame("YourTicket")
        


if __name__ == "__main__":
    app = TixGateApp()
    app.mainloop()  