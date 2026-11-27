"""
Inlink  -  Campus Social Network & Admin Management System (Desktop App, Pure Python + Tkinter)

RUN:      python inlink.py
TRY DEMO: python inlink.py --demo      (creates 6 sample students, password Demo1234)

ADMIN ACCESS:
  Press Ctrl + Shift + A anywhere in the application to access the hidden Administrator Portal.
  Designated Administrator: suhasmanju91@gmail.com
  First-time setup allows creating an administrator password.

Data Structures Used:
  DoublyLinkedList  -> Post feed (newest first, O(1) delete/insert), chat message history, admin activity log, announcement feed
  CircularLinkedList-> "People you may know" carousel, chat wallpapers, emoji categories, dashboard metric highlight carousel
  Queue             -> Incoming connection requests (FIFO), notifications queue, pending reports moderation queue (FIFO)
  Stack             -> Back-navigation history, undo-delete of posts, comment-tree walk (DFS), admin moderation undo stack
  Trie (tree)       -> Prefix search for students by name/username, search #hashtags, admin student lookup
  Comment tree      -> Comments with nested replies (hierarchical tree structure)
  Graph + BFS       -> Student connections network, mutual connections, friend suggestions, shortest connection path between students, campus network metrics
"""
import os, re, sys, json, time, uuid, math, hmac, ssl, shutil, hashlib, secrets, smtplib, threading, subprocess, datetime
from collections import deque
from email.message import EmailMessage
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog

try:
    from PIL import Image, ImageTk, ImageDraw
    PIL_OK = True
except Exception:
    PIL_OK = False

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE, "data.json")
CONFIG_FILE = os.path.join(BASE, "config.json")
PIC_DIR = os.path.join(BASE, "pics")
MEDIA_DIR = os.path.join(BASE, "media")          # post / chat attachments (photos, videos, files)
os.makedirs(PIC_DIR, exist_ok=True); os.makedirs(MEDIA_DIR, exist_ok=True)

# ---------------------------------------------------------------- Look & Feel (Student Theme)
BG, CARD, LINE, TEXT, MUTED = "#FAFAFA", "#FFFFFF", "#DBDBDB", "#262626", "#8E8E8E"
BLUE, PINK, RED, SOFT, GREEN = "#0095F6", "#C13584", "#ED4956", "#EFEFEF", "#2E9E5B"
F = ("Helvetica", 11)
FB = ("Helvetica", 11, "bold")
FS = ("Helvetica", 9)
FH = ("Georgia", 26, "bold italic")
DEFAULT_PROGRAMMES = ["B.Tech", "B.Sc", "B.A.", "B.Com", "BBA", "M.Tech", "M.Sc", "MBA", "Ph.D."]
YEARS = ["1st year", "2nd year", "3rd year", "4th year", "5th year"]
AVATAR_COLORS = ["#3B5BDB", "#0C8599", "#2F9E44", "#C2255C", "#E8590C", "#7048E8", "#1C7ED6"]
WALLS = [  # (name, chat bg, incoming bg, incoming fg, my bg, my fg)
    ("Plain", "#EFEFEF", "#FFFFFF", "#262626", "#0095F6", "#FFFFFF"),
    ("Mint", "#D8F0E3", "#FFFFFF", "#16204A", "#1B6B4A", "#FFFFFF"),
    ("Peach", "#FBE3D3", "#FFFFFF", "#16204A", "#C2410C", "#FFFFFF"),
    ("Lavender", "#E6E0F8", "#FFFFFF", "#2B2252", "#7048E8", "#FFFFFF"),
    ("Midnight", "#141B42", "#2A3470", "#EEF0FA", "#F2B01E", "#16204A"),
]
TOKEN_RE = re.compile(r"[#@][A-Za-z0-9_]+")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

IMG_EXT = {".png", ".gif", ".jpg", ".jpeg", ".bmp", ".webp"}
VID_EXT = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".wmv", ".3gp"}
NO_OPEN_EXT = {".exe", ".bat", ".cmd", ".com", ".msi", ".scr", ".ps1", ".vbs", ".js", ".jse", ".jar", ".sh",
               ".app", ".lnk", ".reg", ".hta", ".cpl", ".py", ".pyw", ".dmg", ".apk", ".pkg", ".deb", ".rpm"}
MAX_MEDIA = 50 * 1024 * 1024      # 50 MB per attachment
MAX_ATT = 6                       # attachments per post / message
EMOJI_FONT = ("Segoe UI Emoji", 16) if sys.platform.startswith("win") else ("Helvetica", 16)
EMOJI_SETS = [
    ("Faces", "😀 😃 😄 😁 😆 😅 😂 🤣 🙂 😉 😊 😍 😘 😎 🤩 🥳 😢 😭 😡 😮 😴 🤔 🙄 😇".split()),
    ("Hands", "👍 👎 👏 🙌 🙏 💪 👋 🤝 ✌️ 👌 🤞 👀 🧠 🫶 🤙 ✋".split()),
    ("Hearts & fun", "❤️ 🧡 💛 💚 💙 💜 🖤 💯 🔥 ✨ 🎉 🎊 ⭐ 🌟 💡 🚀 🏆 🎯".split()),
    ("Campus", "📚 📝 💻 📱 🎓 ⚽ 🏐 🎵 ☕ 🍕 🌱 📷 🎬 🔬 🧪 ⚡".split()),
]

# ---------------------------------------------------------------- Look & Feel (Admin Theme)
DESIGNATED_ADMIN_EMAIL = "suhasmanju91@gmail.com"
ADM_BG = "#0B0F19"
ADM_SIDEBAR = "#111827"
ADM_CARD = "#1F2937"
ADM_CARD_HOVER = "#283548"
ADM_LINE = "#374151"
ADM_TEXT = "#F9FAFB"
ADM_MUTED = "#9CA3AF"
ADM_BLUE = "#38BDF8"
ADM_INDIGO = "#6366F1"
ADM_GREEN = "#10B981"
ADM_YELLOW = "#F59E0B"
ADM_RED = "#EF4444"
ADM_PURPLE = "#A855F7"


# ============================================================ DATA STRUCTURES
class Stack:
    """LIFO Stack. Time Complexity: O(1) push, pop, peek."""
    def __init__(self): self._d = []
    def push(self, x): self._d.append(x)
    def pop(self): return self._d.pop() if self._d else None
    def peek(self): return self._d[-1] if self._d else None
    def empty(self): return not self._d
    def clear(self): self._d.clear()
    def to_list(self): return list(self._d)
    def __len__(self): return len(self._d)
    def __iter__(self): return iter(reversed(self._d))


class Queue:
    """FIFO Queue. Time Complexity: O(1) enqueue, dequeue, peek."""
    def __init__(self, maxlen=None):
        self._d = deque(); self.maxlen = maxlen
    def enqueue(self, x):
        self._d.append(x)
        if self.maxlen and len(self._d) > self.maxlen: self._d.popleft()
    def dequeue(self): return self._d.popleft() if self._d else None
    def peek(self): return self._d[0] if self._d else None
    def empty(self): return not self._d
    def clear(self): self._d.clear()
    def remove_where(self, pred):
        self._d = deque(x for x in self._d if not pred(x))
    def to_list(self): return list(self._d)
    def __len__(self): return len(self._d)
    def __iter__(self): return iter(self._d)


class DNode:
    __slots__ = ("val", "prev", "next")
    def __init__(self, val): self.val = val; self.prev = None; self.next = None


class DoublyLinkedList:
    """Doubly Linked List. Time Complexity: O(1) push_front, push_back, remove."""
    def __init__(self): self.head = None; self.tail = None; self.size = 0
    def push_front(self, v):
        n = DNode(v); n.next = self.head
        if self.head: self.head.prev = n
        else: self.tail = n
        self.head = n; self.size += 1; return n
    def push_back(self, v):
        n = DNode(v); n.prev = self.tail
        if self.tail: self.tail.next = n
        else: self.head = n
        self.tail = n; self.size += 1; return n
    def insert_before(self, node, v):
        n = DNode(v); n.next = node; n.prev = node.prev
        if node.prev: node.prev.next = n
        else: self.head = n
        node.prev = n; self.size += 1; return n
    def insert_sorted_desc(self, v, key):
        cur = self.head
        while cur and key(cur.val) >= key(v): cur = cur.next
        return self.push_back(v) if cur is None else self.insert_before(cur, v)
    def remove(self, node):
        if not node: return
        if node.prev: node.prev.next = node.next
        else: self.head = node.next
        if node.next: node.next.prev = node.prev
        else: self.tail = node.prev
        self.size -= 1
    def __iter__(self):
        n = self.head
        while n: yield n.val; n = n.next
    def reverse_iter(self):
        n = self.tail
        while n: yield n.val; n = n.prev
    def __len__(self): return self.size
    def to_list(self): return list(self)


class CNode:
    __slots__ = ("val", "next")
    def __init__(self, val): self.val = val; self.next = None


class CircularLinkedList:
    """Singly circular list with moving 'current' pointer. O(1) next, O(n) prev."""
    def __init__(self, items=()):
        self.tail = None; self.cur = None; self.size = 0; self.pos = 0
        for i in items: self.add(i)
    def add(self, v):
        n = CNode(v)
        if self.tail is None:
            n.next = n; self.tail = n; self.cur = n
        else:
            n.next = self.tail.next; self.tail.next = n; self.tail = n
        self.size += 1
    def current(self): return self.cur.val if self.cur else None
    def next(self):
        if self.cur: self.cur = self.cur.next; self.pos = (self.pos + 1) % self.size
        return self.current()
    def prev(self):
        if self.cur:
            for _ in range(self.size - 1): self.cur = self.cur.next
            self.pos = (self.pos - 1) % self.size
        return self.current()


class Trie:
    """Prefix tree. Time Complexity: O(L) insert, O(P + K) starts_with (L=len(word), P=len(prefix))."""
    def __init__(self): self.root = {}
    def insert(self, word, ref):
        n = self.root
        for ch in word: n = n.setdefault(ch, {})
        n.setdefault(None, {}).setdefault(word, set()).add(ref)
    def starts_with(self, prefix):
        n = self.root
        for ch in prefix:
            n = n.get(ch)
            if n is None: return {}
        out, st = {}, [n]
        while st:
            cur = st.pop()
            for k, v in cur.items():
                if k is None:
                    for w, refs in v.items(): out.setdefault(w, set()).update(refs)
                else: st.append(v)
        return out


# ============================================================ HELPERS
def now(): return time.time()

def ago(ts):
    s = int(now() - ts)
    if s < 60: return "now"
    m = s // 60
    if m < 60: return f"{m}m"
    h = m // 60
    if h < 24: return f"{h}h"
    d = h // 24
    return f"{d}d" if d < 7 else time.strftime("%d %b %Y", time.localtime(ts))

def fmt_date(ts):
    return time.strftime("%d %b %Y, %H:%M", time.localtime(ts)) if ts else "N/A"

def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt, hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 150000).hex()

def strong_pw(pw): return len(pw) >= 8 and re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)

def snip(t, n=60):
    t = " ".join((t or "").split()); return t if len(t) <= n else t[:n - 1] + "…"

def user_color(u): return AVATAR_COLORS[sum(map(ord, u)) % len(AVATAR_COLORS)]

def shade(hexcol, d):
    c = [max(0, min(255, int(hexcol[i:i + 2], 16) + d)) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(c)

def load_config():
    cfg = {"gmail": os.environ.get("INLINK_GMAIL") or os.environ.get("CN_GMAIL", ""),
           "app_password": os.environ.get("INLINK_APP_PASSWORD") or os.environ.get("CN_APP_PASSWORD", "")}
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f: d = json.load(f)
        for k in cfg:
            if d.get(k): cfg[k] = d[k]
    except Exception: pass
    return cfg

def save_config(gmail, app_password):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump({"gmail": gmail, "app_password": app_password}, f)

def email_ready():
    c = load_config(); return bool(c["gmail"] and c["app_password"])

def send_email(cfg, to, subject, body):
    if not cfg["gmail"] or not cfg["app_password"]:
        raise RuntimeError("Email sending is not set up")
    msg = EmailMessage()
    msg["From"] = f"Inlink <{cfg['gmail']}>"; msg["To"] = to; msg["Subject"] = subject
    msg.set_content(body)
    pw, ctx = cfg["app_password"].replace(" ", ""), ssl.create_default_context()
    try:
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx, timeout=25) as s:
                s.login(cfg["gmail"], pw); s.send_message(msg)
        except smtplib.SMTPException: raise
        except OSError:
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=25) as s:
                s.starttls(context=ctx); s.login(cfg["gmail"], pw); s.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        raise RuntimeError("Gmail rejected the login - use the 16-letter App password, not your normal password")
    except smtplib.SMTPRecipientsRefused:
        raise RuntimeError("That email address was refused.")

def copy_image(src):
    ext = os.path.splitext(src)[1].lower()
    ok = {".png", ".gif"} | ({".jpg", ".jpeg", ".bmp", ".webp"} if PIL_OK else set())
    if ext not in ok:
        messagebox.showinfo("Photo", "That image type needs Pillow.\nRun:  pip install pillow\n(or choose a PNG / GIF).")
        return None
    name = uuid.uuid4().hex[:12] + ext
    try:
        shutil.copy(src, os.path.join(PIC_DIR, name))
        if PIL_OK: Image.open(os.path.join(PIC_DIR, name)).verify()
    except Exception:
        messagebox.showerror("Photo", "Could not read that image."); return None
    return name

def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB": return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024

def attach_kind(ext):
    if ext in IMG_EXT and (PIL_OK or ext in {".png", ".gif"}): return "image"
    return "video" if ext in VID_EXT else "file"

def media_path(name):
    p = os.path.join(MEDIA_DIR, name)
    return p if os.path.exists(p) else os.path.join(PIC_DIR, name)

def inspect_media(src):
    try: size = os.path.getsize(src)
    except OSError: return None, "Could not read that file."
    if size == 0: return None, "That file is empty."
    if size > MAX_MEDIA: return None, f"{os.path.basename(src)} is bigger than 50 MB."
    return {"src": src, "n": os.path.basename(src), "k": attach_kind(os.path.splitext(src)[1].lower()), "s": size}, None

def store_media(meta):
    ext = re.sub(r"[^a-z0-9.]", "", os.path.splitext(meta["n"])[1].lower())[:10]
    name = uuid.uuid4().hex[:12] + ext; kind = meta["k"]
    shutil.copy(meta["src"], os.path.join(MEDIA_DIR, name))
    if kind == "image" and PIL_OK:
        try: Image.open(os.path.join(MEDIA_DIR, name)).verify()
        except Exception: kind = "file"
    return {"f": name, "n": meta["n"], "k": kind, "s": meta["s"]}

def can_open(a): return os.path.splitext(a["f"])[1].lower() not in NO_OPEN_EXT

def open_media(a):
    path = media_path(a["f"])
    if not os.path.exists(path): return messagebox.showerror("Open", "That file is missing.")
    if not can_open(a): return messagebox.showinfo("Open", "For safety this file type isn't opened directly.\nUse Save and open it yourself.")
    try:
        if sys.platform.startswith("win"): os.startfile(path)
        elif sys.platform == "darwin": subprocess.Popen(["open", path])
        else: subprocess.Popen(["xdg-open", path])
    except Exception: messagebox.showerror("Open", "Couldn't open that file. Use Save to keep a copy.")

def save_media_as(a):
    dest = filedialog.asksaveasfilename(title="Save file", initialfile=a["n"])
    if not dest: return
    try: shutil.copy(media_path(a["f"]), dest)
    except Exception: messagebox.showerror("Save", "Couldn't save that file.")

def msg_preview(m):
    if m.get("sticker"): return "[sticker]"
    if m.get("text"): return m["text"]
    atts = m.get("att") or []
    if atts: return "[photo]" if all(a["k"] == "image" for a in atts) else "[attachment]"
    return ""

def post_label(p):
    if p.get("text"): return p["text"]
    atts = p.get("att") or []
    return ("[photo]" if all(a["k"] == "image" for a in atts) else "[attachment]") if atts else ""


# ============================================================ STICKERS
def _heart(cv, cx, cy, r, fill, outline=""):
    pts = []
    for i in range(0, 360, 12):
        t = math.radians(i)
        pts += [cx + 16 * math.sin(t) ** 3 * r / 17,
                cy - (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) * r / 17]
    cv.create_polygon(pts, fill=fill, outline=outline, width=2)

def _w(k, n=4): return max(2, int(n * k))
def _face(cv, k, fill="#FFD43B", edge="#E0A800"):
    cv.create_oval(6 * k, 6 * k, 94 * k, 94 * k, fill=fill, outline=edge, width=_w(k, 3))
def _eyes(cv, k, y=34, h=16, w=10):
    for x in (35, 65): cv.create_oval((x - w / 2) * k, y * k, (x + w / 2) * k, (y + h) * k, fill="#4A3000", outline="")
def _arc(cv, k, box, start, extent):
    x0, y0, x1, y1 = [v * k for v in box]
    cv.create_arc(x0, y0, x1, y1, start=start, extent=extent, style="arc", outline="#4A3000", width=_w(k))

def st_smile(cv, k): _face(cv, k); _eyes(cv, k); _arc(cv, k, (26, 36, 74, 80), 200, 140)
def st_laugh(cv, k):
    _face(cv, k)
    for x in (35, 65): cv.create_arc((x - 9) * k, 32 * k, (x + 9) * k, 52 * k, start=0, extent=180, style="arc", outline="#4A3000", width=_w(k))
    cv.create_arc(26 * k, 38 * k, 74 * k, 86 * k, start=180, extent=180, style="chord", fill="#7A1F1F", outline="#4A3000", width=_w(k, 3))
    cv.create_oval(38 * k, 68 * k, 62 * k, 80 * k, fill="#FF8787", outline="")
def st_love(cv, k):
    _face(cv, k)
    for x in (35, 65): _heart(cv, x * k, 42 * k, 11 * k, "#E03131")
    _arc(cv, k, (26, 40, 74, 84), 200, 140)
def st_cool(cv, k):
    _face(cv, k)
    for x0 in (20, 54): cv.create_rectangle(x0 * k, 34 * k, (x0 + 26) * k, 52 * k, fill="#212529", outline="")
    cv.create_line(46 * k, 40 * k, 54 * k, 40 * k, fill="#212529", width=_w(k))
    _arc(cv, k, (26, 40, 74, 84), 200, 140)
def st_wow(cv, k):
    _face(cv, k); _eyes(cv, k, y=32, h=18, w=12)
    cv.create_oval(42 * k, 58 * k, 58 * k, 82 * k, fill="#4A3000", outline="")
def st_sad(cv, k):
    _face(cv, k); _eyes(cv, k); _arc(cv, k, (30, 62, 70, 96), 30, 120)
    cv.create_oval(66 * k, 52 * k, 74 * k, 66 * k, fill="#74C0FC", outline="")
def st_angry(cv, k):
    _face(cv, k, "#FF8787", "#E03131"); _eyes(cv, k, y=40, h=12)
    cv.create_line(24 * k, 30 * k, 44 * k, 38 * k, fill="#4A3000", width=_w(k, 5))
    cv.create_line(76 * k, 30 * k, 56 * k, 38 * k, fill="#4A3000", width=_w(k, 5))
    _arc(cv, k, (32, 62, 68, 92), 30, 120)
def st_heart(cv, k): _heart(cv, 50 * k, 50 * k, 46 * k, "#E03131", "#A61E1E")
def st_star(cv, k):
    pts = []
    for i in range(10):
        r = 46 if i % 2 == 0 else 19; a = math.radians(-90 + i * 36)
        pts += [(50 + r * math.cos(a)) * k, (54 + r * math.sin(a)) * k]
    cv.create_polygon(pts, fill="#FFC107", outline="#E08E00", width=_w(k, 3))
def st_fire(cv, k):
    outer = [50, 6, 66, 32, 80, 56, 76, 80, 60, 94, 40, 94, 24, 80, 20, 56, 34, 38, 38, 54, 46, 30]
    inner = [50, 50, 62, 68, 58, 86, 42, 86, 38, 68]
    cv.create_polygon([v * k for v in outer], fill="#FF6B00", outline="#D9480F", smooth=True, width=_w(k, 2))
    cv.create_polygon([v * k for v in inner], fill="#FFD43B", outline="", smooth=True)
def st_idea(cv, k):
    for ang in (-160, -125, -90, -55, -20):
        a = math.radians(ang)
        cv.create_line((50 + 31 * math.cos(a)) * k, (40 + 31 * math.sin(a)) * k, (50 + 40 * math.cos(a)) * k,
                       (40 + 40 * math.sin(a)) * k, fill="#F59F00", width=_w(k))
    cv.create_oval(28 * k, 16 * k, 72 * k, 62 * k, fill="#FFE066", outline="#E0A800", width=_w(k, 3))
    cv.create_polygon([v * k for v in (40, 58, 60, 58, 57, 72, 43, 72)], fill="#FFE066", outline="#E0A800", width=_w(k, 2))
    cv.create_rectangle(40 * k, 72 * k, 60 * k, 79 * k, fill="#868E96", outline="")
    cv.create_rectangle(44 * k, 81 * k, 56 * k, 87 * k, fill="#495057", outline="")
def st_party(cv, k):
    cv.create_line(42 * k, 40 * k, 52 * k, 26 * k, 64 * k, 34 * k, 74 * k, 20 * k, smooth=True, fill="#E03131", width=_w(k))
    cv.create_polygon([v * k for v in (10, 92, 30, 40, 62, 72)], fill="#F59F00", outline="#D9480F", width=_w(k, 2))
    for x, y, c in ((56, 14, "#AE3EC9"), (80, 38, "#2F9E44"), (86, 12, "#1C7ED6"), (66, 52, "#E03131"), (90, 60, "#F59F00")):
        cv.create_oval((x - 4) * k, (y - 4) * k, (x + 4) * k, (y + 4) * k, fill=c, outline="")
def st_rocket(cv, k):
    cv.create_polygon([v * k for v in (42, 66, 58, 66, 50, 94)], fill="#FF922B", outline="#D9480F")
    cv.create_polygon([v * k for v in (36, 48, 20, 70, 36, 64)], fill="#E03131", outline="#A61E1E")
    cv.create_polygon([v * k for v in (64, 48, 80, 70, 64, 64)], fill="#E03131", outline="#A61E1E")
    cv.create_polygon([v * k for v in (50, 6, 66, 30, 64, 66, 36, 66, 34, 30)], fill="#DEE2E6", outline="#868E96", smooth=True, width=_w(k, 2))
    cv.create_oval(42 * k, 32 * k, 58 * k, 48 * k, fill="#4DABF7", outline="#1C7ED6", width=_w(k, 2))

STICKERS = [("smile", "Smile", st_smile), ("laugh", "Laugh", st_laugh), ("love", "Love", st_love), ("cool", "Cool", st_cool),
            ("wow", "Wow", st_wow), ("sad", "Sad", st_sad), ("angry", "Angry", st_angry), ("heart", "Heart", st_heart),
            ("star", "Star", st_star), ("fire", "Fire", st_fire), ("idea", "Idea", st_idea), ("party", "Party", st_party),
            ("rocket", "Rocket", st_rocket)]
STICKER_FN = {sid: fn for sid, _, fn in STICKERS}

