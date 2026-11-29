"""Tests for module management, module ZIP download, inline preview and user admin endpoints."""
import io
import os
import zipfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth import get_password_hash
from app.database import Base, get_db
from app.main import app
from app.models import DocumentType, Module, Resource, ResourceStatus, User, UserRole

engine = create_engine("sqlite:///./test_modules_features.db", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def setup(tmp_path):
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_get_db
    db = TestingSessionLocal()
    admin = User(full_name="Admin", email="admin@t.com", hashed_password=get_password_hash("pw1234"),
                 role=UserRole.ADMIN, is_active=True)
    student = User(full_name="Etu", email="etu@t.com", hashed_password=get_password_hash("pw1234"),
                   role=UserRole.STUDENT, is_active=True)
    module = Module(name="Big Data", code="BD501")
    db.add_all([admin, student, module])
    db.commit()

    def add_resource(name, doc_type, status, content=b"%PDF-1.4 test"):
        path = tmp_path / name
        path.write_bytes(content)
        r = Resource(title=name, original_filename=name, stored_filename=name, file_path=str(path),
                     file_size=len(content), mime_type="application/pdf", document_type=doc_type,
                     module_id=module.id, uploaded_by_id=admin.id, status=status,
                     file_sha256=f"sha-{name}")
        db.add(r)
        db.commit()
        return r.id

    ids = {
        "cours": add_resource("cours1.pdf", DocumentType.COURS, ResourceStatus.PUBLISHED),
        "td": add_resource("td1.pdf", DocumentType.TD, ResourceStatus.PUBLISHED),
        "pending": add_resource("brouillon.pdf", DocumentType.TP, ResourceStatus.AWAITING_REVIEW),
    }
    module_id = module.id
    db.close()

    with TestClient(app) as client:
        def token(email):
            r = client.post("/api/v1/auth/login", data={"username": email, "password": "pw1234"})
            return {"Authorization": f"Bearer {r.json()['access_token']}"}
        yield client, token("admin@t.com"), token("etu@t.com"), module_id, ids

    app.dependency_overrides = {}
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists("./test_modules_features.db"):
        os.remove("./test_modules_features.db")


def test_modules_list_includes_published_count(setup):
    client, admin, _, module_id, _ = setup
    modules = client.get("/api/v1/modules").json()
    assert modules[0]["id"] == module_id
    assert modules[0]["resource_count"] == 2  # the awaiting_review one is not counted


def test_module_zip_contains_published_files_by_type(setup):
    client, _, student, module_id, _ = setup
    r = client.get(f"/api/v1/modules/{module_id}/download", headers=student)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/zip"
    names = sorted(zipfile.ZipFile(io.BytesIO(r.content)).namelist())
    assert names == ["Cours/cours1.pdf", "TD/td1.pdf"]


def test_module_zip_requires_auth(setup):
    client, _, _, module_id, _ = setup
    assert client.get(f"/api/v1/modules/{module_id}/download").status_code in (401, 403)


def test_module_zip_empty_module_returns_404(setup):
    client, admin, _, _, _ = setup
    new_id = client.post("/api/v1/modules", json={"name": "Vide", "code": "V1"}, headers=admin).json()["id"]
    assert client.get(f"/api/v1/modules/{new_id}/download", headers=admin).status_code == 404


def test_duplicate_module_code_rejected(setup):
    client, admin, _, _, _ = setup
    r = client.post("/api/v1/modules", json={"name": "Autre", "code": "BD501"}, headers=admin)
    assert r.status_code == 400


def test_delete_module_with_resources_blocked(setup):
    client, admin, _, module_id, _ = setup
    r = client.delete(f"/api/v1/modules/{module_id}", headers=admin)
    assert r.status_code == 400 and "ressource" in r.json()["detail"]


def test_inline_preview_and_attachment(setup):
    client, _, student, _, ids = setup
    inline = client.get(f"/api/v1/resources/{ids['cours']}/download?inline=true", headers=student)
    assert inline.status_code == 200 and inline.headers["content-disposition"].startswith("inline")
    attach = client.get(f"/api/v1/resources/{ids['cours']}/download", headers=student)
    assert attach.headers["content-disposition"].startswith("attachment")


def test_resource_detail_has_names(setup):
    client, admin, _, _, ids = setup
    data = client.get(f"/api/v1/resources/{ids['td']}", headers=admin).json()
    assert data["uploader_name"] == "Admin" and data["module_name"] == "Big Data"


def test_admin_moves_resource_to_other_module(setup):
    client, admin, _, module_id, ids = setup
    other = client.post("/api/v1/modules", json={"name": "NLP", "code": "NLP401"}, headers=admin).json()["id"]
    r = client.patch(f"/api/v1/resources/{ids['pending']}", headers=admin,
                     json={"module_id": other, "document_type": "cours", "status": "published"})
    assert r.status_code == 200 and r.json()["module_id"] == other
    counts = {m["id"]: m["resource_count"] for m in client.get("/api/v1/modules").json()}
    assert counts[other] == 1 and counts[module_id] == 2


def test_user_admin_endpoints(setup):
    client, admin, student, _, _ = setup
    assert client.get("/api/v1/users", headers=student).status_code == 403
    r = client.post("/api/v1/users", headers=admin, json={
        "full_name": "Nouveau Prof", "email": "prof@t.com", "role": "professor", "password": "secret1"})
    assert r.status_code == 200 and r.json()["role"] == "professor"
    assert client.post("/api/v1/users", headers=admin, json={
        "full_name": "Doublon", "email": "prof@t.com", "role": "student", "password": "secret1"}).status_code == 400
    emails = [u["email"] for u in client.get("/api/v1/users", headers=admin).json()]
    assert "prof@t.com" in emails
    # admin uploaded resources -> cannot delete self; prof has none -> deleted
    new_id = r.json()["id"]
    assert client.delete(f"/api/v1/users/{new_id}", headers=admin).json()["message"] == "Utilisateur supprimé"
