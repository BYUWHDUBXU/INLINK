# Inlink: A Campus Social Network with an Integrated Administrator Console

**Project report on the final application (inlink.py, desktop app in pure Python and Tkinter)**

---

## i. Title

**Inlink: A Campus Social Network and Admin Management System built with Python, Tkinter and Hand-Written Data Structures**

---

## ii. Introduction

### 2.1 Background
Students share ideas, notes and announcements on general-purpose social platforms. Those platforms have no campus context (programme, year, department) and give the institution no moderation or broadcast tools. Inlink is a desktop social network built for a campus. It gives students a place to post "messy ideas", connect with peers and chat. It also gives the institution a hidden administrator console for moderation, announcements and analytics.

### 2.2 Objectives
1. Provide a social experience with accounts, posts, comments, likes, sharing, connections, chat and alerts.
2. Verify identity through an e-mailed 6-digit code at sign-up and at password reset.
3. Provide an administrator portal (Ctrl + Shift + A) for student, post, report, department and announcement management, plus network analytics.
4. Demonstrate classical data structures (stack, queue, linked lists, trie, tree, graph with BFS) inside a working product rather than as isolated exercises.
5. Run with no external services except Gmail SMTP, store data in a single JSON file, and need no database server.

### 2.3 Scope
The app is single-machine and file-based. Several students use it on one installation, with data in `data.json`. It is not a networked multi-user server.

### 2.4 Final Output Summary
The final deliverable is `inlink.py` (identical in content to `inlink.pyw`), launched through `Run_Inlink.bat`, `Run_Inlink_Demo.bat` or `Launch_Inlink.vbs`. It has two parts:

| Part | Audience | Theme | Entry |
|---|---|---|---|
| Student workspace | Students | Light, Instagram-like | Login / Sign-up screen |
| Administrator console | Campus admin | Dark dashboard | Hidden shortcut Ctrl + Shift + A |

---

## iii. System Requirements

### 3.1 Software
| Item | Requirement |
|---|---|
| Operating system | Windows 10/11 (launchers are .bat/.vbs). Also runs on macOS/Linux with `python inlink.py`. |
| Python | 3.8 or newer (3.10+ recommended) |
| GUI | Tkinter (bundled with the standard Python installer) |
| Optional library | Pillow (`pip install pillow`) for JPG/WEBP/BMP images, circular avatars and thumbnails. Without it, only PNG/GIF are shown. |
| Standard library used | os, re, sys, json, time, uuid, math, hmac, ssl, shutil, hashlib, secrets, smtplib, threading, subprocess, collections.deque, email.message |

### 3.2 Hardware
| Item | Minimum |
|---|---|
| CPU / RAM | Any dual-core CPU, 2 GB RAM |
| Display | 1040 x 760 recommended (window minimum is 900 x 680; admin console minimum is 1020 x 700) |
| Disk | About 50 MB plus space for attachments (up to 50 MB each) |

### 3.3 Network and Accounts
- Internet access to `smtp.gmail.com` (port 465, with automatic fallback to 587/STARTTLS).
- A Gmail account with 2-Step Verification and a 16-character App Password, saved in `config.json` (or the `INLINK_GMAIL` and `INLINK_APP_PASSWORD` environment variables).

### 3.4 Project Files
| File | Purpose |
|---|---|
| `inlink.py` / `inlink.pyw` | Main application |
| `inlink_2.py`, `inlink 1.1.py`, `inlink_backup.py` | Earlier or alternate versions. The backup is the pre-admin student-only version. |
| `data.json` (+ `.bak`) | Persistent database and automatic backup |
| `config.json` | Gmail sender credentials |
| `pics/`, `media/` | Profile photos; post and chat attachments |
| `Run_Inlink.bat`, `Run_Inlink_Demo.bat`, `Launch_Inlink.vbs` | Launchers (normal, demo mode, windowless) |
| `test_inlink_admin.py` | 24-case automated test suite |

---

## iv. Methodology and Design

### 4.1 Development Approach
The app was built incrementally. `inlink_backup.py` is the student-only baseline: auth, feed, comments, graph, chat and attachments. The admin layer was added on top. It includes an `AdminSession` class, admin methods in `Store`, `AdminAuthWindow` and `AdminDashboardWindow`. Student-side hooks were added too: report buttons, verified badges, suspension checks, an announcement banner and a department-driven programme list. A test suite validates the integration.

