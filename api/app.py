import os
import socket

import psycopg2
from flask import Flask, jsonify, request

app = Flask(__name__)
DATABASE_URL = os.environ.get("DATABASE_URL", "")


def get_db():
    # on a laptop: one DATABASE_URL. On AWS: the password comes from Secrets Manager
    if DATABASE_URL:
        return psycopg2.connect(DATABASE_URL, connect_timeout=3)
    return psycopg2.connect(
        host=os.environ.get("DB_HOST"),
        dbname=os.environ.get("DB_NAME", "wallet"),
        user=os.environ.get("DB_USER", "wallet"),
        password=os.environ.get("DB_PASSWORD"),
        sslmode="require",
        connect_timeout=3,
    )


def setup_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS wallets (
            id SERIAL PRIMARY KEY,
            owner TEXT NOT NULL,
            balance INT NOT NULL DEFAULT 0
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id SERIAL PRIMARY KEY,
            kind TEXT,
            from_wallet INT,
            to_wallet INT,
            amount INT,
            status TEXT,
            created_at TIMESTAMP DEFAULT now()
        )
    """)
    cur.execute("SELECT count(*) FROM wallets")
    if cur.fetchone()[0] == 0:
        cur.execute("INSERT INTO wallets (owner, balance) VALUES ('Ali', 5000), ('Farida', 3500), ('Mohamed', 4200)")
    conn.commit()
    conn.close()


# health check for the load balancer
@app.get("/api/health")
def health():
    return jsonify(status="ok")


# shows which container answered and if the database is reachable
@app.get("/api/info")
def info():
    data = {"served_by": socket.gethostname()}
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT version()")
        data["db_status"] = "connected"
        data["db_version"] = cur.fetchone()[0][:16]
        conn.close()
    except Exception as e:
        data["db_status"] = "error"
        data["db_error"] = str(e).strip()
    return jsonify(data)


# shows the headers the server receives (used to check Cloudflare)
@app.get("/api/whoami")
def whoami():
    h = request.headers
    return jsonify(
        forwarded_for=h.get("X-Forwarded-For"),
        cf_connecting_ip=h.get("CF-Connecting-IP"),
        cf_country=h.get("CF-IPCountry"),
        user_agent=h.get("User-Agent"),
    )


@app.get("/api/wallets")
def wallets():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, owner, balance FROM wallets ORDER BY id")
    rows = [{"id": r[0], "owner": r[1], "balance": r[2]} for r in cur.fetchall()]
    conn.close()
    return jsonify(rows)


@app.get("/api/transactions")
def transactions():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.id, t.kind, f.owner, w.owner, t.amount, t.status
        FROM transactions t
        LEFT JOIN wallets f ON f.id = t.from_wallet
        LEFT JOIN wallets w ON w.id = t.to_wallet
        ORDER BY t.id DESC LIMIT 10
    """)
    rows = [{"id": r[0], "kind": r[1], "from": r[2], "to": r[3], "amount": r[4], "status": r[5]}
            for r in cur.fetchall()]
    conn.close()
    return jsonify(rows)


# send money from one wallet to another
@app.post("/api/transfer")
def transfer():
    body = request.get_json(silent=True) or {}
    from_id = body.get("from_id")
    to_id = body.get("to_id")
    amount = body.get("amount")
    if not from_id or not to_id or not isinstance(amount, int) or amount <= 0 or from_id == to_id:
        return jsonify(error="send from_id, to_id and a positive amount"), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT balance FROM wallets WHERE id = %s FOR UPDATE", (from_id,))
    row = cur.fetchone()
    if row is None or row[0] < amount:
        conn.close()
        return jsonify(error="not enough balance"), 409
    cur.execute("SELECT id FROM wallets WHERE id = %s", (to_id,))
    if cur.fetchone() is None:
        conn.close()
        return jsonify(error="wallet not found"), 404

    # both updates happen together or not at all (one database transaction)
    cur.execute("UPDATE wallets SET balance = balance - %s WHERE id = %s", (amount, from_id))
    cur.execute("UPDATE wallets SET balance = balance + %s WHERE id = %s", (amount, to_id))
    cur.execute("INSERT INTO transactions (kind, from_wallet, to_wallet, amount, status) "
                "VALUES ('transfer', %s, %s, %s, 'done')", (from_id, to_id, amount))
    conn.commit()
    conn.close()
    return jsonify(status="done"), 201


# micro-loan: small loans are approved automatically
@app.post("/api/loans")
def loan():
    body = request.get_json(silent=True) or {}
    wallet_id = body.get("wallet_id")
    amount = body.get("amount")
    if not wallet_id or not isinstance(amount, int) or amount <= 0:
        return jsonify(error="send wallet_id and a positive amount"), 400

    status = "approved" if amount <= 2000 else "needs review"
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM wallets WHERE id = %s", (wallet_id,))
    if cur.fetchone() is None:
        conn.close()
        return jsonify(error="wallet not found"), 404
    if status == "approved":
        cur.execute("UPDATE wallets SET balance = balance + %s WHERE id = %s", (amount, wallet_id))
    cur.execute("INSERT INTO transactions (kind, to_wallet, amount, status) "
                "VALUES ('loan', %s, %s, %s)", (wallet_id, amount, status))
    conn.commit()
    conn.close()
    return jsonify(status=status), 201


try:
    setup_db()
except Exception as e:
    print("database not ready yet:", e)
