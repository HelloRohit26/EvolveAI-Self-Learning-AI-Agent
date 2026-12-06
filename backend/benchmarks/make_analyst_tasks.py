"""Generates benchmarks/analyst_tasks.json:  python benchmarks/make_analyst_tasks.py

Data-analyst suite on the Kirana Cart demo database (data/make_demo_db.py).
Kirana Cart has business definitions that no model can know in advance: which orders
table is current, money stored in paise, what counts as revenue, which accounts are test
bots, the Indian financial year, and what "active customer" means.

- TRAIN questions run with acceptance checks. A wrong number returns the relevant rules
  as feedback (like a senior analyst reviewing your report). The agent can learn them.
- TEST questions are different questions under the same rules, run WITHOUT feedback.

Expected answers are not stored: each task has a `reference_sql` that the benchmark runs
against the database, so the answer key can never drift from the data. Each task also has
a `naive_sql` (a reasonable query that ignores the house rules). Tests check it gives a
different answer, which proves the rules matter.
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

M_TABLE = ("Kirana Cart rule: orders_v2 is the only source of truth for orders. The legacy `orders` table "
           "stopped updating in June 2025 and must never be used.")
M_PAISE = ("Kirana Cart rule: every money column (products.price, order_items.unit_price, refunds.amount) is "
           "stored in PAISE; divide by 100 to report rupees.")
M_REV = ("Kirana Cart rule: net revenue = SUM(quantity * unit_price) over the items of orders_v2 orders with "
         "status = 'delivered' (exclude cancelled, returned and pending) MINUS refunds.amount for those same "
         "orders. Orders are assigned to periods by orders_v2.created_at.")
M_TEST = ("Kirana Cart rule: customers whose email ends with '@kiranacart.test' are internal QA bots; exclude "
          "them from every metric.")
M_FY = ("Kirana Cart rule: reporting uses the Indian financial year. FY2025-26 runs 1 April 2025 to 31 March "
        "2026. Quarters: Q1 = Apr-Jun, Q2 = Jul-Sep, Q3 = Oct-Dec, Q4 = Jan-Mar.")
M_ACTIVE = ("Kirana Cart rule: an 'active customer' on date D is a non-test customer with at least one DELIVERED "
            "orders_v2 order whose created_at falls in the 90 days ending on D (D minus 89 days through D, inclusive).")
M_AOV = ("Kirana Cart rule: average order value (AOV) = net revenue / number of delivered orders, using the "
         "same filters as net revenue.")

FA = " End your reply with a line 'FINAL ANSWER: <number>'."
REAL = "c.email NOT LIKE '%@kiranacart.test'"


def period(start: str, end_exclusive: str) -> str:
    return f"o.created_at >= '{start}' AND o.created_at < '{end_exclusive}'"


def base_cte(where: str) -> str:
    return (f"WITH base AS (SELECT o.order_id, SUM(i.quantity * i.unit_price) AS gross "
            f"FROM orders_v2 o JOIN customers c ON c.customer_id = o.customer_id "
            f"JOIN order_items i ON i.order_id = o.order_id "
            f"WHERE o.status = 'delivered' AND {REAL} AND {where} GROUP BY o.order_id), "
            f"ref AS (SELECT COALESCE(SUM(amount), 0) AS a FROM refunds WHERE order_id IN (SELECT order_id FROM base)) ")


def net_revenue_sql(where: str) -> str:
    return base_cte(where) + "SELECT ROUND(((SELECT SUM(gross) FROM base) - (SELECT a FROM ref)) / 100.0, 2)"


def aov_sql(where: str) -> str:
    return base_cte(where) + ("SELECT ROUND(((SELECT SUM(gross) FROM base) - (SELECT a FROM ref)) / 100.0 "
                              "/ (SELECT COUNT(*) FROM base), 2)")


def naive_revenue_sql(start: str, end: str) -> str:
    # all statuses, test bots included, no refunds, paise treated as rupees
    return (f"SELECT SUM(i.quantity * i.unit_price) FROM orders_v2 o JOIN order_items i ON i.order_id = o.order_id "
            f"WHERE {period(start, end)}")


def delivered_count_sql(where: str) -> str:
    return (f"SELECT COUNT(*) FROM orders_v2 o JOIN customers c ON c.customer_id = o.customer_id "
            f"WHERE o.status = 'delivered' AND {REAL} AND {where}")


def active_sql(d: date, extra: str = "1=1") -> str:
    start = d - timedelta(days=89)
    return (f"SELECT COUNT(DISTINCT o.customer_id) FROM orders_v2 o JOIN customers c ON c.customer_id = o.customer_id "
            f"WHERE o.status = 'delivered' AND {REAL} AND {extra} "
            f"AND o.created_at >= '{start.isoformat()}' AND o.created_at < '{(d + timedelta(days=1)).isoformat()}'")


def naive_active_sql(d: date) -> str:
    # 'active' read as 'any order in the last 30 days', bots included
    start = d - timedelta(days=29)
    return (f"SELECT COUNT(DISTINCT customer_id) FROM orders_v2 WHERE created_at >= '{start.isoformat()}' "
            f"AND created_at < '{(d + timedelta(days=1)).isoformat()}'")


def task(id_, question, sql, naive, rules, tolerance=0.5):
    return {"id": id_, "task": question + FA, "reference_sql": sql, "naive_sql": naive,
            "check": {"type": "final_number", "tolerance": tolerance, "message": " ".join(rules)}}


REV_RULES = [M_TABLE, M_PAISE, M_REV, M_TEST]

train = [
    task("a_t_rev_oct26", "What was Kirana Cart's net revenue in October 2026, in rupees (nearest rupee)?",
         net_revenue_sql(period("2026-10-01", "2026-11-01")), naive_revenue_sql("2026-10-01", "2026-11-01"),
         REV_RULES, tolerance=1),
    task("a_t_active_nov30", "How many active customers did Kirana Cart have as of 30 November 2026?",
         active_sql(date(2026, 11, 30)), naive_active_sql(date(2026, 11, 30)), [M_ACTIVE, M_TEST, M_TABLE]),
    task("a_t_rev_fy2425", "What was Kirana Cart's net revenue for FY2024-25, in rupees (nearest rupee)?",
         net_revenue_sql(period("2024-04-01", "2025-04-01")), naive_revenue_sql("2024-01-01", "2025-01-01"),
         [M_FY] + REV_RULES, tolerance=1),
    task("a_t_orders_q3fy2526", "How many delivered orders did Kirana Cart have in Q3 of FY2025-26?",
         delivered_count_sql(period("2025-10-01", "2026-01-01")),
         "SELECT COUNT(*) FROM orders_v2 o WHERE " + period("2025-07-01", "2025-10-01"),
         [M_FY, M_TEST, M_TABLE, M_REV]),
    task("a_t_aov_aug26", "What was Kirana Cart's average order value in August 2026, in rupees (2 decimals)?",
         aov_sql(period("2026-08-01", "2026-09-01")),
         "SELECT AVG(t) FROM (SELECT SUM(quantity*unit_price) t FROM order_items i JOIN orders_v2 o USING(order_id) "
         "WHERE " + period("2026-08-01", "2026-09-01") + " GROUP BY order_id)",
         [M_AOV] + REV_RULES, tolerance=0.01),
]

test = [
    task("a_e_rev_jul26", "What was Kirana Cart's net revenue in July 2026, in rupees (nearest rupee)?",
         net_revenue_sql(period("2026-07-01", "2026-08-01")), naive_revenue_sql("2026-07-01", "2026-08-01"),
         REV_RULES, tolerance=1),
    task("a_e_rev_fy2526", "What was Kirana Cart's net revenue for FY2025-26, in rupees (nearest rupee)?",
         net_revenue_sql(period("2025-04-01", "2026-04-01")), naive_revenue_sql("2025-01-01", "2026-01-01"),
         [M_FY] + REV_RULES, tolerance=1),
    task("a_e_rev_q2fy2425", "What was Kirana Cart's net revenue in Q2 of FY2024-25, in rupees (nearest rupee)?",
         net_revenue_sql(period("2024-07-01", "2024-10-01")), naive_revenue_sql("2024-04-01", "2024-07-01"),
         [M_FY] + REV_RULES, tolerance=1),
    task("a_e_rev_app_nov26",
         "What was Kirana Cart's net revenue from the app channel in November 2026, in rupees (nearest rupee)?",
         net_revenue_sql(period("2026-11-01", "2026-12-01") + " AND o.channel = 'app'"),
         naive_revenue_sql("2026-11-01", "2026-12-01") + " AND o.channel = 'app'", REV_RULES, tolerance=1),
    task("a_e_aov_oct26", "What was Kirana Cart's average order value in October 2026, in rupees (2 decimals)?",
         aov_sql(period("2026-10-01", "2026-11-01")),
         "SELECT AVG(t) FROM (SELECT SUM(quantity*unit_price) t FROM order_items i JOIN orders_v2 o USING(order_id) "
         "WHERE " + period("2026-10-01", "2026-11-01") + " GROUP BY order_id)",
         [M_AOV] + REV_RULES, tolerance=0.01),
    task("a_e_orders_q1fy2627", "How many delivered orders did Kirana Cart have in Q1 of FY2026-27?",
         delivered_count_sql(period("2026-04-01", "2026-07-01")),
         "SELECT COUNT(*) FROM orders_v2 o WHERE " + period("2026-01-01", "2026-04-01"),
         [M_FY, M_TEST, M_TABLE, M_REV]),
    task("a_e_active_aug31", "How many active customers did Kirana Cart have as of 31 August 2026?",
         active_sql(date(2026, 8, 31)), naive_active_sql(date(2026, 8, 31)), [M_ACTIVE, M_TEST, M_TABLE]),
    task("a_e_active_mumbai", "How many active customers in Mumbai did Kirana Cart have as of 30 November 2026?",
         active_sql(date(2026, 11, 30), "c.city = 'Mumbai'"),
         naive_active_sql(date(2026, 11, 30)).replace("FROM orders_v2 WHERE",
                                                      "FROM orders_v2 JOIN customers USING(customer_id) WHERE city='Mumbai' AND"),
         [M_ACTIVE, M_TEST, M_TABLE]),
]

if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "analyst_tasks.json"
    doc = {"_note": "Data-analyst suite on data/kirana_cart.db. Expected answers come from reference_sql at run "
                    "time. Generated by make_analyst_tasks.py.",
           "database": "data/kirana_cart.db", "train": train, "test": test}
    out.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(len(train), "train,", len(test), "test ->", out)
