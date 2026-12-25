document.addEventListener("DOMContentLoaded", () => {
  const container = document.querySelector("[data-sales-chart]");
  if (!container) return;

  const message = container.querySelector("[data-chart-message]");
  const skeleton = container.querySelector(".chart-skeleton");
  const svgNamespace = "http://www.w3.org/2000/svg";
  const createSvgNode = (name, attributes, text) => {
    const node = document.createElementNS(svgNamespace, name);
    Object.entries(attributes || {}).forEach(([key, value]) => {
      node.setAttribute(key, String(value));
    });
    if (text) node.textContent = text;
    return node;
  };

  const render = (points) => {
    if (skeleton) skeleton.remove();
    if (!Array.isArray(points) || points.length !== 7) {
      throw new Error("Sales activity data is unavailable.");
    }
    const totals = points.map((point) => Number(point.total));
    if (totals.some((total) => !Number.isFinite(total) || total < 0)) {
      throw new Error("Sales activity data is invalid.");
    }
    if (!totals.some((total) => total > 0)) {
      message.textContent = "No sales have been recorded in the last seven days.";
      container.setAttribute("aria-busy", "false");
      return;
    }

    message.hidden = true;
    const width = 720;
    const height = 220;
    const left = 44;
    const right = 12;
    const top = 14;
    const bottom = 38;
    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;
    const max = Math.max(...totals, 1);
    const upperBound = max * 1.15;
    const coordinates = totals.map((value, index) => ({
      x: left + (plotWidth * index) / Math.max(points.length - 1, 1),
      y: top + plotHeight * (1 - value / upperBound),
    }));

    const chart = createSvgNode("svg", {
      class: "sales-chart-svg",
      viewBox: `0 0 ${width} ${height}`,
      role: "img",
      "aria-label": "Daily sales for the last seven days, in Indian rupees",
    });
    [0, 0.5, 1].forEach((ratio) => {
      const y = top + plotHeight * ratio;
      chart.appendChild(createSvgNode("line", {
        x1: left, y1: y, x2: width - right, y2: y, class: "chart-gridline",
      }));
      const label = Math.round(upperBound * (1 - ratio)).toLocaleString("en-IN");
      chart.appendChild(createSvgNode("text", {
        x: left - 8, y: y + 3, "text-anchor": "end", class: "chart-axis-label",
      }, `₹${label}`));
    });

    const linePath = coordinates
      .map((point, index) => `${index ? "L" : "M"}${point.x},${point.y}`)
      .join(" ");
    const areaPath = `${linePath} L${coordinates[coordinates.length - 1].x},${top + plotHeight} L${coordinates[0].x},${top + plotHeight} Z`;
    chart.appendChild(createSvgNode("path", {
      d: areaPath, class: "chart-area",
    }));
    chart.appendChild(createSvgNode("path", {
      d: linePath, class: "chart-line",
    }));

    points.forEach((point, index) => {
      const coordinate = coordinates[index];
      const date = new Date(`${point.date}T12:00:00`);
      const dateLabel = new Intl.DateTimeFormat("en-IN", {
        day: "numeric", month: "short",
      }).format(date);
      chart.appendChild(createSvgNode("circle", {
        cx: coordinate.x, cy: coordinate.y, r: 4, class: "chart-point",
      }));
      const dot = chart.lastChild;
      dot.appendChild(createSvgNode("title", {}, `${dateLabel}: ₹${totals[index].toLocaleString("en-IN")}`));
      chart.appendChild(createSvgNode("text", {
        x: coordinate.x, y: height - 12, "text-anchor": "middle", class: "chart-axis-label",
      }, dateLabel));
    });

    container.appendChild(chart);
    container.setAttribute("aria-busy", "false");
  };

  fetch("/api/analytics/summary", {
    credentials: "same-origin",
    headers: { Accept: "application/json" },
  })
    .then(async (response) => {
      const result = await response.json();
      if (!response.ok || !result.ok) {
        throw new Error(result.error || "Unable to load sales activity.");
      }
      return result.daily_sales;
    })
    .then(render)
    .catch((error) => {
      if (skeleton) skeleton.remove();
      message.textContent = error.message || "Unable to load sales activity. Refresh to try again.";
      message.classList.add("chart-error");
      message.setAttribute("role", "alert");
      container.setAttribute("aria-busy", "false");
    });
});
