// =========================================================
// GB NEWS — USER (REPORTER) PORTAL LOGIC
// =========================================================

// ---------- SHARED: Render a my-news item ----------
function renderMyNewsItem(n) {
    const media = n.media || [];
    const firstImage = media.find(m => m.type === "image");
    const thumbHtml = firstImage
        ? `<img src="/${firstImage.path}" alt="">`
        : (media.some(m => m.type === "video") ? "🎬" : "📰");

    const editable = ["pending", "rejected", "draft"].includes(n.status);
    const title = n.title_en || n.title || "—";

    return `
        <div class="my-news-item">
            <div class="my-news-thumb">${thumbHtml}</div>
            <div class="my-news-info">
                <div class="my-news-title">${escHtml(title)}</div>
                <div class="my-news-meta">
                    <span class="status-badge ${n.status}">${n.status.toUpperCase()}</span>
                    <span>${escHtml(n.category_name || "")}</span>
                    <span>📍 ${escHtml(n.district_name || "")}</span>
                    <span>🕒 ${timeAgo(n.created_at)}</span>
                    ${n.views ? `<span>👁️ ${n.views}</span>` : ""}
                </div>
                ${n.status === "rejected" && n.rejection_reason
                    ? `<div class="reject-reason">❌ Reason: ${escHtml(n.rejection_reason)}</div>`
                    : ""}
                <div class="action-btns">
                    ${n.status === "approved" ? `<a href="/news/${n.id}" class="btn-secondary btn-small">👁️ View</a>` : ""}
                    ${editable ? `<a href="/user/edit/${n.id}" class="btn-secondary btn-small">✏️ Edit</a>` : ""}
                    ${editable ? `<button class="btn-danger btn-small" onclick="deleteMyNews(${n.id})">🗑️ Delete</button>` : ""}
                </div>
            </div>
        </div>
    `;
}

async function deleteMyNews(id) {
    if (!confirm("Ye news delete karein?")) return;
    try {
        await fetchJSON(`/api/news/${id}`, { method: "DELETE" });
        showToast("✅ Deleted", "success");
        if (typeof initUserMyNews === "function") initUserMyNews();
        if (typeof initUserDashboard === "function") initUserDashboard();
    } catch (err) { showToast("❌ " + err.message, "error"); }
}
window.deleteMyNews = deleteMyNews;

// ==================== DASHBOARD ====================
async function initUserDashboard() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "user") {
        window.location.href = "/forbidden";
        return;
    }

    try {
        const news = await fetchJSON("/api/my-news");
        const total = news.length;
        const pending = news.filter(n => n.status === "pending").length;
        const approved = news.filter(n => n.status === "approved").length;
        const rejected = news.filter(n => n.status === "rejected").length;

        document.getElementById("statTotal").textContent = total;
        document.getElementById("statPending").textContent = pending;
        document.getElementById("statApproved").textContent = approved;
        document.getElementById("statRejected").textContent = rejected;

        const recent = news.slice(0, 5);
        const box = document.getElementById("recentList");
        if (!recent.length) {
            box.innerHTML = `<p style="color:#64748b;">Abhi tak koi news upload nahi ki. <a href="/user/upload">Upload karein</a></p>`;
        } else {
            box.innerHTML = recent.map(n => renderMyNewsItem(n)).join("");
        }
    } catch (err) {
        showToast("Error: " + err.message, "error");
    }
}

// ==================== UPLOAD ====================
let selectedFiles = [];

