"""Ferramentas expostas ao agente. Toda consulta exige verificação de identidade."""
from datetime import datetime
from typing import Any, Callable

from .database import get_conn

NAO_ENCONTRADO = {
    "erro": "pedido_nao_encontrado",
    "mensagem": "Não encontrei um pedido com esses dados. Confira o número do pedido e o e-mail.",
}


def _norm(email: str) -> str:
    return (email or "").strip().lower()


def consultar_pedido(numero_pedido: str, email: str) -> dict[str, Any]:
    """Retorna status, itens e rastreamento de um pedido, se pertencer ao e-mail informado."""
    with get_conn() as conn:
        pedido = conn.execute(
            """SELECT p.* FROM pedidos p JOIN clientes c ON c.id = p.cliente_id
               WHERE p.numero = %s AND lower(c.email) = %s""",
            (numero_pedido.strip().upper(), _norm(email)),
        ).fetchone()
        if not pedido:
            return NAO_ENCONTRADO  # mesma resposta para "não existe" e "não é seu" (evita vazamento)

        itens = conn.execute(
            "SELECT produto, quantidade, preco_unitario FROM itens_pedido WHERE pedido_numero = %s",
            (pedido["numero"],),
        ).fetchall()
        eventos = conn.execute(
            "SELECT data_hora, descricao FROM rastreamento WHERE pedido_numero = %s ORDER BY data_hora",
            (pedido["numero"],),
        ).fetchall()

    return {
        "numero": pedido["numero"],
        "status": pedido["status"],
        "total": pedido["total"],
        "criado_em": pedido["criado_em"],
        "previsao_entrega": pedido["previsao_entrega"],
        "transportadora": pedido["transportadora"],
        "codigo_rastreio": pedido["codigo_rastreio"],
        "itens": [dict(i) for i in itens],
        "historico": [dict(e) for e in eventos],
    }


def listar_pedidos(email: str, cpf_ultimos4: str) -> dict[str, Any]:
    """Lista pedidos de um cliente. Exige e-mail + 4 últimos dígitos do CPF."""
    with get_conn() as conn:
        cliente = conn.execute(
            "SELECT id, nome FROM clientes WHERE lower(email) = %s AND cpf_ultimos4 = %s",
            (_norm(email), cpf_ultimos4.strip()),
        ).fetchone()
        if not cliente:
            return {"erro": "verificacao_falhou", "mensagem": "Não consegui verificar esses dados."}
        pedidos = conn.execute(
            "SELECT numero, status, total, criado_em FROM pedidos WHERE cliente_id = %s ORDER BY criado_em DESC",
            (cliente["id"],),
        ).fetchall()
    return {"cliente": cliente["nome"], "pedidos": [dict(p) for p in pedidos]}


def solicitar_cancelamento(numero_pedido: str, email: str) -> dict[str, Any]:
    """Cancela o pedido somente se ainda estiver 'processando'."""
    with get_conn() as conn:
        pedido = conn.execute(
            """SELECT p.numero, p.status FROM pedidos p JOIN clientes c ON c.id = p.cliente_id
               WHERE p.numero = %s AND lower(c.email) = %s""",
            (numero_pedido.strip().upper(), _norm(email)),
        ).fetchone()
        if not pedido:
            return NAO_ENCONTRADO
        if pedido["status"] != "processando":
            return {
                "erro": "cancelamento_nao_permitido",
                "mensagem": f"O pedido está com status '{pedido['status']}' e não pode ser cancelado automaticamente.",
            }
        conn.execute("UPDATE pedidos SET status = 'cancelado' WHERE numero = %s", (pedido["numero"],))
        conn.execute(
            "INSERT INTO rastreamento (pedido_numero, data_hora, descricao) VALUES (%s,%s,%s)",
            (pedido["numero"], datetime.now().strftime("%Y-%m-%d %H:%M"), "Pedido cancelado a pedido do cliente"),
        )
    return {"sucesso": True, "numero": pedido["numero"], "novo_status": "cancelado"}


def transferir_para_humano(motivo: str, email: str = "", resumo: str = "") -> dict[str, Any]:
    """Registra um chamado para atendimento humano."""
    with get_conn() as conn:
        linha = conn.execute(
            "INSERT INTO atendimentos_humanos (email, motivo, resumo) VALUES (%s,%s,%s) RETURNING id",
            (_norm(email), motivo, resumo),
        ).fetchone()
    return {"sucesso": True, "protocolo": f"ATD-{linha['id']:05d}"}


FUNCOES: dict[str, Callable[..., dict[str, Any]]] = {
    "consultar_pedido": consultar_pedido,
    "listar_pedidos": listar_pedidos,
    "solicitar_cancelamento": solicitar_cancelamento,
    "transferir_para_humano": transferir_para_humano,
}

TOOL_SCHEMAS = [
    {
        "name": "consultar_pedido",
        "description": "Consulta status, itens, previsão de entrega e rastreamento de UM pedido. "
        "Exige o número do pedido (ex.: PED-1001) e o e-mail do cliente.",
        "input_schema": {
            "type": "object",
            "properties": {
                "numero_pedido": {"type": "string", "description": "Ex.: PED-1001"},
                "email": {"type": "string", "description": "E-mail cadastrado no pedido"},
            },
            "required": ["numero_pedido", "email"],
        },
    },
    {
        "name": "listar_pedidos",
        "description": "Lista todos os pedidos do cliente. Use quando ele não souber o número do pedido. "
        "Exige e-mail e os 4 últimos dígitos do CPF.",
        "input_schema": {
            "type": "object",
            "properties": {
                "email": {"type": "string"},
                "cpf_ultimos4": {"type": "string", "description": "4 últimos dígitos do CPF"},
            },
            "required": ["email", "cpf_ultimos4"],
        },
    },
    {
        "name": "solicitar_cancelamento",
        "description": "Cancela um pedido com status 'processando'. Só chame após o cliente confirmar "
        "explicitamente que deseja cancelar.",
        "input_schema": {
            "type": "object",
            "properties": {
                "numero_pedido": {"type": "string"},
                "email": {"type": "string"},
            },
            "required": ["numero_pedido", "email"],
        },
    },
    {
        "name": "transferir_para_humano",
        "description": "Abre um chamado para um atendente humano quando o caso foge do escopo, o cliente "
        "pede um humano, ou está muito insatisfeito.",
        "input_schema": {
            "type": "object",
            "properties": {
                "motivo": {"type": "string"},
                "email": {"type": "string"},
                "resumo": {"type": "string", "description": "Resumo curto da conversa"},
            },
            "required": ["motivo"],
        },
    },
]


def executar_ferramenta(nome: str, argumentos: dict[str, Any]) -> dict[str, Any]:
    funcao = FUNCOES.get(nome)
    if not funcao:
        return {"erro": "ferramenta_desconhecida", "mensagem": nome}
    try:
        return funcao(**argumentos)
    except TypeError as e:
        return {"erro": "argumentos_invalidos", "mensagem": str(e)}
