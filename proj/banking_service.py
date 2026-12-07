
import hashlib
import hmac

from database import get_connection


# ==========================================
# 1. VERIFY CUSTOMER PASSWORD
# ==========================================

def verify_customer_password(customer_id, password):
    """Verify a customer's password against its stored hash."""

    if isinstance(customer_id, bool) or not isinstance(customer_id, int):
        raise ValueError("Customer ID must be an integer.")

    if not isinstance(password, str) or not password:
        return False

    connection = get_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            SELECT salt, password_hash, iterations
            FROM banking_sys_depi.default.demo_customer_credentials
            WHERE customer_id = ?
            LIMIT 1
        """

        cursor.execute(query, [customer_id])
        row = cursor.fetchone()

        if row is None:
            return False

        stored_salt = bytes.fromhex(row[0])
        stored_hash = row[1]
        iterations = int(row[2])

        entered_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            stored_salt,
            iterations
        ).hex()

        return hmac.compare_digest(
            entered_hash,
            stored_hash
        )

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


# ==========================================
# 2. GET CUSTOMER ACCOUNTS
# ==========================================
def get_customer_accounts(customer_id, page=1, page_size=20):
    """Retrieve a page of accounts belonging to a customer."""

    if isinstance(customer_id, bool) or not isinstance(customer_id, int):
        raise ValueError("Customer ID must be an integer.")

    if page < 1 or page_size < 1:
        raise ValueError("Page and page size must be positive.")

    offset = (page - 1) * page_size

    connection = get_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            SELECT
                customer_id,
                account_id,
                account_type,
                currency,
                is_active,
                account_status,
                overdraft_limit_usd
            FROM banking_sys_depi.gold.dim_account
            WHERE customer_id = ?
            ORDER BY account_id
            LIMIT ? OFFSET ?
        """

        cursor.execute(query, [customer_id, page_size, offset])

        columns = [column[0] for column in cursor.description]

        return [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


# ==========================================
# 3. GET RECENT TRANSACTIONS
# ==========================================

def get_recent_transactions(customer_id):
    """Retrieve the 10 most recent transactions for a customer."""

    if isinstance(customer_id, bool) or not isinstance(customer_id, int):
        raise ValueError("Customer ID must be an integer.")

    connection = get_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            SELECT
                transaction_id,
                account_id,
                posted_at,
                transaction_type,
                direction,
                amount,
                currency,
                description
            FROM banking_sys_depi.gold.fact_transactions
            WHERE customer_id = ?
            ORDER BY posted_at DESC
            LIMIT 10
        """

        cursor.execute(query, [customer_id])

        columns = [column[0] for column in cursor.description]

        transactions = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

        return transactions

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


# ==========================================
# 4. GET CUSTOMER PROFILE
# ==========================================

def get_customer_profile(customer_id):
    """Retrieve a customer's basic profile information."""

    if isinstance(customer_id, bool) or not isinstance(customer_id, int):
        raise ValueError("Customer ID must be an integer.")

    connection = get_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            SELECT
                customer_id,
                full_name,
                city,
                country
            FROM banking_sys_depi.gold.dim_customer
            WHERE customer_id = ?
            LIMIT 1
        """

        cursor.execute(query, [customer_id])

        row = cursor.fetchone()

        if row is None:
            return None

        columns = [column[0] for column in cursor.description]

        return dict(zip(columns, row))

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()

def get_customer_accounts_count(customer_id):
    """Return the total number of accounts belonging to a customer."""
    connection = get_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        query = """
            SELECT COUNT(*)
            FROM banking_sys_depi.gold.dim_account
            WHERE customer_id = ?
        """

        cursor.execute(query, [customer_id])
        row = cursor.fetchone()

        return row[0]

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()