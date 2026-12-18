import os
import sqlite3
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

DB_PATH = "impressoras.db"
if not os.path.exists(DB_PATH):
    print("impressoras.db não encontrado; nada para migrar.")
    raise SystemExit(0)

supabase = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_SERVICE_ROLE_KEY"],
)

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
rows = conn.execute("SELECT nome, ip, setor, status FROM impressoras").fetchall()
conn.close()

if not rows:
    print("Banco local vazio.")
    raise SystemExit(0)

payload = [
    {
        "nome": r["nome"],
        "ip": r["ip"],
        "setor": r["setor"],
        "status": r["status"] if r["status"] in ("Online", "Offline") else "Offline",
    }
    for r in rows
]

supabase.table("impressoras").upsert(payload, on_conflict="ip").execute()
print(f"Migradas/atualizadas {len(payload)} impressoras no Supabase.")
