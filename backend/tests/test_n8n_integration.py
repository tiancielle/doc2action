"""SAHub <-> n8n integration: webhook client (simulated HTTP), actions table, routes and filters."""
import logging
import os
from datetime import datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth import get_password_hash
from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models import Action, ActionState, DocumentType, Module, Resource, ResourceStatus, User, UserRole
from app.services import n8n_client, processing_service
from app.services.actions_service import parse_echeance, priorite
from app.services.document_extractor import ExtractionResult
from app.services.gemini_classifier import ClassificationResponse

DB_FILE = "./test_n8n_integration.db"
engine = create_engine(f"sqlite:///{DB_FILE}", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
TOKEN = "jeton-de-test"
HEADERS = {"X-Doc2action-Token": TOKEN}


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def day(n, hour=None):
    d = datetime.now().replace(second=0, microsecond=0) + timedelta(days=n)
    return d.strftime("%Y-%m-%d %H:%M") if hour is None else d.replace(hour=hour, minute=0).strftime("%Y-%m-%d %H:%M")


def date_only(n):
    return (datetime.now() + timedelta(days=n)).strftime("%Y-%m-%d")


def row(titre, echeance, type_="deadline", statut="valide", citation_verifiee="oui", confiance=0.9):
    """Same shape as a row of the n8n validation node."""
    return {"type": type_, "titre": titre, "echeance": echeance, "priorite": "x", "citation": f"« {titre} »",
            "citation_verifiee": citation_verifiee, "confiance": confiance, "flags": "", "statut": statut,
            "planifiable": "oui", "journee_entiere": "non", "debut": "", "fin": "", "resource_id": 1,
            "lien_sahub": "http://localhost:3000/resources/1"}


@pytest.fixture
def env(tmp_path, monkeypatch):
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(settings, "n8n_webhook_token", TOKEN)
    monkeypatch.setattr(settings, "n8n_webhook_url", "")
    db = TestingSessionLocal()
    admin = User(full_name="Admin", email="admin@t.com", hashed_password=get_password_hash("pw1234"),
                 role=UserRole.ADMIN, is_active=True)
    student = User(full_name="Etu", email="etu@t.com", hashed_password=get_password_hash("pw1234"),
                   role=UserRole.STUDENT, is_active=True)
    module = Module(name="GenAI Textuelle", code="GAI")
    db.add_all([admin, student, module])
    db.commit()

    def add_resource(name, status):
        path = tmp_path / name
        path.write_bytes(b"%PDF-1.4 test")
        r = Resource(title=name, original_filename=name, stored_filename=name, file_path=str(path), file_size=13,
                     mime_type="application/pdf", document_type=DocumentType.AUTRE, module_id=module.id,
                     uploaded_by_id=admin.id, status=status, file_sha256=f"sha-{name}",
                     extracted_text="L'examen final aura lieu le 12 décembre.")
        db.add(r)
        db.commit()
        return r.id

    ids = {"pub": add_resource("annonce.pdf", ResourceStatus.PUBLISHED),
           "draft": add_resource("brouillon.pdf", ResourceStatus.AWAITING_REVIEW)}
    module_id = module.id
    db.close()

    with TestClient(app) as client:
        def token(email):
            r = client.post("/api/v1/auth/login", data={"username": email, "password": "pw1234"})
            return {"Authorization": f"Bearer {r.json()['access_token']}"}
        yield client, token("admin@t.com"), token("etu@t.com"), ids, module_id

    app.dependency_overrides = {}
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)


# --- pure helpers ---

def test_parse_echeance():
    assert parse_echeance("2026-12-12 09:00") == (datetime(2026, 12, 12, 9, 0), True)
    assert parse_echeance("2026-12-12") == (datetime(2026, 12, 12), False)
    assert parse_echeance("") == (None, False)
    assert parse_echeance("demain") == (None, False)


def test_priorite_rules():
    now = datetime(2026, 11, 30, 10, 30)
    assert priorite(datetime(2026, 11, 30), False, now) == "urgent"            # today, no time: not overdue
    assert priorite(datetime(2026, 11, 30, 8, 0), True, now) == "en_retard"    # explicit time passed
    assert priorite(datetime(2026, 11, 29), False, now) == "en_retard"
    assert priorite(datetime(2026, 12, 5), False, now) == "bientot"
    assert priorite(datetime(2026, 12, 20), False, now) == "plus_tard"
    assert priorite(None, False, now) == "sans_date"


# --- SAHub -> n8n webhook (simulated HTTP) ---

class FakeResource:
    id = 42
    title = "Annonce GenAI"
    extracted_text = "texte " * 10


def test_build_payload():
    p = n8n_client.build_payload(FakeResource(), "GenAI Textuelle")
    assert p["resource_id"] == 42 and p["titre"] == "Annonce GenAI" and p["module"] == "GenAI Textuelle"
    assert p["texte"].startswith("texte") and p["url"].endswith("/resources/42")
    assert p["callback_url"].endswith("/api/v1/integrations/n8n/actions")