### 4.2 Architecture
The app has three layers in one file:

```
+--------------------------------------------------------------+
|  PRESENTATION (Tkinter)                                      |
|  AuthScreen | MainScreen (student) | AdminAuthWindow |        |
|  AdminDashboardWindow | Picker | ReportDialog | EmailSettings |
+--------------------------------------------------------------+
|  DOMAIN / RULES: Store                                       |
|  accounts, posts, comments, graph, chat, notifications,      |
|  search, admin auth, moderation, analytics                   |
+--------------------------------------------------------------+
|  DATA STRUCTURES + PERSISTENCE                               |
|  Stack, Queue, DoublyLinkedList, CircularLinkedList, Trie    |
|  data.json (atomic write + .bak), pics/, media/              |
+--------------------------------------------------------------+
```

`App` (a `tk.Tk` subclass) owns the `Store` and swaps screens between `AuthScreen` and `MainScreen`. Admin windows are modal `Toplevel` windows over it.

### 4.3 Data Structure Design
Each structure is hand-written and used where its complexity fits the job.

| Structure | Where it is used | Why |
|---|---|---|
| **DoublyLinkedList** | Post feed (newest first), per-chat message history, announcement feed, admin audit log | O(1) insert at the head and O(1) removal by node handle. Reverse traversal finds a chat's last visible message. |
| **CircularLinkedList** | "People you may know" carousel, chat wallpapers, emoji category pager | Prev/Next wrap endlessly with a moving pointer |
| **Queue (FIFO)** | Incoming connection requests (oldest first), notifications (capped at 100), pending-reports moderation queue | First in, first out fits fair processing |
| **Stack (LIFO)** | Back navigation, undo-delete of posts, DFS over comment trees, admin undo stack, admin navigation history | Last action is undone first |
| **Trie** | Prefix search over usernames, names, e-mails, and #hashtags | Cost depends on prefix length, not on total users |
| **Comment tree** | Nested replies, flattened to `(comment, depth)` with an explicit-stack DFS | Hierarchical threading |
| **Graph + BFS** | Connections (adjacency sets), mutual connections, friend suggestions (depth 2), shortest path, connected components, degree centrality | Natural model of a social network |

### 4.4 Data Model (`data.json`)
Top-level keys: `users`, `posts`, `comments`, `connections` (undirected pairs), `requests`, `messages`, `notifs`, `admin`, `reports`, `announcements`, `admin_logs`, `departments`.

A user record holds: username, name, e-mail, programme, year, bio, a salted PBKDF2 hash, profile picture, `status` (active or suspended), `suspension_reason`, `verified`, `warned`, `warn_count` and per-chat wallpaper choices. Loading applies `setdefault` for every new field, so older databases upgrade without migration.

### 4.5 Security Design
| Concern | Mechanism |
|---|---|
| Password storage | PBKDF2-HMAC-SHA256, 150,000 iterations, 16-byte random salt, constant-time comparison (`hmac.compare_digest`) |
| Password strength | At least 8 characters with a letter and a digit |
| E-mail verification | 6-digit code from `secrets.randbelow`, 10-minute expiry, 5 tries, 30-second resend gap |
| Admin identity | Single designated e-mail. A student cannot register with it. |
| Admin brute-force | 5 failed attempts lock the portal for 5 minutes (state persisted) |
| Admin sessions | `AdminSession` has a random token. Every admin operation calls `session.verify()`, which rejects ended sessions. |
| Audit trail | Every admin action is logged (admin, action, target, details, time) |
| Privacy | The admin sees only aggregate message counts, never message content |
| Unsafe files | Executables and scripts (.exe, .bat, .py and so on) are saved but never auto-opened |
| Data safety | Atomic save (write `.tmp`, then `os.replace`), automatic `.bak` before every save, corrupted files renamed `.bad` |

### 4.6 User Interface Design
- **Student theme:** light grey and white cards, blue and pink accents, a gradient sign-in background, a left navigation rail (Home, Explore, Search, Requests, Messages, Alerts, Profile) with live badge counts.
- **Admin theme:** dark navy dashboard with a sidebar of 10 sections, stat cards and canvas bar charts.
- Custom `FlatButton` and `AdminFlatButton` labels give flat buttons with hover shading.

