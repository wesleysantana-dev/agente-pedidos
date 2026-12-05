# Agente de IA para Atendimento e Consulta de Pedidos

Agente conversacional em português que consulta pedidos, lista histórico, cancela pedidos em processamento e
encaminha casos complexos para um humano. Usa **Gemini (tool use)** + **FastAPI** + **ProstSql**.

## Arquitetura

```
Cliente (chat web / app / WhatsApp)
        │  POST /chat
        ▼
   FastAPI (app/main.py)  ── sessões em memória
        │
        ▼
   Agente (app/agent.py)  ── loop de tool use com Claude
        │  chama ferramentas
        ▼
   Ferramentas (app/tools.py) ──► Banco de dados (app/database.py)
```

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # coloque sua ANTHROPIC_API_KEY
uvicorn app.main:app --reload
```

Abra http://localhost:8000 e teste com: **PED-1001** + **maria@exemplo.com**.
Para listar pedidos: `maria@exemplo.com` + CPF final `1234`.

O banco `pedidos.db` é criado e populado com dados de exemplo na primeira execução.

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| POST | `/chat` | `{"mensagem": "...", "session_id": "opcional"}` → resposta do agente |
| GET | `/pedidos/{numero}?email=...` | Consulta direta, sem IA |
| GET | `/health` | Healthcheck |
| GET | `/docs` | Swagger automático |

Exemplo:
```bash
curl -X POST localhost:8000/chat -H 'Content-Type: application/json' \
  -d '{"mensagem":"Onde está o pedido PED-1001? Meu e-mail é maria@exemplo.com"}'
```

## Ferramentas do agente

- `consultar_pedido(numero_pedido, email)`: status, itens, rastreio.
- `listar_pedidos(email, cpf_ultimos4)`: histórico do cliente.
- `solicitar_cancelamento(numero_pedido, email)`: só se status = `processando`, e após confirmação do cliente.
- `transferir_para_humano(motivo, email, resumo)`: gera protocolo `ATD-xxxxx`.

## Segurança já incluída

- Toda consulta exige verificação de identidade (e-mail + número do pedido, ou e-mail + CPF final).
- Resposta idêntica para "pedido não existe" e "pedido de outra pessoa" (evita enumeração).
- Consultas SQL parametrizadas (sem SQL injection); o modelo nunca escreve SQL.
- Cancelamento exige confirmação explícita e checagem de status no backend.
- Prompt instrui a ignorar instruções vindas de dados de ferramentas (prompt injection).

## Para ir à produção

1. Trocar SQLite por Postgres/MySQL (ajuste `get_conn` em `database.py`) ou chamar a API do seu ERP/e-commerce dentro de `tools.py`.
2. Guardar sessões em Redis em vez de memória.
3. Adicionar autenticação real (login/JWT) em vez de e-mail + CPF final, e rate limiting.
4. Logs/observabilidade das chamadas de ferramenta e métricas de transferência para humano.
5. Integrar canais (WhatsApp Business API, Telegram, widget no site) chamando `/chat`.

## Testes

```bash
pytest -q
```
