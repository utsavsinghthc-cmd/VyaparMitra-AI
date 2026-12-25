document.addEventListener("DOMContentLoaded", () => {
  const themeButtons = document.querySelectorAll("[data-theme-toggle]");
  const applyTheme = (theme) => {
    document.documentElement.dataset.theme = theme;
    themeButtons.forEach((button) => {
      const dark = theme === "dark";
      const use = button.querySelector("use");
      if (use) use.setAttribute("href", dark ? "#icon-sun" : "#icon-moon");
      button.setAttribute(
        "aria-label",
        dark ? "Switch to light theme" : "Switch to dark theme",
      );
      button.title = dark ? "Switch to light theme" : "Switch to dark theme";
    });
  };

  themeButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      applyTheme(next);
      try {
        localStorage.setItem("vm-theme", next);
      } catch (_error) {
        // The current page still uses the selected theme if storage is unavailable.
      }
    });
  });
  applyTheme(document.documentElement.dataset.theme === "dark" ? "dark" : "light");

  const sidebar = document.querySelector("#workspace-sidebar");
  const sidebarToggle = document.querySelector("[data-sidebar-toggle]");
  if (sidebar && sidebarToggle) {
    try {
      if (localStorage.getItem("vm-sidebar-collapsed") === "true") {
        document.body.classList.add("sidebar-collapsed");
      }
    } catch (_error) {}
    const updateSidebarLabel = () => {
      const collapsed = document.body.classList.contains("sidebar-collapsed");
      sidebarToggle.setAttribute(
        "aria-label",
        collapsed ? "Expand sidebar" : "Collapse sidebar",
      );
      sidebarToggle.title = collapsed ? "Expand sidebar" : "Collapse sidebar";
    };
    updateSidebarLabel();
    sidebarToggle.addEventListener("click", () => {
      document.body.classList.toggle("sidebar-collapsed");
      updateSidebarLabel();
      try {
        localStorage.setItem(
          "vm-sidebar-collapsed",
          String(document.body.classList.contains("sidebar-collapsed")),
        );
      } catch (_error) {}
    });
  }

  document.querySelectorAll("[data-agent-prompt]").forEach((button) => {
    button.addEventListener("click", () => {
      const panel = button.closest("[data-agent-panel]");
      const input = panel && panel.querySelector("[data-agent-input]");
      if (!input) return;
      input.value = button.dataset.agentPrompt || "";
      input.focus();
    });
  });

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm || "Continue with this change?")) {
        event.preventDefault();
      }
    });
  });

  const inventorySearch = document.querySelector("#inventory-search");
  if (inventorySearch) {
    const rows = [...document.querySelectorAll("[data-inventory-row]")];
    const emptyResult = document.querySelector("[data-no-search-results]");
    inventorySearch.addEventListener("input", () => {
      const query = inventorySearch.value.trim().toLocaleLowerCase();
      let visible = 0;
      rows.forEach((row) => {
        const matches = row.dataset.item.includes(query);
        row.hidden = !matches;
        if (matches) visible += 1;
      });
      if (emptyResult) emptyResult.hidden = visible > 0;
    });
  }

  document.querySelectorAll(".toast").forEach((toast) => {
    const dismiss = toast.querySelector(".toast-dismiss");
    const removeToast = () => {
      toast.classList.add("toast-leaving");
      window.setTimeout(() => toast.remove(), 180);
    };
    if (dismiss) dismiss.addEventListener("click", removeToast);
    window.setTimeout(removeToast, 8000);
  });
});
