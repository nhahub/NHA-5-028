
import csv
import hashlib
import secrets

from database import get_connection

# ==========================================
# CONFIGURATION
# ==========================================

ITERATIONS = 600_000
TABLE_NAME = "banking_sys_depi.default.demo_customer_credentials"
CSV_FILE = "demo_credentials.csv"
BATCH_SIZE = 100


# ==========================================
# PASSWORD HASHING
# ==========================================

def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS
    ).hex()


# ==========================================
# LOAD EXISTING PASSWORDS FROM CSV
# ==========================================

print("Reading existing demo passwords...", flush=True)

credentials = {}

with open(CSV_FILE, "r", newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)

    for row in reader:
        customer_id = int(row["customer_id"])
        password = row["password"]

        if customer_id in credentials:
            raise ValueError(f"Duplicate customer ID in CSV: {customer_id}")

        credentials[customer_id] = password

print(f"Loaded {len(credentials)} customer passwords.", flush=True)


# ==========================================
# CONNECT TO DATABRICKS
# ==========================================

connection = None
cursor = None

try:
    print("Connecting to Databricks...", flush=True)

    connection = get_connection()
    cursor = connection.cursor()

    # Get existing credentials
    cursor.execute(f"""
        SELECT customer_id
        FROM {TABLE_NAME}
    """)

    existing_ids = {int(row[0]) for row in cursor.fetchall()}

    print(
        f"Already registered: {len(existing_ids)} customers.",
        flush=True
    )

    # Identify missing credentials
    missing = {
        customer_id: password
        for customer_id, password in credentials.items()
        if customer_id not in existing_ids
    }

    print(
        f"Credentials still needed: {len(missing)}.",
        flush=True
    )

    insert_query = f"""
        INSERT INTO {TABLE_NAME}
        (customer_id, salt, password_hash, iterations, created_at)
        VALUES (?, ?, ?, ?, current_timestamp())
    """

    batch = []
    inserted = 0

    for index, (customer_id, password) in enumerate(
        missing.items(), start=1
    ):

        salt = secrets.token_bytes(16)
        password_hash = hash_password(password, salt)

        batch.append((
            customer_id,
            salt.hex(),
            password_hash,
            ITERATIONS
        ))

        if len(batch) == BATCH_SIZE or index == len(missing):

            cursor.executemany(insert_query, batch)

            inserted += len(batch)
            batch.clear()

            print(
                f"Inserted {inserted}/{len(missing)} missing credentials.",
                flush=True
            )

    print("Credential recovery completed!", flush=True)

    # Verify final count
    cursor.execute(f"""
        SELECT COUNT(*), COUNT(DISTINCT customer_id)
        FROM {TABLE_NAME}
    """)

    total_rows, unique_customers = cursor.fetchone()

    print(f"Total credential rows: {total_rows}", flush=True)
    print(f"Unique customers: {unique_customers}", flush=True)

finally:
    if cursor is not None:
        cursor.close()

    if connection is not None:
        connection.close()

    print("Database connection closed.", flush=True)
