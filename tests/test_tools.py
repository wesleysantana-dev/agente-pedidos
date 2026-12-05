"""Testes das ferramentas contra PostgreSQL.

ATENÇÃO: cada teste APAGA e recria as tabelas. Use um banco separado:
    docker exec -it agente-pedidos-db psql -U agente -d pedidos -c "CREATE DATABASE pedidos_teste"
    set TEST_DATABASE_URL=postgresql://agente:agente123@localhost:5432/pedidos_teste   (Windows cmd)
"""
import os

import pytest

from app import database, tools

URL_TESTE = os.getenv("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not URL_TESTE, reason="defina TEST_DATABASE_URL (banco de TESTE; as tabelas serão apagadas)"
)


@pytest.fixture(autouse=True)
def banco_de_teste(monkeypatch):
    monkeypatch.setattr(database, "DATABASE_URL", URL_TESTE)
    database.reset_db()


def test_consulta_pedido_valido():
    r = tools.consultar_pedido("ped-1001", "MARIA@exemplo.com")
    assert r["status"] == "enviado"
    assert len(r["itens"]) == 2
    assert r["historico"][-1]["descricao"].startswith("Em trânsito")


def test_pedido_de_outro_cliente_nao_vaza():
    r = tools.consultar_pedido("PED-1001", "joao@exemplo.com")
    assert r["erro"] == "pedido_nao_encontrado"
    assert r == tools.consultar_pedido("PED-9999", "joao@exemplo.com")


def test_listar_pedidos_exige_cpf():
    assert tools.listar_pedidos("maria@exemplo.com", "0000")["erro"] == "verificacao_falhou"
    ok = tools.listar_pedidos("maria@exemplo.com", "1234")
    assert {p["numero"] for p in ok["pedidos"]} == {"PED-1001", "PED-1002"}


def test_cancelamento_so_se_processando():
    assert tools.solicitar_cancelamento("PED-1001", "maria@exemplo.com")["erro"] == "cancelamento_nao_permitido"
    ok = tools.solicitar_cancelamento("PED-1002", "maria@exemplo.com")
    assert ok["novo_status"] == "cancelado"
    assert tools.consultar_pedido("PED-1002", "maria@exemplo.com")["status"] == "cancelado"


def test_transferir_para_humano_gera_protocolo():
    r = tools.transferir_para_humano("Quer reembolso", "maria@exemplo.com", "Produto com defeito")
    assert r["protocolo"] == "ATD-00001"


def test_ferramenta_desconhecida_e_args_invalidos():
    assert tools.executar_ferramenta("nao_existe", {})["erro"] == "ferramenta_desconhecida"
    assert tools.executar_ferramenta("consultar_pedido", {"foo": 1})["erro"] == "argumentos_invalidos"
