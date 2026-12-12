(function () {
  const grid = document.getElementById("calendarGrid");
  const monthLabel = document.getElementById("calendarMonthLabel");
  const platformFilter = document.getElementById("calendarPlatformFilter");
  const prevBtn = document.getElementById("prevMonthBtn");
  const nextBtn = document.getElementById("nextMonthBtn");
  const todayBtn = document.getElementById("todayMonthBtn");
  const modal = document.getElementById("calendarPostModal");
  const calForm = document.getElementById("calEditForm");

  const now = new Date();
  let viewYear = now.getFullYear();
  let viewMonth = now.getMonth() + 1; // 1..12
  let monthPosts = [];

  function closeModal() {
    if (modal) modal.classList.remove("open");
  }

  document.getElementById("closeCalModalBtn")?.addEventListener("click", closeModal);
  document.getElementById("cancelCalModalBtn")?.addEventListener("click", closeModal);
  modal?.addEventListener("click", (e) => {
    if (e.target === modal) closeModal();
  });

  function pad(num) {
    return String(num).padStart(2, "0");
  }

  function formatIsoDate(y, m, d) {
    return `${y}-${pad(m)}-${pad(d)}`;
  }

  async function loadMonth() {
    const firstDay = new Date(viewYear, viewMonth - 1, 1);
    const lastDay = new Date(viewYear, viewMonth, 0);
    monthLabel.textContent = firstDay.toLocaleDateString(undefined, {
      month: "long",
      year: "numeric",
    });

    const params = new URLSearchParams({
      year: String(viewYear),
      month: String(viewMonth),
    });
    if (platformFilter && platformFilter.value !== "all") {
      params.set("platform", platformFilter.value);
    }

    try {
      const data = await apiRequest(`/api/calendar?${params.toString()}`);
      monthPosts = data.posts || [];
      renderCalendar(firstDay, lastDay, monthPosts);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderCalendar(firstDay, lastDay, posts) {
    // Remove previous day cells while keeping 7 weekday headers
    while (grid.children.length > 7) {
      grid.removeChild(grid.lastChild);
    }

    const startOffset = firstDay.getDay(); // 0=Sun
    const daysInMonth = lastDay.getDate();
    const totalCells = Math.ceil((startOffset + daysInMonth) / 7) * 7;

    const todayStr = formatIsoDate(now.getFullYear(), now.getMonth() + 1, now.getDate());
    const postsByDate = {};
    posts.forEach((p) => {
      if (!p.scheduled_date) return;
      if (!postsByDate[p.scheduled_date]) postsByDate[p.scheduled_date] = [];
      postsByDate[p.scheduled_date].push(p);
    });

    const prevMonthLastDate = new Date(viewYear, viewMonth - 1, 0).getDate();

    for (let cellIdx = 0; cellIdx < totalCells; cellIdx++) {
      const cell = document.createElement("div");
      cell.className = "calendar-day";

      let cellDateStr = "";
      let dayNum = 0;

      if (cellIdx < startOffset) {
        cell.classList.add("outside");
        dayNum = prevMonthLastDate - startOffset + cellIdx + 1;
        const prevMonth = viewMonth === 1 ? 12 : viewMonth - 1;
        const prevYear = viewMonth === 1 ? viewYear - 1 : viewYear;
        cellDateStr = formatIsoDate(prevYear, prevMonth, dayNum);
      } else if (cellIdx >= startOffset + daysInMonth) {
        cell.classList.add("outside");
        dayNum = cellIdx - (startOffset + daysInMonth) + 1;
        const nextMonth = viewMonth === 12 ? 1 : viewMonth + 1;
        const nextYear = viewMonth === 12 ? viewYear + 1 : viewYear;
        cellDateStr = formatIsoDate(nextYear, nextMonth, dayNum);
      } else {
        dayNum = cellIdx - startOffset + 1;
        cellDateStr = formatIsoDate(viewYear, viewMonth, dayNum);
        if (cellDateStr === todayStr) cell.classList.add("today");
      }

      cell.dataset.date = cellDateStr;
      cell.innerHTML = `
        <div class="calendar-day-header">
          <span class="day-number">${dayNum}</span>
          <a href="/create?date=${cellDateStr}" title="Create post on ${cellDateStr}" style="font-size:12px; color:var(--text-muted);">+</a>
        </div>
        <div class="calendar-events"></div>
      `;

      const eventsWrap = cell.querySelector(".calendar-events");
      const dayPosts = postsByDate[cellDateStr] || [];
      dayPosts.forEach((post) => {
        const ev = document.createElement("div");
        ev.className = `calendar-event ${platformClass(post.platform)}`;
        ev.draggable = true;
        ev.dataset.id = String(post.id);
        ev.innerHTML = `
          <div class="calendar-event-title">${escapeHtml(post.title)}</div>
          <div class="calendar-event-meta">
            <span>${escapeHtml(post.platform)} · ${escapeHtml(post.status)}</span>
            <span>${post.scheduled_time || ""}</span>
          </div>
        `;
        ev.addEventListener("click", () => openPostModal(post));
        ev.addEventListener("dragstart", (e) => {
          e.dataTransfer.setData("text/plain", String(post.id));
        });
        eventsWrap.appendChild(ev);
      });

      // Drag-and-drop date rescheduling
      cell.addEventListener("dragover", (e) => {
        e.preventDefault();
        cell.classList.add("drag-over");
      });
      cell.addEventListener("dragleave", () => cell.classList.remove("drag-over"));
      cell.addEventListener("drop", async (e) => {
        e.preventDefault();
        cell.classList.remove("drag-over");
        const postId = e.dataTransfer.getData("text/plain");
        if (!postId || !cell.dataset.date) return;
        try {
          await apiRequest(`/api/posts/${postId}/schedule`, {
            method: "POST",
            body: JSON.stringify({ scheduled_date: cell.dataset.date, status: "Scheduled" }),
          });
          showToast(`Rescheduled post #${postId} to ${cell.dataset.date}`, "success");
          await loadMonth();
        } catch (err) {
          showToast(err.message, "error");
        }
      });

      grid.appendChild(cell);
    }
  }

  function openPostModal(post) {
    document.getElementById("calFormError").textContent = "";
    document.getElementById("calModalHeader").textContent = `Post #${post.id} · ${post.platform}`;
    document.getElementById("calPostId").value = post.id;
    document.getElementById("calPostTitle").value = post.title;
    document.getElementById("calPostPlatform").value = post.platform;
    document.getElementById("calPostStatus").value = post.status;
    document.getElementById("calPostDate").value = post.scheduled_date || "";
    document.getElementById("calPostTime").value = post.scheduled_time || "";
    document.getElementById("calPostCaption").value = post.caption;
    document.getElementById("calPostHashtags").value = post.hashtags || "";
    document.getElementById("calOpenFullEditor").href = `/posts/${post.id}/edit`;
    modal.classList.add("open");
  }

  calForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("calFormError");
    errEl.textContent = "";

    const postId = document.getElementById("calPostId").value;
    const payload = {
      title: document.getElementById("calPostTitle").value.trim(),
      platform: document.getElementById("calPostPlatform").value,
      status: document.getElementById("calPostStatus").value,
      scheduled_date: document.getElementById("calPostDate").value,
      scheduled_time: document.getElementById("calPostTime").value || null,
      caption: document.getElementById("calPostCaption").value.trim(),
      hashtags: document.getElementById("calPostHashtags").value.trim(),
    };

    try {
      await apiRequest(`/api/posts/${postId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      closeModal();
      showToast("Post schedule and details saved.", "success");
      await loadMonth();
    } catch (err) {
      errEl.textContent = err.message;
    }
  });

  prevBtn?.addEventListener("click", () => {
    viewMonth -= 1;
    if (viewMonth < 1) {
      viewMonth = 12;
      viewYear -= 1;
    }
    loadMonth();
  });

  nextBtn?.addEventListener("click", () => {
    viewMonth += 1;
    if (viewMonth > 12) {
      viewMonth = 1;
      viewYear += 1;
    }
    loadMonth();
  });

  todayBtn?.addEventListener("click", () => {
    viewYear = now.getFullYear();
    viewMonth = now.getMonth() + 1;
    loadMonth();
  });

  platformFilter?.addEventListener("change", loadMonth);

  loadMonth();
})();
