// =========================================================
// GB NEWS — ADMIN PORTAL LOGIC
// =========================================================

// ---------- Shared: Render Admin News Card ----------
function renderAdminNewsCard(n, showStatus = "pending") {
    const media = n.media || [];
    const mediaHtml = media.length ? `
        <div class="admin-media-row">
            ${media.slice(0, 6).map(m => `
                <div class="admin-media-thumb">
                    ${m.type === "video"
                        ? `<video src="/${m.path}" muted></video>`
                        : `<img src="/${m.path}">`}
                </div>
            `).join("")}
            ${media.length > 6 ? `<div class="admin-media-thumb">+${media.length - 6}</div>` : ""}
        </div>
    ` : "";

    const statusBadge = `<span class="status-badge ${n.status}">${n.status.toUpperCase()}</span>`;
    const categoryBadge = `<span class="category-tag" style="background:${n.category_color || "#64748b"};">${escHtml(n.category_name || "")}</span>`;
    const districtBadge = `<span class="district-tag">📍 ${escHtml(n.district_name || "")}</span>`;

    const content = (n.content_en || n.content || "").substring(0, 250);

    let actions = "";
    if (showStatus === "pending") {
        actions = `
            <button class="btn-primary btn-small confirm-approve" onclick="approveNews(${n.id})">✅ Approve</button>
            <button class="btn-danger btn-small" onclick="rejectNews(${n.id})">❌ Reject</button>
            <button class="btn-secondary btn-small" onclick="deleteAdminNews(${n.id})">🗑️ Delete</button>
            <a href="/admin/edit/${n.id}" class="btn-secondary btn-small">✏️ Edit</a>
        `;
    } else {
        actions = `
            <a href="/news/${n.id}" class="btn-secondary btn-small" target="_blank">👁️ View</a>
            <a href="/admin/edit/${n.id}" class="btn-secondary btn-small">✏️ Edit</a>
            <button class="btn-danger btn-small" onclick="deleteAdminNews(${n.id})">🗑️ Delete</button>
        `;
    }

    return `
        <div class="admin-news-card ${showStatus === 'approved' ? 'approved' : ''}">
            <div class="admin-news-header">
                <div class="admin-news-title">${escHtml(n.title_en || n.title || "—")}</div>
                ${statusBadge}
            </div>
            <div class="admin-news-meta">
                ${categoryBadge} ${districtBadge}
                <span>👤 ${escHtml(n.author_name || "")}</span>
                <span>🕒 ${timeAgo(n.created_at)}</span>
                ${n.views ? `<span>👁️ ${n.views}</span>` : ""}
            </div>
            ${mediaHtml}
            <div class="admin-news-content">${escHtml(content)}...</div>
            <div class="admin-actions">${actions}</div>
        </div>
    `;
}

// ---------- Approve / Reject / Delete ----------
async function approveNews(id) {
    if (!confirm("Ye news approve karein? Public par live ho jayegi.")) return;
    try {
        await fetchJSON(`/api/admin/news/${id}/approve`, { method: "POST" });
        showToast("✅ News approved!", "success");
        reloadCurrentAdminView();
    } catch (err) { showToast("❌ " + err.message, "error"); }
}
window.approveNews = approveNews;

async function rejectNews(id) {
    const reason = prompt("Rejection reason likhein:");
    if (!reason || !reason.trim()) return showToast("Reason zaroori hai", "warning");
    try {
        await fetchJSON(`/api/admin/news/${id}/reject`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({ reason: reason.trim() })
        });
        showToast("❌ News rejected", "info");
        reloadCurrentAdminView();
    } catch (err) { showToast("❌ " + err.message, "error"); }
}
window.rejectNews = rejectNews;