async function initUserUpload() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "user") {
        window.location.href = "/forbidden";
        return;
    }

    await loadCategoryDistrictSelects("categorySelect", "districtSelect");

    const dropzone = document.getElementById("dropzone");
    const mediaInput = document.getElementById("mediaInput");
    const preview = document.getElementById("mediaPreview");

    dropzone.addEventListener("click", () => mediaInput.click());
    dropzone.addEventListener("dragover", e => { e.preventDefault(); dropzone.classList.add("dragover"); });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone.addEventListener("drop", e => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
        handleFiles(e.dataTransfer.files);
    });
    mediaInput.addEventListener("change", e => handleFiles(e.target.files));

    function handleFiles(files) {
        for (const f of files) {
            if (f.size > 100 * 1024 * 1024) {
                showToast(`File too big: ${f.name}`, "warning");
                continue;
            }
            selectedFiles.push(f);
        }
        renderPreview();
    }

    function renderPreview() {
        preview.innerHTML = selectedFiles.map((f, i) => {
            const isVideo = f.type.startsWith("video");
            const url = URL.createObjectURL(f);
            return `
                <div class="media-preview-item">
                    ${isVideo
                        ? `<video src="${url}" muted></video><span class="file-type">🎬 Video</span>`
                        : `<img src="${url}"><span class="file-type">🖼️ Image</span>`}
                    <button type="button" class="remove-media" onclick="removeSelectedFile(${i})">✕</button>
                </div>
            `;
        }).join("");
    }

    window.removeSelectedFile = (i) => {
        selectedFiles.splice(i, 1);
        renderPreview();
    };

    document.getElementById("uploadForm").addEventListener("submit", async e => {
        e.preventDefault();
        const errorBox = document.getElementById("formError");
        errorBox.style.display = "none";

        const title_en = document.getElementById("titleEn").value.trim();
        const title_ur = document.getElementById("titleUr").value.trim();
        const content_en = document.getElementById("contentEn").value.trim();
        const content_ur = document.getElementById("contentUr").value.trim();
        const category_id = document.getElementById("categorySelect").value;
        const district_id = document.getElementById("districtSelect").value;

        if (!title_en || !content_en || !category_id || !district_id) {
            errorBox.textContent = "Title (EN), Content (EN), Category aur District zaroori hain";
            errorBox.style.display = "block";
            return;
        }

        const fd = new FormData();
        fd.append("title_en", title_en);
        fd.append("title_ur", title_ur);
        fd.append("content_en", content_en);
        fd.append("content_ur", content_ur);
        fd.append("category_id", category_id);
        fd.append("district_id", district_id);

        selectedFiles.forEach(f => {
            if (f.type.startsWith("video")) fd.append("videos", f);
            else fd.append("images", f);
        });

        const submitBtn = document.getElementById("submitBtn");
        submitBtn.disabled = true;
        submitBtn.textContent = "Uploading...";

        try {
            const res = await fetch("/api/news", { method: "POST", body: fd });
            const data = await res.json();
            if (!res.ok) {
                errorBox.textContent = data.error || "Upload fail";
                errorBox.style.display = "block";
                return;
            }
            showToast("✅ News submitted! Admin approval ka intezar karein.", "success");
            setTimeout(() => { window.location.href = "/user/my-news"; }, 1000);
        } catch (err) {
            errorBox.textContent = "Network error: " + err.message;
            errorBox.style.display = "block";
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = "🚀 Submit for Approval";
        }
    });
}

async function loadCategoryDistrictSelects(catId, distId) {
    const [cats, dists] = await Promise.all([
        fetch("/api/categories").then(r => r.json()),
        fetch("/api/districts").then(r => r.json())
    ]);
    const catSel = document.getElementById(catId);
    const distSel = document.getElementById(distId);
    catSel.innerHTML = '<option value="">— Select —</option>' +
        cats.map(c => `<option value="${c.id}">${c.name}</option>`).join("");
    distSel.innerHTML = '<option value="">— Select —</option>' +
        dists.map(d => `<option value="${d.id}">${d.name}</option>`).join("");
}

// ==================== EDIT NEWS ====================
let editNewFiles = [];
let editRemovedPaths = [];