def draw_sticker(cv, sid, size):
    fn = STICKER_FN.get(sid)
    if fn: fn(cv, size / 100.0)
    else: cv.create_text(size // 2, size // 2, text="?", font=("Helvetica", size // 3), fill=MUTED)


# ============================================================ CANVAS DATA VISUALIZATION (DSA CHARTS)
def draw_canvas_bar_chart(canvas, data_points, title, width=540, height=180, bar_color=ADM_BLUE, bg_color=ADM_CARD, text_color=ADM_MUTED):
    """Draws a custom bar chart on Tkinter Canvas. data_points = [(label, value), ...]"""
    canvas.delete("all")
    canvas.config(bg=bg_color, width=width, height=height)
    if not data_points:
        canvas.create_text(width // 2, height // 2, text="No activity data recorded yet.", fill=text_color, font=("Helvetica", 10))
        return
    
    pad_left, pad_right, pad_top, pad_bottom = 45, 20, 30, 35
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom
    
    # Title
    canvas.create_text(pad_left, 14, text=title, anchor="w", fill=ADM_TEXT, font=("Helvetica", 10, "bold"))
    
    max_val = max([v for _, v in data_points] + [1])
    n = len(data_points)
    bar_width = max(8, min(36, int((plot_w / max(1, n)) * 0.65)))
    gap = (plot_w - (n * bar_width)) / max(1, n + 1)
    
    # Axis lines
    canvas.create_line(pad_left, pad_top + plot_h, pad_left + plot_w, pad_top + plot_h, fill=ADM_LINE, width=1)
    
    # Bars
    for i, (label, val) in enumerate(data_points):
        x0 = pad_left + gap + i * (bar_width + gap)
        x1 = x0 + bar_width
        bar_h = (val / max_val) * (plot_h - 15) if max_val > 0 else 0
        y0 = pad_top + plot_h - bar_h
        y1 = pad_top + plot_h
        
        # Bar rectangle
        canvas.create_rectangle(x0, y0, x1, y1, fill=bar_color, outline="", width=0)
        # Value label
        if val > 0:
            canvas.create_text((x0 + x1) / 2, y0 - 7, text=str(val), fill=ADM_TEXT, font=("Helvetica", 8, "bold"))
        # Category label (e.g. date '24 Nov' or 'D1')
        lbl_text = label if len(label) <= 6 else label[-5:]
        canvas.create_text((x0 + x1) / 2, y1 + 12, text=lbl_text, fill=text_color, font=("Helvetica", 8))


# ============================================================ ADMIN SESSION
class AdminSession:
    """Represents a verified, active administrator session with independent token validation."""
    def __init__(self, email):
        self.email = email.strip().lower()
        self.token = secrets.token_hex(32)
        self.created_at = now()
        self.last_active = now()
        self.is_active = True

    def verify(self, op="Admin Operation"):
        if not self.is_active:
            raise PermissionError("Admin session has ended. Please log in again.")
        if self.email != DESIGNATED_ADMIN_EMAIL.lower():
            raise PermissionError("Unauthorized administrator identity.")
        self.last_active = now()
        return True

    def invalidate(self):
        self.is_active = False

# ============================================================ STORE (DATA + RULES + ADMIN)
class Store:
    def __init__(self, path):
        self.path = path
        self.users = {}; self.comments = {}; self.msgs = {}
        self.feed = DoublyLinkedList(); self.nodes = {}        # posts newest -> oldest
        self.conn = {}; self.incoming = {}                      # graph, request queues
        self.chats = {}; self.notifs = {}
        self.trash = Stack()
        self.user_trie = Trie(); self.tag_trie = Trie()

        # Admin & Moderation Data Structures
        self.admin = {
            "email": DESIGNATED_ADMIN_EMAIL,
            "hash": None,
            "salt": None,
            "created_at": None,
            "last_login": None,
            "failed_attempts": 0,
            "lockout_until": 0
        }
        self.reports = []
        self.pending_reports_queue = Queue()       # Custom Queue for FIFO report processing
        self.announcements = DoublyLinkedList()    # Custom DoublyLinkedList for announcement feed
        self.admin_logs = DoublyLinkedList()       # Custom DoublyLinkedList for persistent admin activity audit trail
        self.admin_undo_stack = Stack()            # Custom Stack for undoing admin moderation operations
        self.departments = list(DEFAULT_PROGRAMMES)

        self.load()

    # ---- persistence
    def save(self):
        # Auto-backup existing database before writing new state
        if os.path.exists(self.path):
            try: shutil.copy(self.path, self.path + ".bak")
            except OSError: pass

        pairs = sorted(sorted(p) for p in {frozenset((a, b)) for a, s in self.conn.items() for b in s})
        data = {
            "users": self.users,
            "posts": list(self.feed),
            "comments": list(self.comments.values()),
            "connections": pairs,
            "requests": [{"from": r["from"], "to": u, "ts": r["ts"]} for u, q in self.incoming.items() for r in q],
            "messages": list(self.msgs.values()),
            "notifs": {u: list(q) for u, q in self.notifs.items()},
            # Admin & Moderation persistence
            "admin": self.admin,
            "reports": self.reports,
            "announcements": self.announcements.to_list(),
            "admin_logs": self.admin_logs.to_list(),
            "departments": self.departments
        }
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(data, f, indent=1)
        os.replace(tmp, self.path)

    def _init_user(self, u):
        self.conn.setdefault(u, set()); self.incoming.setdefault(u, Queue()); self.notifs.setdefault(u, Queue(100))

    def load(self):
        if not os.path.exists(self.path): return
        try:
            with open(self.path, encoding="utf-8") as f: d = json.load(f)
        except Exception:
            os.replace(self.path, self.path + ".bad"); return
        
        self.users = d.get("users", {})
        for u, rec in self.users.items():
            rec.setdefault("walls", {})
            rec.setdefault("status", "active")            # active or suspended
            rec.setdefault("suspension_reason", "")
            rec.setdefault("verified", False)
            rec.setdefault("warned", False)
            rec.setdefault("warn_count", 0)
            self._init_user(u)
            if rec.get("bio") == "New on Chanakya Net.": rec["bio"] = "New on Inlink."

        for p in sorted(d.get("posts", []), key=lambda p: p["ts"]):
            p.setdefault("likes", []); p.setdefault("tags", []); p.setdefault("shared_from", None)
            p.setdefault("vis", "all"); p.setdefault("att", [])
            if p.get("img") and not p["att"]:
                p["att"] = [{"f": p["img"], "n": p["img"], "k": "image", "s": 0}]
            p.pop("img", None)
            self.nodes[p["id"]] = self.feed.push_front(p)

        self.comments = {c["id"]: c for c in d.get("comments", [])}
        for c in self.comments.values(): c.setdefault("sticker", None)

        for a, b in d.get("connections", []):
            if a in self.conn and b in self.conn: self.conn[a].add(b); self.conn[b].add(a)

        for r in d.get("requests", []):
            if r["to"] in self.incoming: self.incoming[r["to"]].enqueue({"from": r["from"], "ts": r["ts"]})

        for m in sorted(d.get("messages", []), key=lambda m: m["ts"]):
            m.setdefault("att", []); m.setdefault("sticker", None)
            self.msgs[m["id"]] = m; self.chat_dll(m["from"], m["to"]).push_back(m)

        for u, items in d.get("notifs", {}).items():
            if u in self.notifs:
                for n in items: self.notifs[u].enqueue(n)

        # Load Admin & Moderation structures
        raw_admin = d.get("admin", {})
        self.admin = {
            "email": raw_admin.get("email", DESIGNATED_ADMIN_EMAIL),
            "hash": raw_admin.get("hash", None),
            "salt": raw_admin.get("salt", None),
            "created_at": raw_admin.get("created_at", None),
            "last_login": raw_admin.get("last_login", None),
            "failed_attempts": raw_admin.get("failed_attempts", 0),
            "lockout_until": raw_admin.get("lockout_until", 0)
        }

        self.reports = d.get("reports", [])
        self.pending_reports_queue = Queue()
        for r in sorted(self.reports, key=lambda x: x.get("ts", 0)):
            if r.get("status") in ("Pending", "Under Review"):
                self.pending_reports_queue.enqueue(r)

        self.announcements = DoublyLinkedList()
        for a in sorted(d.get("announcements", []), key=lambda x: x.get("ts", 0), reverse=True):
            self.announcements.push_back(a)

        self.admin_logs = DoublyLinkedList()
        for log in sorted(d.get("admin_logs", []), key=lambda x: x.get("ts", 0), reverse=True):
            self.admin_logs.push_back(log)

        self.departments = d.get("departments", list(DEFAULT_PROGRAMMES))
        self.rebuild_indexes()

    def rebuild_indexes(self):
        self.user_trie = Trie(); self.tag_trie = Trie()
        for un, u in self.users.items():
            full = u["name"].lower()
            for w in {un, full, *full.split(), u.get("email", "").lower()}:
                if w: self.user_trie.insert(w, un)
        for p in self.feed:
            for t in p["tags"]: self.tag_trie.insert(t, p["id"])

    # ---- accounts
    def username_taken(self, un): return un.lower() in self.users
    def email_taken(self, em): return any(u["email"] == em.lower() for u in self.users.values())

    def add_user(self, first, last, username, email, prog, year, pw):
        salt, h = hash_pw(pw); un = username.lower()
        self.users[un] = {
            "username": un, "name": f"{first} {last}", "first": first, "last": last,
            "email": email.lower(), "prog": prog, "year": year, "bio": "New on Inlink.",
            "salt": salt, "hash": h, "pic": None, "ts": now(), "walls": {},
            "status": "active", "suspension_reason": "", "verified": False,
            "warned": False, "warn_count": 0
        }
        self._init_user(un); self.rebuild_indexes(); self.save(); return un

    def find_user(self, ident):
        i = ident.strip().lower().lstrip("@")
        if i in self.users: return i
        for un, u in self.users.items():
            if u["email"] == i: return un
        return None

    def check_password(self, un, pw):
        u = self.users[un]
        return hmac.compare_digest(hash_pw(pw, u["salt"])[1], u["hash"])

    def set_password(self, un, pw):
        self.users[un]["salt"], self.users[un]["hash"] = hash_pw(pw); self.save()

    def update_profile(self, un, name, prog, year, bio):
        u = self.users[un]; u.update(name=name, prog=prog, year=year, bio=bio)
        u["first"], _, u["last"] = name.partition(" ")
        self.rebuild_indexes(); self.save()

    def set_pic(self, un, filename):
        old = self.users[un].get("pic")
        if old and old != filename:
            try: os.remove(os.path.join(PIC_DIR, old))
            except OSError: pass
        self.users[un]["pic"] = filename; self.save()

    def is_suspended(self, un):
        u = self.users.get(un)
        return bool(u and u.get("status") == "suspended")

    def delete_account(self, un):
        """Permanently remove a user and all cascade relationships."""
        if un not in self.users: return
        def rm(path):
            try: os.remove(path)
            except OSError: pass
        def rm_atts(atts):
            for a in atts or []: rm(media_path(a["f"]))
        def drop_comments(comments):
            gone, changed = set(), True
            while changed:
                changed = False
                for c in comments:
                    if c["id"] not in gone and (c["by"] == un or c["parent"] in gone):
                        gone.add(c["id"]); changed = True
            return [c for c in comments if c["id"] not in gone]

        for p in [p for p in self.feed if p["by"] == un]:
            rm_atts(p.get("att")); self.feed.remove(self.nodes.pop(p["id"]))
        live = [c for c in self.comments.values() if c["post"] in self.nodes]
        self.comments = {c["id"]: c for c in drop_comments(live)}
        for p in self.feed:
            if un in p["likes"]: p["likes"].remove(un)
        keep = []
        for item in self.trash._d:
            if item["post"]["by"] == un: rm_atts(item["post"].get("att")); continue
            item["comments"] = drop_comments(item["comments"]); keep.append(item)
        self.trash = Stack()
        for item in keep: self.trash.push(item)
        for mid in [m["id"] for m in self.msgs.values() if un in (m["from"], m["to"])]:
            rm_atts(self.msgs.pop(mid).get("att"))
        for key in [k for k in self.chats if un in k]: del self.chats[key]
        self.conn.pop(un, None)
        for friends in self.conn.values(): friends.discard(un)
        self.incoming.pop(un, None)
        for q in self.incoming.values(): q.remove_where(lambda r: r["from"] == un)
        self.notifs.pop(un, None)
        for rec in self.users.values(): rec.get("walls", {}).pop(un, None)
        if self.users[un].get("pic"): rm(os.path.join(PIC_DIR, self.users[un]["pic"]))
        del self.users[un]
        self.rebuild_indexes(); self.save()

    # ---- posts
    def mentioned(self, text, by):
        return (set(m.lower() for m in re.findall(r"@([A-Za-z0-9_]+)", text)) & set(self.users)) - {by}

    def get_post(self, pid):
        n = self.nodes.get(pid); return n.val if n else None

    def add_post(self, by, text, att=None, shared_from=None, vis="all"):
        if self.is_suspended(by): return None
        tags = sorted({t.lower() for t in re.findall(r"#([A-Za-z0-9_]+)", text)})
        p = {"id": uuid.uuid4().hex[:12], "by": by, "text": text, "att": att or [], "ts": now(),
             "likes": [], "tags": tags, "shared_from": shared_from, "vis": vis}
        self.nodes[p["id"]] = self.feed.push_front(p)
        for t in tags: self.tag_trie.insert(t, p["id"])
        for m in self.mentioned(text, by): self.notify(m, f"@{by} mentioned you in a post")
        if shared_from:
            o = self.get_post(shared_from)
            if o and o["by"] != by: self.notify(o["by"], f"@{by} shared your post")
        self.save(); return p

    def delete_post(self, pid, by):
        p = self.get_post(pid)
        if not p or p["by"] != by: return False
        self.feed.remove(self.nodes.pop(pid))
        cs = [c for c in self.comments.values() if c["post"] == pid]
        for c in cs: del self.comments[c["id"]]
        self.trash.push({"post": p, "comments": cs})
        self.rebuild_indexes(); self.save(); return True

    def undo_delete(self):
        if self.trash.empty(): return None
        item = self.trash.pop(); p = item["post"]
        self.nodes[p["id"]] = self.feed.insert_sorted_desc(p, key=lambda x: x["ts"])
        for c in item["comments"]: self.comments[c["id"]] = c
        self.rebuild_indexes(); self.save(); return p

    def toggle_like(self, pid, user):
        if self.is_suspended(user): return
        p = self.get_post(pid)
        if not p: return
        if user in p["likes"]: p["likes"].remove(user)
        else:
            p["likes"].append(user)
            if p["by"] != user: self.notify(p["by"], f"@{user} liked your post")
        self.save()

    def feed_for(self, user):
        return [p for p in self.feed if p["by"] == user or p["by"] in self.conn.get(user, ())]

    def can_see(self, viewer, p):
        return p.get("vis", "all") == "all" or p["by"] == viewer or p["by"] in self.conn.get(viewer, ())

    def explore_for(self, user): return [p for p in self.feed if p["by"] != user and self.can_see(user, p)]

    def posts_by(self, user, viewer=None):
        viewer = viewer or user
        return [p for p in self.feed if p["by"] == user and self.can_see(viewer, p)]

    # ---- comments (tree)
    def add_comment(self, pid, by, text, parent=None, sticker=None):
        if self.is_suspended(by): return None
        c = {"id": uuid.uuid4().hex[:12], "post": pid, "by": by, "text": text, "ts": now(), "parent": parent,
             "sticker": sticker}
        self.comments[c["id"]] = c
        p = self.get_post(pid)
        if p and p["by"] != by:
            self.notify(p["by"], f"@{by} commented: {snip(text, 40)}" if text else f"@{by} commented with a sticker")
        pc = self.comments.get(parent)
        if pc and pc["by"] not in (by, p["by"] if p else None):
            self.notify(pc["by"], f"@{by} replied to your comment")
        for m in self.mentioned(text, by): self.notify(m, f"@{by} mentioned you in a comment")
        self.save(); return c

    def comments_of(self, pid): return [c for c in self.comments.values() if c["post"] == pid]

    def comment_tree(self, pid):
        """Depth-first walk of the reply tree using an explicit Stack -> [(comment, depth)]."""
        kids = {}
        for c in sorted(self.comments_of(pid), key=lambda c: c["ts"]): kids.setdefault(c["parent"], []).append(c)
        st, out = Stack(), []
        for c in reversed(kids.get(None, [])): st.push((c, 0))
        while not st.empty():
            c, d = st.pop(); out.append((c, d))
            for k in reversed(kids.get(c["id"], [])): st.push((k, d + 1))
        return out

    def delete_comment(self, cid):
        st = Stack(); st.push(cid)
        while not st.empty():
            x = st.pop(); self.comments.pop(x, None)
            for c in [c for c in self.comments.values() if c["parent"] == x]: st.push(c["id"])
        self.save()

    # ---- graph / requests
    def mutual(self, a, b): return sorted(self.conn.get(a, set()) & self.conn.get(b, set()))
    def has_request(self, frm, to): return any(r["from"] == frm for r in self.incoming.get(to, ()))
    def outgoing(self, u): return [(to, r["ts"]) for to, q in self.incoming.items() for r in q if r["from"] == u]

    def send_request(self, a, b):
        if self.is_suspended(a): return "Your account is suspended."
        if a == b or b not in self.users: return "Invalid request."
        if b in self.conn.get(a, set()): return "Already connected."
        if self.has_request(a, b): return "Request already sent."
        if self.has_request(b, a): return "They already sent you a request. Accept it in Requests."
        self.incoming[b].enqueue({"from": a, "ts": now()})
        self.notify(b, f"@{a} sent you a connection request"); self.save(); return None

    def cancel_request(self, a, b):
        self.incoming[b].remove_where(lambda r: r["from"] == a); self.save()

    def accept(self, me, frm):
        if not self.has_request(frm, me): return
        self.incoming[me].remove_where(lambda r: r["from"] == frm)
        self.conn[me].add(frm); self.conn[frm].add(me)
        self.notify(frm, f"@{me} accepted your connection request"); self.save()

    def reject(self, me, frm):
        self.incoming[me].remove_where(lambda r: r["from"] == frm); self.save()

    def disconnect(self, a, b):
        self.conn[a].discard(b); self.conn[b].discard(a); self.save()

    def suggestions(self, u):
        """BFS to depth 2: friends-of-friends ranked by mutual count, then same programme/year."""
        score, seen, q = {}, {u}, deque([(u, 0)])
        while q:
            node, d = q.popleft()
            if d == 2: continue
            for nb in self.conn.get(node, ()):
                if nb in seen: continue
                seen.add(nb); q.append((nb, d + 1))
                if d + 1 == 2: score[nb] = len(self.conn.get(u, set()) & self.conn.get(nb, set()))
        me = self.users.get(u, {})
        for o in self.users:
            if o not in seen and o not in score:
                score[o] = 0
        def rank(o):
            r = self.users[o]
            return (-score[o], -(r["prog"] == me.get("prog")) - (r["year"] == me.get("year")), r["name"].lower())
        return sorted(score, key=rank)

    # ---- chat
    def chat_dll(self, a, b): return self.chats.setdefault(tuple(sorted((a, b))), DoublyLinkedList())

    def send_message(self, frm, to, text, post=None, att=None, sticker=None):
        if self.is_suspended(frm): return None
        m = {"id": uuid.uuid4().hex[:12], "from": frm, "to": to, "text": text, "ts": now(), "hid": [], "post": post,
             "att": att or [], "sticker": sticker}
        self.msgs[m["id"]] = m; self.chat_dll(frm, to).push_back(m); self.save(); return m

    def visible_messages(self, me, other): return [m for m in self.chat_dll(me, other) if me not in m["hid"]]

    def hide_message(self, mid, user):
        m = self.msgs.get(mid)
        if m and user not in m["hid"]: m["hid"].append(user); self.save()

    def hide_chat(self, me, other):
        for m in self.chat_dll(me, other):
            if me not in m["hid"]: m["hid"].append(me)
        self.save()

    def threads(self, user):
        out = []
        for key, dll in self.chats.items():
            if user in key:
                other = key[1] if key[0] == user else key[0]
                last = next((m for m in dll.reverse_iter() if user not in m["hid"]), None)
                if last: out.append((other, last))
        return sorted(out, key=lambda t: t[1]["ts"], reverse=True)

    # ---- notifications
    def notify(self, user, text):
        if user in self.notifs: self.notifs[user].enqueue({"text": text, "ts": now(), "seen": False})
    def unseen(self, user): return sum(1 for n in self.notifs.get(user, ()) if not n["seen"])
    def mark_seen(self, user):
        for n in self.notifs.get(user, ()): n["seen"] = True
        self.save()

    # ---- search
    def search_people(self, q, me=None):
        q = q.strip().lower().lstrip("@")
        if not q: return []
        hit = set()
        for refs in self.user_trie.starts_with(q).values(): hit |= refs
        sub = {u for u, d in self.users.items() if u not in hit and (q in d["name"].lower() or q in u or q in d.get("email", "").lower())}
        key = lambda x: self.users[x]["name"].lower()
        return [u for u in sorted(hit, key=key) + sorted(sub, key=key) if u != me][:40]

    def search_tags(self, prefix, viewer=None):
        out = {}
        for w, refs in self.tag_trie.starts_with(prefix.lower()).items():
            vis = {r for r in refs if self.get_post(r) and (viewer is None or self.can_see(viewer, self.get_post(r)))}
            if vis: out[w] = vis
        return out


    # ========================================================
    # ADMIN BACKEND, SECURITY, DSA MODERATION & ANALYTICS
    # ========================================================

    # ---- admin auth & security
    def is_admin_configured(self):
        return bool(self.admin.get("hash") and self.admin.get("salt"))

    def get_admin_lockout_remaining(self):
        lock_until = self.admin.get("lockout_until", 0)
        rem = int(lock_until - now())
        return rem if rem > 0 else 0

    def setup_admin(self, email, password):
        email_clean = email.strip().lower()
        if email_clean != DESIGNATED_ADMIN_EMAIL.lower():
            return False, f"Only the designated administrator email ({DESIGNATED_ADMIN_EMAIL}) is authorized."
        if not strong_pw(password):
            return False, "Password must be at least 8 characters and contain at least one letter and one number."
        salt, h = hash_pw(password)
        self.admin.update({
            "email": email_clean,
            "hash": h,
            "salt": salt,
            "created_at": now(),
            "last_login": now(),
            "failed_attempts": 0,
            "lockout_until": 0
        })
        session = AdminSession(email_clean)
        self.log_admin_action(session, "ADMIN_SETUP", "system", email_clean, "Initial administrator account configured.")
        self.save()
        return True, session

    def login_admin(self, email, password):
        email_clean = email.strip().lower()
        rem_lock = self.get_admin_lockout_remaining()
        if rem_lock > 0:
            m, s = divmod(rem_lock, 60)
            return False, f"Admin portal is locked due to multiple failed attempts. Try again in {m}m {s}s.", None
        
        if not self.is_admin_configured():
            return False, "Administrator account has not been set up yet. Please complete initial setup.", None

        if email_clean != DESIGNATED_ADMIN_EMAIL.lower():
            self.admin["failed_attempts"] = self.admin.get("failed_attempts", 0) + 1
            if self.admin["failed_attempts"] >= 5:
                self.admin["lockout_until"] = now() + 300
            self.save()
            return False, "Unauthorized administrator identity. Access denied.", None

        stored_hash = self.admin.get("hash")
        stored_salt = self.admin.get("salt")
        if not stored_hash or not stored_salt:
            return False, "Admin credentials record missing.", None

        computed_hash = hash_pw(password, stored_salt)[1]
        if not hmac.compare_digest(computed_hash, stored_hash):
            self.admin["failed_attempts"] = self.admin.get("failed_attempts", 0) + 1
            rem_tries = max(0, 5 - self.admin["failed_attempts"])
            if self.admin["failed_attempts"] >= 5:
                self.admin["lockout_until"] = now() + 300
                self.save()
                return False, "Invalid administrator credentials. Portal locked for 5 minutes.", None
            self.save()
            return False, f"Invalid administrator credentials. {rem_tries} attempt(s) remaining before lockout.", None

        # Successful login
        self.admin["failed_attempts"] = 0
        self.admin["lockout_until"] = 0
        self.admin["last_login"] = now()
        session = AdminSession(email_clean)
        self.log_admin_action(session, "ADMIN_LOGIN", "system", email_clean, "Administrator successfully authenticated.")
        self.save()
        return True, "Login successful", session

    def change_admin_password(self, session, old_password, new_password):
        session.verify("Change Password")
        if not hmac.compare_digest(hash_pw(old_password, self.admin["salt"])[1], self.admin["hash"]):
            return False, "Current administrator password is incorrect."
        if not strong_pw(new_password):
            return False, "New password must be at least 8 characters with a letter and number."
        salt, h = hash_pw(new_password)
        self.admin["salt"] = salt
        self.admin["hash"] = h
        self.log_admin_action(session, "PASSWORD_CHANGE", "admin", session.email, "Administrator password was changed.")
        self.save()
        return True, "Admin password successfully updated."

    # ---- admin audit logging & undo (DoublyLinkedList + Stack)
    def log_admin_action(self, session, action, target_type, target_id, details, undo_info=None):
        session.verify("Log Action")
        entry = {
            "id": uuid.uuid4().hex[:12],
            "admin": session.email,
            "action": action,
            "target_type": target_type,
            "target_id": str(target_id),
            "details": details,
            "ts": now()
        }
        self.admin_logs.push_front(entry)    # O(1) DoublyLinkedList insert
        if undo_info:
            self.admin_undo_stack.push(undo_info) # O(1) Stack push
        self.save()
        return entry

    def undo_last_admin_action(self, session):
        session.verify("Undo Action")
        if self.admin_undo_stack.empty():
            return False, "No moderation action available to undo."
        
        item = self.admin_undo_stack.pop()
        action_type = item.get("type")

        if action_type == "delete_post":
            p = item["post"]
            self.nodes[p["id"]] = self.feed.insert_sorted_desc(p, key=lambda x: x["ts"])
            for c in item.get("comments", []): self.comments[c["id"]] = c
            self.rebuild_indexes()
            self.log_admin_action(session, "UNDO_POST_DELETE", "post", p["id"], f"Restored post by @{p['by']}")
            self.save()
            return True, f"Restored post by @{p['by']}."

        elif action_type == "suspend_user":
            un = item["username"]
            if un in self.users:
                self.users[un]["status"] = "active"
                self.users[un]["suspension_reason"] = ""
                self.log_admin_action(session, "UNDO_SUSPEND", "user", un, f"Reactivated suspended account @{un}")
                self.save()
                return True, f"Reactivated account @{un}."

        elif action_type == "resolve_report":
            rid = item["report_id"]
            for r in self.reports:
                if r["id"] == rid:
                    r["status"] = item.get("prev_status", "Pending")
                    r["resolution_note"] = ""
                    r["resolved_at"] = None
                    self.pending_reports_queue.enqueue(r)
                    self.log_admin_action(session, "UNDO_REPORT_RESOLVE", "report", rid, f"Reopened report #{rid}")
                    self.save()
                    return True, f"Reopened report #{rid}."

        elif action_type == "verify_user":
            un = item["username"]
            if un in self.users:
                self.users[un]["verified"] = item.get("prev_verified", False)
                self.save()
                return True, f"Reverted verification status for @{un}."

        return False, f"Cannot undo action of type {action_type}."

    # ---- student management (admin)
    def suspend_user(self, session, username, reason):
        session.verify("Suspend Student")
        u = self.users.get(username)
        if not u: return False, "Student not found."
        if u.get("status") == "suspended": return False, "Account is already suspended."
        u["status"] = "suspended"
        u["suspension_reason"] = reason or "Administrative suspension for community violation."
        undo_data = {"type": "suspend_user", "username": username}
        self.log_admin_action(session, "SUSPEND_USER", "user", username, f"Suspended account. Reason: {u['suspension_reason']}", undo_data)
        self.notify(username, f"⚠️ Your account was suspended by administrator: {u['suspension_reason']}")
        self.save()
        return True, f"Account @{username} suspended."

    def reactivate_user(self, session, username):
        session.verify("Reactivate Student")
        u = self.users.get(username)
        if not u: return False, "Student not found."
        u["status"] = "active"
        u["suspension_reason"] = ""
        self.log_admin_action(session, "REACTIVATE_USER", "user", username, "Account reactivated by administrator.")
        self.notify(username, "Your account has been reactivated by the administrator.")
        self.save()
        return True, f"Account @{username} reactivated."

    def set_user_verified(self, session, username, is_verified=True):
        session.verify("Verify Student")
        u = self.users.get(username)
        if not u: return False, "Student not found."
        prev = u.get("verified", False)
        u["verified"] = is_verified
        undo_data = {"type": "verify_user", "username": username, "prev_verified": prev}
        action = "VERIFY_USER" if is_verified else "UNVERIFY_USER"
        self.log_admin_action(session, action, "user", username, f"Verification set to {is_verified}", undo_data)
        self.notify(username, "Congratulations! Your student account has been verified ✓" if is_verified else "Your account verification status was updated.")
        self.save()
        return True, f"Account @{username} verification set to {is_verified}."

    def admin_delete_user(self, session, username):
        session.verify("Delete Student")
        if username not in self.users: return False, "Student not found."
        name = self.users[username]["name"]
        self.delete_account(username)
        self.log_admin_action(session, "DELETE_USER", "user", username, f"Permanently deleted student account {name} (@{username}).")
        return True, f"Student account @{username} deleted successfully."

    # ---- post moderation (admin)
    def admin_delete_post(self, session, pid, reason="Inappropriate content"):
        session.verify("Delete Post")
        p = self.get_post(pid)
        if not p: return False, "Post not found."
        author = p["by"]
        self.feed.remove(self.nodes.pop(pid))
        cs = [c for c in self.comments.values() if c["post"] == pid]
        for c in cs: del self.comments[c["id"]]
        undo_data = {"type": "delete_post", "post": p, "comments": cs}
        self.log_admin_action(session, "DELETE_POST", "post", pid, f"Deleted post by @{author}. Reason: {reason}", undo_data)
        self.notify(author, f"Your post was removed by administrator for violating guidelines: {reason}")
        self.rebuild_indexes()
        self.save()
        return True, f"Post {pid} deleted."

    def admin_delete_comment(self, session, cid, reason="Inappropriate comment"):
        session.verify("Delete Comment")
        c = self.comments.get(cid)
        if not c: return False, "Comment not found."
        by = c["by"]
        self.delete_comment(cid)
        self.log_admin_action(session, "DELETE_COMMENT", "comment", cid, f"Deleted comment by @{by}. Reason: {reason}")
        self.notify(by, f"Your comment was removed by administrator: {reason}")
        self.save()
        return True, f"Comment {cid} deleted."

    # ---- reports & complaints management (Queue)
    def submit_report(self, reporter, target_type, target_id, reason, details=""):
        rep = {
            "id": uuid.uuid4().hex[:10],
            "reporter": reporter,
            "target_type": target_type,     # 'post', 'comment', 'user'
            "target_id": str(target_id),
            "reason": reason,
            "details": details or "",
            "status": "Pending",            # 'Pending', 'Under Review', 'Resolved', 'Dismissed'
            "ts": now(),
            "resolution_note": "",
            "resolved_at": None
        }
        self.reports.append(rep)
        self.pending_reports_queue.enqueue(rep) # FIFO Queue
        self.save()
        return rep

    def update_report_status(self, session, report_id, new_status, note=""):
        session.verify("Update Report")
        target = next((r for r in self.reports if r["id"] == report_id), None)
        if not target: return False, "Report not found."
        prev_status = target.get("status", "Pending")
        target["status"] = new_status
        target["resolution_note"] = note
        if new_status in ("Resolved", "Dismissed"):
            target["resolved_at"] = now()
            self.pending_reports_queue.remove_where(lambda r: r["id"] == report_id)
        undo_data = {"type": "resolve_report", "report_id": report_id, "prev_status": prev_status}
        self.log_admin_action(session, f"REPORT_{new_status.upper()}", "report", report_id, f"Report #{report_id} marked as {new_status}. Note: {note}", undo_data)
        self.save()
        return True, f"Report #{report_id} marked as {new_status}."

    def warn_user(self, session, username, warning_message, report_id=None):
        session.verify("Warn User")
        u = self.users.get(username)
        if not u: return False, "Student not found."
        u["warned"] = True
        u["warn_count"] = u.get("warn_count", 0) + 1
        msg = f"⚠️ OFFICIAL CAMPUS WARNING: {warning_message}"
        self.notify(username, msg)
        self.log_admin_action(session, "WARN_USER", "user", username, f"Issued warning #{u['warn_count']}: {warning_message}")
        if report_id:
            self.update_report_status(session, report_id, "Resolved", f"Issued formal warning to @{username}")
        self.save()
        return True, f"Warning issued to @{username} (Total warnings: {u['warn_count']})."

    # ---- departments & courses
    def add_department(self, session, name):
        session.verify("Add Department")
        clean_name = name.strip()
        if not clean_name: return False, "Department name cannot be empty."
        if clean_name in self.departments: return False, "Department already exists."
        self.departments.append(clean_name)
        self.log_admin_action(session, "ADD_DEPARTMENT", "department", clean_name, f"Added department: {clean_name}")
        self.save()
        return True, f"Department '{clean_name}' added."

    def edit_department(self, session, old_name, new_name):
        session.verify("Edit Department")
        old_name, new_name = old_name.strip(), new_name.strip()
        if not new_name: return False, "New name cannot be empty."
        if old_name not in self.departments: return False, "Department not found."
        idx = self.departments.index(old_name)
        self.departments[idx] = new_name
        # Update enrolled students
        updated_count = 0
        for u in self.users.values():
            if u.get("prog") == old_name:
                u["prog"] = new_name
                updated_count += 1
        self.log_admin_action(session, "EDIT_DEPARTMENT", "department", new_name, f"Renamed {old_name} -> {new_name} ({updated_count} students updated)")
        self.save()
        return True, f"Department renamed. {updated_count} student records updated."

    def delete_department(self, session, name):
        session.verify("Delete Department")
        name = name.strip()
        if name not in self.departments: return False, "Department not found."
        enrolled = sum(1 for u in self.users.values() if u.get("prog") == name)
        if enrolled > 0:
            return False, f"Cannot delete '{name}': {enrolled} students are actively enrolled in this programme."
        self.departments.remove(name)
        self.log_admin_action(session, "DELETE_DEPARTMENT", "department", name, f"Removed department {name}")
        self.save()
        return True, f"Department '{name}' removed."

    # ---- announcements
    def create_announcement(self, session, title, content, priority="Normal", dept="All", year="All"):
        session.verify("Create Announcement")
        title_clean = title.strip()
        content_clean = content.strip()
        if not title_clean or not content_clean: return False, "Title and content are required."
        
        ann = {
            "id": uuid.uuid4().hex[:10],
            "title": title_clean,
            "content": content_clean,
            "priority": priority,          # 'Normal', 'Important', 'Urgent'
            "dept": dept,
            "year": year,
            "ts": now(),
            "by": session.email
        }
        self.announcements.push_front(ann) # O(1) DoublyLinkedList insert
        
        # Dispatch notifications to targeted students
        dispatch_count = 0
        for un, u in self.users.items():
            dept_match = (dept == "All" or u.get("prog") == dept)
            year_match = (year == "All" or u.get("year") == year)
            if dept_match and year_match:
                self.notify(un, f"📢 [{priority.upper()}] {title_clean}: {snip(content_clean, 70)}")
                dispatch_count += 1
                
        self.log_admin_action(session, "CREATE_ANNOUNCEMENT", "announcement", ann["id"], f"Published announcement '{title_clean}' to {dispatch_count} students ({priority})")
        self.save()
        return True, ann

    def delete_announcement(self, session, ann_id):
        session.verify("Delete Announcement")
        target_node = None
        cur = self.announcements.head
        while cur:
            if cur.val.get("id") == ann_id:
                target_node = cur
                break
            cur = cur.next
        if not target_node: return False, "Announcement not found."
        title = target_node.val.get("title", "")
        self.announcements.remove(target_node) # O(1) DoublyLinkedList remove
        self.log_admin_action(session, "DELETE_ANNOUNCEMENT", "announcement", ann_id, f"Deleted announcement '{title}'")
        self.save()
        return True, "Announcement deleted."

    def get_active_announcements_for_user(self, username):
        u = self.users.get(username)
        if not u: return []
        prog, yr = u.get("prog"), u.get("year")
        out = []
        for ann in self.announcements:
            dept_match = (ann.get("dept") in ("All", prog))
            year_match = (ann.get("year") in ("All", yr))
            if dept_match and year_match:
                out.append(ann)
        return out

    # ---- graph & bfs shortest path algorithms
    def bfs_shortest_path(self, start, target):
        """Finds shortest connection path between two students using Breadth-First Search (BFS).
        Returns: (path: list of usernames, distance: int, explanation: str).
        Time complexity: O(V + E) where V = total students, E = total connections."""
        if start not in self.users or target not in self.users:
            return None, -1, "One or both selected students do not exist."
        if start == target:
            return [start], 0, "Same student selected."
        
        visited = {start}
        queue = deque([(start, [start])])
        
        while queue:
            current, path = queue.popleft()
            for neighbor in sorted(self.conn.get(current, set())):
                if neighbor == target:
                    full_path = path + [target]
                    hops = len(full_path) - 1
                    explanation = f"Shortest path found via {hops} degree{'s' if hops > 1 else ''} of connection."
                    return full_path, hops, explanation
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))
                    
        return None, -1, "No connection path exists. Students belong to disjoint campus network components."

    def graph_network_metrics(self):
        """Analyzes graph topology, degrees, components, and hubs."""
        total_students = len(self.users)
        if total_students == 0:
            return {"nodes": 0, "edges": 0, "avg_degree": 0, "isolated": 0, "components": 0, "hubs": []}
            
        edge_set = set()
        degree_map = {}
        for u in self.users:
            deg = len(self.conn.get(u, set()))
            degree_map[u] = deg
            for v in self.conn.get(u, set()):
                edge_set.add(frozenset((u, v)))
                
        total_edges = len(edge_set)
        avg_degree = round((2 * total_edges) / total_students, 2)
        isolated = sum(1 for d in degree_map.values() if d == 0)
        
        # Connected components via BFS traversal
        visited = set()
        components_count = 0
        for u in self.users:
            if u not in visited:
                components_count += 1
                q = deque([u])
                visited.add(u)
                while q:
                    curr = q.popleft()
                    for nb in self.conn.get(curr, set()):
                        if nb not in visited:
                            visited.add(nb); q.append(nb)
                            
        # Campus hubs (top degree centrality)
        hubs = sorted(degree_map.items(), key=lambda x: x[1], reverse=True)[:6]
        hubs_data = [{"username": u, "name": self.users[u]["name"], "degree": d} for u, d in hubs]
        
        return {
            "nodes": total_students,
            "edges": total_edges,
            "avg_degree": avg_degree,
            "isolated": isolated,
            "components": components_count,
            "hubs": hubs_data
        }

    # ---- activity monitoring & aggregate statistics
    def get_activity_summary(self):
        """Computes live application statistics."""
        total_students = len(self.users)
        active_students = sum(1 for u in self.users.values() if u.get("status") == "active")
        suspended_students = sum(1 for u in self.users.values() if u.get("status") == "suspended")
        verified_students = sum(1 for u in self.users.values() if u.get("verified"))
        total_posts = len(self.feed)
        total_comments = len(self.comments)
        total_connections = sum(len(conns) for conns in self.conn.values()) // 2
        pending_reports = len(self.pending_reports_queue)
        total_announcements = len(self.announcements)

        return {
            "total_students": total_students,
            "active_students": active_students,
            "suspended_students": suspended_students,
            "verified_students": verified_students,
            "total_posts": total_posts,
            "total_comments": total_comments,
            "total_connections": total_connections,
            "pending_reports": pending_reports,
            "total_announcements": total_announcements
        }

    def get_registration_timeline(self, days=7):
        """Returns registration counts grouped by date."""
        counts = {}
        for i in range(days - 1, -1, -1):
            day_ts = now() - (i * 86400)
            key = time.strftime("%d %b", time.localtime(day_ts))
            counts[key] = 0
        for u in self.users.values():
            ts = u.get("ts", 0)
            key = time.strftime("%d %b", time.localtime(ts))
            if key in counts:
                counts[key] += 1
        return list(counts.items())

    def get_post_activity_timeline(self, days=7):
        """Returns post creation counts grouped by date."""
        counts = {}
        for i in range(days - 1, -1, -1):
            day_ts = now() - (i * 86400)
            key = time.strftime("%d %b", time.localtime(day_ts))
            counts[key] = 0
        for p in self.feed:
            ts = p.get("ts", 0)
            key = time.strftime("%d %b", time.localtime(ts))
            if key in counts:
                counts[key] += 1
        return list(counts.items())

    def get_aggregate_message_stats(self):
        """Aggregate messaging statistics. PRIVACY RULE: No private message content is exposed."""
        total_msgs = len(self.msgs)
        today_start = now() - (now() % 86400)
        msgs_today = sum(1 for m in self.msgs.values() if m.get("ts", 0) >= today_start)
        active_pairs = len(self.chats)
        avg_per_student = round(total_msgs / max(1, len(self.users)), 1)
        return {
            "total_messages": total_msgs,
            "messages_today": msgs_today,
            "active_conversations": active_pairs,
            "avg_per_student": avg_per_student
        }

    def get_most_active_students(self, limit=5):
        """Ranks students by total engagement (posts + comments + connections)."""
        scores = {}
        for u in self.users:
            scores[u] = len(self.conn.get(u, set()))
        for p in self.feed:
            by = p.get("by")
            if by in scores: scores[by] += 3  # Posts weighted 3
        for c in self.comments.values():
            by = c.get("by")
            if by in scores: scores[by] += 1  # Comments weighted 1
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:limit]
        return [(u, self.users[u]["name"], score) for u, score in ranked if u in self.users]

    def get_most_popular_posts(self, limit=5):
        """Ranks posts by like count + comment count."""
        posts_ranked = sorted(self.feed, key=lambda p: len(p.get("likes", [])) + len(self.comments_of(p["id"])), reverse=True)[:limit]
        return posts_ranked

