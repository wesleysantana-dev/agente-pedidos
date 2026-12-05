# Lia — Agente de IA para Atendimento e Consulta de Pedidos

Agente conversacional em português que consulta pedidos, lista histórico de compras, cancela pedidos em processamento e encaminha casos complexos para atendimento humano. Construído com **Python, FastAPI, Google Gemini (Function Calling / Tool Use), PostgreSQL e Docker**.

> 🔗 **Demo online:** [Acesse a Lia no ar (Render)](https://agente-pedidos.onrender.com)  
> ⏳ *Nota: Como o projeto está hospedado no plano gratuito do Render, o primeiro acesso após um período de inatividade pode levar até 1 minuto para iniciar o servidor.*

## Evolução do Projeto

Este projeto foi inicialmente prototipado utilizando **Anthropic Claude** e **SQLite** para validação rápida do fluxo de ferramentas (*tool use*). Em seguida, foi refatorado e migrado para **Google Gemini** e **PostgreSQL**, ganhando conteinerização do banco com **Docker**, proteção contra abuso de requisições (*rate limiting*) e deploy contínuo na nuvem via **Render** integrado ao GitHub.

## Arquitetura

```
Cliente (Chat Web / API)
   │  POST /chat
   ▼
FastAPI (app/main.py) ──► Controle de taxa e cotas (app/limites.py)
   │
   ▼
Agente (app/agent.py) ──► Loop de Tool Use com Google Gemini
   │  executa ferramentas
   ▼
Ferramentas (app/tools.py) ──► Banco PostgreSQL (app/database.py)
```

## Ferramentas do Agente

* `consultar_pedido(numero_pedido, email)`: retorna status, itens e código de rastreio.
* `listar_pedidos(email, cpf_ultimos4)`: consulta o histórico de pedidos do cliente.
* `solicitar_cancelamento(numero_pedido, email)`: cancela o pedido apenas se o status for `processando` e mediante confirmação explícita.
* `transferir_para_humano(motivo, email, resumo)`: registra atendimento humano e gera protocolo `ATD-xxxxx`.

## Segurança e Proteção em Produção

* **Verificação de identidade:** toda consulta exige combinação de e-mail + número do pedido ou e-mail + 4 últimos dígitos do CPF.
* **Prevenção contra enumeração:** respostas padronizadas quando o pedido não existe ou pertence a outro usuário.
* **Consultas SQL parametrizadas:** o modelo nunca escreve SQL diretamente, evitando *SQL Injection*.
* **Mitigação contra Prompt Injection:** instruções explícitas no prompt de sistema para ignorar comandos vindos de dados retornados pelas ferramentas.
* **Rate Limiting (`app/limites.py`):** limite de requisições por IP/hora e cota diária global para proteção da chave de API em ambiente público.

## Como Rodar Localmente

### 1. Configure as variáveis de ambiente

Copie o arquivo de exemplo e preencha com sua chave do Google AI Studio e a URL do PostgreSQL local:

```bash
cp .env.example .env
```

Variáveis necessárias no `.env`:

```env
GEMINI_API_KEY=sua_chave_aqui
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=postgresql://agente:agente123@localhost:5432/pedidos
```

### 2. Suba o banco PostgreSQL com Docker

```bash
docker compose up -d
```

### 3. Instale as dependências e inicie a aplicação

```bash
python -m venv .venv
# No Windows: .venv\Scripts\activate
# No Linux/Mac: source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload
```

Abra **`http://localhost:8000`** no navegador e teste com os dados de exemplo:

* **Pedido:** `PED-1001` | **E-mail:** `maria@exemplo.com`
* **Listar histórico:** `maria@exemplo.com` + **CPF final:** `1234`

## Endpoints da API

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| `POST` | `/chat` | Envia mensagem para o agente (`{"mensagem": "...", "session_id": "opcional"}`) |
| `GET` | `/pedidos/{numero}?email=...` | Consulta direta ao banco, sem passar pela IA |
| `GET` | `/health` | Verificação de saúde da aplicação (usado pelo Render) |
| `GET` | `/docs` | Documentação interativa automática (Swagger UI) |

## Testes

Os testes automatizados exigem a variável `TEST_DATABASE_URL` configurada.

> ⚠️ **Atenção:** a suíte de testes **apaga e recria as tabelas** do banco informado em `TEST_DATABASE_URL` durante a execução. Utilize sempre um banco exclusivo para testes, nunca o banco de produção.

```bash
# Exemplo no Linux/Mac:
TEST_DATABASE_URL=postgresql://agente:agente123@localhost:5432/pedidos_teste pytest -q

# Exemplo no PowerShell (Windows):
$env:TEST_DATABASE_URL="postgresql://agente:agente123@localhost:5432/pedidos_teste"; pytest -q
```
