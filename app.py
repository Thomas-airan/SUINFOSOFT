from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import ipaddress
import os
import platform
import socket
import subprocess

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from postgrest import APIError
from supabase import Client, create_client

load_dotenv()

app = Flask(__name__)

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
TABELA = "impressoras"


def validar_ip(ip):
    try:
        ipaddress.IPv4Address(ip)
        return True
    except ipaddress.AddressValueError:
        return False


def ip_esta_online(ip, timeout_seg=1):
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

    for porta in (9100, 631, 80):
        try:
            with socket.create_connection((ip, porta), timeout=0.6):
                return True
        except OSError:
            continue

    return False


def parse_payload():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def agora_iso():
    return datetime.now(timezone.utc).isoformat()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/impressoras", methods=["GET"])
def listar_impressoras():
    res = supabase.table(TABELA).select("*").order("id", desc=True).execute()
    return jsonify(res.data or [])


@app.route("/api/impressoras", methods=["POST"])
def adicionar_impressora():
    data = parse_payload()
    if data is None:
        return jsonify({"erro": "Corpo JSON inválido."}), 400

    nome = (data.get("nome") or "").strip()
    ip = (data.get("ip") or "").strip()
    setor = (data.get("setor") or "").strip()

    if not nome or not ip or not setor:
        return jsonify({"erro": "Preencha nome, IP e setor."}), 400
    if not validar_ip(ip):
        return jsonify({"erro": "Endereço IPv4 inválido."}), 400

    status_inicial = "Online" if ip_esta_online(ip) else "Offline"

    try:
        res = (
            supabase.table(TABELA)
            .insert({
                "nome": nome,
                "ip": ip,
                "setor": setor,
                "status": status_inicial,
                "atualizado_em": agora_iso(),
            })
            .execute()
        )
        return jsonify(res.data[0]), 201
    except APIError as exc:
        if "23505" in str(exc) or "duplicate" in str(exc).lower():
            return jsonify({"erro": "Já existe uma impressora cadastrada com este IP."}), 409
        return jsonify({"erro": f"Erro ao salvar no Supabase: {exc.message}"}), 500


@app.route("/api/impressoras/<int:id>", methods=["PUT"])
def editar_impressora(id):
    data = parse_payload()
    if data is None:
        return jsonify({"erro": "Corpo JSON inválido."}), 400

    nome = (data.get("nome") or "").strip()
    ip = (data.get("ip") or "").strip()
    setor = (data.get("setor") or "").strip()

    if not nome or not ip or not setor:
        return jsonify({"erro": "Preencha nome, IP e setor."}), 400
    if not validar_ip(ip):
        return jsonify({"erro": "Endereço IPv4 inválido."}), 400

    atual = supabase.table(TABELA).select("*").eq("id", id).execute()
    if not atual.data:
        return jsonify({"erro": "Impressora não encontrada."}), 404

    novo_status = "Online" if ip_esta_online(ip) else "Offline"

    try:
        res = (
            supabase.table(TABELA)
            .update({
                "nome": nome,
                "ip": ip,
                "setor": setor,
                "status": novo_status,
                "atualizado_em": agora_iso(),
            })
            .eq("id", id)
            .execute()
        )
        return jsonify(res.data[0])
    except APIError as exc:
        if "23505" in str(exc) or "duplicate" in str(exc).lower():
            return jsonify({"erro": "Já existe outra impressora cadastrada com este IP."}), 409
        return jsonify({"erro": f"Erro ao atualizar no Supabase: {exc.message}"}), 500


@app.route("/api/verificar-status", methods=["POST"])
def verificar_status_todas():
    rows = supabase.table(TABELA).select("id, ip, status").execute().data or []

    def checar(imp):
        return imp["id"], imp["status"], ("Online" if ip_esta_online(imp["ip"]) else "Offline")

    max_workers = min(16, max(1, len(rows)))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        resultados = list(pool.map(checar, rows))

    agora = agora_iso()
    for imp_id, status_atual, novo_status in resultados:
        if novo_status != status_atual:
            supabase.table(TABELA).update({
                "status": novo_status,
                "atualizado_em": agora,
            }).eq("id", imp_id).execute()

    atualizadas = supabase.table(TABELA).select("*").order("id", desc=True).execute()
    return jsonify(atualizadas.data or [])


@app.route("/api/impressoras/<int:id>", methods=["DELETE"])
def remover_impressora(id):
    res = supabase.table(TABELA).delete().eq("id", id).execute()
    if not res.data:
        return jsonify({"erro": "Impressora não encontrada."}), 404
    return jsonify({"mensagem": "Impressora removida."})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
