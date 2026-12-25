document.addEventListener("DOMContentLoaded", () => {
  const previewData = {
    overview: {
      title: "Overview Agent",
      description: "Read-only summaries based on your saved sales, inventory and udhaar records.",
      icon: "#icon-overview",
    },
    inventory: {
      title: "Inventory Agent",
      description: "Review quantities and prices, and keep low-stock products visible.",
      icon: "#icon-inventory",
    },
    sales: {
      title: "Sales Ledger Agent",
      description: "Record sales and review totals from your own ledger.",
      icon: "#icon-sales",
    },
    udhaar: {
      title: "Udhaar Agent",
      description: "Track customer credit balances and repayments in one place.",
      icon: "#icon-udhaar",
    },
  };
  const title = document.querySelector("[data-preview-title]");
  const agent = document.querySelector("[data-preview-agent]");
  const description = document.querySelector("[data-preview-description]");
  const icon = document.querySelector(".preview-agent-icon use");
  if (!title || !agent || !description || !icon) return;

  document.querySelectorAll("[data-preview-tab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      const preview = previewData[tab.dataset.previewTab];
      if (!preview) return;
      document.querySelectorAll("[data-preview-tab]").forEach((item) => {
        item.setAttribute("aria-selected", String(item === tab));
      });
      title.textContent = preview.title;
      agent.textContent = preview.title;
      description.textContent = preview.description;
      icon.setAttribute("href", preview.icon);
    });
  });
});
