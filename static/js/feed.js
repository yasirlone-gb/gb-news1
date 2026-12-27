// =========================================================
// GB NEWS — FEED & NEWS DETAIL
// =========================================================

let currentPage = 1;

// ==================== PUBLIC HOME ====================
async function initPublicHome() {
    await initCommon("home");
    await loadFilters();
    await loadNews();

    document.getElementById("searchBtn").addEventListener("click", () => {
        currentPage = 1;
        loadNews();
    });
    document.getElementById("searchInput").addEventListener("keydown", e => {
        if (e.key === "Enter") { currentPage = 1; loadNews(); }
    });
    document.getElementById("categoryFilter").addEventListener("change", () => {
        currentPage = 1; loadNews();
    });
    document.getElementById("districtFilter").addEventListener("change", () => {
        currentPage = 1; loadNews();
    });
}

async function loadFilters() {
    const [cats, dists] = await Promise.all([
        fetch("/api/categories").then(r => r.json()),
        fetch("/api/districts").then(r => r.json())
    ]);
    const catSel = document.getElementById("categoryFilter");
    const distSel = document.getElementById("districtFilter");

    catSel.innerHTML = `<option value="">${t("all_categories")}</option>` +
        cats.map(c => `<option value="${c.slug}">${c.name}</option>`).join("");
    distSel.innerHTML = `<option value="">${t("all_districts")}</option>` +
        dists.map(d => `<option value="${d.slug}">${d.name}</option>`).join("");
}

