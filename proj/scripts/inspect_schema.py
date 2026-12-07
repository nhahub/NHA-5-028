"""READ-ONLY schema/data inspector.

Run from the project root:  python -m scripts.inspect_schema
Executes only DESCRIBE and aggregate SELECTs. Prints no row-level personal data.
"""
from database import get_connection

CATALOG = "banking_sys_depi.gold"
TABLES = ["dim_customer", "dim_account", "dim_branch", "dim_date",
          "dim_merchant", "fact_transactions", "gold_customer_credit_score"]


def main() -> None:
    conn = get_connection()
    try:
        cur = conn.cursor()

        for table in TABLES:
            print(f"\n=== gold.{table} ===")
            try:
                cur.execute(f"DESCRIBE TABLE {CATALOG}.{table}")
                for row in cur.fetchall():
                    print(f"  {row[0]:<35} {row[1]}")
                cur.execute(f"SELECT COUNT(*) FROM {CATALOG}.{table}")
                print("  rows:", cur.fetchone()[0])
            except Exception as exc:
                print("  (could not inspect:", type(exc).__name__, ")")

        print("\n=== Accounts per customer (distribution) ===")
        cur.execute(f"""
            SELECT account_count, COUNT(*) AS customers FROM (
                SELECT customer_id, COUNT(*) AS account_count
                FROM {CATALOG}.dim_account GROUP BY customer_id
            ) GROUP BY account_count ORDER BY account_count
        """)
        for accounts, customers in cur.fetchall():
            print(f"  {accounts} accounts: {customers} customers")

        print("\n=== Distinct values in fact_transactions ===")
        for col in ("direction", "transaction_type", "currency"):
            cur.execute(f"""
                SELECT {col}, COUNT(*) FROM {CATALOG}.fact_transactions
                GROUP BY {col} ORDER BY 2 DESC LIMIT 20
            """)
            print(f"  {col}:", [(r[0], r[1]) for r in cur.fetchall()])

        cur.close()
    finally:
        conn.close()


if __name__ == "__main__":
    main()