async function deleteAdminNews(id) {
    if (!confirm("Ye news delete karein? (Soft delete — public se hat jayegi)")) return;
    try {
        await fetchJSON(`/api/admin/news/${id}`, { method: "DELETE" });
        showToast("🗑️ News deleted", "success");
        reloadCurrentAdminView();
    } catch (err) { showToast("❌ " + err.message, "error"); }
}
window.deleteAdminNews = deleteAdminNews;

function reloadCurrentAdminView() {
    if (typeof initAdminPending === "function" && document.getElementById("pendingList")) initAdminPending();
    if (typeof initAdminApproved === "function" && document.getElementById("approvedList")) initAdminApproved();
    if (typeof initAdminDashboard === "function" && document.getElementById("pendingPreview")) initAdminDashboard();
}

// ==================== DASHBOARD ====================
async function initAdminDashboard() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "admin") {
        window.location.href = "/forbidden";
        return;
    }

    try {
        const stats = await fetchJSON("/api/admin/stats");
        document.getElementById("statPending").textContent = stats.pending;
        document.getElementById("statApproved").textContent = stats.approved;
        document.getElementById("statRejected").textContent = stats.rejected;

        const pending = await fetchJSON("/api/admin/pending");
        const box = document.getElementById("pendingPreview");
        if (!pending.length) {
            box.innerHTML = `<p style="color:#64748b;">🎉 Koi pending news nahi! Sab clear hai.</p>`;
        } else {
            box.innerHTML = pending.slice(0, 5).map(n => renderAdminNewsCard(n, "pending")).join("");
        }
    } catch (err) {
        showToast("Error: " + err.message, "error");
    }
}

// ==================== PENDING ====================
async function initAdminPending() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "admin") {
        window.location.href = "/forbidden";
        return;
    }
    const box = document.getElementById("pendingList");
    try {
        const pending = await fetchJSON("/api/admin/pending");
        if (!pending.length) {
            box.innerHTML = `<div class="empty-state"><div class="icon">🎉</div><p>Koi pending news nahi. Sab clear hai!</p></div>`;
            return;
        }
        box.innerHTML = pending.map(n => renderAdminNewsCard(n, "pending")).join("");
    } catch (err) {
        box.innerHTML = `<p class="loading">Error: ${err.message}</p>`;
    }
}

// ==================== APPROVED ====================
async function initAdminApproved() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "admin") {
        window.location.href = "/forbidden";
        return;
    }
    const box = document.getElementById("approvedList");
    try {
        const approved = await fetchJSON("/api/admin/approved");
        if (!approved.length) {
            box.innerHTML = `<div class="empty-state"><div class="icon">📭</div><p>Koi approved news nahi.</p></div>`;
            return;
        }
        box.innerHTML = approved.map(n => renderAdminNewsCard(n, "approved")).join("");
    } catch (err) {
        box.innerHTML = `<p class="loading">Error: ${err.message}</p>`;
    }
}

// ==================== EDIT NEWS (Admin) ====================
let adminEditNewFiles = [];
let adminEditRemovedPaths = [];

