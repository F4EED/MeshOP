const panel = location.pathname.split("/").pop();
const body = document.getElementById("panel-body");
const titles = {
  noeuds: "Situation des nœuds",
  messages: "Messages",
  journal: "Main courante",
  passerelle: "Passerelle M7",
  fonds: "Fonds de carte",
};

document.title = `MeshOP — ${titles[panel] || "Fenêtre"}`;
document.getElementById("window-title").textContent = titles[panel] || "Fenêtre";
document.getElementById("panel-title").textContent = titles[panel] || "Fenêtre";

let nodes = [];
let gatewayHydrated = false;

function renderNodes() {
  const filter = (document.getElementById("node-filter")?.value || "").trim().toLowerCase();
  const visible = nodes.filter((node) => {
    const hay = `${node.short_name || ""} ${node.long_name || ""} ${node.node_id}`.toLowerCase();
    return !filter || hay.includes(filter);
  });
  const table = document.getElementById("node-table");
  if (!visible.length) {
    table.innerHTML = `<p class="window-note">${nodes.length ? "Aucun nœud ne correspond au filtre." : "Aucun nœud reçu pour l'instant."}</p>`;
    return;
  }
  table.innerHTML = `<table>
    <thead><tr><th>Indicatif</th><th>Nom</th><th>Identifiant</th><th>État</th><th>Dernier contact</th><th>Position</th></tr></thead>
    <tbody>${visible.map((node) => {
      const [level, label] = MeshOP.freshness(node.last_heard || node.updated_at);
      const position = node.latitude != null && node.longitude != null
        ? `${node.latitude.toFixed(5)}, ${node.longitude.toFixed(5)}`
        : "sans position";
      return `<tr>
        <td><strong>${MeshOP.escapeHtml(node.short_name || "—")}</strong></td>
        <td>${MeshOP.escapeHtml(node.long_name || "—")}</td>
        <td class="mono">${MeshOP.escapeHtml(node.node_id)}</td>
        <td class="${level}">${label}</td>
        <td>${MeshOP.escapeHtml(MeshOP.formatWhen(node.last_heard || node.updated_at))}</td>
        <td class="mono">${MeshOP.escapeHtml(position)}</td>
      </tr>`;
    }).join("")}</tbody>
  </table>`;
}

function mount() {
  if (panel === "noeuds") {
    body.innerHTML = `<input id="node-filter" type="search" placeholder="Filtrer un indicatif, un nom ou un identifiant"><div id="node-table"></div>`;
    document.getElementById("node-filter").addEventListener("input", renderNodes);
    return;
  }
  if (panel === "messages") {
    body.innerHTML = `<div id="message-table"></div>
      <form id="message-form" class="form-row">
        <input id="message-text" type="text" maxlength="200" placeholder="Message court">
        <button class="primary" type="submit">Envoyer</button>
      </form>
      <p id="message-detail" class="help"></p>`;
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
    return;
  }
  if (panel === "journal") {
    body.innerHTML = `<div id="journal-table"></div>
      <form id="journal-form" class="form-row">
        <input id="journal-text" type="text" maxlength="500" placeholder="Noter un fait">
        <button class="primary" type="submit">Ajouter</button>
      </form>`;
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
    return;
  }
  if (panel === "passerelle") {
    body.innerHTML = `<p class="help">ThinkNode M7 Meshtastic, antennes branchées, RJ45 sur le même réseau que ce PC. Un seul client TCP, port 4403.</p>
      <label>Adresse IP du M7
        <input id="gateway-host" type="text" placeholder="192.168.1.40" autocomplete="off">
      </label>
      <label>Port
        <input id="gateway-port" type="number" min="1" max="65535" value="4403">
      </label>
      <button id="save-config" class="primary" type="button">Connecter le M7</button>
      <p><a href="/settings" target="meshop-settings">Paramétrer le nœud radio</a></p>
      <p id="gateway-detail" class="help"></p>`;
    document.getElementById("save-config").addEventListener("click", async () => {
      try {
        await MeshOP.api("/api/config", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            gateway_host: document.getElementById("gateway-host").value,
            gateway_port: Number(document.getElementById("gateway-port").value || 4403),
          }),
        });
        await refresh();
      } catch (error) {
        document.getElementById("gateway-detail").textContent = error.message;
      }
    });
    return;
  }
  if (panel === "fonds") {
    body.innerHTML = `<label>Archive
        <select id="map-select"></select>
      </label>
      <p class="help">Le cadrage reprend la dernière vue de la carte. Préparez la zone tant qu'Internet est disponible.</p>
      <label>Nom de la zone
        <input id="extract-name" type="text" maxlength="40" placeholder="dps-vichy">
      </label>
      <button id="extract-btn" class="primary" type="button">Préparer la zone visible</button>
      <p id="extract-detail" class="help"></p>`;
    document.getElementById("map-select").addEventListener("change", (event) => {
      MeshOP.publish({ type: "map-select", url: event.target.value });
      const view = MeshOP.readMapView() || {};
      view.url = event.target.value;
      MeshOP.writeMapView(view);
    });
    document.getElementById("extract-btn").addEventListener("click", async () => {
      const bounds = MeshOP.readMapView()?.bounds;
      const detail = document.getElementById("extract-detail");
      if (!bounds) {
        detail.textContent = "Ouvrez d'abord la carte et cadrez la zone.";
        return;
      }
      try {
        const job = await MeshOP.api("/api/extract", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: document.getElementById("extract-name").value.trim(),
            west: bounds.west,
            south: bounds.south,
            east: bounds.east,
            north: bounds.north,
            maxzoom: 14,
          }),
        });
        detail.textContent = job.log || "Extraction lancée";
      } catch (error) {
        detail.textContent = error.message;
      }
    });
  }
}

