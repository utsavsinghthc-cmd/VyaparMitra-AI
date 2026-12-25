document.addEventListener("DOMContentLoaded", () => {
  const dialog = document.querySelector("#payment-reminder");
  const message = document.querySelector("#reminder-message");
  const status = document.querySelector("[data-reminder-status]");
  const copyButton = document.querySelector("[data-copy-reminder]");
  if (!dialog || !message || !status || !copyButton) return;

  document.querySelectorAll("[data-payment-reminder]").forEach((button) => {
    button.addEventListener("click", () => {
      const name = button.dataset.name || "";
      const amount = Number(button.dataset.amount);
      if (!Number.isFinite(amount) || amount <= 0) {
        status.textContent = "The balance could not be verified. Refresh the page and try again.";
        return;
      }
      const formattedAmount = new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 2,
      }).format(amount);
      message.value = window.VM_LANG === "en"
        ? `Hello ${name}, a friendly reminder that ${formattedAmount} is pending in our account. Please repay when convenient. Thank you.`
        : `Namaste ${name} ji, hamare hisaab se ${formattedAmount} ka udhaar baaki hai. Suvidha ho to kripya payment kar dein. Dhanyavaad.`;
      status.textContent = "No message has been sent.";
      status.setAttribute("role", "status");
      if (typeof dialog.showModal === "function") dialog.showModal();
      else {
        message.focus();
        message.select();
        status.textContent = "Review and copy the message below. It has not been sent.";
      }
    });
  });

  copyButton.addEventListener("click", async () => {
    try {
      if (!navigator.clipboard || !window.isSecureContext) {
        message.focus();
        message.select();
        throw new Error("Clipboard access is unavailable. Select and copy the message manually.");
      }
      await navigator.clipboard.writeText(message.value);
      status.textContent = "Message copied. It has not been sent.";
    } catch (error) {
      status.textContent = error.message || "Copy failed. Select and copy the message manually.";
      status.setAttribute("role", "alert");
    }
  });
});
