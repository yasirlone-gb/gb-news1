// =========================================================
// GB NEWS — SUPER ADMIN PORTAL LOGIC
// =========================================================

// ==================== DASHBOARD ====================
let districtChart, categoryChart, userDistrictChart;

async function initSuperDashboard() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "super_admin") {
        window.location.href = "/forbidden";
        return;
    }

    try {
        const data = await fetchJSON("/api/super/overview");
        document.getElementById("statUsers").textContent = data.users;
        document.getElementById("statAdmins").textContent = data.admins;
        document.getElementById("statPending").textContent = data.pending_news;
        document.getElementById("statApproved").textContent = data.approved_news;
        document.getElementById("statApplications").textContent = data.pending_applications;

        renderDistrictChart(data.district_stats);
        renderCategoryChart(data.category_stats);
    } catch (err) {
        showToast("Error: " + err.message, "error");
    }

    // NEW: User Stats (total + role + district-wise)
    try {
        const us = await fetchJSON("/api/super/user-stats");
        document.getElementById("statAllUsers").textContent = us.total;
        document.getElementById("statReporters").textContent = us.by_role.user || 0;
        document.getElementById("statAdminCount").textContent = us.by_role.admin || 0;
        renderUserDistrictChart(us.by_district);
    } catch (err) {
        console.error("User stats error:", err);
    }
}

function renderDistrictChart(data) {
    const ctx = document.getElementById("districtChart");
    if (!ctx) return;
    if (districtChart) districtChart.destroy();
    districtChart = new Chart(ctx, {
        type: "bar",
        data: {
            labels: data.map(d => d.name),
            datasets: [{
                label: "Approved News",
                data: data.map(d => d.cnt),
                backgroundColor: "#0f766e",
                borderRadius: 6
            }]
        },
        options: {
            scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
            plugins: { legend: { display: false } }
        }
    });
}

function renderCategoryChart(data) {
    const ctx = document.getElementById("categoryChart");
    if (!ctx) return;
    if (categoryChart) categoryChart.destroy();
    categoryChart = new Chart(ctx, {
        type: "doughnut",
        data: {
            labels: data.map(d => d.name),
            datasets: [{
                data: data.map(d => d.cnt),
                backgroundColor: ["#0f766e","#2563eb","#f59e0b","#dc2626","#8b5cf6","#22c55e","#ec4899","#14b8a6","#f97316","#6366f1","#64748b","#a855f7"]
            }]
        },
        options: { plugins: { legend: { position: "bottom" } } }
    });
}

// NEW: District-wise Users chart
function renderUserDistrictChart(data) {
    const ctx = document.getElementById("userDistrictChart");
    if (!ctx) return;
    if (userDistrictChart) userDistrictChart.destroy();
    userDistrictChart = new Chart(ctx, {
        type: "bar",
        data: {
            labels: data.map(d => d.district),
            datasets: [{
                label: "Users",
                data: data.map(d => d.cnt),
                backgroundColor: "#8b5cf6",
                borderRadius: 6
            }]
        },
        options: {
            scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
            plugins: { legend: { display: false } }
        }
    });
}

// ==================== ADMINS ====================
async function initSuperAdmins() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "super_admin") {
        window.location.href = "/forbidden";
        return;
    }

    const [cats, dists] = await Promise.all([
        fetch("/api/categories").then(r => r.json()),
        fetch("/api/districts").then(r => r.json())
    ]);

    const distSel = document.getElementById("promoteDistrictSelect");
    const catSel = document.getElementById("promoteCategorySelect");
    distSel.innerHTML = '<option value="">— Select —</option>' +
        dists.map(d => `<option value="${d.id}">${d.name}</option>`).join("");
    catSel.innerHTML = '<option value="">All Categories</option>' +
        cats.map(c => `<option value="${c.id}">${c.name}</option>`).join("");

    await loadPromotableUsers();

    document.getElementById("promoteBtn").addEventListener("click", async () => {
        const user_id = document.getElementById("promoteUserSelect").value;
        const district_id = document.getElementById("promoteDistrictSelect").value;
        const category_id = document.getElementById("promoteCategorySelect").value || null;

        if (!user_id || !district_id) {
            return showToast("User aur District dono select karo", "warning");
        }

        if (!confirm("Is user ko Regular Admin banayein?")) return;

        try {
            await fetchJSON("/api/super/promote", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({
                    user_id: parseInt(user_id),
                    assignments: [{
                        district_id: parseInt(district_id),
                        category_id: category_id ? parseInt(category_id) : null
                    }]
                })
            });
            showToast("✅ User promoted to admin!", "success");
            await loadAdminsList();
            await loadPromotableUsers();
        } catch (err) {
            showToast("❌ " + err.message, "error");
        }
    });

    await loadAdminsList();
}

