"""Routes HTTP de la main courante opérationnelle."""

from __future__ import annotations

from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from meshop.courante import Courante
from meshop.structure import TYPES_STRUCTURE


class OperationIn(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    type_operation: str
    description: str = ""
    niveau_activation: str = ""
    date_debut_prevue: str | None = None
    date_fin_prevue: str | None = None
    activer: bool = False


class OperationUpdate(BaseModel):
    nom: str | None = None
    type_operation: str | None = None
    description: str | None = None


class StatutIn(BaseModel):
    statut: str


class EntryIn(BaseModel):
    operation_id: int | None = None
    date_fait: str | None = None
    date_reception: str | None = None
    categorie: str = "INFO"
    priorite: str = "NORMALE"
    origine_type: str = "poste"
    origine_reference: str = ""
    titre: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=4000)
    site_id: int | None = None
    mission_id: int | None = None
    confidentialite: str = "NORMALE"


class CorrectionIn(BaseModel):
    motif: str = Field(min_length=1, max_length=500)
    titre: str | None = None
    description: str | None = None
    categorie: str | None = None
    priorite: str | None = None
    date_fait: str | None = None


class LinkIn(BaseModel):
    entree_cible_id: int
    type_lien: str


class SiteIn(BaseModel):
    nom: str
    type_site: str
    adresse: str = ""
    commune: str = ""
    code_insee: str = ""
    latitude: float | None = None
    longitude: float | None = None
    capacite: int | None = None
    operation_id: int | None = None


class DemandeIn(BaseModel):
    demandeur: str
    objet: str
    canal: str = "AUTRE"
    priorite: str = "NORMALE"
    site_id: int | None = None
    date_reception: str | None = None
    operation_id: int | None = None


class DemandeUpdate(BaseModel):
    statut: str | None = None
    priorite: str | None = None
    justification: str = ""


class MissionIn(BaseModel):
    description: str
    type_mission: str = "INTERVENTION"
    priorite: str = "NORMALE"
    site_id: int | None = None
    demande_id: int | None = None
    operation_id: int | None = None


class AssignIn(BaseModel):
    equipe_id: int


class InterventionIn(BaseModel):
    equipe_id: int


class InterventionUpdate(BaseModel):
    statut: str | None = None
    compte_rendu: str = ""
    resultat: str = ""


class CommunicationIn(BaseModel):
    canal: str
    contenu: str
    emetteur: str = ""
    destinataire: str = ""
    objet: str = ""
    date_communication: str | None = None
    operation_id: int | None = None


class MoyenIn(BaseModel):
    nom: str
    type_moyen: str
    indicatif: str = ""


class EngagementIn(BaseModel):
    operation_id: int | None = None
    mission_id: int | None = None
    equipe_id: int | None = None


class ArticleIn(BaseModel):
    nom: str
    unite: str = "unité"


class StockIn(BaseModel):
    article_id: int
    quantite: int
    type_mouvement: str
    site_id: int | None = None
    operation_id: int | None = None
    motif: str = ""


class StructureIn(BaseModel):
    nom_officiel: str = Field(min_length=1, max_length=160)
    nom_court: str = ""
    type_structure: str = "AUTRE"
    adresse: str = ""
    telephone: str = ""
    courriel: str = ""
    site_web: str = ""
    siren: str = ""
    rna: str = ""
    agrement: str = ""
    fonction_signataire: str = ""
    mention_diffusion: str = ""
    motif: str = Field(min_length=1, max_length=500)


class CountIn(BaseModel):
    personnes: int
    site_id: int | None = None
    commentaire: str = ""
    date_comptage: str | None = None
    operation_id: int | None = None


