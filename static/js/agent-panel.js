document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-agent-panel]").forEach((panel) => {
    const form = panel.querySelector("[data-agent-form]");
    const input = panel.querySelector("[data-agent-input]");
    const send = panel.querySelector("[data-agent-send]");
    const messages = panel.querySelector("[data-agent-messages]");
    const status = panel.querySelector("[data-agent-status]");
    const error = panel.querySelector("[data-agent-error]");
    const confirmationActions = panel.querySelector("[data-agent-confirm-actions]");
    const confirmButton = panel.querySelector("[data-agent-confirm]");
    const cancelButton = panel.querySelector("[data-agent-cancel]");
    const agent = panel.dataset.agent;
    let requestInFlight = false;
    const reportVoiceError = (message) => {
      error.textContent = message;
      error.hidden = false;
    };

    const appendMessage = (text, type, toolUsed) => {
      const bubble = document.createElement("div");
      bubble.className = `agent-message ${type}`;
      const label = document.createElement("small");
      label.textContent = type === "user" ? "You" : `${agent.replace(/_/g, " ")} agent`;
      bubble.appendChild(label);

      if (type !== "user" && toolUsed) {
        const tool = document.createElement("span");
        tool.className = "toolpill";
        tool.textContent = toolUsed.replace(/_/g, " ");
        bubble.appendChild(tool);
      }

      const paragraph = document.createElement("p");
      paragraph.textContent = text;
      bubble.appendChild(paragraph);
      if (type === "response" && window.VMAgentVoice) {
        window.VMAgentVoice.addListenControls(bubble, text, reportVoiceError);
      }
      messages.appendChild(bubble);
      messages.scrollTop = messages.scrollHeight;
    };

    const refreshSalesLedger = async () => {
      const response = await fetch(window.location.href, {
        credentials: "same-origin",
      });
      if (!response.ok) throw new Error("Unable to refresh the sales ledger.");
      const page = new DOMParser().parseFromString(
        await response.text(), "text/html",
      );
      ["sales-today-total", "sales-all-time-total", "sales-profit-total", "sales-ledger-rows"]
        .forEach((id) => {
          const current = document.getElementById(id);
          const refreshed = page.getElementById(id);
          if (current && refreshed) current.replaceWith(refreshed);
        });
    };

    const sendMessage = async (message, options = {}) => {
      if (requestInFlight) return;
      requestInFlight = true;
      const fromComposer = options.fromComposer === true;
      const confirmationAction = options.confirmationAction === true;
      if (fromComposer) {
        confirmationActions.hidden = true;
        input.value = "";
      }
      error.hidden = true;
      error.textContent = "";
      appendMessage(message, "user");
      status.hidden = false;
      form.setAttribute("aria-busy", "true");
      send.disabled = true;
      input.disabled = true;
      confirmButton.disabled = true;
      cancelButton.disabled = true;

      try {
        const response = await fetch(panel.dataset.endpoint, {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": document.querySelector('meta[name="csrf-token"]')?.content || "",
          },
          body: JSON.stringify({ message, language: window.VM_LANG || "hi" }),
        });
        const result = await response.json();
        if (!response.ok || !result.ok) {
          throw new Error(result.error || "The agent request failed.");
        }
        if (result.agent_name !== agent) {
          throw new Error("The response did not come from this section's agent.");
        }
        appendMessage(result.answer, "response", result.tool_used);
        confirmationActions.hidden = !result.needs_confirmation;
        if (result.refresh_section && agent === "sales") {
          try {
            await refreshSalesLedger();
          } catch (_refreshError) {
            error.textContent =
              "Sale record ho gayi, lekin ledger refresh nahi hua. Page reload karke dekhein.";
            error.hidden = false;
          }
        }
      } catch (requestError) {
        error.textContent = requestError.message
          || "Unable to reach this agent. Please try again.";
        error.hidden = false;
        if (fromComposer) input.value = message;
        if (confirmationAction) confirmationActions.hidden = false;
      } finally {
        requestInFlight = false;
        status.hidden = true;
        form.removeAttribute("aria-busy");
        send.disabled = false;
        input.disabled = false;
        confirmButton.disabled = false;
        cancelButton.disabled = false;
        input.focus();
      }
    };

    panel.querySelectorAll(".agent-message.response").forEach((bubble) => {
      const paragraph = bubble.querySelector("p");
      if (paragraph && window.VMAgentVoice) {
        window.VMAgentVoice.addListenControls(
          bubble, paragraph.textContent, reportVoiceError,
        );
      }
    });

    const microphone = panel.querySelector("[data-agent-mic]");
    if (microphone && window.VMAgentVoice) {
      window.VMAgentVoice.setupMicrophone(microphone, input, reportVoiceError);
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const message = input.value.trim();
      if (!message) return;
      sendMessage(message, { fromComposer: true });
    });

    confirmButton.addEventListener("click", () => {
      sendMessage("confirm", { confirmationAction: true });
    });

    cancelButton.addEventListener("click", () => {
      sendMessage("cancel", { confirmationAction: true });
    });

    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        form.requestSubmit();
      }
    });
  });
});
