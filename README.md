# Inlink: Campus Social Network with Admin Console

A desktop social network for a college campus, built in **pure Python + Tkinter** as a Data Structures & Algorithms (DSA) project. Students can post, comment, connect, chat and search. A hidden administrator console handles moderation, announcements and analytics. Each major feature is backed by a hand-written data structure rather than a library one.

- **No database server:** all data lives in one `data.json` file.
- **One source file:** the whole app is `inlink.py` (about 3,800 lines).
- **Optional dependency:** Pillow, for extra image formats and round avatars.

---

## Table of contents
1. [Features](#features)
2. [Data structures and where they are used](#data-structures-and-where-they-are-used)
3. [Requirements](#requirements)
4. [Quick start](#quick-start)
5. [E-mail (Gmail) setup](#e-mail-gmail-setup)
6. [Administrator console](#administrator-console)
7. [Project structure](#project-structure)
8. [Running the tests](#running-the-tests)
9. [Security notes](#security-notes)
10. [Known issues](#known-issues)
11. [Troubleshooting](#troubleshooting)

---

## Features

**Student side**
- Sign up and log in with e-mail verification (6-digit code), plus forgot-password reset.
- Home feed and Explore, with posts of up to 500 characters, `#hashtags`, `@mentions` and up to 6 attachments (50 MB each). Posts can be public or "connections only".
- Likes, nested comment replies, stickers and emoji, reposting and sharing to chat.
- Delete a post with **Undo**.
- Connection requests (send, accept, reject, cancel, disconnect), with mutual connections and "People you may know".
- Live search by name, username or `#tag`.
- Private chat with attachments, 13 drawn stickers, 5 wallpapers, per-message delete and clear chat.
- Alerts, profile with photo and bio, and a report button on posts, comments and profiles.
- Campus announcement banner and verified-student badges.

**Admin side**: see [Administrator console](#administrator-console).

---

## Data structures and where they are used

| Structure | Used for |
|---|---|
| **Doubly linked list** | Post feed (newest first), chat history, announcements, admin audit log |
| **Circular linked list** | "People you may know" carousel, chat wallpapers, emoji category pager |
| **Queue (FIFO)** | Connection requests, notifications, pending-reports moderation queue |
| **Stack (LIFO)** | Back navigation, undo post delete, comment-tree DFS, admin undo |
| **Trie** | Prefix search over names, usernames, e-mails and hashtags |
| **Tree** | Nested comment replies |
| **Graph + BFS** | Connections, mutual friends, friend suggestions, shortest path between students, network metrics (components, degree hubs) |

---

## Requirements

| Item | Requirement |
|---|---|
| Python | Python 3 with Tkinter. The project was developed on a recent release (Python 3.14 bytecode is included). 3.8 or newer is expected to work. |
| Tkinter | Included with the python.org installers for Windows and macOS. On Debian/Ubuntu: `sudo apt install python3-tk`. |
| Pillow (optional) | `pip install pillow`. Without it, only PNG/GIF images display and avatars are square. |
| Internet (optional) | Needed only to send verification e-mails through `smtp.gmail.com`. |
| OS | Windows 10/11 for the launcher scripts. The app itself runs on macOS/Linux via `python3 inlink.py`. |

Everything else comes from the Python standard library.

---

## Quick start

**Windows (double-click):**
- `Run_Inlink.bat` starts the app.
- `Launch_Inlink.vbs` starts it with no console window.
- `Run_Inlink_Demo.bat` starts it in demo mode.

The launchers use `%LOCALAPPDATA%\Python\bin\pythonw.exe` if it exists. Otherwise they fall back to `python` on your PATH.

**Any OS (terminal):**
```bash
cd DSA_Project
python inlink.py          # normal start
python inlink.py --demo   # first run with sample data (see below)
```

### Demo mode
`--demo` creates 6 sample students, friendships, posts, a comment and a chat message. All sample students use the password **`Demo1234`**, for example `aarav_sharma` and `diya_rao`.

> **Note:** demo data is only created when the database has no users. The shipped `data.json` already has 3 test accounts. To try demo mode, delete or rename `data.json` first (keep a backup if you want those accounts).

### First run
1. Click **Sign up** and fill in name, username (3-20 characters of `a-z 0-9 _`), e-mail, programme, year and password (at least 8 characters, with a letter and a digit).
2. Enter the 6-digit code sent to your e-mail. If e-mail is not configured, set it up first (next section).
3. Log in and start posting.

---

## E-mail (Gmail) setup

Verification codes are sent through Gmail SMTP (SSL on port 465, with fallback to STARTTLS on port 587).

1. Turn on 2-Step Verification on the Gmail account that will send the codes.
2. Create a 16-character **App Password** in your Google Account security settings.
3. Either:
   - use the **Email settings** dialog on the login screen, which writes `config.json`, or
   - create `config.json` yourself:
     ```json
     {"gmail": "your.address@gmail.com", "app_password": "xxxx xxxx xxxx xxxx"}
     ```
   - or set the environment variables `INLINK_GMAIL` and `INLINK_APP_PASSWORD`.

> Never commit or share `config.json`. See [Security notes](#security-notes).

---

## Administrator console

Press **Ctrl + Shift + A** anywhere in the app. Only the designated admin e-mail set in `inlink.py` (`DESIGNATED_ADMIN_EMAIL`) can create or use the admin account.

- **First time:** if no admin is configured in `data.json`, the portal asks you to create the administrator password.
- **Afterwards:** log in with the admin e-mail and password. Five failed attempts lock the portal for 5 minutes.
- **Session:** each admin session has a token. Every admin action checks it and is recorded in the audit log.

| Section | What it does |
|---|---|
| Overview | Totals, 7-day registration and post charts, recent and most active students |
| Student Management | Search and filter; verify, suspend (with reason), reactivate, delete |
| Post Moderation | Search posts, view comment threads, delete comments or posts with a reason |
| Reports | Process the report queue (FIFO): warn, suspend, delete content, dismiss, resolve |
| Departments | Add, rename and remove programmes (removal blocked while students are enrolled) |
| Announcements | Broadcast to everyone or to a department and year, with priority levels |
| Activity Monitoring | Aggregate message counts only (message text is never shown), top posts, suspended accounts |
| Connection Network | Graph stats, BFS shortest path between two students, top hubs |
| Activity Log | Reverse-chronological audit trail |
| Settings | Change admin password, system info, end session |

An **Undo Last Action** button (stack-based) reverses post deletion, suspension, report resolution and verification changes.

---

## Project structure

```
DSA_Project/
├── inlink.py                 # Main application (use this one)
├── inlink.pyw                # Identical copy, for double-click with no console on Windows
├── inlink_2.py               # Identical copy (older name)
├── inlink 1.1.py             # Identical copy (older name)
├── inlink_backup.py          # Earlier student-only version (no admin console)
├── test_inlink_admin.py      # 24-test integration suite for the data layer
├── Run_Inlink.bat            # Windows launcher
├── Run_Inlink_Demo.bat       # Windows launcher (demo mode)
├── Launch_Inlink.vbs         # Windows launcher without a console window
├── config.json               # Gmail sender credentials (do not share)
├── data.json                 # Database (users, posts, comments, graph, admin, logs)
├── data.json.bak             # Automatic backup, written before every save
├── Inlink_Project_Report.md  # Full project report
├── pics/                     # Profile photos
├── media/                    # Post and chat attachments
└── __pycache__/              # Python cache (safe to delete)
```

`inlink.py`, `inlink.pyw`, `inlink_2.py` and `inlink 1.1.py` are byte-for-byte identical. You can delete the extra copies to avoid confusion. `data.json` is created automatically on first run.

---

## Running the tests

The tests need no GUI interaction. They import `inlink.py` and exercise the `Store` class on a temporary database, so Tkinter must still be importable.

```bash
cd DSA_Project
python test_inlink_admin.py
```

They cover registration and login, feed, trie search, the connection graph, chat, notifications, admin setup and lockout, suspension and its restrictions, verification, post delete and undo, reports, departments, announcements, BFS paths, audit log, password change and persistence across restart. On the last run all **24 tests passed**. The suite does not open any windows, so it cannot catch GUI-only bugs (see below).

---

## Security notes

- Passwords are hashed with PBKDF2-HMAC-SHA256 (150,000 iterations, random 16-byte salt) and compared in constant time.
- Verification codes expire after 10 minutes and allow 5 tries.
- Data is written atomically (temp file, then replace) with a `.bak` backup. A corrupted `data.json` is renamed rather than overwritten.
- Executable and script attachments are stored but never auto-opened.
- **`config.json` holds a Gmail App Password in plain text.** The copy shipped with this project contains a real one. Before submitting, publishing or pushing to Git:
  1. Delete the App Password in your Google Account and create a new one (the old one should be treated as exposed).
  2. Remove `config.json` from the shared folder, or add it to `.gitignore`.
- Chat messages are stored unencrypted in `data.json`.

---

## Known issues

1. **Two admin screens will fail to render.** In `inlink.py`, the "Suspended Accounts Audit" view (Activity Monitoring, lines 3531 and 3533) and the "Total Logged Actions" view (Activity Log, lines 3628 and 3631) call `tk.Label(body, "text", ...)` without `text=`. Tkinter raises an error for this. Fix each line by adding `text=`, for example:
   ```python
   tk.Label(body, text=f"Suspended Accounts Audit ({len(suspended)})", ...)
   ```
2. **Demo mode does nothing if users already exist** (see [Demo mode](#demo-mode)).
3. **Single-file database.** The whole JSON file is rewritten on each change. It is fine for a classroom demo, but not for many concurrent users.
4. Videos open in the system player and have no inline preview.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'tkinter'` | Install Tkinter (`sudo apt install python3-tk` on Debian/Ubuntu, or reinstall Python with the tcl/tk option on Windows). |
| Double-clicking the `.bat` does nothing | Make sure `python` works in a terminal, or install Python from python.org and tick **Add to PATH**. |
| "Email not configured" or no code arrives | Set up the Gmail App Password (above). Check the spam folder. Port 465 or 587 must not be blocked. |
| Admin shortcut does nothing | Click inside the app window first, then press Ctrl + Shift + A. |
| Locked out of admin | Wait 5 minutes. If the admin password is lost, remove the `"admin"` block from `data.json` while the app is closed. The first-time setup runs again. |
| App says data file is corrupted | A bad `data.json` is renamed `.bad`. Copy `data.json.bak` over `data.json`. |
| JPG/WEBP images do not show | `pip install pillow` |

---

## Credits

Built as a DSA course project. See `Inlink_Project_Report.md` for the full design, implementation and testing report.
