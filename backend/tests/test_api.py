from collections.abc import Generator
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import get_current_user
from app.database import Base, get_db
from app.main import app
from app.models import Branch, Restaurant, User, UserRole


OWNER_ID = UUID("a06a66a1-d4b2-48f0-a72a-03e375af69c9")


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    with TestingSession() as session:
        restaurant = Restaurant(id=uuid4(), owner_id=OWNER_ID, name="Brasa Test")
        branch = Branch(id=uuid4(), restaurant_id=restaurant.id, name="Centro")
        session.add_all(
            [
                User(
                    id=OWNER_ID,
                    email="owner@example.com",
                    password_hash="unused",
                    display_name="Owner",
                ),
                restaurant,
                branch,
                UserRole(user_id=OWNER_ID, branch_id=branch.id, role="owner"),
            ]
        )
        session.commit()

    def override_db() -> Generator[Session, None, None]:
        with TestingSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = lambda: OWNER_ID
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def create_product(client: TestClient, *, stock: int = 5) -> dict[str, object]:
    response = client.post(
        "/api/products",
        json={
            "name": "Limonada",
            "category": "Bebidas",
            "price": "49.00",
            "stock": stock,
            "min_stock": 3,
            "image_index": 2,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_inventory_create_search_update_and_archive(client: TestClient) -> None:
    product = create_product(client)

    search_response = client.get("/api/products", params={"q": "limo"})
    assert [item["id"] for item in search_response.json()] == [product["id"]]
    assert len(client.get("/api/products", params={"q": "hamburguesa"}).json()) == 0

    update_response = client.patch(
        f"/api/products/{product['id']}",
        json={"price": "55.50", "min_stock": 4},
    )
    assert update_response.status_code == 200
    assert update_response.json()["price"] == "55.50"

    archive_response = client.delete(f"/api/products/{product['id']}")
    assert archive_response.status_code == 204
    assert client.get("/api/products").json() == []
    archived = client.get("/api/products", params={"include_inactive": "true"}).json()
    assert archived[0]["is_active"] is False


def test_inventory_adjustments_are_audited_and_cannot_go_negative(
    client: TestClient,
) -> None:
    product = create_product(client, stock=5)

    adjustment = client.post(
        f"/api/products/{product['id']}/stock-movements",
        json={"quantity_delta": -2, "note": "Merma"},
    )
    assert adjustment.status_code == 200
    assert adjustment.json()["stock"] == 3

    movements = client.get(f"/api/products/{product['id']}/stock-movements")
    assert [movement["quantity_delta"] for movement in movements.json()] == [-2, 5]

    invalid_adjustment = client.post(
        f"/api/products/{product['id']}/stock-movements",
        json={"quantity_delta": -4, "note": "Ajuste inválido"},
    )
    assert invalid_adjustment.status_code == 409
    assert client.get("/api/products").json()[0]["stock"] == 3


def test_clients_crud_search_and_owner_isolation(client: TestClient) -> None:
    create_response = client.post(
        "/api/clients",
        json={
            "full_name": "Ana García",
            "email": "ana@example.com",
            "phone": "8180000000",
            "notes": "Prefiere mesa exterior",
        },
    )
    assert create_response.status_code == 201
    customer = create_response.json()

    app.dependency_overrides[get_current_user] = lambda: UUID(
        "aa58ef0c-12b9-4bf8-a730-b4cbb2167cbe"
    )
    assert client.get("/api/clients").json() == []
    app.dependency_overrides[get_current_user] = lambda: OWNER_ID

    search_response = client.get("/api/clients", params={"q": "ana@example.com"})
    assert [item["id"] for item in search_response.json()] == [customer["id"]]

    update_response = client.patch(
        f"/api/clients/{customer['id']}",
        json={"phone": None, "notes": "Cliente frecuente"},
    )
    assert update_response.status_code == 200
    assert update_response.json()["phone"] is None
    assert update_response.json()["notes"] == "Cliente frecuente"

    delete_response = client.delete(f"/api/clients/{customer['id']}")
    assert delete_response.status_code == 204
    assert client.get("/api/clients").json() == []


def test_module_routes_require_an_authenticated_user() -> None:
    app.dependency_overrides.clear()
    unauthenticated_client = TestClient(app)
    response = unauthenticated_client.get("/api/clients")
    assert response.status_code == 401


def test_standalone_access_token_is_verified(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "brasa-test-secret-for-standalone-jwt-validation-32-bytes"
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    token = jwt.encode(
        {"sub": str(OWNER_ID), "aud": "authenticated", "role": "authenticated"},
        secret,
        algorithm="HS256",
    )
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    assert get_current_user(credentials) == OWNER_ID

    invalid_credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=jwt.encode(
            {"sub": str(OWNER_ID), "aud": "authenticated", "role": "authenticated"},
            "wrong-standalone-secret-with-a-safe-length-32-bytes",
            algorithm="HS256",
        ),
    )
    with pytest.raises(HTTPException) as exception:
        get_current_user(invalid_credentials)
    assert exception.value.status_code == 401


def test_register_and_order_lifecycle_uses_postgresql_api(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "brasa-test-secret-for-standalone-jwt-validation-32-bytes"
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    app.dependency_overrides.pop(get_current_user)

    registration = client.post(
        "/auth/register",
        json={
            "email": "new@example.com",
            "password": "secure-password-123",
            "display_name": "Nueva cuenta",
        },
    )
    assert registration.status_code == 201
    token = registration.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/auth/me", headers=headers).json()["email"] == "new@example.com"
    assert client.post(
        "/auth/login",
        json={"email": "new@example.com", "password": "secure-password-123"},
    ).status_code == 200
    profile = client.patch(
        "/auth/profile",
        headers=headers,
        json={"display_name": "Nombre actualizado"},
    )
    assert profile.json()["display_name"] == "Nombre actualizado"
    assert client.patch(
        "/auth/password",
        headers=headers,
        json={
            "current_password": "secure-password-123",
            "new_password": "new-secure-password-456",
        },
    ).status_code == 204
    assert client.post(
        "/auth/login",
        json={"email": "new@example.com", "password": "new-secure-password-456"},
    ).status_code == 200

    created_order = client.post(
        "/api/orders",
        headers=headers,
        json={
            "table": "Mesa 04",
            "items": [
                {
                    "productId": 1,
                    "name": "Hamburguesa",
                    "quantity": 2,
                    "price": 129,
                    "note": "",
                }
            ],
        },
    )
    assert created_order.status_code == 201
    order_id = created_order.json()["id"]

    advanced = client.post(f"/api/orders/{order_id}/advance", headers=headers)
    assert advanced.json()["status"] == "Preparando"
    paid = client.post(
        f"/api/orders/{order_id}/payment",
        headers=headers,
        json={"payment_method": "Efectivo"},
    )
    assert paid.json()["paid"] is True
    assert client.post(f"/api/orders/{order_id}/payment", headers=headers, json={"payment_method": "Efectivo"}).status_code == 409
