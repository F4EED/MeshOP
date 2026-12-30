const workspace = document.getElementById("workspace");
const layoutDetail = document.getElementById("layout-detail");
const gatewayDetail = document.getElementById("gateway-detail");
const nodeFilter = document.getElementById("node-filter");
let nodes = [];
let teams = [];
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

function paintDisplayMode() {
  const badge = document.getElementById("display-mode");
  if (!badge) return;
  const teamsOnly = MeshOP.nodeScope() === "teams";
  badge.textContent = teamsOnly ? "Mode équipes" : "Mode normal";
  badge.classList.toggle("equipes", teamsOnly);
  badge.classList.toggle("normal", !teamsOnly);
  badge.title = teamsOnly
    ? "Mode équipes : seules les équipes constituées sont affichées"
    : "Mode normal : tous les nœuds reçus sont affichés";
}

function renderNodeTable(target, rows) {
  const filter = (nodeFilter?.value || "").trim().toLowerCase();
  const teamsOnly = MeshOP.nodeScope() === "teams";
  document.getElementById("situation-title").textContent = teamsOnly ? "Situation des équipes" : "Situation des nœuds";
  if (teamsOnly) {
    const visible = teams.filter((team) => {
      const members = (team.nodes || []).map((node) => `${node.short_name || ""} ${node.long_name || ""} ${node.node_id || ""}`).join(" ");
      const hay = `${team.name} ${team.status} ${members}`.toLowerCase();
      if (filter && !hay.includes(filter)) return false;
      if (MeshOP.hideStaleNodes() && MeshOP.teamIsStale(team)) return false;
      return true;
    });
    if (!visible.length) {
      target.innerHTML = `<p class="window-note">${teams.length ? "Aucune équipe ne correspond au filtre." : "Aucune équipe constituée."}</p>`;
      return;
    }
    const body = visible.map((team) => {
      const members = team.nodes || [];
      const [level, label] = MeshOP.freshness(team.last_heard);
      const state = members.length ? `${team.status} · ${label}` : `${team.status} · sans balise`;
      const shown = MeshOP.teamShown(team.id);
      return `<tr class="${shown ? "" : "team-hidden"}" data-team-id="${team.id}">
        <td class="team-cell"><span class="team-line">${MeshOP.teamVisibilityButton(team)}<strong>${MeshOP.escapeHtml(team.name)}</strong></span></td>
        <td class="${members.length ? level : ""}">${MeshOP.escapeHtml(state)}</td>
        <td>${MeshOP.escapeHtml(members.length ? MeshOP.formatWhen(team.last_heard) : "—")}</td>
      </tr>`;
    }).join("");
    target.innerHTML = `<table>
      <thead><tr><th>Équipe</th><th>État</th><th>Dernier contact</th></tr></thead>
      <tbody>${body}</tbody>
    </table>`;
    return;
  }
  const visible = rows.filter((node) => {
    const hay = `${node.team_name || ""} ${node.short_name || ""} ${node.long_name || ""} ${node.node_id}`.toLowerCase();
    if (filter && !hay.includes(filter)) return false;
    if (MeshOP.hideStaleNodes() && MeshOP.nodeIsStale(node)) return false;
    return true;
  });
  if (!visible.length) {
    target.innerHTML = `<p class="window-note">${rows.length ? "Aucun nœud ne correspond au filtre." : "Aucun nœud reçu pour l'instant."}</p>`;
    return;
  }
  const body = visible.map((node) => {
    const [level, label] = MeshOP.freshness(node.last_heard || node.updated_at);
    const name = node.team_name && Number(node.team_size) > 1
      ? `${node.team_name} · ${node.short_name || node.long_name || node.node_id}`
      : (node.team_name || node.short_name || "—");
    const detail = node.team_name ? `${node.team_status} · ${node.long_name || node.node_id}` : (node.long_name || node.node_id);
    return `<tr data-node-id="${MeshOP.escapeHtml(node.node_id)}"${node.team_id ? ` data-team-id="${node.team_id}"` : ""}>
      <td title="${MeshOP.escapeHtml(detail)}"><strong>${MeshOP.escapeHtml(name)}</strong></td>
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
    target.innerHTML = `<p class="window-note">Carnet de log vide.</p>`;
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
  MapView.setTeams(teams);
  MapView.setSignalements(await MeshOP.api("/api/signalements"));
}

async function refresh() {
  const status = await MeshOP.api("/api/status");
  await MeshOP.paintStatus(status);
  const operationField = document.getElementById("operation-name");
  if (!configHydrated || document.activeElement !== operationField) {
    operationField.value = status.config.operation_name || "";
    configHydrated = true;
  }
  gatewayDetail.textContent = status.gateway.detail || "Passerelle en attente";
  nodes = await MeshOP.api("/api/nodes");
  teams = await MeshOP.api("/api/teams");
  renderNodeTable(document.getElementById("node-table"), nodes);
  renderMessages(document.getElementById("message-table"), await MeshOP.api("/api/messages"));
  renderJournal(document.getElementById("journal-table"), await MeshOP.api("/api/journal"));
  await Courante.mountPanel();
  MapView.setSites(await MeshOP.api("/api/sites"));
  await ensureMap(status);
  if (!MeshOP.mapDetached() && MapView.state.map) {
    gatewayDetail.textContent = `${status.gateway.detail || "Passerelle en attente"} · ${MapView.basemapDetail()}`;
  }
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
MeshOP.bindHideStale(document.getElementById("hide-stale-nodes"), () => {
  renderNodeTable(document.getElementById("node-table"), nodes);
});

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


document.getElementById("courante-quick").addEventListener("submit", async (event) => {
  event.preventDefault();
  const titre = document.getElementById("courante-quick-titre");
  const texte = document.getElementById("courante-quick-texte");
  try {
    await MeshOP.api("/api/courante", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ titre: titre.value, description: texte.value, categorie: "INFO", priorite: "NORMALE" }),
    });
    titre.value = "";
    texte.value = "";
    await refresh();
  } catch (error) {
    window.alert(error.message);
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
    MapView.state.followZoom = false;
    MapView.state.lockedUrl = message.url;
    await MapView.showMap(message.url);
    const status = await MeshOP.api("/api/status");
    gatewayDetail.textContent = `${status.gateway.detail || "Passerelle en attente"} · ${MapView.basemapDetail()}`;
  }
  if (message.type === "node-scope") {
    MeshOP.paintScopeToggle(document.getElementById("scope-toggle"));
    paintDisplayMode();
    renderNodeTable(document.getElementById("node-table"), nodes);
    if (MapView.state.map) MapView.refreshNodes();
  }
  if (message.type === "team-visibility") {
    renderNodeTable(document.getElementById("node-table"), nodes);
    if (MapView.state.map) MapView.refreshNodes();
  }
  if (message.type === "hide-stale") {
    MeshOP.paintHideStale(document.getElementById("hide-stale-nodes"));
    renderNodeTable(document.getElementById("node-table"), nodes);
  }
});

MeshOP.startClock(document.getElementById("clock"));
applyLayout();
paintDisplayMode();
MeshOP.bindScopeToggle(document.getElementById("scope-toggle"), () => {
  paintDisplayMode();
  renderNodeTable(document.getElementById("node-table"), nodes);
  if (MapView.state.map) MapView.refreshNodes();
});
TeamMenu.bindSituation(document.getElementById("node-table"));
MeshOP.bindTeamHover(document.getElementById("node-table"), () => teams, () => nodes);
MeshOP.bindTeamVisibility(document.getElementById("node-table"), () => {
  renderNodeTable(document.getElementById("node-table"), nodes);
  if (MapView.state.map) MapView.refreshNodes();
});
refresh().catch((error) => {
  MeshOP.setLamp(document.getElementById("map-status"), "Carte indisponible", "bad");
  gatewayDetail.textContent = error.message;
});
MeshOP.watchEvents(() => refresh().catch(() => {}));
window.addEventListener("resize", () => {
  if (MapView.state.map) MapView.state.map.resize();
});
const watchZoom = setInterval(() => {
  if (!MapView.state.map || MapView.state.map._meshopStatus) return;
  MapView.state.map._meshopStatus = true;
  MapView.state.map.on("zoomend", () => refresh().catch(() => {}));
  clearInterval(watchZoom);
}, 200);
