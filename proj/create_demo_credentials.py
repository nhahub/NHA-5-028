
import csv
import hashlib
import secrets
from database import get_connection

# Password security settings
ITERATIONS = 600_000
PASSWORD_LENGTH = 16

TABLE_NAME = "banking_sys_depi.default.demo_customer_credentials"


def hash_password(password, salt):
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS
    )
    return password_hash.hex()


def generate_password():
    return secrets.token_urlsafe(12)


connection = get_connection()

try:
    cursor = connection.cursor()

    # 1. Create credentials table if it doesn't exist
    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
            customer_id BIGINT,
            salt STRING,
            password_hash STRING,
            iterations INT,
            created_at TIMESTAMP
        )
        USING DELTA
    """)

    # 2. Get all existing customer IDs
    cursor.execute("""
        SELECT customer_id
        FROM banking_sys_depi.gold.dim_customer
    """)

    customer_ids = [int(row[0]) for row in cursor.fetchall()]

    # 3. Find customers who already have credentials
    cursor.execute(f"""
        SELECT customer_id
        FROM {TABLE_NAME}
    """)

    existing_ids = {int(row[0]) for row in cursor.fetchall()}

    new_customers = [
        customer_id
        for customer_id in customer_ids
        if customer_id not in existing_ids
    ]

    if not new_customers:
        print("All customers already have demo credentials.")

    else:
        credentials = []

        # 4. Generate a unique password and salt for each customer
        for customer_id in new_customers:

            password = generate_password()
            salt = secrets.token_bytes(16)

            password_hash = hash_password(password, salt)

            credentials.append({
                "customer_id": customer_id,
                "password": password,
                "salt": salt.hex(),
                "password_hash": password_hash
            })

        # 5. Insert password hashes into Databricks
        insert_query = f"""
            INSERT INTO {TABLE_NAME}
            (customer_id, salt, password_hash, iterations, created_at)
            VALUES (?, ?, ?, ?, current_timestamp())
        """

        cursor.executemany(
            insert_query,
            [
                (
                    item["customer_id"],
                    item["salt"],
                    item["password_hash"],
                    ITERATIONS
                )
                for item in credentials
            ]
        )

        # 6. Save original passwords locally
        with open(
            "demo_credentials.csv",
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=["customer_id", "password"]
            )

            writer.writeheader()

            for item in credentials:
                writer.writerow({
                    "customer_id": item["customer_id"],
                    "password": item["password"]
                })

        print("Demo credentials generated successfully!")
        print(f"New customers: {len(credentials)}")
        print("Passwords saved in demo_credentials.csv")

    cursor.close()

finally:
    connection.close()
