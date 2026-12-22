const SignalMenu = (() => {
  let dialog = null;
  let catalog = null;

  function closeDialog() {
    if (dialog) {
      dialog.remove();
      dialog = null;
    }
  }

  function positionLabel(latitude, longitude) {
    if (latitude == null || longitude == null) return "";
    if (typeof MeshGeo === "undefined") {
      return `${Number(latitude).toFixed(5)}, ${Number(longitude).toFixed(5)}`;
    }
    const pos = MeshGeo.formatCursor(Number(latitude), Number(longitude));
    return `${pos.decimal} · DFCI ${pos.dfci} · ${pos.locator}`;
  }

  function markerTitle(row) {
    return [
      `#${row.id}`,
      row.family_label || row.family,
      row.type_label || row.type,
      row.gravity_label,
      row.callsign,
    ].filter(Boolean).join(" · ");
  }

  async function loadCatalog() {
    if (!catalog) catalog = await MeshOP.api("/api/signalements/catalog");
    return catalog;
  }

  function familyOptions(selected) {
    return (catalog.families || []).map((family) => (
      `<option value="${MeshOP.escapeHtml(family.code)}"${family.code === selected ? " selected" : ""}>${MeshOP.escapeHtml(family.label)}</option>`
    )).join("");
  }

  function typeOptions(familyCode, selected) {
    const family = (catalog.families || []).find((item) => item.code === familyCode) || catalog.families[0];
    return (family?.types || []).map((type) => (
      `<option value="${MeshOP.escapeHtml(type.code)}" data-means="${type.means ? "1" : "0"}"${type.code === selected ? " selected" : ""}>${MeshOP.escapeHtml(type.label)}</option>`
    )).join("");
  }

  function gravityOptions(means, selected) {
    const rows = [];
    if (means) rows.push(`<option value="0"${Number(selected) === 0 ? " selected" : ""}>Moyen engagé</option>`);
    (catalog.gravities || []).forEach((item) => {
      rows.push(`<option value="${item.code}"${Number(selected) === Number(item.code) ? " selected" : ""}>${item.code} · ${MeshOP.escapeHtml(item.label)}</option>`);
    });
    return rows.join("");
  }

  function selectedMeans() {
    const option = dialog.querySelector("#ctx-sig-type").selectedOptions[0];
    return option?.dataset.means === "1";
  }

  function syncGravity() {
    const select = dialog.querySelector("#ctx-sig-gravity");
    const means = selectedMeans();
    const current = select.value;
    select.innerHTML = gravityOptions(means, means && current === "0" ? 0 : (current || (means ? 0 : 2)));
    if (![...select.options].some((option) => option.value === current)) {
      select.value = means ? "0" : "2";
    }
  }

  async function openDialog(position, origin) {
    if (!position || !Number.isFinite(Number(position.latitude)) || !Number.isFinite(Number(position.longitude))) {
      return;
    }
    closeDialog();
    await loadCatalog();
    const firstFamily = catalog.families[0]?.code || "DPS";
    dialog = document.createElement("div");
    dialog.className = "team-dialog-backdrop";
    dialog.innerHTML = `<form class="team-dialog" id="ctx-sig-form">
      <h2>Nouveau signalement</h2>
      <div class="team-form">
        <label>Famille
          <select id="ctx-sig-family">${familyOptions(firstFamily)}</select>
        </label>
        <label>Type
          <select id="ctx-sig-type">${typeOptions(firstFamily)}</select>
        </label>
        <label>Gravité
          <select id="ctx-sig-gravity">${gravityOptions(false, 2)}</select>
        </label>
        <label>Indicatif
          <input id="ctx-sig-callsign" type="text" maxlength="12" value="${origin === "terrain" ? "EQ" : "PC"}">
        </label>
        <p class="beacon-field help" id="ctx-sig-position">Position lue au clic droit : ${MeshOP.escapeHtml(positionLabel(position.latitude, position.longitude))}</p>
        <p id="ctx-sig-detail" class="help"></p>
        <div class="form-actions">
          <button class="primary" type="submit">Enregistrer et envoyer</button>
          <button type="button" data-close>Annuler</button>
        </div>
      </div>
    </form>`;
    document.body.appendChild(dialog);
    syncGravity();
    dialog.querySelector("#ctx-sig-family").addEventListener("change", () => {
      const family = dialog.querySelector("#ctx-sig-family").value;
      dialog.querySelector("#ctx-sig-type").innerHTML = typeOptions(family);
      syncGravity();
    });
    dialog.querySelector("#ctx-sig-type").addEventListener("change", syncGravity);
    dialog.querySelector("[data-close]").addEventListener("click", closeDialog);
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) closeDialog();
    });
    dialog.querySelector("#ctx-sig-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const detail = dialog.querySelector("#ctx-sig-detail");
      try {
        const saved = await MeshOP.api("/api/signalements", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            family: dialog.querySelector("#ctx-sig-family").value,
            type: dialog.querySelector("#ctx-sig-type").value,
            gravity: Number(dialog.querySelector("#ctx-sig-gravity").value),
            callsign: dialog.querySelector("#ctx-sig-callsign").value,
            latitude: Number(position.latitude),
            longitude: Number(position.longitude),
            origin: origin === "terrain" ? "terrain" : "poste",
          }),
        });
        closeDialog();
        MeshOP.publish({ type: "signalement", id: saved.id });
        if (typeof MapView !== "undefined" && MapView.state.map) {
          MapView.setSignalements(await MeshOP.api("/api/signalements"));
        }
        if (saved.radio_error) {
          window.alert(`Signalement enregistré et posé sur la carte MeshOP. Envoi radio : ${saved.radio_error}`);
        }
      } catch (error) {
        detail.textContent = error.message;
      }
    });
    dialog.querySelector("#ctx-sig-family").focus();
  }

  let tableBusy = false;

  function isBusy() {
    return tableBusy;
  }

  async function disable(id, reason) {
    const saved = await MeshOP.api(`/api/signalements/${id}/disable`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason }),
    });
    MeshOP.publish({ type: "signalement", id: saved.id });
    if (typeof MapView !== "undefined" && MapView.state.map) {
      MapView.setSignalements(await MeshOP.api("/api/signalements"));
    }
    return saved;
  }

  function isActive(row) {
    return row.active !== false && row.active !== 0;
  }

  function tableSignature(rows, manage) {
    return JSON.stringify({
      manage: Boolean(manage),
      rows: (rows || []).map((row) => [
        row.id,
        row.active,
        row.clear_state || "",
        row.waypoint_state || "",
        row.disable_reason || "",
        row.radio_state || "",
      ]),
    });
  }

  function reasonLabel(reason) {
    return { faux: "faux", obsolete: "obsolète", autre: "autre" }[reason] || reason || "";
  }

  function radioLabel(row) {
    if (!isActive(row)) {
      if (row.clear_state === "failed") return "désactivé, suppression non envoyée";
      if (row.clear_state === "sent") return "désactivé, suppression envoyée";
      return "désactivé";
    }
    if (row.waypoint_state === "failed") return "waypoint non envoyé";
    if (row.waypoint_state === "sent" || row.waypoint_state === "received") return "waypoint";
    return row.radio_state || "";
  }

  function renderTable(target, rows, options) {
    if (!target) return;
    const manage = Boolean(options && options.manage);
    if (tableBusy && target.dataset.ready === "1") return;
    const signature = tableSignature(rows, manage);
    if (target.dataset.ready === "1" && target.dataset.signature === signature) return;
    const visible = manage ? rows : rows.filter(isActive);
    if (!visible.length) {
      target.innerHTML = `<p class="window-note">Aucun signalement. Un clic droit sur la carte en lance un, à la position du clic.</p>`;
      target.dataset.ready = "1";
      target.dataset.signature = signature;
      return;
    }
    const body = visible.map((row) => `<tr class="${isActive(row) ? "" : "is-disabled"}">
      <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.created_at))}</td>
      <td>${MeshOP.escapeHtml(row.family_label || row.family)}</td>
      <td>${MeshOP.escapeHtml(row.type_label || row.type)}</td>
      <td>${MeshOP.escapeHtml(row.gravity_label || String(row.gravity))}</td>
      <td>${MeshOP.escapeHtml(row.callsign)}</td>
      <td class="mono">${Number(row.latitude).toFixed(5)}, ${Number(row.longitude).toFixed(5)}</td>
      <td>${MeshOP.escapeHtml(radioLabel(row))}${!isActive(row) && row.disable_reason ? ` · ${MeshOP.escapeHtml(reasonLabel(row.disable_reason))}` : ""}</td>
      ${manage ? `<td>${isActive(row)
        ? `<label class="signal-disable">Motif
            <select data-disable-reason="${row.id}">
              <option value="faux">Faux</option>
              <option value="obsolete">Obsolète</option>
              <option value="autre">Autre</option>
            </select>
          </label>
          <button type="button" data-disable="${row.id}">Désactiver</button>`
        : (row.clear_state === "sent" ? "Désactivé" : `<button type="button" data-disable="${row.id}" data-reason="${MeshOP.escapeHtml(row.disable_reason || "autre")}">Renvoyer la suppression</button>`)}</td>` : ""}
    </tr>`).join("");
    target.innerHTML = `<table>
      <thead><tr><th>Heure</th><th>Famille</th><th>Type</th><th>Gravité</th><th>Indicatif</th><th>Position</th><th>Radio</th>${manage ? "<th>Action</th>" : ""}</tr></thead>
      <tbody>${body}</tbody>
    </table>`;
    target.dataset.ready = "1";
    target.dataset.signature = signature;
    if (!manage) return;
    target.querySelectorAll("[data-disable]").forEach((button) => {
      button.addEventListener("click", async () => {
        const id = Number(button.dataset.disable);
        const select = target.querySelector(`[data-disable-reason="${id}"]`);
        const reason = button.dataset.reason || select?.value || "autre";
        const retry = Boolean(button.dataset.reason);
        if (!retry && !window.confirm(`Désactiver le signalement ${id} et envoyer la suppression sur le canal MeshOP ?`)) {
          return;
        }
        button.disabled = true;
        tableBusy = true;
        try {
          const saved = await disable(id, reason);
          if (saved.radio_error) {
            window.alert(`Signalement désactivé sur MeshOP. Suppression radio : ${saved.radio_error}`);
          }
          tableBusy = false;
          target.dataset.signature = "";
          renderTable(target, await MeshOP.api("/api/signalements"), { manage: true });
        } catch (error) {
          tableBusy = false;
          button.disabled = false;
          window.alert(error.message);
        }
      });
    });
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeDialog();
  });

  return { openDialog, closeDialog, renderTable, markerTitle, loadCatalog, isBusy, disable };
})();
window.SignalMenu = SignalMenu;
