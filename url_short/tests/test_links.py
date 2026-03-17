"""Функциональные тесты API через httpx + TestClient."""

import os
os.environ["TESTING"] = "1"

import pytest
import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import time
import psycopg2

from app.main import app, get_db
from app.links import get_db as links_get_db
from app.models import Base, Link
from app import cache as cache_module
from app import main as main_module
from app import links as links_module


DB_HOST = os.getenv("DB_HOST", "postgres")
DATABASE_URL_TEST = f"postgresql://postgres:postgres@{DB_HOST}:5432/shortener_test"

for _ in range(10):
    try:
        psycopg2.connect(DATABASE_URL_TEST)
        break
    except Exception:
        time.sleep(1)

engine_test = create_engine(DATABASE_URL_TEST)
SessionTesting = sessionmaker(bind=engine_test)


def override_get_db():
    db = SessionTesting()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[links_get_db] = override_get_db


@pytest.fixture(scope="session", autouse=True)
def prepare_database():
    Base.metadata.create_all(bind=engine_test)
    yield
    Base.metadata.drop_all(bind=engine_test)


@pytest.fixture(autouse=True)
def clean_tables():
    """Очищаем таблицы перед каждым тестом для изоляции."""
    yield
    with engine_test.connect() as conn:
        conn.execute(text("DELETE FROM links"))
        conn.execute(text("DELETE FROM users"))
        conn.commit()


@pytest.fixture(autouse=True)
def mock_redis(monkeypatch):
    """Мокаем Redis во всех модулях (no-op по умолчанию)."""
    monkeypatch.setattr(cache_module, "get_link", lambda code: None)
    monkeypatch.setattr(cache_module, "set_link", lambda code, url: None)
    monkeypatch.setattr(cache_module, "delete_link", lambda code: None)
    monkeypatch.setattr(main_module, "get_link", lambda code: None)
    monkeypatch.setattr(links_module, "set_link", lambda code, url: None)
    monkeypatch.setattr(links_module, "delete_link", lambda code: None)


@pytest.fixture()
def mock_redis_with_cache(monkeypatch):
    """Мок Redis с in-memory словарём для тестирования кэш-логики."""
    cache = {}
    monkeypatch.setattr(cache_module, "get_link", lambda code: cache.get(code))
    monkeypatch.setattr(cache_module, "set_link", lambda code, url: cache.update({code: url}))
    monkeypatch.setattr(cache_module, "delete_link", lambda code: cache.pop(code, None))
    monkeypatch.setattr(main_module, "get_link", lambda code: cache.get(code))
    monkeypatch.setattr(links_module, "set_link", lambda code, url: cache.update({code: url}))
    monkeypatch.setattr(links_module, "delete_link", lambda code: cache.pop(code, None))
    return cache


@pytest.fixture()
def client():
    """TestClient (синхронный, на базе httpx)."""
    with TestClient(app) as c:
        yield c


# ======================== CRUD =========================

def test_create_link(client):
    r = client.post("/links/shorten", json={"original_url": "https://google.com"})
    assert r.status_code == 200
    assert "short_url" in r.json()


def test_get_all_links(client):
    client.post("/links/shorten", json={"original_url": "https://a.com"})
    r = client.get("/links")
    assert r.status_code == 200
    assert isinstance(r.json(), list)
    assert len(r.json()) >= 1


def test_search_link(client):
    client.post("/links/shorten", json={"original_url": "https://github.com"})
    r = client.get("/links/search", params={"original_url": "https://github.com"})
    assert r.status_code == 200
    assert "short_code" in r.json()


def test_update_link(client):
    r = client.post("/links/shorten", json={"original_url": "https://example.com"})
    code = r.json()["short_url"].split("/")[-1]
    r2 = client.put(f"/links/{code}", json={"original_url": "https://youtube.com"})
    assert r2.status_code == 200
    assert r2.json()["message"] == "Link updated"


def test_delete_link(client):
    r = client.post("/links/shorten", json={"original_url": "https://delete.com"})
    code = r.json()["short_url"].split("/")[-1]
    r2 = client.delete(f"/links/{code}")
    assert r2.status_code == 200
    assert r2.json()["message"] == "Link deleted"


# ===================== Redirect ========================

def test_redirect(client):
    r = client.post("/links/shorten", json={"original_url": "https://google.com"})
    code = r.json()["short_url"].split("/")[-1]
    r2 = client.get(f"/{code}", follow_redirects=False)
    assert r2.status_code in [302, 307]


def test_redirect_increments_click_count(client):
    """click_count увеличивается при каждом переходе."""
    r = client.post("/links/shorten", json={"original_url": "https://clicks.com"})
    code = r.json()["short_url"].split("/")[-1]

    for _ in range(3):
        client.get(f"/{code}", follow_redirects=False)

    r2 = client.get(f"/links/{code}/stats")
    assert r2.json()["click_count"] == 3


def test_redirect_from_cache(client, mock_redis_with_cache):
    """Редирект из кэша (покрывает ветку if cached в main.py)."""
    mock_redis_with_cache["cached_code"] = "https://cached-url.com"
    r = client.get("/cached_code", follow_redirects=False)
    assert r.status_code in [302, 307]


# ====================== Stats ==========================

def test_stats(client):
    r = client.post("/links/shorten", json={"original_url": "https://stats.com"})
    code = r.json()["short_url"].split("/")[-1]
    r2 = client.get(f"/links/{code}/stats")
    assert r2.status_code == 200
    assert "click_count" in r2.json()
    assert "original_url" in r2.json()
    assert "created_at" in r2.json()