async function loadNews() {
    const search = document.getElementById("searchInput").value.trim();
    const category = document.getElementById("categoryFilter").value;
    const district = document.getElementById("districtFilter").value;
    const params = new URLSearchParams();
    if (search) params.append("search", search);
    if (category) params.append("category", category);
    if (district) params.append("district", district);
    params.append("page", currentPage);
    params.append("lang", CURRENT_LANG);

      const grid = document.getElementById("newsGrid");
    grid.innerHTML = Array(6).fill(0).map(() => `
        <div class="news-card" style="pointer-events:none;opacity:0.7;">
            <div class="news-thumb" style="background:#e2e8f0;animation:gbShimmer 1.5s infinite;"></div>
            <div class="news-body">
                <div style="background:#e2e8f0;height:18px;border-radius:6px;margin-bottom:8px;animation:gbShimmer 1.5s infinite;"></div>
                <div style="background:#e2e8f0;height:14px;border-radius:6px;width:60%;animation:gbShimmer 1.5s infinite;"></div>
            </div>
        </div>
    `).join("");

    try {
        const data = await fetch(`/api/news?${params}`).then(r => r.json());
        if (!data.items.length) {
            grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">
                <div class="icon">📭</div>
                <p>${t("no_news")}</p>
            </div>`;
            document.getElementById("pagination").innerHTML = "";
            return;
        }

        grid.innerHTML = data.items.map(n => renderNewsCard(n)).join("");
        renderPagination(data);
    } catch (err) {
        grid.innerHTML = `<p class="loading">Error: ${err.message}</p>`;
    }
}

function renderNewsCard(n) {
    const media = n.media || [];
    const firstImage = media.find(m => m.type === "image");
    const firstVideo = media.find(m => m.type === "video");

    let thumbHtml;
    if (firstImage) {
        thumbHtml = `<img src="/${firstImage.path}" alt="${escHtml(n.title)}">`;
    } else if (firstVideo) {
        thumbHtml = `<div style="position:relative;width:100%;height:100%;background:#000;">
            <video src="/${firstVideo.path}" style="width:100%;height:100%;object-fit:cover;" muted></video>
            <div class="media-badge">▶ Video</div>
        </div>`;
    } else {
        thumbHtml = `<span>📰</span>`;
    }

    return `
        <div class="news-card" onclick="location.href='/news/${n.id}'">
            <div class="news-thumb">${thumbHtml}</div>
            <div class="news-body">
                <h3 class="news-title">${escHtml(n.title)}</h3>
                <div class="news-meta">
                    <span class="category-tag" style="background:${n.category_color || "#64748b"};">${escHtml(n.category_name)}</span>
                    <span class="district-tag">📍 ${escHtml(n.district_name)}</span>
                </div>
                <p class="news-excerpt">${escHtml((n.content || "").substring(0, 100))}...</p>
                <div class="news-footer">
                    <span>👤 ${escHtml(n.author_name)}</span>
                    <span>👁️ ${n.views || 0}</span>
                    <span>👍 ${n.like_count || 0}</span>
                    <span>💬 ${n.comment_count || 0}</span>
                </div>
            </div>
        </div>
    `;
}

function renderPagination(data) {
    const box = document.getElementById("pagination");
    if (data.total_pages <= 1) { box.innerHTML = ""; return; }

    let html = "";
    for (let i = 1; i <= data.total_pages; i++) {
        html += `<button class="btn-small ${i === data.page ? 'btn-primary' : 'btn-secondary'}"
            onclick="gotoPage(${i})" style="margin:0 3px;">${i}</button>`;
    }
    box.innerHTML = html;
}

function gotoPage(p) {
    currentPage = p;
    loadNews();
    window.scrollTo({ top: 0, behavior: "smooth" });
}
window.gotoPage = gotoPage;

// ==================== NEWS DETAIL ====================
async function initNewsDetail(newsId) {
    await initCommon("");
    await loadArticle(newsId);
    await loadComments(newsId);
    document.getElementById("logoutBtn")?.addEventListener("click", logout);
}

async function loadArticle(newsId) {
    const box = document.getElementById("articleContainer");
    box.innerHTML = `<p class="loading">${t("loading")}</p>`;

    try {
        const n = await fetch(`/api/news/${newsId}?lang=${CURRENT_LANG}`).then(r => {
            if (!r.ok) throw new Error(t("errors.not_found"));
            return r.json();
        });

        // Increment view
        fetch(`/api/news/${newsId}/view`, { method: "POST" }).catch(() => {});

        const media = n.media || [];
        let mediaHtml = "";
        if (media.length) {
            mediaHtml = `<div class="article-media">` + media.map(m => {
                if (m.type === "image") return `<img src="/${m.path}" alt="media">`;
                if (m.type === "video") return `<video controls src="/${m.path}"></video>`;
                return "";
            }).join("") + `</div>`;
        }

        const reactions = n.reactions_breakdown || {};

        box.innerHTML = `
            <div class="article-card">
                <h1 class="article-title">${escHtml(n.title)}</h1>
                <div class="article-meta">
                    <span class="category-tag" style="background:${n.category_color || "#64748b"};">${escHtml(n.category_name)}</span>
                    <span class="district-tag">📍 ${escHtml(n.district_name)}</span>
                    <span>👤 ${escHtml(n.author_name)}</span>
                    <span>🕒 ${timeAgo(n.created_at)}</span>
                    <span>👁️ ${n.views || 0} ${t("views")}</span>
                </div>
                ${mediaHtml}
                <div class="article-content">${escHtml(n.content)}</div>

                <div class="share-row">
                    <button class="btn-secondary btn-small" onclick="shareWhatsApp(${newsId})">📱 WhatsApp</button>
                    <button class="btn-secondary btn-small" onclick="shareFacebook(${newsId})">📘 Facebook</button>
                    <button class="btn-secondary btn-small" onclick="copyLink(${newsId})">🔗 ${t("copy_link")}</button>
                    <button class="btn-secondary btn-small" id="bookmarkBtn">${n.bookmarked ? '🔖 ' + t("bookmarked") : '🔖 ' + t("bookmark")}</button>
                </div>

                <div class="reaction-bar" id="reactionBar"></div>
            </div>

            <div class="comment-section" id="commentSection">
                <h3 style="margin-bottom:14px;">💬 ${t("comments")} (<span id="commentCount">${n.comment_count || 0}</span>)</h3>
                ${CURRENT_USER ? `
                    <div class="comment-form">
                        <textarea id="commentInput" placeholder="${t("add_comment")}"></textarea>
                        <button class="btn-primary" id="postCommentBtn">${t("post_comment")}</button>
                    </div>
                ` : `<p style="color:#64748b;margin-bottom:16px;">${t("login_required")} — <a href="/login">${t("login_btn")}</a></p>`}
                <div id="commentsList"></div>
            </div>
        `;

        renderReactionBar(newsId, reactions, n.my_reaction);

        document.getElementById("bookmarkBtn").addEventListener("click", async () => {
            if (!CURRENT_USER) return showToast(t("login_required"), "warning");
            const r = await fetch(`/api/news/${newsId}/bookmark`, { method: "POST" });
            const d = await r.json();
            document.getElementById("bookmarkBtn").textContent = d.bookmarked ? '🔖 ' + t("bookmarked") : '🔖 ' + t("bookmark");
        });

        const postBtn = document.getElementById("postCommentBtn");
        if (postBtn) {
            postBtn.addEventListener("click", () => postComment(newsId, null));
        }

    } catch (err) {
        box.innerHTML = `<div class="article-card"><p class="loading">${err.message}</p></div>`;
    }
}

function renderReactionBar(newsId, breakdown, myReaction) {
    const bar = document.getElementById("reactionBar");
    if (!bar) return;
    bar.innerHTML = Object.entries(REACTION_EMOJI).map(([key, emoji]) => {
        const count = breakdown[key] || 0;
        const active = myReaction === key ? "active" : "";
        return `<button class="reaction-btn ${active}" onclick="reactTo(${newsId}, '${key}')">
            ${emoji} ${count > 0 ? count : ""}
        </button>`;
    }).join("");
}

async function reactTo(newsId, reaction) {
    if (!CURRENT_USER) return showToast(t("login_required"), "warning");
    try {
        const res = await fetch(`/api/news/${newsId}/reaction`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({ reaction })
        });
        const d = await res.json();
        if (!res.ok) return showToast(d.error || "Error", "error");
        // Reload article reactions
        const n = await fetch(`/api/news/${newsId}?lang=${CURRENT_LANG}`).then(r => r.json());
        renderReactionBar(newsId, n.reactions_breakdown || {}, n.my_reaction);
    } catch (err) {
        showToast(err.message, "error");
    }
}
window.reactTo = reactTo;

// ---------- COMMENTS ----------
async function loadComments(newsId) {
    try {
        const comments = await fetch(`/api/news/${newsId}/comments`).then(r => r.json());
        renderComments(comments, newsId);
    } catch (e) { console.error(e); }
}

function renderComments(comments, newsId) {
    const box = document.getElementById("commentsList");
    if (!box) return;
    if (!comments.length) {
        box.innerHTML = `<p style="color:#64748b;">No comments yet.</p>`;
        return;
    }
    box.innerHTML = comments.map(c => renderComment(c, newsId)).join("");
}

function renderComment(c, newsId) {
    const initials = (c.author_name || "?").split(" ").map(x => x[0]).join("").substring(0, 2).toUpperCase();
    const own = CURRENT_USER && CURRENT_USER.id === c.user_id;

    const repliesHtml = (c.replies && c.replies.length)
        ? `<div class="comment-replies">${c.replies.map(r => renderComment(r, newsId)).join("")}</div>`
        : "";

    return `
        <div class="comment-item">
            <div class="comment-header">
                <div class="comment-avatar">${initials}</div>
                <div>
                    <div class="comment-author">${escHtml(c.author_name)}</div>
                    <div class="comment-time">${timeAgo(c.created_at)}</div>
                </div>
            </div>
            <div class="comment-text">${escHtml(c.content)}</div>
            <div class="comment-actions">
                ${CURRENT_USER ? `<button onclick="replyToComment(${newsId}, ${c.id})">${t("reply")}</button>` : ""}
                ${own ? `<button onclick="deleteComment(${newsId}, ${c.id})">${t("delete")}</button>` : ""}
            </div>
            ${repliesHtml}
        </div>
    `;
}

async function postComment(newsId, parentId) {
    const input = document.getElementById("commentInput");
    const content = input ? input.value.trim() : "";
    if (!content) return showToast(t("add_comment"), "warning");

    try {
        const res = await fetch(`/api/news/${newsId}/comments`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({ content, parent_id: parentId })
        });
        const d = await res.json();
        if (!res.ok) return showToast(d.error || "Error", "error");
        if (input) input.value = "";
        await loadComments(newsId);
        // update count
        const cnt = document.getElementById("commentCount");
        if (cnt) cnt.textContent = parseInt(cnt.textContent) + 1;
    } catch (err) {
        showToast(err.message, "error");
    }
}

function replyToComment(newsId, parentId) {
    if (!CURRENT_USER) return showToast(t("login_required"), "warning");
    const content = prompt("Reply:");
    if (!content || !content.trim()) return;
    fetch(`/api/news/${newsId}/comments`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ content: content.trim(), parent_id: parentId })
    }).then(async r => {
        if (r.ok) await loadComments(newsId);
        else showToast("Reply failed", "error");
    });
}
window.replyToComment = replyToComment;

async function deleteComment(newsId, commentId) {
    if (!confirm("Delete this comment?")) return;
    const r = await fetch(`/api/comments/${commentId}`, { method: "DELETE" });
    if (r.ok) await loadComments(newsId);
    else showToast("Delete failed", "error");
}
window.deleteComment = deleteComment;

// ---------- SHARE ----------
function shareWhatsApp(newsId) {
    const url = window.location.origin + "/news/" + newsId;
    window.open(`https://wa.me/?text=${encodeURIComponent(url)}`, "_blank");
}
function shareFacebook(newsId) {
    const url = window.location.origin + "/news/" + newsId;
    window.open(`https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}`, "_blank");
}
function copyLink(newsId) {
    const url = window.location.origin + "/news/" + newsId;
    navigator.clipboard.writeText(url).then(() => showToast(t("link_copied"), "success"));
}
window.shareWhatsApp = shareWhatsApp;
window.shareFacebook = shareFacebook;
window.copyLink = copyLink;