def test_send_posts_payload_with_token(monkeypatch):
    monkeypatch.setattr(settings, "n8n_webhook_url", "http://n8n.test/webhook/doc2action")
    monkeypatch.setattr(settings, "n8n_webhook_token", TOKEN)
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append((url, json, headers))
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(n8n_client.httpx, "post", fake_post)
    assert n8n_client.send_to_n8n({"resource_id": 1}) is True
    assert calls == [("http://n8n.test/webhook/doc2action", {"resource_id": 1}, {"X-Doc2action-Token": TOKEN})]


def test_send_with_empty_url_only_warns(monkeypatch, caplog):
    monkeypatch.setattr(settings, "n8n_webhook_url", "")
    monkeypatch.setattr(n8n_client.httpx, "post", lambda *a, **k: pytest.fail("must not call n8n"))
    with caplog.at_level(logging.WARNING):
        assert n8n_client.send_to_n8n({"resource_id": 1}) is False
        assert n8n_client.notify_document_classified(FakeResource(), "M") is None
    assert "N8N_WEBHOOK_URL vide" in caplog.text


@pytest.mark.parametrize("error", [httpx.ConnectError("refused"), httpx.ReadTimeout("slow")])
def test_send_when_n8n_is_down_only_warns(monkeypatch, caplog, error):
    monkeypatch.setattr(settings, "n8n_webhook_url", "http://n8n.test/webhook/doc2action")

    def fake_post(*a, **k):
        raise error

    monkeypatch.setattr(n8n_client.httpx, "post", fake_post)
    with caplog.at_level(logging.WARNING):
        assert n8n_client.send_to_n8n({"resource_id": 1}) is False
    assert "n8n injoignable" in caplog.text


def test_send_when_n8n_rejects_token(monkeypatch, caplog):
    monkeypatch.setattr(settings, "n8n_webhook_url", "http://n8n.test/webhook/doc2action")
    monkeypatch.setattr(n8n_client.httpx, "post",
                        lambda url, **k: httpx.Response(403, text="Authorization data is wrong!",
                                                        request=httpx.Request("POST", url)))
    with caplog.at_level(logging.WARNING):
        assert n8n_client.send_to_n8n({"resource_id": 1}) is False
    assert "HTTP 403" in caplog.text


def test_notify_runs_in_background(monkeypatch):
    monkeypatch.setattr(settings, "n8n_webhook_url", "http://n8n.test/webhook/doc2action")
    sent = []
    monkeypatch.setattr(n8n_client.httpx, "post",
                        lambda url, json, **k: sent.append(json) or httpx.Response(200, request=httpx.Request("POST", url)))
    future = n8n_client.notify_document_classified(FakeResource(), "GenAI Textuelle")
    assert future.result(timeout=5) is True and sent[0]["resource_id"] == 42


def _fake_pipeline(monkeypatch, module_id):
    monkeypatch.setattr(processing_service, "extract_text", lambda path, mime: ExtractionResult("Texte de l'annonce", True))
    monkeypatch.setattr(processing_service.classifier, "classify", lambda req: ClassificationResponse(
        suggested_title="Annonce GenAI", document_type="autre", suggested_module_id=module_id,
        description="Annonce", confidence=0.9, reasoning="test", requires_review=True))


def test_classification_sends_document_to_n8n(env, monkeypatch):
    client, admin, _, ids, module_id = env
    _fake_pipeline(monkeypatch, module_id)
    sent = []
    monkeypatch.setattr(processing_service, "notify_document_classified",
                        lambda resource, module_name: sent.append((resource.id, module_name)))
    assert client.post(f"/api/v1/resources/{ids['draft']}/analyze", headers=admin).status_code == 200
    assert sent == [(ids["draft"], "GenAI Textuelle")]


