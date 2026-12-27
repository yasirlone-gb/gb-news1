// =========================================================
// GB NEWS — PROFILE PAGE LOGIC (all roles)
// =========================================================

async function initProfile() {
    await initCommon("");

    if (!CURRENT_USER) {
        window.location.href = "/login";
        return;
    }

    // Role-based nav
    const role = CURRENT_USER.role;
    const nav = document.getElementById("portalNav");
    if (role === "user") {
        nav.innerHTML = `
            <a href="/user/dashboard">🏠 Dashboard</a>
            <a href="/user/upload">➕ Upload News</a>
            <a href="/user/my-news">📋 My News</a>
            <a href="/user/bookmarks">🔖 Bookmarks</a>
            <a href="/user/apply-admin">🛡️ Apply Admin</a>
            <a href="/user/profile" class="active">👤 Profile</a>
        `;
    } else if (role === "admin") {
        nav.innerHTML = `
            <a href="/admin/dashboard">🏠 Dashboard</a>
            <a href="/admin/pending">⏳ Pending</a>
            <a href="/admin/approved">✅ Approved</a>
            <a href="/profile" class="active">👤 Profile</a>
        `;
    } else if (role === "super_admin") {
        nav.innerHTML = `
            <a href="/super/dashboard">🏠 Dashboard</a>
            <a href="/super/admins">👥 Admins</a>
            <a href="/super/applications">📋 Applications</a>
            <a href="/super/categories">🏷️ Categories</a>
            <a href="/super/news">📰 All News</a>
            <a href="/super/activity">📜 Activity</a>
            <a href="/super/about">👤 About Page</a>
            <a href="/super/announcements">📢 Announcements</a>
            <a href="/profile" class="active">⚙️ Profile</a>
        `;
    }

    // Load districts
    const dists = await fetch("/api/districts").then(r => r.json());
    const distSel = document.getElementById("districtSelect");
    distSel.innerHTML = '<option value="">—</option>' +
        dists.map(d => `<option value="${d.id}">${d.name}</option>`).join("");

    // Load profile
    try {
        const p = await fetchJSON("/api/profile");
        document.getElementById("usernameDisplay").value = p.username;
        document.getElementById("roleDisplay").value = p.role.toUpperCase();
        document.getElementById("fullNameInput").value = p.full_name || "";
        document.getElementById("emailInput").value = p.email || "";
        document.getElementById("phoneInput").value = p.phone || "";
        document.getElementById("districtSelect").value = p.district_id || "";

        // Avatar dikhao
        renderAvatar(p.profile_pic, p.full_name);
    } catch (err) {
        showToast("Profile load fail: " + err.message, "error");
    }

    // Save profile
    document.getElementById("saveProfileBtn").addEventListener("click", async () => {
        const msgEl = document.getElementById("profileMsg");
        const errEl = document.getElementById("profileErr");
        msgEl.style.display = "none";
        errEl.style.display = "none";

        const payload = {
            full_name: document.getElementById("fullNameInput").value.trim(),
            email: document.getElementById("emailInput").value.trim() || null,
            phone: document.getElementById("phoneInput").value.trim() || null,
            district_id: document.getElementById("districtSelect").value || null
        };

        if (!payload.full_name) {
            errEl.textContent = "Full name zaroori hai";
            errEl.style.display = "block";
            return;
        }

        try {
            await fetchJSON("/api/profile", {
                method: "PUT",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(payload)
            });
            msgEl.textContent = "✅ Profile updated!";
            msgEl.style.display = "block";
            CURRENT_USER.full_name = payload.full_name;
            renderHeader("");
        } catch (err) {
            errEl.textContent = err.message;
            errEl.style.display = "block";
        }
    });

    // Change password
    document.getElementById("changePasswordBtn").addEventListener("click", async () => {
        const msgEl = document.getElementById("pwdMsg");
        const errEl = document.getElementById("pwdErr");
        msgEl.style.display = "none";
        errEl.style.display = "none";

        const current = document.getElementById("currentPassword").value;
        const newPwd = document.getElementById("newPassword").value;
        const confirm = document.getElementById("confirmPassword").value;

        if (!current || !newPwd || !confirm) {
            errEl.textContent = "Saari fields bharna zaroori hai";
            errEl.style.display = "block";
            return;
        }
        if (newPwd.length < 4) {
            errEl.textContent = "Naya password kam se kam 4 characters ka ho";
            errEl.style.display = "block";
            return;
        }
        if (newPwd !== confirm) {
            errEl.textContent = "Naya password aur confirm password match nahi karte";
            errEl.style.display = "block";
            return;
        }

        try {
            await fetchJSON("/api/change-password", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({ current_password: current, new_password: newPwd })
            });
            msgEl.textContent = "✅ Password changed! Ab logout hokar dobara login karo.";
            msgEl.style.display = "block";
            document.getElementById("currentPassword").value = "";
            document.getElementById("newPassword").value = "";
            document.getElementById("confirmPassword").value = "";
            setTimeout(() => { logout(); }, 2000);
        } catch (err) {
            errEl.textContent = err.message;
            errEl.style.display = "block";
        }
    });

    // ================= AVATAR =================
    setupAvatarUpload();
}

// ---------- AVATAR FUNCTIONS ----------
function renderAvatar(picPath, name) {
    const box = document.getElementById("avatarPreview");
    if (!box) return;
    if (picPath) {
        box.innerHTML = `<img src="/${picPath}" style="width:100%;height:100%;object-fit:cover;">`;
    } else {
        const initials = (name || "?").split(" ").map(x => x[0]).join("").substring(0, 2).toUpperCase();
        box.textContent = initials;
    }
}

function setupAvatarUpload() {
    const btn = document.getElementById("uploadAvatarBtn");
    if (!btn) return;

    btn.addEventListener("click", async () => {
        const input = document.getElementById("avatarInput");
        const msgEl = document.getElementById("avatarMsg");
        const errEl = document.getElementById("avatarErr");
        msgEl.style.display = "none";
        errEl.style.display = "none";

        if (!input.files || !input.files.length) {
            errEl.textContent = "Pehle photo select karo";
            errEl.style.display = "block";
            return;
        }

        const file = input.files[0];
        if (file.size > 5 * 1024 * 1024) {
            errEl.textContent = "File 5 MB se choti honi chahiye";
            errEl.style.display = "block";
            return;
        }

        const fd = new FormData();
        fd.append("avatar", file);

        btn.disabled = true;
        btn.textContent = "Uploading...";

        try {
            const res = await fetch("/api/profile/avatar", { method: "POST", body: fd });
            const data = await res.json();
            if (!res.ok) {
                errEl.textContent = data.error || "Upload fail";
                errEl.style.display = "block";
                return;
            }

            msgEl.textContent = "✅ Profile picture update ho gayi!";
            msgEl.style.display = "block";
            renderAvatar(data.path, CURRENT_USER.full_name);
            CURRENT_USER.profile_pic = data.path;
            input.value = "";
            renderHeader("");
        } catch (err) {
            errEl.textContent = "Network error: " + err.message;
            errEl.style.display = "block";
        } finally {
            btn.disabled = false;
            btn.textContent = "📤 Upload Picture";
        }
    });
}