async function initUserEditNews(newsId) {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "user") {
        window.location.href = "/forbidden";
        return;
    }

    await loadCategoryDistrictSelects("categorySelect", "districtSelect");

    try {
        const news = await fetchJSON("/api/my-news");
        const n = news.find(x => x.id === newsId);
        if (!n) {
            document.getElementById("editForm").innerHTML = "<p>News not found</p>";
            return;
        }

        document.getElementById("titleEn").value = n.title_en || "";
        document.getElementById("titleUr").value = n.title_ur || "";
        document.getElementById("contentEn").value = n.content_en || "";
        document.getElementById("contentUr").value = n.content_ur || "";
        document.getElementById("categorySelect").value = n.category_id;
        document.getElementById("districtSelect").value = n.district_id;

        renderExistingMedia(n.media || []);

        const dropzone = document.getElementById("dropzone");
        const mediaInput = document.getElementById("mediaInput");
        const preview = document.getElementById("newMediaPreview");

        dropzone.addEventListener("click", () => mediaInput.click());
        mediaInput.addEventListener("change", e => {
            for (const f of e.target.files) editNewFiles.push(f);
            renderNewPreview();
        });

        function renderNewPreview() {
            preview.innerHTML = editNewFiles.map((f, i) => {
                const isVideo = f.type.startsWith("video");
                const url = URL.createObjectURL(f);
                return `
                    <div class="media-preview-item">
                        ${isVideo ? `<video src="${url}" muted></video>` : `<img src="${url}">`}
                        <button type="button" class="remove-media" onclick="removeEditFile(${i})">✕</button>
                    </div>
                `;
            }).join("");
        }
        window.removeEditFile = (i) => { editNewFiles.splice(i, 1); renderNewPreview(); };

        document.getElementById("editForm").addEventListener("submit", async e => {
            e.preventDefault();
            const errorBox = document.getElementById("formError");
            errorBox.style.display = "none";

            const fd = new FormData();
            fd.append("title_en", document.getElementById("titleEn").value.trim());
            fd.append("title_ur", document.getElementById("titleUr").value.trim());
            fd.append("content_en", document.getElementById("contentEn").value.trim());
            fd.append("content_ur", document.getElementById("contentUr").value.trim());
            fd.append("category_id", document.getElementById("categorySelect").value);
            fd.append("district_id", document.getElementById("districtSelect").value);

            editRemovedPaths.forEach(p => fd.append("remove_media", p));
            editNewFiles.forEach(f => {
                if (f.type.startsWith("video")) fd.append("videos", f);
                else fd.append("images", f);
            });

            const submitBtn = document.getElementById("submitBtn");
            submitBtn.disabled = true;
            submitBtn.textContent = "Saving...";

            try {
                const res = await fetch(`/api/news/${newsId}`, { method: "PUT", body: fd });
                const data = await res.json();
                if (!res.ok) {
                    errorBox.textContent = data.error || "Update fail";
                    errorBox.style.display = "block";
                    return;
                }
                showToast("✅ Updated! Re-approval ke liye bhej diya.", "success");
                setTimeout(() => { window.location.href = "/user/my-news"; }, 1000);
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

function renderExistingMedia(media) {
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
                <button type="button" class="remove-media" onclick="removeExistingMedia(${i}, '${m.path}')">✕</button>
            </div>
        `;
    }).join("");

    window.removeExistingMedia = (i, path) => {
        editRemovedPaths.push(path);
        box.children[i].style.display = "none";
    };
}

// ==================== MY NEWS ====================
async function initUserMyNews() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "user") {
        window.location.href = "/forbidden";
        return;
    }
    try {
        const news = await fetchJSON("/api/my-news");
        const box = document.getElementById("newsList");
        if (!news.length) {
            box.innerHTML = `<div class="empty-state"><div class="icon">📭</div><p>Abhi tak koi news nahi. <a href="/user/upload">Upload karein</a></p></div>`;
        } else {
            box.innerHTML = news.map(n => renderMyNewsItem(n)).join("");
        }
    } catch (err) {
        showToast("Error: " + err.message, "error");
    }
}

// ==================== APPLY ADMIN ====================
async function initUserApplyAdmin() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "user") {
        window.location.href = "/forbidden";
        return;
    }

    const distSel = document.getElementById("districtSelect");
    const catSel = document.getElementById("categorySelect");

    const [cats, dists] = await Promise.all([
        fetch("/api/categories").then(r => r.json()),
        fetch("/api/districts").then(r => r.json())
    ]);
    distSel.innerHTML = '<option value="">— Select —</option>' +
        dists.map(d => `<option value="${d.id}">${d.name}</option>`).join("");
    catSel.innerHTML = '<option value="">All Categories</option>' +
        cats.map(c => `<option value="${c.id}">${c.name}</option>`).join("");

    await loadApplications();

    document.getElementById("applyForm").addEventListener("submit", async e => {
        e.preventDefault();
        const errorBox = document.getElementById("formError");
        errorBox.style.display = "none";

        const district_id = distSel.value;
        const category_id = catSel.value || null;
        const reason = document.getElementById("reasonInput").value.trim();
        const experience = document.getElementById("experienceInput").value.trim();

        if (!district_id || !reason) {
            errorBox.textContent = "District aur reason zaroori hain";
            errorBox.style.display = "block";
            return;
        }

        const btn = document.getElementById("applyBtn");
        btn.disabled = true;
        btn.textContent = "Submitting...";

        try {
            const res = await fetch("/api/admin-application", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({ district_id, category_id, reason, experience })
            });
            const data = await res.json();
            if (!res.ok) {
                errorBox.textContent = data.error || "Submit fail";
                errorBox.style.display = "block";
                return;
            }
            showToast("✅ Application submitted", "success");
            document.getElementById("applyForm").reset();
            await loadApplications();
        } catch (err) {
            errorBox.textContent = "Network error: " + err.message;
            errorBox.style.display = "block";
        } finally {
            btn.disabled = false;
            btn.textContent = "📤 Submit Application";
        }
    });
}

async function loadApplications() {
    const box = document.getElementById("applicationsList");
    try {
        const apps = await fetchJSON("/api/admin-application");
        if (!apps.length) {
            box.innerHTML = `<p style="color:#64748b;">Koi application nahi.</p>`;
            return;
        }
        box.innerHTML = apps.map(a => `
            <div class="app-status-card">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
                    <strong>📍 ${escHtml(a.district_name)} ${a.category_name ? "• " + escHtml(a.category_name) : "• All Categories"}</strong>
                    <span class="status-badge ${a.status}">${a.status.toUpperCase()}</span>
                </div>
                <div class="app-meta">📝 ${escHtml(a.reason)}</div>
                ${a.review_reason ? `<div class="reject-reason">Review: ${escHtml(a.review_reason)}</div>` : ""}
                <div class="app-meta">🕒 ${timeAgo(a.created_at)}</div>
            </div>
        `).join("");
    } catch (err) {
        box.innerHTML = `<p style="color:#64748b;">Error: ${err.message}</p>`;
    }
}

// ==================== PROFILE ====================
async function initUserProfile() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "user") {
        window.location.href = "/forbidden";
        return;
    }
    const box = document.getElementById("profileInfo");
    box.innerHTML = `
        <div style="display:flex;flex-direction:column;gap:10px;">
            <div><strong>Full Name:</strong> ${escHtml(CURRENT_USER.full_name)}</div>
            <div><strong>Username:</strong> ${escHtml(CURRENT_USER.username)}</div>
            <div><strong>Role:</strong> <span class="status-badge approved">USER / REPORTER</span></div>
            <div style="color:#64748b;font-size:13px;">Profile edit feature Phase 3 mein basic hai — extended settings baad mein add honge.</div>
        </div>
    `;
}

// ==================== BOOKMARKS ====================
async function initUserBookmarks() {
    await initCommon("");
    if (!CURRENT_USER || CURRENT_USER.role !== "user") {
        window.location.href = "/forbidden";
        return;
    }
    const box = document.getElementById("bookmarksList");
    try {
        const items = await fetchJSON("/api/bookmarks");
        if (!items.length) {
            box.innerHTML = `<div class="empty-state" style="grid-column:1/-1;"><div class="icon">🔖</div><p>Koi bookmark nahi.</p></div>`;
            return;
        }
        box.innerHTML = items.map(n => {
            const media = n.media || [];
            const firstImage = media.find(m => m.type === "image");
            const thumb = firstImage ? `<img src="/${firstImage.path}" alt="">` : `<span>📰</span>`;
            return `
                <div class="news-card" onclick="location.href='/news/${n.id}'">
                    <div class="news-thumb">${thumb}</div>
                    <div class="news-body">
                        <h3 class="news-title">${escHtml(n.title_en || "")}</h3>
                        <div class="news-meta">
                            <span class="category-tag" style="background:${n.category_color || "#64748b"};">${escHtml(n.category_name)}</span>
                            <span class="district-tag">📍 ${escHtml(n.district_name)}</span>
                        </div>
                    </div>
                </div>
            `;
        }).join("");
    } catch (err) {
        box.innerHTML = `<p class="loading">Error: ${err.message}</p>`;
    }
}