import sqlite3
import secrets
from pathlib import Path

# قاعدة البيانات تكون بجانب ملف الكود نفسه
DB_PATH = Path(__file__).with_name("tixgate.db")


def connect():
    """فتح اتصال بقاعدة البيانات."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # يسمح بالوصول للأعمدة بالاسم: row["title"]
    conn.execute("PRAGMA foreign_keys = ON;")  # تفعيل قيود المفاتيح الأجنبية في SQLite
    return conn


def _table_columns(cur, table_name):
    cur.execute(f"PRAGMA table_info({table_name})")
    return [row[1] for row in cur.fetchall()]


def _table_exists(cur, table_name):
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name = ?",
        (table_name,),
    )
    return cur.fetchone() is not None


def init_db():
    """إنشاء الجداول إذا لم تكن موجودة + توافق مع قواعد البيانات القديمة."""
    conn = connect()
    cur = conn.cursor()

    # جدول الفعاليات
    cur.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        badge TEXT DEFAULT 'Early bird',
        price REAL NOT NULL CHECK (price >= 0),
        total_seats INTEGER NOT NULL CHECK (total_seats > 0)
    )
    """)

    # جدول المقاعد (لخريطة المقاعد في واجهة Event page)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS seats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id INTEGER NOT NULL,
        seat_code TEXT NOT NULL,              -- مثال: A1, B2
        is_booked INTEGER NOT NULL DEFAULT 0 CHECK (is_booked IN (0, 1)),
        FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE,
        UNIQUE (event_id, seat_code)
    )
    """)

    # جدول التذاكر (متوافق مع الإصدارات القديمة)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id INTEGER NOT NULL,
        code TEXT NOT NULL UNIQUE,
        qty INTEGER NOT NULL CHECK (qty > 0),
        total_paid REAL NOT NULL CHECK (total_paid >= 0),
        status TEXT NOT NULL DEFAULT 'Valid' CHECK (status IN ('Valid', 'Used', 'Cancelled')),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
    )
    """)

    # جدول ربط التذكرة بالمقاعد (مهم للـ schema القديم الموجود عندك)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS ticket_seats (
        ticket_id INTEGER NOT NULL,
        seat_id INTEGER NOT NULL,
        PRIMARY KEY (ticket_id, seat_id),
        FOREIGN KEY (ticket_id) REFERENCES tickets(id) ON DELETE CASCADE,
        FOREIGN KEY (seat_id) REFERENCES seats(id) ON DELETE CASCADE
    )
    """)

    # جدول إحصائيات الباب
    cur.execute("""
    CREATE TABLE IF NOT EXISTS door_stats (
        event_id INTEGER PRIMARY KEY,
        entered_count INTEGER NOT NULL DEFAULT 0 CHECK (entered_count >= 0),
        FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
    )
    """)

    # ---- Migration بسيط للتوافق مع ملفات/نسخ قديمة ----
    ticket_cols = _table_columns(cur, "tickets")

    # لو قاعدة قديمة ناقصها أعمدة نصية للمقاعد، نضيفها بشكل آمن (للتوافق)
    if "seats_text" not in ticket_cols:
        try:
            cur.execute("ALTER TABLE tickets ADD COLUMN seats_text TEXT")
            ticket_cols.append("seats_text")
        except Exception:
            pass

    if "seats" not in ticket_cols:
        # بعض النسخ القديمة كانت تستخدم seats بدل seats_text
        # لا نضيفه إلا عند الحاجة؛ نترك التعامل معه في الكود.
        pass

    # نضمن وجود created_at لو قاعدة قديمة جدًا
    if "created_at" not in ticket_cols:
        try:
            cur.execute("ALTER TABLE tickets ADD COLUMN created_at TEXT")
        except Exception:
            pass

    conn.commit()
    conn.close()

    # إصلاح بيانات الديمو القديمة (لو موجودة) لتكون منطقية مع الواجهة
    repair_demo_data()


def seed_demo():
    """إضافة بيانات تجريبية مرة واحدة فقط (مطابقة لبيانات الواجهات)."""
    conn = connect()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM events")
    if cur.fetchone()[0] > 0:
        # تأكد من وجود door_stats للحدث الموجود
        cur.execute("SELECT id FROM events ORDER BY id LIMIT 1")
        event_id = cur.fetchone()[0]
        cur.execute("SELECT 1 FROM door_stats WHERE event_id = ?", (event_id,))
        if cur.fetchone() is None:
            cur.execute("INSERT INTO door_stats (event_id, entered_count) VALUES (?, 0)", (event_id,))
            conn.commit()
        conn.close()
        return

    # فعالية تجريبية
    cur.execute(
        """
        INSERT INTO events (title, badge, price, total_seats)
        VALUES (?, ?, ?, ?)
        """,
        ("Cairo Tech Night", "Early bird", 12.0, 200),
    )
    event_id = cur.lastrowid

    # 200 مقعد: نترك 5 مقاعد فقط متاحة للحجز (متوافق مع واجهة العرض)
    all_codes = generate_seat_codes(200)
    available_codes = {"A1", "A2", "A3", "A4", "B1"}  # 5 أماكن متاحة
    seats_data = [
        (event_id, code, 0 if code in available_codes else 1)
        for code in all_codes
    ]
    cur.executemany(
        "INSERT INTO seats (event_id, seat_code, is_booked) VALUES (?, ?, ?)",
        seats_data,
    )

    # تذكرة تجريبية
    ticket_code = "TIX-7F3K-92"
    seats_text = "B2, B3"
    ticket_cols = _table_columns(cur, "tickets")

    if "seats_text" in ticket_cols:
        cur.execute(
            """
            INSERT INTO tickets (event_id, code, seats_text, qty, total_paid, status)
            VALUES (?, ?, ?, ?, ?, 'Valid')
            """,
            (event_id, ticket_code, seats_text, 2, 24.0),
        )
    elif "seats" in ticket_cols:
        cur.execute(
            """
            INSERT INTO tickets (event_id, code, seats, qty, total_paid, status)
            VALUES (?, ?, ?, ?, ?, 'Valid')
            """,
            (event_id, ticket_code, seats_text, 2, 24.0),
        )
    else:
        cur.execute(
            """
            INSERT INTO tickets (event_id, code, qty, total_paid, status)
            VALUES (?, ?, ?, ?, 'Valid')
            """,
            (event_id, ticket_code, 2, 24.0),
        )
    ticket_id = cur.lastrowid

    # ربط التذكرة بالمقاعد (لو جدول ticket_seats موجود)
    if _table_exists(cur, "ticket_seats"):
        cur.execute(
            "SELECT id FROM seats WHERE event_id = ? AND seat_code IN ('B2', 'B3') ORDER BY seat_code",
            (event_id,),
        )
        seat_ids = [row["id"] for row in cur.fetchall()]
        cur.executemany(
            "INSERT OR IGNORE INTO ticket_seats (ticket_id, seat_id) VALUES (?, ?)",
            [(ticket_id, seat_id) for seat_id in seat_ids],
        )

    # إحصائيات الباب (متوافقة مع 5 مقاعد متاحة من أصل 200)
    cur.execute(
        "INSERT OR REPLACE INTO door_stats (event_id, entered_count) VALUES (?, ?)",
        (event_id, 195),
    )

    conn.commit()
    conn.close()


def repair_demo_data():
    """إصلاح بيانات Cairo Tech Night القديمة إذا كانت غير متناسقة."""
    conn = connect()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT id, title, total_seats FROM events WHERE id = 1"
        )
        event = cur.fetchone()
        if not event:
            conn.close()
            return
        if str(event["title"]).strip().lower() != "cairo tech night":
            conn.close()
            return

        event_id = event["id"]
        total_seats = int(event["total_seats"])

        cur.execute("SELECT COUNT(*) AS c FROM seats WHERE event_id = ?", (event_id,))
        seat_rows = int(cur.fetchone()["c"])

        cur.execute("SELECT COUNT(*) AS c FROM seats WHERE event_id = ? AND is_booked = 0", (event_id,))
        free_rows = int(cur.fetchone()["c"])

        # الحالة المكسورة عند المستخدم: 8 صفوف مقاعد فقط وكلها محجوزة مع total 200
        broken_old_demo = (total_seats == 200 and seat_rows < 200 and free_rows == 0)
        if not broken_old_demo:
            conn.close()
            return

        all_codes = generate_seat_codes(total_seats)
        available_codes = {"A1", "A2", "A3", "A4", "B1"}  # 5 مقاعد متاحة للحجز

        existing = {}
        cur.execute("SELECT seat_code, is_booked FROM seats WHERE event_id = ?", (event_id,))
        for r in cur.fetchall():
            existing[r["seat_code"]] = int(r["is_booked"])

        # أضف المقاعد الناقصة
        to_insert = []
        for code in all_codes:
            if code not in existing:
                # خلي 5 أماكن فقط متاحة، والباقي محجوز (لتتماشى مع 5/200)
                to_insert.append((event_id, code, 0 if code in available_codes else 1))

        if to_insert:
            cur.executemany(
                "INSERT OR IGNORE INTO seats (event_id, seat_code, is_booked) VALUES (?, ?, ?)",
                to_insert,
            )

        # اضبط المقاعد الخمسة المطلوبة لتكون متاحة فعلاً
        cur.executemany(
            "UPDATE seats SET is_booked = 0 WHERE event_id = ? AND seat_code = ?",
            [(event_id, code) for code in available_codes],
        )

        # تأكد من وجود door_stats واجعلها منطقية
        cur.execute("SELECT 1 FROM door_stats WHERE event_id = ?", (event_id,))
        if cur.fetchone() is None:
            cur.execute("INSERT INTO door_stats (event_id, entered_count) VALUES (?, 0)", (event_id,))
        else:
            cur.execute("UPDATE door_stats SET entered_count = 0 WHERE event_id = ?", (event_id,))

        conn.commit()
    finally:
        conn.close()


def generate_ticket_code():
    """توليد كود تذكرة جديد."""
    return "TIX-" + secrets.token_hex(3).upper()[:6]


def generate_seat_codes(count):
    """توليد أكواد مقاعد مثل A1..A4, B1..B4 ..."""
    codes = []
    row_index = 0
    while len(codes) < count:
        if row_index < 26:
            row_letter = chr(ord("A") + row_index)
        else:
            row_letter = f"R{row_index + 1}"
        for col in range(1, 5):  # 4 مقاعد في كل صف مثل الواجهة
            codes.append(f"{row_letter}{col}")
            if len(codes) == count:
                return codes
        row_index += 1
    return codes


def create_event(title, price, total_seats, badge="New event"):
    """إنشاء فعالية جديدة مع مقاعد فارغة وإحصائيات باب تبدأ من صفر."""
    title = str(title).strip()
    badge = str(badge).strip() or "New event"

    if not title:
        raise ValueError("اسم الفعالية مطلوب.")

    try:
        price_value = float(price)
    except (TypeError, ValueError):
        raise ValueError("السعر غير صالح.")
    if price_value < 0:
        raise ValueError("السعر لا يمكن أن يكون أقل من صفر.")

    try:
        total_seats_value = int(total_seats)
    except (TypeError, ValueError):
        raise ValueError("عدد المقاعد غير صالح.")
    if total_seats_value <= 0:
        raise ValueError("عدد المقاعد يجب أن يكون أكبر من صفر.")

    seat_codes = generate_seat_codes(total_seats_value)

    conn = connect()
    cur = conn.cursor()
    try:
        cur.execute("BEGIN IMMEDIATE")

        cur.execute(
            """
            INSERT INTO events (title, badge, price, total_seats)
            VALUES (?, ?, ?, ?)
            """,
            (title, badge, price_value, total_seats_value),
        )
        event_id = cur.lastrowid

        cur.executemany(
            """
            INSERT INTO seats (event_id, seat_code, is_booked)
            VALUES (?, ?, 0)
            """,
            [(event_id, code) for code in seat_codes],
        )

        cur.execute(
            "INSERT INTO door_stats (event_id, entered_count) VALUES (?, 0)",
            (event_id,),
        )

        conn.commit()
        return {
            "id": event_id,
            "title": title,
            "badge": badge,
            "price": price_value,
            "total_seats": total_seats_value,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def reset_event(event_id=1):
    """إعادة ضبط الحدث للحالة الافتراضية.
    - Cairo Tech Night demo: يرجع 5 مقاعد متاحة (مثل المثال)
    - أي حدث آخر: يرجع لكل المقاعد متاحة (حسب العدد الذي حدده المستخدم)
    """
    conn = connect()
    cur = conn.cursor()
    try:
        cur.execute("BEGIN IMMEDIATE")

        cur.execute("SELECT id, title, total_seats FROM events WHERE id = ?", (event_id,))
        event = cur.fetchone()
        if event is None:
            raise ValueError("الحدث غير موجود.")

        total_seats = int(event["total_seats"])
        title = str(event["title"]).strip().lower()

        # تحديد الحالة الافتراضية
        if event_id == 1 and title == "cairo tech night":
            default_available = 5
            available_codes = {"A1", "A2", "A3", "A4", "B1"}
        else:
            default_available = total_seats
            available_codes = set(generate_seat_codes(total_seats))

        # تأكد من وجود كل مقاعد الحدث
        existing_codes = set()
        cur.execute("SELECT seat_code FROM seats WHERE event_id = ?", (event_id,))
        for r in cur.fetchall():
            existing_codes.add(r["seat_code"])

        all_codes = generate_seat_codes(total_seats)
        missing = [(event_id, code, 0 if code in available_codes else 1) for code in all_codes if code not in existing_codes]
        if missing:
            cur.executemany(
                "INSERT OR IGNORE INTO seats (event_id, seat_code, is_booked) VALUES (?, ?, ?)",
                missing,
            )

        # إعادة ضبط حالة المقاعد
        for code in all_codes:
            is_booked = 0 if code in available_codes else 1
            cur.execute(
                "UPDATE seats SET is_booked = ? WHERE event_id = ? AND seat_code = ?",
                (is_booked, event_id, code),
            )

        # حذف تذاكر الحدث لإعادة التجربة بشكل نظيف
        cur.execute("SELECT id FROM tickets WHERE event_id = ?", (event_id,))
        ticket_ids = [r["id"] for r in cur.fetchall()]
        if ticket_ids:
            placeholders = ",".join("?" for _ in ticket_ids)
            if _table_exists(cur, "ticket_seats"):
                cur.execute(f"DELETE FROM ticket_seats WHERE ticket_id IN ({placeholders})", ticket_ids)
            cur.execute(f"DELETE FROM tickets WHERE id IN ({placeholders})", ticket_ids)

        # إعادة ضبط إحصائيات الباب
        entered_count = max(total_seats - default_available, 0)
        cur.execute("SELECT 1 FROM door_stats WHERE event_id = ?", (event_id,))
        if cur.fetchone() is None:
            cur.execute(
                "INSERT INTO door_stats (event_id, entered_count) VALUES (?, ?)",
                (event_id, entered_count),
            )
        else:
            cur.execute(
                "UPDATE door_stats SET entered_count = ? WHERE event_id = ?",
                (entered_count, event_id),
            )

        conn.commit()
        return {
            "event_id": event_id,
            "total_seats": total_seats,
            "available_seats": default_available,
            "entered_count": entered_count,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _normalize_seat_codes(seat_codes):
    cleaned = []
    seen = set()
    for seat in seat_codes:
        code = str(seat).strip().upper()
        if code and code not in seen:
            cleaned.append(code)
            seen.add(code)
    return cleaned


def _get_ticket_seats(cur, ticket_id, ticket_row=None):
    """إرجاع المقاعد كنص وقائمة مع دعم أكثر من شكل schema."""
    # 1) لو جدول ticket_seats موجود استخدمه
    if _table_exists(cur, "ticket_seats"):
        cur.execute(
            """
            SELECT s.seat_code
            FROM ticket_seats ts
            JOIN seats s ON s.id = ts.seat_id
            WHERE ts.ticket_id = ?
            ORDER BY s.seat_code
            """,
            (ticket_id,),
        )
        seats = [r["seat_code"] for r in cur.fetchall()]
        if seats:
            return seats, ", ".join(seats)

    # 2) دعم أعمدة نصية قديمة
    if ticket_row is not None:
        keys = ticket_row.keys()
        if "seats_text" in keys and ticket_row["seats_text"]:
            seats = [s.strip() for s in str(ticket_row["seats_text"]).split(",") if s.strip()]
            return seats, ", ".join(seats)
        if "seats" in keys and ticket_row["seats"]:
            seats = [s.strip() for s in str(ticket_row["seats"]).split(",") if s.strip()]
            return seats, ", ".join(seats)

    return [], ""


# =========================
# 1) واجهة Event page
# =========================
def get_event_data(event_id=1):
    """جلب بيانات الفعالية + المقاعد للواجهة الأولى."""
    conn = connect()
    cur = conn.cursor()

    cur.execute("SELECT * FROM events WHERE id = ?", (event_id,))
    row = cur.fetchone()
    if row is None:
        conn.close()
        return None

    event = dict(row)

    cur.execute(
        """
        SELECT seat_code, is_booked
        FROM seats
        WHERE event_id = ?
        ORDER BY seat_code
        """,
        (event_id,),
    )
    seats = [
        {"seat_code": r["seat_code"], "is_booked": bool(r["is_booked"])}
        for r in cur.fetchall()
    ]

    # إحصائيات الباب (تبقى مفيدة لشاشة Scanner)
    cur.execute("SELECT entered_count FROM door_stats WHERE event_id = ?", (event_id,))
    stats = cur.fetchone()
    entered_count = int(stats["entered_count"]) if stats else 0

    booked_count = sum(1 for s in seats if s["is_booked"])
    available_count = sum(1 for s in seats if not s["is_booked"])

    event["seats"] = seats
    event["booked_in_map"] = booked_count
    event["available_in_map"] = available_count
    event["booked_seats"] = booked_count
    event["entered_count"] = entered_count
    # عدد المقاعد المتاحة للحجز (المعروض في الواجهة)
    event["seats_left"] = available_count

    conn.close()
    return event


def book_tickets(event_id, selected_seats, ticket_code=None):
    """
    حجز مقاعد وإنشاء تذكرة.
    selected_seats: قائمة مثل ["A3", "B4"] أو ["B2", "B3"]
    """
    if not selected_seats:
        raise ValueError("يجب اختيار مقعد واحد على الأقل.")

    selected_seats = _normalize_seat_codes(selected_seats)
    if not selected_seats:
        raise ValueError("يجب اختيار مقعد واحد على الأقل.")

    conn = connect()
    cur = conn.cursor()
    try:
        cur.execute("BEGIN IMMEDIATE")

        cur.execute("SELECT id, price FROM events WHERE id = ?", (event_id,))
        event = cur.fetchone()
        if event is None:
            raise ValueError("الحدث غير موجود.")

        placeholders = ",".join("?" for _ in selected_seats)
        cur.execute(
            f"""
            SELECT id, seat_code, is_booked
            FROM seats
            WHERE event_id = ? AND seat_code IN ({placeholders})
            """,
            (event_id, *selected_seats),
        )
        rows = cur.fetchall()

        found = {row["seat_code"] for row in rows}
        missing = [s for s in selected_seats if s not in found]
        if missing:
            raise ValueError(f"هذه المقاعد غير موجودة: {', '.join(missing)}")

        already_booked = [row["seat_code"] for row in rows if row["is_booked"] == 1]
        if already_booked:
            raise ValueError(f"هذه المقاعد محجوزة بالفعل: {', '.join(already_booked)}")

        qty = len(selected_seats)
        total_paid = qty * float(event["price"])
        code = (ticket_code or generate_ticket_code()).strip().upper()
        seats_text = ", ".join(selected_seats)

        ticket_cols = _table_columns(cur, "tickets")
        if "seats_text" in ticket_cols:
            cur.execute(
                """
                INSERT INTO tickets (event_id, code, seats_text, qty, total_paid, status)
                VALUES (?, ?, ?, ?, ?, 'Valid')
                """,
                (event_id, code, seats_text, qty, total_paid),
            )
        elif "seats" in ticket_cols:
            cur.execute(
                """
                INSERT INTO tickets (event_id, code, seats, qty, total_paid, status)
                VALUES (?, ?, ?, ?, ?, 'Valid')
                """,
                (event_id, code, seats_text, qty, total_paid),
            )
        else:
            cur.execute(
                """
                INSERT INTO tickets (event_id, code, qty, total_paid, status)
                VALUES (?, ?, ?, ?, 'Valid')
                """,
                (event_id, code, qty, total_paid),
            )
        ticket_id = cur.lastrowid

        # ربط التذكرة بالمقاعد (يدعم الـ schema الحالي)
        if _table_exists(cur, "ticket_seats"):
            seat_ids = [row["id"] for row in rows]
            cur.executemany(
                "INSERT INTO ticket_seats (ticket_id, seat_id) VALUES (?, ?)",
                [(ticket_id, seat_id) for seat_id in seat_ids],
            )

        # تحديث المقاعد كمحجوزة
        cur.executemany(
            "UPDATE seats SET is_booked = 1 WHERE event_id = ? AND seat_code = ?",
            [(event_id, seat_code) for seat_code in selected_seats],
        )

        conn.commit()
        return {
            "ticket_id": ticket_id,
            "event_id": event_id,
            "code": code,
            "seats_text": seats_text,  # الشكل المطلوب للواجهة: "B2, B3"
            "seats": selected_seats,
            "qty": qty,
            "total_paid": total_paid,
            "status": "Valid",
        }

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# =========================
# 2) واجهة Your ticket
# =========================
def get_ticket(code):
    """جلب بيانات التذكرة بالكود (للواجهة الثانية)."""
    conn = connect()
    cur = conn.cursor()

    clean_code = str(code).strip().upper()
    cur.execute(
        """
        SELECT
            t.*,
            e.title AS event_title
        FROM tickets t
        JOIN events e ON e.id = t.event_id
        WHERE UPPER(t.code) = ?
        """,
        (clean_code,),
    )
    row = cur.fetchone()
    if row is None:
        conn.close()
        return None

    ticket = dict(row)
    seats, seats_text = _get_ticket_seats(cur, ticket["id"], row)
    ticket["seats"] = seats
    ticket["seats_text"] = seats_text

    conn.close()
    return ticket


# =========================
# 3) واجهة Door scanner
# =========================
def get_door_stats(event_id=1):
    """جلب إحصائيات الباب (للواجهة الثالثة)."""
    conn = connect()
    cur = conn.cursor()

    cur.execute("SELECT total_seats FROM events WHERE id = ?", (event_id,))
    event = cur.fetchone()
    if event is None:
        conn.close()
        return None

    cur.execute("SELECT entered_count FROM door_stats WHERE event_id = ?", (event_id,))
    stats = cur.fetchone()
    entered = int(stats["entered_count"]) if stats else 0
    total = int(event["total_seats"])

    conn.close()
    return {
        "event_id": event_id,
        "in_count": entered,
        "left_count": max(total - entered, 0),
        "total_seats": total,
    }


def scan_code(code, event_id=1):
    """فحص كود التذكرة وتحديث العدادات (للواجهة الثالثة)."""
    conn = connect()
    cur = conn.cursor()
    clean_code = str(code).strip().upper()

    try:
        cur.execute("BEGIN IMMEDIATE")

        cur.execute("SELECT id, total_seats FROM events WHERE id = ?", (event_id,))
        event = cur.fetchone()
        if event is None:
            conn.rollback()
            return {
                "allowed": False,
                "message": "Invalid: event not found",
                "in_count": 0,
                "left_count": 0,
            }

        total_seats = int(event["total_seats"])

        # التأكد من وجود صف إحصائيات الباب
        cur.execute("SELECT entered_count FROM door_stats WHERE event_id = ?", (event_id,))
        stats = cur.fetchone()
        if stats is None:
            cur.execute("INSERT INTO door_stats (event_id, entered_count) VALUES (?, 0)", (event_id,))
            entered = 0
        else:
            entered = int(stats["entered_count"])

        if not clean_code:
            result = {"allowed": False, "message": "Invalid: enter a code"}
        else:
            cur.execute(
                """
                SELECT id, code, qty, status
                FROM tickets
                WHERE UPPER(code) = ? AND event_id = ?
                """,
                (clean_code, event_id),
            )
            ticket = cur.fetchone()

            if ticket is None:
                result = {"allowed": False, "message": "Invalid: code not found"}
            elif ticket["status"] == "Used":
                result = {"allowed": False, "message": "Invalid: already Used"}
            elif ticket["status"] == "Cancelled":
                result = {"allowed": False, "message": "Invalid: ticket Cancelled"}
            else:
                # قبول الدخول
                cur.execute("UPDATE tickets SET status = 'Used' WHERE id = ?", (ticket["id"],))
                entered += int(ticket["qty"])  # التذكرة قد تكون لشخصين (qty=2)
                cur.execute(
                    "UPDATE door_stats SET entered_count = ? WHERE event_id = ?",
                    (entered, event_id),
                )
                result = {"allowed": True, "message": "Valid: entry allowed"}

        conn.commit()
        return {
            **result,
            "in_count": entered,
            "left_count": max(total_seats - entered, 0),
        }

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    # تشغيل سريع للتجربة
    init_db()
    seed_demo()

    print("=== Event data ===")
    print(get_event_data(1))

    print("\n=== Ticket ===")
    print(get_ticket("TIX-7F3K-92"))

    print("\n=== Door stats ===")
    print(get_door_stats(1))

    print("\n=== Scan ===")
    print(scan_code("TIX-7F3K-92"))
