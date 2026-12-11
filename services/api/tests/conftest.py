import os
import subprocess
import sys
import uuid

os.environ.update(
    ANVITA_ENV="test",
    ANVITA_DATABASE_URL=os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://anvita_app:change-me@localhost:5433/anvita_test"),
    ANVITA_MIGRATION_DATABASE_URL=os.environ.get("TEST_MIGRATION_DATABASE_URL", "postgresql+asyncpg://postgres@localhost:5433/anvita_test"),
    ANVITA_LLM_PROVIDER="mock",
    ANVITA_RATE_LIMIT_PER_MINUTE="100000",
    ANVITA_AUTH_RATE_LIMIT_PER_MINUTE="100000",
)

import httpx  # noqa: E402
import pytest  # noqa: E402
from asgi_lifespan import LifespanManager  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
async def database():
    admin = create_async_engine(os.environ["ANVITA_MIGRATION_DATABASE_URL"])
    async with admin.begin() as c:
        for stmt in ("DROP SCHEMA public CASCADE", "CREATE SCHEMA public", "GRANT USAGE ON SCHEMA public TO anvita_app"):
            await c.execute(text(stmt))
        await c.execute(text("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO anvita_app"))
        await c.execute(text("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO anvita_app"))
    await admin.dispose()
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True, cwd=os.path.dirname(os.path.dirname(__file__)))
    yield


@pytest.fixture(scope="session")
async def app(database):
    from anvita.main import create_app

    application = create_app()
    async with LifespanManager(application):
        yield application


@pytest.fixture
async def client(app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c


class Account:
    def __init__(self, client: httpx.AsyncClient, tokens: dict, email: str, workspace_id: str):
        self.client, self.tokens, self.email, self.workspace_id = client, tokens, email, workspace_id

    @property
    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.tokens['access_token']}", "X-Workspace-Id": self.workspace_id}

    async def get(self, url, **kw):
        return await self.client.get(url, headers=self.headers, **kw)

    async def post(self, url, **kw):
        return await self.client.post(url, headers=self.headers, **kw)

    async def patch(self, url, **kw):
        return await self.client.patch(url, headers=self.headers, **kw)

    async def delete(self, url, **kw):
        return await self.client.delete(url, headers=self.headers, **kw)


PASSWORD = "Sup3r-secret-pass"


async def make_account(client: httpx.AsyncClient, name="Priya Sharma", workspace="Kesar Foods") -> Account:
    email = f"{uuid.uuid4().hex[:10]}@kesarfoods.in"
    r = await client.post("/v1/auth/signup", json={"name": name, "email": email, "password": PASSWORD, "workspace_name": workspace})
    assert r.status_code == 201, r.text
    tokens = r.json()
    me = await client.get("/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    return Account(client, tokens, email, me.json()["memberships"][0]["workspace"]["id"])


@pytest.fixture
async def owner(client) -> Account:
    return await make_account(client)