---

## v. Implementation

### 5.1 Startup and Navigation
`python inlink.py` creates `pics/` and `media/`, loads `data.json` into the `Store` (rebuilding the tries) and shows the login screen. `--demo` seeds six sample students (password `Demo1234`), friendships, posts, a comment, a chat message and a welcome announcement. The `MainScreen.view` tuple and a `Stack` history drive navigation, including the Back button.

### 5.2 Student Features

**A. Authentication (AuthScreen)**
- **Log in** by username or e-mail. Suspended users are refused with a dialog showing the reason and the admin contact.
- **Sign up** requires: first and last name, a username (3-20 characters of a-z, 0-9, _), an e-mail, programme, year and password. The programme list comes from the admin-managed departments. Registration with the admin e-mail is blocked.
- **E-mail verification** sends the code on a background thread (`send_async`) so the UI stays responsive.
- **Forgot password** sends a reset code, then sets a new password.
- **Email settings** is a dialog for saving the Gmail sender and sending a test mail.

**B. Home Feed and Posts**
- Composer: up to 500 characters, up to 6 attachments (photos, videos, files; 50 MB each), plus a "Connections only" option.
- `#hashtags` become searchable links and `@mentions` open profiles and send alerts.
- Feed shows posts from the user and their connections. Explore shows everyone's visible posts.
- Likes (with "Liked by..." text), nested comments with replies, stickers and emoji.
- Share: repost to the profile with a caption, or send to a connection in chat. Connections-only posts can only be sent in chat.
- Delete with Undo, using the trash stack.
- Report buttons appear on other users' posts, comments and profiles.

**C. Explore and Search**
- Explore shows a carousel of suggested people ranked by mutual connections, then by same programme and year.
- Search runs on every keystroke. Names and usernames use trie prefix lookup with substring fallback. `#tag` shows tag chips and matching posts.

**D. Connections**
- Requests screen lists incoming (oldest first), sent and current connections.
- Connect, cancel, accept, reject and disconnect, with duplicate and reverse-request handling.

**E. Messaging**
- Chats list by latest message. Conversations support text, attachments (connections only), emoji and 13 canvas-drawn stickers (smile, laugh, love, cool, wow, sad, angry, heart, star, fire, idea, party, rocket).
- Five wallpapers cycle through the circular list (Plain, Mint, Peach, Lavender, Midnight) and are remembered per chat.
- Per-message delete (right-click) and clear-chat hide content for the current user only.

**F. Alerts, Profile and Settings**
- Alerts cover likes, comments, replies, mentions, shares, connection events, admin warnings, suspensions, verification and announcements. They are marked seen on view.
- Profile shows avatar (circular with Pillow), verified tick, bio, post and connection counts, mutual connections and posts.
- Settings: edit name, programme, year and bio, change or remove photo, and delete account. Deletion needs a confirmation and a password, then removes posts, comments, messages, files, likes, edges and requests.

**G. Announcement banner:** up to two active announcements for the student's department and year appear at the top of Home, colour-coded by priority.

### 5.3 Administrator Console

Opened with Ctrl + Shift + A, which is bound so normal Ctrl + A (select all) still works.

| # | Section | Functions |
|---|---|---|
| 1 | Overview Dashboard | 8 stat cards (students, active, suspended, verified, posts, comments, connections, pending reports); 7-day bar charts for registrations and posts; recent registrations; most active students |
| 2 | Student Management | Trie-assisted search; filters by programme, year, status; verify/unverify; suspend (with reason); reactivate; delete (double confirmation by typing the username) |
| 3 | Post Moderation | Search by text or author; view comment tree; delete comment; delete post with a reason sent to the author |
| 4 | Reports and Complaints | List with status filter; "Process Next (FIFO)" button; actions: official warning, suspend, delete content, mark under review, dismiss, resolve with note |
| 5 | Departments and Courses | Add, rename (updates enrolled students) and remove (blocked while students are enrolled); year-wise counts |
| 6 | Campus Broadcasts | Create announcements (title, content, priority, target department and year); sends a notification to each matching student; delete |
| 7 | Activity Monitoring | Aggregate message statistics (no content); most engaging posts; suspended-accounts audit |
| 8 | Connection Network (BFS) | Nodes, edges, average degree, connected components; shortest-path finder between any two students; top hubs by degree |
| 9 | Admin Activity Log | Reverse-chronological audit trail |
| 10 | Admin Settings | Identity, session info, password change, system info (Python/Tkinter versions, database path and size, Pillow status), end session |