async function refresh() {
  const status = await MeshOP.api("/api/status");
  await MeshOP.paintStatus(status);
  document.getElementById("window-detail").textContent = status.gateway.detail || "Fenêtre indépendante";

  if (panel === "noeuds") {
    nodes = await MeshOP.api("/api/nodes");
    renderNodes();
  }
  if (panel === "messages") {
    const rows = await MeshOP.api("/api/messages");
    const target = document.getElementById("message-table");
    target.innerHTML = rows.length ? `<table>
      <thead><tr><th>Heure</th><th>Origine</th><th>Texte</th></tr></thead>
      <tbody>${rows.map((row) => `<tr>
        <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.created_at))}</td>
        <td>${row.direction === "out" ? "PC" : MeshOP.escapeHtml(row.from_id || "radio")}</td>
        <td>${MeshOP.escapeHtml(row.text)}</td>
      </tr>`).join("")}</tbody>
    </table>` : `<p class="window-note">Aucun message.</p>`;
  }
  if (panel === "journal") {
    const rows = await MeshOP.api("/api/journal");
    const target = document.getElementById("journal-table");
    target.innerHTML = rows.length ? `<table>
      <thead><tr><th>Heure</th><th>Fait</th></tr></thead>
      <tbody>${rows.map((row) => `<tr>
        <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.created_at))}</td>
        <td>${MeshOP.escapeHtml(row.message)}</td>
      </tr>`).join("")}</tbody>
    </table>` : `<p class="window-note">Main courante vide.</p>`;
  }
  if (panel === "passerelle") {
    if (!gatewayHydrated) {
      document.getElementById("gateway-host").value = status.config.gateway_host || "";
      document.getElementById("gateway-port").value = status.config.gateway_port || 4403;
      gatewayHydrated = true;
    }
    document.getElementById("gateway-detail").textContent = status.gateway.detail || "";
  }
  if (panel === "fonds") {
    const select = document.getElementById("map-select");
    const current = select.value;
    select.innerHTML = "";
    for (const map of status.maps) {
      const option = document.createElement("option");
      option.value = map.url;
      option.textContent = `${map.name} (${Math.max(1, Math.round(map.bytes / 1024 / 1024))} Mo)`;
      select.appendChild(option);
    }
    if (status.maps.length) {
      const selected = status.maps.find((map) => map.url === current) || status.maps[status.maps.length - 1];
      select.value = selected.url;
    }
    if (status.extract && status.extract.state && status.extract.state !== "idle") {
      document.getElementById("extract-detail").textContent = status.extract.log || status.extract.state;
    }
  }
}

mount();
MeshOP.startClock(document.getElementById("clock"));
refresh().catch((error) => {
  document.getElementById("window-detail").textContent = error.message;
});
MeshOP.watchEvents(() => refresh().catch(() => {}));
