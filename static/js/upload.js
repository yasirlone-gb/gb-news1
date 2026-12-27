// =========================================================
// GB NEWS — UPLOAD NEWS LOGIC (all roles)
// =========================================================

let selectedFiles = [];

async function initUserUpload() {
    await initCommon("");

    if (!CURRENT_USER) {
        window.location.href = "/login";
        return;
    }

    // Role check — user, admin, super_admin sab upload kar sakte hain
    if (!["user", "admin", "super_admin"].includes(CURRENT_USER.role)) {
        window.location.href = "/forbidden";
        return;
    }

    // Role-based nav
    const role = CURRENT_USER.role;
    const nav = document.getElementById("portalNav");
    if (nav) {
        if (role === "user") {
            nav.innerHTML = `
                <a href="/user/dashboard">🏠 Dashboard</a>
                <a href="/user/upload" class="active">➕ Upload News</a>
                <a href="/user/my-news">📋 My News</a>
                <a href="/user/bookmarks">🔖 Bookmarks</a>
                <a href="/user/apply-admin">🛡️ Apply Admin</a>
                <a href="/user/profile">👤 Profile</a>
            `;
        } else if (role === "admin") {
            nav.innerHTML = `
                <a href="/admin/dashboard">🏠 Dashboard</a>
                <a href="/admin/pending">⏳ Pending</a>
                <a href="/admin/approved">✅ Approved</a>
                <a href="/user/upload" class="active">➕ Upload News</a>
                <a href="/profile">👤 Profile</a>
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
                <a href="/user/upload" class="active">➕ Upload News</a>
                <a href="/profile">⚙️ Profile</a>
            `;
        }
    }

    // Load category + district dropdowns
    await loadCategoryDistrictSelects("categorySelect", "districtSelect");

    // Media upload setup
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
                showToast(`File too big (100MB max): ${f.name}`, "warning");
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

    // Submit form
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
            const result = await new Promise((resolve, reject) => {
                const xhr = new XMLHttpRequest();
                xhr.open("POST", "/api/news");

                // Live progress percentage
                xhr.upload.addEventListener("progress", (e) => {
                    if (e.lengthComputable) {
                        const pct = Math.round((e.loaded / e.total) * 100);
                        submitBtn.textContent = `⏳ Uploading... ${pct}%`;
                    }
                });

                xhr.onload = () => {
                    if (xhr.status >= 200 && xhr.status < 300) {
                        resolve({ ok: true, data: JSON.parse(xhr.responseText) });
                    } else {
                        try {
                            resolve({ ok: false, data: JSON.parse(xhr.responseText) });
                        } catch {
                            resolve({ ok: false, data: { error: "Upload fail" } });
                        }
                    }
                };

                xhr.onerror = () => reject(new Error("Network error"));
                xhr.send(fd);
            });

            if (!result.ok) {
                errorBox.textContent = result.data.error || "Upload fail";
                errorBox.style.display = "block";
                return;
            }

            const data = result.data;

            // Message based on role
            if (CURRENT_USER.role === "user") {
                showToast("✅ News submitted! Admin approval ka intezar karein.", "success");
                setTimeout(() => { window.location.href = "/user/my-news"; }, 1000);
            } else {
                showToast("✅ News published directly!", "success");
                setTimeout(() => { window.location.href = "/"; }, 1000);
            }
        } catch (err) {
            errorBox.textContent = "Network error: " + err.message;
            errorBox.style.display = "block";
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = "🚀 Submit";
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