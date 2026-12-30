const Activations = (() => {
  let selectedId = null;
  let busy = false;

  const TYPES = {
    DPS: "DPS",
    ACTIVATION: "Activation",
    EXERCICE: "Exercice",
    AUTRE: "Dispositif",
  };
  const STATUTS = {
    PREPARATION: "Préparation",
    ACTIVE: "Active",
    SUSPENDUE: "Suspendue",
    TERMINEE: "Terminée",
    CLOTUREE: "Clôturée",
    ANNULEE: "Annulée",
  };
  const NEXT = {
    PREPARATION: [["ACTIVE", "Activer"], ["ANNULEE", "Annuler"]],
    ACTIVE: [["SUSPENDUE", "Suspendre"], ["TERMINEE", "Terminer"]],
    SUSPENDUE: [["ACTIVE", "Reprendre"], ["TERMINEE", "Terminer"], ["ANNULEE", "Annuler"]],
    TERMINEE: [["CLOTUREE", "Clôturer"]],
    CLOTUREE: [],
    ANNULEE: [],
  };

  function labelType(value) {
    return TYPES[value] || value;
  }

  function labelStatut(value) {
    return STATUTS[value] || value;
  }

  async function mount(body) {
    if (!body.dataset.activations) {
      body.dataset.activations = "1";
      body.innerHTML = `
        <form id="activation-form" class="courante-entry">
          <label>Nom <input id="activation-nom" maxlength="120" required></label>
          <label>Type
            <select id="activation-type">
              <option value="DPS">DPS</option>
              <option value="ACTIVATION">Activation</option>
              <option value="EXERCICE">Exercice</option>
            </select>
          </label>
          <label class="wide">Description <input id="activation-description" maxlength="500"></label>
          <button class="primary" type="submit">Créer et ouvrir la main courante</button>
        </form>
        <p id="activation-detail" class="help"></p>
        <div id="activation-list"></div>
        <section id="activation-courante"></section>`;
      document.getElementById("activation-form").addEventListener("submit", onCreate);
    }
    await refresh();
  }

  async function refresh() {
    const list = document.getElementById("activation-list");
    if (!list) return;
    const rows = await MeshOP.api("/api/operations");
    if (!selectedId && rows.length) {
      const current = rows.find((row) => row.courante) || rows[0];
      selectedId = current.id;
    }
    list.innerHTML = `<table>
      <thead><tr><th>Réf.</th><th>Nom</th><th>Type</th><th>Statut</th><th>Main courante</th><th></th></tr></thead>
      <tbody>${rows.map((row) => `<tr class="${row.id === selectedId ? "activation-selected" : ""}">
        <td>${MeshOP.escapeHtml(row.reference)}</td>
        <td>${MeshOP.escapeHtml(row.nom)}${row.courante ? " · au poste" : ""}</td>
        <td>${MeshOP.escapeHtml(labelType(row.type_operation))}</td>
        <td>${MeshOP.escapeHtml(labelStatut(row.statut))}</td>
        <td>${row.nb_entrees} fait${row.nb_entrees > 1 ? "s" : ""}</td>
        <td><button type="button" data-open-activation="${row.id}">Ouvrir</button></td>
      </tr>`).join("")}</tbody>
    </table>`;
    list.querySelectorAll("[data-open-activation]").forEach((button) => {
      button.addEventListener("click", async () => {
        selectedId = Number(button.dataset.openActivation);
        await refresh();
      });
    });
    if (selectedId) await renderCourante(selectedId);
  }

  async function renderCourante(operationId) {
    const target = document.getElementById("activation-courante");
    const operation = await MeshOP.api(`/api/operations/${operationId}`);
    const rows = await MeshOP.api(`/api/courante?operation_id=${operationId}`);
    const actions = (NEXT[operation.statut] || []).map(([statut, label]) =>
      `<button type="button" data-statut="${statut}">${label}</button>`
    ).join("");
    const closed = operation.statut === "CLOTUREE" || operation.statut === "ANNULEE";
    target.innerHTML = `
      <div class="panel-head activation-head">
        <h2>Main courante · ${MeshOP.escapeHtml(operation.reference)} · ${MeshOP.escapeHtml(operation.nom)}</h2>
      </div>
      <p class="help">${MeshOP.escapeHtml(labelType(operation.type_operation))} · ${MeshOP.escapeHtml(labelStatut(operation.statut))}${operation.description ? " · " + MeshOP.escapeHtml(operation.description) : ""}</p>
      <div class="activation-actions">
        <button type="button" id="activation-poste" ${operation.courante || closed ? "disabled" : ""}>Ouvrir au poste</button>
        ${actions}
        <a class="button" href="/api/courante/export.csv?operation_id=${operationId}">Export CSV</a>
        <a class="button" href="/api/courante/export.pdf?operation_id=${operationId}">Export PDF</a>
      </div>
      ${closed ? `<p class="window-note">Cette main courante est close. Les faits restent consultables.</p>` : `
      <form id="activation-entry" class="courante-entry">
        <label>Catégorie <select id="activation-cat"></select></label>
        <label>Priorité
          <select id="activation-prio">
            <option value="NORMALE">Normal</option>
            <option value="URGENTE">Urgent</option>
            <option value="CRITIQUE">Critique</option>
          </select>
        </label>
        <label>Titre <input id="activation-titre" maxlength="160" required></label>
        <label class="wide">Description <input id="activation-texte" maxlength="500" required></label>
        <button class="primary" type="submit">Ajouter à la main courante</button>
      </form>`}
      <div id="activation-table">${rows.length ? `<table>
        <thead><tr><th>N°</th><th>Heure</th><th>Cat.</th><th>Priorité</th><th>Fait</th></tr></thead>
        <tbody>${rows.slice().reverse().map((row) => `<tr class="${row.priorite === "CRITIQUE" ? "prio-critique" : row.priorite === "URGENTE" ? "prio-urgente" : ""}">
          <td>${row.numero}</td>
          <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.date_fait))}</td>
          <td>${MeshOP.escapeHtml(row.categorie)}</td>
          <td>${row.priorite === "CRITIQUE" ? "Critique" : row.priorite === "URGENTE" ? "Urgent" : "Normal"}</td>
          <td title="${MeshOP.escapeHtml(row.description)}">${MeshOP.escapeHtml(row.description && row.description !== row.titre ? `${row.titre} · ${row.description}` : row.titre)}</td>
        </tr>`).join("")}</tbody>
      </table>` : `<p class="window-note">Main courante vide.</p>`}</div>`;
    const categories = (await MeshOP.api("/api/courante/categories")).filter((row) => row.actif);
    const select = document.getElementById("activation-cat");
    if (select) {
      select.innerHTML = categories.map((row) => `<option value="${row.code}">${MeshOP.escapeHtml(row.code)} — ${MeshOP.escapeHtml(row.libelle)}</option>`).join("");
      select.value = "INFO";
    }
    document.getElementById("activation-poste")?.addEventListener("click", async () => {
      await post(`/api/operations/${operationId}/courante`, {});
    });
    target.querySelectorAll("[data-statut]").forEach((button) => {
      button.addEventListener("click", async () => {
        await post(`/api/operations/${operationId}/statut`, { statut: button.dataset.statut });
      });
    });
    document.getElementById("activation-entry")?.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (busy) return;
      busy = true;
      const button = event.target.querySelector("button");
      button.disabled = true;
      try {
        await MeshOP.api("/api/courante", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            operation_id: operationId,
            categorie: document.getElementById("activation-cat").value,
            priorite: document.getElementById("activation-prio").value,
            titre: document.getElementById("activation-titre").value,
            description: document.getElementById("activation-texte").value,
          }),
        });
        document.getElementById("activation-detail").textContent = "Fait ajouté à la main courante.";
        await refresh();
      } catch (error) {
        document.getElementById("activation-detail").textContent = error.message;
      } finally {
        busy = false;
      }
    });
  }

  async function onCreate(event) {
    event.preventDefault();
    if (busy) return;
    busy = true;
    const detail = document.getElementById("activation-detail");
    try {
      const created = await MeshOP.api("/api/operations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          nom: document.getElementById("activation-nom").value,
          type_operation: document.getElementById("activation-type").value,
          description: document.getElementById("activation-description").value,
          activer: true,
        }),
      });
      selectedId = created.id;
      document.getElementById("activation-form").reset();
      detail.textContent = `${created.reference} créée. Sa main courante est ouverte.`;
      await refresh();
    } catch (error) {
      detail.textContent = error.message;
    } finally {
      busy = false;
    }
  }

  async function post(url, payload) {
    const detail = document.getElementById("activation-detail");
    try {
      await MeshOP.api(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      detail.textContent = "";
      await refresh();
    } catch (error) {
      detail.textContent = error.message;
    }
  }

  return { mount, refresh };
})();
