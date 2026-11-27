"""
Inlink  -  campus social network (desktop app, pure Python + Tkinter)

RUN:      python inlink.py
TRY DEMO: python inlink.py --demo      (creates 6 sample students, password Demo1234)

Data structures used (all hand-written below):
  DoublyLinkedList  -> post feed (newest first, O(1) delete/insert), chat message history
  CircularLinkedList-> "People you may know" carousel, chat wallpapers
  Queue             -> incoming connection requests (FIFO), notifications
  Stack             -> back-navigation history, undo-delete of posts, comment-tree walk (DFS)
  Trie (tree)       -> search students by name/username, search #hashtags
  Comment tree      -> comments with nested replies
  Graph + BFS       -> connections, mutual connections, suggestions
  CircularLinkedList-> emoji-category pager in the emoji / sticker picker (same class as above)

Verification & reset codes are ONLY e-mailed (never shown in the app). One-time setup:
  click "Email settings" on the login page and paste a Gmail address + 16-letter App password
  (or set the INLINK_GMAIL and INLINK_APP_PASSWORD environment variables).
"""
import os, re, sys, json, time, uuid, math, hmac, ssl, shutil, hashlib, secrets, smtplib, threading, subprocess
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

# ---------------------------------------------------------------- look & feel
BG, CARD, LINE, TEXT, MUTED = "#FAFAFA", "#FFFFFF", "#DBDBDB", "#262626", "#8E8E8E"
BLUE, PINK, RED, SOFT, GREEN = "#0095F6", "#C13584", "#ED4956", "#EFEFEF", "#2E9E5B"
F = ("Helvetica", 11)
FB = ("Helvetica", 11, "bold")
FS = ("Helvetica", 9)
FH = ("Georgia", 26, "bold italic")
PROGRAMMES = ["B.Tech", "B.Sc", "B.A.", "B.Com", "BBA", "M.Tech", "M.Sc", "MBA", "Ph.D."]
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
# files we will save but never launch with one click (could be programs / scripts)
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


# ============================================================ DATA STRUCTURES
class Stack:
    def __init__(self): self._d = []
    def push(self, x): self._d.append(x)
    def pop(self): return self._d.pop()
    def peek(self): return self._d[-1]
    def empty(self): return not self._d
    def __len__(self): return len(self._d)


class Queue:
    def __init__(self, maxlen=None):
        self._d = deque(); self.maxlen = maxlen
    def enqueue(self, x):
        self._d.append(x)
        if self.maxlen and len(self._d) > self.maxlen: self._d.popleft()
    def dequeue(self): return self._d.popleft()
    def peek(self): return self._d[0]
    def remove_where(self, pred):
        self._d = deque(x for x in self._d if not pred(x))
    def __len__(self): return len(self._d)
    def __iter__(self): return iter(self._d)


class DNode:
    __slots__ = ("val", "prev", "next")
    def __init__(self, val): self.val = val; self.prev = None; self.next = None


class DoublyLinkedList:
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


class CNode:
    __slots__ = ("val", "next")
    def __init__(self, val): self.val = val; self.next = None


class CircularLinkedList:
    """Singly circular list with a moving 'current' pointer."""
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
    """Prefix tree. Each word maps to a set of references (usernames / post ids)."""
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

def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt, hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 150000).hex()

def strong_pw(pw): return len(pw) >= 8 and re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)

def snip(t, n=60):
    t = " ".join(t.split()); return t if len(t) <= n else t[:n - 1] + "…"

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
        except OSError:          # port 465 blocked (some campus networks) -> retry with STARTTLS on 587
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=25) as s:
                s.starttls(context=ctx); s.login(cfg["gmail"], pw); s.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        raise RuntimeError("Gmail rejected the login - use the 16-letter App password, not your normal password")
    except smtplib.SMTPRecipientsRefused:
        raise RuntimeError("that email address was refused")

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


