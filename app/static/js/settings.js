(function () {
  const form = document.getElementById("settingsForm");
  const copyBtn = document.getElementById("copyMcpUrlBtn");
  const endpointField = document.getElementById("mcpEndpointField");

  if (copyBtn && endpointField) {
    copyBtn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(endpointField.value);
        showToast("MCP endpoint URL copied to clipboard.", "success");
      } catch {
        endpointField.select();
        document.execCommand("copy");
        showToast("MCP endpoint URL copied.", "success");
      }
    });
  }

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      workspace_name: document.getElementById("settingWorkspaceName").value.trim(),
      user_name: document.getElementById("settingUserName").value.trim(),
      user_email: document.getElementById("settingUserEmail").value.trim(),
      default_platform: document.getElementById("settingDefaultPlatform").value,
      weekly_post_goal: Number(document.getElementById("settingWeeklyGoal").value),
      timezone: document.getElementById("settingTimezone").value.trim(),
    };

    try {
      await apiRequest("/api/settings", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      showToast("Workspace settings saved.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });
})();
