import os

from sqlalchemy import URL, create_engine


def database_url() -> str | URL:
    configured_url = os.getenv("DATABASE_URL")
    if configured_url:
        return configured_url

    return URL.create(
        "mysql+pymysql",
        username=os.getenv("MYSQL_USER", "jobagg"),
        password=os.getenv("MYSQL_PASSWORD", "jobagg_local_dev"),
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "jobagg"),
        query={"charset": "utf8mb4"},
    )


engine = create_engine(database_url(), pool_pre_ping=True, hide_parameters=True)
