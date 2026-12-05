from app.config import normalize_database_url


def test_neon_url_is_converted_for_asyncpg():
    url = normalize_database_url("postgresql://u:p@ep-x.aws.neon.tech/neondb?sslmode=require&channel_binding=require")
    assert url == "postgresql+asyncpg://u:p@ep-x.aws.neon.tech/neondb?ssl=require"


def test_sqlite_and_asyncpg_urls_are_left_alone():
    assert normalize_database_url("sqlite+aiosqlite:////tmp/x.db") == "sqlite+aiosqlite:////tmp/x.db"
    assert normalize_database_url("postgres://u:p@h/db") == "postgresql+asyncpg://u:p@h/db"
