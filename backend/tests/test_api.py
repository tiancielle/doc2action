import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.database import Base, get_db
from app.models import User, Module, UserRole
from app.auth import get_password_hash

# Use a separate test database
TEST_DATABASE_URL = "sqlite:///./test_sahub.db"
engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    Base.metadata.create_all(bind=engine)
    from app.main import app
    from app.database import get_db
    app.dependency_overrides[get_db] = override_get_db
    
    with TestClient(app) as test_client:
        yield test_client
    
    Base.metadata.drop_all(bind=engine)
    app.dependency_overrides = {}


@pytest.fixture
def test_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_login_success(client):
    # Create test user
    db = TestingSessionLocal()
    user = User(
        full_name="Test User",
        email="test@example.com",
        hashed_password=get_password_hash("test123"),
        role=UserRole.STUDENT,
        is_active=True
    )
    db.add(user)
    db.commit()
    db.close()
    
    # Test login
    response = client.post(
        "/api/v1/auth/login",
        data={"username": "test@example.com", "password": "test123"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["email"] == "test@example.com"


def test_login_invalid_password(client):
    db = TestingSessionLocal()
    user = User(
        full_name="Test User",
        email="test@example.com",
        hashed_password=get_password_hash("test123"),
        role=UserRole.STUDENT,
        is_active=True
    )
    db.add(user)
    db.commit()
    db.close()
    
    response = client.post(
        "/api/v1/auth/login",
        data={"username": "test@example.com", "password": "wrong"}
    )
    assert response.status_code == 401


def test_get_current_user(client):
    # Create and login user
    db = TestingSessionLocal()
    user = User(
        full_name="Test User",
        email="test@example.com",
        hashed_password=get_password_hash("test123"),
        role=UserRole.STUDENT,
        is_active=True
    )
    db.add(user)
    db.commit()
    db.close()
    
    login_response = client.post(
        "/api/v1/auth/login",
        data={"username": "test@example.com", "password": "test123"}
    )
    token = login_response.json()["access_token"]
    
    # Test get current user
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == "test@example.com"


def test_get_modules(client):
    response = client.get("/api/v1/modules")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_create_module_admin_only(client):
    # Create admin user
    db = TestingSessionLocal()
    user = User(
        full_name="Admin",
        email="admin@example.com",
        hashed_password=get_password_hash("admin123"),
        role=UserRole.ADMIN,
        is_active=True
    )
    db.add(user)
    db.commit()
    db.close()
    
    # Login as admin
    login_response = client.post(
        "/api/v1/auth/login",
        data={"username": "admin@example.com", "password": "admin123"}
    )
    token = login_response.json()["access_token"]
    
    # Create module
    response = client.post(
        "/api/v1/modules",
        json={"name": "Test Module", "code": "TM101"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Test Module"


def test_student_cannot_create_module(client):
    # Create student user
    db = TestingSessionLocal()
    user = User(
        full_name="Student",
        email="student@example.com",
        hashed_password=get_password_hash("student123"),
        role=UserRole.STUDENT,
        is_active=True
    )
    db.add(user)
    db.commit()
    db.close()
    
    # Login as student
    login_response = client.post(
        "/api/v1/auth/login",
        data={"username": "student@example.com", "password": "student123"}
    )
    token = login_response.json()["access_token"]
    
    # Try to create module
    response = client.post(
        "/api/v1/modules",
        json={"name": "Test Module"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 403
