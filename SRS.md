# Software Requirements Specification (SRS)
## GB News — Community-Driven Multilingual News Portal

**Version:** 1.3 (Final)  
**Owner / Lead Developer:** Muhammad Yasir Lone (Astore, Gilgit-Baltistan)  
**Motto:** "Har Khabar, Har Ilaqay se — Sachi aur Mustanad"  
**Stack:** Flask (Python) + SQLite + HTML/CSS/JS

---

## 1. Introduction

GB News ek community-driven multilingual (English + Urdu) news portal hai jahan Gilgit-Baltistan ka koi bhi shaks apni local khabar (text, unlimited images, unlimited videos) upload kar sakta hai. Har news ko us district/category ka verified Regular Admin approve karta hai. Super Admin sab kuch control karta hai.

### Roles
- **Guest** — browse approved news, search, filter
- **User (Reporter)** — register, upload news (pending), edit own pending/rejected, reactions, comments, bookmarks, apply for admin
- **Regular Admin** — approve/reject/delete/edit news in own assigned area
- **Super Admin** — full system control

---

## 2. Features Summary

### Public
- Home feed (approved news grid)
- Category + District + Search filters + Pagination
- News detail (media gallery + reactions + nested comments + share + bookmark)
- Dynamic About/Developer page
- Announcement banners (dismissible, color-coded)
- Language toggle EN ↔ Urdu (RTL + Noto Nastaliq)
- Login / Register

### User / Reporter
- Dashboard (stats + recent uploads)
- Upload news (unlimited images + videos + bilingual fields + drag-drop)
- Edit own pending/rejected (media add/remove)
- My News list (status badges + reject reason)
- Admin application (submit + status)
- Bookmarks list
- Reactions (7 emojis) + nested comments
- Notifications (likes + comments + replies)

### Regular Admin
- Dashboard (pending/approved/rejected stats)
- Pending queue (own area) — Approve / Reject (with reason) / Delete / Edit
- Approved news (own area) — Edit / Delete
- Edit any news in own area (media + text)
- Comment moderation (hide/delete)
- Activity log (auto)

### Super Admin
- System overview + charts (district-wise, category-wise)
- Promote user → Regular Admin + assign districts/categories
- Demote admin
- Admin applications review (approve → promote, reject with reason)
- Categories management (add/delete)
- All news (any status) + super delete/edit override
- Activity log
- About page editor (text + photo upload)
- Announcements manager (create/edit/delete/toggle + priority + dates)

---

## 3. Database Schema (13 Tables)

1. `users` — id, full_name, username, email, phone, password_hash, role, district_id, is_active, created_at
2. `districts` — id, name, slug (14 GB districts)
3. `categories` — id, name, slug, color
4. `news` — id, title_en, title_ur, content_en, content_ur, media_json, category_id, district_id, author_id, status, rejection_reason, views, like_count, comment_count, approved_by, approved_at, created_at, updated_at
5. `admin_assignments` — id, admin_id, district_id (NULL = all), category_id (NULL = all), assigned_by
6. `admin_applications` — id, user_id, district_id, category_id, reason, experience, status, reviewed_by, review_reason
7. `news_reactions` — id, news_id, user_id, reaction (like/love/haha/wow/sad/angry/care), UNIQUE(news_id, user_id)
8. `comments` — id, news_id, user_id, parent_id (nested), content, is_hidden, hidden_by
9. `bookmarks` — id, news_id, user_id, UNIQUE
10. `notifications` — id, user_id, type (like/comment/reply), target_type, target_id, actor_id, message, is_read
11. `activity_log` — id, user_id, action, target_type, target_id, note
12. `site_settings` — key, value (About page content)
13. `announcements` — id, title, message, type, is_active, dismissible, priority, start_at, end_at

---

## 4. Seed Data

**14 Districts:** Gilgit, Hunza, Nagar, Ghizer, Astore, Diamer, Skardu, Shigar, Kharmang, Ghanche, Darel, Tangir, Roundu, Gupis-Yasin

**12 Categories:** Sports, Health, Education, Politics, Weather, Culture, Local Issues, Business, Technology, Events, Crime, Others

**Accounts:**
| Role | Username | Password |
|---|---|---|
| Super Admin | `superadmin` | `super123` |
| Admin (Gilgit + Sports) | `gilgit_sports` | `admin123` |
| Admin (Hunza + Health) | `hunza_health` | `admin123` |
| User (Reporter) | `reporter1` | `user123` |

---

## 5. Security

- Password hashing (Werkzeug)
- RBAC enforced backend (role_required, page_role_required)
- Admin area scoping (assignments check)
- Parameterized SQL queries
- File upload: extension validation + UUID filenames
- Admin direct publish (no pending)
- Locked exam-like rules not applicable here (open news portal)
- Activity log for admin actions

---

## 6. Non-Functional

- Mobile-first responsive
- Bilingual EN/UR + RTL
- Unlimited media per post
- Paginated news feed
- Caching/loading states
- Soft delete for news (`status='deleted'`)

---

## 7. Known Limitations (v1.0)

- Auto-translation not included (manual Urdu only)
- Email/push notifications not included (in-app only)
- Image/video compression not included (original files stored)
- No user follow system
- No comment reactions
- No multi-language beyond EN/UR

---

## 8. Future Enhancements

- Auto-translation (LibreTranslate)
- Email + push notifications
- Image/video compression (PIL/ffmpeg)
- Follow reporter
- Breaking news banner
- Reporter reputation badges
- Map view (district-wise)
- Dark mode
- PWA / mobile app

---

## 9. Deployment

- Local: `py app.py` → `http://127.0.0.1:5000`
- Production: PythonAnywhere (free) — WSGI config + absolute DB path
- GitHub: `yasirlone-gb/gb-news`