"""Camada de banco de dados (PostgreSQL via psycopg 3)."""
import os
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://agente:agente123@localhost:5432/pedidos"
)

TABELAS = ["rastreamento", "itens_pedido", "atendimentos_humanos", "pedidos", "clientes"]

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS clientes (
        id SERIAL PRIMARY KEY,
        nome TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        cpf_ultimos4 TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS pedidos (
        numero TEXT PRIMARY KEY,
        cliente_id INTEGER NOT NULL REFERENCES clientes(id),
        status TEXT NOT NULL,              -- processando | pago | enviado | entregue | cancelado
        total DOUBLE PRECISION NOT NULL,
        criado_em TEXT NOT NULL,
        previsao_entrega TEXT,
        codigo_rastreio TEXT,
        transportadora TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS itens_pedido (
        id SERIAL PRIMARY KEY,
        pedido_numero TEXT NOT NULL REFERENCES pedidos(numero),
        produto TEXT NOT NULL,
        quantidade INTEGER NOT NULL,
        preco_unitario DOUBLE PRECISION NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS rastreamento (
        id SERIAL PRIMARY KEY,
        pedido_numero TEXT NOT NULL REFERENCES pedidos(numero),
        data_hora TEXT NOT NULL,
        descricao TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS atendimentos_humanos (
        id SERIAL PRIMARY KEY,
        criado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        email TEXT,
        motivo TEXT NOT NULL,
        resumo TEXT
    )""",
]


@contextmanager
def get_conn():
    """Abre uma conexão; faz commit se der certo e rollback se der erro."""
    conn = psycopg.connect(DATABASE_URL, row_factory=dict_row)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(seed: bool = True) -> None:
    with get_conn() as conn:
        for comando in SCHEMA:
            conn.execute(comando)
        if seed:
            total = conn.execute("SELECT COUNT(*) AS n FROM clientes").fetchone()["n"]
            if total == 0:
                _seed(conn)


def reset_db() -> None:
    """APAGA todas as tabelas e recria com dados de exemplo. Use só em banco de TESTE."""
    with get_conn() as conn:
        for tabela in TABELAS:
            conn.execute(f"DROP TABLE IF EXISTS {tabela} CASCADE")
    init_db(seed=True)


def _seed(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO clientes (nome, email, cpf_ultimos4) VALUES (%s,%s,%s)",
            [
                ("Maria Silva", "maria@exemplo.com", "1234"),
                ("João Souza", "joao@exemplo.com", "5678"),
            ],
        )
        cur.executemany(
            "INSERT INTO pedidos (numero, cliente_id, status, total, criado_em, previsao_entrega, "
            "codigo_rastreio, transportadora) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            [
                ("PED-1001", 1, "enviado", 349.80, "2026-11-28", "2026-12-08", "BR123456789XX", "Correios"),
                ("PED-1002", 1, "processando", 129.90, "2026-12-03", "2026-12-12", None, None),
                ("PED-1003", 2, "entregue", 89.90, "2026-11-15", "2026-11-22", "BR987654321XX", "Jadlog"),
            ],
        )
        cur.executemany(
            "INSERT INTO itens_pedido (pedido_numero, produto, quantidade, preco_unitario) VALUES (%s,%s,%s,%s)",
            [
                ("PED-1001", "Fone Bluetooth", 1, 249.90),
                ("PED-1001", "Capa para celular", 2, 49.95),
                ("PED-1002", "Mouse sem fio", 1, 129.90),
                ("PED-1003", "Cabo USB-C 2m", 1, 89.90),
            ],
        )
        cur.executemany(
            "INSERT INTO rastreamento (pedido_numero, data_hora, descricao) VALUES (%s,%s,%s)",
            [
                ("PED-1001", "2026-11-28 10:15", "Pedido confirmado"),
                ("PED-1001", "2026-11-30 14:40", "Pedido postado na transportadora"),
                ("PED-1001", "2026-12-03 08:05", "Em trânsito para Fortaleza/CE"),
                ("PED-1002", "2026-12-03 17:22", "Pedido recebido, aguardando separação"),
                ("PED-1003", "2026-11-15 09:00", "Pedido confirmado"),
                ("PED-1003", "2026-11-22 15:30", "Pedido entregue ao destinatário"),
            ],
        )
