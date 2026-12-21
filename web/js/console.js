const workspace = document.getElementById("workspace");
const layoutDetail = document.getElementById("layout-detail");
const gatewayDetail = document.getElementById("gateway-detail");
const nodeFilter = document.getElementById("node-filter");
let nodes = [];
let configHydrated = false;
let mapReady = false;

function applyLayout() {
  const detached = MeshOP.mapDetached();
  workspace.classList.toggle("map-detached", detached);
  layoutDetail.textContent = detached
    ? "Deux écrans : carte dans sa fenêtre, suivi sur ce poste"
    : "Un écran : carte et suivi dans la même fenêtre";
  document.getElementById("restore-map").hidden = !detached;
}

function renderNodeTable(target, rows) {
  const filter = (nodeFilter?.value || "").trim().toLowerCase();
  const visible = rows.filter((node) => {
    const hay = `${node.short_name || ""} ${node.long_name || ""} ${node.node_id}`.toLowerCase();
    return !filter || hay.includes(filter);
  });
  if (!visible.length) {
    target.innerHTML = `<p class="window-note">${rows.length ? "Aucun nœud ne correspond au filtre." : "Aucun nœud reçu pour l'instant."}</p>`;
    return;
  }
  const body = visible.map((node) => {
    const [level, label] = MeshOP.freshness(node.last_heard || node.updated_at);
    const position = node.latitude != null && node.longitude != null
      ? `${node.latitude.toFixed(5)}, ${node.longitude.toFixed(5)}`
      : "sans position";
    return `<tr>
      <td title="${MeshOP.escapeHtml(node.long_name || node.node_id)}"><strong>${MeshOP.escapeHtml(node.short_name || "—")}</strong></td>
      <td class="${level}">${label}</td>
      <td>${MeshOP.escapeHtml(MeshOP.formatWhen(node.last_heard || node.updated_at))}</td>
    </tr>`;
  }).join("");
  target.innerHTML = `<table>
    <thead><tr><th>Indicatif</th><th>État</th><th>Dernier contact</th></tr></thead>
    <tbody>${body}</tbody>
  </table>`;
}

function renderMessages(target, rows) {
  if (!rows.length) {
    target.innerHTML = `<p class="window-note">Aucun message.</p>`;
    return;
  }
  const body = rows.map((row) => `<tr>
    <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.created_at))}</td>
    <td>${row.direction === "out" ? "PC" : MeshOP.escapeHtml(row.from_id || "radio")}</td>
    <td title="${MeshOP.escapeHtml(row.text)}">${MeshOP.escapeHtml(row.text)}</td>
  </tr>`).join("");
  target.innerHTML = `<table>
    <thead><tr><th>Heure</th><th>Origine</th><th>Texte</th></tr></thead>
    <tbody>${body}</tbody>
  </table>`;
}

function renderJournal(target, rows) {
  if (!rows.length) {
    target.innerHTML = `<p class="window-note">Main courante vide.</p>`;
    return;
  }
  const body = rows.map((row) => `<tr>
    <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.created_at))}</td>
    <td title="${MeshOP.escapeHtml(row.message)}">${MeshOP.escapeHtml(row.message)}</td>
  </tr>`).join("");
  target.innerHTML = `<table>
    <thead><tr><th>Heure</th><th>Fait</th></tr></thead>
    <tbody>${body}</tbody>
  </table>`;
}

async function ensureMap(status) {
  if (MeshOP.mapDetached()) return;
  if (!mapReady) {
    await MapView.boot();
    mapReady = true;
  }
  await MapView.syncMaps(status);
  MapView.setNodes(nodes);
}

async function refresh() {
  const status = await MeshOP.api("/api/status");
  await MeshOP.paintStatus(status);
  if (!configHydrated) {
    document.getElementById("operation-name").value = status.config.operation_name || "";
    configHydrated = true;
  }
  gatewayDetail.textContent = status.gateway.detail || "Passerelle en attente";
  nodes = await MeshOP.api("/api/nodes");
  renderNodeTable(document.getElementById("node-table"), nodes);
  renderMessages(document.getElementById("message-table"), await MeshOP.api("/api/messages"));
  renderJournal(document.getElementById("journal-table"), await MeshOP.api("/api/journal"));
  await ensureMap(status);
}

document.querySelectorAll("[data-open]").forEach((button) => {
  button.addEventListener("click", () => MeshOP.openWindow(button.dataset.open));
});

document.getElementById("dual-screen").addEventListener("click", () => {
  MeshOP.setMapDetached(true);
  applyLayout();
  MeshOP.openWindow("carte");
});

document.getElementById("restore-map").addEventListener("click", async () => {
  MeshOP.setMapDetached(false);
  applyLayout();
  await refresh();
  if (MapView.state.map) MapView.state.map.resize();
});

document.getElementById("operation-name").addEventListener("change", async () => {
  await MeshOP.api("/api/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ operation_name: document.getElementById("operation-name").value }),
  });
});

nodeFilter.addEventListener("input", () => renderNodeTable(document.getElementById("node-table"), nodes));

document.getElementById("message-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.getElementById("message-text");
  const detail = document.getElementById("message-detail");
  try {
    await MeshOP.api("/api/messages", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: input.value }),
    });
    input.value = "";
    detail.textContent = "";
    await refresh();
  } catch (error) {
    detail.textContent = error.message;
  }
});

document.getElementById("journal-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = document.getElementById("journal-text");
  await MeshOP.api("/api/journal", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: input.value }),
  });
  input.value = "";
  await refresh();
});

MeshOP.subscribe(async (message) => {
  if (message.type === "map-detached") {
    applyLayout();
    if (!message.detached) {
      await refresh();
      if (MapView.state.map) MapView.state.map.resize();
    }
  }
  if (message.type === "map-select" && message.url && !MeshOP.mapDetached()) {
    await MapView.showMap(message.url);
  }
});

MeshOP.startClock(document.getElementById("clock"));
applyLayout();
refresh().catch((error) => {
  MeshOP.setLamp(document.getElementById("map-status"), "Carte indisponible", "bad");
  gatewayDetail.textContent = error.message;
});
MeshOP.watchEvents(() => refresh().catch(() => {}));