async function loadPromotableUsers() {
    const sel = document.getElementById("promoteUserSelect");
    try {
        const res = await fetch("/api/super/users-list");
        if (res.ok) {
            const users = await res.json();
            sel.innerHTML = '<option value="">— Select User —</option>' +
                users.map(u => `<option value="${u.id}">${u.full_name} (${u.username})</option>`).join("");
        } else {
            sel.innerHTML = '<option value="">No users available</option>';
        }
    } catch (e) {
        sel.innerHTML = '<option value="">No users available</option>';
    }
}

async function loadAdminsList() {
    try {
        const admins = await fetchJSON("/api/super/admins");
        const box = document.getElementById("adminsList");
        if (!admins.length) {
            box.innerHTML = `<div class="empty-state"><div class="icon">👥</div><p>Koi admin nahi.</p></div>`;
            return;
        }
        box.innerHTML = admins.map(a => {
            const assigns = (a.assignments || []).map(x =>
                `<span class="assign-badge">📍 ${escHtml(x.district_name || "All")}${x.category_name ? " • " + escHtml(x.category_name) : ""}</span>`
            ).join("");
            return `
                <div class="admin-news-card" style="border-left-color:var(--primary);">
                    <div class="admin-news-header">
                        <div class="admin-news-title">${escHtml(a.full_name)} <small style="color:#64748b;">(${escHtml(a.username)})</small></div>
                        <button class="btn-danger btn-small" onclick="demoteAdmin(${a.id})">⬇️ Demote</button>
                    </div>
                    <div class="admin-assignments-row">${assigns || '<span style="color:#94a3b8;">No assignments</span>'}</div>
                </div>
            `;
        }).join("");
    } catch (err) {
        showToast("Error: " + err.message, "error");
    }
}

async function demoteAdmin(userId) {
    if (!confirm("Is admin ko Regular Admin se demote karein? (User ban jayega)")) return;
    try {
        await fetchJSON(`/api/super/demote/${userId}`, { method: "POST" });
        showToast("✅ Admin demoted", "success");
        await loadAdminsList();
    } catch (err) {
        showToast("❌ " + err.message, "error");
    }
}
window.demoteAdmin = demoteAdmin;

// ==================== APPLICATIONS ====================
async function initSuperApplications() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "super_admin") {
        window.location.href = "/forbidden";
        return;
    }
    await loadApplications();
}

async function loadApplications() {
    const box = document.getElementById("applicationsList");
    try {
        const apps = await fetchJSON("/api/super/applications");
        if (!apps.length) {
            box.innerHTML = `<div class="empty-state"><div class="icon">📋</div><p>Koi application nahi.</p></div>`;
            return;
        }
        box.innerHTML = apps.map(a => {
            const isPending = a.status === "pending";
            return `
                <div class="admin-news-card ${a.status === 'approved' ? 'approved' : a.status === 'rejected' ? 'rejected' : ''}">
                    <div class="admin-news-header">
                        <div class="admin-news-title">👤 ${escHtml(a.user_name)} (${escHtml(a.user_username)})</div>
                        <span class="status-badge ${a.status}">${a.status.toUpperCase()}</span>
                    </div>
                    <div class="admin-news-meta">
                        <span>📍 ${escHtml(a.district_name)}</span>
                        ${a.category_name ? `<span>🏷️ ${escHtml(a.category_name)}</span>` : '<span>🏷️ All Categories</span>'}
                        <span>🕒 ${timeAgo(a.created_at)}</span>
                    </div>
                    <div style="background:#f8fafc;padding:10px;border-radius:8px;margin:8px 0;font-size:13px;">
                        <strong>Reason:</strong> ${escHtml(a.reason)}
                        ${a.experience ? `<br><strong>Experience:</strong> ${escHtml(a.experience)}` : ""}
                    </div>
                    ${a.review_reason ? `<div class="reject-reason">Review: ${escHtml(a.review_reason)}</div>` : ""}
                    ${isPending ? `
                        <div class="admin-actions">
                            <button class="btn-primary btn-small confirm-approve" onclick="approveApp(${a.id})">✅ Approve & Promote</button>
                            <button class="btn-danger btn-small" onclick="rejectApp(${a.id})">❌ Reject</button>
                        </div>
                    ` : ""}
                </div>
            `;
        }).join("");
    } catch (err) {
        box.innerHTML = `<p class="loading">Error: ${err.message}</p>`;
    }
}

