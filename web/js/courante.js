const Courante = (() => {
  let busy = false;
  let categories = [];

  function priorityLabel(value) {
    if (value === "CRITIQUE") return "Critique";
    if (value === "URGENTE") return "Urgent";
    return "Normal";
  }

  function rowClass(row) {
    if (row.priorite === "CRITIQUE") return "prio-critique";
    if (row.priorite === "URGENTE") return "prio-urgente";
    return "";
  }

  function renderCompact(target, rows) {
    if (!target) return;
    const latest = rows.slice(-12).reverse();
    if (!latest.length) {
      target.innerHTML = `<p class="window-note">Main courante vide.</p>`;
      return;
    }
    target.innerHTML = `<table>
      <thead><tr><th>N°</th><th>Heure</th><th>Priorité</th><th>Fait</th></tr></thead>
      <tbody>${latest.map((row) => `<tr class="${rowClass(row)}">
        <td>${row.numero}</td>
        <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.date_fait))}</td>
        <td>${MeshOP.escapeHtml(priorityLabel(row.priorite))}</td>
        <td title="${MeshOP.escapeHtml(row.description)}">${MeshOP.escapeHtml(faitLabel(row))}${MeshOP.escapeHtml(correctionNote(row))}</td>
      </tr>`).join("")}</tbody>
    </table>`;
  }

  function faitLabel(row) {
    const titre = row.titre || "";
    const description = row.description || "";
    if (!description || description === titre) return titre;
    return `${titre} · ${description}`;
  }

  function correctionNote(row) {
    if (row.correction_de_numero) {
      return ` · corrige le n° ${row.correction_de_numero}${row.motif_correction ? ` (${row.motif_correction})` : ""}`;
    }
    if (row.corrige_par && row.corrige_par.length) {
      return ` · corrigé par le n° ${row.corrige_par.join(", ")}`;
    }
    return "";
  }

  async function loadCategories() {
    if (!categories.length) categories = await MeshOP.api("/api/courante/categories");
    return categories.filter((row) => row.actif);
  }

  function categoryOptions(selected) {
    return categories.map((row) => `<option value="${row.code}" ${row.code === selected ? "selected" : ""}>${MeshOP.escapeHtml(row.code)} — ${MeshOP.escapeHtml(row.libelle)}</option>`).join("");
  }

  async function mountPanel() {
    const table = document.getElementById("courante-table");
    if (!table) return;
    renderCompact(table, await MeshOP.api("/api/courante"));
  }

  async function mountMain(body) {
    if (!body.dataset.courante) {
      body.dataset.courante = "1";
      body.innerHTML = `
        <p id="courante-operation" class="help"></p>
        <form id="courante-filter" class="courante-filters">
          <input id="courante-q" type="search" placeholder="Rechercher">
          <select id="courante-cat"><option value="">Toutes catégories</option></select>
          <select id="courante-prio">
            <option value="">Toutes priorités</option>
            <option value="NORMALE">Normal</option>
            <option value="URGENTE">Urgent</option>
            <option value="CRITIQUE">Critique</option>
          </select>
          <button type="submit">Filtrer</button>
          <a class="button" id="courante-export" href="/api/courante/export.csv">Export CSV</a>
          <a class="button" id="courante-export-pdf" href="/api/courante/export.pdf">Export PDF</a>
        </form>
        <p class="help">Des faits, pas de jugement ni de diagnostic. Une correction ajoute une nouvelle ligne ; l’entrée d’origine reste visible.</p>
        <form id="courante-entry" class="courante-entry">
          <label>Catégorie <select id="entry-cat"></select></label>
          <label>Priorité
            <select id="entry-prio">
              <option value="NORMALE">Normal</option>
              <option value="URGENTE">Urgent</option>
              <option value="CRITIQUE">Critique</option>
            </select>
          </label>
          <label>Titre <input id="entry-titre" type="text" maxlength="160" required></label>
          <label class="wide">Description <input id="entry-desc" type="text" maxlength="500" required></label>
          <button class="primary" type="submit">Ajouter à la main courante</button>
        </form>
        <p id="courante-detail" class="help"></p>
        <div id="courante-window-table"></div>`;
      await loadCategories();
      document.getElementById("courante-cat").innerHTML = `<option value="">Toutes catégories</option>${categoryOptions("")}`;
      document.getElementById("entry-cat").innerHTML = categoryOptions("INFO");
      document.getElementById("courante-filter").addEventListener("submit", async (event) => {
        event.preventDefault();
        await fillMain();
      });
      document.getElementById("courante-entry").addEventListener("submit", async (event) => {
        event.preventDefault();
        if (busy) return;
        busy = true;
        try {
          await MeshOP.api("/api/courante", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              categorie: document.getElementById("entry-cat").value,
              priorite: document.getElementById("entry-prio").value,
              titre: document.getElementById("entry-titre").value,
              description: document.getElementById("entry-desc").value,
            }),
          });
          document.getElementById("entry-titre").value = "";
          document.getElementById("entry-desc").value = "";
          document.getElementById("courante-detail").textContent = "Fait ajouté.";
          await fillMain();
        } catch (error) {
          document.getElementById("courante-detail").textContent = error.message;
        } finally {
          busy = false;
        }
      });
    }
    if (document.activeElement?.closest("#courante-entry, #courante-filter")) return;
    await fillMain();
  }

  async function fillMain() {
    const operation = await MeshOP.api("/api/operations/courante");
    document.getElementById("courante-operation").textContent =
      `${operation.reference} · ${operation.nom} · ${operation.type_operation} · ${operation.statut}`;
    const params = new URLSearchParams();
    const query = document.getElementById("courante-q")?.value.trim();
    const categorie = document.getElementById("courante-cat")?.value;
    const priorite = document.getElementById("courante-prio")?.value;
    if (query) params.set("q", query);
    if (categorie) params.set("categorie", categorie);
    if (priorite) params.set("priorite", priorite);
    const firstView = !document.getElementById("courante-window-table")?.dataset.seen;
    if (firstView) params.set("consultation", "1");
    const rows = await MeshOP.api(`/api/courante?${params.toString()}`);
    const exportLink = document.getElementById("courante-export");
    const exportPdf = document.getElementById("courante-export-pdf");
    const exportParams = new URLSearchParams(params);
    exportParams.delete("consultation");
    if (exportLink) exportLink.href = `/api/courante/export.csv?${exportParams.toString()}`;
    if (exportPdf) exportPdf.href = `/api/courante/export.pdf?${exportParams.toString()}`;
    const target = document.getElementById("courante-window-table");
    target.dataset.seen = "1";
    target.innerHTML = rows.length ? `<table>
      <thead><tr><th>N°</th><th>Heure</th><th>Cat.</th><th>Priorité</th><th>Origine</th><th>Fait</th><th></th></tr></thead>
      <tbody>${rows.slice().reverse().map((row) => `<tr class="${rowClass(row)} ${row.corrige_par?.length ? "entree-corrigee" : ""}">
        <td>${row.numero}</td>
        <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.date_fait))}</td>
        <td>${MeshOP.escapeHtml(row.categorie)}</td>
        <td>${MeshOP.escapeHtml(priorityLabel(row.priorite))}</td>
        <td>${MeshOP.escapeHtml(row.origine_type)}</td>
        <td title="${MeshOP.escapeHtml(row.description)}">${MeshOP.escapeHtml(faitLabel(row) + correctionNote(row))}</td>
        <td><button type="button" data-correct="${row.id}">Corriger</button></td>
      </tr>`).join("")}</tbody>
    </table>` : `<p class="window-note">Main courante vide.</p>`;
    target.querySelectorAll("[data-correct]").forEach((button) => {
      button.onclick = async () => {
        const motif = window.prompt("Motif de la correction");
        const description = window.prompt("Description corrigée");
        if (!motif || !description) return;
        try {
          await MeshOP.api(`/api/courante/${button.dataset.correct}/correction`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ motif, description }),
          });
          await fillMain();
        } catch (error) {
          document.getElementById("courante-detail").textContent = error.message;
        }
      };
    });
  }

  function tabs() {
    return `<div class="courante-tabs" role="tablist">
      <button type="button" data-tab="tableau">Tableau</button>
      <button type="button" data-tab="chrono" class="active">Chronologie</button>
      <button type="button" data-tab="demandes">Demandes</button>
      <button type="button" data-tab="missions">Missions</button>
      <button type="button" data-tab="sites">Sites</button>
      <button type="button" data-tab="moyens">Moyens</button>
      <button type="button" data-tab="stocks">Stocks</button>
    </div>
    <p id="courante-detail" class="help"></p>
    <div id="courante-view"></div>`;
  }

  async function mountWindow(body) {
    if (!body.dataset.ready) {
      body.dataset.ready = "1";
      body.innerHTML = tabs();
      body.querySelectorAll("[data-tab]").forEach((button) => {
        button.addEventListener("click", async () => {
          body.querySelectorAll("[data-tab]").forEach((item) => item.classList.toggle("active", item === button));
          body.dataset.tab = button.dataset.tab;
          await refreshWindow(body);
        });
      });
      body.dataset.tab = "chrono";
    }
    await refreshWindow(body);
  }

  async function refreshWindow(body) {
    const view = document.getElementById("courante-view");
    if (!view || busy && document.activeElement && view.contains(document.activeElement)) return;
    const tab = body.dataset.tab || "chrono";
    if (tab === "tableau") view.innerHTML = await renderDashboard();
    if (tab === "chrono") {
      if (!document.getElementById("courante-filter")) view.innerHTML = chronoShell();
      await fillChrono();
      bindChrono();
    }
    if (tab === "demandes") view.innerHTML = await renderDemandes();
    if (tab === "missions") view.innerHTML = await renderMissions();
    if (tab === "sites") view.innerHTML = await renderSites();
    if (tab === "moyens") view.innerHTML = await renderMoyens();
    if (tab === "stocks") view.innerHTML = await renderStocks();
    bindActions(view);
  }

  function chronoShell() {
    return `<form id="courante-filter" class="courante-filters">
        <input id="courante-q" type="search" placeholder="Rechercher">
        <select id="courante-cat"><option value="">Toutes catégories</option></select>
        <select id="courante-prio">
          <option value="">Toutes priorités</option>
          <option value="NORMALE">Normal</option>
          <option value="URGENTE">Urgent</option>
          <option value="CRITIQUE">Critique</option>
        </select>
        <button type="submit">Filtrer</button>
        <a class="button" id="courante-export" href="/api/courante/export.csv">Export CSV</a>
        <a class="button" id="courante-export-pdf" href="/api/courante/export.pdf">Export PDF</a>
      </form>
      <form id="courante-entry" class="courante-entry">
        <label>Heure du fait <input id="entry-fait" type="datetime-local"></label>
        <label>Catégorie <select id="entry-cat"></select></label>
        <label>Priorité
          <select id="entry-prio">
            <option value="NORMALE">Normal</option>
            <option value="URGENTE">Urgent</option>
            <option value="CRITIQUE">Critique</option>
          </select>
        </label>
        <label>Origine <input id="entry-origine" type="text" maxlength="80" value="poste"></label>
        <label>Titre <input id="entry-titre" type="text" maxlength="160" required></label>
        <label class="wide">Description <textarea id="entry-desc" maxlength="4000" required></textarea></label>
        <label>Confidentialité
          <select id="entry-conf">
            <option value="NORMALE">Normale</option>
            <option value="RESTREINTE">Restreinte</option>
          </select>
        </label>
        <button class="primary" type="submit">Enregistrer</button>
      </form>
      <div id="courante-table"></div>`;
  }

  async function fillChrono() {
    await loadCategories();
    const cat = document.getElementById("courante-cat");
    const entryCat = document.getElementById("entry-cat");
    if (cat && cat.options.length <= 1) {
      cat.innerHTML = `<option value="">Toutes catégories</option>${categoryOptions("")}`;
      entryCat.innerHTML = categoryOptions("INFO");
    }
    const params = new URLSearchParams();
    const query = document.getElementById("courante-q")?.value.trim();
    const categorie = document.getElementById("courante-cat")?.value;
    const priorite = document.getElementById("courante-prio")?.value;
    if (query) params.set("q", query);
    if (categorie) params.set("categorie", categorie);
    if (priorite) params.set("priorite", priorite);
    const rows = await MeshOP.api(`/api/courante?${params.toString()}`);
    const exportLink = document.getElementById("courante-export");
    const exportPdf = document.getElementById("courante-export-pdf");
    if (exportLink) exportLink.href = `/api/courante/export.csv?${params.toString()}`;
    if (exportPdf) exportPdf.href = `/api/courante/export.pdf?${params.toString()}`;
    const target = document.getElementById("courante-table");
    target.innerHTML = rows.length ? `<table>
      <thead><tr><th>N°</th><th>Fait</th><th>Saisie</th><th>Cat.</th><th>Priorité</th><th>Titre</th><th>Auteur</th><th></th></tr></thead>
      <tbody>${rows.map((row) => `<tr class="${rowClass(row)}">
        <td>${row.numero}</td>
        <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.date_fait))}</td>
        <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.date_saisie))}</td>
        <td>${MeshOP.escapeHtml(row.categorie)}</td>
        <td>${MeshOP.escapeHtml(priorityLabel(row.priorite))}</td>
        <td title="${MeshOP.escapeHtml(row.description)}">${MeshOP.escapeHtml(row.titre + correctionNote(row))}</td>
        <td>${MeshOP.escapeHtml(row.auteur)}</td>
        <td><button type="button" data-correct="${row.id}">Corriger</button></td>
      </tr>`).join("")}</tbody>
    </table>` : `<p class="window-note">Aucune entrée.</p>`;
  }

  function bindChrono() {
    const filter = document.getElementById("courante-filter");
    const entry = document.getElementById("courante-entry");
    if (filter && !filter.dataset.bound) {
      filter.dataset.bound = "1";
      filter.addEventListener("submit", async (event) => {
        event.preventDefault();
        await fillChrono();
      });
    }
    if (entry && !entry.dataset.bound) {
      entry.dataset.bound = "1";
      entry.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (busy) return;
        busy = true;
        const button = entry.querySelector("button");
        button.disabled = true;
        try {
          const local = document.getElementById("entry-fait").value;
          await MeshOP.api("/api/courante", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              date_fait: local ? new Date(local).toISOString() : null,
              categorie: document.getElementById("entry-cat").value,
              priorite: document.getElementById("entry-prio").value,
              origine_type: document.getElementById("entry-origine").value || "poste",
              titre: document.getElementById("entry-titre").value,
              description: document.getElementById("entry-desc").value,
              confidentialite: document.getElementById("entry-conf").value,
            }),
          });
          entry.reset();
          document.getElementById("courante-detail").textContent = "Entrée enregistrée.";
          await fillChrono();
        } catch (error) {
          document.getElementById("courante-detail").textContent = error.message;
        } finally {
          busy = false;
          button.disabled = false;
        }
      });
    }
  }

  async function renderDashboard() {
    const data = await MeshOP.api("/api/tableau");
    const op = data.operation;
    return `<div class="courante-board">
      <p><strong>${MeshOP.escapeHtml(op.nom)}</strong> · ${MeshOP.escapeHtml(op.reference)} · ${MeshOP.escapeHtml(op.type_operation)} · ${MeshOP.escapeHtml(op.statut)}</p>
      <ul>
        <li>Missions actives : ${data.missions_actives}</li>
        <li>Demandes en attente : ${data.demandes_en_attente}</li>
        <li>Équipes engagées : ${data.equipes_engagees}</li>
        <li>Moyens disponibles : ${data.moyens_disponibles}</li>
        <li>Événements critiques ouverts : ${data.evenements_critiques}</li>
      </ul>
      <h2>Derniers faits</h2>
      ${data.derniers.length ? `<ol>${data.derniers.map((row) => `<li class="${rowClass(row)}"><strong>${row.numero}</strong> ${MeshOP.escapeHtml(priorityLabel(row.priorite))} — ${MeshOP.escapeHtml(row.titre)}</li>`).join("")}</ol>` : "<p>Aucun fait.</p>"}
      <form id="operation-form" class="courante-entry">
        <label>Nouvelle opération <input id="operation-new-name" required></label>
        <label>Type
          <select id="operation-new-type">
            <option value="DPS">DPS</option>
            <option value="ACTIVATION">Activation</option>
            <option value="EXERCICE">Exercice</option>
            <option value="AUTRE">Autre</option>
          </select>
        </label>
        <button class="primary" type="submit">Créer et ouvrir</button>
      </form>
    </div>`;
  }

  async function renderDemandes() {
    const rows = await MeshOP.api("/api/demandes");
    return `<form id="demande-form" class="courante-entry">
        <label>Demandeur <input id="demande-demandeur" required></label>
        <label>Canal <input id="demande-canal" value="RADIO"></label>
        <label class="wide">Objet <input id="demande-objet" required></label>
        <label>Priorité
          <select id="demande-prio"><option>NORMALE</option><option>URGENTE</option><option>CRITIQUE</option></select>
        </label>
        <button class="primary" type="submit">Enregistrer la demande</button>
      </form>
      ${tableOrEmpty(rows, ["reference", "demandeur", "objet", "priorite", "statut"], (row) => `
        <button type="button" data-demande-mission="${row.id}">Mission</button>
        <button type="button" data-demande-refus="${row.id}">Refuser</button>`)}`;
  }

  async function renderMissions() {
    const [rows, teams] = await Promise.all([MeshOP.api("/api/missions"), MeshOP.api("/api/teams")]);
    const options = teams.map((team) => `<option value="${team.id}">${MeshOP.escapeHtml(team.name)}</option>`).join("");
    return `<form id="mission-form" class="courante-entry">
        <label class="wide">Mission <input id="mission-desc" required></label>
        <label>Priorité
          <select id="mission-prio"><option>NORMALE</option><option>URGENTE</option><option>CRITIQUE</option></select>
        </label>
        <button class="primary" type="submit">Créer la mission</button>
      </form>
      ${rows.length ? `<table><thead><tr><th>Réf.</th><th>Objet</th><th>Priorité</th><th>Équipe</th><th>Statut</th><th></th></tr></thead>
      <tbody>${rows.map((row) => `<tr>
        <td>${MeshOP.escapeHtml(row.reference)}</td>
        <td>${MeshOP.escapeHtml(row.description)}</td>
        <td>${MeshOP.escapeHtml(priorityLabel(row.priorite))}</td>
        <td>${MeshOP.escapeHtml(row.equipe || "—")}</td>
        <td>${MeshOP.escapeHtml(row.statut)}</td>
        <td>
          <select data-team-for="${row.id}">${options}</select>
          <button type="button" data-mission-validate="${row.id}">Valider</button>
          <button type="button" data-mission-assign="${row.id}">Affecter</button>
          <button type="button" data-mission-start="${row.id}">Démarrer</button>
          <button type="button" data-mission-engage="${row.id}">Engager</button>
          <button type="button" data-mission-end="${row.id}">Terminer</button>
        </td>
      </tr>`).join("")}</tbody></table>` : `<p class="window-note">Aucune mission.</p>`}`;
  }

  async function renderSites() {
    const rows = await MeshOP.api("/api/sites");
    return `<form id="site-form" class="courante-entry">
        <label>Nom <input id="site-nom" required></label>
        <label>Type
          <select id="site-type">
            <option>PC</option><option>DPS</option><option>POSTE_SECOURS</option><option>CAI</option>
            <option>HEBERGEMENT</option><option>DEPOT</option><option>POINT_DISTRIBUTION</option>
            <option>POINT_REGROUPEMENT</option><option>AUTRE</option>
          </select>
        </label>
        <label>Latitude <input id="site-lat" type="number" step="0.00001"></label>
        <label>Longitude <input id="site-lon" type="number" step="0.00001"></label>
        <button class="primary" type="submit">Ouvrir le site</button>
      </form>
      ${tableOrEmpty(rows, ["nom", "type_site", "commune", "statut"])}`;
  }

  async function renderMoyens() {
    const rows = await MeshOP.api("/api/moyens");
    return `<form id="moyen-form" class="courante-entry">
        <label>Nom <input id="moyen-nom" required></label>
        <label>Type
          <select id="moyen-type"><option>VEHICULE</option><option>REMORQUE</option><option>MATERIEL</option><option>AUTRE</option></select>
        </label>
        <label>Indicatif <input id="moyen-indicatif"></label>
        <button class="primary" type="submit">Ajouter le moyen</button>
      </form>
      ${rows.length ? `<table><thead><tr><th>Nom</th><th>Type</th><th>Indicatif</th><th>État</th><th></th></tr></thead>
      <tbody>${rows.map((row) => `<tr>
        <td>${MeshOP.escapeHtml(row.nom)}</td>
        <td>${MeshOP.escapeHtml(row.type_moyen)}</td>
        <td>${MeshOP.escapeHtml(row.indicatif)}</td>
        <td>${MeshOP.escapeHtml(row.disponibilite)}</td>
        <td>
          <button type="button" data-moyen-engage="${row.id}">Engager</button>
          <button type="button" data-moyen-free="${row.id}">Libérer</button>
        </td>
      </tr>`).join("")}</tbody></table>` : `<p class="window-note">Aucun moyen.</p>`}`;
  }

  async function renderStocks() {
    const rows = await MeshOP.api("/api/stocks");
    return `<form id="article-form" class="courante-entry">
        <label>Article <input id="article-nom" required></label>
        <button class="primary" type="submit">Créer l'article</button>
      </form>
      <form id="stock-form" class="courante-entry">
        <label>Article n° <input id="stock-article" type="number" min="1" required></label>
        <label>Quantité <input id="stock-qty" type="number" min="1" required></label>
        <label>Mouvement
          <select id="stock-type"><option>ENTREE</option><option>SORTIE</option><option>CONSOMMATION</option><option>DISTRIBUTION</option></select>
        </label>
        <button class="primary" type="submit">Enregistrer le mouvement</button>
      </form>
      ${tableOrEmpty(rows, ["article_id", "nom", "quantite", "unite"])}
      <form id="pop-form" class="courante-entry">
        <label>Personnes assistées <input id="pop-count" type="number" min="0" required></label>
        <button class="primary" type="submit">Enregistrer le comptage</button>
      </form>`;
  }

  function tableOrEmpty(rows, keys, action) {
    if (!rows.length) return `<p class="window-note">Aucun élément.</p>`;
    return `<table><thead><tr>${keys.map((key) => `<th>${key}</th>`).join("")}${action ? "<th></th>" : ""}</tr></thead>
      <tbody>${rows.map((row) => `<tr>${keys.map((key) => `<td>${MeshOP.escapeHtml(row[key] ?? "")}</td>`).join("")}${action ? `<td>${action(row)}</td>` : ""}</tr>`).join("")}</tbody></table>`;
  }

  function bindActions(view) {
    if (!view || view.dataset.bound === view.innerHTML.length.toString() && view.querySelector("form")?.dataset.bound) {
      /* rebound below */
    }
    view.querySelectorAll("form").forEach((form) => {
      if (form.dataset.bound) return;
      form.dataset.bound = "1";
      form.addEventListener("submit", (event) => onForm(event, form));
    });
    view.querySelectorAll("[data-correct]").forEach((button) => {
      button.onclick = async () => {
        const motif = window.prompt("Motif de la correction");
        const description = window.prompt("Description corrigée");
        if (!motif || !description) return;
        try {
          await MeshOP.api(`/api/courante/${button.dataset.correct}/correction`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ motif, description }),
          });
          await fillChrono();
        } catch (error) {
          document.getElementById("courante-detail").textContent = error.message;
        }
      };
    });
    const post = async (url, body) => {
      try {
        await MeshOP.api(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
        const panel = document.getElementById("panel-body");
        if (panel) await refreshWindow(panel);
      } catch (error) {
        const detail = document.getElementById("courante-detail");
        if (detail) detail.textContent = error.message;
      }
    };
    view.querySelectorAll("[data-demande-mission]").forEach((button) => {
      button.onclick = () => post(`/api/demandes/${button.dataset.demandeMission}/mission`);
    });
    view.querySelectorAll("[data-demande-refus]").forEach((button) => {
      button.onclick = () => {
        const justification = window.prompt("Justification du refus");
        if (!justification) return;
        post(`/api/demandes/${button.dataset.demandeRefus}`, { statut: "REFUSEE", justification });
      };
    });
    view.querySelectorAll("[data-mission-validate]").forEach((button) => {
      button.onclick = () => post(`/api/missions/${button.dataset.missionValidate}/statut`, { statut: "VALIDEE" });
    });
    view.querySelectorAll("[data-mission-assign]").forEach((button) => {
      button.onclick = () => {
        const select = view.querySelector(`[data-team-for="${button.dataset.missionAssign}"]`);
        post(`/api/missions/${button.dataset.missionAssign}/affectation`, { equipe_id: Number(select.value) });
      };
    });
    view.querySelectorAll("[data-mission-start]").forEach((button) => {
      button.onclick = () => post(`/api/missions/${button.dataset.missionStart}/statut`, { statut: "EN_COURS" });
    });
    view.querySelectorAll("[data-mission-engage]").forEach((button) => {
      button.onclick = () => {
        const select = view.querySelector(`[data-team-for="${button.dataset.missionEngage}"]`);
        post(`/api/missions/${button.dataset.missionEngage}/interventions`, { equipe_id: Number(select.value) });
      };
    });
    view.querySelectorAll("[data-mission-end]").forEach((button) => {
      button.onclick = () => post(`/api/missions/${button.dataset.missionEnd}/statut`, { statut: "TERMINEE" });
    });
    view.querySelectorAll("[data-moyen-engage]").forEach((button) => {
      button.onclick = () => post(`/api/moyens/${button.dataset.moyenEngage}/engagement`, {});
    });
    view.querySelectorAll("[data-moyen-free]").forEach((button) => {
      button.onclick = () => post(`/api/moyens/${button.dataset.moyenFree}/liberation`, {});
    });
  }

  async function onForm(event, form) {
    event.preventDefault();
    if (busy) return;
    busy = true;
    const detail = document.getElementById("courante-detail");
    try {
      if (form.id === "operation-form") {
        await MeshOP.api("/api/operations", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            nom: document.getElementById("operation-new-name").value,
            type_operation: document.getElementById("operation-new-type").value,
            activer: true,
          }),
        });
        const created = (await MeshOP.api("/api/operations/courante"));
        if (created.statut === "PREPARATION") {
          await MeshOP.api(`/api/operations/${created.id}/statut`, {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ statut: "ACTIVE" }),
          });
        }
      }
      if (form.id === "demande-form") {
        await MeshOP.api("/api/demandes", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            demandeur: document.getElementById("demande-demandeur").value,
            canal: document.getElementById("demande-canal").value,
            objet: document.getElementById("demande-objet").value,
            priorite: document.getElementById("demande-prio").value,
          }),
        });
      }
      if (form.id === "mission-form") {
        await MeshOP.api("/api/missions", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            description: document.getElementById("mission-desc").value,
            priorite: document.getElementById("mission-prio").value,
          }),
        });
      }
      if (form.id === "site-form") {
        const lat = document.getElementById("site-lat").value;
        const lon = document.getElementById("site-lon").value;
        await MeshOP.api("/api/sites", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            nom: document.getElementById("site-nom").value,
            type_site: document.getElementById("site-type").value,
            latitude: lat === "" ? null : Number(lat),
            longitude: lon === "" ? null : Number(lon),
          }),
        });
      }
      if (form.id === "moyen-form") {
        await MeshOP.api("/api/moyens", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            nom: document.getElementById("moyen-nom").value,
            type_moyen: document.getElementById("moyen-type").value,
            indicatif: document.getElementById("moyen-indicatif").value,
          }),
        });
      }
      if (form.id === "article-form") {
        await MeshOP.api("/api/articles", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ nom: document.getElementById("article-nom").value }),
        });
      }
      if (form.id === "stock-form") {
        await MeshOP.api("/api/stocks/mouvements", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            article_id: Number(document.getElementById("stock-article").value),
            quantite: Number(document.getElementById("stock-qty").value),
            type_mouvement: document.getElementById("stock-type").value,
          }),
        });
      }
      if (form.id === "pop-form") {
        await MeshOP.api("/api/populations/comptages", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ personnes: Number(document.getElementById("pop-count").value) }),
        });
      }
      if (detail) detail.textContent = "Enregistré.";
      const panel = document.getElementById("panel-body");
      if (panel) {
        panel.querySelectorAll("form").forEach((item) => { item.dataset.bound = ""; });
        await refreshWindow(panel);
      }
    } catch (error) {
      if (detail) detail.textContent = error.message;
    } finally {
      busy = false;
    }
  }

  return { mountPanel, mountMain, mountWindow, renderCompact };
})();
