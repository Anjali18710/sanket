r"""Database connection helper. Reads config/.env (never committed)."""
import os

import psycopg2
from dotenv import load_dotenv

from common import ROOT

load_dotenv(ROOT / "config" / ".env")


def connect():
    pw = os.environ.get("SUPABASE_DB_PASSWORD", "")
    if not pw or pw == "PASTE_YOUR_PASSWORD_HERE":
        raise SystemExit("Password missing: open config\\.env and fill SUPABASE_DB_PASSWORD")
    # Passing fields separately means special characters in the password need no encoding.
    return psycopg2.connect(
        host=os.environ["SUPABASE_DB_HOST"],
        port=int(os.environ.get("SUPABASE_DB_PORT", 5432)),
        user=os.environ["SUPABASE_DB_USER"],
        password=pw,
        dbname=os.environ.get("SUPABASE_DB_NAME", "postgres"),
        sslmode="require",
        connect_timeout=20,
    )


if __name__ == "__main__":
    with connect() as conn, conn.cursor() as cur:
        cur.execute("select version()")
        print("connected:", cur.fetchone()[0][:60])