async function approveApp(id) {
    if (!confirm("Application approve karein? User Regular Admin ban jayega.")) return;
    try {
        await fetchJSON(`/api/super/applications/${id}/approve`, { method: "POST" });
        showToast("✅ Application approved & user promoted", "success");
        await loadApplications();
    } catch (err) {
        showToast("❌ " + err.message, "error");
    }
}
window.approveApp = approveApp;

async function rejectApp(id) {
    const reason = prompt("Rejection reason likhein:");
    if (!reason || !reason.trim()) return showToast("Reason zaroori hai", "warning");
    try {
        await fetchJSON(`/api/super/applications/${id}/reject`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({ reason: reason.trim() })
        });
        showToast("❌ Application rejected", "info");
        await loadApplications();
    } catch (err) {
        showToast("❌ " + err.message, "error");
    }
}
window.rejectApp = rejectApp;

// ==================== CATEGORIES ====================
async function initSuperCategories() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "super_admin") {
        window.location.href = "/forbidden";
        return;
    }

    document.getElementById("addCatBtn").addEventListener("click", async () => {
        const name = document.getElementById("catName").value.trim();
        const color = document.getElementById("catColor").value;
        if (!name) return showToast("Name zaroori hai", "warning");
        try {
            await fetchJSON("/api/super/categories", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({ name, color })
            });
            showToast("✅ Category added", "success");
            document.getElementById("catName").value = "";
            await loadCategories();
        } catch (err) {
            showToast("❌ " + err.message, "error");
        }
    });

    await loadCategories();
}

async function loadCategories() {
    const box = document.getElementById("categoriesList");
    try {
        const cats = await fetch("/api/categories").then(r => r.json());
        if (!cats.length) {
            box.innerHTML = `<p class="loading">Koi category nahi.</p>`;
            return;
        }
        box.innerHTML = cats.map(c => `
            <div class="score-item">
                <div class="score-info">
                    <span class="score-name">
                        <span class="category-tag" style="background:${c.color};">${escHtml(c.name)}</span>
                    </span>
                    <span class="score-meta">slug: ${escHtml(c.slug)}</span>
                </div>
                <button class="btn-danger btn-small" onclick="deleteCat(${c.id})">🗑️ Delete</button>
            </div>
        `).join("");
    } catch (err) {
        box.innerHTML = `<p class="loading">Error: ${err.message}</p>`;
    }
}

async function deleteCat(id) {
    if (!confirm("Category delete karein? (Sirf tab jab use mein na ho)")) return;
    try {
        await fetchJSON(`/api/super/categories/${id}`, { method: "DELETE" });
        showToast("✅ Deleted", "success");
        await loadCategories();
    } catch (err) {
        showToast("❌ " + err.message, "error");
    }
}
window.deleteCat = deleteCat;

