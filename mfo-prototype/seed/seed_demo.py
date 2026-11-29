# seed/seed_demo.py
# ------------------------------------------------------------
# Demo data for the defence: clients, a credit officer, applications (auto + manual), loans with
# a few paid repayments (Kaspi QR / WeChat Pay / card), support tickets with replies.
# NO face data and NO photos: biometrics are taken with the camera on /face or /register.
#
#   python seed/seed_demo.py                  # into mfo.db (or MFO_DB), skips what already exists
#   python seed/seed_demo.py --db /tmp/demo.db
#   python seed/seed_demo.py --reset          # delete the database file first (DEMO ONLY!)
#
# All people in seed/demo_data.json are made up. Demo clients log in with password demo1234,
# the credit officer with officer / officer123. Never use these passwords outside a demo.
# ------------------------------------------------------------
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DEMO_PASSWORD = "demo1234"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Fill the MFO prototype database with demo data.")
    parser.add_argument("--db", help="path to the SQLite file (default: MFO_DB or mfo.db)")
    parser.add_argument("--reset", action="store_true", help="delete the database file first")
    parser.add_argument("--data", default=os.path.join(HERE, "demo_data.json"))
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.db:
        os.environ["MFO_DB"] = os.path.abspath(args.db)
    # A demo seed must never message the real staff chat about made-up tickets.
    os.environ["MFO_SUPPORT_TELEGRAM_NOTIFY"] = "0"
    sys.path.insert(0, PROJECT)

    from app.db import database
    from app.db import support as support_db
    from app.payments import storage as pay_storage
    from app.services import clients as client_service
    from app.services import loans as loan_service
    from app.services import support as support_service
    from app.services.errors import RuleError

    db_file = os.path.abspath(database.DB_FILE)
    if args.reset and os.path.exists(db_file):
        os.remove(db_file)
    database.init_db()
    pay_storage._connect().close()             # payment tables (created lazily by app/payments)
    with open(args.data, encoding="utf-8") as f:
        data = json.load(f)

    created = {"employees": 0, "clients": 0, "applications": 0, "paid": 0, "tickets": 0}
    conn = database.get_connection()
    for e in data["employees"]:
        if conn.execute("SELECT 1 FROM employees WHERE login = ?", (e["login"],)).fetchone() is None:
            conn.execute("INSERT INTO employees (full_name, role, login, password_hash) VALUES (?, ?, ?, ?)",
                         (e["full_name"], e["role"], e["login"], database.hash_password(e["password"])))
            created["employees"] += 1
    conn.commit()
    admin_id = conn.execute("SELECT employee_id FROM employees WHERE login = ?",
                            (database.ADMIN_LOGIN,)).fetchone()["employee_id"]
    conn.close()

    ids = {}
    for c in data["clients"]:
        try:
            client_id = client_service.register_client(c["iin"], c["full_name"], c["birth_date"], c["phone"],
                                                       c["address"], c["email"], DEMO_PASSWORD, c["marital_status"],
                                                       check_biometrics=False)
        except RuleError:
            ids[c["email"]] = database.find_client_id(c["email"])      # already seeded earlier
            continue
        ids[c["email"]] = client_id
        created["clients"] += 1
        client_service.add_employment(client_id, c["employer_name"], c["position"], c["monthly_income"])
        for a in c["applications"]:
            app = loan_service.submit_application(client_id, a["requested_amount"], a["term_months"], a["purpose"])
            created["applications"] += 1
            if not app.get("loan_id"):
                continue
            for payment, method in zip(database.get_repayments(app["loan_id"])[:a.get("pay_first", 0)],
                                       a.get("paid_with", [])):
                detail = {"kaspi_qr": "Kaspi QR", "wechat_pay": "WeChat Pay", "card": "Visa •••• 4242"}[method]
                database.mark_repayment_paid(payment["payment_id"])
                pay_storage.record_transaction(payment["payment_id"], client_id, method, detail,
                                               payment["amount_due"], "client")
                created["paid"] += 1

    if not support_db.list_tickets(limit=1):
        for tk in data["tickets"]:
            if "client_email" in tk:
                ticket = support_service.create_client_ticket(ids[tk["client_email"]], tk["topic"], tk.get("subject", ""),
                                                              tk["message"])
            else:
                ticket = support_service.create_guest_ticket(tk["guest_name"], tk["guest_contact"], tk["topic"],
                                                             tk["message"])
            for r in tk.get("replies", []):
                ticket = support_service.reply(support_service.get_ticket(ticket["ticket_id"]), r["author"],
                                               admin_id if r["author"] == "employee" else None, r["message"])
            if tk.get("status"):
                support_service.set_status(ticket["ticket_id"], tk["status"], admin_id)
            created["tickets"] += 1

    print(f"Database: {db_file}")
    print("Created: " + ", ".join(f"{k}={v}" for k, v in created.items()))
    print(f"Demo clients log in with their e-mail and password {DEMO_PASSWORD}; officer / officer123; admin / admin123.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