# ============== Extra features =========================

def test_create_link_with_custom_alias(client):
    """Создание ссылки с пользовательским alias."""
    r = client.post("/links/shorten", json={
        "original_url": "https://custom.com",
        "custom_alias": "myalias"
    })
    assert r.status_code == 200
    assert r.json()["short_url"].endswith("/myalias")

    r2 = client.get("/myalias", follow_redirects=False)
    assert r2.status_code in [302, 307]


def test_create_link_with_expires(client):
    """Ссылка с истёкшей датой появляется в /links/expired."""
    r = client.post("/links/shorten", json={
        "original_url": "https://expiring.com",
        "expires_at": "2020-01-01T00:00:00"
    })
    assert r.status_code == 200

    r2 = client.get("/links/expired")
    urls = [item["original_url"] for item in r2.json()]
    assert "https://expiring.com" in urls


def test_project_links(client):
    client.post("/links/shorten", json={
        "original_url": "https://test.com",
        "project": "demo"
    })
    r = client.get("/links/project/demo")
    assert r.status_code == 200
    assert len(r.json()) >= 1


def test_get_expired_links(client):
    r = client.get("/links/expired")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_cleanup_links(client):
    r = client.delete("/links/cleanup")
    assert r.status_code == 200
    assert "deleted_links" in r.json()


def test_cleanup_with_custom_days(client):
    r = client.delete("/links/cleanup", params={"days": 1})
    assert r.status_code == 200
    assert "deleted_links" in r.json()


def test_update_link_changes_url(client):
    """URL действительно обновляется в БД."""
    r = client.post("/links/shorten", json={"original_url": "https://old-url.com"})
    code = r.json()["short_url"].split("/")[-1]

    client.put(f"/links/{code}", json={"original_url": "https://new-url.com"})

    r2 = client.get(f"/links/{code}/stats")
    assert r2.json()["original_url"] == "https://new-url.com"


# ============== Error paths ============================

def test_redirect_not_found(client):
    r = client.get("/nonexistent_code_xyz", follow_redirects=False)
    assert r.json()["error"] == "Not found"


def test_stats_not_found(client):
    r = client.get("/links/nonexistent_code_xyz/stats")
    assert r.json()["error"] == "Link not found"


def test_update_not_found(client):
    r = client.put("/links/nonexistent_code_xyz", json={"original_url": "https://ya.ru"})
    assert r.json()["error"] == "Link not found"


def test_delete_not_found(client):
    r = client.delete("/links/nonexistent_code_xyz")
    assert r.json()["error"] == "Link not found"


def test_search_not_found(client):
    r = client.get("/links/search", params={"original_url": "https://nonexistent.xyz"})
    assert r.json()["error"] == "Link not found"


def test_create_link_invalid_empty_body(client):
    """POST без обязательного поля original_url → 422."""
    r = client.post("/links/shorten", json={})
    assert r.status_code == 422


def test_create_link_missing_url_field(client):
    """POST только с alias без URL → 422."""
    r = client.post("/links/shorten", json={"custom_alias": "test"})
    assert r.status_code == 422


def test_update_link_missing_url_field(client):
    """PUT без поля original_url → 422."""
    r = client.post("/links/shorten", json={"original_url": "https://temp.com"})
    code = r.json()["short_url"].split("/")[-1]
    r2 = client.put(f"/links/{code}", json={})
    assert r2.status_code == 422


def test_duplicate_custom_alias(client):
    """Повторный custom_alias должен вызвать ошибку (IntegrityError → 500)."""
    client.post("/links/shorten", json={
        "original_url": "https://first.com",
        "custom_alias": "duplicate"
    })
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/links/shorten", json={
            "original_url": "https://second.com",
            "custom_alias": "duplicate"
        })
    assert r.status_code == 500


# ============ Тесты с httpx напрямую ==================

@pytest.mark.asyncio
async def test_httpx_create_and_redirect():
    """Используем httpx.AsyncClient напрямую (требование задания)."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as hx:
        r = await hx.post("/links/shorten", json={"original_url": "https://httpx-test.com"})
        assert r.status_code == 200
        code = r.json()["short_url"].split("/")[-1]

        r2 = await hx.get(f"/{code}", follow_redirects=False)
        assert r2.status_code in [302, 307]


@pytest.mark.asyncio
async def test_httpx_stats():
    """Проверка stats через httpx.AsyncClient."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as hx:
        r = await hx.post("/links/shorten", json={"original_url": "https://httpx-stats.com"})
        code = r.json()["short_url"].split("/")[-1]

        r2 = await hx.get(f"/links/{code}/stats")
        assert r2.status_code == 200
        assert r2.json()["click_count"] == 0


@pytest.mark.asyncio
async def test_httpx_search_and_delete():
    """Полный цикл: создать → найти → удалить через httpx."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as hx:
        await hx.post("/links/shorten", json={"original_url": "https://httpx-cycle.com"})

        r = await hx.get("/links/search", params={"original_url": "https://httpx-cycle.com"})
        assert r.status_code == 200
        code = r.json()["short_code"]

        r2 = await hx.delete(f"/links/{code}")
        assert r2.json()["message"] == "Link deleted"

# cover get_db
def test_main_get_db():                                                                                                           
    """Проверка что get_db из main.py корректно создаёт и закрывает сессию."""
    from app.main import get_db as main_get_db                                                                                    
    gen = main_get_db()                                                                                                           
    db = next(gen)                                                                                                                
    assert db is not None                                                                                                         
    try:                                                                                                                          
        next(gen)                                                                                                                 
    except StopIteration:                                                                                                         
        pass 