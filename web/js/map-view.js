const MapView = (() => {
  const state = {
    map: null,
    style: null,
    mapUrl: null,
    nodes: [],
    markers: new Map(),
  };

  async function loadStyle(mapUrl) {
    const style = structuredClone(state.style);
    style.sources.protomaps.url = `pmtiles://${location.origin}${mapUrl}`;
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
      url: state.mapUrl,
      zoom: state.map.getZoom(),
      center: [center.lng, center.lat],
      bounds: {
        west: bounds.getWest(),
        south: bounds.getSouth(),
        east: bounds.getEast(),
        north: bounds.getNorth(),
      },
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
      state.map.on("load", () => addDepartments());
      state.map.on("moveend", rememberView);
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

  function renderNodes() {
    const seen = new Set();
    for (const node of state.nodes) {
      if (!state.map || node.latitude == null || node.longitude == null) continue;
      const [level] = MeshOP.freshness(node.last_heard || node.updated_at);
      seen.add(node.node_id);
      let marker = state.markers.get(node.node_id);
      if (!marker) {
        const pin = document.createElement("div");
        pin.className = `marker ${level}`;
        pin.textContent = node.short_name || "•";
        pin.title = node.long_name || node.node_id;
        marker = new maplibregl.Marker({ element: pin }).setLngLat([node.longitude, node.latitude]).addTo(state.map);
        state.markers.set(node.node_id, marker);
      } else {
        marker.setLngLat([node.longitude, node.latitude]);
        marker.getElement().className = `marker ${level}`;
        marker.getElement().textContent = node.short_name || "•";
      }
    }
    for (const [id, marker] of state.markers) {
      if (!seen.has(id)) {
        marker.remove();
        state.markers.delete(id);
      }
    }
  }

  async function boot() {
    const protocol = new pmtiles.Protocol();
    maplibregl.addProtocol("pmtiles", protocol.tile);
    state.style = await MeshOP.api("/style.json");
  }

  async function syncMaps(status) {
    if (!status.maps.length) return;
    const selected = status.maps.find((map) => map.url === state.mapUrl) || status.maps[status.maps.length - 1];
    if (!state.map || state.mapUrl !== selected.url) {
      await showMap(selected.url, selected.bounds);
    }
  }

  function setNodes(nodes) {
    state.nodes = nodes;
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

  return { boot, syncMaps, setNodes, showMap, currentBounds, state };
})();
