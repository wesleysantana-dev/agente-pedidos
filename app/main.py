"""API do agente de atendimento. Rode com: uvicorn app.main:app --reload"""
import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

load_dotenv()

from .agent import responder  # noqa: E402
from .database import init_db  # noqa: E402
from .limites import checar_limites  # noqa: E402
from .tools import consultar_pedido  # noqa: E402

logger = logging.getLogger("uvicorn.error")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

# Memória de sessões em RAM (demo). Em produção use Redis ou banco.
SESSOES: dict[str, list] = {}
MAX_MENSAGENS_SESSAO = 40


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db(seed=True)
    yield


app = FastAPI(title="Agente de Atendimento e Consulta de Pedidos", lifespan=lifespan)


class ChatRequest(BaseModel):
    mensagem: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    resposta: str
    transferido_para_humano: bool = False
    protocolo: str | None = None


def _ip_cliente(request: Request) -> str:
    """Atrás do Render/Cloud o IP real vem no cabeçalho X-Forwarded-For."""
    encaminhado = request.headers.get("x-forwarded-for")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else "desconhecido"


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, request: Request):
    bloqueio = checar_limites(_ip_cliente(request))
    if bloqueio:
        raise HTTPException(429, bloqueio)

    session_id = req.session_id or str(uuid.uuid4())
    historico = SESSOES.setdefault(session_id, [])
    if len(historico) > MAX_MENSAGENS_SESSAO:
        raise HTTPException(429, "Sessão muito longa. Inicie uma nova conversa.")
    try:
        resultado = responder(historico, req.mensagem)
    except Exception as e:  # noqa: BLE001
        logger.exception("Falha no agente")
        raise HTTPException(502, f"Erro ao falar com o modelo: {e}") from e
    return ChatResponse(session_id=session_id, **resultado)


@app.get("/pedidos/{numero}")
def pedido(numero: str, email: str):
    """Consulta direta (sem IA), útil para integrações."""
    dados = consultar_pedido(numero, email)
    if "erro" in dados:
        raise HTTPException(404, dados["mensagem"])
    return dados
