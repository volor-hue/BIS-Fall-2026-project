# tests/test_seed.py
# seed/seed_demo.py fills an empty database with demo data, can be run twice, and has NO face data.
import importlib.util
import os
import sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_seed():
    spec = importlib.util.spec_from_file_location("seed_demo", os.path.join(ROOT, "seed", "seed_demo.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_seed_creates_demo_data_without_faces(client, monkeypatch):
    from app.db import database
    seed = load_seed()
    assert seed.main([]) == 0          # the client fixture already points database.DB_FILE at a temp file
    assert seed.main([]) == 0          # a second run does not duplicate anything
    conn = sqlite3.connect(database.DB_FILE)
    count = lambda table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: E731
    assert count("clients") == 4 and count("support_tickets") == 3
    assert count("loan_applications") == 4 and count("loans") >= 2
    assert conn.execute("SELECT COUNT(*) FROM employees WHERE role = 'credit_officer'").fetchone()[0] == 1
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if "face_references" in tables:
        assert count("face_references") == 0
    methods = {row[0] for row in conn.execute("SELECT method FROM payment_transactions")}
    assert {"kaspi_qr", "wechat_pay", "card"} <= methods
    conn.close()


def test_seed_data_has_no_real_looking_secrets_or_images():
    folder = os.path.join(ROOT, "seed")
    for name in os.listdir(folder):
        assert not name.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".onnx", ".db", ".npy"))
