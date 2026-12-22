const TeamMenu = (() => {
  let menu = null;
  let dialog = null;

  function nodeName(node) {
    const shortName = (node.short_name || "").trim();
    const longName = (node.long_name || "").trim();
    if (shortName && longName && longName !== shortName) return `${shortName} · ${longName}`;
    return shortName || longName || node.node_id;
  }

  function nodeMatches(node, query) {
    if (!query) return true;
    const hay = `${node.short_name || ""} ${node.long_name || ""} ${node.node_id || ""}`.toLowerCase();
    return hay.includes(query);
  }

  function nodeOnMap(node, bounds) {
    if (!bounds || node.latitude == null || node.longitude == null) return false;
    const lng = Number(node.longitude);
    const lat = Number(node.latitude);
    return lng >= bounds.west && lng <= bounds.east && lat >= bounds.south && lat <= bounds.north;
  }

  function closeMenu() {
    if (menu) {
      menu.remove();
      menu = null;
    }
  }

  function closeDialog() {
    if (dialog) {
      dialog.remove();
      dialog = null;
    }
  }

  function place(element, x, y) {
    element.style.left = "0px";
    element.style.top = "0px";
    const rect = element.getBoundingClientRect();
    const left = Math.min(Math.max(8, x), window.innerWidth - rect.width - 8);
    const top = Math.min(Math.max(8, y), window.innerHeight - rect.height - 8);
    element.style.left = `${left}px`;
    element.style.top = `${top}px`;
  }

  async function refreshMap() {
    if (typeof MapView === "undefined" || !MapView.state.map) return;
    const [nodes, teams, signalements] = await Promise.all([
      MeshOP.api("/api/nodes"),
      MeshOP.api("/api/teams"),
      MeshOP.api("/api/signalements"),
    ]);
    MapView.setNodes(nodes);
    MapView.setTeams(teams);
    MapView.setSignalements(signalements);
  }

  function mapPosition(event) {
    if (typeof MapView === "undefined" || !MapView.state.map) return null;
    const container = document.getElementById("map");
    if (!container || !container.contains(event.target)) return null;
    const rect = container.getBoundingClientRect();
    const lngLat = MapView.state.map.unproject([event.clientX - rect.left, event.clientY - rect.top]);
    if (!Number.isFinite(lngLat.lat) || !Number.isFinite(lngLat.lng)) return null;
    return { latitude: lngLat.lat, longitude: lngLat.lng };
  }

  function positionLabel(latitude, longitude) {
    if (latitude == null || longitude == null) return "";
    if (typeof MeshGeo === "undefined") {
      return `${Number(latitude).toFixed(5)}, ${Number(longitude).toFixed(5)}`;
    }
    const pos = MeshGeo.formatCursor(Number(latitude), Number(longitude));
    return `${pos.decimal} · DFCI ${pos.dfci} · ${pos.locator}`;
  }

  function statusOptions(selected) {
    return MeshOP.teamStatuses.map((status) => `<option value="${MeshOP.escapeHtml(status)}"${status === selected ? " selected" : ""}>${MeshOP.escapeHtml(status)}</option>`).join("");
  }

  function fillNodes(team) {
    const select = dialog.querySelector("#ctx-team-node");
    const current = new Set([...select.selectedOptions].map((option) => option.value));
    const query = (dialog.querySelector("#ctx-team-search").value || "").trim().toLowerCase();
    const visibleOnly = dialog.querySelector("#ctx-team-visible").checked;
    const bounds = MeshOP.readMapView()?.bounds || null;
    const nodes = dialog._nodes || [];
    const teams = dialog._teams || [];
    const assigned = new Set(teams.flatMap((item) => item.node_ids || []));
    const own = new Set(team?.node_ids || []);
    select.innerHTML = "";
    let shown = 0;
    for (const node of nodes) {
      const taken = assigned.has(node.node_id) && !own.has(node.node_id);
      if (taken && !current.has(node.node_id)) continue;
      if (!current.has(node.node_id) && !nodeMatches(node, query)) continue;
      if (!current.has(node.node_id) && visibleOnly && !nodeOnMap(node, bounds)) continue;
      const option = document.createElement("option");
      option.value = node.node_id;
      option.textContent = nodeName(node);
      option.selected = current.has(node.node_id);
      select.appendChild(option);
      shown += 1;
    }
    const detail = dialog.querySelector("#ctx-team-node-detail");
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

  async function openDialog(mode, teamId, nodeId, position) {
    closeMenu();
    closeDialog();
    const [nodes, teams] = await Promise.all([MeshOP.api("/api/nodes"), MeshOP.api("/api/teams")]);
    const team = mode === "edit" ? teams.find((item) => String(item.id) === String(teamId)) : null;
    if (mode === "edit" && !team) return;
    const readPosition = mode === "create" ? position : null;
    const shownPosition = readPosition || (team && team.latitude != null && team.longitude != null
      ? { latitude: team.latitude, longitude: team.longitude }
      : null);
    const clicked = nodeId ? nodes.find((node) => node.node_id === nodeId) : null;
    const preselect = new Set();
    if (team) {
      (team.node_ids || []).forEach((id) => preselect.add(id));
    } else if (clicked && !clicked.team_id) {
      preselect.add(clicked.node_id);
    }
    dialog = document.createElement("div");
    dialog.className = "team-dialog-backdrop";
    dialog._nodes = nodes;
    dialog._teams = teams;
    dialog.innerHTML = `<form class="team-dialog" id="ctx-team-form">
      <h2>${team ? `Modifier ${MeshOP.escapeHtml(team.name)}` : "Nouvelle équipe"}</h2>
      <div class="team-form">
        <label>Nom de l'équipe
          <input id="ctx-team-name" type="text" maxlength="40" required value="${team ? MeshOP.escapeHtml(team.name) : ""}">
        </label>
        <label>Statut
          <select id="ctx-team-status">${statusOptions(team ? team.status : "disponible")}</select>
        </label>
        <p class="beacon-field help" id="ctx-team-position">${shownPosition
          ? `Position ${team ? "de l'équipe" : "lue"} : ${MeshOP.escapeHtml(positionLabel(shownPosition.latitude, shownPosition.longitude))}`
          : (team ? "Aucune position d'équipe enregistrée." : "Aucune position lue. Un clic droit sur la carte enregistre la position de l'équipe.")}</p>
        <label class="beacon-field">Balises
          <input id="ctx-team-search" type="search" placeholder="Rechercher un nom court ou un nom long" autocomplete="off">
          <span class="check"><input id="ctx-team-visible" type="checkbox"> Uniquement les nœuds visibles sur la carte</span>
          <select id="ctx-team-node" size="8" multiple></select>
          <span id="ctx-team-node-detail" class="help"></span>
        </label>
        <p id="ctx-team-detail" class="help"></p>
        <div class="form-actions">
          <button class="primary" type="submit">${team ? "Enregistrer" : "Constituer l'équipe"}</button>
          <button type="button" data-close>Annuler</button>
        </div>
      </div>
    </form>`;
    document.body.appendChild(dialog);
    const select = dialog.querySelector("#ctx-team-node");
    fillNodes(team);
    [...select.options].forEach((option) => {
      option.selected = preselect.has(option.value);
    });
    if (preselect.size) fillNodes(team);
    [...select.options].forEach((option) => {
      option.selected = preselect.has(option.value);
    });
    dialog.querySelector("#ctx-team-search").addEventListener("input", () => fillNodes(team));
    dialog.querySelector("#ctx-team-visible").addEventListener("change", () => fillNodes(team));
    dialog.querySelector("[data-close]").addEventListener("click", closeDialog);
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) closeDialog();
    });
    dialog.querySelector("#ctx-team-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const detail = dialog.querySelector("#ctx-team-detail");
      const nodeIds = [...dialog.querySelector("#ctx-team-node").selectedOptions].map((option) => option.value);
      try {
        await MeshOP.api(team ? `/api/teams/${team.id}` : "/api/teams", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: dialog.querySelector("#ctx-team-name").value,
            status: dialog.querySelector("#ctx-team-status").value,
            node_ids: nodeIds,
            latitude: readPosition ? readPosition.latitude : undefined,
            longitude: readPosition ? readPosition.longitude : undefined,
          }),
        });
        closeDialog();
        await refreshMap();
      } catch (error) {
        detail.textContent = error.message;
      }
    });
    dialog.querySelector("#ctx-team-name").focus();
  }

  async function openMenu(x, y, context) {
    closeMenu();
    const teams = await MeshOP.api("/api/teams");
    const team = context.teamId ? teams.find((item) => String(item.id) === String(context.teamId)) : null;
    menu = document.createElement("div");
    menu.className = "map-menu";
    menu.setAttribute("role", "menu");
    const items = [];
    if (team) {
      items.push(`<button type="button" role="menuitem" data-edit="${team.id}">Modifier l'équipe ${MeshOP.escapeHtml(team.name)}</button>`);
    }
    items.push(`<button type="button" role="menuitem" data-create>Nouvelle équipe</button>`);
    if (context.position && window.SignalMenu) {
      items.push(`<button type="button" role="menuitem" data-signal>Nouveau signalement</button>`);
    }
    const others = teams.filter((item) => !team || item.id !== team.id);
    if (others.length) {
      items.push(`<div class="menu-sep"></div>`);
      items.push(`<button type="button" role="menuitem" data-toggle-teams>Modifier une équipe</button>`);
      items.push(`<div class="menu-sub" hidden>${others.map((item) => `<button type="button" role="menuitem" data-edit="${item.id}">${MeshOP.escapeHtml(item.name)}</button>`).join("")}</div>`);
    }
    menu.innerHTML = items.join("");
    document.body.appendChild(menu);
    place(menu, x, y);
    menu.addEventListener("click", (event) => {
      const create = event.target.closest("[data-create]");
      const signal = event.target.closest("[data-signal]");
      const edit = event.target.closest("[data-edit]");
      const toggle = event.target.closest("[data-toggle-teams]");
      if (signal) {
        closeMenu();
        SignalMenu.openDialog(context.position, window.MESHOP_SIGNAL_ORIGIN || "poste").catch(() => {});
        return;
      }
      if (create) {
        openDialog("create", null, context.nodeId || null, context.position || null).catch(() => {});
        return;
      }
      if (edit) {
        openDialog("edit", edit.dataset.edit, null).catch(() => {});
        return;
      }
      if (toggle) {
        const sub = menu.querySelector(".menu-sub");
        sub.hidden = !sub.hidden;
        place(menu, x, y);
      }
    });
  }

  function openSignalMenu(x, y, signalId) {
    closeMenu();
    menu = document.createElement("div");
    menu.className = "map-menu";
    menu.setAttribute("role", "menu");
    menu.innerHTML = `<div class="menu-title">Signalement ${MeshOP.escapeHtml(String(signalId))}</div>
      <button type="button" role="menuitem" data-disable-signal="${MeshOP.escapeHtml(String(signalId))}" data-reason="faux">Désactiver · faux</button>
      <button type="button" role="menuitem" data-disable-signal="${MeshOP.escapeHtml(String(signalId))}" data-reason="obsolete">Désactiver · obsolète</button>
      <button type="button" role="menuitem" data-disable-signal="${MeshOP.escapeHtml(String(signalId))}" data-reason="autre">Désactiver · autre</button>`;
    document.body.appendChild(menu);
    place(menu, x, y);
    menu.addEventListener("click", async (event) => {
      const button = event.target.closest("[data-disable-signal]");
      if (!button || !window.SignalMenu) return;
      const id = Number(button.dataset.disableSignal);
      const reason = button.dataset.reason || "autre";
      closeMenu();
      if (!window.confirm(`Désactiver le signalement ${id} et envoyer la suppression sur le canal MeshOP ?`)) {
        return;
      }
      try {
        const saved = await SignalMenu.disable(id, reason);
        if (saved.radio_error) {
          window.alert(`Signalement désactivé sur MeshOP. Suppression radio : ${saved.radio_error}`);
        }
        await refreshMap();
      } catch (error) {
        window.alert(error.message);
      }
    });
  }

  function contextFromTarget(target) {
    const marker = target.closest?.(".marker");
    if (marker?.dataset.signalId) {
      return { nodeId: null, teamId: null, signalId: marker.dataset.signalId };
    }
    if (marker?.dataset.teamId && !marker.dataset.nodeId) {
      return { nodeId: null, teamId: marker.dataset.teamId };
    }
    if (marker?.dataset.nodeId && typeof MapView !== "undefined") {
      const node = MapView.state.nodes.find((item) => item.node_id === marker.dataset.nodeId);
      return { nodeId: marker.dataset.nodeId, teamId: node?.team_id || null };
    }
    const row = target.closest?.("tr");
    if (row?.dataset.teamId || row?.dataset.nodeId) {
      return { nodeId: row.dataset.nodeId || null, teamId: row.dataset.teamId || null };
    }
    return { nodeId: null, teamId: null };
  }

  function onContextMenu(event) {
    if (event.target.closest(".team-dialog, .team-dialog-backdrop, .map-menu")) return;
    event.preventDefault();
    closeMenu();
    const context = contextFromTarget(event.target);
    context.position = mapPosition(event);
    if (context.signalId) {
      openSignalMenu(event.clientX, event.clientY, context.signalId);
      return;
    }
    openMenu(event.clientX, event.clientY, context).catch(() => {});
  }

  function bindMap() {
    const container = document.getElementById("map");
    if (!container || container.dataset.meshopTeamMenu === "1") return;
    container.dataset.meshopTeamMenu = "1";
    container.addEventListener("contextmenu", onContextMenu);
  }

  function bindSituation(root) {
    if (!root || root.dataset.meshopTeamMenu === "1") return;
    root.dataset.meshopTeamMenu = "1";
    root.addEventListener("contextmenu", onContextMenu);
  }

  document.addEventListener("pointerdown", (event) => {
    if (menu && !menu.contains(event.target)) closeMenu();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    closeMenu();
    closeDialog();
  });

  return { bindMap, bindSituation, openDialog };
})();
window.TeamMenu = TeamMenu;
