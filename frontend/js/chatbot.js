/* Local AI Weather Assistant Conversational UI */

function initChatbotModule() {
  const form = document.getElementById("chatForm");
  const input = document.getElementById("chatInput");
  const clearBtn = document.getElementById("clearChatBtn");

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const message = input.value.trim();
    if (!message) return;
    input.value = "";
    await sendChatMessage(message);
  });

  document.querySelectorAll("#promptChips .prompt-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      sendChatMessage(chip.textContent.trim());
    });
  });

  clearBtn.addEventListener("click", async () => {
    try {
      await apiFetch("/api/chat/history", { method: "DELETE" });
      renderChatMessages([]);
      toast("Conversation cleared.");
    } catch (err) {
      toast(err.message, true);
    }
  });
}

function formatChatMarkdown(text) {
  let safe = escapeHtml(text || "");
  safe = safe.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  safe = safe.replace(/\*([^*]+)\*/g, "<em>$1</em>");
  safe = safe.replace(/`([^`]+)`/g, `<code class="mono">$1</code>`);
  return safe;
}

function renderChatMessages(history) {
  const box = document.getElementById("chatMessages");
  if (!box) return;
  if (!history || !history.length) {
    box.innerHTML = `
      <div class="chat-msg assistant">
        <div class="chat-bubble">Hello! I am your local AI Weather Assistant powered by Python, Pandas, and Scikit-learn. Ask me anything about your uploaded weather dataset, seasonal trends, anomalies, model evaluation, or future weather estimates.</div>
        <div class="chat-meta"><span class="badge">Local NLP Engine</span></div>
      </div>
    `;
    return;
  }

  box.innerHTML = history.map((m) => `
    <div class="chat-msg ${m.role === "user" ? "user" : "assistant"}">
      <div class="chat-bubble">${formatChatMarkdown(m.text)}</div>
      <div class="chat-meta">
        ${m.meta && m.meta.source_label ? `<span class="badge">${escapeHtml(m.meta.source_label)}</span>` : ""}
      </div>
    </div>
  `).join("");
  box.scrollTop = box.scrollHeight;
}

async function loadChatHistory() {
  try {
    const data = await apiFetch("/api/chat/history");
    renderChatMessages(data.history || []);
  } catch (err) {
    console.error("Failed to load chat history:", err);
  }
}

async function sendChatMessage(message) {
  const box = document.getElementById("chatMessages");
  const sendBtn = document.getElementById("chatSendBtn");

  // Optimistically append user bubble
  const userDiv = document.createElement("div");
  userDiv.className = "chat-msg user";
  userDiv.innerHTML = `<div class="chat-bubble">${escapeHtml(message)}</div>`;
  box.appendChild(userDiv);
  box.scrollTop = box.scrollHeight;

  sendBtn.disabled = true;
  try {
    const res = await apiFetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    const botDiv = document.createElement("div");
    botDiv.className = "chat-msg assistant";
    botDiv.innerHTML = `
      <div class="chat-bubble">${formatChatMarkdown(res.reply)}</div>
      <div class="chat-meta">${res.source_label ? `<span class="badge">${escapeHtml(res.source_label)}</span>` : ""}</div>
    `;
    box.appendChild(botDiv);
    box.scrollTop = box.scrollHeight;
  } catch (err) {
    toast(err.message, true);
  } finally {
    sendBtn.disabled = false;
  }
}