# ============================================================ DEMO SEEDING
def seed_demo(s):
    people = [("Aarav", "Sharma", "B.Tech", "3rd year"), ("Diya", "Rao", "B.Tech", "3rd year"),
              ("Kabir", "Mehta", "B.Sc", "2nd year"), ("Meera", "Kulkarni", "MBA", "1st year"),
              ("Rohan", "Patil", "B.Tech", "4th year"), ("Ananya", "Shetty", "B.A.", "2nd year")]
    for f, l, pr, yr in people:
        un = s.add_user(f, l, f.lower() + "_" + l.lower(), f"{f.lower()}@example.com", pr, yr, "Demo1234")
    # Verify a couple students for demonstration
    if "aarav_sharma" in s.users: s.users["aarav_sharma"]["verified"] = True
    if "diya_rao" in s.users: s.users["diya_rao"]["verified"] = True

    for a, b in [("aarav_sharma", "diya_rao"), ("aarav_sharma", "kabir_mehta"), ("diya_rao", "meera_kulkarni"),
                 ("kabir_mehta", "meera_kulkarni"), ("kabir_mehta", "rohan_patil"), ("meera_kulkarni", "ananya_shetty")]:
        s.conn.setdefault(a, set()).add(b)
        s.conn.setdefault(b, set()).add(a)

    s.add_post("diya_rao", "Half-baked idea: a #bus tracker for campus shuttles. Who wants to sketch it with me, @aarav_sharma?")
    s.add_post("kabir_mehta", "Two-line thought: statistics homework is just stories with numbers. #probability")
    p = s.add_post("meera_kulkarni", "Quick sketch of a #startup pitch for the hostel mess app. Feedback welcome!")
    s.add_post("rohan_patil", "Mechanics lab notes are up. Messy but useful. #mechanics #labs")
    if p:
        s.add_comment(p["id"], "kabir_mehta", "Love this, count me in!")
    s.send_message("diya_rao", "aarav_sharma", "Hey! Saw you like the bus tracker idea.")

    # Seed an announcement
    mock_session = AdminSession(DESIGNATED_ADMIN_EMAIL)
    s.create_announcement(mock_session, "Welcome to Semester 2", "Orientation for all students begins Monday at the Main Auditorium.", "Important", "All", "All")
    s.save()


# ============================================================ COMMON WIDGETS
def lbl(parent, text="", fg=TEXT, font=F, bg=None, **kw):
    return tk.Label(parent, text=text, fg=fg, font=font, bg=bg or parent.cget("bg"), **kw)


class FlatButton(tk.Label):
    def __init__(self, parent, text, command, bg=BLUE, fg="white", font=FB, padx=14, pady=6):
        super().__init__(parent, text=text, bg=bg, fg=fg, font=font, padx=padx, pady=pady, cursor="hand2")
        self.cmd = command; self._bg = bg
        self.bind("<Button-1>", lambda e: self.cmd())
        self.bind("<Enter>", lambda e: self.config(bg=shade(self._bg, -14)))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))


def mkbtn(parent, text, cmd, kind="primary"):
    if kind == "primary": return FlatButton(parent, text, cmd, bg=BLUE)
    if kind == "danger": return FlatButton(parent, text, cmd, bg=CARD, fg=RED)
    return FlatButton(parent, text, cmd, bg=SOFT, fg=TEXT)


def bind_click(w, cmd):
    w.bind("<Button-1>", lambda e: cmd()); w.config(cursor="hand2")
    for c in w.winfo_children():
        if not isinstance(c, FlatButton): bind_click(c, cmd)


