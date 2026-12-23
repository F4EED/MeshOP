window.MESHOP_SIGNAL_ORIGIN = "terrain";

async function refresh() {
  const status = await MeshOP.api("/api/status");
  await MeshOP.paintStatus(status);
  await MapView.syncMaps(status);
  MapView.setNodes(await MeshOP.api("/api/nodes"));
  MapView.setTeams(await MeshOP.api("/api/teams"));
  const signalements = await MeshOP.api("/api/signalements");
  MapView.setSignalements(signalements);
  MapView.setSites(await MeshOP.api("/api/sites"));
  SignalMenu.renderTable(document.getElementById("signal-table"), signalements);
  const operation = status.config.operation_name ? `Terminal : ${status.config.operation_name}` : "Terminal équipe";
  document.getElementById("map-detail").textContent = `${operation} · ${MapView.basemapDetail()}`;
}

MeshOP.startClock(document.getElementById("clock"));
MeshOP.bindScopeToggle(document.getElementById("scope-toggle"), () => {
  if (MapView.state.map) MapView.refreshNodes();
});
MeshOP.subscribe(async (message) => {
  if (message.type === "map-select" && message.url) {
    MapView.state.followZoom = false;
    MapView.state.lockedUrl = message.url;
    await MapView.showMap(message.url);
  }
  if (message.type === "node-scope") {
    MeshOP.paintScopeToggle(document.getElementById("scope-toggle"));
    if (MapView.state.map) MapView.refreshNodes();
  }
  if (message.type === "team-visibility" && MapView.state.map) {
    MapView.refreshNodes();
  }
  if (message.type === "signalement") {
    refresh().catch(() => {});
  }
});
MapView.boot()
  .then(() => refresh())
  .catch((error) => {
    MeshOP.setLamp(document.getElementById("map-status"), "Carte indisponible", "bad");
    document.getElementById("map-detail").textContent = error.message;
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
