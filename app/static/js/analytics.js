(function () {
  const data = window.ANALYTICS_DATA;
  if (!data || typeof Chart === "undefined") return;

  const platformCtx = document.getElementById("analyticsPlatformChart");
  if (platformCtx) {
    new Chart(platformCtx, {
      type: "bar",
      data: {
        labels: Object.keys(data.by_platform),
        datasets: [
          {
            label: "Total Posts",
            data: Object.values(data.by_platform),
            backgroundColor: ["#e11d48", "#2563eb", "#0284c7", "#0f172a"],
            borderRadius: 8,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#f1f5f9" } },
          x: { grid: { display: false } },
        },
      },
    });
  }

  const statusCtx = document.getElementById("analyticsStatusChart");
  if (statusCtx) {
    new Chart(statusCtx, {
      type: "doughnut",
      data: {
        labels: Object.keys(data.by_status),
        datasets: [
          {
            data: Object.values(data.by_status),
            backgroundColor: ["#f59e0b", "#3b82f6", "#10b981"],
            borderWidth: 2,
            borderColor: "#ffffff",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "65%",
        plugins: {
          legend: { position: "bottom", labels: { usePointStyle: true, boxWidth: 8 } },
        },
      },
    });
  }

  const trendCtx = document.getElementById("analyticsMonthlyTrendChart");
  if (trendCtx) {
    const trends = data.monthly_trends || [];
    new Chart(trendCtx, {
      type: "line",
      data: {
        labels: trends.map((t) => t.month),
        datasets: [
          {
            label: "Posts Created",
            data: trends.map((t) => t.created),
            borderColor: "#6366f1",
            backgroundColor: "rgba(99, 102, 241, 0.14)",
            fill: true,
            tension: 0.3,
            pointRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
        scales: {
          y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#f1f5f9" } },
          x: { grid: { display: false } },
        },
      },
    });
  }

  const spCtx = document.getElementById("analyticsScheduledPublishedChart");
  if (spCtx) {
    const matrix = data.platform_status_matrix || {};
    const platforms = Object.keys(matrix);
    new Chart(spCtx, {
      type: "bar",
      data: {
        labels: platforms,
        datasets: [
          {
            label: "Scheduled",
            data: platforms.map((p) => matrix[p]?.Scheduled || 0),
            backgroundColor: "#3b82f6",
            borderRadius: 6,
          },
          {
            label: "Published",
            data: platforms.map((p) => matrix[p]?.Published || 0),
            backgroundColor: "#10b981",
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom", labels: { usePointStyle: true, boxWidth: 8 } },
        },
        scales: {
          y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#f1f5f9" } },
          x: { grid: { display: false } },
        },
      },
    });
  }
})();
