(function () {
  const postIdEl = document.getElementById("editorPostId");
  const titleEl = document.getElementById("postTitle");
  const platformEl = document.getElementById("postPlatform");
  const contentTypeEl = document.getElementById("postContentType");
  const captionEl = document.getElementById("postCaption");
  const hashtagsEl = document.getElementById("postHashtags");
  const dateEl = document.getElementById("postScheduleDate");
  const timeEl = document.getElementById("postScheduleTime");
  const errEl = document.getElementById("editorError");

  const saveDraftBtn = document.getElementById("saveDraftBtn");
  const schedulePostBtn = document.getElementById("schedulePostBtn");
  const markPublishedBtn = document.getElementById("markPublishedBtn");

  const PLATFORM_LIMITS = {
    "X (Twitter)": 280,
    Instagram: 2200,
    LinkedIn: 3000,
    Facebook: 5000,
  };

  function updatePreview() {
    const title = titleEl.value.trim();
    const platform = platformEl.value;
    const contentType = contentTypeEl.value;
    const caption = captionEl.value;
    const hashtags = hashtagsEl.value.trim();
    const sDate = dateEl.value;
    const sTime = timeEl.value;

    const pClass = platformClass(platform);
    const badge = document.getElementById("previewPlatformBadge");
    badge.className = `platform-badge platform-${pClass}`;
    badge.textContent = platform;

    document.getElementById("previewSubMeta").textContent = `${platform} · ${contentType}`;
    document.getElementById("previewMediaLabel").textContent = `${contentType} Post`;
    document.getElementById("previewMediaBox").style.display = contentType === "Text" ? "none" : "block";

    document.getElementById("previewTitleText").textContent = title || "Your post title will appear here";
    document.getElementById("previewCaptionText").textContent =
      caption.trim() || "Start typing a caption on the left or ask Claude via MCP to generate content...";
    document.getElementById("previewHashtagsText").textContent = hashtags;

    document.getElementById("previewScheduleText").textContent = sDate
      ? `Scheduled: ${sDate}${sTime ? " at " + sTime : ""}`
      : "Unscheduled";

    const limit = PLATFORM_LIMITS[platform] || 2200;
    const len = caption.length;
    document.getElementById("captionCounter").textContent = `${len} / ${limit} chars (${platform})`;
    const limitEl = document.getElementById("previewCharLimit");
    if (len > limit) {
      limitEl.textContent = `Exceeds ${platform} ${limit}-char guide`;
      limitEl.style.color = "var(--warning)";
    } else {
      limitEl.textContent = `${limit - len} chars remaining`;
      limitEl.style.color = "var(--text-muted)";
    }
  }

  async function submitPost(targetStatus) {
    errEl.textContent = "";
    const title = titleEl.value.trim();
    const caption = captionEl.value.trim();
    const scheduledDate = dateEl.value;
    const scheduledTime = timeEl.value;

    if (!title) {
      errEl.textContent = "Please enter a Post Title.";
      titleEl.focus();
      return;
    }
    if (!caption) {
      errEl.textContent = "Please enter a Caption.";
      captionEl.focus();
      return;
    }
    if (targetStatus === "Scheduled" && !scheduledDate) {
      errEl.textContent = "Please select a Schedule Date before scheduling the post.";
      dateEl.focus();
      return;
    }
    if (scheduledTime && !scheduledDate) {
      errEl.textContent = "Please select a Schedule Date along with the Schedule Time.";
      dateEl.focus();
      return;
    }

    const payload = {
      title,
      platform: platformEl.value,
      content_type: contentTypeEl.value,
      caption,
      hashtags: hashtagsEl.value.trim(),
      scheduled_date: scheduledDate || null,
      scheduled_time: scheduledTime || null,
      status: targetStatus,
    };

    const existingId = postIdEl.value.trim();
    try {
      if (existingId) {
        if (!scheduledDate && !scheduledTime) {
          payload.clear_schedule = true;
        }
        await apiRequest(`/api/posts/${existingId}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        showToast(`Post #${existingId} updated as ${targetStatus}.`, "success");
      } else {
        const res = await apiRequest("/api/posts", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        showToast(`Created post #${res.post.id} (${targetStatus}).`, "success");
        setTimeout(() => {
          window.location.href = targetStatus === "Scheduled" ? "/calendar" : "/posts";
        }, 550);
      }
    } catch (err) {
      errEl.textContent = err.message;
    }
  }

  [titleEl, platformEl, contentTypeEl, captionEl, hashtagsEl, dateEl, timeEl].forEach((el) => {
    if (el) el.addEventListener("input", updatePreview);
    if (el) el.addEventListener("change", updatePreview);
  });

  saveDraftBtn?.addEventListener("click", () => submitPost("Draft"));
  schedulePostBtn?.addEventListener("click", () => submitPost("Scheduled"));
  markPublishedBtn?.addEventListener("click", () => submitPost("Published"));

  updatePreview();
})();
