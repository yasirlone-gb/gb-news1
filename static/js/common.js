// =========================================================
// GB NEWS — COMMON HELPERS
// =========================================================

// ---------- LANGUAGE ----------
let CURRENT_LANG = localStorage.getItem("gb_lang") || "en";
let LANG_STRINGS = {};

async function loadLanguage(lang) {
    try {
        const res = await fetch(`/static/lang/${lang}.json`);
        LANG_STRINGS = await res.json();
        CURRENT_LANG = lang;
        localStorage.setItem("gb_lang", lang);
        document.documentElement.setAttribute("lang", lang);
        document.documentElement.setAttribute("dir", lang === "ur" ? "rtl" : "ltr");

        // Load RTL CSS agar Urdu
        const rtlLink = document.getElementById("rtlStylesheet");
        if (lang === "ur") {
            if (!rtlLink) {
                const link = document.createElement("link");
                link.id = "rtlStylesheet";
                link.rel = "stylesheet";
                link.href = "/static/css/rtl.css";
                document.head.appendChild(link);
            }
        } else if (rtlLink) {
            rtlLink.remove();
        }
        applyTranslations();
    } catch (err) {
        console.error("Language load fail:", err);
    }
}

function t(key) {
    const parts = key.split(".");
    let val = LANG_STRINGS;
    for (const p of parts) {
        val = val && val[p];
        if (val === undefined) return key;
    }
    return val || key;
}

function applyTranslations() {
    document.querySelectorAll("[data-i18n]").forEach(el => {
        el.textContent = t(el.dataset.i18n);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach(el => {
        el.placeholder = t(el.dataset.i18nPlaceholder);
    });
    const langBtn = document.getElementById("langToggle");
    if (langBtn) langBtn.textContent = CURRENT_LANG === "en" ? "اردو" : "EN";
}

function toggleLanguage() {
    const newLang = CURRENT_LANG === "en" ? "ur" : "en";
    loadLanguage(newLang);
}

// ---------- AUTH ----------
let CURRENT_USER = null;

async function checkAuth() {
    try {
        const res = await fetch("/api/me");
        const data = await res.json();
        if (data.logged_in) {
            CURRENT_USER = data.user;
        } else {
            CURRENT_USER = null;
        }
        return CURRENT_USER;
    } catch (err) {
        return null;
    }
}

async function logout() {
    await fetch("/api/logout", { method: "POST" });
    window.location.href = "/";
}

// ---------- FETCH WRAPPER ----------
async function fetchJSON(url, options = {}) {
    const res = await fetch(url, options);
    if (res.status === 401) {
        showToast(t("login_required") || "Please login first", "warning");
        throw new Error("Unauthorized");
    }
    let data = null;
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) {
        const msg = (data && data.error) ? data.error : `Request failed (${res.status})`;
        throw new Error(msg);
    }
    return data;
}

// ---------- TOAST ----------
function showToast(message, type = "info") {
    let container = document.getElementById("toastContainer");
    if (!container) {
        container = document.createElement("div");
        container.id = "toastContainer";
        container.style.cssText = `
            position: fixed; top: 20px; right: 20px; z-index: 9999;
            display: flex; flex-direction: column; gap: 10px;
        `;
        document.body.appendChild(container);
    }
    const colors = {
        success: "#059669", error: "#dc2626",
        warning: "#d97706", info: "#3b82f6"
    };
    const toast = document.createElement("div");
    toast.textContent = message;
    toast.style.cssText = `
        background: ${colors[type] || colors.info}; color: white;
        padding: 12px 18px; border-radius: 10px; font-weight: 600;
        font-size: 14px; box-shadow: 0 6px 24px rgba(0,0,0,0.2);
        max-width: 360px; animation: gbSlideIn 0.3s ease;
    `;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = "0";
        toast.style.transition = "opacity 0.3s";
        setTimeout(() => toast.remove(), 300);
    }, 3200);
}

// ---------- UTILS ----------
function timeAgo(dateStr) {
    if (!dateStr) return "";
    // SQLite timestamps UTC hain: "YYYY-MM-DD HH:MM:SS" → append Z to mark UTC
    let iso = dateStr.replace(" ", "T");
    if (!iso.endsWith("Z")) iso += "Z";
    const d = new Date(iso);
    const diff = (Date.now() - d.getTime()) / 1000;

    if (diff < 10) return "just now";
    if (diff < 60) return Math.floor(diff) + "s ago";
    if (diff < 3600) return Math.floor(diff / 60) + "m ago";
    if (diff < 86400) return Math.floor(diff / 3600) + "h ago";
    if (diff < 604800) return Math.floor(diff / 86400) + "d ago";
    return d.toLocaleDateString();
}

