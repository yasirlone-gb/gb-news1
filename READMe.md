# 🏔️ GB News — Community-Driven Multilingual News Portal

A full-stack **role-based** news platform for **Gilgit-Baltistan** built with **Flask (Python)**, **SQLite**, **HTML/CSS/JS**, and **Chart.js**.

Supports **4 roles**: Guest, User (Reporter), Regular Admin, Super Admin.  
Bilingual (English + Urdu) with full RTL support.

---

## ✨ Features

### 🌐 Public
- Home feed (approved news grid) with category/district/search filters + pagination
- News detail: media gallery (images + videos), reactions (7 emojis), nested comments, share buttons, bookmark
- Dynamic About/Developer page (editable by Super Admin)
- Site-wide announcement banners (dismissible, color-coded)
- Language toggle: **English ↔ Urdu** (RTL + Noto Nastaliq font)

### ✍️ User / Reporter Portal
- Self-registration
- Upload news: **unlimited images + videos**, bilingual title/content, drag-drop
- Edit own pending/rejected news (media add/remove)
- My News list with status badges (pending/approved/rejected + reason)
- Apply to become Regular Admin
- Bookmarks, notifications (likes/comments/replies)
- Reactions (7 emojis) + nested comments

### 🛡️ Regular Admin Portal
- Dashboard (pending/approved/rejected stats)
- Pending queue (own assigned district/category only)
- Approve / Reject (with reason) / Delete / Edit
- Approved news moderation
- Direct publish when admin uploads (no pending)
- Activity log auto-tracked

### 👑 Super Admin Portal
- System overview + charts (district-wise, category-wise)
- Promote user → Regular Admin (assign district + category)
- Demote admins
- Admin applications review (approve → promote)
- Category management (add/delete)
- All news (any status) with filters + super delete/edit override
- Activity log
- **About page editor** (text + photo upload)
- **Announcements manager** (create/edit/delete/toggle + priority)

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, Vanilla JS |
| Charts | Chart.js |
| Backend | Python + Flask |
| Database | SQLite |
| Auth | Session + Werkzeug hashing |

---

## 🚀 Run Locally

```bash
git clone https://github.com/yasirlone-gb/gb-news.git
cd gb-news

py -m venv venv
.\venv\Scripts\Activate.ps1

py -m pip install flask werkzeug
py app.py