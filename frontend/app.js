const API_BASE = "http://localhost:8000";

let selectedProvider = "anthropic";
let SESSION = { notionToken: "", apiKey: "", provider: "anthropic", messages: [] };

const PROVIDER_CONFIG = {
    anthropic: {
        label: "Anthropic API Key",
        placeholder: "sk-ant-xxxxxxxxxxxxxxxxxxxx",
        hint: 'Get it from <a href="https://console.anthropic.com" target="_blank">console.anthropic.com</a>'
    },
    openai: {
        label: "OpenAI API Key",
        placeholder: "sk-xxxxxxxxxxxxxxxxxxxx",
        hint: 'Get it from <a href="https://platform.openai.com/api-keys" target="_blank">platform.openai.com/api-keys</a>'
    },
    gemini: {
        label: "Gemini API Key",
        placeholder: "AIzaXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX",
        hint: 'Get it from <a href="https://aistudio.google.com/app/apikey" target="_blank">aistudio.google.com</a> 🆓 free tier available!'
    }
};

function setProvider(provider) {
    selectedProvider = provider;
    ["anthropic", "openai", "gemini"].forEach(p => {
        document.getElementById(`btn-${p}`).classList.toggle("active", p === provider);
    });
    const cfg = PROVIDER_CONFIG[provider];
    document.getElementById("api-key-label").textContent = cfg.label;
    document.getElementById("api-key").placeholder = cfg.placeholder;
    document.getElementById("api-key-hint").innerHTML = cfg.hint;
}

// ── DOM refs ──────────────────────────────────────────────────
const setupScreen = document.getElementById("setup-screen");
const chatScreen = document.getElementById("chat-screen");
const setupForm = document.getElementById("setup-form");
const chatForm = document.getElementById("chat-form");
const messagesEl = document.getElementById("messages");
const messageInput = document.getElementById("message-input");
const sendBtn = document.getElementById("send-btn");
const connectBtn = document.getElementById("connect-btn");
const setupError = document.getElementById("setup-error");
const disconnectBtn = document.getElementById("disconnect-btn");
const suggestions = document.getElementById("suggestions");

// ── Setup form ────────────────────────────────────────────────
setupForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const notionToken = document.getElementById("notion-token").value.trim();
    const apiKey = document.getElementById("api-key").value.trim();

    connectBtn.disabled = true;
    connectBtn.querySelector(".btn-text").textContent = "Connecting…";

    // Test connection by listing notes
    try {
        const res = await fetch(`${API_BASE}/api/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                notion_token: notionToken,
                api_key: apiKey,
                provider: selectedProvider,
                messages: [{ role: "user", content: "ping" }]
            })
        });

        if (res.status === 401) throw new Error("Invalid API key.");
        if (!res.ok) {
            const data = await res.json().catch(() => ({}));
            throw new Error(data.detail || "Could not connect to the server.");
        }

        SESSION.notionToken = notionToken;
        SESSION.apiKey = apiKey;
        SESSION.provider = selectedProvider;
        SESSION.messages = [];
        showChat();
    } catch (err) {
        showSetupError(err.message || "Connection failed. Is the backend running?");
        connectBtn.disabled = false;
        connectBtn.querySelector(".btn-text").textContent = "Connect to Notion";
    }
});

// ── Screen transitions ────────────────────────────────────────
function showChat() {
    setupScreen.classList.remove("active");
    chatScreen.classList.add("active");
    setupError.classList.add("hidden");
}

function showSetup() {
    chatScreen.classList.remove("active");
    setupScreen.classList.add("active");
    connectBtn.disabled = false;
    connectBtn.querySelector(".btn-text").textContent = "Connect to Notion";
}

function showSetupError(msg) {
    setupError.textContent = "⚠️ " + msg;
    setupError.classList.remove("hidden");
}

disconnectBtn.addEventListener("click", () => {
    SESSION = { notionToken: "", apiKey: "", provider: "anthropic", messages: [] };
    messagesEl.innerHTML = "";
    document.getElementById("notion-token").value = "";
    document.getElementById("api-key").value = "";
    showSetup();
});

// ── Suggestions ───────────────────────────────────────────────
function sendSuggestion(text) {
    messageInput.value = text;
    suggestions.style.display = "none";
    chatForm.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
}

// ── Chat form ─────────────────────────────────────────────────
chatForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = messageInput.value.trim();
    if (!text) return;

    suggestions.style.display = "none";
    addMessage("user", text);
    SESSION.messages.push({ role: "user", content: text });
    messageInput.value = "";
    autoResize(messageInput);

    const typingEl = addTypingIndicator();
    sendBtn.disabled = true;

    try {
        const res = await fetch(`${API_BASE}/api/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                notion_token: SESSION.notionToken,
                api_key: SESSION.apiKey,
                provider: SESSION.provider,
                messages: SESSION.messages
            })
        });

        typingEl.remove();

        if (!res.ok) {
            const data = await res.json().catch(() => ({}));
            const errMsg = data.detail || "Something went wrong.";
            addMessage("ai", "⚠️ " + errMsg);
            return;
        }

        const data = await res.json();
        const reply = data.reply || "(No response)";
        addMessage("ai", reply);
        SESSION.messages.push({ role: "assistant", content: reply });

    } catch (err) {
        typingEl.remove();
        addMessage("ai", "⚠️ Could not reach the server. Make sure the backend is running on port 8000.");
    } finally {
        sendBtn.disabled = false;
        messageInput.focus();
    }
});

// ── Message rendering ──────────────────────────────────────────
function addMessage(role, content) {
    const isUser = role === "user";
    const div = document.createElement("div");
    div.className = `message ${role}`;
    div.innerHTML = `
    <div class="msg-avatar">${isUser ? "👤" : "🧠"}</div>
    <div class="msg-bubble">${escapeHtml(content)}</div>
  `;
    messagesEl.appendChild(div);
    scrollToBottom();
    return div;
}

function addTypingIndicator() {
    const div = document.createElement("div");
    div.className = "message ai typing-indicator";
    div.innerHTML = `
    <div class="msg-avatar">🧠</div>
    <div class="msg-bubble">
      <span class="dot"></span>
      <span class="dot"></span>
      <span class="dot"></span>
    </div>
  `;
    messagesEl.appendChild(div);
    scrollToBottom();
    return div;
}

// ── Helpers ───────────────────────────────────────────────────
function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
}

function escapeHtml(text) {
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/\n/g, "<br>");
}

function autoResize(el) {
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 160) + "px";
}

// Auto-grow textarea
messageInput.addEventListener("input", () => autoResize(messageInput));

// Send on Enter (Shift+Enter = new line)
messageInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        chatForm.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    }
});
