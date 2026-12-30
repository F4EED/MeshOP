const MeshOP = (() => {
  const CHANNEL = "meshop-cop";
  const VIEW_KEY = "meshop.mapView";
  const DETACHED_KEY = "meshop.mapDetached";
  const SCOPE_KEY = "meshop.nodeScope";
  const HIDDEN_TEAMS_KEY = "meshop.hiddenTeams";
  const HIDE_STALE_KEY = "meshop.hideStaleNodes";
  const TEAM_STATUSES = ["disponible", "en route", "sur zone", "besoin d'aide", "intervention"];
  const WINDOWS = {
    carte: { url: "/carte", name: "meshop-carte", features: "popup=yes,width=1440,height=900" },
    noeuds: { url: "/fenetre/noeuds", name: "meshop-noeuds", features: "popup=yes,width=720,height=780" },
    equipes: { url: "/fenetre/equipes", name: "meshop-equipes", features: "popup=yes,width=760,height=780" },
    messages: { url: "/fenetre/messages", name: "meshop-messages", features: "popup=yes,width=560,height=720" },
    activations: { url: "/fenetre/activations", name: "meshop-activations", features: "popup=yes,width=1100,height=820" },
    journal: { url: "/fenetre/journal", name: "meshop-journal", features: "popup=yes,width=640,height=720" },
    courante: { url: "/fenetre/courante", name: "meshop-courante", features: "popup=yes,width=1100,height=820" },
    passerelle: { url: "/fenetre/passerelle", name: "meshop-passerelle", features: "popup=yes,width=480,height=640" },
    fonds: { url: "/fenetre/fonds", name: "meshop-fonds", features: "popup=yes,width=480,height=560" },
    signalements: { url: "/fenetre/signalements", name: "meshop-signalements", features: "popup=yes,width=860,height=720" },
    structure: { url: "/fenetre/structure", name: "meshop-structure", features: "popup=yes,width=820,height=860" },
    terrain: { url: "/terrain", name: "meshop-terrain", features: "popup=yes,width=1280,height=860" },
    settings: { url: "/settings", name: "meshop-settings", features: "popup=yes,width=980,height=820" },
  };

  const channel = "BroadcastChannel" in window ? new BroadcastChannel(CHANNEL) : null;

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[char]));
  }

  function freshness(iso) {
    if (!iso) return ["stale", "jamais entendu"];
    const age = (Date.now() - Date.parse(iso)) / 1000;
    if (age < 120) return ["fresh", "frais"];
    if (age < 900) return ["late", "en retard"];
    return ["stale", "périmé"];
  }

  function formatWhen(iso) {
    if (!iso) return "—";
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return iso;
    return date.toLocaleString("fr-FR", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    });
  }

  function setLamp(el, text, level) {
    if (!el) return;
    el.textContent = text;
    el.className = `lamp ${level || ""}`.trim();
  }

  function startClock(el) {
    if (!el) return;
    const tick = () => {
      el.textContent = new Date().toLocaleString("fr-FR", { hour12: false });
    };
    tick();
    setInterval(tick, 1000);
  }

  async function api(path, options) {
    const response = await fetch(path, options);
    const data = await response.json().catch(() => ({}));
    if (response.status === 401) {
      location.href = "/login";
      throw new Error("Authentification requise");
    }
    if (!response.ok) {
      throw new Error(data.detail || `Erreur ${response.status}`);
    }
    return data;
  }

  function openWindow(key) {
    const spec = WINDOWS[key];
    if (!spec) return null;
    const opened = window.open(spec.url, spec.name, spec.features);
    if (!opened) {
      window.alert("Le navigateur a bloqué l'ouverture de la fenêtre. Autorisez les fenêtres surgissantes pour MeshOP.");
      return null;
    }
    opened.focus();
    return opened;
  }

  function publish(message) {
    if (channel) channel.postMessage(message);
  }

  function subscribe(handler) {
    if (!channel) return;
    channel.addEventListener("message", (event) => handler(event.data || {}));
  }

  function readMapView() {
    try {
      return JSON.parse(localStorage.getItem(VIEW_KEY) || "null");
    } catch {
      return null;
    }
  }

  function writeMapView(view) {
    localStorage.setItem(VIEW_KEY, JSON.stringify(view));
    publish({ type: "map-view", view });
  }

  function nodeScope() {
    return localStorage.getItem(SCOPE_KEY) === "teams" ? "teams" : "all";
  }

  function setNodeScope(scope) {
    localStorage.setItem(SCOPE_KEY, scope === "teams" ? "teams" : "all");
    publish({ type: "node-scope", scope: nodeScope() });
  }

  function hiddenTeamIds() {
    try {
      const raw = JSON.parse(localStorage.getItem(HIDDEN_TEAMS_KEY) || "[]");
      return new Set((Array.isArray(raw) ? raw : []).map(Number).filter((id) => Number.isFinite(id)));
    } catch {
      return new Set();
    }
  }

  function teamShown(teamId) {
    return !hiddenTeamIds().has(Number(teamId));
  }

  function setTeamShown(teamId, shown) {
    const id = Number(teamId);
    if (!Number.isFinite(id)) return;
    const hidden = hiddenTeamIds();
    if (shown) hidden.delete(id);
    else hidden.add(id);
    localStorage.setItem(HIDDEN_TEAMS_KEY, JSON.stringify([...hidden]));
    publish({ type: "team-visibility", teamId: id, shown: Boolean(shown) });
  }

  function teamVisibilityButton(team) {
    const shown = teamShown(team.id);
    const label = shown ? "Affichée" : "Masquée";
    const title = shown ? "Masquer cette équipe sur la carte" : "Afficher cette équipe sur la carte";
    return `<button type="button" class="team-visibility${shown ? " active" : ""}" data-team-visibility="${team.id}" aria-pressed="${shown ? "true" : "false"}" title="${title}">${label}</button>`;
  }

  function bindTeamVisibility(root, onChange) {
    if (!root || root.dataset.teamVisibilityBound === "1") return;
    root.dataset.teamVisibilityBound = "1";
    root.addEventListener("click", (event) => {
      const button = event.target.closest("[data-team-visibility]");
      if (!button) return;
      const id = Number(button.dataset.teamVisibility);
      setTeamShown(id, !teamShown(id));
      if (onChange) onChange();
    });
  }

  function hideStaleNodes() {
    return localStorage.getItem(HIDE_STALE_KEY) === "1";
  }

  function setHideStaleNodes(hide) {
    localStorage.setItem(HIDE_STALE_KEY, hide ? "1" : "0");
    publish({ type: "hide-stale", hide: Boolean(hide) });
  }

  function nodeIsStale(node) {
    return freshness(node.last_heard || node.updated_at)[0] === "stale";
  }

  function teamIsStale(team) {
    return freshness(team.last_heard)[0] === "stale";
  }

  function bindHideStale(checkbox, onChange) {
    if (!checkbox) return;
    checkbox.checked = hideStaleNodes();
    checkbox.addEventListener("change", () => {
      setHideStaleNodes(checkbox.checked);
      if (onChange) onChange();
    });
  }

  function paintHideStale(checkbox) {
    if (checkbox) checkbox.checked = hideStaleNodes();
  }

  function visibleNodes(nodes) {
    if (nodeScope() !== "teams") return nodes;
    return nodes.filter((node) => node.team_id && teamShown(node.team_id));
  }

  function paintScopeToggle(root) {
    if (!root) return;
    const scope = nodeScope();
    root.querySelectorAll("[data-scope]").forEach((button) => {
      const active = button.dataset.scope === scope;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }

  function bindScopeToggle(root, onChange) {
    if (!root) return;
    root.addEventListener("click", (event) => {
      const button = event.target.closest("[data-scope]");
      if (!button) return;
      setNodeScope(button.dataset.scope);
      paintScopeToggle(root);
      if (onChange) onChange();
    });
    paintScopeToggle(root);
  }

  function mapDetached() {
    return localStorage.getItem(DETACHED_KEY) === "1";
  }

  function setMapDetached(detached) {
    localStorage.setItem(DETACHED_KEY, detached ? "1" : "0");
    publish({ type: "map-detached", detached });
  }

  function memberLabel(node) {
    const shortName = (node.short_name || "").trim();
    const longName = (node.long_name || "").trim();
    if (shortName && longName && longName !== shortName) return `${shortName} · ${longName}`;
    return shortName || longName || node.node_id || "";
  }

  function teamComposition(team) {
    const members = team.nodes || [];
    const lines = members.length
      ? members.map((node) => `<li>${escapeHtml(memberLabel(node))}</li>`).join("")
      : "<li>sans balise</li>";
    return `<strong>${escapeHtml(team.name || "Équipe")}</strong><div>${escapeHtml(team.status || "")}</div><ul>${lines}</ul>`;
  }

  function bindTeamHover(root, getTeams, getNodes) {
    if (!root || root.dataset.meshopTeamTip === "1") return;
    root.dataset.meshopTeamTip = "1";
    let tip = null;
    let timer = null;
    let activeId = null;

    function hide() {
      if (timer) clearTimeout(timer);
      timer = null;
      activeId = null;
      if (tip) {
        tip.remove();
        tip = null;
      }
    }

    function resolve(teamId) {
      const teams = getTeams ? getTeams() : [];
      const found = teams.find((team) => String(team.id) === String(teamId));
      if (found) return found;
      const nodes = (getNodes ? getNodes() : []).filter((node) => String(node.team_id) === String(teamId));
      if (!nodes.length) return null;
      return {
        id: teamId,
        name: nodes[0].team_name,
        status: nodes[0].team_status,
        nodes,
      };
    }

    function place(x, y) {
      if (!tip) return;
      const rect = tip.getBoundingClientRect();
      const left = Math.min(Math.max(8, x + 14), window.innerWidth - rect.width - 8);
      const top = Math.min(Math.max(8, y + 14), window.innerHeight - rect.height - 8);
      tip.style.left = `${left}px`;
      tip.style.top = `${top}px`;
    }

    function show(team, x, y) {
      hide();
      activeId = String(team.id);
      tip = document.createElement("div");
      tip.className = "team-tip";
      tip.setAttribute("role", "tooltip");
      tip.innerHTML = teamComposition(team);
      document.body.appendChild(tip);
      place(x, y);
      timer = setTimeout(hide, 4000);
    }

    root.addEventListener("mouseover", (event) => {
      const host = event.target.closest(".marker.team, tr[data-team-id]");
      if (!host || !root.contains(host)) return;
      const teamId = host.dataset.teamId;
      if (!teamId || activeId === String(teamId)) return;
      const team = resolve(teamId);
      if (!team) return;
      show(team, event.clientX, event.clientY);
    });
    root.addEventListener("mouseout", (event) => {
      const host = event.target.closest(".marker.team, tr[data-team-id]");
      if (!host || !root.contains(host)) return;
      const next = event.relatedTarget && event.relatedTarget.closest
        ? event.relatedTarget.closest(".marker.team, tr[data-team-id]")
        : null;
      if (next === host) return;
      if (activeId && String(host.dataset.teamId) === activeId) hide();
    });
    root.addEventListener("click", (event) => {
      const host = event.target.closest(".marker.team, tr[data-team-id]");
      if (!host || !root.contains(host)) return;
      const team = resolve(host.dataset.teamId);
      if (!team) return;
      show(team, event.clientX, event.clientY);
    });
    root.addEventListener("contextmenu", hide);
  }

  function watchEvents(onChange) {
    const events = new EventSource("/api/events");
    events.onmessage = () => onChange();
    setInterval(() => onChange(), 15000);
    return events;
  }

  async function paintStatus(status) {
    const usb = status.gateway.link === "usb" || status.config.gateway_link === "usb";
    setLamp(
      document.getElementById("gateway-status"),
      status.gateway.state === "connected"
        ? (usb ? "Nœud USB connecté" : "M7 connecté")
        : (usb ? "Nœud USB hors liaison" : "M7 hors liaison"),
      status.gateway.state === "connected" ? "ok" : status.gateway.state === "error" ? "bad" : "warn",
    );
    setLamp(
      document.getElementById("map-status"),
      status.maps.length ? "Carte locale" : "Fond absent",
      status.maps.length ? "ok" : "bad",
    );
    if (status.broker) {
      setLamp(
        document.getElementById("broker-status"),
        status.broker.state === "up" ? "Broker prêt" : "Broker arrêté",
        status.broker.state === "up" ? "ok" : "bad",
      );
    }
    const operation = document.getElementById("operation-label");
    if (operation) {
      operation.textContent = status.config.operation_name || "Dispositif non nommé";
    }
    document.querySelectorAll(".app-version").forEach((element) => {
      element.textContent = status.version ? `MeshOP ${status.version}` : "MeshOP";
    });
    const exercice = document.getElementById("exercice-banner");
    if (exercice) {
      const current = status.operation || {};
      exercice.hidden = current.type_operation !== "EXERCICE";
    }
    return status;
  }

  return {
    api,
    escapeHtml,
    freshness,
    formatWhen,
    setLamp,
    startClock,
    openWindow,
    publish,
    subscribe,
    readMapView,
    writeMapView,
    mapDetached,
    setMapDetached,
    nodeScope,
    setNodeScope,
    hideStaleNodes,
    setHideStaleNodes,
    nodeIsStale,
    teamIsStale,
    bindHideStale,
    paintHideStale,
    teamShown,
    setTeamShown,
    teamVisibilityButton,
    bindTeamVisibility,
    bindTeamHover,
    visibleNodes,
    paintScopeToggle,
    bindScopeToggle,
    teamStatuses: TEAM_STATUSES,
    watchEvents,
    paintStatus,
  };
})();
