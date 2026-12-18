# SUINFOSOFT — Gestão de Impressoras na LAN (em processo)

Aplicação web em **Flask** com banco de dados em nuvem (**Supabase / PostgreSQL**) para cadastro, edição e monitoramento de status de impressoras na rede local.

> **Importante:** o monitoramento de rede (ping e checagem de portas `9100`, `631` e `80`) é executado localmente pelo servidor Flask. Por isso, a aplicação deve rodar em uma máquina com acesso à sub-rede das impressoras.

## Estrutura do Projeto

```text
SUINFOSOFT/
├── .env.example          # Modelo das variáveis de ambiente (sem credenciais reais)
├── .gitignore
├── app.py                # Servidor Flask + integração Supabase + verificação de status
├── migrate_sqlite.py     # Script de migração legada (SQLite → Supabase)
├── requirements.txt      # Dependências Python
└── templates/
    └── index.html        # Interface web
```
## Pré-requisitos
- **Python 3.10+** instalado (marque a opção *Add Python to PATH* na instalação).
- **Git** instalado.
- 
## SUINFOSOFT — Como Rodar

> O `app.py` faz o ping/checagem de portas localmente, então deve rodar em um computador que tenha acesso à rede das impressoras.

## Passo a passo (Windows / PowerShell)

1. **Clone o repositório:**
   ```powershell
   git clone https://github.com/Thomas-airan/SUINFOSOFT.git
   cd SUINFOSOFT
2. **Criar e ativar o ambiente virtual**
    ```powershell
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    ```
3. **Instalar as dependências**
    ```powershell
    pip install -r requirements.txt
    ```
4. **Subir a aplicação**
    ```powershell
    python .\app.py
    ```
5. **Acessar no navegador**
    ```
    - Na mesma máquina: `http://127.0.0.1:5000`
    - De outros PCs na LAN: `http://<IP-DESTE-PC>:5000`
    ```
