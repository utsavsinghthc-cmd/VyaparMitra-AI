document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector("#chatform");
  if (!form) return;

  const msg    = document.querySelector("#message");
  const box    = document.querySelector("#messages");
  const errorBox = document.querySelector("#chaterror");
  const sendButton = form.querySelector(".send");
  const file   = document.querySelector("#file");
  const prev   = document.querySelector("#preview");
  const img    = document.querySelector("#previewimg");
  const fname  = document.querySelector("#previewname");
  const pstatus = document.querySelector("#preview-status");
  let imageName = null;

  const scroll = () => { box.scrollTop = box.scrollHeight; };

  // ── Add message bubble ─────────────────────────────────────────────────
  function add(text, who, toolUsed, sources = []) {
    const d = document.createElement("div");
    d.className = who === "user" ? "usermsg" : "botmsg";

    // Tool execution pill
    if (who === "bot" && toolUsed && toolUsed !== "knowledge_query") {
      const pill = document.createElement("div");
      pill.className = "toolpill";
      pill.textContent = "🔧 " + toolUsed.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
      d.appendChild(pill);
    }

    // Message text (preserve line breaks)
    const p = document.createElement("p");
    p.style.margin = "0";
    p.style.whiteSpace = "pre-wrap";
    p.textContent = text;
    d.appendChild(p);

    if (who === "bot" && Array.isArray(sources) && sources.length) {
      const references = document.createElement("div");
      references.className = "source-references";
      const heading = document.createElement("strong");
      heading.textContent = "Knowledge sources";
      references.appendChild(heading);
      sources.forEach((source) => {
        if (!source || typeof source.source !== "string") return;
        const label = document.createElement("span");
        label.textContent = `${source.source}${Number.isInteger(source.chunk)
          ? ` · passage ${source.chunk}` : ""}`;
        references.appendChild(label);
      });
      if (references.childElementCount > 1) d.appendChild(references);
    }

    box.appendChild(d);
    if (who === "bot" && window.VMAgentVoice) {
      window.VMAgentVoice.addListenControls(d, text, showVoiceError);
    }
    scroll();
    return d;
  }

  function showVoiceError(message) {
    if (!errorBox) return;
    errorBox.textContent = message;
    errorBox.hidden = false;
  }

  // ── Suggestion chips ───────────────────────────────────────────────────
  document.querySelectorAll(".suggest button").forEach(b => {
    b.onclick = () => { msg.value = b.dataset.p; msg.focus(); };
  });

  // ── Image attach ───────────────────────────────────────────────────────
  document.querySelector("#attach").onclick = () => file.click();

  file.onchange = async () => {
    const f = file.files[0];
    if (!f) return;

    // Client-side type validation (server also validates)
    const allowed = ["image/png", "image/jpeg", "image/jpg"];
    if (!allowed.includes(f.type)) {
      showVoiceError("Sirf PNG aur JPG images allowed hain.");
      file.value = "";
      return;
    }
    if (f.size > 8 * 1024 * 1024) {
      showVoiceError("Image 8 MB se chhoti honi chahiye.");
      file.value = "";
      return;
    }

    // Show uploading state
    if (pstatus) pstatus.textContent = "⏳ Uploading…";
    if (fname)   fname.textContent   = f.name;
    prev.hidden = false;
    img.src = URL.createObjectURL(f);  // local preview while uploading

    const fd = new FormData();
    fd.append("image", f);
    try {
      const r = await fetch("/api/upload", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "X-CSRF-Token": document.querySelector('meta[name="csrf-token"]')?.content || "",
        },
        body: fd,
      });
      const j = await r.json();
      if (!j.ok) throw new Error(j.error);
      imageName = j.name;
      img.src   = j.url;
      if (pstatus) pstatus.textContent = "✅ Image ready";
    } catch (e) {
      clearImage();
      showVoiceError("Image upload failed: " + e.message);
    }
  };

  function clearImage() {
    imageName = null;
    file.value = "";
    prev.hidden = true;
    img.src = "";
    if (fname)   fname.textContent   = "";
    if (pstatus) pstatus.textContent = "✅ Image ready";
  }
  document.querySelector("#remove").onclick = clearImage;

  // ── Chat submit ────────────────────────────────────────────────────────
  form.onsubmit = async (e) => {
    e.preventDefault();
    const t = msg.value.trim();
    if (!t && !imageName) return;
    if (!t && imageName) {
      msg.value = "Is image mein kya hai?";  // default question for image-only submit
    }
    const finalText = msg.value.trim();
    if (!finalText) return;

    if (errorBox) {
      errorBox.hidden = true;
      errorBox.textContent = "";
    }
    add(finalText + (imageName ? " 📸" : ""), "user");
    msg.value = "";

    // Determine language from meta tag or default
    const lang = window.VM_LANG || document.documentElement.lang || "hi";

    // Show typing indicator
    const wait = document.createElement("div");
    wait.className = "botmsg typing";
    wait.innerHTML = '<span class="dots"><span>.</span><span>.</span><span>.</span></span> Processing…';
    box.appendChild(wait);
    scroll();
    if (sendButton) sendButton.disabled = true;
    form.setAttribute("aria-busy", "true");

    try {
      const r = await fetch(form.dataset.endpoint || "/api/chat", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": document.querySelector('meta[name="csrf-token"]')?.content || "",
        },
        body: JSON.stringify({ message: finalText, language: lang, image_name: imageName }),
      });
      const j = await r.json();
      if (!r.ok || !j.ok) throw new Error(j.error || "The AI Saathi request failed.");
      if (j.agent_name !== (form.dataset.agent || "ai_saathi")) {
        throw new Error("The response did not come from the AI Saathi Agent.");
      }
      wait.remove();
      add(j.answer, "bot", j.tool_used, j.sources);
      clearImage();
    } catch (e) {
      wait.remove();
      if (errorBox) {
        errorBox.textContent = "Connection issue: " + e.message;
        errorBox.hidden = false;
      }
      msg.value = finalText;
      msg.focus();
    } finally {
      if (sendButton) sendButton.disabled = false;
      form.removeAttribute("aria-busy");
    }
  };

  // ── Enter to send ──────────────────────────────────────────────────────
  msg.onkeydown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      form.requestSubmit();
    }
  };

  // Auto-resize textarea
  msg.oninput = () => {
    msg.style.height = "auto";
    msg.style.height = Math.min(msg.scrollHeight, 120) + "px";
  };

  // ── Voice input and playback ────────────────────────────────────────────
  const mic = document.querySelector("#mic");
  if (window.VMAgentVoice) {
    window.VMAgentVoice.setupMicrophone(mic, msg, showVoiceError);
    box.querySelectorAll("[data-agent-response]").forEach((response) => {
      const answer = response.querySelector("p");
      if (answer) {
        window.VMAgentVoice.addListenControls(
          response, answer.textContent, showVoiceError,
        );
      }
    });
  }

  scroll();
});
