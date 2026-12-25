(() => {
  const language = () => window.VM_LANG === "en" ? "en-IN" : "hi-IN";

  const recognitionMessage = (code) => {
    const messages = {
      "not-allowed": "Microphone permission was denied. Allow microphone access or type your message.",
      "service-not-allowed": "Speech recognition is blocked by the browser. Type your message instead.",
      "audio-capture": "No microphone was found. Connect a microphone or type your message.",
      "no-speech": "No speech was detected. Try again or type your message.",
      "network": "Speech recognition is unavailable due to a network issue. Type your message.",
    };
    return messages[code] || "Voice input is unavailable. You can still type your message.";
  };

  const setupMicrophone = (button, input, onError) => {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) {
      button.addEventListener("click", () => {
        onError("Speech recognition is not supported in this browser. Type your message instead.");
      });
      return;
    }

    let recognition;
    try {
      recognition = new Recognition();
    } catch (_error) {
      button.addEventListener("click", () => {
        onError("Could not start speech recognition. Type your message instead.");
      });
      return;
    }

    recognition.lang = language();
    recognition.interimResults = false;
    recognition.continuous = false;
    let active = false;
    const originalLabel = button.getAttribute("aria-label") || "Voice input";

    const reset = () => {
      active = false;
      button.classList.remove("recording");
      button.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-label", originalLabel);
    };

    recognition.onstart = () => {
      active = true;
      button.classList.add("recording");
      button.setAttribute("aria-pressed", "true");
      button.setAttribute("aria-label", "Stop voice input");
    };
    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript.trim();
      if (!transcript) return;
      input.value = `${input.value.trim()}${input.value.trim() ? " " : ""}${transcript}`;
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.focus();
    };
    recognition.onerror = (event) => {
      if (event.error !== "aborted") onError(recognitionMessage(event.error));
      reset();
    };
    recognition.onend = reset;

    button.addEventListener("click", () => {
      if (active) {
        recognition.stop();
        return;
      }
      if (!window.isSecureContext) {
        onError("Voice input requires HTTPS or localhost. Type your message instead.");
        return;
      }
      try {
        recognition.start();
      } catch (_error) {
        onError("Could not start voice input. Check microphone permissions and try again.");
        reset();
      }
    });
  };

  const addListenControls = (container, text, onError) => {
    const controls = document.createElement("div");
    controls.className = "voice-controls";
    if (!("speechSynthesis" in window) || typeof SpeechSynthesisUtterance === "undefined") {
      const note = document.createElement("small");
      note.textContent = "Audio playback is not supported in this browser.";
      controls.appendChild(note);
      container.appendChild(controls);
      return;
    }

    const makeButton = (label, action) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "voice-control";
      button.textContent = label;
      button.addEventListener("click", action);
      controls.appendChild(button);
      return button;
    };

    makeButton("🔊 Listen", () => {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = language();
      const voices = window.speechSynthesis.getVoices();
      const prefix = window.VM_LANG === "en" ? "en" : "hi";
      const voice = voices.find((item) => item.lang.toLowerCase().startsWith(prefix));
      if (voice) utterance.voice = voice;
      utterance.onerror = (event) => {
        if (event.error !== "canceled" && event.error !== "interrupted") {
          onError("Audio playback could not be started.");
        }
      };
      window.speechSynthesis.speak(utterance);
    });
    makeButton("⏸ Pause", () => {
      if (window.speechSynthesis.speaking && !window.speechSynthesis.paused) {
        window.speechSynthesis.pause();
      }
    });
    makeButton("▶ Resume", () => {
      if (window.speechSynthesis.paused) window.speechSynthesis.resume();
    });
    makeButton("■ Stop", () => window.speechSynthesis.cancel());
    container.appendChild(controls);
  };

  window.VMAgentVoice = { setupMicrophone, addListenControls };
})();
