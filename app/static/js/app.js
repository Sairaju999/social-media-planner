(function () {
  const sidebar = document.getElementById("sidebar");
  const overlay = document.getElementById("sidebarOverlay");
  const menuBtn = document.getElementById("mobileMenuBtn");
  const notifBtn = document.getElementById("notifBtn");
  const notifDropdown = document.getElementById("notifDropdown");
  const notifList = document.getElementById("notifList");

  function closeSidebar() {
    if (sidebar) sidebar.classList.remove("open");
    if (overlay) overlay.classList.remove("open");
  }

  if (menuBtn) {
    menuBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
      overlay.classList.toggle("open");
    });
  }

  if (overlay) {
    overlay.addEventListener("click", closeSidebar);
  }

  if (notifBtn && notifDropdown) {
    notifBtn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const willOpen = !notifDropdown.classList.contains("open");
      notifDropdown.classList.toggle("open");
      if (willOpen) {
        await loadActivity();
      }
    });

    document.addEventListener("click", (e) => {
      if (!notifDropdown.contains(e.target) && !notifBtn.contains(e.target)) {
        notifDropdown.classList.remove("open");
      }
    });
  }

  async function loadActivity() {
    if (!notifList) return;
    try {
      const res = await fetch("/api/activity?limit=10");
      const data = await res.json();
      if (!data.success || !data.activities.length) {
        notifList.innerHTML = '<div class="notif-item" style="color: var(--text-muted);">No recent activity yet.</div>';
        return;
      }
      notifList.innerHTML = data.activities
        .map(
          (item) => `
          <div class="notif-item">
            <div>${escapeHtml(item.summary)}</div>
            <div class="notif-meta">
              <span>${escapeHtml(item.source)} · ${escapeHtml(item.action)}</span>
              <span>${formatRelativeDate(item.created_at)}</span>
            </div>
          </div>`
        )
        .join("");
    } catch {
      notifList.innerHTML = '<div class="notif-item" style="color: var(--danger);">Failed to load activity.</div>';
    }
  }

  window.escapeHtml = function (str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  };

  window.platformClass = function (platform) {
    const p = String(platform || "").toLowerCase();
    if (p.includes("instagram")) return "instagram";
    if (p.includes("facebook")) return "facebook";
    if (p.includes("linkedin")) return "linkedin";
    return "x";
  };

  window.statusClass = function (status) {
    return String(status || "draft").toLowerCase();
  };

  window.formatRelativeDate = function (isoStr) {
    if (!isoStr) return "";
    const d = new Date(isoStr.endsWith("Z") ? isoStr : isoStr + "Z");
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  };

  window.showToast = function (message, type = "info") {
    const container = document.getElementById("toastContainer");
    if (!container) return;
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 3600);
  };

  window.apiRequest = async function (url, options = {}) {
    const opts = {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    };
    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.success === false) {
      throw new Error(data.error || `Request failed (${res.status})`);
    }
    return data;
  };
})();
