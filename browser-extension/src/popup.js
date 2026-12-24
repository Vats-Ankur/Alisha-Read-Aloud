const api = globalThis.browser ?? globalThis.chrome;
const statusBox = document.getElementById("status");
const statusText = document.getElementById("status-text");
const portInput = document.getElementById("port");

// Set when the background script opens this page to report a problem.
const problem = new URLSearchParams(location.search).get("message");
if (problem) {
  const box = document.getElementById("message");
  box.textContent = problem;
  box.hidden = false;
}

async function refresh() {
  const reply = await api.runtime.sendMessage({ type: "status" });
  if (reply?.ok) {
    statusBox.className = "ok";
    const state = reply.status.state === "loading" ? "loading the voice" : reply.status.state;
    statusText.textContent = `Read Aloud ${reply.status.version} is running (${state}).`;
  } else {
    statusBox.className = "bad";
    statusText.textContent = "Read Aloud is not running on this PC.";
  }
}

for (const action of ["pause", "skip", "stop"]) {
  document.getElementById(action).addEventListener("click", async () => {
    await api.runtime.sendMessage({ type: "control", action });
    refresh();
  });
}

api.storage.local.get({ port: 47821 }).then(({ port }) => { portInput.value = port; });
portInput.addEventListener("change", async () => {
  const port = Number(portInput.value);
  if (Number.isInteger(port) && port >= 1024 && port <= 65535) {
    await api.storage.local.set({ port });
    refresh();
  }
});

refresh();
