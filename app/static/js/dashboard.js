(function () {
  const analytics = window.DASHBOARD_ANALYTICS;
  if (!analytics || typeof Chart === "undefined") return;

  const perfCanvas = document.getElementById("dashboardPerformanceChart");
  if (perfCanvas) {
    const trends = analytics.monthly_trends || [];
    new Chart(perfCanvas, {
      type: "bar",
      data: {
        labels: trends.map((t) => t.month),
        datasets: [
          {
            label: "Created",
            data: trends.map((t) => t.created),
            backgroundColor: "rgba(99, 102, 241, 0.85)",
            borderRadius: 6,
          },
          {
            label: "Scheduled",
            data: trends.map((t) => t.scheduled),
            backgroundColor: "rgba(59, 130, 246, 0.85)",
            borderRadius: 6,
          },
          {
            label: "Published",
            data: trends.map((t) => t.published),
            backgroundColor: "rgba(16, 185, 129, 0.85)",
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

  const distCanvas = document.getElementById("dashboardDistributionChart");
  if (distCanvas) {
    const byPlatform = analytics.by_platform || {};
    const labels = Object.keys(byPlatform);
    const values = Object.values(byPlatform);

    new Chart(distCanvas, {
      type: "doughnut",
      data: {
        labels,
        datasets: [
          {
            data: values,
            backgroundColor: ["#e11d48", "#2563eb", "#0284c7", "#0f172a"],
            borderWidth: 2,
            borderColor: "#ffffff",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "66%",
        plugins: {
          legend: { position: "bottom", labels: { usePointStyle: true, boxWidth: 8 } },
        },
      },
    });
  }
})();
