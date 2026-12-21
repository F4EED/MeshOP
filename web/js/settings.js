const statusEl = document.getElementById("settings-status");
const detailEl = document.getElementById("settings-detail");
let current = null;

function checked(id) {
  return document.getElementById(id).checked;
}

function value(id) {
  return document.getElementById(id).value;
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

function fill(settings) {
  current = settings;
  const owner = settings.owner || {};
  const device = settings.device || {};
  const lora = settings.lora || {};
  const channel = settings.channel || {};
  const position = settings.position || {};
  const network = settings.network || {};
  const mqtt = settings.mqtt || {};
  document.getElementById("long-name").value = owner.long_name || "";
  document.getElementById("short-name").value = owner.short_name || "";
  document.getElementById("role").value = String(device.role ?? 0);
  document.getElementById("region").value = String(lora.region ?? 3);
  document.getElementById("modem-preset").value = String(lora.modem_preset ?? 0);
  document.getElementById("hop-limit").value = lora.hop_limit ?? 3;
  document.getElementById("tx-power").value = lora.tx_power ?? 0;
  document.getElementById("channel-num").value = lora.channel_num ?? 0;
  document.getElementById("tx-enabled").checked = Boolean(lora.tx_enabled);
  document.getElementById("use-preset").checked = lora.use_preset !== false;
  document.getElementById("channel-name").value = channel.name || "";
  document.getElementById("channel-psk").value = "";
  document.getElementById("channel-psk").placeholder = channel.psk_set ? "Clé déjà définie" : "Aucune clé";
  document.getElementById("uplink").checked = Boolean(channel.uplink_enabled);
  document.getElementById("downlink").checked = Boolean(channel.downlink_enabled);
  document.getElementById("position-secs").value = position.position_broadcast_secs ?? 0;
  document.getElementById("smart-position").checked = Boolean(position.position_broadcast_smart_enabled);
  document.getElementById("fixed-position").checked = Boolean(position.fixed_position);
  document.getElementById("eth-enabled").checked = Boolean(network.eth_enabled);
  document.getElementById("wifi-enabled").checked = Boolean(network.wifi_enabled);
  document.getElementById("wifi-ssid").value = network.wifi_ssid || "";
  document.getElementById("mqtt-enabled").checked = Boolean(mqtt.enabled);
  document.getElementById("mqtt-address").value = mqtt.address || "";
  document.getElementById("mqtt-username").value = mqtt.username || "";
  document.getElementById("mqtt-password").placeholder = mqtt.password_set ? "Mot de passe déjà défini" : "";
  document.getElementById("mqtt-root").value = mqtt.root || "msh";
  document.getElementById("mqtt-encryption").checked = mqtt.encryption_enabled !== false;
  document.getElementById("mqtt-tls").checked = Boolean(mqtt.tls_enabled);
  document.getElementById("mqtt-proxy").checked = Boolean(mqtt.proxy_to_client_enabled);
  document.getElementById("ok-to-mqtt").checked = Boolean(lora.config_ok_to_mqtt);
  document.getElementById("ignore-mqtt").checked = Boolean(lora.ignore_mqtt);
  statusEl.textContent = `${settings.node_id || "nœud"} · ${settings.firmware || "firmware inconnu"}`;
}

async function load() {
  try {
    fill(await api("/api/node-settings"));
  } catch (error) {
    statusEl.textContent = error.message;
  }
}

document.getElementById("settings-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  detailEl.textContent = "Envoi des réglages…";
  try {
    const result = await api("/api/node-settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        owner: {
          long_name: value("long-name"),
          short_name: value("short-name"),
        },
        device: {
          role: Number(value("role")),
          rebroadcast_mode: current?.device?.rebroadcast_mode ?? 0,
          node_info_broadcast_secs: current?.device?.node_info_broadcast_secs ?? 0,
        },
        lora: {
          use_preset: checked("use-preset"),
          modem_preset: Number(value("modem-preset")),
          region: Number(value("region")),
          hop_limit: Number(value("hop-limit")),
          tx_enabled: checked("tx-enabled"),
          tx_power: Number(value("tx-power")),
          channel_num: Number(value("channel-num")),
          ignore_mqtt: checked("ignore-mqtt"),
          config_ok_to_mqtt: checked("ok-to-mqtt"),
        },
        channel: {
          name: value("channel-name"),
          psk_base64: value("channel-psk"),
          uplink_enabled: checked("uplink"),
          downlink_enabled: checked("downlink"),
        },
        position: {
          position_broadcast_secs: Number(value("position-secs")),
          position_broadcast_smart_enabled: checked("smart-position"),
          fixed_position: checked("fixed-position"),
        },
        network: {
          eth_enabled: checked("eth-enabled"),
          wifi_enabled: checked("wifi-enabled"),
          wifi_ssid: value("wifi-ssid"),
          wifi_psk: value("wifi-psk"),
        },
        mqtt: {
          enabled: checked("mqtt-enabled"),
          address: value("mqtt-address"),
          username: value("mqtt-username"),
          password: value("mqtt-password"),
          root: value("mqtt-root"),
          encryption_enabled: checked("mqtt-encryption"),
          tls_enabled: checked("mqtt-tls"),
          proxy_to_client_enabled: checked("mqtt-proxy"),
        },
      }),
    });
    detailEl.textContent = result.detail;
  } catch (error) {
    detailEl.textContent = error.message;
  }
});

if (window.MeshOP) {
  MeshOP.startClock(document.getElementById("clock"));
}
load();
