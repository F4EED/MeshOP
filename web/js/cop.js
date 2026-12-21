const MeshOP = (() => {
  const CHANNEL = "meshop-cop";
  const VIEW_KEY = "meshop.mapView";
  const DETACHED_KEY = "meshop.mapDetached";
  const WINDOWS = {
    carte: { url: "/carte", name: "meshop-carte", features: "popup=yes,width=1440,height=900" },
    noeuds: { url: "/fenetre/noeuds", name: "meshop-noeuds", features: "popup=yes,width=720,height=780" },
    messages: { url: "/fenetre/messages", name: "meshop-messages", features: "popup=yes,width=560,height=720" },
    journal: { url: "/fenetre/journal", name: "meshop-journal", features: "popup=yes,width=640,height=720" },
    passerelle: { url: "/fenetre/passerelle", name: "meshop-passerelle", features: "popup=yes,width=480,height=640" },
    fonds: { url: "/fenetre/fonds", name: "meshop-fonds", features: "popup=yes,width=480,height=560" },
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

  function mapDetached() {
    return localStorage.getItem(DETACHED_KEY) === "1";
  }

  function setMapDetached(detached) {
    localStorage.setItem(DETACHED_KEY, detached ? "1" : "0");
    publish({ type: "map-detached", detached });
  }

  function watchEvents(onChange) {
    const events = new EventSource("/api/events");
    events.onmessage = () => onChange();
    setInterval(() => onChange(), 15000);
    return events;
  }

  async function paintStatus(status) {
    setLamp(
      document.getElementById("gateway-status"),
      status.gateway.state === "connected" ? "M7 connecté" : "M7 hors liaison",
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
    watchEvents,
    paintStatus,
  };
})();
