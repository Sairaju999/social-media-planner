(function () {
  const tableBody = document.getElementById("postsTableBody");
  const filterSearch = document.getElementById("filterSearch");
  const filterPlatform = document.getElementById("filterPlatform");
  const filterStatus = document.getElementById("filterStatus");
  const filterSort = document.getElementById("filterSort");
  const refreshBtn = document.getElementById("refreshPostsBtn");

  let allPosts = [];
  let deleteTargetId = null;
  let searchTimer = null;

  function openModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add("open");
  }

  function closeModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove("open");
  }

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.getAttribute("data-close-modal")));
  });

  document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) backdrop.classList.remove("open");
    });
  });

  async function fetchPosts() {
    const params = new URLSearchParams();
    if (filterPlatform && filterPlatform.value !== "all") params.set("platform", filterPlatform.value);
    if (filterStatus && filterStatus.value !== "all") params.set("status", filterStatus.value);
    if (filterSearch && filterSearch.value.trim()) params.set("search", filterSearch.value.trim());

    const [sortBy, sortOrder] = (filterSort?.value || "created_at:desc").split(":");
    params.set("sort_by", sortBy);
    params.set("sort_order", sortOrder);

    try {
      const data = await apiRequest(`/api/posts?${params.toString()}`);
      allPosts = data.posts || [];
      renderPosts(allPosts);
    } catch (err) {
      tableBody.innerHTML = `<tr><td colspan="8" class="empty-state" style="color:var(--danger);">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  function renderPosts(posts) {
    if (!posts.length) {
      tableBody.innerHTML = `
        <tr>
          <td colspan="8">
            <div class="empty-state">
              <h4>No matching posts found</h4>
              <p>Try adjusting your filters or create a new post.</p>
            </div>
          </td>
        </tr>`;
      return;
    }

    tableBody.innerHTML = posts
      .map((post) => {
        const pClass = platformClass(post.platform);
        const sClass = statusClass(post.status);
        const scheduleLabel = post.scheduled_date
          ? `${post.scheduled_date}${post.scheduled_time ? " · " + post.scheduled_time : ""}`
          : '<span style="color:var(--text-muted);">Unscheduled</span>';

        return `
        <tr>
          <td style="font-weight:600; color:var(--text-muted);">#${post.id}</td>
          <td>
            <div style="font-weight:600; margin-bottom:4px;">${escapeHtml(post.title)}</div>
            <div class="caption-snippet">${escapeHtml(post.caption)}</div>
            ${post.hashtags ? `<div class="hashtags-line">${escapeHtml(post.hashtags)}</div>` : ""}
          </td>
          <td><span class="platform-badge platform-${pClass}">${escapeHtml(post.platform)}</span></td>
          <td>${escapeHtml(post.content_type)}</td>
          <td style="white-space:nowrap;">${scheduleLabel}</td>
          <td><span class="badge badge-${sClass}">${escapeHtml(post.status)}</span></td>
          <td style="white-space:nowrap; color:var(--text-muted); font-size:12.5px;">${formatRelativeDate(post.created_at)}</td>
          <td>
            <div style="display:flex; gap:6px; flex-wrap:nowrap;">
              <button type="button" class="btn btn-secondary btn-sm" data-action="preview" data-id="${post.id}">Preview</button>
              <button type="button" class="btn btn-secondary btn-sm" data-action="edit" data-id="${post.id}">Edit</button>
              <button type="button" class="btn btn-ghost btn-sm" style="color:var(--danger);" data-action="delete" data-id="${post.id}">Delete</button>
            </div>
          </td>
        </tr>`;
      })
      .join("");
  }

  tableBody.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-action]");
    if (!btn) return;
    const id = Number(btn.getAttribute("data-id"));
    const action = btn.getAttribute("data-action");
    const post = allPosts.find((p) => p.id === id);
    if (!post) return;

    if (action === "preview") openPreviewModal(post);
    if (action === "edit") openEditModal(post);
    if (action === "delete") openDeleteModal(post);
  });

  function openPreviewModal(post) {
    document.getElementById("previewModalTitle").textContent = `Post #${post.id} Preview`;
    document.getElementById("previewFullEditLink").href = `/posts/${post.id}/edit`;
    const pClass = platformClass(post.platform);
    const sClass = statusClass(post.status);

    document.getElementById("previewModalBody").innerHTML = `
      <div class="preview-card-frame">
        <div class="preview-card-top">
          <div class="preview-author">
            <div class="preview-avatar">${escapeHtml((window.WORKSPACE_NAME || post.platform).slice(0, 2).toUpperCase())}</div>
            <div>
              <div style="font-weight:600; font-size:13px;">${escapeHtml(window.WORKSPACE_NAME || "Workspace")}</div>
              <div style="font-size:11.5px; color:var(--text-muted);">${escapeHtml(post.platform)} · ${escapeHtml(post.content_type)}</div>
            </div>
          </div>
          <span class="badge badge-${sClass}">${escapeHtml(post.status)}</span>
        </div>
        <div class="preview-media-placeholder">
          <span class="platform-badge platform-${pClass}">${escapeHtml(post.content_type)} Asset</span>
        </div>
        <div class="preview-body">
          <div class="preview-title">${escapeHtml(post.title)}</div>
          <div class="preview-caption">${escapeHtml(post.caption)}</div>
          ${post.hashtags ? `<div class="preview-hashtags">${escapeHtml(post.hashtags)}</div>` : ""}
        </div>
        <div class="preview-footer">
          <span>Scheduled: ${post.scheduled_date ? escapeHtml(post.scheduled_date + (post.scheduled_time ? " at " + post.scheduled_time : "")) : "Not scheduled"}</span>
          <span>Updated: ${formatRelativeDate(post.updated_at)}</span>
        </div>
      </div>`;
    openModal("previewModal");
  }

  function openEditModal(post) {
    document.getElementById("editFormError").textContent = "";
    document.getElementById("editPostId").value = post.id;
    document.getElementById("editPostIdBadge").textContent = `#${post.id}`;
    document.getElementById("editTitle").value = post.title;
    document.getElementById("editPlatform").value = post.platform;
    document.getElementById("editContentType").value = post.content_type;
    document.getElementById("editCaption").value = post.caption;
    document.getElementById("editHashtags").value = post.hashtags || "";
    document.getElementById("editStatus").value = post.status;
    document.getElementById("editScheduledDate").value = post.scheduled_date || "";
    document.getElementById("editScheduledTime").value = post.scheduled_time || "";
    openModal("editModal");
  }

  function openDeleteModal(post) {
    deleteTargetId = post.id;
    document.getElementById("deletePostTitle").textContent = `#${post.id} "${post.title}"`;
    openModal("deleteModal");
  }

  const quickEditForm = document.getElementById("quickEditForm");
  if (quickEditForm) {
    quickEditForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = document.getElementById("editFormError");
      errEl.textContent = "";

      const id = document.getElementById("editPostId").value;
      const status = document.getElementById("editStatus").value;
      const scheduledDate = document.getElementById("editScheduledDate").value;
      const scheduledTime = document.getElementById("editScheduledTime").value;

      if (status === "Scheduled" && !scheduledDate) {
        errEl.textContent = "Scheduled Date is required when status is set to Scheduled.";
        return;
      }

      const payload = {
        title: document.getElementById("editTitle").value.trim(),
        platform: document.getElementById("editPlatform").value,
        content_type: document.getElementById("editContentType").value,
        caption: document.getElementById("editCaption").value.trim(),
        hashtags: document.getElementById("editHashtags").value.trim(),
        status,
        scheduled_date: scheduledDate || null,
        scheduled_time: scheduledTime || null,
        clear_schedule: !scheduledDate && !scheduledTime,
      };

      try {
        await apiRequest(`/api/posts/${id}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        closeModal("editModal");
        showToast("Post updated successfully.", "success");
        await fetchPosts();
      } catch (err) {
        errEl.textContent = err.message;
      }
    });
  }

  const confirmDeleteBtn = document.getElementById("confirmDeleteBtn");
  if (confirmDeleteBtn) {
    confirmDeleteBtn.addEventListener("click", async () => {
      if (!deleteTargetId) return;
      try {
        await apiRequest(`/api/posts/${deleteTargetId}`, { method: "DELETE" });
        closeModal("deleteModal");
        showToast("Post deleted.", "success");
        deleteTargetId = null;
        await fetchPosts();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  [filterPlatform, filterStatus, filterSort].forEach((el) => {
    if (el) el.addEventListener("change", fetchPosts);
  });

  if (filterSearch) {
    filterSearch.addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(fetchPosts, 220);
    });
  }

  if (refreshBtn) {
    refreshBtn.addEventListener("click", fetchPosts);
  }

  fetchPosts();
})();
