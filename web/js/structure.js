const Structure = (() => {
  const TYPES = {
    AASC: "AASC",
    COLLECTIVITE: "Collectivité",
    TIERS_LIEU: "Tiers-lieu",
    ASSOCIATION: "Association",
    AUTRE: "Autre",
  };

  function options(selected) {
    return Object.entries(TYPES).map(([value, label]) =>
      `<option value="${value}" ${value === selected ? "selected" : ""}>${label}</option>`
    ).join("");
  }

  async function mount(body) {
    if (body.dataset.structure) return;
    body.dataset.structure = "1";
    body.innerHTML = `
      <p class="help">Fiche de la structure qui tient le poste. Les contacts sont ceux de la structure, jamais des coordonnées personnelles. Tant que les rôles nommés ne sont pas en place, seul le poste connecté peut modifier cette fiche. Chaque changement est tracé.</p>
      <div id="structure-logo" class="structure-logo"></div>
      <form id="structure-form" class="courante-entry">
        <label>Nom officiel <input id="st-nom-officiel" maxlength="160" required></label>
        <label>Nom court <input id="st-nom-court" maxlength="80"></label>
        <label>Type <select id="st-type">${options("AUTRE")}</select></label>
        <label class="wide">Adresse <input id="st-adresse" maxlength="240"></label>
        <label>Téléphone de la structure <input id="st-telephone" maxlength="40"></label>
        <label>Courriel de la structure <input id="st-courriel" maxlength="120"></label>
        <label>Site <input id="st-site" maxlength="160"></label>
        <label>SIREN <input id="st-siren" maxlength="9" inputmode="numeric"></label>
        <label>RNA <input id="st-rna" maxlength="10"></label>
        <label>Agrément <input id="st-agrement" maxlength="80"></label>
        <label>Fonction signataire <input id="st-fonction" maxlength="80" placeholder="Président, maire, responsable…"></label>
        <label class="wide">Mention de diffusion <input id="st-mention" maxlength="240"></label>
        <label class="wide">Motif de la modification <input id="st-motif" maxlength="500" required></label>
        <button class="primary" type="submit">Enregistrer la fiche</button>
      </form>
      <form id="structure-logo-form" class="courante-entry">
        <label class="wide">Logo local (PNG, JPEG ou WebP, 1 Mo maximum)
          <input id="st-logo" type="file" accept="image/png,image/jpeg,image/webp">
        </label>
        <label class="wide">Motif du logo <input id="st-logo-motif" maxlength="500" required></label>
        <button type="submit">Enregistrer le logo</button>
      </form>
      <p id="structure-detail" class="help"></p>
      <h2>Historique des modifications</h2>
      <div id="structure-history"></div>`;
    document.getElementById("structure-form").addEventListener("submit", save);
    document.getElementById("structure-logo-form").addEventListener("submit", saveLogo);
    await fill();
  }

  async function fill() {
    const fiche = await MeshOP.api("/api/structure");
    document.getElementById("st-nom-officiel").value = fiche.nom_officiel || "";
    document.getElementById("st-nom-court").value = fiche.nom_court || "";
    document.getElementById("st-type").value = fiche.type_structure || "AUTRE";
    document.getElementById("st-adresse").value = fiche.adresse || "";
    document.getElementById("st-telephone").value = fiche.telephone || "";
    document.getElementById("st-courriel").value = fiche.courriel || "";
    document.getElementById("st-site").value = fiche.site_web || "";
    document.getElementById("st-siren").value = fiche.siren || "";
    document.getElementById("st-rna").value = fiche.rna || "";
    document.getElementById("st-agrement").value = fiche.agrement || "";
    document.getElementById("st-fonction").value = fiche.fonction_signataire || "";
    document.getElementById("st-mention").value = fiche.mention_diffusion || "";
    const logo = document.getElementById("structure-logo");
    logo.innerHTML = fiche.logo
      ? `<img src="${fiche.logo_url}?t=${Date.now()}" alt="Logo de la structure">`
      : `<p class="window-note">Aucun logo enregistré.</p>`;
    const rows = await MeshOP.api("/api/structure/historique");
    const history = document.getElementById("structure-history");
    history.innerHTML = rows.length ? `<table>
      <thead><tr><th>Heure</th><th>Champ</th><th>Avant</th><th>Après</th><th>Motif</th></tr></thead>
      <tbody>${rows.map((row) => `<tr>
        <td>${MeshOP.escapeHtml(MeshOP.formatWhen(row.date_modification))}</td>
        <td>${MeshOP.escapeHtml(row.champ)}</td>
        <td>${MeshOP.escapeHtml(row.ancienne_valeur)}</td>
        <td>${MeshOP.escapeHtml(row.nouvelle_valeur)}</td>
        <td>${MeshOP.escapeHtml(row.motif)}</td>
      </tr>`).join("")}</tbody>
    </table>` : `<p class="window-note">Aucune modification enregistrée.</p>`;
  }

  async function save(event) {
    event.preventDefault();
    const detail = document.getElementById("structure-detail");
    try {
      await MeshOP.api("/api/structure", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          nom_officiel: document.getElementById("st-nom-officiel").value,
          nom_court: document.getElementById("st-nom-court").value,
          type_structure: document.getElementById("st-type").value,
          adresse: document.getElementById("st-adresse").value,
          telephone: document.getElementById("st-telephone").value,
          courriel: document.getElementById("st-courriel").value,
          site_web: document.getElementById("st-site").value,
          siren: document.getElementById("st-siren").value,
          rna: document.getElementById("st-rna").value,
          agrement: document.getElementById("st-agrement").value,
          fonction_signataire: document.getElementById("st-fonction").value,
          mention_diffusion: document.getElementById("st-mention").value,
          motif: document.getElementById("st-motif").value,
        }),
      });
      document.getElementById("st-motif").value = "";
      detail.textContent = "Fiche enregistrée.";
      await fill();
    } catch (error) {
      detail.textContent = error.message;
    }
  }

  async function saveLogo(event) {
    event.preventDefault();
    const detail = document.getElementById("structure-detail");
    const file = document.getElementById("st-logo").files[0];
    const motif = document.getElementById("st-logo-motif").value.trim();
    if (!file) {
      detail.textContent = "Choisissez un fichier de logo.";
      return;
    }
    if (!motif) {
      detail.textContent = "Le motif de modification est requis.";
      return;
    }
    try {
      const response = await fetch(`/api/structure/logo?motif=${encodeURIComponent(motif)}`, {
        method: "POST",
        headers: { "Content-Type": file.type },
        body: file,
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Erreur ${response.status}`);
      document.getElementById("st-logo").value = "";
      document.getElementById("st-logo-motif").value = "";
      detail.textContent = "Logo enregistré.";
      await fill();
    } catch (error) {
      detail.textContent = error.message;
    }
  }

  return { mount };
})();
