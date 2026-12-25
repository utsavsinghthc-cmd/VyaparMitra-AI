document.addEventListener("DOMContentLoaded", () => {
  const notice = document.getElementById("workspace-notice");
  let baseUrl;
  try {
    const parsed = new URL(window.VYAPAR_WORKSPACE_URL || "");
    if (parsed.protocol === "https:" && !parsed.username && !parsed.password) {
      baseUrl = parsed.origin + parsed.pathname.replace(/\/+$/, "");
    }
  } catch (_error) {
    baseUrl = undefined;
  }

  document.querySelectorAll("[data-workspace-path]").forEach((link) => {
    if (!baseUrl) {
      link.addEventListener("click", (event) => {
        event.preventDefault();
        if (notice) {
          notice.textContent = "The secure workspace address has not been configured yet.";
        }
      });
      return;
    }
    link.href = `${baseUrl}${link.dataset.workspacePath}`;
  });
  if (!baseUrl && notice) {
    notice.textContent = "Workspace access will be available when a secure application URL is configured.";
  }
});
