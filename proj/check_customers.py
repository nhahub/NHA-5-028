from database import get_connection

connection = get_connection()

try:
    cursor = connection.cursor()

    queries = {
        "Gold customer rows": """
            SELECT COUNT(*)
            FROM banking_sys_depi.gold.dim_customer
        """,

        "Gold unique customer IDs": """
            SELECT COUNT(DISTINCT customer_id)
            FROM banking_sys_depi.gold.dim_customer
        """,

        "Bronze customer rows": """
            SELECT COUNT(*)
            FROM banking_sys_depi.bronze.customers
        """,

        "Bronze unique customer IDs": """
            SELECT COUNT(DISTINCT customer_id)
            FROM banking_sys_depi.bronze.customers
        """,

        "Credentials rows": """
            SELECT COUNT(*)
            FROM banking_sys_depi.default.demo_customer_credentials
        """
    }

    for name, query in queries.items():
        cursor.execute(query)
        result = cursor.fetchone()
        print(f"{name}: {result[0]}")

    cursor.close()

finally:
    connection.close()