def test_classification_succeeds_even_if_n8n_fails(env, monkeypatch):
    client, admin, _, ids, module_id = env
    _fake_pipeline(monkeypatch, module_id)

    def boom(*a):
        raise RuntimeError("n8n down")

    monkeypatch.setattr(processing_service, "notify_document_classified", boom)
    r = client.post(f"/api/v1/resources/{ids['draft']}/analyze", headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "awaiting_review"


# --- n8n -> SAHub: reception endpoint ---

def post_actions(client, resource_id, rows, headers=HEADERS):
    return client.post("/api/v1/integrations/n8n/actions", json={"resource_id": resource_id, "actions": rows},
                       headers=headers)


def test_reception_requires_token(env, monkeypatch):
    client, _, _, ids, _ = env
    assert post_actions(client, ids["pub"], [], headers={}).status_code == 401
    assert post_actions(client, ids["pub"], [], headers={"X-Doc2action-Token": "faux"}).status_code == 401
    monkeypatch.setattr(settings, "n8n_webhook_token", "")
    assert post_actions(client, ids["pub"], []).status_code == 503


def test_reception_unknown_resource(env):
    client, _, _, _, _ = env
    assert post_actions(client, 9999, []).status_code == 404


def test_reception_is_idempotent_and_keeps_done_state(env):
    client, admin, _, ids, module_id = env
    rows = [row("Examen final", day(12, 9), "examen"), row("Rendre le TD2", date_only(1)),
            row("Carte d'étudiant", "", "info"), row("Aucune action détectée", "", "aucune")]
    r = post_actions(client, ids["pub"], rows)
    assert r.status_code == 200 and r.json() == {"resource_id": ids["pub"], "created": 3, "updated": 0, "deleted": 0}

    actions = client.get(f"/api/v1/resources/{ids['pub']}/actions", headers=admin).json()
    assert [a["titre"] for a in actions] == ["Rendre le TD2", "Examen final", "Carte d'étudiant"]  # by date, undated last
    td2 = actions[0]
    assert td2["priorite"] == "urgent" and td2["heure_connue"] is False and td2["module_id"] == module_id
    assert actions[1]["heure_connue"] is True and actions[1]["citation_verifiee"] is True
    assert client.patch(f"/api/v1/actions/{td2['id']}", json={"fait": True}, headers=admin).json()["fait"] is True

    # n8n sends the same result again (retry): no duplicate, "fait" kept
    r = post_actions(client, ids["pub"], rows)
    assert r.json() == {"resource_id": ids["pub"], "created": 0, "updated": 3, "deleted": 0}
    again = client.get(f"/api/v1/resources/{ids['pub']}/actions", headers=admin).json()
    assert len(again) == 3 and next(a for a in again if a["titre"] == "Rendre le TD2")["fait"] is True

    # a new analysis without the info line: it is removed
    r = post_actions(client, ids["pub"], rows[:2])
    assert r.json()["deleted"] == 1


def test_list_filters_and_student_visibility(env):
    client, admin, student, ids, _ = env
    post_actions(client, ids["pub"], [
        row("Demain", date_only(1)),
        row("Dans 5 jours", date_only(5)),
        row("Passée", date_only(-3)),
        row("Douteuse", date_only(20), statut="a_verifier", citation_verifiee="non", confiance=0.4),
    ])
    post_actions(client, ids["draft"], [row("Brouillon", date_only(2))])

    titles = lambda r: [a["titre"] for a in r.json()]
    assert titles(client.get("/api/v1/actions", headers=admin)) == ["Passée", "Demain", "Brouillon", "Dans 5 jours", "Douteuse"]
    assert titles(client.get("/api/v1/actions?filtre=a_venir", headers=admin)) == ["Demain", "Brouillon", "Dans 5 jours", "Douteuse"]
    assert titles(client.get("/api/v1/actions?filtre=urgent", headers=admin)) == ["Demain", "Brouillon"]
    assert titles(client.get("/api/v1/actions?filtre=a_verifier", headers=admin)) == ["Douteuse"]
    assert client.get("/api/v1/actions?filtre=nimporte", headers=admin).status_code == 422

    # students only see actions of published documents
    student_list = client.get("/api/v1/actions", headers=student).json()
    assert "Brouillon" not in [a["titre"] for a in student_list]
    assert student_list[0]["resource_title"] == "annonce.pdf" and student_list[0]["module_name"] == "GenAI Textuelle"
    assert client.get(f"/api/v1/resources/{ids['draft']}/actions", headers=student).status_code == 403

    # "fait" is personal: it leaves the student's "a_venir", not the admin's
    demain = next(a for a in student_list if a["titre"] == "Demain")
    assert client.patch(f"/api/v1/actions/{demain['id']}", json={"fait": True}, headers=student).json()["fait"] is True
    assert "Demain" not in titles(client.get("/api/v1/actions?filtre=a_venir", headers=student))
    assert "Demain" in titles(client.get("/api/v1/actions?filtre=a_venir", headers=admin))
    # a student cannot correct a course action (only "fait")
    assert client.patch(f"/api/v1/actions/{demain['id']}", json={"titre": "X"}, headers=student).status_code == 403


def test_actions_require_login_and_are_deleted_with_resource(env):
    client, admin, _, ids, _ = env
    assert client.get("/api/v1/actions").status_code == 401
    post_actions(client, ids["pub"], [row("Examen", date_only(3), "examen")])
    action_id = client.get(f"/api/v1/resources/{ids['pub']}/actions", headers=admin).json()[0]["id"]
    client.patch(f"/api/v1/actions/{action_id}", json={"fait": True}, headers=admin)
    assert client.delete(f"/api/v1/resources/{ids['pub']}", headers=admin).status_code == 200
    db = TestingSessionLocal()
    assert db.query(Action).count() == 0 and db.query(ActionState).count() == 0
    db.close()
