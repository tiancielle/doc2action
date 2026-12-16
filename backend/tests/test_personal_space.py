"""Espace personnel (LifeOS dans SAHub) : sources perso, extraction + validation déterministe, revue,
confidentialité, planning, export agenda. Le LLM est simulé (aucun appel réseau)."""
import json
import os
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth import get_password_hash
from app.database import Base, get_db
from app.main import app
from app.models import Action, ActionState, Module, PersonalSource, User, UserRole
from app.services import personal_extraction

DB_FILE = "./test_personal_space.db"
engine = create_engine(f"sqlite:///{DB_FILE}", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

TODAY = date.today()
IN_5 = TODAY + timedelta(days=5)
IN_9 = TODAY + timedelta(days=9)

WHATSAPP = (f"[Groupe 5IASDR] Rappel : le rapport de Computer Vision est à rendre le {IN_5:%d/%m/%Y} à 23h59.\n"
            f"Contrôle de Big Data le {IN_9:%d/%m/%Y} à 9h en amphi.\n"
            "Réunion de projet demain 14h salle B12.\nQui vient au foot ce soir ?")


def raw(*actions):
    return json.dumps({"actions": list(actions)})


def act(title, kind, evidence, iso=None, text=None, course=None, confidence=0.9):
    return {"title": title, "course": course, "kind": kind, "deadline_iso": iso, "deadline_text": text,
            "evidence": evidence, "confidence": confidence}


WHATSAPP_EXTRACTION = raw(
    act("Rendre le rapport de Computer Vision", "deadline", "le rapport de Computer Vision est à rendre",
        iso=f"{IN_5:%Y-%m-%d}T23:59", course="Computer Vision"),
    act("Réviser le contrôle de Big Data", "exam", f"Contrôle de Big Data le {IN_9:%d/%m/%Y} à 9h",
        iso=f"{IN_9:%Y-%m-%d}T09:00", course="Big Data"),
    act("Réunion de projet", "meeting", "Réunion de projet demain 14h salle B12", text="demain 14h"),
    act("Préparer les slides", "task", "Préparez 10 slides pour lundi", iso=f"{IN_5:%Y-%m-%d}", confidence=0.4),
)


class FakeProvider:
    """Provider LLM simulé : renvoie la réponse programmée (ou lève l'erreur programmée)."""
    name = "fake"
    models = ["fake-model"]

    def __init__(self):
        self.responses = []
        self.calls = 0

    def is_enabled(self):
        return True

    def generate_json(self, system_prompt, user_prompt, temperature, json_schema=None, model=None):
        self.calls += 1
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class FakeHTTPError(Exception):
    code = 401  # non-retryable


@pytest.fixture
def env(monkeypatch):
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db
    provider = FakeProvider()
    monkeypatch.setattr(personal_extraction, "_provider", provider)
    db = TestingSessionLocal()
    users = [User(full_name=n, email=f"{n}@t.com", hashed_password=get_password_hash("pw1234"), role=r, is_active=True)
             for n, r in (("alice", UserRole.STUDENT), ("bob", UserRole.STUDENT), ("admin", UserRole.ADMIN))]
    db.add_all(users + [Module(name="Computer Vision", code="CV301"), Module(name="Big Data", code="BD501")])
    db.commit()
    db.close()
    with TestClient(app) as client:
        def token(name):
            r = client.post("/api/v1/auth/login", data={"username": f"{name}@t.com", "password": "pw1234"})
            return {"Authorization": f"Bearer {r.json()['access_token']}"}
        yield client, provider, token("alice"), token("bob")
    app.dependency_overrides = {}
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def deposit(client, headers, texte=WHATSAPP, canal="whatsapp", titre="Groupe WhatsApp"):
    return client.post("/api/v1/me/sources", data={"canal": canal, "titre": titre, "texte": texte}, headers=headers)


def by_title(actions):
    return {a["titre"]: a for a in actions}


def test_extraction_and_deterministic_validation(env):
    client, provider, alice, _ = env
    provider.responses = [WHATSAPP_EXTRACTION]
    r = deposit(client, alice)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source"]["statut"] == "traitee" and body["source"]["nb_actions"] == 4
    a = by_title(body["actions"])

    rapport = a["Rendre le rapport de Computer Vision"]
    assert rapport["statut"] == "valide" and rapport["citation_verifiee"] and rapport["heure_connue"]
    assert rapport["module_name"] == "Computer Vision" and rapport["origine"] == "perso"
    assert rapport["echeance"].startswith(f"{IN_5:%Y-%m-%d}T23:59") and rapport["effort_min"] == 120
    assert a["Réviser le contrôle de Big Data"]["type"] == "examen" and a["Réviser le contrôle de Big Data"]["effort_min"] == 240

    # relative date resolved by LifeOS code (not by the LLM) -> to check
    reunion = a["Réunion de projet"]
    assert reunion["echeance"].startswith(f"{TODAY + timedelta(days=1):%Y-%m-%d}T14:00")
    assert reunion["statut"] == "a_verifier" and "relative_date_resolved" in reunion["flags"]

    # hallucinated quote + low confidence -> to check
    slides = a["Préparer les slides"]
    assert slides["citation_verifiee"] is False and slides["statut"] == "a_verifier"
    assert "evidence_not_in_source" in slides["flags"] and "low_confidence" in slides["flags"]


def test_personal_actions_are_private(env):
    client, provider, alice, bob = env
    provider.responses = [WHATSAPP_EXTRACTION]
    body = deposit(client, alice).json()
    action_id, source_id = body["actions"][0]["id"], body["source"]["id"]

    assert client.get("/api/v1/me/sources", headers=bob).json() == []
    assert client.get("/api/v1/actions", headers=bob).json() == []
    assert client.patch(f"/api/v1/actions/{action_id}", json={"fait": True}, headers=bob).status_code == 404
    assert client.delete(f"/api/v1/actions/{action_id}", headers=bob).status_code == 404
    assert client.delete(f"/api/v1/me/sources/{source_id}", headers=bob).status_code == 404
    assert len(client.get("/api/v1/actions?origine=perso", headers=alice).json()) == 4


def test_review_validate_edit_reject(env):
    client, provider, alice, _ = env
    provider.responses = [WHATSAPP_EXTRACTION]
    a = by_title(deposit(client, alice).json()["actions"])
    assert len(client.get("/api/v1/actions?filtre=a_verifier", headers=alice).json()) == 2

    # validate the meeting after correcting its time
    reunion = a["Réunion de projet"]
    new_date = f"{TODAY + timedelta(days=1):%Y-%m-%d}T15:30:00"
    r = client.patch(f"/api/v1/actions/{reunion['id']}", json={"statut": "valide", "echeance": new_date}, headers=alice)
    assert r.status_code == 200 and r.json()["statut"] == "valide" and r.json()["echeance"].startswith(new_date)

    # reject the hallucinated one
    assert client.delete(f"/api/v1/actions/{a['Préparer les slides']['id']}", headers=alice).status_code == 200
    assert client.get("/api/v1/actions?filtre=a_verifier", headers=alice).json() == []
    assert client.patch(f"/api/v1/actions/{reunion['id']}", json={"statut": "nimporte"}, headers=alice).status_code == 422


def test_cross_source_dedup(env):
    client, provider, alice, _ = env
    provider.responses = [WHATSAPP_EXTRACTION, raw(
        act("Rendre le rapport de Computer Vision", "deadline", "rapport de CV à rendre", iso=f"{IN_5:%Y-%m-%d}T23:59"))]
    deposit(client, alice)
    r = deposit(client, alice, texte=f"Mail du prof : rapport de CV à rendre le {IN_5:%d/%m} 23h59", canal="email",
                titre="Mail du prof").json()
    assert r["doublons_ignores"] == 1 and r["actions"] == []


def test_llm_error_then_retry(env):
    client, provider, alice, _ = env
    provider.responses = [FakeHTTPError("401 API key not valid")]
    r = deposit(client, alice).json()
    assert r["source"]["statut"] == "erreur" and "API key not valid" in r["source"]["erreur"]

    provider.responses = [WHATSAPP_EXTRACTION]
    r = client.post(f"/api/v1/me/sources/{r['source']['id']}/retry", headers=alice).json()
    assert r["source"]["statut"] == "traitee" and r["source"]["erreur"] is None and len(r["actions"]) == 4


def test_file_upload_and_input_validation(env):
    client, provider, alice, _ = env
    provider.responses = [raw()]
    r = client.post("/api/v1/me/sources", data={"canal": "annonce"}, headers=alice,
                    files={"file": ("annonce.txt", "Rien à faire cette semaine, bonnes vacances !".encode(), "text/plain")})
    assert r.status_code == 200 and r.json()["source"]["titre"] == "annonce.txt" and r.json()["actions"] == []
    assert client.post("/api/v1/me/sources", data={"canal": "annonce"}, headers=alice,
                       files={"file": ("photo.png", b"\x89PNG", "image/png")}).status_code == 400
    assert deposit(client, alice, texte="court").status_code == 400
    assert deposit(client, alice, canal="sms").status_code == 400
    assert client.post("/api/v1/me/sources", data={"texte": WHATSAPP}).status_code == 401


def test_done_is_per_user_and_planning(env):
    client, provider, alice, _ = env
    provider.responses = [WHATSAPP_EXTRACTION]
    a = by_title(deposit(client, alice).json()["actions"])

    p = client.get("/api/v1/me/planning", headers=alice).json()
    planned = {b["titre"] for b in p["blocks"]}
    # only validated actions are planned (the 2 to check are not); a report = 2 blocks of 90 min
    assert planned <= {"Rendre le rapport de Computer Vision", "Réviser le contrôle de Big Data"}
    rapport_blocks = [b for b in p["blocks"] if b["titre"] == "Rendre le rapport de Computer Vision"]
    assert all(b["fin"] < a["Rendre le rapport de Computer Vision"]["echeance"] for b in rapport_blocks)
    assert p["brief"].startswith("2 échéance(s) à venir") and isinstance(p["on_track"], (int, type(None)))

    # done -> leaves the planning
    client.patch(f"/api/v1/actions/{a['Rendre le rapport de Computer Vision']['id']}", json={"fait": True}, headers=alice)
    p = client.get("/api/v1/me/planning", headers=alice).json()
    assert "Rendre le rapport de Computer Vision" not in {b["titre"] for b in p["blocks"]}


def test_calendar_export(env):
    client, provider, alice, _ = env
    provider.responses = [WHATSAPP_EXTRACTION]
    deposit(client, alice)
    r = client.get("/api/v1/me/calendar.ics", headers=alice)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    ics = r.text
    assert ics.count("BEGIN:VEVENT") == 2  # the 2 validated, dated actions
    assert "SUMMARY:[Computer Vision] Rendre le rapport de Computer Vision" in ics and "TRIGGER:-P1D" in ics


def test_delete_source_removes_its_actions(env):
    client, provider, alice, _ = env
    provider.responses = [WHATSAPP_EXTRACTION]
    body = deposit(client, alice).json()
    client.patch(f"/api/v1/actions/{body['actions'][0]['id']}", json={"fait": True}, headers=alice)
    assert client.delete(f"/api/v1/me/sources/{body['source']['id']}", headers=alice).status_code == 200
    db = TestingSessionLocal()
    assert db.query(Action).count() == 0 and db.query(ActionState).count() == 0 and db.query(PersonalSource).count() == 0
    db.close()


def test_extract_falls_back_to_next_model(monkeypatch):
    """Same policy as the classifier: an overloaded model (503) -> next model."""
    class Overloaded(Exception):
        code = 503

    provider = FakeProvider()
    provider.models = ["m1", "m2"]
    provider.responses = [Overloaded("503 UNAVAILABLE"), raw()]
    assert personal_extraction.extract("texte", TODAY, provider=provider).actions == []
    assert provider.calls == 2