function escHtml(s) {
    if (!s) return "";
    return String(s).replace(/[&<>"']/g, c => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));
}

// ---------- ANNOUNCEMENTS BANNER ----------
async function loadAnnouncements() {
    try {
        const anns = await fetch("/api/announcements").then(r => r.json());
        const dismissed = JSON.parse(localStorage.getItem("gb_dismissed_ann") || "[]");
        const visible = anns.filter(a => !dismissed.includes(a.id));

        let banner = document.getElementById("announcementBanner");
        if (!banner) {
            banner = document.createElement("div");
            banner.id = "announcementBanner";
            const main = document.querySelector(".app") || document.body;
            main.insertBefore(banner, main.firstChild);
        }

        if (visible.length === 0) {
            banner.innerHTML = "";
            banner.style.display = "none";
            return;
        }

        banner.style.display = "block";
        banner.innerHTML = visible.map(a => {
            const colors = {
                info: "#3b82f6", warning: "#f59e0b",
                success: "#22c55e", danger: "#ef4444"
            };
            const bg = colors[a.type] || colors.info;
            return `
                <div class="ann-banner" style="background:${bg};">
                    <div class="ann-content">
                        <strong>${escHtml(a.title)}</strong>
                        <span>${escHtml(a.message)}</span>
                    </div>
                    ${a.dismissible ? `<button class="ann-close" onclick="dismissAnn(${a.id})">✕</button>` : ""}
                </div>
            `;
        }).join("");
    } catch (err) {
        console.error("Announcements:", err);
    }
}

function dismissAnn(id) {
    let dismissed = JSON.parse(localStorage.getItem("gb_dismissed_ann") || "[]");
    if (!dismissed.includes(id)) dismissed.push(id);
    localStorage.setItem("gb_dismissed_ann", JSON.stringify(dismissed));
    loadAnnouncements();
}

// ---------- HEADER RENDER ----------
function renderHeader(activePage = "") {
    const header = document.getElementById("siteHeader");
    if (!header) return;

    const isLoggedIn = !!CURRENT_USER;
    const role = CURRENT_USER ? CURRENT_USER.role : null;
    let dashUrl = "/login";
    if (role === "super_admin") dashUrl = "/super/dashboard";
    else if (role === "admin") dashUrl = "/admin/dashboard";
    else if (role === "user") dashUrl = "/user/dashboard";

    header.innerHTML = `
        <div class="topbar">
            <a href="/" class="brand" title="Go to Home / News">
                <img src="/static/images/logo.png" alt="GB News Logo" class="brand-logo-img" onerror="this.style.display='none'; this.nextElementSibling.style.display='inline';">
                <span class="brand-logo-fallback" style="display:none;">🏔️</span>
                <span class="brand-name" data-i18n="brand">GB News</span>
                <span class="brand-home-tag" data-i18n="nav_home">Home</span>
            </a>

            <div class="topbar-nav">
                <a href="/" class="top-link ${activePage === 'home' ? 'active' : ''}" data-i18n="nav_home">Home</a>
                <a href="/about" class="top-link ${activePage === 'about' ? 'active' : ''}" data-i18n="nav_about">About</a>
            </div>

            <div class="topbar-actions">
                <button id="langToggle" class="lang-toggle" onclick="toggleLanguage()">
                    ${CURRENT_LANG === "en" ? "اردو" : "EN"}
                </button>

                ${isLoggedIn
                    ? `<a href="${dashUrl}" class="btn-secondary btn-small" data-i18n="nav_dashboard">Dashboard</a>
                       <a href="/profile" class="btn-secondary btn-small" style="display:flex;align-items:center;gap:6px;padding:5px 10px;">
                           ${CURRENT_USER.profile_pic
                               ? `<img src="/${CURRENT_USER.profile_pic}" style="width:24px;height:24px;border-radius:50%;object-fit:cover;">`
                               : `<span style="width:24px;height:24px;border-radius:50%;background:var(--primary);color:white;display:inline-flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;">${(CURRENT_USER.full_name || "?").charAt(0).toUpperCase()}</span>`}
                           Profile
                       </a>
                       <button class="btn-danger btn-small" onclick="logout()" data-i18n="nav_logout">Logout</button>`
                    : `<a href="/login" class="btn-secondary btn-small" data-i18n="nav_login">Login</a>
                       <a href="/register" class="btn-primary btn-small" data-i18n="nav_register">Register</a>`
                }

                <button id="notifBell" class="icon-btn" style="display:none;">🔔</button>
            </div>
        </div>
    `;

    if (isLoggedIn) {
        const bell = document.getElementById("notifBell");
        if (bell) {
            bell.style.display = "inline-block";
            loadNotifCount();
            bell.addEventListener("click", () => {
                window.location.href = dashUrl;
            });
        }
    }

    applyTranslations();
}

async function loadNotifCount() {
    try {
        const data = await fetch("/api/notifications/unread-count").then(r => r.json());
        const bell = document.getElementById("notifBell");
        if (bell && data.count > 0) {
            bell.textContent = `🔔 ${data.count}`;
            bell.style.background = "#dc2626";
            bell.style.color = "white";
        }
    } catch (e) {}
}

// ---------- REACTION EMOJI ----------
const REACTION_EMOJI = {
    like: "👍", love: "❤️", haha: "😂", wow: "😮", sad: "😢", angry: "😡", care: "🤗"
};

// ---------- INIT ON EVERY PAGE ----------
async function initCommon(activePage = "") {
    await loadLanguage(CURRENT_LANG);
    await checkAuth();
    renderHeader(activePage);
    await loadAnnouncements();
    setupScrollTopButton();
}
// ---------- SCROLL-TO-TOP BUTTON ----------
function setupScrollTopButton() {
    if (document.getElementById("scrollTopBtn")) return;
    const btn = document.createElement("button");
    btn.id = "scrollTopBtn";
    btn.innerHTML = "↑";
    btn.title = "Back to top";
    document.body.appendChild(btn);
    btn.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
    window.addEventListener("scroll", () => {
        if (window.scrollY > 400) btn.classList.add("show");
        else btn.classList.remove("show");
    });
}