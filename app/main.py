from fastapi import FastAPI

from app.api.rotas import criar_router
from app.config import Settings
from app.repositories.conversas import ConversaRepository
from app.services.atendimento import AtendimentoService
from app.services.provedores import ProvedorAtendimento, ProvedorOpenAI, ProvedorSimulado


def create_app(
    provedor: ProvedorAtendimento | None = None,
    repositorio: ConversaRepository | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.validate()

    app = FastAPI(
        title="Atendente educacional",
        description="API REST para atendimento educacional com IA.",
        version="1.0.0",
    )
    repositorio = repositorio or ConversaRepository(limite_pares=5)
    if provedor is None:
        if settings.ia_modo == "openai":
            provedor = ProvedorOpenAI(
                api_key=settings.openai_api_key,
                modelo=settings.openai_modelo,
            )
        else:
            provedor = ProvedorSimulado()
    servico = AtendimentoService(repositorio, provedor, modo=provedor.modo)

    app.state.repositorio = repositorio
    app.state.atendimento_service = servico

    @app.get("/health", summary="Verificar disponibilidade da API")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(criar_router(servico))
    return app


app = create_app()