# ============================================================ ATTACHMENTS (photos / videos / files)
def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB": return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024

def attach_kind(ext):
    if ext in IMG_EXT and (PIL_OK or ext in {".png", ".gif"}): return "image"
    return "video" if ext in VID_EXT else "file"

def media_path(name):
    p = os.path.join(MEDIA_DIR, name)
    return p if os.path.exists(p) else os.path.join(PIC_DIR, name)      # old posts kept images in pics/

def inspect_media(src):
    """Check a chosen file WITHOUT copying it yet -> (meta, error)."""
    try: size = os.path.getsize(src)
    except OSError: return None, "Could not read that file."
    if size == 0: return None, "That file is empty."
    if size > MAX_MEDIA: return None, f"{os.path.basename(src)} is bigger than 50 MB."
    return {"src": src, "n": os.path.basename(src), "k": attach_kind(os.path.splitext(src)[1].lower()), "s": size}, None

def store_media(meta):
    """Copy a checked file into media/ -> attachment record saved inside the post / message."""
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
    if not can_open(a): return messagebox.showinfo("Open", "For safety this file type isn't opened from here.\nUse Save and open it yourself.")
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
    if m["text"]: return m["text"]
    atts = m.get("att") or []
    if atts: return "[photo]" if all(a["k"] == "image" for a in atts) else "[attachment]"
    return ""

def post_label(p):
    if p["text"]: return p["text"]
    atts = p.get("att") or []
    return ("[photo]" if all(a["k"] == "image" for a in atts) else "[attachment]") if atts else ""


# ============================================================ STICKERS (drawn with canvas shapes, no image files)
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


