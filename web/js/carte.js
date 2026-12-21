async function refresh() {
  const status = await MeshOP.api("/api/status");
  await MeshOP.paintStatus(status);
  await MapView.syncMaps(status);
  MapView.setNodes(await MeshOP.api("/api/nodes"));
  document.getElementById("map-detail").textContent = status.config.operation_name
    ? `Situation : ${status.config.operation_name}`
    : "Carte de situation";
}

MeshOP.subscribe(async (message) => {
  if (message.type === "map-select" && message.url) {
    await MapView.showMap(message.url);
  }
});
MeshOP.startClock(document.getElementById("clock"));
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
