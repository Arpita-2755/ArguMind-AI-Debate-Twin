import os

from dotenv import load_dotenv

load_dotenv()


def normalise_database_url(url: str | None) -> str | None:
    """
    Hosts hand out URLs as postgres:// or postgresql://; SQLAlchemy needs
    an explicit driver. Neon and other managed Postgres need SSL, which
    their URLs request with ?sslmode=require; that is kept as is.
    """

    if not url:
        return url

    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]

    return url


DATABASE_URL = normalise_database_url(os.getenv("DATABASE_URL"))
