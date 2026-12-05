"""Limites de uso para proteger a cota da API do modelo (guardados em memória).

Valores podem ser trocados por variáveis de ambiente, sem mexer no código:
  LIMITE_MSGS_POR_IP    mensagens por IP dentro da janela (padrão 20)
  JANELA_SEGUNDOS       tamanho da janela em segundos (padrão 3600 = 1 hora)
  LIMITE_DIARIO_GLOBAL  mensagens por dia somando todos os visitantes (padrão 300)

Obs.: os contadores ficam na memória e zeram quando o servidor reinicia.
"""
import os
import threading
import time
from collections import defaultdict, deque

LIMITE_POR_IP = int(os.getenv("LIMITE_MSGS_POR_IP", "20"))
JANELA_SEGUNDOS = int(os.getenv("JANELA_SEGUNDOS", "3600"))
LIMITE_DIARIO_GLOBAL = int(os.getenv("LIMITE_DIARIO_GLOBAL", "300"))

_trava = threading.Lock()
_por_ip: dict[str, deque] = defaultdict(deque)
_global = {"dia": None, "contagem": 0}


def checar_limites(ip: str) -> str | None:
    """Devolve uma mensagem de bloqueio, ou None se pode prosseguir (e já conta a mensagem)."""
    agora = time.time()
    hoje = time.strftime("%Y-%m-%d")

    with _trava:
        if _global["dia"] != hoje:
            _global["dia"] = hoje
            _global["contagem"] = 0

        if _global["contagem"] >= LIMITE_DIARIO_GLOBAL:
            return "O atendimento de demonstração atingiu o limite de hoje. Volte amanhã!"

        fila = _por_ip[ip]
        while fila and agora - fila[0] > JANELA_SEGUNDOS:
            fila.popleft()

        if len(fila) >= LIMITE_POR_IP:
            return (
                f"Você atingiu o limite de {LIMITE_POR_IP} mensagens por janela de uso. "
                "Tente novamente mais tarde."
            )

        fila.append(agora)
        _global["contagem"] += 1

        # Limpeza: evita o dicionário crescer sem fim
        if len(_por_ip) > 5000:
            for chave in [k for k, v in _por_ip.items() if not v]:
                del _por_ip[chave]

    return None
