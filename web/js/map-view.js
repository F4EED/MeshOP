const MapView = (() => {
  const state = {
    map: null,
    style: null,
    mapUrl: null,
    lockedUrl: null,
    maps: [],
    nodes: [],
    teams: [],
    signalements: [],
    sites: [],
    markers: new Map(),
    followZoom: true,
    switching: false,
  };

  function franceUrl() {
    const bundled = state.maps.find((map) => map.kind === "bundled");
    return bundled ? bundled.url : null;
  }

  function archiveUrl() {
    if (!state.followZoom && state.lockedUrl) return state.lockedUrl;
    return state.mapUrl;
  }

  async function loadStyle(mapUrl) {
    const style = structuredClone(state.style);
    const france = franceUrl();
    const underlay = Boolean(france && mapUrl !== france);
    style.sources.protomaps.url = `pmtiles://${location.origin}${underlay ? france : mapUrl}`;
    if (underlay) {
      style.sources.detail = {
        type: "vector",
        url: `pmtiles://${location.origin}${mapUrl}`,
        attribution: style.sources.protomaps.attribution,
      };
      const overlay = [];
      for (const layer of style.layers) {
        if (layer.source !== "protomaps") continue;
        const copy = structuredClone(layer);
        copy.id = `detail-${layer.id}`;
        copy.source = "detail";
        overlay.push(copy);
      }
      style.layers = style.layers.concat(overlay);
    }
    if (style.glyphs && style.glyphs.startsWith("/")) {
      style.glyphs = `${location.origin}${style.glyphs}`;
    }
    if (typeof style.sprite === "string" && style.sprite.startsWith("/")) {
      style.sprite = `${location.origin}${style.sprite}`;
    }
    return style;
  }

  async function addDepartments() {
    if (!state.map.getSource("departements")) {
      const data = await MeshOP.api("/data/departements.geojson");
      state.map.addSource("departements", { type: "geojson", data });
      state.map.addLayer({
        id: "departements-line",
        type: "line",
        source: "departements",
        paint: { "line-color": "#1b1f24", "line-width": 0.6, "line-opacity": 0.35 },
      });
    }
    renderNodes();
  }

  function rememberView() {
    if (!state.map) return;
    const bounds = state.map.getBounds();
    const center = state.map.getCenter();
    MeshOP.writeMapView({
      url: archiveUrl(),
      zoom: state.map.getZoom(),
      center: [center.lng, center.lat],
      bounds: {
        west: bounds.getWest(),
        south: bounds.getSouth(),
        east: bounds.getEast(),
        north: bounds.getNorth(),
      },
      locked: !state.followZoom,
    });
  }

  async function showMap(mapUrl, bounds) {
    const style = await loadStyle(mapUrl);
    const saved = MeshOP.readMapView();
    if (!state.map) {
      state.map = new maplibregl.Map({
        container: "map",
        style,
        center: saved?.center || [2.4, 46.6],
        zoom: saved?.zoom || 5.2,
      });
      state.map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
      state.map.on("load", () => {
        state.map.resize();
        addDepartments();
      });
      state.map.on("moveend", () => {
        rememberView();
        followBasemap();
      });
      bindCursorReadout();
      if (window.TeamMenu) TeamMenu.bindMap();
      MeshOP.bindTeamHover(document.getElementById("map"), () => state.teams, () => state.nodes);
      state.map.on("zoomend", () => {
        renderNodes();
        followBasemap();
      });
      watchMapSize();
    } else {
      state.map.setStyle(style);
      state.map.once("styledata", () => addDepartments());
    }
    state.mapUrl = mapUrl;
    if (bounds && bounds.west != null && !saved) {
      state.map.fitBounds([[bounds.west, bounds.south], [bounds.east, bounds.north]], { padding: 24, maxZoom: 13 });
    }
    rememberView();
  }

  function nodeLabel(node) {
    const teamName = (node.team_name || "").trim();
    const shortName = (node.short_name || "").trim();
    const longName = (node.long_name || "").trim();
    if (teamName && Number(node.team_size) > 1) {
      return `${teamName} · ${shortName || longName || node.node_id}`;
    }
    if (teamName) return teamName;
    if (longName) return longName;
    return shortName || "•";
  }

  const TEAM_PIN = `<svg viewBox="0 0 24 32" width="22" height="30" aria-hidden="true"><path d="M12 31C12 31 3 19.2 3 12.2 3 6.8 7 3 12 3s9 3.8 9 9.2C21 19.2 12 31 12 31z" fill="currentColor" stroke="#102018" stroke-width="1.2"/><circle cx="9.1" cy="11" r="1.9" fill="#f4f6f8"/><circle cx="14.9" cy="11" r="1.9" fill="#f4f6f8"/><path d="M6.3 16.6c.7-1.9 1.9-2.8 2.8-2.8s2.1.9 2.8 2.8M12.1 16.6c.7-1.9 1.9-2.8 2.8-2.8s2.1.9 2.8 2.8" fill="none" stroke="#f4f6f8" stroke-width="1.4" stroke-linecap="round"/></svg>`;

  function paintMarker(pin, node, level) {
    const kept = [...pin.classList].filter((name) => name.startsWith("maplibregl-"));
    const classes = [...kept, "marker", level];
    pin.replaceChildren();
    if (node.team_id) {
      classes.push("team");
      pin.className = classes.join(" ");
      const icon = document.createElement("span");
      icon.className = "team-pin";
      icon.innerHTML = TEAM_PIN;
      const label = document.createElement("span");
      label.className = "marker-label";
      label.textContent = nodeLabel(node);
      pin.append(icon, label);
    } else {
      pin.className = classes.join(" ");
      pin.textContent = nodeLabel(node);
    }
    pin.dataset.nodeId = node.node_id;
    if (node.team_id) {
      pin.dataset.teamId = String(node.team_id);
      pin.removeAttribute("title");
    } else {
      delete pin.dataset.teamId;
      pin.title = [node.long_name, node.short_name, node.node_id].filter(Boolean).join(" · ");
    }
  }

  function teamHasVisibleFix(teamId) {
    return MeshOP.visibleNodes(state.nodes).some((node) => (
      node.team_id === teamId && node.latitude != null && node.longitude != null
    ));
  }

  function paintSignal(pin, row) {
    const kept = [...pin.classList].filter((name) => name.startsWith("maplibregl-"));
    const gravity = Number(row.gravity) || 0;
    pin.className = [...kept, "marker", "signal", `g${gravity}`].join(" ");
    pin.replaceChildren();
    pin.textContent = row.type || "SIG";
    delete pin.dataset.nodeId;
    delete pin.dataset.teamId;
    pin.dataset.signalId = String(row.id);
    pin.title = typeof SignalMenu !== "undefined"
      ? SignalMenu.markerTitle(row)
      : `${row.family || ""} ${row.type || ""}`.trim();
  }

  function paintTeamPlace(pin, team) {
    const kept = [...pin.classList].filter((name) => name.startsWith("maplibregl-"));
    pin.className = [...kept, "marker", "team", "placed"].join(" ");
    pin.replaceChildren();
    const icon = document.createElement("span");
    icon.className = "team-pin";
    icon.innerHTML = TEAM_PIN;
    const label = document.createElement("span");
    label.className = "marker-label";
    label.textContent = team.name;
    pin.append(icon, label);
    delete pin.dataset.nodeId;
    pin.dataset.teamId = String(team.id);
    pin.removeAttribute("title");
  }

  function placeMarker(key, lng, lat, anchor, paint) {
    let marker = state.markers.get(key);
    if (marker && marker.__anchor !== anchor) {
      marker.remove();
      state.markers.delete(key);
      marker = null;
    }
    if (!marker) {
      const pin = document.createElement("div");
      paint(pin);
      marker = new maplibregl.Marker({ element: pin, anchor }).setLngLat([lng, lat]).addTo(state.map);
      marker.__anchor = anchor;
      state.markers.set(key, marker);
    } else {
      marker.setLngLat([lng, lat]);
      paint(marker.getElement());
    }
  }

  function renderNodes() {
    const seen = new Set();
    for (const node of MeshOP.visibleNodes(state.nodes)) {
      if (!state.map || node.latitude == null || node.longitude == null) continue;
      const [level] = MeshOP.freshness(node.last_heard || node.updated_at);
      seen.add(node.node_id);
      placeMarker(node.node_id, node.longitude, node.latitude, node.team_id ? "bottom" : "center", (pin) => {
        paintMarker(pin, node, level);
      });
    }
    for (const team of state.teams) {
      if (!state.map || team.latitude == null || team.longitude == null) continue;
      if (MeshOP.nodeScope() === "teams" && !MeshOP.teamShown(team.id)) continue;
      if (teamHasVisibleFix(team.id)) continue;
      const key = `team:${team.id}`;
      seen.add(key);
      placeMarker(key, team.longitude, team.latitude, "bottom", (pin) => paintTeamPlace(pin, team));
    }
    for (const row of state.signalements) {
      if (row.active === false || row.active === 0) continue;
      if (!state.map || row.latitude == null || row.longitude == null) continue;
      const key = `sig:${row.id}`;
      seen.add(key);
      placeMarker(key, row.longitude, row.latitude, "center", (pin) => paintSignal(pin, row));
    }
    for (const row of state.sites) {
      if (row.statut === "FERME") continue;
      if (!state.map || row.latitude == null || row.longitude == null) continue;
      const key = `site:${row.id}`;
      seen.add(key);
      placeMarker(key, row.longitude, row.latitude, "bottom", (pin) => {
        const kept = [...pin.classList].filter((name) => name.startsWith("maplibregl-"));
        pin.className = [...kept, "marker", "site"].join(" ");
        pin.replaceChildren();
        const label = document.createElement("span");
        label.className = "marker-label";
        label.textContent = row.nom;
        pin.append(label);
        pin.title = `${row.type_site} · ${row.nom}`;
      });
    }
    for (const [id, marker] of state.markers) {
      if (!seen.has(id)) {
        marker.remove();
        state.markers.delete(id);
      }
    }
  }

  function paintCursor(lat, lon) {
    const target = document.getElementById("cursor-pos");
    if (!target || typeof MeshGeo === "undefined") return;
    const pos = MeshGeo.formatCursor(lat, lon);
    const [latDms, lonDms] = pos.dms.split("  ");
    target.innerHTML = [
      `<div>DMS ${MeshOP.escapeHtml(latDms)}</div>`,
      `<div>DMS ${MeshOP.escapeHtml(lonDms || "")}</div>`,
      `<div>Décimal ${MeshOP.escapeHtml(pos.decimal)}</div>`,
      `<div>UTM ${MeshOP.escapeHtml(pos.utm)}</div>`,
      `<div>Locator ${MeshOP.escapeHtml(pos.locator)}</div>`,
      `<div>DFCI ${MeshOP.escapeHtml(pos.dfci)}</div>`,
    ].join("");
  }

  function bindCursorReadout() {
    const container = document.getElementById("map");
    const target = document.getElementById("cursor-pos");
    if (!container || !target || !state.map || container.dataset.meshopCursor === "1") return;
    container.dataset.meshopCursor = "1";
    container.addEventListener("mousemove", (event) => {
      const rect = container.getBoundingClientRect();
      const lngLat = state.map.unproject([event.clientX - rect.left, event.clientY - rect.top]);
      paintCursor(lngLat.lat, lngLat.lng);
    });
    container.addEventListener("mouseleave", () => {
      target.textContent = "Survolez la carte";
    });
  }

  function watchMapSize() {
    const container = document.getElementById("map");
    if (!container || container.dataset.meshopResize === "1") return;
    container.dataset.meshopResize = "1";
    const observer = new ResizeObserver(() => {
      if (state.map) state.map.resize();
    });
    observer.observe(container);
  }

  async function boot() {
    const protocol = new pmtiles.Protocol();
    maplibregl.addProtocol("pmtiles", protocol.tile);
    state.style = await MeshOP.api("/style.json");
  }

  function covers(bounds, center) {
    return Boolean(
      bounds
      && center.lng >= bounds.west
      && center.lng <= bounds.east
      && center.lat >= bounds.south
      && center.lat <= bounds.north,
    );
  }

  function preferredMap() {
    if (!state.map || !state.maps.length) return null;
    const zoom = state.map.getZoom();
    const center = state.map.getCenter();
    const detailed = state.maps.filter((map) => map.kind === "local" && covers(map.bounds, center));
    if (!state.followZoom) {
      const locked = state.maps.find((map) => map.url === (state.lockedUrl || state.mapUrl)) || state.maps[0];
      if (locked && locked.kind === "local" && locked.bounds && zoom >= 9 && !covers(locked.bounds, center)) {
        const covering = state.maps.filter((map) => map.kind === "local" && covers(map.bounds, center));
        if (covering.length) return covering[covering.length - 1];
        return state.maps.find((map) => map.kind === "bundled") || locked;
      }
      return locked;
    }
    if (zoom >= 9 && detailed.length) {
      return detailed[detailed.length - 1];
    }
    return state.maps.find((map) => map.kind === "bundled") || state.maps[0];
  }

  async function followBasemap() {
    if (state.switching) return;
    const selected = preferredMap();
    if (!selected || selected.url === state.mapUrl) return;
    const view = {
      center: state.map.getCenter(),
      zoom: state.map.getZoom(),
    };
    state.switching = true;
    try {
      await showMap(selected.url, selected.bounds);
      state.map.jumpTo({ center: [view.center.lng, view.center.lat], zoom: view.zoom });
    } finally {
      state.switching = false;
    }
  }

  async function syncMaps(status) {
    state.maps = status.maps || [];
    if (!state.maps.length) return;
    if (!state.map) {
      const saved = MeshOP.readMapView();
      const savedMap = saved?.url ? state.maps.find((map) => map.url === saved.url) : null;
      if (savedMap && saved.locked) {
        state.followZoom = false;
        state.lockedUrl = savedMap.url;
      }
      const selected = savedMap || state.maps.find((map) => map.kind === "bundled") || state.maps[0];
      await showMap(selected.url, selected.bounds);
      return;
    }
    await followBasemap();
  }

  function basemapDetail() {
    if (!state.map) return "Carte en cours de chargement";
    const current = state.maps.find((map) => map.url === state.mapUrl);
    const locked = state.maps.find((map) => map.url === state.lockedUrl);
    const zoom = state.map.getZoom().toFixed(1);
    const name = current ? current.name : "fond inconnu";
    if (locked && current && locked.url !== current.url) {
      return `${locked.name} hors zone, ${name}, zoom ${zoom}`;
    }
    if (current && current.kind === "local" && current.bounds && !covers(current.bounds, state.map.getCenter())) {
      return `${name}, zoom ${zoom} : hors archive, fond France légère`;
    }
    if (current && current.kind === "bundled" && state.map.getZoom() > (current.maxzoom || 8)) {
      return `${name}, zoom ${zoom} : fond léger limité au zoom ${current.maxzoom || 8}`;
    }
    return `${name}, zoom ${zoom}`;
  }

  function setNodes(nodes) {
    state.nodes = nodes;
    renderNodes();
  }

  function setTeams(teams) {
    state.teams = teams || [];
    renderNodes();
  }

  function setSignalements(signalements) {
    state.signalements = signalements || [];
    renderNodes();
  }

  function setSites(sites) {
    state.sites = sites || [];
    renderNodes();
  }

  function refreshNodes() {
    renderNodes();
  }

  function currentBounds() {
    if (state.map) {
      const bounds = state.map.getBounds();
      return {
        west: bounds.getWest(),
        south: bounds.getSouth(),
        east: bounds.getEast(),
        north: bounds.getNorth(),
      };
    }
    return MeshOP.readMapView()?.bounds || null;
  }

  return { boot, syncMaps, setNodes, setTeams, setSignalements, setSites, refreshNodes, showMap, currentBounds, basemapDetail, state };
})();