def build_router(courante: Courante, emit: Callable[[str, Any], None]) -> APIRouter:
    router = APIRouter()

    def call(action: Callable[[], Any], event: str | None = None) -> Any:
        try:
            result = action()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if event:
            emit(event, result if isinstance(result, dict) else {"ok": True})
        return result

    @router.get("/api/operations")
    def operations() -> list[dict[str, Any]]:
        return call(courante.list_operations)

    @router.get("/api/operations/courante")
    def operation_courante() -> dict[str, Any]:
        return call(courante.current_operation)

    @router.post("/api/operations")
    def create_operation(payload: OperationIn) -> dict[str, Any]:
        return call(lambda: courante.create_operation(payload.model_dump()), "operation")

    @router.get("/api/operations/{operation_id}")
    def operation(operation_id: int) -> dict[str, Any]:
        return call(lambda: courante.get_operation(operation_id))

    @router.post("/api/operations/{operation_id}")
    def update_operation(operation_id: int, payload: OperationUpdate) -> dict[str, Any]:
        return call(lambda: courante.update_operation(operation_id, payload.model_dump(exclude_none=True)), "operation")

    @router.post("/api/operations/{operation_id}/statut")
    def operation_status(operation_id: int, payload: StatutIn) -> dict[str, Any]:
        return call(lambda: courante.change_operation_status(operation_id, payload.statut), "operation")

    @router.post("/api/operations/{operation_id}/courante")
    def set_current(operation_id: int) -> dict[str, Any]:
        return call(lambda: courante.activate_current(operation_id), "operation")

    @router.get("/api/courante/categories")
    def categories() -> list[dict[str, Any]]:
        return call(courante.list_categories)

    @router.get("/api/courante")
    def entries(
        operation_id: int | None = None,
        q: str | None = None,
        categorie: str | None = None,
        priorite: str | None = None,
        statut: str | None = None,
        site_id: int | None = None,
        mission_id: int | None = None,
        auteur_id: int | None = None,
        depuis: str | None = None,
        jusqua: str | None = None,
        consultation: int | None = None,
    ) -> list[dict[str, Any]]:
        return call(lambda: courante.list_entries({
            "operation_id": operation_id,
            "q": q,
            "categorie": categorie,
            "priorite": priorite,
            "statut": statut,
            "site_id": site_id,
            "mission_id": mission_id,
            "auteur_id": auteur_id,
            "depuis": depuis,
            "jusqua": jusqua,
            "consultation": consultation,
        }))

    @router.post("/api/courante")
    def create_entry(payload: EntryIn) -> dict[str, Any]:
        return call(lambda: courante.create_entry(payload.model_dump()), "courante")

    @router.get("/api/courante/export.csv")
    def export_csv(
        operation_id: int | None = None,
        q: str | None = None,
        categorie: str | None = None,
        priorite: str | None = None,
        statut: str | None = None,
    ) -> Response:
        try:
            content = courante.export_csv({
                "operation_id": operation_id,
                "q": q,
                "categorie": categorie,
                "priorite": priorite,
                "statut": statut,
            })
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Response(
            content="\ufeff" + content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=main-courante.csv"},
        )

    @router.get("/api/courante/export.pdf")
    def export_pdf(
        operation_id: int | None = None,
        q: str | None = None,
        categorie: str | None = None,
        priorite: str | None = None,
        statut: str | None = None,
    ) -> Response:
        try:
            content = courante.export_pdf({
                "operation_id": operation_id,
                "q": q,
                "categorie": categorie,
                "priorite": priorite,
                "statut": statut,
            })
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=main-courante.pdf"},
        )

    @router.get("/api/structure")
    def structure() -> dict[str, Any]:
        return call(lambda: courante.structure.get(log_consultation=True))

    @router.get("/api/structure/historique")
    def structure_history() -> list[dict[str, Any]]:
        return call(courante.structure.historique)

    @router.get("/api/structure/types")
    def structure_types() -> list[str]:
        return list(TYPES_STRUCTURE)

    @router.post("/api/structure")
    def update_structure(payload: StructureIn) -> dict[str, Any]:
        return call(lambda: courante.structure.update(payload.model_dump()), "structure")

    @router.get("/api/structure/logo")
    def structure_logo() -> FileResponse:
        path = courante.structure.logo_path()
        if path is None:
            raise HTTPException(status_code=404, detail="Aucun logo enregistré")
        media = {".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp"}.get(path.suffix, "application/octet-stream")
        return FileResponse(path, media_type=media)

    @router.post("/api/structure/logo")
    async def save_structure_logo(request: Request, motif: str = Query(min_length=1, max_length=500)) -> dict[str, Any]:
        content = await request.body()
        content_type = request.headers.get("content-type", "")
        return call(lambda: courante.structure.save_logo(content, content_type, motif), "structure")

    @router.get("/api/courante/{entry_id}")
    def entry(entry_id: int) -> dict[str, Any]:
        return call(lambda: courante.get_entry(entry_id))

    @router.post("/api/courante/{entry_id}/correction")
    def correct(entry_id: int, payload: CorrectionIn) -> dict[str, Any]:
        return call(lambda: courante.correct_entry(entry_id, payload.model_dump()), "courante")

    @router.post("/api/courante/{entry_id}/liens")
    def link(entry_id: int, payload: LinkIn) -> dict[str, Any]:
        return call(lambda: courante.add_link(entry_id, payload.entree_cible_id, payload.type_lien), "courante")

    @router.delete("/api/courante/{entry_id}")
    def delete_entry(entry_id: int) -> None:
        call(courante.refuse_delete)

    @router.get("/api/tableau")
    def dashboard() -> dict[str, Any]:
        return call(courante.dashboard)

    @router.get("/api/sites")
    def sites(operation_id: int | None = None) -> list[dict[str, Any]]:
        return call(lambda: courante.list_sites(operation_id))

    @router.post("/api/sites")
    def create_site(payload: SiteIn) -> dict[str, Any]:
        return call(lambda: courante.create_site(payload.model_dump()), "site")

    @router.get("/api/demandes")
    def demandes(operation_id: int | None = None) -> list[dict[str, Any]]:
        return call(lambda: courante.list_demandes(operation_id))

    @router.post("/api/demandes")
    def create_demande(payload: DemandeIn) -> dict[str, Any]:
        return call(lambda: courante.create_demande(payload.model_dump()), "demande")

    @router.post("/api/demandes/{demande_id}")
    def update_demande(demande_id: int, payload: DemandeUpdate) -> dict[str, Any]:
        return call(lambda: courante.update_demande(demande_id, payload.model_dump(exclude_none=True)), "demande")

    @router.post("/api/demandes/{demande_id}/mission")
    def demande_mission(demande_id: int) -> dict[str, Any]:
        return call(lambda: courante.demande_to_mission(demande_id), "mission")

    @router.get("/api/missions")
    def missions(operation_id: int | None = None) -> list[dict[str, Any]]:
        return call(lambda: courante.list_missions(operation_id))

    @router.post("/api/missions")
    def create_mission(payload: MissionIn) -> dict[str, Any]:
        return call(lambda: courante.create_mission(payload.model_dump()), "mission")

    @router.post("/api/missions/{mission_id}/statut")
    def mission_status(mission_id: int, payload: StatutIn) -> dict[str, Any]:
        return call(lambda: courante.change_mission_status(mission_id, payload.statut), "mission")

    @router.post("/api/missions/{mission_id}/affectation")
    def mission_assign(mission_id: int, payload: AssignIn) -> dict[str, Any]:
        return call(lambda: courante.assign_mission(mission_id, payload.equipe_id), "mission")

    @router.post("/api/missions/{mission_id}/interventions")
    def engage(mission_id: int, payload: InterventionIn) -> dict[str, Any]:
        return call(lambda: courante.engage_team(mission_id, payload.equipe_id), "intervention")

    @router.get("/api/interventions")
    def interventions(mission_id: int | None = Query(default=None)) -> list[dict[str, Any]]:
        return call(lambda: courante.list_interventions(mission_id))

    @router.post("/api/interventions/{intervention_id}")
    def update_intervention(intervention_id: int, payload: InterventionUpdate) -> dict[str, Any]:
        return call(lambda: courante.update_intervention(intervention_id, payload.model_dump()), "intervention")

    @router.get("/api/communications")
    def communications(operation_id: int | None = None) -> list[dict[str, Any]]:
        return call(lambda: courante.list_communications(operation_id))

    @router.post("/api/communications")
    def create_communication(payload: CommunicationIn) -> dict[str, Any]:
        return call(lambda: courante.create_communication(payload.model_dump()), "communication")

    @router.post("/api/communications/{comm_id}/courante")
    def communication_entry(comm_id: int) -> dict[str, Any]:
        return call(lambda: courante.communication_to_entry(comm_id), "courante")

    @router.get("/api/moyens")
    def moyens() -> list[dict[str, Any]]:
        return call(courante.list_moyens)

    @router.post("/api/moyens")
    def create_moyen(payload: MoyenIn) -> dict[str, Any]:
        return call(lambda: courante.create_moyen(payload.model_dump()), "moyen")

    @router.post("/api/moyens/{moyen_id}/engagement")
    def engage_moyen(moyen_id: int, payload: EngagementIn) -> dict[str, Any]:
        return call(lambda: courante.engage_moyen(moyen_id, payload.model_dump()), "moyen")

    @router.post("/api/moyens/{moyen_id}/liberation")
    def release_moyen(moyen_id: int) -> dict[str, Any]:
        return call(lambda: courante.release_moyen(moyen_id), "moyen")

    @router.get("/api/stocks")
    def stocks() -> list[dict[str, Any]]:
        return call(courante.list_stocks)

    @router.post("/api/articles")
    def create_article(payload: ArticleIn) -> dict[str, Any]:
        return call(lambda: courante.create_article(payload.nom, payload.unite), "stock")

    @router.post("/api/stocks/mouvements")
    def move_stock(payload: StockIn) -> dict[str, Any]:
        return call(lambda: courante.move_stock(payload.model_dump()), "stock")

    @router.post("/api/populations/comptages")
    def add_count(payload: CountIn) -> dict[str, Any]:
        return call(lambda: courante.add_count(payload.model_dump()), "population")

    return router