# ============================================================ STORE (data + rules)
class Store:
    def __init__(self, path):
        self.path = path
        self.users = {}; self.comments = {}; self.msgs = {}
        self.feed = DoublyLinkedList(); self.nodes = {}        # posts newest -> oldest
        self.conn = {}; self.incoming = {}                      # graph, request queues
        self.chats = {}; self.notifs = {}
        self.trash = Stack()
        self.user_trie = Trie(); self.tag_trie = Trie()
        self.load()

    # ---- persistence
    def save(self):
        pairs = sorted(sorted(p) for p in {frozenset((a, b)) for a, s in self.conn.items() for b in s})
        data = {
            "users": self.users, "posts": list(self.feed), "comments": list(self.comments.values()),
            "connections": pairs,
            "requests": [{"from": r["from"], "to": u, "ts": r["ts"]} for u, q in self.incoming.items() for r in q],
            "messages": list(self.msgs.values()),
            "notifs": {u: list(q) for u, q in self.notifs.items()},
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
            rec.setdefault("walls", {}); self._init_user(u)
            if rec.get("bio") == "New on Chanakya Net.": rec["bio"] = "New on Inlink."
        for p in sorted(d.get("posts", []), key=lambda p: p["ts"]):
            p.setdefault("likes", []); p.setdefault("tags", []); p.setdefault("shared_from", None)
            p.setdefault("vis", "all"); p.setdefault("att", [])
            if p.get("img") and not p["att"]:          # older posts: single photo -> attachment list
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
        self.rebuild_indexes()

    def rebuild_indexes(self):
        self.user_trie = Trie(); self.tag_trie = Trie()
        for un, u in self.users.items():
            full = u["name"].lower()
            for w in {un, full, *full.split()}: self.user_trie.insert(w, un)
        for p in self.feed:
            for t in p["tags"]: self.tag_trie.insert(t, p["id"])

    # ---- accounts
    def username_taken(self, un): return un.lower() in self.users
    def email_taken(self, em): return any(u["email"] == em.lower() for u in self.users.values())

    def add_user(self, first, last, username, email, prog, year, pw):
        salt, h = hash_pw(pw); un = username.lower()
        self.users[un] = {"username": un, "name": f"{first} {last}", "first": first, "last": last,
                          "email": email.lower(), "prog": prog, "year": year, "bio": "New on Inlink.",
                          "salt": salt, "hash": h, "pic": None, "ts": now(), "walls": {}}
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

    def delete_account(self, un):
        """Permanently remove a user and everything tied to them: profile photo, posts (+ their comments and
        attached files), the user's comments elsewhere (+ replies under them), likes, chats (+ attachments),
        connections, pending requests, alerts and wallpaper choices. Cannot be undone."""
        if un not in self.users: return
        def rm(path):
            try: os.remove(path)
            except OSError: pass
        def rm_atts(atts):
            for a in atts or []: rm(media_path(a["f"]))
        def drop_comments(comments):          # remove un's comments and every reply beneath them
            gone, changed = set(), True
            while changed:
                changed = False
                for c in comments:
                    if c["id"] not in gone and (c["by"] == un or c["parent"] in gone): gone.add(c["id"]); changed = True
            return [c for c in comments if c["id"] not in gone]

        for p in [p for p in self.feed if p["by"] == un]:                     # their posts
            rm_atts(p.get("att")); self.feed.remove(self.nodes.pop(p["id"]))
        live = [c for c in self.comments.values() if c["post"] in self.nodes]   # comments under their posts vanish
        self.comments = {c["id"]: c for c in drop_comments(live)}
        for p in self.feed:                                                    # likes they gave
            if un in p["likes"]: p["likes"].remove(un)
        keep = []                                                              # undo-delete stack: forget their posts
        for item in self.trash._d:
            if item["post"]["by"] == un: rm_atts(item["post"].get("att")); continue
            item["comments"] = drop_comments(item["comments"]); keep.append(item)
        self.trash = Stack()
        for item in keep: self.trash.push(item)
        for mid in [m["id"] for m in self.msgs.values() if un in (m["from"], m["to"])]:   # chats
            rm_atts(self.msgs.pop(mid).get("att"))
        for key in [k for k in self.chats if un in k]: del self.chats[key]
        self.conn.pop(un, None)                                                # graph edges
        for friends in self.conn.values(): friends.discard(un)
        self.incoming.pop(un, None)                                            # requests (in and out)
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
        p = self.get_post(pid)
        if not p: return
        if user in p["likes"]: p["likes"].remove(user)
        else:
            p["likes"].append(user)
            if p["by"] != user: self.notify(p["by"], f"@{user} liked your post")
        self.save()

    def feed_for(self, user):
        return [p for p in self.feed if p["by"] == user or p["by"] in self.conn[user]]

    def can_see(self, viewer, p):
        """'Connections only' posts are visible to the author and their connections."""
        return p.get("vis", "all") == "all" or p["by"] == viewer or p["by"] in self.conn.get(viewer, ())

    def explore_for(self, user): return [p for p in self.feed if p["by"] != user and self.can_see(user, p)]

    def posts_by(self, user, viewer=None):
        viewer = viewer or user
        return [p for p in self.feed if p["by"] == user and self.can_see(viewer, p)]

    # ---- comments (tree)
    def add_comment(self, pid, by, text, parent=None, sticker=None):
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
    def mutual(self, a, b): return sorted(self.conn[a] & self.conn[b])
    def has_request(self, frm, to): return any(r["from"] == frm for r in self.incoming[to])
    def outgoing(self, u): return [(to, r["ts"]) for to, q in self.incoming.items() for r in q if r["from"] == u]

    def send_request(self, a, b):
        if a == b or b not in self.users: return "Invalid request."
        if b in self.conn[a]: return "Already connected."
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
                if d + 1 == 2: score[nb] = len(self.conn[u] & self.conn[nb])
        me = self.users[u]
        for o, rec in self.users.items():
            if o not in seen and o not in score:
                score[o] = 0
        def rank(o):
            r = self.users[o]
            return (-score[o], -(r["prog"] == me["prog"]) - (r["year"] == me["year"]), r["name"].lower())
        return sorted(score, key=rank)

    # ---- chat
    def chat_dll(self, a, b): return self.chats.setdefault(tuple(sorted((a, b))), DoublyLinkedList())

    def send_message(self, frm, to, text, post=None, att=None, sticker=None):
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
    def unseen(self, user): return sum(1 for n in self.notifs[user] if not n["seen"])
    def mark_seen(self, user):
        for n in self.notifs[user]: n["seen"] = True
        self.save()

    # ---- search
    def search_people(self, q, me):
        q = q.strip().lower().lstrip("@")
        if not q: return []
        hit = set()
        for refs in self.user_trie.starts_with(q).values(): hit |= refs
        sub = {u for u, d in self.users.items() if u not in hit and (q in d["name"].lower() or q in u)}
        key = lambda x: self.users[x]["name"].lower()
        return [u for u in sorted(hit, key=key) + sorted(sub, key=key) if u != me][:30]

    def search_tags(self, prefix, viewer=None):
        out = {}
        for w, refs in self.tag_trie.starts_with(prefix.lower()).items():
            vis = {r for r in refs if self.get_post(r) and (viewer is None or self.can_see(viewer, self.get_post(r)))}
            if vis: out[w] = vis
        return out


def seed_demo(s):
    people = [("Aarav", "Sharma", "B.Tech", "3rd year"), ("Diya", "Rao", "B.Tech", "3rd year"),
              ("Kabir", "Mehta", "B.Sc", "2nd year"), ("Meera", "Kulkarni", "MBA", "1st year"),
              ("Rohan", "Patil", "B.Tech", "4th year"), ("Ananya", "Shetty", "B.A.", "2nd year")]
    for f, l, pr, yr in people:
        s.add_user(f, l, f.lower() + "_" + l.lower(), f"{f.lower()}@example.com", pr, yr, "Demo1234")
    for a, b in [("aarav_sharma", "diya_rao"), ("aarav_sharma", "kabir_mehta"), ("diya_rao", "meera_kulkarni"),
                 ("kabir_mehta", "meera_kulkarni"), ("kabir_mehta", "rohan_patil"), ("meera_kulkarni", "ananya_shetty")]:
        s.conn[a].add(b); s.conn[b].add(a)
    s.add_post("diya_rao", "Half-baked idea: a #bus tracker for campus shuttles. Who wants to sketch it with me, @aarav_sharma?")
    s.add_post("kabir_mehta", "Two-line thought: statistics homework is just stories with numbers. #probability")
    p = s.add_post("meera_kulkarni", "Quick sketch of a #startup pitch for the hostel mess app. Feedback welcome!")
    s.add_post("rohan_patil", "Mechanics lab notes are up. Messy but useful. #mechanics #labs")
    s.add_comment(p["id"], "kabir_mehta", "Love this, count me in!")
    s.send_message("diya_rao", "aarav_sharma", "Hey! Saw you like the bus tracker idea.")
    s.save()


# ============================================================ WIDGETS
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
    """Small pop-up with two tabs: Emoji (paged with a CircularLinkedList) and Stickers."""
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


# ============================================================ APP
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Inlink"); self.geometry("1040x760"); self.minsize(900, 680)
        self.store = Store(DATA_FILE); self.photos = {}; self.scroll = None; self.screen = None
        self.bind_all("<MouseWheel>", self._wheel)
        self.bind_all("<Button-4>", self._wheel); self.bind_all("<Button-5>", self._wheel)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show_auth()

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


# ============================================================ LOGIN / SIGN UP SCREEN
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

    # ---- small helpers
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
                tk.Frame(t, height=0)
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
        for col, (text, var, vals) in enumerate((("Programme", self.v_prog, PROGRAMMES), ("Year", self.v_year, YEARS))):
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
        if not prog or not yr: return self.say("Choose your programme and year.")
        if not strong_pw(pw): return self.say("Password: at least 8 characters with a letter and a number.")
        if not email_ready(): return self.say("Email isn't set up yet, so we can't send your code. Click 'Email settings' below.")
        self.pending = {"kind": "signup", "data": (first, last, un, em, prog, yr, pw), "email": em,
                        "code": f"{secrets.randbelow(10**6):06d}", "exp": now() + 600, "tries": 0}
        self.go("verify", clear=False)

    # ---- verification code (e-mailed only - never shown in the app)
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

    # ---- forgot / reset password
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


# ============================================================ MAIN SCREEN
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
        out = FlatButton(side, "Log out", self.logout, bg=CARD, fg=RED); out.pack(side="bottom", fill="x", padx=10, pady=12)
        lbl(side, f"@{me}", fg=MUTED, font=FS).pack(side="bottom", pady=(0, 2))
        self.body = tk.Frame(self, bg=BG); self.body.pack(side="left", fill="both", expand=True)
        self.render()

    # ---- navigation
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
        counts = {"requests": len(self.s.incoming[self.me]), "alerts": self.s.unseen(self.me)}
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
        d = self.s.users[u]
        cv = tk.Canvas(parent, width=size, height=size, highlightthickness=0, bg=parent.cget("bg"))
        ph = self.app.avatar_photo(d["pic"], size) if d.get("pic") else None
        if ph: cv.create_image(size // 2, size // 2, image=ph); cv.image = ph
        else:
            cv.create_oval(1, 1, size - 1, size - 1, fill=user_color(u), outline="")
            cv.create_text(size // 2, size // 2, text=d["name"][:1].upper(), fill="white",
                           font=("Helvetica", max(9, size // 3), "bold"))
        cv.bind("<Button-1>", lambda e: self.open_profile(u)); cv.config(cursor="hand2")
        return cv

    def name_link(self, parent, u, font=FB):
        l = lbl(parent, self.s.users[u]["name"], font=font, cursor="hand2")
        l.bind("<Button-1>", lambda e: self.open_profile(u)); return l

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
        if u in s.conn[me]:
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
        d = s.users[p["by"]]
        lbl(info, f"{d['prog']}, {d['year']} · {ago(p['ts'])}" + ("  ·  shared a post" if p.get("shared_from") else "")
            + ("  ·  Connections only" if p.get("vis") == "conn" else ""), fg=MUTED, font=FS).pack(anchor="w")
        if p["by"] == me:
            def delete():
                if s.delete_post(p["id"], me): self.toast("Post deleted. Use Undo on Home or Profile."); self.refresh()
            FlatButton(head, "Delete", delete, bg=CARD, fg=RED, font=FS).pack(side="right")
        if p["text"]: self.rich(c, p["text"]).pack(fill="x", pady=(8, 4))
        if p.get("shared_from"): self.embed(c, p["shared_from"])
        if p.get("att"): self.attachments_ui(c, p["att"])
        liked = me in p["likes"]
        acts = tk.Frame(c, bg=CARD); acts.pack(fill="x", pady=(6, 0))
        def like(): s.toggle_like(p["id"], me); self.refresh()
        def cm():
            self.open_cm.symmetric_difference_update({p["id"]}); self.refresh()
        ncm = len(s.comments_of(p["id"]))
        FlatButton(acts, f"♥ {len(p['likes'])}", like, bg=CARD, fg=RED if liked else MUTED, padx=8).pack(side="left")
        FlatButton(acts, f"Comments ({ncm})", cm, bg=CARD, fg=TEXT, font=F, padx=8).pack(side="left")
        FlatButton(acts, "Share", lambda: self.share_dialog(p), bg=CARD, fg=TEXT, font=F, padx=8).pack(side="left")
        if p["likes"]:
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
        if o["text"]: self.rich(b, o["text"]).pack(fill="x", pady=(6, 2))
        if o.get("att"): self.attachments_ui(b, o["att"], 420, 300)

    def attachments_ui(self, parent, atts, mw=560, mh=420):
        """Photos are shown inline (click to open); videos and files appear as small cards."""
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
        """Shared by the post composer and the chat bar: choose photos / videos / files."""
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
            if cmt.get("sticker"): self.sticker(row, cmt["sticker"], 72).pack(anchor="w", pady=2)
            if cmt["text"]: self.rich(row, cmt["text"]).pack(fill="x")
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
        people = sorted(s.conn[me], key=lambda u: s.users[u]["name"].lower())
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
        inner = self.new_scroll(); self.composer(inner); self.undo_button(inner)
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
        inc = list(s.incoming[me])
        lbl(inner, f"Incoming ({len(inc)})  -  oldest first", font=("Georgia", 14, "bold")).pack(anchor="w", padx=8, pady=(10, 0))
        if not inc: self.empty(inner, "No pending requests.")
        for r in inc:
            mu = len(s.mutual(me, r["from"]))
            self.person_row(inner, r["from"], f"{mu} mutual connection{'s' if mu != 1 else ''} · {ago(r['ts'])} ago")
        out = s.outgoing(me)
        lbl(inner, f"Sent ({len(out)})", font=("Georgia", 14, "bold")).pack(anchor="w", padx=8, pady=(14, 0))
        if not out: self.empty(inner, "You haven't sent any requests.")
        for to, ts in out: self.person_row(inner, to, f"Sent {ago(ts)} ago")
        mine = sorted(s.conn[me], key=lambda u: s.users[u]["name"].lower())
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
            if other not in s.conn[me]: return self.toast("Connect with them first to share photos, videos or files.")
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
                if m["text"]:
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
        items = list(self.s.notifs[self.me])[::-1]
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
        lbl(mid, d["name"], font=("Georgia", 18, "bold")).pack(anchor="w")
        lbl(mid, f"@{u} · {d['prog']}, {d['year']}", fg=MUTED, font=FS).pack(anchor="w")
        st = tk.Frame(mid, bg=CARD); st.pack(anchor="w", pady=6)
        for n, t in ((len(s.posts_by(u, me)), "Posts"), (len(s.conn[u]), "Connections")):
            f = tk.Frame(st, bg=CARD); f.pack(side="left", padx=(0, 20))
            lbl(f, str(n), font=("Helvetica", 14, "bold")).pack(); lbl(f, t, fg=MUTED, font=FS).pack()
        lbl(c, d["bio"], wraplength=520, justify="left").pack(anchor="w", pady=(8, 0))
        bt = tk.Frame(c, bg=CARD); bt.pack(anchor="w", pady=(10, 0))
        if own: mkbtn(bt, "Change photo", self.pick_avatar, "ghost").pack(side="left", padx=(0, 6)); mkbtn(bt, "Edit profile", lambda: self.push("settings"), "ghost").pack(side="left")
        else:
            for text, cmd, kind in self.conn_actions(u): mkbtn(bt, text, cmd, kind).pack(side="left", padx=(0, 6))
            mkbtn(bt, "Message", lambda: self.push("chat", u), "ghost").pack(side="left")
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
        ttk.Combobox(row, textvariable=pv, values=PROGRAMMES, state="readonly").pack(side="left", expand=True, fill="x", padx=(0, 6))
        ttk.Combobox(row, textvariable=yv, values=YEARS, state="readonly").pack(side="left", expand=True, fill="x")
        lbl(c, "Bio", fg=MUTED, font=FS).pack(anchor="w", pady=(6, 2))
        bio = tk.Text(c, height=3, wrap="word", font=F, relief="flat", bg=BG, highlightthickness=1, highlightbackground=LINE, padx=8, pady=6)
        bio.insert("1.0", d["bio"]); bio.pack(fill="x")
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


if __name__ == "__main__":
    app = App()
    if "--demo" in sys.argv and not app.store.users:
        seed_demo(app.store); app.show_auth()
    app.mainloop()