// ==================== ALL NEWS ====================
async function initSuperNewsAll() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "super_admin") {
        window.location.href = "/forbidden";
        return;
    }

    const [cats, dists] = await Promise.all([
        fetch("/api/categories").then(r => r.json()),
        fetch("/api/districts").then(r => r.json())
    ]);
    document.getElementById("districtFilter").innerHTML = '<option value="">All Districts</option>' +
        dists.map(d => `<option value="${d.slug}">${d.name}</option>`).join("");
    document.getElementById("categoryFilter").innerHTML = '<option value="">All Categories</option>' +
        cats.map(c => `<option value="${c.slug}">${c.name}</option>`).join("");

    document.getElementById("applyBtn").addEventListener("click", loadAllNews);
    await loadAllNews();
}

async function loadAllNews() {
    const status = document.getElementById("statusFilter").value;
    const district = document.getElementById("districtFilter").value;
    const category = document.getElementById("categoryFilter").value;
    const params = new URLSearchParams();
    if (status) params.append("status", status);
    if (district) params.append("district", district);
    if (category) params.append("category", category);

    const box = document.getElementById("newsList");
    box.innerHTML = `<p class="loading">Loading...</p>`;

    try {
        const news = await fetchJSON(`/api/super/news/all?${params}`);
        if (!news.length) {
            box.innerHTML = `<div class="empty-state"><div class="icon">📰</div><p>Koi news nahi mili.</p></div>`;
            return;
        }
        box.innerHTML = news.map(n => renderSuperNewsCard(n)).join("");
    } catch (err) {
        box.innerHTML = `<p class="loading">Error: ${err.message}</p>`;
    }
}

function renderSuperNewsCard(n) {
    const media = n.media || [];
    const firstImage = media.find(m => m.type === "image");
    const thumb = firstImage ? `<img src="/${firstImage.path}">` : "📰";

    let actions = "";
    if (n.status === "pending") {
        actions = `
            <button class="btn-primary btn-small confirm-approve" onclick="approveNews(${n.id})">✅ Approve</button>
            <button class="btn-danger btn-small" onclick="rejectNews(${n.id})">❌ Reject</button>
            <button class="btn-danger btn-small" onclick="superDeleteNews(${n.id})">🗑️ Delete</button>
        `;
    } else if (n.status === "approved") {
        actions = `
            <a href="/news/${n.id}" target="_blank" class="btn-secondary btn-small">👁️ View</a>
            <button class="btn-danger btn-small" onclick="superDeleteNews(${n.id})">🗑️ Delete</button>
        `;
    } else {
        actions = `<button class="btn-danger btn-small" onclick="superDeleteNews(${n.id})">🗑️ Delete</button>`;
    }

    return `
        <div class="admin-news-card ${n.status === 'approved' ? 'approved' : n.status === 'rejected' ? 'rejected' : ''}">
            <div class="admin-news-header">
                <div class="admin-news-title">${escHtml(n.title_en || "—")}</div>
                <span class="status-badge ${n.status}">${n.status.toUpperCase()}</span>
            </div>
            <div class="admin-news-meta">
                <span class="category-tag" style="background:${n.category_color || "#64748b"};">${escHtml(n.category_name)}</span>
                <span>📍 ${escHtml(n.district_name)}</span>
                <span>👤 ${escHtml(n.author_name)}</span>
                <span>🕒 ${timeAgo(n.created_at)}</span>
            </div>
            <div class="admin-media-row">
                <div class="admin-media-thumb">${thumb}</div>
            </div>
            <div class="admin-news-content">${escHtml((n.content_en || "").substring(0, 200))}...</div>
            <div class="admin-actions">${actions}</div>
        </div>
    `;
}

async function superDeleteNews(id) {
    if (!confirm("News delete karein? (Super Admin override)")) return;
    try {
        await fetchJSON(`/api/super/news/${id}`, { method: "DELETE" });
        showToast("🗑️ News deleted", "success");
        await loadAllNews();
    } catch (err) {
        showToast("❌ " + err.message, "error");
    }
}
window.superDeleteNews = superDeleteNews;

