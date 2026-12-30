const panel = location.pathname.split("/").pop();
const body = document.getElementById("panel-body");
const titles = {
  noeuds: "Situation des nœuds",
  equipes: "Équipes d'intervention",
  messages: "Messages",
  journal: "Carnet de log",
  courante: "Main courante",
  activations: "Activations",
  passerelle: "Passerelle",
  fonds: "Fonds de carte",
  signalements: "Signalements",
  structure: "Structure gestionnaire",
};

document.title = `MeshOP — ${titles[panel] || "Fenêtre"}`;
document.getElementById("window-title").textContent = titles[panel] || "Fenêtre";
document.getElementById("panel-title").textContent = titles[panel] || "Fenêtre";

let nodes = [];
let teams = [];
let teamsSignature = "";
let forceTeamsRender = false;
let gatewayHydrated = false;
let mapChoiceDirty = false;
let mapsReady = false;

function teamsFormBusy() {
  const active = document.activeElement;
  if (!active) return false;
  return Boolean(active.closest("#team-table") || ["team-name", "team-status", "team-node", "team-node-search", "team-node-visible"].includes(active.id));
}

function nodeLabel(node) {
  return node.long_name || node.short_name || node.node_id;
}

function renderNodes() {
  const filter = (document.getElementById("node-filter")?.value || "").trim().toLowerCase();
  const table = document.getElementById("node-table");
  const teamsOnly = MeshOP.nodeScope() === "teams";
  document.getElementById("panel-title").textContent = teamsOnly ? "Situation des équipes" : "Situation des nœuds";
  if (teamsOnly) {
    const visible = teams.filter((team) => {
      const members = (team.nodes || []).map((node) => `${node.short_name || ""} ${node.long_name || ""} ${node.node_id || ""}`).join(" ");
      const hay = `${team.name} ${team.status} ${members}`.toLowerCase();
      if (filter && !hay.includes(filter)) return false;
      if (MeshOP.hideStaleNodes() && MeshOP.teamIsStale(team)) return false;
      return true;
    });
    if (!visible.length) {
      table.innerHTML = `<p class="window-note">${teams.length ? "Aucune équipe ne correspond au filtre." : "Aucune équipe constituée."}</p>`;
      return;
    }
    table.innerHTML = `<table>
      <thead><tr><th>Équipe</th><th>Statut</th><th>Balises</th><th>Fraîcheur</th><th>Dernier contact</th><th>Position</th></tr></thead>
      <tbody>${visible.map((team) => {
        const members = team.nodes || [];
        const [level, label] = MeshOP.freshness(team.last_heard);
        const names = members.map((node) => node.short_name || node.long_name || node.node_id).join(", ") || "sans balise";
        const positioned = members.filter((node) => node.latitude != null && node.longitude != null);
        const position = positioned.length
          ? `${positioned.length} position${positioned.length > 1 ? "s" : ""}`
          : (team.latitude != null && team.longitude != null
            ? `${Number(team.latitude).toFixed(5)}, ${Number(team.longitude).toFixed(5)}`
            : "sans position");
        const shown = MeshOP.teamShown(team.id);
        return `<tr class="${shown ? "" : "team-hidden"}" data-team-id="${team.id}">
          <td class="team-cell"><span class="team-line">${MeshOP.teamVisibilityButton(team)}<strong>${MeshOP.escapeHtml(team.name)}</strong></span></td>
          <td>${MeshOP.escapeHtml(team.status)}</td>
          <td>${MeshOP.escapeHtml(names)}</td>
          <td class="${members.length ? level : ""}">${members.length ? label : "—"}</td>
          <td>${MeshOP.escapeHtml(members.length ? MeshOP.formatWhen(team.last_heard) : "—")}</td>
          <td class="mono">${MeshOP.escapeHtml(position)}</td>
        </tr>`;
      }).join("")}</tbody>
    </table>`;
    return;
  }
  const visible = nodes.filter((node) => {
    const hay = `${node.team_name || ""} ${node.short_name || ""} ${node.long_name || ""} ${node.node_id}`.toLowerCase();
    if (filter && !hay.includes(filter)) return false;
    if (MeshOP.hideStaleNodes() && MeshOP.nodeIsStale(node)) return false;
    return true;
  });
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
      return `<tr data-node-id="${MeshOP.escapeHtml(node.node_id)}"${node.team_id ? ` data-team-id="${node.team_id}"` : ""}>
        <td><strong>${MeshOP.escapeHtml(node.team_name && Number(node.team_size) > 1 ? `${node.team_name} · ${node.short_name || node.long_name || node.node_id}` : (node.team_name || node.short_name || "—"))}</strong></td>
        <td>${MeshOP.escapeHtml(node.long_name || "—")}</td>
        <td class="mono">${MeshOP.escapeHtml(node.node_id)}</td>
        <td class="${level}">${label}</td>
        <td>${MeshOP.escapeHtml(MeshOP.formatWhen(node.last_heard || node.updated_at))}</td>
        <td class="mono">${MeshOP.escapeHtml(position)}</td>
      </tr>`;
    }).join("")}</tbody>
  </table>`;
}

function teamStatusOptions(selected) {
  return MeshOP.teamStatuses.map((status) => `<option value="${MeshOP.escapeHtml(status)}"${status === selected ? " selected" : ""}>${MeshOP.escapeHtml(status)}</option>`).join("");
}

function renderTeams() {
  const table = document.getElementById("team-table");
  if (!teams.length) {
    table.innerHTML = `<p class="window-note">Aucune équipe constituée.</p>`;
    return;
  }
  table.innerHTML = `<table>
    <thead><tr><th>Équipe</th><th>Balises</th><th>Statut</th><th>Fraîcheur</th><th></th></tr></thead>
    <tbody>${teams.map((team) => {
      const members = team.nodes || [];
      const [level, label] = MeshOP.freshness(team.last_heard);
      const beacons = members.length
        ? members.map((node) => {
          const name = node.short_name || node.long_name || node.node_id;
          return `<span class="team-member" title="${MeshOP.escapeHtml(node.long_name || node.node_id)}">${MeshOP.escapeHtml(name)} <button type="button" data-team-remove="${team.id}" data-node-id="${MeshOP.escapeHtml(node.node_id)}">Retirer</button></span>`;
        }).join("")
        : "sans balise";
      return `<tr data-team-id="${team.id}">
        <td><strong>${MeshOP.escapeHtml(team.name)}</strong></td>
        <td><div class="team-members">${beacons}</div><button type="button" data-team-add="${team.id}">Ajouter les balises choisies</button></td>
        <td>
          <select data-team-status="${team.id}">${teamStatusOptions(team.status)}</select>
        </td>
        <td class="${members.length ? level : ""}">${members.length ? label : "—"}</td>
        <td><button type="button" data-team-delete="${team.id}">Dissoudre</button></td>
      </tr>`;
    }).join("")}</tbody>
  </table>`;
}

function nodeMatchesName(node, query) {
  if (!query) return true;
  const hay = `${node.short_name || ""} ${node.long_name || ""}`.toLowerCase();
  return hay.includes(query);
}

function nodeVisibleOnMap(node, bounds) {
  if (!bounds || node.latitude == null || node.longitude == null) return false;
  const lng = Number(node.longitude);
  const lat = Number(node.latitude);
  return lng >= bounds.west && lng <= bounds.east && lat >= bounds.south && lat <= bounds.north;
}

function fillTeamNodes() {
  const select = document.getElementById("team-node");
  if (!select) return;
  const current = new Set([...select.selectedOptions].map((option) => option.value).filter(Boolean));
  const query = (document.getElementById("team-node-search")?.value || "").trim().toLowerCase();
  const visibleOnly = Boolean(document.getElementById("team-node-visible")?.checked);
  const bounds = MeshOP.readMapView()?.bounds || null;
  const assigned = new Set(teams.flatMap((team) => team.node_ids || []));
  const detail = document.getElementById("team-node-detail");
  select.innerHTML = "";
  let shown = 0;
  for (const node of nodes) {
    if (assigned.has(node.node_id) && !current.has(node.node_id)) continue;
    if (!current.has(node.node_id) && !nodeMatchesName(node, query)) continue;
    if (!current.has(node.node_id) && visibleOnly && !nodeVisibleOnMap(node, bounds)) continue;
    const option = document.createElement("option");
    option.value = node.node_id;
    const shortName = node.short_name || node.node_id;
    const longName = node.long_name && node.long_name !== node.short_name ? ` · ${node.long_name}` : "";
    option.textContent = `${shortName}${longName}`;
    option.selected = current.has(node.node_id);
    select.appendChild(option);
    shown += 1;
  }
  if (detail) {
    if (visibleOnly && !bounds) {
      detail.textContent = "Ouvrez la carte et cadrez la zone pour limiter la liste aux nœuds visibles.";
    } else if (!shown) {
      detail.textContent = visibleOnly
        ? "Aucun nœud libre n'est visible sur la carte avec cette recherche."
        : "Aucun nœud libre ne correspond à cette recherche.";
    } else {
      detail.textContent = `${shown} nœud${shown > 1 ? "s" : ""} dans la liste. Ctrl ou Maj pour en choisir plusieurs.`;
    }
  }
}

async function mount() {
  if (panel === "noeuds") {
    body.innerHTML = `<div class="scope-toggle" id="scope-toggle" role="group" aria-label="Affichage">
        <button type="button" data-scope="teams">Équipes constituées</button>
        <button type="button" data-scope="all">Tous les nœuds</button>
      </div>
      <div class="situation-tools">
        <input id="node-filter" type="search" placeholder="Filtrer un indicatif, un nom ou un identifiant">
        <label class="check"><input id="hide-stale-nodes" type="checkbox"> Cacher les nœuds à l’état périmé</label>
      </div>
      <div id="node-table"></div>`;
    document.getElementById("node-filter").addEventListener("input", renderNodes);
    MeshOP.bindHideStale(document.getElementById("hide-stale-nodes"), renderNodes);
    MeshOP.bindScopeToggle(document.getElementById("scope-toggle"), renderNodes);
    MeshOP.bindTeamVisibility(document.getElementById("node-table"), renderNodes);
    TeamMenu.bindSituation(document.getElementById("node-table"));
    MeshOP.bindTeamHover(document.getElementById("node-table"), () => teams, () => nodes);
    return;
  }
  if (panel === "equipes") {
    body.innerHTML = `<p class="help">Constituez les équipes du dispositif. Une équipe peut regrouper plusieurs balises. Choisissez-les dans la liste, avec Ctrl pour en prendre plusieurs. La carte peut n'afficher que ces équipes.</p>
      <form id="team-form" class="team-form">
        <label>Nom de l'équipe
          <input id="team-name" type="text" maxlength="40" placeholder="EQ1" required>
        </label>
        <label>Statut
          <select id="team-status">${teamStatusOptions("disponible")}</select>
        </label>
        <label class="beacon-field">Balises
          <input id="team-node-search" type="search" placeholder="Rechercher un nom court ou un nom long" autocomplete="off">
          <span class="check"><input id="team-node-visible" type="checkbox"> Uniquement les nœuds visibles sur la carte</span>
          <select id="team-node" size="8" multiple></select>
          <span id="team-node-detail" class="help"></span>
        </label>
        <div class="form-actions">
          <button class="primary" type="submit">Constituer l'équipe</button>
        </div>
      </form>
      <p id="team-detail" class="help"></p>
      <div id="team-table"></div>`;
    TeamMenu.bindSituation(document.getElementById("team-table"));
    MeshOP.bindTeamHover(document.getElementById("team-table"), () => teams, () => nodes);
    document.getElementById("team-node-search").addEventListener("input", fillTeamNodes);
    document.getElementById("team-node-visible").addEventListener("change", fillTeamNodes);
    document.getElementById("team-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const detail = document.getElementById("team-detail");
      try {
        await MeshOP.api("/api/teams", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: document.getElementById("team-name").value,
            status: document.getElementById("team-status").value,
            node_ids: [...document.getElementById("team-node").selectedOptions].map((option) => option.value),
          }),
        });
        document.getElementById("team-name").value = "";
        document.getElementById("team-node-search").value = "";
        [...document.getElementById("team-node").options].forEach((option) => { option.selected = false; });
        detail.textContent = "";
        forceTeamsRender = true;
        await refresh();
      } catch (error) {
        detail.textContent = error.message;
      }
    });
    body.addEventListener("change", async (event) => {
      const select = event.target.closest("[data-team-status]");
      if (!select) return;
      const team = teams.find((item) => String(item.id) === select.dataset.teamStatus);
      if (!team) return;
      try {
        await MeshOP.api(`/api/teams/${team.id}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: team.name, status: select.value, node_ids: team.node_ids || [] }),
        });
        forceTeamsRender = true;
        await refresh();
      } catch (error) {
        document.getElementById("team-detail").textContent = error.message;
      }
    });
    body.addEventListener("click", async (event) => {
      const detail = document.getElementById("team-detail");
      const remove = event.target.closest("[data-team-remove]");
      const add = event.target.closest("[data-team-add]");
      const dissolve = event.target.closest("[data-team-delete]");
      try {
        if (remove) {
          await MeshOP.api(`/api/teams/${remove.dataset.teamRemove}/nodes/${encodeURIComponent(remove.dataset.nodeId)}`, { method: "DELETE" });
        } else if (add) {
          const chosen = [...document.getElementById("team-node").selectedOptions].map((option) => option.value);
          if (!chosen.length) {
            detail.textContent = "Choisissez d'abord une ou plusieurs balises dans la liste.";
            return;
          }
          for (const nodeId of chosen) {
            await MeshOP.api(`/api/teams/${add.dataset.teamAdd}/nodes`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ node_id: nodeId }),
            });
          }
          [...document.getElementById("team-node").options].forEach((option) => { option.selected = false; });
        } else if (dissolve) {
          await MeshOP.api(`/api/teams/${dissolve.dataset.teamDelete}`, { method: "DELETE" });
        } else {
          return;
        }
        detail.textContent = "";
        forceTeamsRender = true;
        await refresh();
      } catch (error) {
        detail.textContent = error.message;
      }
    });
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
  if (panel === "structure") {
    await Structure.mount(body);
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
  if (panel === "courante") {
    await Courante.mountMain(body);
    return;
  }
  if (panel === "activations") {
    await Activations.mount(body);
    return;
  }
  if (panel === "passerelle") {
    body.innerHTML = `<p class="help">Le branchement par défaut reste le ThinkNode M7 en Ethernet, port 4403. Un nœud Meshtastic peut aussi être joint en USB, à la place de la passerelle Ethernet. Un seul client tient la liaison.</p>
      <label>Liaison
        <select id="gateway-link">
          <option value="tcp">Ethernet / TCP</option>
          <option value="usb">USB</option>
        </select>
      </label>
      <div id="gateway-tcp-fields">
        <label>Adresse IP du M7
          <input id="gateway-host" type="text" placeholder="192.168.1.40" autocomplete="off">
        </label>
        <label>Port
          <input id="gateway-port" type="number" min="1" max="65535" value="4403">
        </label>
      </div>
      <div id="gateway-usb-fields" hidden>
        <label>Port USB
          <input id="gateway-serial" type="text" list="gateway-serial-list" placeholder="/dev/ttyUSB0" autocomplete="off">
          <datalist id="gateway-serial-list"></datalist>
        </label>
        <p class="help">Le port doit être visible par le conteneur. Sur Linux, mapper <code>/dev/ttyUSB0</code> ou <code>/dev/ttyACM0</code> avec <code>docker-compose.usb.yml</code>. Sous Windows, Docker Desktop ne voit pas toujours le port COM : l’Ethernet reste alors le branchement utilisable.</p>
      </div>
      <button id="save-config" class="primary" type="button">Connecter le nœud</button>
      <p><a href="/settings" target="meshop-settings">Paramétrer le nœud radio</a></p>
      <p id="gateway-detail" class="help"></p>`;
    const paintLink = () => {
      const usb = document.getElementById("gateway-link").value === "usb";
      document.getElementById("gateway-tcp-fields").hidden = usb;
      document.getElementById("gateway-usb-fields").hidden = !usb;
    };
    document.getElementById("gateway-link").addEventListener("change", paintLink);
    document.getElementById("save-config").addEventListener("click", async () => {
      try {
        await MeshOP.api("/api/config", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            gateway_link: document.getElementById("gateway-link").value,
            gateway_host: document.getElementById("gateway-host").value,
            gateway_port: Number(document.getElementById("gateway-port").value || 4403),
            gateway_serial: document.getElementById("gateway-serial").value,
          }),
        });
        await refresh();
      } catch (error) {
        document.getElementById("gateway-detail").textContent = error.message;
      }
    });
    return;
  }
  if (panel === "signalements") {
    body.innerHTML = `<p class="help">Les signalements sont enregistrés avec leur position. Sur la carte du poste, de la fenêtre carte ou du terminal équipe, un clic droit ouvre <strong>Nouveau signalement</strong> et reprend la géolocalisation du clic. Chaque signalement part sur le mesh comme waypoint. Un signalement faux ou obsolète se désactive ici, ou par clic droit sur le waypoint de la carte : il quitte les cartes, et la suppression part vers les stations à l’écoute du canal MeshOP.</p>
      <button id="signal-waypoints" class="primary" type="button">Envoyer tous les waypoints</button>
      <p class="help">Ce bouton renvoie les waypoints des signalements actifs sur le canal MeshOP, et la suppression des signalements désactivés.</p>
      <p id="signal-waypoint-detail" class="help"></p>
      <div id="signal-table"></div>`;
    document.getElementById("signal-waypoints").addEventListener("click", async () => {
      const detail = document.getElementById("signal-waypoint-detail");
      detail.textContent = "Envoi des waypoints en cours.";
      try {
        const result = await MeshOP.api("/api/signalements/waypoints", { method: "POST" });
        const sent = Number(result.sent || 0);
        const cleared = Number(result.cleared || 0);
        const failed = Number(result.failed || 0);
        detail.textContent = `${sent} waypoint${sent > 1 ? "s" : ""} actif${sent > 1 ? "s" : ""} renvoyé${sent > 1 ? "s" : ""}, ${cleared} suppression${cleared > 1 ? "s" : ""}`
          + (failed ? `, ${failed} en échec` : "")
          + ".";
        await refresh();
      } catch (error) {
        detail.textContent = error.message;
      }
    });
    return;
  }
  if (panel === "fonds") {
    body.innerHTML = `<label>Archive
        <select id="map-select"></select>
      </label>
      <button id="map-validate" class="primary" type="button">Valider l'archive</button>
      <p id="map-choice-detail" class="help"></p>
      <p class="help">Le cadrage reprend la dernière vue de la carte. Préparez la zone tant qu'Internet est disponible.</p>
      <label>Nom de la zone
        <input id="extract-name" type="text" maxlength="40" placeholder="dps-vichy">
      </label>
      <button id="extract-btn" class="primary" type="button">Préparer la zone visible</button>
      <p id="extract-detail" class="help"></p>`;
    document.getElementById("map-select").addEventListener("change", () => {
      mapChoiceDirty = true;
      paintMapChoice();
    });
    document.getElementById("map-validate").addEventListener("click", () => {
      const select = document.getElementById("map-select");
      if (!select.value) return;
      const view = MeshOP.readMapView() || {};
      view.url = select.value;
      view.locked = true;
      MeshOP.writeMapView(view);
      MeshOP.publish({ type: "map-select", url: select.value });
      mapChoiceDirty = false;
      window.close();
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
    teams = await MeshOP.api("/api/teams");
    renderNodes();
  }
  if (panel === "equipes") {
    nodes = await MeshOP.api("/api/nodes");
    teams = await MeshOP.api("/api/teams");
    if (forceTeamsRender || !teamsFormBusy()) {
      fillTeamNodes();
      const signature = JSON.stringify(teams);
      if (forceTeamsRender || signature !== teamsSignature) {
        renderTeams();
        teamsSignature = signature;
      }
      forceTeamsRender = false;
    }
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
    </table>` : `<p class="window-note">Carnet de log vide.</p>`;
  }
  if (panel === "courante") {
    await Courante.mountMain(body);
  }
  if (panel === "structure") {
    return;
  }
  if (panel === "activations") {
    if (!document.getElementById("activation-form") || document.activeElement?.closest("#activation-form, #activation-entry")) return;
    await Activations.refresh();
  }
  if (panel === "passerelle") {
    const ports = await MeshOP.api("/api/serial-ports");
    const serialField = document.getElementById("gateway-serial");
    const serialList = document.getElementById("gateway-serial-list");
    serialList.innerHTML = ports.map((port) => `<option value="${MeshOP.escapeHtml(port.device)}">${MeshOP.escapeHtml(port.label || port.device)}</option>`).join("");
    if (!gatewayHydrated) {
      document.getElementById("gateway-link").value = status.config.gateway_link === "usb" ? "usb" : "tcp";
      document.getElementById("gateway-host").value = status.config.gateway_host || "";
      document.getElementById("gateway-port").value = status.config.gateway_port || 4403;
      serialField.value = status.config.gateway_serial || "";
      const usb = document.getElementById("gateway-link").value === "usb";
      document.getElementById("gateway-tcp-fields").hidden = usb;
      document.getElementById("gateway-usb-fields").hidden = !usb;
      gatewayHydrated = true;
    }
    document.getElementById("gateway-detail").textContent = status.gateway.detail || "";
  }
  if (panel === "signalements") {
    if (!SignalMenu.isBusy()) {
      SignalMenu.renderTable(document.getElementById("signal-table"), await MeshOP.api("/api/signalements"), { manage: true });
    }
  }
  if (panel === "fonds") {
    const select = document.getElementById("map-select");
    const current = select.value;
    const activeUrl = MeshOP.readMapView()?.url || "";
    select.innerHTML = "";
    for (const map of status.maps) {
      const option = document.createElement("option");
      option.value = map.url;
      option.textContent = `${map.name} (${Math.max(1, Math.round(map.bytes / 1024 / 1024))} Mo)`;
      select.appendChild(option);
    }
    if (status.maps.length) {
      const pending = mapChoiceDirty && status.maps.some((map) => map.url === current);
      const selected = pending
        ? status.maps.find((map) => map.url === current)
        : status.maps.find((map) => map.url === activeUrl)
          || status.maps.find((map) => map.url === current)
          || status.maps[0];
      select.value = selected.url;
    }
    mapsReady = true;
    paintMapChoice();
    if (status.extract && status.extract.state && status.extract.state !== "idle") {
      document.getElementById("extract-detail").textContent = status.extract.log || status.extract.state;
    }
  }
}

function paintMapChoice(validatedName) {
  const detail = document.getElementById("map-choice-detail");
  const select = document.getElementById("map-select");
  if (!detail || !select || !mapsReady) return;
  const activeUrl = MeshOP.readMapView()?.url || "";
  const active = [...select.options].find((option) => option.value === activeUrl);
  const chosen = select.options[select.selectedIndex];
  if (validatedName) {
    detail.textContent = `Archive en service : ${validatedName}.`;
    return;
  }
  if (mapChoiceDirty && chosen && chosen.value !== activeUrl) {
    detail.textContent = `Archive choisie : ${chosen.textContent}. Validez pour l'afficher.`;
    return;
  }
  detail.textContent = active
    ? `Archive en service : ${active.textContent}.`
    : "Choisissez une archive, puis validez.";
}

mount();
MeshOP.subscribe((message) => {
  if (message.type === "node-scope" && panel === "noeuds") {
    MeshOP.paintScopeToggle(document.getElementById("scope-toggle"));
    renderNodes();
  }
  if (message.type === "team-visibility" && panel === "noeuds") {
    renderNodes();
  }
  if (message.type === "hide-stale" && panel === "noeuds") {
    MeshOP.paintHideStale(document.getElementById("hide-stale-nodes"));
    renderNodes();
  }
  if (message.type === "map-view" && panel === "equipes" && document.getElementById("team-node-visible")?.checked && !teamsFormBusy()) {
    fillTeamNodes();
  }
});
MeshOP.startClock(document.getElementById("clock"));
refresh().catch((error) => {
  document.getElementById("window-detail").textContent = error.message;
});
MeshOP.watchEvents(() => refresh().catch(() => {}));