class ScrollFrame(tk.Frame):
    def __init__(self, parent, bg=BG):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        bar = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.win = self.canvas.create_window((0, 0), window=self.inner, anchor="n")
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y"); self.canvas.pack(side="left", fill="both", expand=True)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._resize)
    def _resize(self, e):
        self.canvas.itemconfigure(self.win, width=min(e.width - 12, 640))
        self.canvas.coords(self.win, e.width // 2, 0)


class Picker(tk.Toplevel):
    """Small pop-up with two tabs: Emoji (paged with CircularLinkedList) and Stickers."""
    def __init__(self, main, anchor, entry, on_sticker):
        super().__init__(main.app)
        self.main, self.entry, self.on_sticker = main, entry, on_sticker
        self.title("Emoji & stickers"); self.configure(bg=CARD, padx=10, pady=8)
        self.resizable(False, False); self.transient(main.app)
        self.cats = CircularLinkedList(EMOJI_SETS)
        top = tk.Frame(self, bg=CARD); top.pack(fill="x")
        FlatButton(top, "Emoji", lambda: self.show("emoji"), bg=SOFT, fg=TEXT).pack(side="left")
        FlatButton(top, "Stickers", lambda: self.show("stickers"), bg=SOFT, fg=TEXT).pack(side="left", padx=6)
        FlatButton(top, "Close", main.close_picker, bg=CARD, fg=MUTED).pack(side="right")
        self.body = tk.Frame(self, bg=CARD); self.body.pack(pady=(8, 0))
        self.show("emoji"); self.update_idletasks()
        x, y = anchor.winfo_rootx(), anchor.winfo_rooty() - self.winfo_reqheight() - 6
        self.geometry(f"+{max(0, x)}+{max(0, y)}")

    def show(self, mode):
        for w in self.body.winfo_children(): w.destroy()
        g = tk.Frame(self.body, bg=CARD)
        if mode == "stickers":
            g.pack()
            for i, (sid, _label, _fn) in enumerate(STICKERS):
                cv = tk.Canvas(g, width=64, height=64, bg=CARD, highlightthickness=0, cursor="hand2")
                draw_sticker(cv, sid, 64); cv.grid(row=i // 5, column=i % 5, padx=3, pady=3)
                cv.bind("<Button-1>", lambda e, s=sid: self.pick_sticker(s))
            return
        name, chars = self.cats.current()
        nav = tk.Frame(self.body, bg=CARD); nav.pack(fill="x", pady=(0, 6))
        FlatButton(nav, "◀", lambda: (self.cats.prev(), self.show("emoji")), bg=SOFT, fg=TEXT, padx=8, pady=2).pack(side="left")
        FlatButton(nav, "▶", lambda: (self.cats.next(), self.show("emoji")), bg=SOFT, fg=TEXT, padx=8, pady=2).pack(side="right")
        lbl(nav, name, font=FB).pack(side="left", expand=True)
        g.pack()
        for i, ch in enumerate(chars):
            l = tk.Label(g, text=ch, font=EMOJI_FONT, bg=CARD, cursor="hand2", width=2)
            l.grid(row=i // 8, column=i % 8); l.bind("<Button-1>", lambda e, c=ch: self.add(c))

    def add(self, ch):
        try:
            if self.entry.winfo_exists(): self.entry.insert("insert", ch)
            else: self.main.close_picker()
        except tk.TclError: self.main.close_picker()

    def pick_sticker(self, sid):
        cb = self.on_sticker; self.main.close_picker(); cb(sid)


# ============================================================ REPORT DIALOG (STUDENT REPORTING)
class ReportDialog(tk.Toplevel):
    """Allows students to submit reports for inappropriate content, abusive comments, harassment, or fake accounts."""
    REASONS = [
        "Inappropriate Content",
        "Harassment / Bullying",
        "Spam / Misleading Content",
        "Abusive Comment",
        "Fake Account / Impersonation",
        "Other Community Violation"
    ]

    def __init__(self, main, target_type, target_id, target_label):
        super().__init__(main.app)
        self.main, self.store, self.reporter = main, main.s, main.me
        self.target_type, self.target_id = target_type, target_id
        self.title("Submit Report")
        self.configure(bg=CARD, padx=22, pady=18)
        self.resizable(False, False)
        self.transient(main.app)

        lbl(self, f"Report {target_type.capitalize()}", font=("Helvetica", 14, "bold"), fg=RED).pack(anchor="w")
        lbl(self, f"Target: {target_label}", font=FB, fg=TEXT).pack(anchor="w", pady=(2, 8))
        lbl(self, "Reports are submitted confidentially to the campus administrator for review.", fg=MUTED, font=FS, wraplength=380, justify="left").pack(anchor="w", pady=(0, 10))

        lbl(self, "Select Reason:", font=FB).pack(anchor="w", pady=(6, 2))
        self.v_reason = tk.StringVar(value=self.REASONS[0])
        ttk.Combobox(self, textvariable=self.v_reason, values=self.REASONS, state="readonly", width=38).pack(fill="x", ipady=3)

        lbl(self, "Additional Details (Optional):", font=FB).pack(anchor="w", pady=(10, 2))
        self.txt = tk.Text(self, height=4, width=42, relief="flat", bg=BG, font=F, highlightthickness=1, highlightbackground=LINE)
        self.txt.pack(fill="x", pady=4)

        row = tk.Frame(self, bg=CARD); row.pack(fill="x", pady=(12, 0))
        FlatButton(row, "Submit Report", self.submit, bg=RED).pack(side="left")
        FlatButton(row, "Cancel", self.destroy, bg=SOFT, fg=TEXT).pack(side="left", padx=8)

    def submit(self):
        reason = self.v_reason.get()
        details = self.txt.get("1.0", "end").strip()
        self.store.submit_report(self.reporter, self.target_type, self.target_id, reason, details)
        self.destroy()
        self.main.toast("Report submitted to campus administrator. Thank you.")


# ============================================================ AUTH SCREEN (STUDENT LOGIN & SIGNUP)
class AuthScreen(tk.Frame):
    STOPS = [(0x51, 0x5B, 0xD4), (0x81, 0x34, 0xAF), (0xDD, 0x2A, 0x7B), (0xF5, 0x85, 0x29)]

    def __init__(self, app):
        super().__init__(app)
        self.app = app; self.s = app.store; self.mode = "login"; self.pending = None; self.st = None
        self.cv = tk.Canvas(self, highlightthickness=0, bd=0); self.cv.pack(fill="both", expand=True)
        self.card = tk.Frame(self.cv, bg=CARD, padx=34, pady=22)
        self.win = self.cv.create_window(0, 0, window=self.card, anchor="center")
        self.cv.bind("<Configure>", self._paint)
        self.build()

    def _paint(self, e):
        self.cv.delete("bg"); n = len(self.STOPS) - 1
        for y in range(0, e.height, 3):
            t = y / max(1, e.height) * n; i = min(int(t), n - 1); f = t - i
            c = tuple(int(self.STOPS[i][k] + (self.STOPS[i + 1][k] - self.STOPS[i][k]) * f) for k in range(3))
            col = "#%02x%02x%02x" % c
            self.cv.create_rectangle(0, y, e.width, y + 3, fill=col, outline=col, tags="bg")
        self.cv.tag_lower("bg"); self.cv.coords(self.win, e.width // 2, e.height // 2)

    def say(self, text, ok=False):
        try:
            if self.st and self.st.winfo_exists(): self.st.config(text=text, fg=GREEN if ok else RED)
        except tk.TclError: pass

    def field(self, parent, label, show=None):
        lbl(parent, label, fg=MUTED, font=FS).pack(anchor="w", pady=(8, 2))
        e = tk.Entry(parent, show=show or "", relief="flat", bg=BG, fg=TEXT, font=F, insertbackground=TEXT,
                     highlightthickness=1, highlightbackground=LINE, highlightcolor=BLUE)
        e.pack(fill="x", ipady=6); return e

    def pwfield(self, parent, label="Password"):
        e = self.field(parent, label, show="•"); v = tk.BooleanVar()
        tk.Checkbutton(parent, text="Show password", variable=v, bg=CARD, activebackground=CARD, fg=MUTED, font=FS,
                       command=lambda: e.config(show="" if v.get() else "•")).pack(anchor="w")
        return e

    def go(self, mode, clear=True):
        self.mode = mode
        if clear: self.pending = None
        self.build()

    def build(self):
        for w in self.card.winfo_children(): w.destroy()
        c = self.card
        lbl(c, "Inlink", fg=PINK, font=FH).pack()
        lbl(c, "Share messy ideas. Spark collaborations.", fg=MUTED).pack(pady=(0, 10))
        if self.mode in ("login", "signup"):
            t = tk.Frame(c, bg=CARD); t.pack(fill="x", pady=(0, 6))
            for key, text in (("login", "Log in"), ("signup", "Sign up")):
                on = self.mode == key
                b = tk.Label(t, text=text, font=FB, bg=CARD, fg=TEXT if on else MUTED, pady=8, cursor="hand2",
                             highlightthickness=0)
                b.pack(side="left", expand=True, fill="x")
                b.bind("<Button-1>", lambda e, k=key: self.go(k))
            bar = tk.Frame(c, bg=LINE, height=2); bar.pack(fill="x")
            tk.Frame(bar, bg=PINK if self.mode == "login" else LINE, height=2, width=1).place(relx=0, rely=0, relwidth=.5, relheight=1)
            tk.Frame(bar, bg=PINK if self.mode == "signup" else LINE, height=2, width=1).place(relx=.5, rely=0, relwidth=.5, relheight=1)
        getattr(self, "b_" + self.mode)()

    def status(self):
        self.st = tk.Label(self.card, text="", bg=CARD, font=FS, wraplength=330, justify="left")
        self.st.pack(fill="x", pady=(10, 0))

    def email_link(self):
        es = lbl(self.card, "Email settings", fg=MUTED, font=FS, cursor="hand2"); es.pack(pady=(6, 0))
        es.bind("<Button-1>", lambda e: EmailSettings(self.app))

    # ---- login
    def b_login(self):
        c = self.card
        self.e_user = self.field(c, "Username or email"); self.e_pw = self.pwfield(c)
        link = lbl(c, "Forgot password?", fg=BLUE, font=FS, cursor="hand2"); link.pack(anchor="e")
        link.bind("<Button-1>", lambda e: self.go("forgot"))
        FlatButton(c, "Log in", self.do_login, pady=9).pack(fill="x", pady=(12, 0))
        self.status()
        self.email_link()
        if not email_ready(): self.say("Sign-up and password reset need email set up first: click 'Email settings' below.")
        for e in (self.e_user, self.e_pw): e.bind("<Return>", lambda ev: self.do_login())
        self.e_user.focus_set()

    def do_login(self):
        ident, pw = self.e_user.get().strip(), self.e_pw.get()
        if not ident or not pw: return self.say("Enter your username and password.")
        u = self.s.find_user(ident)
        if not u or not self.s.check_password(u, pw): return self.say("Username or password is incorrect.")
        
        # Check Account Suspension
        user_data = self.s.users.get(u, {})
        if user_data.get("status") == "suspended":
            reason = user_data.get("suspension_reason", "Violation of campus community guidelines.")
            messagebox.showerror("Account Suspended", f"Your account (@{u}) has been suspended by the campus administrator.\n\nReason: {reason}\n\nPlease contact administrator: {DESIGNATED_ADMIN_EMAIL}")
            return self.say("Account is suspended. Access denied.")

        self.app.show_main(u)

    # ---- sign up
    def b_signup(self):
        c = self.card
        row = tk.Frame(c, bg=CARD); row.pack(fill="x")
        a = tk.Frame(row, bg=CARD); a.pack(side="left", expand=True, fill="x", padx=(0, 6))
        b = tk.Frame(row, bg=CARD); b.pack(side="left", expand=True, fill="x")
        self.e_first = self.field(a, "First name"); self.e_last = self.field(b, "Last name")
        self.e_un = self.field(c, "Username (letters, numbers, _)")
        self.e_em = self.field(c, "Gmail / email")
        row = tk.Frame(c, bg=CARD); row.pack(fill="x", pady=(8, 0))
        self.v_prog, self.v_year = tk.StringVar(), tk.StringVar()
        progs = self.s.departments if self.s.departments else DEFAULT_PROGRAMMES
        for col, (text, var, vals) in enumerate((("Programme", self.v_prog, progs), ("Year", self.v_year, YEARS))):
            f = tk.Frame(row, bg=CARD); f.pack(side="left", expand=True, fill="x", padx=(0, 6 if col == 0 else 0))
            lbl(f, text, fg=MUTED, font=FS).pack(anchor="w", pady=(0, 2))
            ttk.Combobox(f, textvariable=var, values=vals, state="readonly").pack(fill="x", ipady=3)
        self.e_pw = self.pwfield(c)
        FlatButton(c, "Create account", self.do_signup, pady=9).pack(fill="x", pady=(10, 0))
        self.status(); self.email_link()

    def do_signup(self):
        first, last = self.e_first.get().strip(), self.e_last.get().strip()
        un, em = self.e_un.get().strip().lower(), self.e_em.get().strip().lower()
        prog, yr, pw = self.v_prog.get(), self.v_year.get(), self.e_pw.get()
        if not first or not last: return self.say("Enter your first and last name.")
        if not re.fullmatch(r"[a-z0-9_]{3,20}", un): return self.say("Username: 3-20 letters, numbers or _.")
        if self.s.username_taken(un): return self.say("That username is taken.")
        if not EMAIL_RE.match(em): return self.say("Enter a valid email address.")
        if self.s.email_taken(em): return self.say("That email is already registered.")
        if em == DESIGNATED_ADMIN_EMAIL.lower(): return self.say("This email is reserved for administration.")
        if not prog or not yr: return self.say("Choose your programme and year.")
        if not strong_pw(pw): return self.say("Password: at least 8 characters with a letter and a number.")
        if not email_ready(): return self.say("Email isn't set up yet, so we can't send your code. Click 'Email settings' below.")
        self.pending = {"kind": "signup", "data": (first, last, un, em, prog, yr, pw), "email": em,
                        "code": f"{secrets.randbelow(10**6):06d}", "exp": now() + 600, "tries": 0}
        self.go("verify", clear=False)

    def mail_code(self, subject, what):
        p = self.pending
        if not email_ready():
            return self.say("Email isn't set up yet, so no code can be sent. Click 'Email settings' below.")
        p["sent"] = now()
        self.say("Sending the code to your email…", ok=True)
        body = (f"Your Inlink {what} code is {p['code']}\n\n"
                "It expires in 10 minutes. If you didn't ask for it, you can ignore this email.")
        def done(ok, err):
            if not ok: p["sent"] = 0
            self.say(f"Code sent to {p['email']}. Check your Inbox and Spam folder." if ok else
                     f"Couldn't send the email: {err}. Check 'Email settings', then click Resend code.", ok)
        self.app.send_async(p["email"], subject, body, done)

    def b_verify(self):
        c = self.card; p = self.pending
        lbl(c, "Verify your email", font=("Helvetica", 14, "bold")).pack(pady=(8, 0))
        lbl(c, f"We're emailing a 6-digit code to {p['email']}", fg=MUTED, font=FS, wraplength=330).pack(pady=(2, 6))
        self.e_code = self.field(c, "Enter the 6-digit code")
        FlatButton(c, "Verify and create account", self.do_verify, pady=9).pack(fill="x", pady=(12, 0))
        self.status(); self.mail_code("Your Inlink verification code", "verification")
        row = tk.Frame(c, bg=CARD); row.pack(pady=8)
        for text, cmd in (("Resend code", self.resend), ("Back", lambda: self.go("signup"))):
            l = lbl(row, text, fg=BLUE, font=FS, cursor="hand2"); l.pack(side="left", padx=10)
            l.bind("<Button-1>", lambda e, f=cmd: f())
        self.email_link()
        self.e_code.bind("<Return>", lambda e: self.do_verify()); self.e_code.focus_set()

    def resend(self):
        wait = 30 - (now() - self.pending.get("sent", 0))
        if wait > 0: return self.say(f"Please wait {int(wait) + 1}s before asking for another code.")
        self.pending.update(code=f"{secrets.randbelow(10**6):06d}", exp=now() + 600, tries=0); self.build()

    def check_code(self):
        p = self.pending; code = self.e_code.get().strip()
        if now() > p["exp"]: self.say("That code expired. Click Resend code."); return False
        if p["tries"] >= 5: self.say("Too many wrong attempts. Click Resend code."); return False
        if not hmac.compare_digest(code, p["code"]):
            p["tries"] += 1; self.say("That code is not correct."); return False
        return True

    def do_verify(self):
        if not self.check_code(): return
        first, last, un, em, prog, yr, pw = self.pending["data"]
        self.s.add_user(first, last, un, em, prog, yr, pw)
        self.go("login"); self.say(f"Account created. Log in as {un}.", ok=True)

    def b_forgot(self):
        c = self.card
        lbl(c, "Reset your password", font=("Helvetica", 14, "bold")).pack(pady=(8, 0))
        lbl(c, "Enter your username or email.", fg=MUTED, font=FS).pack()
        self.e_id = self.field(c, "Username or email")
        FlatButton(c, "Send code", self.do_forgot, pady=9).pack(fill="x", pady=(12, 0))
        self.status()
        l = lbl(c, "Back to log in", fg=BLUE, font=FS, cursor="hand2"); l.pack(pady=(10, 0))
        l.bind("<Button-1>", lambda e: self.go("login")); self.e_id.bind("<Return>", lambda e: self.do_forgot())
        self.email_link()

    def do_forgot(self):
        u = self.s.find_user(self.e_id.get())
        if not u: return self.say("No account with that username or email.")
        if not email_ready(): return self.say("Email isn't set up yet, so we can't send a code. Click 'Email settings' below.")
        self.pending = {"kind": "reset", "user": u, "email": self.s.users[u]["email"],
                        "code": f"{secrets.randbelow(10**6):06d}", "exp": now() + 600, "tries": 0}
        self.go("reset", clear=False)

    def b_reset(self):
        c = self.card; p = self.pending
        lbl(c, "Enter the code", font=("Helvetica", 14, "bold")).pack(pady=(8, 0))
        lbl(c, f"We're emailing a 6-digit code to {p['email']}", fg=MUTED, font=FS, wraplength=330).pack(pady=(2, 4))
        self.e_code = self.field(c, "6-digit code"); self.e_new = self.pwfield(c, "New password")
        FlatButton(c, "Reset password", self.do_reset, pady=9).pack(fill="x", pady=(12, 0))
        self.status(); self.mail_code("Your Inlink password reset code", "password reset")
        row = tk.Frame(c, bg=CARD); row.pack(pady=8)
        for text, cmd in (("Resend code", self.resend), ("Back", lambda: self.go("login"))):
            l = lbl(row, text, fg=BLUE, font=FS, cursor="hand2"); l.pack(side="left", padx=10)
            l.bind("<Button-1>", lambda e, f=cmd: f())
        self.email_link()

    def do_reset(self):
        pw = self.e_new.get()
        if not strong_pw(pw): return self.say("Password: at least 8 characters with a letter and a number.")
        if not self.check_code(): return
        self.s.set_password(self.pending["user"], pw)
        self.go("login"); self.say("Password updated. Log in with your new password.", ok=True)


class EmailSettings(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app); self.app = app; self.title("Gmail settings")
        self.configure(bg=CARD, padx=20, pady=16); self.resizable(False, False); self.transient(app)
        cfg = load_config()
        lbl(self, "Gmail account that sends Inlink codes", font=("Helvetica", 13, "bold")).pack(anchor="w")
        lbl(self, "Every verification / reset code is emailed from this Gmail to the user.\n\n"
                  "1. Google Account > Security > turn ON 2-Step Verification\n"
                  "2. Open  myaccount.google.com/apppasswords  and create an App password\n"
                  "3. Paste your Gmail address and the 16-letter App password below\n"
                  "(Your normal Gmail password will NOT work.)",
            fg=MUTED, font=FS, justify="left").pack(anchor="w", pady=8)
        self.g = self._entry("Gmail address", cfg["gmail"]); self.p = self._entry("App password", cfg["app_password"], "•")
        row = tk.Frame(self, bg=CARD); row.pack(fill="x", pady=(12, 0))
        FlatButton(row, "Save", self.save).pack(side="left")
        FlatButton(row, "Save + send test", self.test, bg=SOFT, fg=TEXT).pack(side="left", padx=8)
        self.msg = lbl(self, "", font=FS, wraplength=380, justify="left"); self.msg.pack(anchor="w", pady=(8, 0))

    def _entry(self, label, val, show=""):
        lbl(self, label, fg=MUTED, font=FS).pack(anchor="w", pady=(6, 2))
        e = tk.Entry(self, width=44, show=show, relief="flat", bg=BG, font=F, highlightthickness=1,
                     highlightbackground=LINE, highlightcolor=BLUE)
        e.insert(0, val); e.pack(fill="x", ipady=5); return e

    def save(self):
        save_config(self.g.get().strip(), self.p.get().strip())
        self.msg.config(text="Saved.", fg=GREEN)

    def test(self):
        self.save(); g = self.g.get().strip()
        self.msg.config(text="Sending test email…", fg=MUTED)
        def done(ok, err):
            try: self.msg.config(text="Test email sent. Check your inbox." if ok else f"Failed: {err}", fg=GREEN if ok else RED)
            except tk.TclError: pass
        self.app.send_async(g, "Inlink test", "Gmail is set up correctly.", done)


# ============================================================ MAIN SCREEN (STUDENT WORKSPACE)
class MainScreen(tk.Frame):
    NAV = [("home", "Home"), ("explore", "Explore"), ("search", "Search"), ("requests", "Requests"),
           ("messages", "Messages"), ("alerts", "Alerts"), ("profile", "Profile")]

    def __init__(self, app, me):
        super().__init__(app, bg=BG)
        self.app = app; self.s = app.store; self.me = me
        self.view = ("home", None); self.history = Stack()
        self.open_cm = set(); self.reply_to = {}; self.sugg = None; self.query = ""
        self.sf = None; self.local_refresh = None; self.picker = None
        
        side = tk.Frame(self, bg=CARD, width=200, highlightthickness=1, highlightbackground=LINE)
        side.pack(side="left", fill="y"); side.pack_propagate(False)
        lbl(side, "Inlink", font=("Georgia", 16, "bold italic"), fg=PINK).pack(padx=16, pady=(18, 14), anchor="w")
        self.nav = {}
        for key, text in self.NAV:
            b = tk.Label(side, text=text, anchor="w", bg=CARD, fg=TEXT, font=F, padx=16, pady=10, cursor="hand2")
            b.pack(fill="x"); b.bind("<Button-1>", lambda e, k=key: self.go(k)); self.nav[key] = b
        
        out = FlatButton(side, "Log out", self.logout, bg=CARD, fg=RED)
        out.pack(side="bottom", fill="x", padx=10, pady=12)
        lbl(side, f"@{me}", fg=MUTED, font=FS).pack(side="bottom", pady=(0, 2))
        self.body = tk.Frame(self, bg=BG); self.body.pack(side="left", fill="both", expand=True)
        self.render()

    def logout(self): self.s.save(); self.app.show_auth()

    def delete_account(self):
        s, me = self.s, self.me
        if not messagebox.askyesno("Delete account", "Permanently delete your account?\n\nYour profile, posts, comments, "
                                   "messages and connections will be removed. This cannot be undone.", icon="warning"): return
        pw = simpledialog.askstring("Delete account", "Enter your password to confirm:", show="*", parent=self)
        if pw is None: return
        if not s.check_password(me, pw):
            return messagebox.showerror("Delete account", "Wrong password. Your account was not deleted.")
        s.delete_account(me); self.app.photos.clear(); self.app.show_auth()
        messagebox.showinfo("Account deleted", "Your account has been permanently deleted.")

    def go(self, key, arg=None):
        self.history = Stack(); self.view = (key, arg)
        if key == "explore": self.sugg = None
        self.render()

    def push(self, key, arg=None):
        self.history.push(self.view); self.view = (key, arg); self.render()

    def back(self):
        if len(self.history): self.view = self.history.pop(); self.render()

    def open_profile(self, u):
        if u == self.me: self.go("profile")
        else: self.push("profile", u)

    def refresh(self):
        (self.local_refresh or (lambda: self.render(True)))()

    def close_picker(self):
        if self.picker is not None:
            try: self.picker.destroy()
            except tk.TclError: pass
            self.picker = None

    def open_picker(self, anchor, entry, on_sticker):
        self.close_picker(); self.picker = Picker(self, anchor, entry, on_sticker)

    def open_report_dialog(self, target_type, target_id, target_label):
        ReportDialog(self, target_type, target_id, target_label)

    def sticker(self, parent, sid, size=84):
        cv = tk.Canvas(parent, width=size, height=size, bg=parent.cget("bg"), highlightthickness=0)
        draw_sticker(cv, sid, size); return cv

    def render(self, keep=False):
        self.close_picker()
        pos = self.sf.canvas.yview()[0] if (keep and self.sf) else None
        for w in self.body.winfo_children(): w.destroy()
        self.sf = None; self.local_refresh = None; self.app.scroll = None
        getattr(self, "v_" + self.view[0])(self.view[1])
        self.update_nav()
        if pos is not None and self.sf:
            sf = self.sf
            self.after(30, lambda: sf.winfo_exists() and sf.canvas.yview_moveto(pos))

    def update_nav(self):
        name, arg = self.view
        cur = {"chat": "messages", "settings": "profile"}.get(name, name)
        if name == "profile" and arg not in (None, self.me): cur = None
        counts = {"requests": len(self.s.incoming.get(self.me, ())), "alerts": self.s.unseen(self.me)}
        for key, text in self.NAV:
            n = counts.get(key, 0)
            self.nav[key].config(text=text + (f"   ({n})" if n else ""), bg=SOFT if key == cur else CARD,
                                 font=FB if key == cur else F)

    def header(self, title, actions=()):
        h = tk.Frame(self.body, bg=CARD, highlightthickness=1, highlightbackground=LINE); h.pack(fill="x")
        if len(self.history): FlatButton(h, "← Back", self.back, bg=CARD, fg=BLUE).pack(side="left", padx=6, pady=6)
        lbl(h, title, font=("Helvetica", 14, "bold")).pack(side="left", padx=10, pady=10)
        for text, cmd in actions: FlatButton(h, text, cmd, bg=SOFT, fg=TEXT).pack(side="right", padx=6, pady=6)

    def new_scroll(self, bg=BG):
        self.sf = ScrollFrame(self.body, bg); self.sf.pack(fill="both", expand=True); self.app.scroll = self.sf
        return self.sf.inner

    def card(self, parent):
        c = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE, padx=14, pady=12)
        c.pack(fill="x", pady=7, padx=6); return c

    def empty(self, parent, text): lbl(parent, text, fg=MUTED, pady=26).pack(fill="x")

    def toast(self, text):
        t = tk.Label(self.body, text=text, bg="#262626", fg="white", font=FS, padx=14, pady=8)
        t.place(relx=.5, rely=.97, anchor="s"); self.after(2600, lambda: t.winfo_exists() and t.destroy())

    # ---- shared pieces
    def avatar(self, parent, u, size=40):
        d = self.s.users.get(u, {})
        cv = tk.Canvas(parent, width=size, height=size, highlightthickness=0, bg=parent.cget("bg"))
        ph = self.app.avatar_photo(d["pic"], size) if d.get("pic") else None
        if ph: cv.create_image(size // 2, size // 2, image=ph); cv.image = ph
        else:
            cv.create_oval(1, 1, size - 1, size - 1, fill=user_color(u), outline="")
            cv.create_text(size // 2, size // 2, text=d.get("name", u)[:1].upper(), fill="white",
                           font=("Helvetica", max(9, size // 3), "bold"))
        cv.bind("<Button-1>", lambda e: self.open_profile(u)); cv.config(cursor="hand2")
        return cv

    def name_link(self, parent, u, font=FB):
        frame = tk.Frame(parent, bg=parent.cget("bg"))
        l = lbl(frame, self.s.users[u]["name"], font=font, cursor="hand2")
        l.pack(side="left")
        l.bind("<Button-1>", lambda e: self.open_profile(u))
        if self.s.users[u].get("verified"):
            vb = tk.Label(frame, text=" ✓", fg=BLUE, font=("Helvetica", 10, "bold"), bg=parent.cget("bg"))
            vb.pack(side="left")
        return frame

    def rich(self, parent, text, font=F):
        t = tk.Text(parent, wrap="word", height=max(1, text.count("\n") + 1), width=10, bd=0, relief="flat",
                    bg=parent.cget("bg"), fg=TEXT, font=font, cursor="arrow", highlightthickness=0, padx=0, pady=0)
        pos = 0
        for i, m in enumerate(TOKEN_RE.finditer(text)):
            t.insert("end", text[pos:m.start()])
            tag = f"k{i}"; tok = m.group(0)
            t.insert("end", tok, (tag,)); t.tag_config(tag, foreground=BLUE if tok[0] == "#" else PINK, font=(font[0], font[1], "bold"))
            t.tag_bind(tag, "<Button-1>", lambda e, k=tok: self.token_click(k))
            t.tag_bind(tag, "<Enter>", lambda e: t.config(cursor="hand2"))
            t.tag_bind(tag, "<Leave>", lambda e: t.config(cursor="arrow"))
            pos = m.end()
        t.insert("end", text[pos:]); t.config(state="disabled")
        def fit():
            try:
                n = t.count("1.0", "end-1c", "displaylines")
                t.config(height=max(1, n[0] if n else 1))
            except tk.TclError: pass
        t.after(40, fit); return t

    def token_click(self, tok):
        if tok[0] == "@":
            u = tok[1:].lower()
            if u in self.s.users: self.open_profile(u)
            else: self.toast("No such user.")
        else:
            self.query = tok; self.push("search")

    def conn_actions(self, u):
        s, me = self.s, self.me
        def act(fn, *a):
            def run():
                err = fn(*a)
                if isinstance(err, str): self.toast(err)
                self.refresh()
            return run
        if u in s.conn.get(me, set()):
            def rm():
                if messagebox.askyesno("Remove connection", f"Remove {s.users[u]['name']} from your connections?"):
                    s.disconnect(me, u); self.refresh()
            return [("Connected ✓", rm, "ghost")]
        if s.has_request(me, u): return [("Cancel request", act(s.cancel_request, me, u), "ghost")]
        if s.has_request(u, me): return [("Accept", act(s.accept, me, u), "primary"), ("Reject", act(s.reject, me, u), "danger")]
        return [("Connect", act(s.send_request, me, u), "primary")]

    def person_row(self, parent, u, sub="", extra=()):
        d = self.s.users[u]
        r = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE, padx=12, pady=10)
        r.pack(fill="x", pady=4, padx=6)
        self.avatar(r, u, 44).pack(side="left")
        mid = tk.Frame(r, bg=CARD); mid.pack(side="left", padx=10, fill="x", expand=True)
        self.name_link(mid, u).pack(anchor="w")
        lbl(mid, f"@{u} · {d['prog']}, {d['year']}", fg=MUTED, font=FS).pack(anchor="w")
        if sub: lbl(mid, sub, fg=MUTED, font=FS).pack(anchor="w")
        for text, cmd, kind in list(extra) + self.conn_actions(u)[::-1]:
            mkbtn(r, text, cmd, kind).pack(side="right", padx=3)
        return r

    # ---- announcements banner (Student Home)
    def render_announcements_banner(self, parent):
        anns = self.s.get_active_announcements_for_user(self.me)
        if not anns: return
        for ann in anns[:2]:
            p = ann.get("priority", "Normal")
            border_col = RED if p == "Urgent" else (PINK if p == "Important" else BLUE)
            b = tk.Frame(parent, bg="#FFF9FB" if p == "Urgent" else "#F0F9FF", highlightthickness=1, highlightbackground=border_col, padx=12, pady=10)
            b.pack(fill="x", pady=(0, 8), padx=6)
            top = tk.Frame(b, bg=b.cget("bg")); top.pack(fill="x")
            tk.Label(top, text=f"📢 {p.upper()} CAMPUS ANNOUNCEMENT", fg=border_col, font=("Helvetica", 9, "bold"), bg=b.cget("bg")).pack(side="left")
            lbl(top, ago(ann.get("ts", 0)), fg=MUTED, font=FS, bg=b.cget("bg")).pack(side="right")
            lbl(b, ann.get("title", ""), font=("Helvetica", 11, "bold"), fg=TEXT, bg=b.cget("bg")).pack(anchor="w", pady=(3, 2))
            lbl(b, ann.get("content", ""), fg=TEXT, font=F, wraplength=580, justify="left", bg=b.cget("bg")).pack(anchor="w")

    # ---- composer
    def composer(self, parent):
        c = self.card(parent); pend = []
        lbl(c, "Share a post", font=FB).pack(anchor="w")
        t = tk.Text(c, height=3, width=10, wrap="word", font=F, relief="flat", bg=BG, highlightthickness=1,
                    highlightbackground=LINE, highlightcolor=BLUE, padx=8, pady=6)
        t.pack(fill="x", pady=6)
        lbl(c, "A messy idea, a quick sketch, a two-line thought. Use #hashtags and @mentions.", fg=MUTED, font=FS).pack(anchor="w")
        chips = tk.Frame(c, bg=CARD); chips.pack(fill="x", pady=(6, 0))
        redraw = lambda: self.pending_list(chips, pend, redraw)
        bar = tk.Frame(c, bg=CARD); bar.pack(fill="x", pady=(8, 0))
        only = tk.BooleanVar(value=False)
        def post():
            txt = t.get("1.0", "end").strip()
            if not txt and not pend: return self.toast("Write something or attach a photo, video or file.")
            if len(txt) > 500: return self.toast("Posts are limited to 500 characters.")
            try: atts = [store_media(m) for m in pend]
            except OSError: return self.toast("Couldn't copy an attachment. Is the file still there?")
            self.s.add_post(self.me, txt, atts, vis="conn" if only.get() else "all"); self.render(True)
        FlatButton(bar, "Add photo / video / file", lambda: self.pick_files(pend, redraw), bg=SOFT, fg=TEXT).pack(side="left")
        tk.Checkbutton(bar, text="Connections only", variable=only, bg=CARD, activebackground=CARD, fg=MUTED,
                       font=FS).pack(side="left", padx=10)
        FlatButton(bar, "Post", post).pack(side="right")

    def undo_button(self, parent):
        if len(self.s.trash):
            def undo():
                if self.s.undo_delete(): self.toast("Post restored."); self.render(True)
            FlatButton(parent, f"Undo delete ({len(self.s.trash)})", undo, bg=SOFT, fg=TEXT).pack(anchor="e", padx=6, pady=4)

    # ---- posts
    def post_card(self, parent, p):
        s, me = self.s, self.me; c = self.card(parent)
        head = tk.Frame(c, bg=CARD); head.pack(fill="x")
        self.avatar(head, p["by"], 38).pack(side="left")
        info = tk.Frame(head, bg=CARD); info.pack(side="left", padx=10)
        self.name_link(info, p["by"]).pack(anchor="w")
        d = s.users.get(p["by"], {})
        lbl(info, f"{d.get('prog', '')}, {d.get('year', '')} · {ago(p['ts'])}" + ("  ·  shared a post" if p.get("shared_from") else "")
            + ("  ·  Connections only" if p.get("vis") == "conn" else ""), fg=MUTED, font=FS).pack(anchor="w")
        
        # Post Header Actions
        right_frame = tk.Frame(head, bg=CARD); right_frame.pack(side="right")
        if p["by"] == me:
            def delete():
                if s.delete_post(p["id"], me): self.toast("Post deleted. Use Undo on Home or Profile."); self.refresh()
            FlatButton(right_frame, "Delete", delete, bg=CARD, fg=RED, font=FS).pack(side="right")
        else:
            FlatButton(right_frame, "🚩 Report", lambda: self.open_report_dialog("post", p["id"], f"Post by @{p['by']}"),
                       bg=CARD, fg=MUTED, font=FS).pack(side="right")

        if p.get("text"): self.rich(c, p["text"]).pack(fill="x", pady=(8, 4))
        if p.get("shared_from"): self.embed(c, p["shared_from"])
        if p.get("att"): self.attachments_ui(c, p["att"])
        liked = me in p.get("likes", [])
        acts = tk.Frame(c, bg=CARD); acts.pack(fill="x", pady=(6, 0))
        def like(): s.toggle_like(p["id"], me); self.refresh()
        def cm():
            self.open_cm.symmetric_difference_update({p["id"]}); self.refresh()
        ncm = len(s.comments_of(p["id"]))
        FlatButton(acts, f"♥ {len(p.get('likes', []))}", like, bg=CARD, fg=RED if liked else MUTED, padx=8).pack(side="left")
        FlatButton(acts, f"Comments ({ncm})", cm, bg=CARD, fg=TEXT, font=F, padx=8).pack(side="left")
        FlatButton(acts, "Share", lambda: self.share_dialog(p), bg=CARD, fg=TEXT, font=F, padx=8).pack(side="left")
        
        if p.get("likes"):
            names = [s.users[u]["name"] for u in p["likes"][:2] if u in s.users]
            more = len(p["likes"]) - len(names)
            lbl(c, "Liked by " + ", ".join(names) + (f" and {more} others" if more > 0 else ""), fg=MUTED, font=FS).pack(anchor="w")
        if p["id"] in self.open_cm: self.comments_ui(c, p)

    def embed(self, parent, orig_id):
        o = self.s.get_post(orig_id)
        b = tk.Frame(parent, bg=BG, highlightthickness=1, highlightbackground=LINE, padx=10, pady=8)
        b.pack(fill="x", pady=6)
        if not o: lbl(b, "[The original post was deleted]", fg=MUTED, font=FS).pack(anchor="w"); return
        top = tk.Frame(b, bg=BG); top.pack(fill="x")
        self.avatar(top, o["by"], 24).pack(side="left"); self.name_link(top, o["by"]).pack(side="left", padx=8)
        lbl(top, ago(o["ts"]), fg=MUTED, font=FS).pack(side="left")
        if o.get("text"): self.rich(b, o["text"]).pack(fill="x", pady=(6, 2))
        if o.get("att"): self.attachments_ui(b, o["att"], 420, 300)

    def attachments_ui(self, parent, atts, mw=560, mh=420):
        bg = parent.cget("bg")
        for a in atts:
            if a["k"] == "image":
                ph = self.app.post_photo(a["f"], mw, mh)
                if ph:
                    l = tk.Label(parent, image=ph, bg=bg, cursor="hand2"); l.image = ph; l.pack(pady=4, anchor="w")
                    l.bind("<Button-1>", lambda e, a=a: open_media(a)); continue
            self.file_card(parent, a)

    def file_card(self, parent, a):
        r = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=LINE, padx=8, pady=6)
        r.pack(anchor="w", pady=3)
        ext = os.path.splitext(a["n"])[1][1:].upper()[:4]
        badge, col = ("VIDEO", PINK) if a["k"] == "video" else (ext or "FILE", BLUE)
        tk.Label(r, text=badge, bg=col, fg="white", font=("Helvetica", 8, "bold"), padx=6, pady=4).pack(side="left")
        mid = tk.Frame(r, bg=CARD); mid.pack(side="left", padx=8)
        lbl(mid, snip(a["n"], 34), font=FS).pack(anchor="w")
        if a.get("s"): lbl(mid, human_size(a["s"]), fg=MUTED, font=("Helvetica", 8)).pack(anchor="w")
        if can_open(a): FlatButton(r, "Open", lambda: open_media(a), bg=SOFT, fg=TEXT, font=FS, padx=8, pady=2).pack(side="left", padx=2)
        FlatButton(r, "Save", lambda: save_media_as(a), bg=SOFT, fg=TEXT, font=FS, padx=8, pady=2).pack(side="left", padx=2)

    def pick_files(self, pend, redraw):
        paths = filedialog.askopenfilenames(title="Attach photos, videos or files", filetypes=[
            ("Photos, videos & files", "*.*"), ("Images", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
            ("Videos", "*.mp4 *.mov *.avi *.mkv *.webm *.m4v *.wmv")])
        for p in paths:
            if len(pend) >= MAX_ATT: self.toast(f"You can attach up to {MAX_ATT} items."); break
            meta, err = inspect_media(p)
            if err: self.toast(err)
            else: pend.append(meta)
        redraw()

    def pending_list(self, parent, pend, redraw):
        for w in parent.winfo_children(): w.destroy()
        for i, m in enumerate(pend):
            r = tk.Frame(parent, bg=CARD); r.pack(fill="x", pady=1)
            tag = {"image": "Photo", "video": "Video"}.get(m["k"], "File")
            lbl(r, f"{tag}: {snip(m['n'], 40)} ({human_size(m['s'])})", fg=MUTED, font=FS).pack(side="left")
            FlatButton(r, "✕", lambda i=i: (pend.pop(i), redraw()), bg=CARD, fg=MUTED, font=FS, padx=6, pady=0).pack(side="left", padx=4)

    def comments_ui(self, c, p):
        s, me, pid = self.s, self.me, p["id"]
        box = tk.Frame(c, bg=CARD); box.pack(fill="x", pady=(8, 0))
        tk.Frame(box, bg=LINE, height=1).pack(fill="x", pady=(0, 6))
        tree = s.comment_tree(pid)
        if not tree: lbl(box, "No comments yet. Start the conversation.", fg=MUTED, font=FS).pack(anchor="w")
        for cmt, depth in tree:
            row = tk.Frame(box, bg=CARD); row.pack(fill="x", padx=(depth * 22, 0), pady=3)
            top = tk.Frame(row, bg=CARD); top.pack(fill="x")
            self.name_link(top, cmt["by"], FB).pack(side="left")
            lbl(top, "  " + ago(cmt["ts"]), fg=MUTED, font=FS).pack(side="left")
            def reply(cid=cmt["id"]): self.reply_to[pid] = cid; self.refresh()
            FlatButton(top, "Reply", reply, bg=CARD, fg=BLUE, font=FS, padx=6, pady=0).pack(side="left", padx=4)
            if me in (cmt["by"], p["by"]):
                def rm(cid=cmt["id"]): s.delete_comment(cid); self.refresh()
                FlatButton(top, "Delete", rm, bg=CARD, fg=RED, font=FS, padx=4, pady=0).pack(side="left")
            else:
                FlatButton(top, "Report", lambda cid=cmt["id"]: self.open_report_dialog("comment", cid, f"Comment by @{cmt['by']}"),
                           bg=CARD, fg=MUTED, font=FS, padx=4, pady=0).pack(side="left")

            if cmt.get("sticker"): self.sticker(row, cmt["sticker"], 72).pack(anchor="w", pady=2)
            if cmt.get("text"): self.rich(row, cmt["text"]).pack(fill="x")

        rid = self.reply_to.get(pid)
        if rid and rid in s.comments:
            r = tk.Frame(box, bg=CARD); r.pack(fill="x", pady=(6, 0))
            lbl(r, f"Replying to @{s.comments[rid]['by']}", fg=PINK, font=FS).pack(side="left")
            def cancel(): self.reply_to.pop(pid, None); self.refresh()
            FlatButton(r, "✕", cancel, bg=CARD, fg=MUTED, font=FS, padx=6, pady=0).pack(side="left")
        else: rid = None

        row = tk.Frame(box, bg=CARD); row.pack(fill="x", pady=(6, 0))
        e = tk.Entry(row, relief="flat", bg=BG, font=F, highlightthickness=1, highlightbackground=LINE, highlightcolor=BLUE)
        e.pack(side="left", fill="x", expand=True, ipady=6)
        def send():
            v = e.get().strip()
            if not v: return
            s.add_comment(pid, me, v[:300], rid); self.reply_to.pop(pid, None); self.refresh()
        def send_sticker(sid):
            s.add_comment(pid, me, "", rid, sticker=sid); self.reply_to.pop(pid, None); self.refresh()
        eb = FlatButton(row, "☺", lambda: self.open_picker(eb, e, send_sticker), bg=SOFT, fg=TEXT, padx=10)
        eb.pack(side="left", padx=(6, 0))
        FlatButton(row, "Post", send).pack(side="left", padx=(6, 0)); e.bind("<Return>", lambda ev: send())

    def share_dialog(self, p):
        s, me = self.s, self.me; root_id = p.get("shared_from") or p["id"]
        orig = s.get_post(root_id)
        if not orig: return self.toast("Original post is gone.")
        top = tk.Toplevel(self); top.title("Share post"); top.configure(bg=CARD, padx=18, pady=14)
        top.transient(self.app); top.resizable(False, False)
        lbl(top, "Share this post", font=("Helvetica", 13, "bold")).pack(anchor="w")
        lbl(top, "Add a caption (optional)", fg=MUTED, font=FS).pack(anchor="w", pady=(8, 2))
        cap = tk.Entry(top, width=46, relief="flat", bg=BG, font=F, highlightthickness=1, highlightbackground=LINE)
        cap.pack(fill="x", ipady=5)
        def repost():
            s.add_post(me, cap.get().strip(), None, shared_from=root_id); top.destroy()
            self.toast("Shared to your profile."); self.render(True)
        if orig.get("vis") == "conn":
            lbl(top, "This post is for connections only, so it can only be sent in chat.", fg=MUTED, font=FS,
                wraplength=340, justify="left").pack(anchor="w", pady=(10, 4))
        else: FlatButton(top, "Repost to my profile", repost).pack(fill="x", pady=(10, 4))
        lbl(top, "...or send to a connection in chat", fg=MUTED, font=FS).pack(anchor="w", pady=(10, 2))
        people = sorted(s.conn.get(me, ()), key=lambda u: s.users[u]["name"].lower())
        lb = tk.Listbox(top, height=min(6, max(2, len(people))), font=F, exportselection=False)
        for u in people: lb.insert("end", f"{s.users[u]['name']} (@{u})")
        lb.pack(fill="x")
        def send():
            if not lb.curselection(): return
            to = people[lb.curselection()[0]]
            s.send_message(me, to, f"Shared a post by {s.users[orig['by']]['name']}: {snip(post_label(orig))}", post=root_id)
            top.destroy(); self.toast("Sent in chat.")
        FlatButton(top, "Send in chat", send, bg=SOFT, fg=TEXT).pack(fill="x", pady=6)

    # ---- views
    def v_home(self, _):
        self.header("Home")
        inner = self.new_scroll()
        self.render_announcements_banner(inner)
        self.composer(inner); self.undo_button(inner)
        posts = self.s.feed_for(self.me)
        if not posts: self.empty(inner, "Nothing here yet. Connect with people (Explore) or post your first idea above.")
        for p in posts: self.post_card(inner, p)

    def v_explore(self, _):
        self.header("Explore")
        inner = self.new_scroll(); s = self.s
        if self.sugg is None: self.sugg = CircularLinkedList(s.suggestions(self.me))
        c = self.card(inner); lbl(c, "People you may know", font=("Georgia", 14, "bold")).pack(anchor="w")
        if self.sugg.size == 0: lbl(c, "No suggestions yet. Invite your friends!", fg=MUTED).pack(pady=10)
        else:
            u = self.sugg.current(); d = s.users[u]
            row = tk.Frame(c, bg=CARD); row.pack(fill="x", pady=10)
            self.avatar(row, u, 64).pack(side="left")
            mid = tk.Frame(row, bg=CARD); mid.pack(side="left", padx=12, fill="x", expand=True)
            self.name_link(mid, u, ("Helvetica", 13, "bold")).pack(anchor="w")
            lbl(mid, f"@{u} · {d['prog']}, {d['year']}", fg=MUTED, font=FS).pack(anchor="w")
            mu = s.mutual(self.me, u)
            lbl(mid, (f"{len(mu)} mutual: " + ", ".join(s.users[m]['name'] for m in mu[:3])) if mu else "No mutual connections yet",
                fg=PINK if mu else MUTED, font=FS, wraplength=300, justify="left").pack(anchor="w")
            bt = tk.Frame(row, bg=CARD); bt.pack(side="right")
            for text, cmd, kind in self.conn_actions(u): mkbtn(bt, text, cmd, kind).pack(pady=2, fill="x")
            nav = tk.Frame(c, bg=CARD); nav.pack(fill="x")
            def mv(fn): fn(); self.render(True)
            FlatButton(nav, "◀ Prev", lambda: mv(self.sugg.prev), bg=SOFT, fg=TEXT).pack(side="left")
            lbl(nav, f"{self.sugg.pos + 1} of {self.sugg.size}", fg=MUTED, font=FS).pack(side="left", padx=12)
            FlatButton(nav, "Next ▶", lambda: mv(self.sugg.next), bg=SOFT, fg=TEXT).pack(side="left")
        lbl(inner, "Posts from everyone", font=("Georgia", 14, "bold")).pack(anchor="w", padx=8, pady=(12, 0))
        posts = s.explore_for(self.me)
        if not posts: self.empty(inner, "No posts to show yet.")
        for p in posts: self.post_card(inner, p)

    def v_search(self, _):
        self.header("Search")
        inner = self.new_scroll(); var = tk.StringVar(value=self.query)
        e = tk.Entry(inner, textvariable=var, relief="flat", bg=CARD, font=("Helvetica", 12),
                     highlightthickness=1, highlightbackground=LINE, highlightcolor=BLUE)
        e.pack(fill="x", padx=6, pady=(10, 2), ipady=8)
        lbl(inner, "Search students by name or username. Start with # for hashtags.", fg=MUTED, font=FS).pack(anchor="w", padx=8)
        res = tk.Frame(inner, bg=BG); res.pack(fill="x")
        def draw(*_):
            for w in res.winfo_children(): w.destroy()
            q = var.get().strip(); self.query = q; s = self.s
            if not q: return self.empty(res, "Type a name, @username or #hashtag.")
            if q.startswith("#"):
                tags = s.search_tags(q[1:], self.me)
                if not tags: return self.empty(res, "No posts with that hashtag.")
                chips = tk.Frame(res, bg=BG); chips.pack(fill="x", padx=6, pady=8)
                ids = set()
                for w, refs in sorted(tags.items()):
                    ids |= refs
                    FlatButton(chips, f"#{w} ({len(refs)})", lambda w=w: var.set("#" + w), bg=SOFT, fg=BLUE).pack(side="left", padx=3)
                for p in [p for p in s.feed if p["id"] in ids]: self.post_card(res, p)
                return
            people = s.search_people(q, self.me)
            if people:
                lbl(res, "People", font=("Georgia", 14, "bold")).pack(anchor="w", padx=8, pady=(10, 0))
                for u in people: self.person_row(res, u)
            ql = q.lower().lstrip("@")
            posts = [p for p in s.feed if ql in p["text"].lower() and s.can_see(self.me, p)]
            if posts:
                lbl(res, "Posts", font=("Georgia", 14, "bold")).pack(anchor="w", padx=8, pady=(12, 0))
                for p in posts[:20]: self.post_card(res, p)
            if not people and not posts: self.empty(res, "No students or posts match that.")
        self.local_refresh = draw; var.trace_add("write", draw); draw()
        e.focus_set(); e.icursor("end")

    def v_requests(self, _):
        self.header("Requests"); inner = self.new_scroll(); s, me = self.s, self.me
        inc = list(s.incoming.get(me, ()))
        lbl(inner, f"Incoming ({len(inc)})  -  oldest first", font=("Georgia", 14, "bold")).pack(anchor="w", padx=8, pady=(10, 0))
        if not inc: self.empty(inner, "No pending requests.")
        for r in inc:
            mu = len(s.mutual(me, r["from"]))
            self.person_row(inner, r["from"], f"{mu} mutual connection{'s' if mu != 1 else ''} · {ago(r['ts'])} ago")
        out = s.outgoing(me)
        lbl(inner, f"Sent ({len(out)})", font=("Georgia", 14, "bold")).pack(anchor="w", padx=8, pady=(14, 0))
        if not out: self.empty(inner, "You haven't sent any requests.")
        for to, ts in out: self.person_row(inner, to, f"Sent {ago(ts)} ago")
        mine = sorted(s.conn.get(me, ()), key=lambda u: s.users[u]["name"].lower())
        lbl(inner, f"My connections ({len(mine)})", font=("Georgia", 14, "bold")).pack(anchor="w", padx=8, pady=(14, 0))
        if not mine: self.empty(inner, "No connections yet. Try Explore.")
        for u in mine: self.person_row(inner, u, extra=[("Message", lambda u=u: self.push("chat", u), "ghost")])

    def v_messages(self, _):
        self.header("Messages"); inner = self.new_scroll(); s, me = self.s, self.me
        c = self.card(inner); lbl(c, "Start a chat", font=FB).pack(anchor="w")
        others = sorted((u for u in s.users if u != me), key=lambda u: s.users[u]["name"].lower())
        vals = [f"{s.users[u]['name']} (@{u})" for u in others]; var = tk.StringVar()
        row = tk.Frame(c, bg=CARD); row.pack(fill="x", pady=6)
        ttk.Combobox(row, textvariable=var, values=vals, state="readonly").pack(side="left", fill="x", expand=True, ipady=3)
        def start():
            if var.get() in vals: self.push("chat", others[vals.index(var.get())])
        FlatButton(row, "Open", start).pack(side="left", padx=6)
        th = s.threads(me)
        if not th: self.empty(inner, "No conversations yet.")
        for other, last in th:
            r = tk.Frame(inner, bg=CARD, highlightthickness=1, highlightbackground=LINE, padx=12, pady=10)
            r.pack(fill="x", padx=6, pady=4)
            self.avatar(r, other, 44).pack(side="left")
            mid = tk.Frame(r, bg=CARD); mid.pack(side="left", padx=10, fill="x", expand=True)
            lbl(mid, s.users[other]["name"], font=FB).pack(anchor="w")
            lbl(mid, ("You: " if last["from"] == me else "") + snip(msg_preview(last), 52), fg=MUTED, font=FS).pack(anchor="w")
            lbl(r, ago(last["ts"]), fg=MUTED, font=FS).pack(side="right")
            bind_click(r, lambda o=other: self.push("chat", o))

    def wall_for(self, other):
        cll = CircularLinkedList(WALLS)
        for _ in range(self.s.users[self.me]["walls"].get(other, 0) % len(WALLS)): cll.next()
        return cll

    def v_chat(self, other):
        s, me = self.s, self.me; d = s.users[other]; cll = self.wall_for(other)
        def cycle():
            cll.next(); s.users[me]["walls"][other] = cll.pos; s.save(); self.render()
        def clear():
            if messagebox.askyesno("Clear chat", "Delete this whole conversation for you?"):
                s.hide_chat(me, other); self.back()
        self.header(f"{d['name']}  (@{other})", actions=[("Clear chat", clear), ("Wallpaper", cycle)])
        _, wbg, ibg, ifg, mbg, mfg = cll.current()
        bar = tk.Frame(self.body, bg=CARD, highlightthickness=1, highlightbackground=LINE, padx=8, pady=8)
        bar.pack(side="bottom", fill="x"); pend = []
        pendrow = tk.Frame(bar, bg=CARD); pendrow.pack(fill="x")
        line = tk.Frame(bar, bg=CARD); line.pack(fill="x")
        redraw = lambda: self.pending_list(pendrow, pend, redraw)
        def pick():
            if other not in s.conn.get(me, ()): return self.toast("Connect with them first to share photos, videos or files.")
            self.pick_files(pend, redraw)
        FlatButton(line, "Attach", pick, bg=SOFT, fg=TEXT).pack(side="left", padx=(0, 6))
        e = tk.Entry(line, relief="flat", bg=BG, font=F, highlightthickness=1, highlightbackground=LINE, highlightcolor=BLUE)
        eb = FlatButton(line, "☺", lambda: self.open_picker(eb, e, send_sticker), bg=SOFT, fg=TEXT, padx=10)
        eb.pack(side="left", padx=(0, 6)); e.pack(side="left", fill="x", expand=True, ipady=7)
        def send():
            v = e.get().strip()
            if not v and not pend: return
            try: atts = [store_media(m) for m in pend]
            except OSError: return self.toast("Couldn't copy an attachment. Is the file still there?")
            s.send_message(me, other, v[:500], att=atts); self.render()
        def send_sticker(sid): s.send_message(me, other, "", sticker=sid); self.render()
        FlatButton(line, "Send", send).pack(side="left", padx=(8, 0)); e.bind("<Return>", lambda ev: send())
        inner = self.new_scroll(wbg); self.sf.canvas.config(bg=wbg)
        msgs = s.visible_messages(me, other)
        if not msgs: lbl(inner, "No messages yet. Say hello!", fg=ifg if wbg == "#141B42" else MUTED, pady=30).pack()
        menu = tk.Menu(self, tearoff=0)
        def popup(ev, mid):
            menu.delete(0, "end"); menu.add_command(label="Delete message", command=lambda: (s.hide_message(mid, me), self.render()))
            menu.tk_popup(ev.x_root, ev.y_root)
        for m in msgs:
            mine = m["from"] == me
            row = tk.Frame(inner, bg=wbg); row.pack(fill="x", padx=10, pady=3)
            col = tk.Frame(row, bg=wbg); col.pack(side="right" if mine else "left")
            side = "e" if mine else "w"; hot = []
            if m.get("sticker"):
                sk = self.sticker(col, m["sticker"], 96); sk.pack(anchor=side); hot.append(sk)
            else:
                if m.get("att"): self.attachments_ui(col, m["att"], 280, 220)
                if m.get("text"):
                    b = tk.Label(col, text=m["text"], wraplength=330, justify="left", bg=mbg if mine else ibg,
                                 fg=mfg if mine else ifg, font=F, padx=12, pady=7)
                    b.pack(anchor=side); hot.append(b)
            lbl(col, time.strftime("%H:%M", time.localtime(m["ts"])), fg=MUTED, font=("Helvetica", 8), bg=wbg).pack(anchor=side)
            for w in hot:
                w.bind("<Button-3>", lambda ev, i=m["id"]: popup(ev, i)); w.bind("<Button-2>", lambda ev, i=m["id"]: popup(ev, i))
        lbl(inner, "Right-click a message to delete it.", fg=MUTED, font=("Helvetica", 8), bg=wbg).pack(pady=6)
        self.update_idletasks(); self.sf.canvas.yview_moveto(1.0)
        self.after(60, lambda: self.sf.winfo_exists() and self.sf.canvas.yview_moveto(1.0)); e.focus_set()

    def v_alerts(self, _):
        self.header("Alerts"); inner = self.new_scroll()
        items = list(self.s.notifs.get(self.me, ()))[::-1]
        if not items: self.empty(inner, "No alerts yet.")
        for n in items:
            r = tk.Frame(inner, bg="#FFF4F8" if not n["seen"] else CARD, highlightthickness=1, highlightbackground=LINE, padx=12, pady=10)
            r.pack(fill="x", padx=6, pady=3)
            lbl(r, n["text"], wraplength=440, justify="left").pack(side="left")
            lbl(r, ago(n["ts"]), fg=MUTED, font=FS).pack(side="right")
        self.s.mark_seen(self.me)

    def v_profile(self, arg):
        s, me = self.s, self.me; u = arg or me; own = u == me; d = s.users[u]
        self.header("My profile" if own else d["name"], actions=[("Settings", lambda: self.push("settings"))] if own else [])
        inner = self.new_scroll(); c = self.card(inner)
        top = tk.Frame(c, bg=CARD); top.pack(fill="x")
        self.avatar(top, u, 88).pack(side="left")
        mid = tk.Frame(top, bg=CARD); mid.pack(side="left", padx=16)
        
        name_row = tk.Frame(mid, bg=CARD); name_row.pack(anchor="w")
        lbl(name_row, d["name"], font=("Georgia", 18, "bold")).pack(side="left")
        if d.get("verified"):
            tk.Label(name_row, text=" ✓ Verified", fg=BLUE, font=("Helvetica", 11, "bold"), bg=CARD).pack(side="left", padx=6)
        
        lbl(mid, f"@{u} · {d['prog']}, {d['year']}", fg=MUTED, font=FS).pack(anchor="w")
        st = tk.Frame(mid, bg=CARD); st.pack(anchor="w", pady=6)
        for n, t in ((len(s.posts_by(u, me)), "Posts"), (len(s.conn.get(u, ())), "Connections")):
            f = tk.Frame(st, bg=CARD); f.pack(side="left", padx=(0, 20))
            lbl(f, str(n), font=("Helvetica", 14, "bold")).pack(); lbl(f, t, fg=MUTED, font=FS).pack()
        lbl(c, d.get("bio", ""), wraplength=520, justify="left").pack(anchor="w", pady=(8, 0))
        bt = tk.Frame(c, bg=CARD); bt.pack(anchor="w", pady=(10, 0))
        if own:
            mkbtn(bt, "Change photo", self.pick_avatar, "ghost").pack(side="left", padx=(0, 6))
            mkbtn(bt, "Edit profile", lambda: self.push("settings"), "ghost").pack(side="left")
        else:
            for text, cmd, kind in self.conn_actions(u): mkbtn(bt, text, cmd, kind).pack(side="left", padx=(0, 6))
            mkbtn(bt, "Message", lambda: self.push("chat", u), "ghost").pack(side="left", padx=(0, 6))
            mkbtn(bt, "🚩 Report Student", lambda: self.open_report_dialog("user", u, f"Profile @{u}"), "danger").pack(side="left")
            mu = s.mutual(me, u)
            lbl(c, f"Mutual connections ({len(mu)})", fg=MUTED, font=FS).pack(anchor="w", pady=(10, 0))
            row = tk.Frame(c, bg=CARD); row.pack(anchor="w")
            for m in mu: self.name_link(row, m).pack(side="left", padx=(0, 10))
        if own: self.composer(inner); self.undo_button(inner)
        lbl(inner, "Posts", font=("Georgia", 14, "bold")).pack(anchor="w", padx=8, pady=(8, 0))
        posts = s.posts_by(u, me)
        if not posts: self.empty(inner, "You haven't shared anything yet." if own else "No posts yet.")
        for p in posts: self.post_card(inner, p)

    def pick_avatar(self):
        p = filedialog.askopenfilename(title="Choose profile photo", filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"), ("All", "*.*")])
        if not p: return
        name = copy_image(p)
        if name: self.s.set_pic(self.me, name); self.app.photos.clear(); self.render()

    def v_settings(self, _):
        self.header("Settings"); inner = self.new_scroll(); s, me = self.s, self.me; d = s.users[me]
        c = self.card(inner); lbl(c, "Edit profile", font=("Georgia", 14, "bold")).pack(anchor="w")
        def ent(label, val):
            lbl(c, label, fg=MUTED, font=FS).pack(anchor="w", pady=(8, 2))
            e = tk.Entry(c, relief="flat", bg=BG, font=F, highlightthickness=1, highlightbackground=LINE, highlightcolor=BLUE)
            e.insert(0, val); e.pack(fill="x", ipady=6); return e
        name = ent("Full name", d["name"])
        lbl(c, f"Username: @{me}   Email: {d['email']}", fg=MUTED, font=FS).pack(anchor="w", pady=(8, 0))
        pv, yv = tk.StringVar(value=d["prog"]), tk.StringVar(value=d["year"])
        row = tk.Frame(c, bg=CARD); row.pack(fill="x", pady=6)
        progs = s.departments if s.departments else DEFAULT_PROGRAMMES
        ttk.Combobox(row, textvariable=pv, values=progs, state="readonly").pack(side="left", expand=True, fill="x", padx=(0, 6))
        ttk.Combobox(row, textvariable=yv, values=YEARS, state="readonly").pack(side="left", expand=True, fill="x")
        lbl(c, "Bio", fg=MUTED, font=FS).pack(anchor="w", pady=(6, 2))
        bio = tk.Text(c, height=3, wrap="word", font=F, relief="flat", bg=BG, highlightthickness=1, highlightbackground=LINE, padx=8, pady=6)
        bio.insert("1.0", d.get("bio", "")); bio.pack(fill="x")
        def save():
            n = " ".join(name.get().split())
            if not n or " " not in n: return self.toast("Enter first and last name.")
            s.update_profile(me, n, pv.get(), yv.get(), bio.get("1.0", "end").strip()[:160]); self.toast("Profile saved.")
        row = tk.Frame(c, bg=CARD); row.pack(fill="x", pady=(10, 0))
        FlatButton(row, "Save changes", save).pack(side="left")
        mkbtn(row, "Change photo", self.pick_avatar, "ghost").pack(side="left", padx=6)
        if d.get("pic"):
            def rm():
                s.set_pic(me, None); self.app.photos.clear(); self.render()
            mkbtn(row, "Remove photo", rm, "danger").pack(side="left")
        z = self.card(inner); lbl(z, "Delete account", font=("Georgia", 14, "bold"), fg=RED).pack(anchor="w")
        lbl(z, "Permanently removes your profile, posts, comments, messages and connections. This cannot be undone.",
            fg=MUTED, font=FS, wraplength=480, justify="left").pack(anchor="w", pady=(4, 10))
        FlatButton(z, "Delete my account", self.delete_account, bg=RED).pack(anchor="w")

# ============================================================ ADMIN UI COMPONENTS
class AdminFlatButton(tk.Label):
    def __init__(self, parent, text, command, bg=ADM_BLUE, fg=ADM_TEXT, font=FB, padx=12, pady=6):
        super().__init__(parent, text=text, bg=bg, fg=fg, font=font, padx=padx, pady=pady, cursor="hand2")
        self.cmd = command; self._bg = bg
        self.bind("<Button-1>", lambda e: self.cmd())
        self.bind("<Enter>", lambda e: self.config(bg=shade(self._bg, -14)))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))


def adm_btn(parent, text, cmd, kind="primary"):
    if kind == "primary": return AdminFlatButton(parent, text, cmd, bg=ADM_BLUE, fg="#0B0F19")
    if kind == "success": return AdminFlatButton(parent, text, cmd, bg=ADM_GREEN, fg="#0B0F19")
    if kind == "danger": return AdminFlatButton(parent, text, cmd, bg=ADM_RED, fg="white")
    if kind == "warning": return AdminFlatButton(parent, text, cmd, bg=ADM_YELLOW, fg="#0B0F19")
    return AdminFlatButton(parent, text, cmd, bg=ADM_CARD_HOVER, fg=ADM_TEXT)


class AdminScrollFrame(tk.Frame):
    def __init__(self, parent, bg=ADM_BG):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        bar = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y"); self.canvas.pack(side="left", fill="both", expand=True)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._resize)
    def _resize(self, e):
        self.canvas.itemconfigure(self.win, width=e.width - 4)


# ============================================================ ADMIN AUTHENTICATION (HIDDEN SHORTCUT)
class AdminAuthWindow(tk.Toplevel):
    """Hidden Administrator Authentication window opened via Ctrl + Shift + A."""
    def __init__(self, app):
        super().__init__(app)
        self.app, self.store = app, app.store
        self.title("Inlink Administrator Portal")
        self.geometry("480x520")
        self.minsize(440, 480)
        self.configure(bg=ADM_BG, padx=28, pady=24)
        self.resizable(False, False)
        self.transient(app)
        self.grab_set()  # Modal dialog

        self.is_setup = not self.store.is_admin_configured()
        self.build()

    def build(self):
        for w in self.winfo_children(): w.destroy()

        # Branding Header
        top = tk.Frame(self, bg=ADM_BG); top.pack(fill="x", pady=(0, 14))
        tk.Label(top, text="🛡️ INLINK ADMIN PORTAL", font=("Helvetica", 16, "bold"), fg=ADM_BLUE, bg=ADM_BG).pack(anchor="w")
        subtitle = "Initial Administrator Setup" if self.is_setup else "Authorized Personnel Only"
        tk.Label(top, text=subtitle, font=("Helvetica", 10), fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w", pady=(2, 0))
        tk.Frame(self, bg=ADM_LINE, height=1).pack(fill="x", pady=(0, 14))

        # Check Temporary Lockout
        rem_lock = self.store.get_admin_lockout_remaining()
        if rem_lock > 0:
            m, s = divmod(rem_lock, 60)
            lock_box = tk.Frame(self, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_RED, padx=14, pady=12)
            lock_box.pack(fill="x", pady=10)
            tk.Label(lock_box, text="🔒 PORTAL TEMPORARILY LOCKED", font=("Helvetica", 11, "bold"), fg=ADM_RED, bg=ADM_CARD).pack(anchor="w")
            tk.Label(lock_box, text=f"Too many failed login attempts.\nPlease wait {m}m {s}s before retrying.", fg=ADM_TEXT, bg=ADM_CARD, font=FS).pack(anchor="w", pady=(4, 0))
            adm_btn(self, "Close", self.destroy, "ghost").pack(fill="x", pady=(16, 0))
            return

        card = tk.Frame(self, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=18, pady=16)
        card.pack(fill="x")

        # Administrator Email field
        tk.Label(card, text="Administrator Email", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(0, 2))
        self.e_email = tk.Entry(card, font=F, bg=ADM_BG, fg=ADM_TEXT, insertbackground=ADM_TEXT,
                                relief="flat", highlightthickness=1, highlightbackground=ADM_LINE, highlightcolor=ADM_BLUE)
        self.e_email.insert(0, DESIGNATED_ADMIN_EMAIL)
        self.e_email.pack(fill="x", ipady=6, pady=(0, 10))

        if self.is_setup:
            tk.Label(card, text="Designated initial admin: suhasmanju91@gmail.com", font=("Helvetica", 8, "italic"), fg=ADM_BLUE, bg=ADM_CARD).pack(anchor="w", pady=(0, 10))
            
            tk.Label(card, text="Create Admin Password", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(0, 2))
            self.e_pw = tk.Entry(card, show="•", font=F, bg=ADM_BG, fg=ADM_TEXT, insertbackground=ADM_TEXT,
                                 relief="flat", highlightthickness=1, highlightbackground=ADM_LINE, highlightcolor=ADM_BLUE)
            self.e_pw.pack(fill="x", ipady=6, pady=(0, 8))

            tk.Label(card, text="Confirm Admin Password", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(0, 2))
            self.e_pw_conf = tk.Entry(card, show="•", font=F, bg=ADM_BG, fg=ADM_TEXT, insertbackground=ADM_TEXT,
                                      relief="flat", highlightthickness=1, highlightbackground=ADM_LINE, highlightcolor=ADM_BLUE)
            self.e_pw_conf.pack(fill="x", ipady=6, pady=(0, 8))
            tk.Label(card, text="Must be 8+ chars with at least one letter and number.", font=("Helvetica", 8), fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w")

            self.st = tk.Label(card, text="", fg=ADM_RED, bg=ADM_CARD, font=FS, wraplength=380, justify="left")
            self.st.pack(fill="x", pady=(8, 0))

            btn_row = tk.Frame(self, bg=ADM_BG); btn_row.pack(fill="x", pady=(16, 0))
            adm_btn(btn_row, "Initialize Admin Account", self.do_setup, "success").pack(fill="x")
            adm_btn(btn_row, "Cancel", self.destroy, "ghost").pack(fill="x", pady=(6, 0))
            self.e_pw.bind("<Return>", lambda e: self.do_setup())
            self.e_pw_conf.bind("<Return>", lambda e: self.do_setup())

        else:
            tk.Label(card, text="Administrator Password", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(0, 2))
            self.e_pw = tk.Entry(card, show="•", font=F, bg=ADM_BG, fg=ADM_TEXT, insertbackground=ADM_TEXT,
                                 relief="flat", highlightthickness=1, highlightbackground=ADM_LINE, highlightcolor=ADM_BLUE)
            self.e_pw.pack(fill="x", ipady=6, pady=(0, 8))

            self.st = tk.Label(card, text="", fg=ADM_RED, bg=ADM_CARD, font=FS, wraplength=380, justify="left")
            self.st.pack(fill="x", pady=(6, 0))

            btn_row = tk.Frame(self, bg=ADM_BG); btn_row.pack(fill="x", pady=(16, 0))
            adm_btn(btn_row, "Authenticate & Open Dashboard", self.do_login, "primary").pack(fill="x")
            adm_btn(btn_row, "Cancel / Back to Student App", self.destroy, "ghost").pack(fill="x", pady=(6, 0))
            self.e_pw.bind("<Return>", lambda e: self.do_login())
            self.e_pw.focus_set()

    def say(self, text, ok=False):
        self.st.config(text=text, fg=ADM_GREEN if ok else ADM_RED)

    def do_setup(self):
        email = self.e_email.get().strip()
        pw = self.e_pw.get()
        pw_conf = self.e_pw_conf.get()

        if email.lower() != DESIGNATED_ADMIN_EMAIL.lower():
            return self.say(f"Only the designated email ({DESIGNATED_ADMIN_EMAIL}) is permitted.")
        if pw != pw_conf:
            return self.say("Passwords do not match.")
        if not strong_pw(pw):
            return self.say("Password must be at least 8 characters with a letter and a number.")

        ok, session = self.store.setup_admin(email, pw)
        if not ok:
            return self.say(str(session))

        self.destroy()
        messagebox.showinfo("Admin Setup Complete", "Administrator credentials successfully saved.\nOpening Inlink Admin Dashboard.")
        AdminDashboardWindow(self.app, session)

    def do_login(self):
        email = self.e_email.get().strip()
        pw = self.e_pw.get()
        if not email or not pw:
            return self.say("Enter your administrator email and password.")

        ok, msg, session = self.store.login_admin(email, pw)
        if not ok:
            self.build() # re-renders to reflect remaining attempts or lockout
            self.say(msg)
            return

        self.destroy()
        AdminDashboardWindow(self.app, session)


# ============================================================ ADMIN DASHBOARD WINDOW
class AdminDashboardWindow(tk.Toplevel):
    """Complete, dedicated Administrator Dashboard with modern dark UI and DSA features."""
    NAV_SECTIONS = [
        ("dashboard", "📊 Overview Dashboard"),
        ("students", "👥 Student Management"),
        ("posts", "📝 Post Moderation"),
        ("reports", "🚩 Reports & Complaints"),
        ("departments", "🏛️ Departments & Courses"),
        ("announcements", "📢 Campus Broadcasts"),
        ("activity", "📈 Activity Monitoring"),
        ("graph", "🕸️ Connection Network (BFS)"),
        ("logs", "📜 Admin Activity Log"),
        ("settings", "⚙️ Admin Settings & Logout"),
    ]

    def __init__(self, app, session):
        super().__init__(app)
        self.app, self.store, self.session = app, app.store, session
        self.title("Inlink Administrator Console")
        self.geometry("1180x820")
        self.minsize(1020, 700)
        self.configure(bg=ADM_BG)

        self.current_section = "dashboard"
        self.section_args = None
        self.history = Stack()       # Admin navigation history (Stack DSA)
        self.query_var = tk.StringVar()
        self.filter_dept_var = tk.StringVar(value="All")
        self.filter_year_var = tk.StringVar(value="All")
        self.filter_status_var = tk.StringVar(value="All")
        self.report_status_var = tk.StringVar(value="All")

        self.build_frame()

    def build_frame(self):
        for w in self.winfo_children(): w.destroy()

        # Top Bar
        top_bar = tk.Frame(self, bg=ADM_SIDEBAR, height=52, highlightthickness=1, highlightbackground=ADM_LINE)
        top_bar.pack(side="top", fill="x")
        top_bar.pack_propagate(False)

        # Branding
        brand_frame = tk.Frame(top_bar, bg=ADM_SIDEBAR)
        brand_frame.pack(side="left", padx=16)
        tk.Label(brand_frame, text="🛡️ Inlink Admin", font=("Georgia", 15, "bold italic"), fg=ADM_BLUE, bg=ADM_SIDEBAR).pack(side="left")
        tk.Label(brand_frame, text="Campus Control Center", font=("Helvetica", 9), fg=ADM_MUTED, bg=ADM_SIDEBAR).pack(side="left", padx=10)

        # Right actions
        right_frame = tk.Frame(top_bar, bg=ADM_SIDEBAR)
        right_frame.pack(side="right", padx=14)

        # Undo Moderation Button (Stack DSA)
        undo_count = len(self.store.admin_undo_stack)
        if undo_count > 0:
            adm_btn(right_frame, f"↺ Undo Last Action ({undo_count})", self.do_undo, "warning").pack(side="left", padx=6)

        # Admin Identity Chip
        tk.Label(right_frame, text=f"● {self.session.email}", font=("Helvetica", 9, "bold"), fg=ADM_GREEN, bg=ADM_CARD, padx=10, pady=4).pack(side="left", padx=8)
        adm_btn(right_frame, "Refresh", self.refresh, "ghost").pack(side="left", padx=4)
        adm_btn(right_frame, "Exit Admin", self.close_console, "danger").pack(side="left", padx=4)

        # Main Layout: Sidebar + Content Body
        main_body = tk.Frame(self, bg=ADM_BG)
        main_body.pack(fill="both", expand=True)

        # Sidebar
        sidebar = tk.Frame(main_body, bg=ADM_SIDEBAR, width=230, highlightthickness=1, highlightbackground=ADM_LINE)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(sidebar, text="NAVIGATION", font=("Helvetica", 8, "bold"), fg=ADM_MUTED, bg=ADM_SIDEBAR).pack(anchor="w", padx=16, pady=(16, 8))

        self.nav_buttons = {}
        pending_count = len(self.store.pending_reports_queue)
        for key, title in self.NAV_SECTIONS:
            badge = f" ({pending_count})" if key == "reports" and pending_count > 0 else ""
            b = tk.Label(sidebar, text=title + badge, font=FB if key == self.current_section else F,
                         fg=ADM_BLUE if key == self.current_section else ADM_TEXT,
                         bg=ADM_CARD_HOVER if key == self.current_section else ADM_SIDEBAR,
                         anchor="w", padx=16, pady=10, cursor="hand2")
            b.pack(fill="x", pady=1)
            b.bind("<Button-1>", lambda e, k=key: self.navigate(k))
            self.nav_buttons[key] = b

        # Content Container
        self.content_area = tk.Frame(main_body, bg=ADM_BG)
        self.content_area.pack(side="left", fill="both", expand=True)

        self.render_view()

    def navigate(self, section, args=None):
        self.session.verify("Navigation")
        if self.current_section != section:
            self.history.push((self.current_section, self.section_args))
        self.current_section = section
        self.section_args = args
        self.build_frame()

    def refresh(self):
        self.session.verify("Refresh")
        self.build_frame()

    def do_undo(self):
        ok, msg = self.store.undo_last_admin_action(self.session)
        if ok:
            messagebox.showinfo("Undo Successful", msg)
        else:
            messagebox.showwarning("Undo", msg)
        self.refresh()

    def close_console(self):
        if messagebox.askyesno("Exit Admin Console", "Are you sure you want to end your administrator session?"):
            self.session.invalidate()
            self.destroy()

    def stat_card(self, parent, title, value, icon, color=ADM_BLUE):
        card = tk.Frame(parent, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=14, pady=12)
        top = tk.Frame(card, bg=ADM_CARD); top.pack(fill="x")
        tk.Label(top, text=icon, font=("Helvetica", 14), bg=ADM_CARD).pack(side="left")
        tk.Label(top, text=title, font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(side="left", padx=8)
        val_lbl = tk.Label(card, text=str(value), font=("Helvetica", 18, "bold"), fg=color, bg=ADM_CARD)
        val_lbl.pack(anchor="w", pady=(6, 0))
        return card

    # ========================================================
    # 1. OVERVIEW DASHBOARD
    # ========================================================
    def render_dashboard(self, parent):
        sf = AdminScrollFrame(parent); sf.pack(fill="both", expand=True)
        body = sf.inner

        # Title
        tk.Label(body, text="Campus Overview & Analytics", font=("Helvetica", 16, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 8))

        stats = self.store.get_activity_summary()

        # Grid of Stat Cards
        grid = tk.Frame(body, bg=ADM_BG); grid.pack(fill="x", padx=16, pady=6)
        c1 = self.stat_card(grid, "Total Students", stats["total_students"], "👥", ADM_BLUE)
        c2 = self.stat_card(grid, "Active Students", stats["active_students"], "🟢", ADM_GREEN)
        c3 = self.stat_card(grid, "Suspended", stats["suspended_students"], "🔴", ADM_RED if stats["suspended_students"] > 0 else ADM_MUTED)
        c4 = self.stat_card(grid, "Verified Accounts", stats["verified_students"], "✓", ADM_BLUE)

        c1.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        c2.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        c3.grid(row=0, column=2, sticky="nsew", padx=4, pady=4)
        c4.grid(row=0, column=3, sticky="nsew", padx=4, pady=4)

        c5 = self.stat_card(grid, "Total Posts", stats["total_posts"], "📝", ADM_INDIGO)
        c6 = self.stat_card(grid, "Comments", stats["total_comments"], "💬", ADM_YELLOW)
        c7 = self.stat_card(grid, "Student Connections", stats["total_connections"], "🤝", ADM_PURPLE)
        c8 = self.stat_card(grid, "Pending Reports", stats["pending_reports"], "🚩", ADM_RED if stats["pending_reports"] > 0 else ADM_GREEN)

        c5.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        c6.grid(row=1, column=1, sticky="nsew", padx=4, pady=4)
        c7.grid(row=1, column=2, sticky="nsew", padx=4, pady=4)
        c8.grid(row=1, column=3, sticky="nsew", padx=4, pady=4)

        for col in range(4): grid.columnconfigure(col, weight=1)

        # Dynamic Canvas Charts (DSA Data Visualization)
        charts_row = tk.Frame(body, bg=ADM_BG); charts_row.pack(fill="x", padx=16, pady=(16, 8))
        charts_row.columnconfigure(0, weight=1); charts_row.columnconfigure(1, weight=1)

        cv1_frame = tk.Frame(charts_row, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=8, pady=8)
        cv1_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        cv1 = tk.Canvas(cv1_frame, bg=ADM_CARD, height=180, highlightthickness=0)
        cv1.pack(fill="both", expand=True)
        reg_data = self.store.get_registration_timeline(days=7)
        draw_canvas_bar_chart(cv1, reg_data, "Student Registration Growth (Last 7 Days)", 450, 180, ADM_BLUE)

        cv2_frame = tk.Frame(charts_row, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=8, pady=8)
        cv2_frame.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        cv2 = tk.Canvas(cv2_frame, bg=ADM_CARD, height=180, highlightthickness=0)
        cv2.pack(fill="both", expand=True)
        post_data = self.store.get_post_activity_timeline(days=7)
        draw_canvas_bar_chart(cv2, post_data, "Daily Post Activity Trend (Last 7 Days)", 450, 180, ADM_INDIGO)

        # Two Columns: Recent Registrations & Pending Reports
        cols = tk.Frame(body, bg=ADM_BG); cols.pack(fill="x", padx=16, pady=12)
        cols.columnconfigure(0, weight=1); cols.columnconfigure(1, weight=1)

        # Left: Recent Registrations
        left_box = tk.Frame(cols, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=14, pady=12)
        left_box.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        tk.Label(left_box, text="Recent Student Registrations", font=("Helvetica", 11, "bold"), fg=ADM_TEXT, bg=ADM_CARD).pack(anchor="w", pady=(0, 8))
        recent_users = sorted(self.store.users.values(), key=lambda u: u.get("ts", 0), reverse=True)[:5]
        for ru in recent_users:
            r = tk.Frame(left_box, bg=ADM_CARD); r.pack(fill="x", pady=4)
            status_dot = "🟢" if ru.get("status") == "active" else "🔴"
            tk.Label(r, text=f"{status_dot} {ru['name']} (@{ru['username']})", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left")
            tk.Label(r, text=f"{ru.get('prog', '')} · {ago(ru.get('ts', 0))}", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(side="right")

        # Right: High Engagement Students
        right_box = tk.Frame(cols, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=14, pady=12)
        right_box.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        tk.Label(right_box, text="Most Active Students", font=("Helvetica", 11, "bold"), fg=ADM_TEXT, bg=ADM_CARD).pack(anchor="w", pady=(0, 8))
        active_students = self.store.get_most_active_students(5)
        for un, name, score in active_students:
            r = tk.Frame(right_box, bg=ADM_CARD); r.pack(fill="x", pady=4)
            tk.Label(r, text=f"⭐ {name} (@{un})", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left")
            tk.Label(r, text=f"{score} interactions", font=FS, fg=ADM_YELLOW, bg=ADM_CARD).pack(side="right")

    # ========================================================
    # 2. STUDENT MANAGEMENT
    # ========================================================
    def render_students(self, parent):
        sf = AdminScrollFrame(parent); sf.pack(fill="both", expand=True)
        body = sf.inner

        # Header & Filter Bar
        tk.Label(body, text="Student Directory & Account Moderation", font=("Helvetica", 16, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 6))

        filter_bar = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=12, pady=10)
        filter_bar.pack(fill="x", padx=16, pady=6)

        # Trie Search Bar
        tk.Label(filter_bar, text="Search:", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left", padx=(0, 6))
        e_search = tk.Entry(filter_bar, textvariable=self.query_var, font=F, bg=ADM_BG, fg=ADM_TEXT, insertbackground=ADM_TEXT,
                            relief="flat", highlightthickness=1, highlightbackground=ADM_LINE, highlightcolor=ADM_BLUE, width=22)
        e_search.pack(side="left", ipady=4, padx=(0, 14))

        # Department Filter
        tk.Label(filter_bar, text="Programme:", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(side="left", padx=(0, 4))
        dept_vals = ["All"] + self.store.departments
        cb_dept = ttk.Combobox(filter_bar, textvariable=self.filter_dept_var, values=dept_vals, state="readonly", width=12)
        cb_dept.pack(side="left", padx=(0, 10))

        # Year Filter
        tk.Label(filter_bar, text="Year:", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(side="left", padx=(0, 4))
        year_vals = ["All"] + YEARS
        cb_year = ttk.Combobox(filter_bar, textvariable=self.filter_year_var, values=year_vals, state="readonly", width=10)
        cb_year.pack(side="left", padx=(0, 10))

        # Status Filter
        tk.Label(filter_bar, text="Status:", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(side="left", padx=(0, 4))
        status_vals = ["All", "Active", "Suspended", "Verified"]
        cb_status = ttk.Combobox(filter_bar, textvariable=self.filter_status_var, values=status_vals, state="readonly", width=10)
        cb_status.pack(side="left")

        # Container for student list
        list_container = tk.Frame(body, bg=ADM_BG); list_container.pack(fill="x", padx=16, pady=10)

        def redraw_students(*_):
            for w in list_container.winfo_children(): w.destroy()
            q = self.query_var.get().strip().lower()
            dept = self.filter_dept_var.get()
            yr = self.filter_year_var.get()
            st = self.filter_status_var.get()

            # Trie-assisted lookup for students
            if q:
                matched_users = set()
                for refs in self.store.user_trie.starts_with(q).values():
                    matched_users |= refs
                candidates = [u for u in self.store.users.values() if u["username"] in matched_users or q in u["name"].lower() or q in u.get("email", "").lower()]
            else:
                candidates = list(self.store.users.values())

            # Filters
            filtered = []
            for u in candidates:
                if dept != "All" and u.get("prog") != dept: continue
                if yr != "All" and u.get("year") != yr: continue
                if st == "Active" and u.get("status") != "active": continue
                if st == "Suspended" and u.get("status") != "suspended": continue
                if st == "Verified" and not u.get("verified"): continue
                filtered.append(u)

            filtered.sort(key=lambda x: x.get("name", "").lower())

            tk.Label(list_container, text=f"Displaying {len(filtered)} student(s)", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w", pady=(0, 6))

            if not filtered:
                tk.Label(list_container, text="No students match the criteria.", fg=ADM_MUTED, bg=ADM_BG, pady=20).pack()
                return

            for u in filtered:
                self.student_card(list_container, u)

        self.query_var.trace_add("write", redraw_students)
        self.filter_dept_var.trace_add("write", redraw_students)
        self.filter_year_var.trace_add("write", redraw_students)
        self.filter_status_var.trace_add("write", redraw_students)
        redraw_students()

    def student_card(self, parent, u):
        un = u["username"]
        card = tk.Frame(parent, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=12, pady=10)
        card.pack(fill="x", pady=4)

        # Avatar Initial
        initial = u.get("name", un)[:1].upper()
        cv = tk.Canvas(card, width=38, height=38, bg=ADM_CARD, highlightthickness=0)
        cv.pack(side="left")
        cv.create_oval(2, 2, 36, 36, fill=user_color(un), outline="")
        cv.create_text(19, 19, text=initial, fill="white", font=("Helvetica", 12, "bold"))

        info = tk.Frame(card, bg=ADM_CARD); info.pack(side="left", padx=12, fill="x", expand=True)
        top_line = tk.Frame(info, bg=ADM_CARD); top_line.pack(anchor="w")
        tk.Label(top_line, text=u["name"], font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left")
        if u.get("verified"):
            tk.Label(top_line, text=" ✓ Verified", font=("Helvetica", 9, "bold"), fg=ADM_BLUE, bg=ADM_CARD).pack(side="left", padx=6)
        if u.get("status") == "suspended":
            tk.Label(top_line, text=" [SUSPENDED]", font=("Helvetica", 9, "bold"), fg=ADM_RED, bg=ADM_CARD).pack(side="left", padx=6)

        sub_text = f"@{un} · {u.get('email', '')} · {u.get('prog', '')}, {u.get('year', '')} · Joined: {fmt_date(u.get('ts', 0))}"
        tk.Label(info, text=sub_text, font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(2, 0))

        # Actions on right
        actions = tk.Frame(card, bg=ADM_CARD); actions.pack(side="right")
        
        # Verify toggle
        is_ver = u.get("verified", False)
        adm_btn(actions, "Unverify" if is_ver else "Verify", lambda: self.toggle_verify(un, not is_ver), "ghost").pack(side="left", padx=3)

        # Suspend / Reactivate
        if u.get("status") == "suspended":
            adm_btn(actions, "Reactivate", lambda: self.do_reactivate(un), "success").pack(side="left", padx=3)
        else:
            adm_btn(actions, "Suspend", lambda: self.open_suspend_dialog(un), "warning").pack(side="left", padx=3)

        # Delete student
        adm_btn(actions, "Delete", lambda: self.do_delete_student(un), "danger").pack(side="left", padx=3)

    def toggle_verify(self, username, is_verified):
        ok, msg = self.store.set_user_verified(self.session, username, is_verified)
        if ok: messagebox.showinfo("Verification Status", msg)
        self.refresh()

    def open_suspend_dialog(self, username):
        reason = simpledialog.askstring("Suspend Student", f"Enter reason for suspending student @{username}:", parent=self)
        if reason is not None:
            ok, msg = self.store.suspend_user(self.session, username, reason.strip())
            if ok: messagebox.showinfo("Suspension", msg)
            else: messagebox.showerror("Suspension Error", msg)
            self.refresh()

    def do_reactivate(self, username):
        if messagebox.askyesno("Reactivate Student", f"Reactivate account for @{username}?"):
            ok, msg = self.store.reactivate_user(self.session, username)
            if ok: messagebox.showinfo("Reactivated", msg)
            self.refresh()

    def do_delete_student(self, username):
        name = self.store.users.get(username, {}).get("name", username)
        if messagebox.askyesno("Confirm Deletion", f"Permanently delete student {name} (@{username})?\n\nThis will remove all posts, comments, connections and messages associated with this account. This cannot be undone.", icon="warning"):
            confirm = simpledialog.askstring("Security Check", f"Type '{username}' to permanently confirm deletion:", parent=self)
            if confirm == username:
                ok, msg = self.store.admin_delete_user(self.session, username)
                if ok: messagebox.showinfo("Deleted", msg)
                self.refresh()
            else:
                messagebox.showinfo("Cancelled", "Confirmation mismatch. Account not deleted.")

    # ========================================================
    # 3. POST MODERATION
    # ========================================================
    def render_posts(self, parent):
        sf = AdminScrollFrame(parent); sf.pack(fill="both", expand=True)
        body = sf.inner

        tk.Label(body, text="Campus Feed & Post Moderation", font=("Helvetica", 16, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 6))

        bar = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=12, pady=10)
        bar.pack(fill="x", padx=16, pady=6)

        tk.Label(bar, text="Filter Posts:", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left", padx=(0, 8))
        e_post_search = tk.Entry(bar, textvariable=self.query_var, font=F, bg=ADM_BG, fg=ADM_TEXT, insertbackground=ADM_TEXT,
                                 relief="flat", highlightthickness=1, highlightbackground=ADM_LINE, highlightcolor=ADM_BLUE, width=32)
        e_post_search.pack(side="left", ipady=4)
        tk.Label(bar, text="(Search by text or author username)", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(side="left", padx=8)

        container = tk.Frame(body, bg=ADM_BG); container.pack(fill="x", padx=16, pady=10)

        def redraw_posts(*_):
            for w in container.winfo_children(): w.destroy()
            q = self.query_var.get().strip().lower()
            all_posts = list(self.store.feed)
            if q:
                all_posts = [p for p in all_posts if q in p.get("text", "").lower() or q in p.get("by", "").lower()]

            tk.Label(container, text=f"Displaying {len(all_posts)} post(s)", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w", pady=(0, 6))

            if not all_posts:
                tk.Label(container, text="No posts found matching search.", fg=ADM_MUTED, bg=ADM_BG, pady=20).pack()
                return

            for p in all_posts:
                self.admin_post_card(container, p)

        self.query_var.trace_add("write", redraw_posts)
        redraw_posts()

    def admin_post_card(self, parent, p):
        card = tk.Frame(parent, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=14, pady=12)
        card.pack(fill="x", pady=6)

        top = tk.Frame(card, bg=ADM_CARD); top.pack(fill="x")
        author = p.get("by", "unknown")
        u_rec = self.store.users.get(author, {})
        author_name = u_rec.get("name", author)
        
        tk.Label(top, text=f"{author_name} (@{author})", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left")
        sub = f" · {fmt_date(p.get('ts', 0))} · {len(p.get('likes', []))} Likes · {len(self.store.comments_of(p['id']))} Comments"
        tk.Label(top, text=sub, font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(side="left", padx=6)

        # Right actions
        acts = tk.Frame(top, bg=ADM_CARD); acts.pack(side="right")
        adm_btn(acts, "View Comments", lambda: self.open_comments_moderator(p), "ghost").pack(side="left", padx=4)
        adm_btn(acts, "Delete Post", lambda: self.do_delete_post(p["id"]), "danger").pack(side="left", padx=4)

        if p.get("text"):
            tk.Label(card, text=p["text"], font=F, fg=ADM_TEXT, bg=ADM_CARD, wraplength=760, justify="left").pack(anchor="w", pady=(8, 4))

        if p.get("att"):
            att_text = f"Attachments ({len(p['att'])}): " + ", ".join([a.get("n", "") for a in p["att"]])
            tk.Label(card, text=att_text, font=FS, fg=ADM_BLUE, bg=ADM_CARD).pack(anchor="w", pady=(2, 0))

    def do_delete_post(self, pid):
        reason = simpledialog.askstring("Delete Post", "Reason for post deletion (sent to author):", parent=self)
        if reason is not None:
            ok, msg = self.store.admin_delete_post(self.session, pid, reason.strip() or "Content guidelines violation")
            if ok: messagebox.showinfo("Post Deleted", msg)
            self.refresh()

    def open_comments_moderator(self, p):
        dlg = tk.Toplevel(self)
        dlg.title(f"Comments for Post #{p['id']}")
        dlg.geometry("640x520")
        dlg.configure(bg=ADM_BG, padx=16, pady=16)
        dlg.transient(self)

        tk.Label(dlg, text="Comment Moderation", font=("Helvetica", 14, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w")
        tk.Label(dlg, text=f"Author: @{p['by']} · Post snippet: {snip(p.get('text', ''), 50)}", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w", pady=(2, 10))

        sf = AdminScrollFrame(dlg); sf.pack(fill="both", expand=True)
        tree = self.store.comment_tree(p["id"])

        if not tree:
            tk.Label(sf.inner, text="No comments on this post.", fg=ADM_MUTED, bg=ADM_BG, pady=20).pack()
            return

        for cmt, depth in tree:
            row = tk.Frame(sf.inner, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=10, pady=8)
            row.pack(fill="x", padx=(depth * 20, 0), pady=3)
            
            top = tk.Frame(row, bg=ADM_CARD); top.pack(fill="x")
            tk.Label(top, text=f"@{cmt['by']} · {ago(cmt.get('ts', 0))}", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left")
            
            def rm(cid=cmt["id"]):
                if messagebox.askyesno("Delete Comment", "Delete this comment and its replies?"):
                    self.store.admin_delete_comment(self.session, cid, "Violation of community rules")
                    dlg.destroy()
                    self.open_comments_moderator(p)
            adm_btn(top, "Delete", rm, "danger").pack(side="right")
            
            if cmt.get("text"):
                tk.Label(row, text=cmt["text"], font=F, fg=ADM_TEXT, bg=ADM_CARD, wraplength=520, justify="left").pack(anchor="w", pady=(4, 0))

    # ========================================================
    # 4. REPORTS & COMPLAINTS MANAGEMENT (FIFO QUEUE)
    # ========================================================
    def render_reports(self, parent):
        sf = AdminScrollFrame(parent); sf.pack(fill="both", expand=True)
        body = sf.inner

        tk.Label(body, text="Student Reports & Grievance Moderation", font=("Helvetica", 16, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 6))

        # Action & Filter Bar
        bar = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=12, pady=10)
        bar.pack(fill="x", padx=16, pady=6)

        # FIFO Queue Action
        pending_count = len(self.store.pending_reports_queue)
        adm_btn(bar, f"▶ Process Next in Queue (FIFO) [{pending_count} Pending]", self.process_next_fifo_report, "warning").pack(side="left", padx=(0, 16))

        tk.Label(bar, text="Filter Status:", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left", padx=(0, 6))
        cb_rep = ttk.Combobox(bar, textvariable=self.report_status_var, values=["All", "Pending", "Under Review", "Resolved", "Dismissed"], state="readonly", width=14)
        cb_rep.pack(side="left")

        container = tk.Frame(body, bg=ADM_BG); container.pack(fill="x", padx=16, pady=10)

        def redraw_reports(*_):
            for w in container.winfo_children(): w.destroy()
            st = self.report_status_var.get()
            reps = sorted(self.store.reports, key=lambda x: x.get("ts", 0), reverse=True)
            if st != "All":
                reps = [r for r in reps if r.get("status") == st]

            tk.Label(container, text=f"Total: {len(reps)} report(s)", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w", pady=(0, 6))

            if not reps:
                tk.Label(container, text="No reports currently registered.", fg=ADM_MUTED, bg=ADM_BG, pady=20).pack()
                return

            for r in reps:
                self.report_card(container, r)

        self.report_status_var.trace_add("write", redraw_reports)
        redraw_reports()

    def process_next_fifo_report(self):
        if self.store.pending_reports_queue.empty():
            return messagebox.showinfo("Queue Empty", "No pending reports in the FIFO queue.")
        report = self.store.pending_reports_queue.peek()
        self.open_report_action_modal(report)

    def report_card(self, parent, r):
        card = tk.Frame(parent, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=14, pady=12)
        card.pack(fill="x", pady=6)

        top = tk.Frame(card, bg=ADM_CARD); top.pack(fill="x")
        status = r.get("status", "Pending")
        badge_col = ADM_RED if status == "Pending" else (ADM_YELLOW if status == "Under Review" else ADM_GREEN)
        
        tk.Label(top, text=f"Report #{r['id']} · {r.get('reason', '')}", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left")
        tk.Label(top, text=f" [{status}] ", font=("Helvetica", 9, "bold"), fg=badge_col, bg=ADM_CARD).pack(side="left", padx=6)
        tk.Label(top, text=fmt_date(r.get("ts", 0)), font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(side="right")

        details_line = f"Target Type: {r.get('target_type', '').upper()} · Target ID: {r.get('target_id', '')} · Reported by: @{r.get('reporter', '')}"
        tk.Label(card, text=details_line, font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(4, 2))

        if r.get("details"):
            tk.Label(card, text=f"Remarks: \"{r['details']}\"", font=F, fg=ADM_TEXT, bg=ADM_CARD).pack(anchor="w", pady=(2, 4))

        if r.get("resolution_note"):
            tk.Label(card, text=f"Resolution Note: {r['resolution_note']}", font=("Helvetica", 9, "italic"), fg=ADM_GREEN, bg=ADM_CARD).pack(anchor="w")

        acts = tk.Frame(card, bg=ADM_CARD); acts.pack(fill="x", pady=(8, 0))
        adm_btn(acts, "Take Action", lambda: self.open_report_action_modal(r), "primary").pack(side="left", padx=4)
        if status != "Under Review":
            adm_btn(acts, "Mark Under Review", lambda: self.set_rep_status(r["id"], "Under Review"), "ghost").pack(side="left", padx=4)
        if status != "Dismissed":
            adm_btn(acts, "Dismiss", lambda: self.set_rep_status(r["id"], "Dismissed", "Invalid or unsubstantiated complaint"), "ghost").pack(side="left", padx=4)

    def set_rep_status(self, report_id, new_status, note=""):
        ok, msg = self.store.update_report_status(self.session, report_id, new_status, note)
        if ok: messagebox.showinfo("Report Updated", msg)
        self.refresh()

    def open_report_action_modal(self, r):
        dlg = tk.Toplevel(self)
        dlg.title(f"Moderate Report #{r['id']}")
        dlg.geometry("520x420")
        dlg.configure(bg=ADM_BG, padx=20, pady=18)
        dlg.transient(self)

        tk.Label(dlg, text=f"Resolve Report #{r['id']}", font=("Helvetica", 14, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w")
        tk.Label(dlg, text=f"Target: {r['target_type'].upper()} ({r['target_id']}) · Reason: {r['reason']}", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w", pady=(2, 10))

        # Direct Actions Frame
        box = tk.Frame(dlg, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=12, pady=12)
        box.pack(fill="x", pady=6)

        tk.Label(box, text="Available Moderation Actions:", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(anchor="w", pady=(0, 6))

        # Target user determination
        target_un = r["target_id"] if r["target_type"] == "user" else None
        if not target_un and r["target_type"] == "post":
            p = self.store.get_post(r["target_id"])
            if p: target_un = p.get("by")
        elif not target_un and r["target_type"] == "comment":
            c = self.store.comments.get(r["target_id"])
            if c: target_un = c.get("by")

        # Warn button
        if target_un:
            def warn():
                reason = simpledialog.askstring("Warn Student", f"Enter official warning message for @{target_un}:", parent=dlg)
                if reason:
                    self.store.warn_user(self.session, target_un, reason, r["id"])
                    dlg.destroy()
                    self.refresh()
            adm_btn(box, f"Issue Official Warning to @{target_un}", warn, "warning").pack(fill="x", pady=3)

            def susp():
                reason = simpledialog.askstring("Suspend Student", f"Enter suspension reason for @{target_un}:", parent=dlg)
                if reason:
                    self.store.suspend_user(self.session, target_un, reason)
                    self.store.update_report_status(self.session, r["id"], "Resolved", f"Suspended violator @{target_un}")
                    dlg.destroy()
                    self.refresh()
            adm_btn(box, f"Suspend Student @{target_un}", susp, "danger").pack(fill="x", pady=3)

        # Delete violating post / comment
        if r["target_type"] == "post":
            def del_p():
                self.store.admin_delete_post(self.session, r["target_id"], "Removed in response to verified report")
                self.store.update_report_status(self.session, r["id"], "Resolved", "Deleted violating post")
                dlg.destroy()
                self.refresh()
            adm_btn(box, "Delete Violating Post", del_p, "danger").pack(fill="x", pady=3)

        elif r["target_type"] == "comment":
            def del_c():
                self.store.admin_delete_comment(self.session, r["target_id"], "Removed in response to verified report")
                self.store.update_report_status(self.session, r["id"], "Resolved", "Deleted violating comment")
                dlg.destroy()
                self.refresh()
            adm_btn(box, "Delete Violating Comment", del_c, "danger").pack(fill="x", pady=3)

        # General Resolution
        res_frame = tk.Frame(dlg, bg=ADM_BG); res_frame.pack(fill="x", pady=(10, 0))
        tk.Label(res_frame, text="Resolution Note / Remarks:", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w")
        e_note = tk.Entry(res_frame, font=F, bg=ADM_CARD, fg=ADM_TEXT, insertbackground=ADM_TEXT, relief="flat", highlightthickness=1, highlightbackground=ADM_LINE)
        e_note.pack(fill="x", ipady=5, pady=(2, 8))

        def resolve_it():
            note = e_note.get().strip() or "Resolved by administrator."
            self.store.update_report_status(self.session, r["id"], "Resolved", note)
            dlg.destroy()
            self.refresh()
        adm_btn(res_frame, "Mark as Resolved ✓", resolve_it, "success").pack(fill="x")

    # ========================================================
    # 5. DEPARTMENTS & COURSES
    # ========================================================
    def render_departments(self, parent):
        sf = AdminScrollFrame(parent); sf.pack(fill="both", expand=True)
        body = sf.inner

        tk.Label(body, text="Department & Academic Programme Management", font=("Helvetica", 16, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 6))

        bar = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=12, pady=10)
        bar.pack(fill="x", padx=16, pady=6)
        adm_btn(bar, "+ Add New Department", self.add_dept_dialog, "primary").pack(side="left")

        container = tk.Frame(body, bg=ADM_BG); container.pack(fill="x", padx=16, pady=10)

        for dept in self.store.departments:
            enrolled = [u for u in self.store.users.values() if u.get("prog") == dept]
            count = len(enrolled)

            card = tk.Frame(container, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=14, pady=12)
            card.pack(fill="x", pady=5)

            top = tk.Frame(card, bg=ADM_CARD); top.pack(fill="x")
            tk.Label(top, text=f"🏛️ {dept}", font=("Helvetica", 12, "bold"), fg=ADM_TEXT, bg=ADM_CARD).pack(side="left")
            tk.Label(top, text=f"{count} Student{'s' if count != 1 else ''} Enrolled", font=FB, fg=ADM_BLUE, bg=ADM_CARD).pack(side="left", padx=12)

            acts = tk.Frame(top, bg=ADM_CARD); acts.pack(side="right")
            adm_btn(acts, "Edit Name", lambda d=dept: self.edit_dept_dialog(d), "ghost").pack(side="left", padx=4)
            adm_btn(acts, "Remove", lambda d=dept: self.delete_dept_dialog(d), "danger").pack(side="left", padx=4)

            # Year-wise breakdown
            year_counts = {yr: 0 for yr in YEARS}
            for u in enrolled:
                y = u.get("year")
                if y in year_counts: year_counts[y] += 1
            breakdown = " · ".join([f"{yr}: {cnt}" for yr, cnt in year_counts.items() if cnt > 0]) or "No active enrollments"
            tk.Label(card, text=f"Year breakdown: {breakdown}", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(6, 0))

    def add_dept_dialog(self):
        name = simpledialog.askstring("Add Department", "Enter Department / Programme Name (e.g. B.Tech, MBA):", parent=self)
        if name:
            ok, msg = self.store.add_department(self.session, name.strip())
            if ok: messagebox.showinfo("Department Added", msg)
            else: messagebox.showerror("Error", msg)
            self.refresh()

    def edit_dept_dialog(self, old_name):
        new_name = simpledialog.askstring("Edit Department", f"Enter new name for '{old_name}':", initialvalue=old_name, parent=self)
        if new_name and new_name.strip() != old_name:
            ok, msg = self.store.edit_department(self.session, old_name, new_name.strip())
            if ok: messagebox.showinfo("Department Updated", msg)
            else: messagebox.showerror("Error", msg)
            self.refresh()

    def delete_dept_dialog(self, name):
        if messagebox.askyesno("Delete Department", f"Are you sure you want to remove department '{name}'?"):
            ok, msg = self.store.delete_department(self.session, name)
            if ok: messagebox.showinfo("Department Removed", msg)
            else: messagebox.showerror("Deletion Blocked", msg)
            self.refresh()

    # ========================================================
    # 6. ANNOUNCEMENT MANAGEMENT
    # ========================================================
    def render_announcements(self, parent):
        sf = AdminScrollFrame(parent); sf.pack(fill="both", expand=True)
        body = sf.inner

        tk.Label(body, text="Campus Announcements & Broadcast System", font=("Helvetica", 16, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 6))

        bar = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=12, pady=10)
        bar.pack(fill="x", padx=16, pady=6)
        adm_btn(bar, "📢 Create New Announcement", self.open_announcement_dialog, "primary").pack(side="left")

        container = tk.Frame(body, bg=ADM_BG); container.pack(fill="x", padx=16, pady=10)
        anns = list(self.store.announcements)

        tk.Label(container, text=f"Total Published Announcements: {len(anns)}", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w", pady=(0, 6))

        if not anns:
            tk.Label(container, text="No announcements published yet.", fg=ADM_MUTED, bg=ADM_BG, pady=20).pack()
            return

        for ann in anns:
            card = tk.Frame(container, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=14, pady=12)
            card.pack(fill="x", pady=6)

            prio = ann.get("priority", "Normal")
            col = ADM_RED if prio == "Urgent" else (ADM_YELLOW if prio == "Important" else ADM_BLUE)

            top = tk.Frame(card, bg=ADM_CARD); top.pack(fill="x")
            tk.Label(top, text=f"📢 {ann.get('title', '')}", font=("Helvetica", 12, "bold"), fg=ADM_TEXT, bg=ADM_CARD).pack(side="left")
            tk.Label(top, text=f" [{prio.upper()}] ", font=("Helvetica", 9, "bold"), fg=col, bg=ADM_CARD).pack(side="left", padx=6)
            tk.Label(top, text=fmt_date(ann.get("ts", 0)), font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(side="right")

            target_info = f"Target Audience: Department={ann.get('dept', 'All')} · Academic Year={ann.get('year', 'All')} · Published by: {ann.get('by', '')}"
            tk.Label(card, text=target_info, font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(2, 4))
            tk.Label(card, text=ann.get("content", ""), font=F, fg=ADM_TEXT, bg=ADM_CARD, wraplength=760, justify="left").pack(anchor="w", pady=(4, 6))

            acts = tk.Frame(card, bg=ADM_CARD); acts.pack(fill="x")
            adm_btn(acts, "Delete Announcement", lambda aid=ann["id"]: self.delete_ann_dialog(aid), "danger").pack(side="right")

    def open_announcement_dialog(self):
        dlg = tk.Toplevel(self)
        dlg.title("Create Campus Announcement")
        dlg.geometry("540x480")
        dlg.configure(bg=ADM_BG, padx=20, pady=18)
        dlg.transient(self)

        tk.Label(dlg, text="Broadcast Campus Announcement", font=("Helvetica", 14, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w")
        tk.Label(dlg, text="Targeted students will receive notifications in real-time.", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w", pady=(2, 10))

        # Title
        tk.Label(dlg, text="Announcement Title:", font=FB, fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", pady=(4, 2))
        e_title = tk.Entry(dlg, font=F, bg=ADM_CARD, fg=ADM_TEXT, insertbackground=ADM_TEXT, relief="flat", highlightthickness=1, highlightbackground=ADM_LINE)
        e_title.pack(fill="x", ipady=5)

        # Priority & Target Row
        row = tk.Frame(dlg, bg=ADM_BG); row.pack(fill="x", pady=8)
        
        v_prio = tk.StringVar(value="Normal")
        p_frame = tk.Frame(row, bg=ADM_BG); p_frame.pack(side="left", fill="x", expand=True, padx=(0, 4))
        tk.Label(p_frame, text="Priority:", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w")
        ttk.Combobox(p_frame, textvariable=v_prio, values=["Normal", "Important", "Urgent"], state="readonly").pack(fill="x", ipady=3)

        v_dept = tk.StringVar(value="All")
        d_frame = tk.Frame(row, bg=ADM_BG); d_frame.pack(side="left", fill="x", expand=True, padx=(4, 4))
        tk.Label(d_frame, text="Target Dept:", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w")
        ttk.Combobox(d_frame, textvariable=v_dept, values=["All"] + self.store.departments, state="readonly").pack(fill="x", ipady=3)

        v_year = tk.StringVar(value="All")
        y_frame = tk.Frame(row, bg=ADM_BG); y_frame.pack(side="left", fill="x", expand=True, padx=(4, 0))
        tk.Label(y_frame, text="Target Year:", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w")
        ttk.Combobox(y_frame, textvariable=v_year, values=["All"] + YEARS, state="readonly").pack(fill="x", ipady=3)

        # Content
        tk.Label(dlg, text="Announcement Content:", font=FB, fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", pady=(6, 2))
        t_content = tk.Text(dlg, height=6, font=F, bg=ADM_CARD, fg=ADM_TEXT, insertbackground=ADM_TEXT, relief="flat", highlightthickness=1, highlightbackground=ADM_LINE)
        t_content.pack(fill="x", pady=4)

        def publish():
            title = e_title.get().strip()
            content = t_content.get("1.0", "end").strip()
            if not title or not content:
                return messagebox.showerror("Validation", "Both title and content are required.", parent=dlg)
            ok, res = self.store.create_announcement(self.session, title, content, v_prio.get(), v_dept.get(), v_year.get())
            if ok:
                dlg.destroy()
                messagebox.showinfo("Published", f"Announcement '{title}' published and notifications dispatched.")
                self.refresh()

        btn_row = tk.Frame(dlg, bg=ADM_BG); btn_row.pack(fill="x", pady=(12, 0))
        adm_btn(btn_row, "Publish Announcement", publish, "primary").pack(side="left")
        adm_btn(btn_row, "Cancel", dlg.destroy, "ghost").pack(side="left", padx=8)

    def delete_ann_dialog(self, ann_id):
        if messagebox.askyesno("Delete Announcement", "Remove this campus announcement?"):
            ok, msg = self.store.delete_announcement(self.session, ann_id)
            if ok: messagebox.showinfo("Deleted", msg)
            self.refresh()

    # ========================================================
    # 7. ACTIVITY MONITORING
    # ========================================================
    def render_activity(self, parent):
        sf = AdminScrollFrame(parent); sf.pack(fill="both", expand=True)
        body = sf.inner

        tk.Label(body, text="Campus Activity & Engagement Monitoring", font=("Helvetica", 16, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 6))

        # Privacy notice
        priv_banner = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_BLUE, padx=12, pady=8)
        priv_banner.pack(fill="x", padx=16, pady=4)
        tk.Label(priv_banner, text="🔒 Strict Privacy Protection Policy Active", font=("Helvetica", 9, "bold"), fg=ADM_BLUE, bg=ADM_CARD).pack(anchor="w")
        tk.Label(priv_banner, text="Private student message contents are strictly protected and never displayed. Only aggregated traffic volume is shown.", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w")

        # Aggregate Messaging Statistics
        msg_stats = self.store.get_aggregate_message_stats()
        m_row = tk.Frame(body, bg=ADM_BG); m_row.pack(fill="x", padx=16, pady=10)
        m_row.columnconfigure(0, weight=1); m_row.columnconfigure(1, weight=1)
        m_row.columnconfigure(2, weight=1); m_row.columnconfigure(3, weight=1)

        c1 = self.stat_card(m_row, "Total Messages Sent", msg_stats["total_messages"], "✉️", ADM_BLUE)
        c2 = self.stat_card(m_row, "Messages Sent Today", msg_stats["messages_today"], "📅", ADM_GREEN)
        c3 = self.stat_card(m_row, "Active Chat Conversations", msg_stats["active_conversations"], "💬", ADM_INDIGO)
        c4 = self.stat_card(m_row, "Avg Msgs / Student", msg_stats["avg_per_student"], "📊", ADM_PURPLE)

        c1.grid(row=0, column=0, sticky="nsew", padx=4)
        c2.grid(row=0, column=1, sticky="nsew", padx=4)
        c3.grid(row=0, column=2, sticky="nsew", padx=4)
        c4.grid(row=0, column=3, sticky="nsew", padx=4)

        # Popular Posts Section
        tk.Label(body, text="Most Engaging Campus Posts", font=("Helvetica", 12, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(14, 6))
        pop_posts = self.store.get_most_popular_posts(4)
        for p in pop_posts:
            self.admin_post_card(body, p)

        # Suspended Accounts Audit Section
        suspended = [u for u in self.store.users.values() if u.get("status") == "suspended"]
        tk.Label(body, f"Suspended Accounts Audit ({len(suspended)})", font=("Helvetica", 12, "bold"), fg=ADM_RED if suspended else ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 6))
        if not suspended:
            tk.Label(body, "No accounts currently suspended.", font=FS, fg=ADM_MUTED, bg=ADM_BG, padx=16).pack(anchor="w")
        else:
            for su in suspended:
                s_card = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_RED, padx=12, pady=10)
                s_card.pack(fill="x", padx=16, pady=4)
                tk.Label(s_card, text=f"🚫 {su['name']} (@{su['username']}) - Suspended", font=FB, fg=ADM_RED, bg=ADM_CARD).pack(anchor="w")
                tk.Label(s_card, text=f"Reason: {su.get('suspension_reason', 'N/A')}", font=F, fg=ADM_TEXT, bg=ADM_CARD).pack(anchor="w", pady=(2, 0))
                adm_btn(s_card, "Reactivate Account", lambda un=su["username"]: self.do_reactivate(un), "success").pack(anchor="e")

    # ========================================================
    # 8. CONNECTION GRAPH ANALYTICS (DSA GRAPH & BFS)
    # ========================================================
    def render_graph(self, parent):
        sf = AdminScrollFrame(parent); sf.pack(fill="both", expand=True)
        body = sf.inner

        tk.Label(body, text="Student Connection Network Analysis (Graph & BFS)", font=("Helvetica", 16, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 6))

        # Metrics Card
        metrics = self.store.graph_network_metrics()
        grid = tk.Frame(body, bg=ADM_BG); grid.pack(fill="x", padx=16, pady=6)
        for i in range(4): grid.columnconfigure(i, weight=1)

        c1 = self.stat_card(grid, "Network Nodes (Students)", metrics["nodes"], "🔵", ADM_BLUE)
        c2 = self.stat_card(grid, "Network Edges (Connections)", metrics["edges"], "🔗", ADM_INDIGO)
        c3 = self.stat_card(grid, "Average Degree", metrics["avg_degree"], "📐", ADM_GREEN)
        c4 = self.stat_card(grid, "Connected Components", metrics["components"], "🌐", ADM_PURPLE)

        c1.grid(row=0, column=0, sticky="nsew", padx=4)
        c2.grid(row=0, column=1, sticky="nsew", padx=4)
        c3.grid(row=0, column=2, sticky="nsew", padx=4)
        c4.grid(row=0, column=3, sticky="nsew", padx=4)

        # BFS Shortest Connection Path Finder
        path_box = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=16, pady=14)
        path_box.pack(fill="x", padx=16, pady=14)

        tk.Label(path_box, text="🕸️ Shortest Path Finder (Breadth-First Search Algorithm)", font=("Helvetica", 12, "bold"), fg=ADM_BLUE, bg=ADM_CARD).pack(anchor="w")
        tk.Label(path_box, text="Demonstrates graph traversal using a Queue to find the minimum degrees of separation between any two students.", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(2, 10))

        selectors = tk.Frame(path_box, bg=ADM_CARD); selectors.pack(fill="x", pady=6)
        user_list = sorted(list(self.store.users.keys()))
        
        v_u1, v_u2 = tk.StringVar(), tk.StringVar()
        if len(user_list) >= 2:
            v_u1.set(user_list[0]); v_u2.set(user_list[1])

        tk.Label(selectors, text="Start Student:", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left", padx=(0, 6))
        cb_u1 = ttk.Combobox(selectors, textvariable=v_u1, values=user_list, state="readonly", width=18)
        cb_u1.pack(side="left", padx=(0, 16))

        tk.Label(selectors, text="Target Student:", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left", padx=(0, 6))
        cb_u2 = ttk.Combobox(selectors, textvariable=v_u2, values=user_list, state="readonly", width=18)
        cb_u2.pack(side="left", padx=(0, 16))

        result_frame = tk.Frame(path_box, bg=ADM_BG, highlightthickness=1, highlightbackground=ADM_LINE, padx=12, pady=10)
        
        def run_bfs():
            for w in result_frame.winfo_children(): w.destroy()
            result_frame.pack(fill="x", pady=(12, 0))
            u1, u2 = v_u1.get(), v_u2.get()
            if not u1 or not u2: return
            
            path, dist, expl = self.store.bfs_shortest_path(u1, u2)
            if not path:
                tk.Label(result_frame, text=f"❌ No Path: {expl}", font=FB, fg=ADM_RED, bg=ADM_BG).pack(anchor="w")
            else:
                tk.Label(result_frame, text=f"✓ Shortest Path Found ({dist} Degree{'s' if dist != 1 else ''} of Separation):", font=("Helvetica", 11, "bold"), fg=ADM_GREEN, bg=ADM_BG).pack(anchor="w")
                path_str = "  →  ".join([f"@{node} ({self.store.users[node]['name']})" for node in path])
                tk.Label(result_frame, text=path_str, font=("Helvetica", 10, "bold"), fg=ADM_BLUE, bg=ADM_BG, wraplength=700, justify="left").pack(anchor="w", pady=(6, 2))
                tk.Label(result_frame, text=f"Algorithmic explanation: {expl} BFS explored neighbor vertices level-by-level using a FIFO Queue to guarantee minimal path distance.", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w", pady=(4, 0))

        adm_btn(selectors, "Find Shortest Path (BFS)", run_bfs, "primary").pack(side="left")

        # Top Campus Hubs (Degree Centrality)
        hubs_frame = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=16, pady=14)
        hubs_frame.pack(fill="x", padx=16, pady=(6, 16))
        tk.Label(hubs_frame, text="Top Campus Network Hubs (Highest Degree Centrality)", font=("Helvetica", 11, "bold"), fg=ADM_TEXT, bg=ADM_CARD).pack(anchor="w", pady=(0, 8))
        
        for h in metrics.get("hubs", []):
            hr = tk.Frame(hubs_frame, bg=ADM_CARD); hr.pack(fill="x", pady=3)
            tk.Label(hr, text=f"🔵 {h['name']} (@{h['username']})", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left")
            tk.Label(hr, text=f"{h['degree']} connections (Degree={h['degree']})", font=FS, fg=ADM_BLUE, bg=ADM_CARD).pack(side="right")

    # ========================================================
    # 9. ADMIN ACTIVITY LOG (DOUBLY LINKED LIST)
    # ========================================================
    def render_logs(self, parent):
        sf = AdminScrollFrame(parent); sf.pack(fill="both", expand=True)
        body = sf.inner

        tk.Label(body, text="Persistent Administrator Activity Audit Trail", font=("Helvetica", 16, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 6))
        tk.Label(body, text="Powered by custom DoublyLinkedList for bidirectional audit traversal. All admin operations are cryptographically verified and recorded.", font=FS, fg=ADM_MUTED, bg=ADM_BG).pack(anchor="w", padx=16, pady=(0, 10))

        logs_list = list(self.store.admin_logs)
        tk.Label(body, f"Total Logged Actions: {len(logs_list)}", font=FS, fg=ADM_MUTED, bg=ADM_BG, padx=16).pack(anchor="w", pady=(0, 6))

        if not logs_list:
            tk.Label(body, "No activity logged yet.", fg=ADM_MUTED, bg=ADM_BG, pady=20).pack()
            return

        for log in logs_list:
            card = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=12, pady=10)
            card.pack(fill="x", padx=16, pady=4)

            top = tk.Frame(card, bg=ADM_CARD); top.pack(fill="x")
            act = log.get("action", "")
            act_col = ADM_RED if "DELETE" in act or "SUSPEND" in act else (ADM_GREEN if "VERIFY" in act or "REACTIVATE" in act else ADM_BLUE)

            tk.Label(top, text=f"[{act}]", font=("Helvetica", 9, "bold"), fg=act_col, bg=ADM_CARD).pack(side="left")
            tk.Label(top, text=f"  Target: {log.get('target_type', '').upper()} ({log.get('target_id', '')})", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(side="left")
            tk.Label(top, text=fmt_date(log.get("ts", 0)), font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(side="right")

            tk.Label(card, text=log.get("details", ""), font=F, fg=ADM_TEXT, bg=ADM_CARD, wraplength=760, justify="left").pack(anchor="w", pady=(4, 0))
            tk.Label(card, text=f"Admin: {log.get('admin', '')}", font=("Helvetica", 8), fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(2, 0))

    # ========================================================
    # 10. ADMIN SETTINGS & LOGOUT
    # ========================================================
    def render_settings(self, parent):
        sf = AdminScrollFrame(parent); sf.pack(fill="both", expand=True)
        body = sf.inner

        tk.Label(body, text="Administrator Profile & Security Settings", font=("Helvetica", 16, "bold"), fg=ADM_TEXT, bg=ADM_BG).pack(anchor="w", padx=16, pady=(16, 12))

        # Admin Profile Card
        p_card = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=16, pady=14)
        p_card.pack(fill="x", padx=16, pady=6)
        tk.Label(p_card, text="Administrator Identity", font=("Helvetica", 12, "bold"), fg=ADM_BLUE, bg=ADM_CARD).pack(anchor="w")
        tk.Label(p_card, text=f"Designated Email: {self.session.email}", font=FB, fg=ADM_TEXT, bg=ADM_CARD).pack(anchor="w", pady=(4, 2))
        tk.Label(p_card, text=f"Session Started: {fmt_date(self.session.created_at)}", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w")
        tk.Label(p_card, text=f"Last Login: {fmt_date(self.store.admin.get('last_login'))}", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w")

        # Change Password Card
        pw_card = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=16, pady=14)
        pw_card.pack(fill="x", padx=16, pady=12)
        tk.Label(pw_card, text="Change Administrator Password", font=("Helvetica", 12, "bold"), fg=ADM_TEXT, bg=ADM_CARD).pack(anchor="w")
        tk.Label(pw_card, text="Update password securely using PBKDF2 with 150,000 hashing iterations.", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(2, 10))

        tk.Label(pw_card, text="Current Password:", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w")
        e_curr = tk.Entry(pw_card, show="•", font=F, bg=ADM_BG, fg=ADM_TEXT, insertbackground=ADM_TEXT, relief="flat", highlightthickness=1, highlightbackground=ADM_LINE)
        e_curr.pack(fill="x", ipady=5, pady=(2, 6))

        tk.Label(pw_card, text="New Password:", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w")
        e_new = tk.Entry(pw_card, show="•", font=F, bg=ADM_BG, fg=ADM_TEXT, insertbackground=ADM_TEXT, relief="flat", highlightthickness=1, highlightbackground=ADM_LINE)
        e_new.pack(fill="x", ipady=5, pady=(2, 6))

        tk.Label(pw_card, text="Confirm New Password:", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w")
        e_conf = tk.Entry(pw_card, show="•", font=F, bg=ADM_BG, fg=ADM_TEXT, insertbackground=ADM_TEXT, relief="flat", highlightthickness=1, highlightbackground=ADM_LINE)
        e_conf.pack(fill="x", ipady=5, pady=(2, 8))

        st_lbl = tk.Label(pw_card, text="", font=FS, bg=ADM_CARD)
        st_lbl.pack(anchor="w", pady=(0, 6))

        def change_pw():
            curr = e_curr.get()
            newp = e_new.get()
            conf = e_conf.get()
            if not curr or not newp:
                st_lbl.config(text="Please fill all fields.", fg=ADM_RED); return
            if newp != conf:
                st_lbl.config(text="New passwords do not match.", fg=ADM_RED); return
            if not strong_pw(newp):
                st_lbl.config(text="New password must be 8+ chars with a letter and a number.", fg=ADM_RED); return

            ok, msg = self.store.change_admin_password(self.session, curr, newp)
            if ok:
                st_lbl.config(text=msg, fg=ADM_GREEN)
                messagebox.showinfo("Password Updated", "Administrator password successfully changed.")
                e_curr.delete(0, "end"); e_new.delete(0, "end"); e_conf.delete(0, "end")
            else:
                st_lbl.config(text=msg, fg=ADM_RED)

        adm_btn(pw_card, "Update Admin Password", change_pw, "primary").pack(anchor="w")

        # System Information
        sys_card = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_LINE, padx=16, pady=14)
        sys_card.pack(fill="x", padx=16, pady=6)
        tk.Label(sys_card, text="Application System Information", font=("Helvetica", 12, "bold"), fg=ADM_TEXT, bg=ADM_CARD).pack(anchor="w")
        db_size = os.path.getsize(self.store.path) if os.path.exists(self.store.path) else 0
        info_lines = [
            f"Python Version: {sys.version.split()[0]}",
            f"Database Storage Path: {self.store.path} ({human_size(db_size)})",
            f"GUI Framework: Tkinter {tk.TkVersion}",
            f"Image Processing (Pillow): {'Enabled' if PIL_OK else 'Disabled (Standard Tk Photos)'}",
            f"Active Sessions: Administrator Verified ({self.session.token[:10]}...)"
        ]
        for il in info_lines:
            tk.Label(sys_card, text=f"• {il}", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=1)

        # Logout Button
        out_card = tk.Frame(body, bg=ADM_CARD, highlightthickness=1, highlightbackground=ADM_RED, padx=16, pady=14)
        out_card.pack(fill="x", padx=16, pady=14)
        tk.Label(out_card, text="End Administrator Session", font=("Helvetica", 12, "bold"), fg=ADM_RED, bg=ADM_CARD).pack(anchor="w")
        tk.Label(out_card, text="Log out of the administration panel and return to the campus network.", font=FS, fg=ADM_MUTED, bg=ADM_CARD).pack(anchor="w", pady=(2, 8))
        adm_btn(out_card, "Log Out as Administrator", self.close_console, "danger").pack(anchor="w")

    def render_view(self):
        for w in self.content_area.winfo_children(): w.destroy()
        view_fn = getattr(self, "render_" + self.current_section, self.render_dashboard)
        view_fn(self.content_area)


# ============================================================ APP (MAIN APPLICATION)
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Inlink")
        self.geometry("1040x760")
        self.minsize(900, 680)
        self.store = Store(DATA_FILE)
        self.photos = {}
        self.scroll = None
        self.screen = None

        # Global Mouse Wheel Bindings
        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", self._wheel); self.bind_all("<Button-5>", self._wheel)

        # Hidden Administrator Keyboard Shortcut: Ctrl + Shift + A
        # Windows & Linux safe key bindings
        self.bind_all("<Control-Shift-A>", lambda e: self.open_admin_auth())
        self.bind_all("<Control-Shift-a>", lambda e: self.open_admin_auth())
        self.bind_all("<Control-Key-A>", self._handle_ctrl_shift_a)
        self.bind_all("<Control-Key-a>", self._handle_ctrl_shift_a)

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show_auth()

    def _handle_ctrl_shift_a(self, event):
        # Shift mask check (0x0001) ensuring normal Ctrl+A (Select All) is preserved
        if (event.state & 0x0001):
            self.open_admin_auth()

    def open_admin_auth(self):
        # Opens the hidden Admin Authentication Window
        AdminAuthWindow(self)

    def _wheel(self, e):
        sf = self.scroll
        if sf is None or not sf.winfo_exists(): return
        if e.num == 4: step = -1
        elif e.num == 5: step = 1
        else: step = -1 if e.delta > 0 else 1
        sf.canvas.yview_scroll(step * 2, "units")

    def on_close(self):
        try: self.store.save()
        finally: self.destroy()

    def _swap(self, frame):
        if self.screen: self.screen.destroy()
        self.scroll = None; self.screen = frame; frame.pack(fill="both", expand=True)

    def show_auth(self): self._swap(AuthScreen(self))
    def show_main(self, user): self._swap(MainScreen(self, user))

    def send_async(self, to, subject, body, done):
        cfg = load_config(); box = {}
        def work():
            try: send_email(cfg, to, subject, body); box["ok"] = True
            except Exception as ex: box["err"] = str(ex) or ex.__class__.__name__
        threading.Thread(target=work, daemon=True).start()
        def poll():
            if box: done(box.get("ok", False), box.get("err", ""))
            else: self.after(250, poll)
        poll()

    def avatar_photo(self, filename, size):
        key = ("a", filename, size)
        if key in self.photos: return self.photos[key]
        path = os.path.join(PIC_DIR, filename); ph = None
        try:
            if PIL_OK:
                im = Image.open(path).convert("RGB"); w, h = im.size; s = min(w, h)
                l, t = (w - s) // 2, (h - s) // 2
                im = im.crop((l, t, l + s, t + s)).resize((size, size), Image.LANCZOS)
                mask = Image.new("L", (size * 4, size * 4), 0)
                ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
                im.putalpha(mask.resize((size, size), Image.LANCZOS)); ph = ImageTk.PhotoImage(im)
            else:
                img = tk.PhotoImage(file=path); k = max(1, min(img.width(), img.height()) // size)
                ph = img.subsample(k, k)
        except Exception: ph = None
        self.photos[key] = ph; return ph

    def post_photo(self, filename, maxw=560, maxh=420):
        key = ("p", filename, maxw, maxh)
        if key in self.photos: return self.photos[key]
        path = media_path(filename); ph = None
        try:
            if PIL_OK:
                im = Image.open(path).convert("RGB"); im.thumbnail((maxw, maxh)); ph = ImageTk.PhotoImage(im)
            else:
                img = tk.PhotoImage(file=path)
                k = max(1, math.ceil(img.width() / maxw), math.ceil(img.height() / maxh)); ph = img.subsample(k, k)
        except Exception: ph = None
        self.photos[key] = ph; return ph


if __name__ == "__main__":
    app = App()
    if "--demo" in sys.argv and not app.store.users:
        seed_demo(app.store); app.show_auth()
    app.mainloop()
