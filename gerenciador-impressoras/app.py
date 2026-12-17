from flask import Flask, render_template, request, jsonify
import sqlite3
import ipaddress
import platform
import subprocess
import socket

app = Flask(__name__)
DB_PATH = "impressoras.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS impressoras (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                ip TEXT NOT NULL UNIQUE,
                setor TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Offline'
            )
        """)
        conn.execute("""
            UPDATE impressoras
            SET status = 'Offline'
            WHERE status NOT IN ('Online', 'Offline')
        """)
        conn.commit()


def validar_ip(ip):
    try:
        ipaddress.IPv4Address(ip)
        return True
    except ipaddress.AddressValueError:
        return False


def ip_esta_online(ip, timeout_seg=1):
    """Testa se o IP responde na rede via ping; se o ping falhar/bloquear, testa portas comuns de impressora."""
    sistema = platform.system().lower()
    if sistema == "windows":
        cmd = ["ping", "-n", "1", "-w", str(timeout_seg * 1000), ip]
    else:
        cmd = ["ping", "-c", "1", "-W", str(timeout_seg), ip]

    try:
        res = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout_seg + 1,
        )
        if res.returncode == 0:
            return True
    except Exception:
        pass

    # Fallback: portas comuns de impressora (9100 RAW, 631 IPP, 80 HTTP)
    for porta in (9100, 631, 80):
        try:
            with socket.create_connection((ip, porta), timeout=0.6):
                return True
        except OSError:
            continue

    return False


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/impressoras", methods=["GET"])
def listar_impressoras():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM impressoras ORDER BY id DESC").fetchall()
        return jsonify([dict(r) for r in rows])


@app.route("/api/impressoras", methods=["POST"])
def adicionar_impressora():
    data = request.get_json()
    nome = (data.get("nome") or "").strip()
    ip = (data.get("ip") or "").strip()
    setor = (data.get("setor") or "").strip()

    if not nome or not ip or not setor:
        return jsonify({"erro": "Preencha nome, IP e setor."}), 400
    if not validar_ip(ip):
        return jsonify({"erro": "Endereço IPv4 inválido."}), 400

    status_inicial = "Online" if ip_esta_online(ip) else "Offline"

    try:
        with get_db() as conn:
            cursor = conn.execute(
                "INSERT INTO impressoras (nome, ip, setor, status) VALUES (?, ?, ?, ?)",
                (nome, ip, setor, status_inicial),
            )
            conn.commit()
            nova = conn.execute(
                "SELECT * FROM impressoras WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return jsonify(dict(nova)), 201
    except sqlite3.IntegrityError:
        return jsonify({"erro": "Já existe uma impressora cadastrada com este IP."}), 409


@app.route("/api/impressoras/<int:id>", methods=["PUT"])
def editar_impressora(id):
    data = request.get_json()
    nome = (data.get("nome") or "").strip()
    ip = (data.get("ip") or "").strip()
    setor = (data.get("setor") or "").strip()

    if not nome or not ip or not setor:
        return jsonify({"erro": "Preencha nome, IP e setor."}), 400
    if not validar_ip(ip):
        return jsonify({"erro": "Endereço IPv4 inválido."}), 400

    with get_db() as conn:
        atual = conn.execute("SELECT * FROM impressoras WHERE id = ?", (id,)).fetchone()
        if not atual:
            return jsonify({"erro": "Impressora não encontrada."}), 404

        novo_status = "Online" if ip_esta_online(ip) else "Offline"
        try:
            conn.execute(
                "UPDATE impressoras SET nome = ?, ip = ?, setor = ?, status = ? WHERE id = ?",
                (nome, ip, setor, novo_status, id),
            )
            conn.commit()
            editada = conn.execute("SELECT * FROM impressoras WHERE id = ?", (id,)).fetchone()
            return jsonify(dict(editada))
        except sqlite3.IntegrityError:
            return jsonify({"erro": "Já existe outra impressora cadastrada com este IP."}), 409


@app.route("/api/verificar-status", methods=["POST"])
def verificar_status_todas():
    with get_db() as conn:
        impressoras = conn.execute("SELECT id, ip, status FROM impressoras").fetchall()

        for imp in impressoras:
            novo_status = "Online" if ip_esta_online(imp["ip"]) else "Offline"
            if novo_status != imp["status"]:
                conn.execute(
                    "UPDATE impressoras SET status = ? WHERE id = ?",
                    (novo_status, imp["id"]),
                )

        conn.commit()
        atualizadas = conn.execute("SELECT * FROM impressoras ORDER BY id DESC").fetchall()
        return jsonify([dict(r) for r in atualizadas])


@app.route("/api/impressoras/<int:id>", methods=["DELETE"])
def remover_impressora(id):
    with get_db() as conn:
        conn.execute("DELETE FROM impressoras WHERE id = ?", (id,))
        conn.commit()
    return jsonify({"mensagem": "Impressora removida."})


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