async function initAdminEditNews(newsId) {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "admin") {
        window.location.href = "/forbidden";
        return;
    }

    // Load categories + districts (disabled but show names)
    const [cats, dists] = await Promise.all([
        fetch("/api/categories").then(r => r.json()),
        fetch("/api/districts").then(r => r.json())
    ]);
    const catSel = document.getElementById("categorySelect");
    const distSel = document.getElementById("districtSelect");
    catSel.innerHTML = cats.map(c => `<option value="${c.id}">${c.name}</option>`).join("");
    distSel.innerHTML = dists.map(d => `<option value="${d.id}">${d.name}</option>`).join("");

    try {
        // Admin pending + approved dono se dhoondo (sab apne area ki)
        const [pending, approved] = await Promise.all([
            fetchJSON("/api/admin/pending"),
            fetchJSON("/api/admin/approved")
        ]);
        const n = [...pending, ...approved].find(x => x.id === newsId);
        if (!n) {
            document.getElementById("editForm").innerHTML = "<p>News not found ya aapke area ki nahi hai.</p>";
            return;
        }

        document.getElementById("titleEn").value = n.title_en || "";
        document.getElementById("titleUr").value = n.title_ur || "";
        document.getElementById("contentEn").value = n.content_en || "";
        document.getElementById("contentUr").value = n.content_ur || "";
        catSel.value = n.category_id;
        distSel.value = n.district_id;

        renderExistingAdminMedia(n.media || []);

        const dropzone = document.getElementById("dropzone");
        const mediaInput = document.getElementById("mediaInput");
        const preview = document.getElementById("newMediaPreview");

        dropzone.addEventListener("click", () => mediaInput.click());
        mediaInput.addEventListener("change", e => {
            for (const f of e.target.files) adminEditNewFiles.push(f);
            renderNewAdminPreview();
        });

        function renderNewAdminPreview() {
            preview.innerHTML = adminEditNewFiles.map((f, i) => {
                const isVideo = f.type.startsWith("video");
                const url = URL.createObjectURL(f);
                return `
                    <div class="media-preview-item">
                        ${isVideo ? `<video src="${url}" muted></video>` : `<img src="${url}">`}
                        <button type="button" class="remove-media" onclick="removeAdminEditFile(${i})">✕</button>
                    </div>
                `;
            }).join("");
        }
        window.removeAdminEditFile = (i) => {
            adminEditNewFiles.splice(i, 1);
            renderNewAdminPreview();
        };

        document.getElementById("editForm").addEventListener("submit", async e => {
            e.preventDefault();
            const errorBox = document.getElementById("formError");
            errorBox.style.display = "none";

            const fd = new FormData();
            fd.append("title_en", document.getElementById("titleEn").value.trim());
            fd.append("title_ur", document.getElementById("titleUr").value.trim());
            fd.append("content_en", document.getElementById("contentEn").value.trim());
            fd.append("content_ur", document.getElementById("contentUr").value.trim());
            adminEditRemovedPaths.forEach(p => fd.append("remove_media", p));
            adminEditNewFiles.forEach(f => {
                if (f.type.startsWith("video")) fd.append("videos", f);
                else fd.append("images", f);
            });

            const submitBtn = document.getElementById("submitBtn");
            submitBtn.disabled = true;
            submitBtn.textContent = "Saving...";

            try {
                const res = await fetch(`/api/admin/news/${newsId}`, { method: "PUT", body: fd });
                const data = await res.json();
                if (!res.ok) {
                    errorBox.textContent = data.error || "Update fail";
                    errorBox.style.display = "block";
                    return;
                }
                showToast("✅ News updated!", "success");
                setTimeout(() => { window.location.href = "/admin/approved"; }, 900);
            } catch (err) {
                errorBox.textContent = "Network error: " + err.message;
                errorBox.style.display = "block";
            } finally {
                submitBtn.disabled = false;
                submitBtn.textContent = "💾 Save Changes";
            }
        });

    } catch (err) {
        showToast("Load fail: " + err.message, "error");
    }
}

function renderExistingAdminMedia(media) {
    const box = document.getElementById("existingMedia");
    if (!media.length) {
        box.innerHTML = '<p style="color:#64748b;font-size:13px;">Koi media nahi</p>';
        return;
    }
    box.innerHTML = media.map((m, i) => {
        const isVideo = m.type === "video";
        return `
            <div class="media-preview-item">
                ${isVideo ? `<video src="/${m.path}" muted></video>` : `<img src="/${m.path}">`}
                <span class="file-type">${isVideo ? "🎬" : "🖼️"}</span>
                <button type="button" class="remove-media" onclick="removeAdminExistingMedia(${i}, '${m.path}')">✕</button>
            </div>
        `;
    }).join("");

    window.removeAdminExistingMedia = (i, path) => {
        adminEditRemovedPaths.push(path);
        box.children[i].style.display = "none";
    };
}