An **Undo Last Action** button in the top bar is driven by the admin undo stack. It reverses post deletion, suspension, report resolution and verification changes.

### 5.4 Key Algorithms
- **Friend suggestions:** BFS to depth 2 collects friends-of-friends, scored by mutual-connection count. All other users get score 0. Sort order is mutual count, then same programme/year, then name. Complexity O(V + E).
- **Shortest path:** BFS with a FIFO queue and parent paths. Neighbours are visited in sorted order for deterministic results. O(V + E).
- **Components and hubs:** repeated BFS from unvisited nodes, then degree ranking.
- **Comment threading:** group by parent, then iterative DFS with a stack. Cascading delete uses the same pattern.
- **Engagement score:** connections + 3 x posts + 1 x comments.

### 5.5 Verification and Testing
`test_inlink_admin.py` runs 24 integration tests on a temporary database. They cover registration, PBKDF2 login, feed insertion, trie search, graph edges, messaging, notifications, shortcut binding, first-time admin setup (rejecting a non-designated e-mail), admin login, lockout after 5 failures, suspension and its enforcement (no post, comment, request or message), reactivation, verification, post delete and undo, reports and queue behaviour, department rules, announcements, BFS and metrics, audit log, password change, and JSON persistence across restart.

### 5.6 Observed State of the Delivered Data
The supplied `data.json` shows an active trial run:
- 3 registered students (all B.Tech, 2nd year, none verified or suspended), 3 mutual connections forming a complete triangle, 2 posts, 2 comments and notifications.
- The admin account is already initialised (`ADMIN_SETUP` is the only log entry), with 0 reports and 0 announcements. A `.bak` copy is identical.

### 5.7 Limitations and Recommendations
These findings come from reviewing the final source and delivered files.

1. **Likely crash in two admin views.** In `render_activity` ("Suspended Accounts Audit") and `render_logs` ("Total Logged Actions"), `tk.Label(body, f"...", ...)` passes the text as a positional argument instead of `text=`. Tkinter will raise an error in these two sections. Change to `tk.Label(body, text=f"...", ...)` (and similarly for the "No accounts currently suspended" and "No activity logged yet" labels). The automated tests exercise only the `Store`, not the GUI, so they do not catch this.
2. **Credentials in plain text.** `config.json` stores the Gmail App Password unencrypted, and the admin e-mail is hard-coded. Rotate the App Password, keep the file out of any shared folder or repository, and prefer environment variables.
3. **Content moderation.** The sample data contains an offensive post about a named person. The report and moderation tools exist to handle this, but there is no automatic content filtering.
4. **Single-writer file database.** The full JSON is rewritten on every action, so it suits small campuses. Concurrent installations sharing one file would conflict. A SQLite or client-server backend would be the next step.
5. **Video posts** are stored and opened with the OS default player, but not previewed inline.
6. **Duplicate source files.** `inlink_2.py`, `inlink 1.1.py` and `inlink.pyw` duplicate `inlink.py`. Keeping one canonical copy avoids version drift.
7. **Messages are unencrypted** in `data.json`, and the admin console deliberately never displays them.

---

## vi. Conclusion

Inlink delivers a complete campus social network and an administrator console in one dependency-light Python file. Students can register with e-mail verification, post and discuss ideas, discover and connect with peers, chat with media, stickers and wallpapers, and manage their profiles. The institution gets a protected console for moderation, announcements, department management, analytics and an audit trail with undo.

The project's second aim, applying data structures in real features, is met. Linked lists hold the feeds, logs and chats, and circular lists drive the carousels. Queues handle requests, alerts and report triage. Stacks provide navigation, undo and tree traversal, a trie powers search, and a graph with BFS provides suggestions, shortest paths and network metrics. Security basics (salted PBKDF2, time-limited codes, lockout, session checks, atomic saves with backups) are in place, and the 24-case test suite verifies the data layer.

Before production use, fix the two admin-view label bugs, secure the stored Gmail credentials, and consider moving the storage to a real database. Future work could include inline video preview, report-attached evidence, automated content filtering, push-style real-time updates and a web or mobile front end.
