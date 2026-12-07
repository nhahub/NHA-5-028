
import os
from dotenv import load_dotenv
from databricks import sql

load_dotenv()

SERVER_HOSTNAME = os.getenv("DATABRICKS_SERVER_HOSTNAME")
HTTP_PATH = os.getenv("DATABRICKS_HTTP_PATH")


def get_connection():
    if not SERVER_HOSTNAME or not HTTP_PATH:
        raise ValueError("Missing Databricks connection settings.")

    return sql.connect(
        server_hostname=SERVER_HOSTNAME,
        http_path=HTTP_PATH,
        auth_type="databricks-oauth"
    )


# ==========================================
# Read helper (added in Phase 2; get_connection above is unchanged)
# ==========================================

def fetch_all(query, params=None):
    """Run a parameterized, read-only query and return rows as dicts.

    Values must always be passed via `params` (never formatted into `query`).
    """
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(query, list(params or []))
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