// ==================== ACTIVITY LOG ====================
async function initSuperActivity() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "super_admin") {
        window.location.href = "/forbidden";
        return;
    }

    try {
        const log = await fetchJSON("/api/super/activity-log");
        const box = document.getElementById("activityList");
        if (!log.length) {
            box.innerHTML = `<div class="empty-state"><div class="icon">📜</div><p>Koi activity nahi.</p></div>`;
            return;
        }
        box.innerHTML = log.map(a => `
            <div class="score-item">
                <div class="score-info">
                    <span class="score-name">${escHtml(a.user_name || "System")} <span style="color:#64748b;font-weight:400;">(${escHtml(a.user_username || "")})</span></span>
                    <span class="score-meta">
                        <strong>${escHtml(a.action)}</strong>
                        ${a.target_type ? `• ${a.target_type} #${a.target_id}` : ""}
                        ${a.note ? `• ${escHtml(a.note)}` : ""}
                        • 🕒 ${timeAgo(a.created_at)}
                    </span>
                </div>
            </div>
        `).join("");
    } catch (err) {
        box.innerHTML = `<p class="loading">Error: ${err.message}</p>`;
    }
}

// ==================== ABOUT PAGE ====================
async function initSuperAbout() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "super_admin") {
        window.location.href = "/forbidden";
        return;
    }

    await loadAboutSettings();

    document.getElementById("saveAboutBtn").addEventListener("click", async () => {
        const payload = {
            dev_name: document.getElementById("dev_name").value,
            dev_location: document.getElementById("dev_location").value,
            dev_role: document.getElementById("dev_role").value,
            dev_bio: document.getElementById("dev_bio").value,
            dev_motto: document.getElementById("dev_motto").value,
            dev_mission: document.getElementById("dev_mission").value,
            dev_story: document.getElementById("dev_story").value,
            dev_tech_stack: document.getElementById("dev_tech_stack").value,
            dev_github: document.getElementById("dev_github").value,
            dev_email: document.getElementById("dev_email").value,
            dev_whatsapp: document.getElementById("dev_whatsapp").value,
            dev_twitter: document.getElementById("dev_twitter").value,
            dev_footer_note: document.getElementById("dev_footer_note").value,
            dev_version: document.getElementById("dev_version").value
        };

        try {
            await fetchJSON("/api/super/about", {
                method: "PUT",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(payload)
            });
            const msg = document.getElementById("aboutMsg");
            msg.textContent = "✅ Saved!";
            msg.style.display = "block";
            setTimeout(() => { msg.style.display = "none"; }, 2000);
        } catch (err) {
            showToast("❌ " + err.message, "error");
        }
    });

    document.getElementById("uploadPhotoBtn").addEventListener("click", async () => {
        const input = document.getElementById("photoInput");
        if (!input.files || !input.files.length) {
            return showToast("Pehle photo select karo", "warning");
        }
        const fd = new FormData();
        fd.append("photo", input.files[0]);
        try {
            const res = await fetch("/api/super/about/photo", { method: "POST", body: fd });
            const data = await res.json();
            if (!res.ok) return showToast(data.error || "Upload fail", "error");
            showToast("✅ Photo updated", "success");
            const preview = document.getElementById("photoPreview");
            preview.innerHTML = `<img src="/${data.path}" style="width:100%;height:100%;object-fit:cover;border-radius:50%;">`;
        } catch (err) {
            showToast("❌ " + err.message, "error");
        }
    });
}

async function loadAboutSettings() {
    try {
        const a = await fetchJSON("/api/about");
        const fields = [
            "dev_name", "dev_location", "dev_role", "dev_bio", "dev_motto",
            "dev_mission", "dev_story", "dev_tech_stack", "dev_github",
            "dev_email", "dev_whatsapp", "dev_twitter", "dev_footer_note", "dev_version"
        ];
        fields.forEach(f => {
            const el = document.getElementById(f);
            if (el) el.value = a[f] || "";
        });
        const preview = document.getElementById("photoPreview");
        if (a.dev_photo) {
            preview.innerHTML = `<img src="/${a.dev_photo}" style="width:100%;height:100%;object-fit:cover;border-radius:50%;">`;
        } else {
            preview.textContent = (a.dev_name || "Y").charAt(0);
        }
    } catch (err) {
        showToast("About load fail: " + err.message, "error");
    }
}

// ==================== ANNOUNCEMENTS ====================
async function initSuperAnnouncements() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "super_admin") {
        window.location.href = "/forbidden";
        return;
    }

    document.getElementById("createAnnBtn").addEventListener("click", async () => {
        const payload = {
            title: document.getElementById("annTitle").value.trim(),
            message: document.getElementById("annMessage").value.trim(),
            type: document.getElementById("annType").value,
            priority: parseInt(document.getElementById("annPriority").value) || 0,
            dismissible: document.getElementById("annDismissible").value === "1",
            is_active: true
        };
        if (!payload.title || !payload.message) {
            return showToast("Title aur message zaroori hain", "warning");
        }
        try {
            await fetchJSON("/api/super/announcements", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(payload)
            });
            showToast("✅ Announcement created", "success");
            document.getElementById("annTitle").value = "";
            document.getElementById("annMessage").value = "";
            await loadAnnouncementsList();
        } catch (err) {
            showToast("❌ " + err.message, "error");
        }
    });

    await loadAnnouncementsList();
}

async function loadAnnouncementsList() {
    const box = document.getElementById("announcementsList");
    try {
        const list = await fetchJSON("/api/super/announcements");
        if (!list.length) {
            box.innerHTML = `<div class="empty-state"><div class="icon">📢</div><p>Koi announcement nahi.</p></div>`;
            return;
        }
        box.innerHTML = list.map(a => `
            <div class="announcement-item ${a.type}">
                <div class="ann-header">
                    <div class="ann-title">${escHtml(a.title)}</div>
                    <span class="status-badge ${a.is_active ? 'approved' : 'deleted'}">
                        ${a.is_active ? '● ACTIVE' : '○ INACTIVE'}
                    </span>
                </div>
                <div class="ann-msg">${escHtml(a.message)}</div>
                <div class="ann-meta">
                    <span>Type: ${a.type}</span>
                    <span>Priority: ${a.priority}</span>
                    <span>${a.dismissible ? "Dismissible" : "Not dismissible"}</span>
                    <span>🕒 ${timeAgo(a.created_at)}</span>
                </div>
                <div class="admin-actions">
                    <button class="btn-secondary btn-small" onclick="toggleAnn(${a.id})">
                        ${a.is_active ? "⏸️ Deactivate" : "▶️ Activate"}
                    </button>
                    <button class="btn-secondary btn-small" onclick="editAnn(${a.id}, '${escHtml(a.title).replace(/'/g, "\\'")}', '${escHtml(a.message).replace(/'/g, "\\'")}', '${a.type}')">✏️ Edit</button>
                    <button class="btn-danger btn-small" onclick="deleteAnn(${a.id})">🗑️ Delete</button>
                </div>
            </div>
        `).join("");
    } catch (err) {
        box.innerHTML = `<p class="loading">Error: ${err.message}</p>`;
    }
}

async function toggleAnn(id) {
    try {
        await fetchJSON(`/api/super/announcements/${id}/toggle`, { method: "POST" });
        showToast("✅ Toggled", "success");
        await loadAnnouncementsList();
    } catch (err) {
        showToast("❌ " + err.message, "error");
    }
}
window.toggleAnn = toggleAnn;

async function editAnn(id, oldTitle, oldMsg, oldType) {
    const title = prompt("Title:", oldTitle);
    if (title === null) return;
    const message = prompt("Message:", oldMsg);
    if (message === null) return;
    try {
        await fetchJSON(`/api/super/announcements/${id}`, {
            method: "PUT",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({ title: title.trim(), message: message.trim(), type: oldType })
        });
        showToast("✅ Updated", "success");
        await loadAnnouncementsList();
    } catch (err) {
        showToast("❌ " + err.message, "error");
    }
}
window.editAnn = editAnn;

async function deleteAnn(id) {
    if (!confirm("Announcement delete karein?")) return;
    try {
        await fetchJSON(`/api/super/announcements/${id}`, { method: "DELETE" });
        showToast("🗑️ Deleted", "success");
        await loadAnnouncementsList();
    } catch (err) {
        showToast("❌ " + err.message, "error");
    }
}
window.deleteAnn = deleteAnn;