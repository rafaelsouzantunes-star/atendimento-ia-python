from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.rotas import criar_router
from app.config import Settings
from app.repositories.conversas import ConversaRepository, RepositorioConversas
from app.repositories.custos_tokens import (
    PostgresCustosTokensRepository,
    RepositorioCustosTokens,
)
from app.services.atendimento import AtendimentoService
from app.services.conhecimento import BuscadorConhecimento, ClienteMCPConhecimento
from app.services.custos_tokens import RegistradorCustosTokens
from app.services.embeddings import EmbeddingsOpenAI, GeradorEmbedding
from app.services.provedores import ProvedorAtendimento, ProvedorOpenAI, ProvedorSimulado


def create_app(
    provedor: ProvedorAtendimento | None = None,
    repositorio: RepositorioConversas | None = None,
    settings: Settings | None = None,
    gerador_embedding: GeradorEmbedding | None = None,
    buscador_conhecimento: BuscadorConhecimento | None = None,
    token_usage_repository: RepositorioCustosTokens | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.validate()

    repositorio = repositorio or ConversaRepository(
        settings.mongodb_uri,
        settings.mongodb_database,
    )
    registrador_custos = None
    if settings.ia_modo == "openai":
        token_usage_repository = token_usage_repository or PostgresCustosTokensRepository(
            settings.database_url
        )
        registrador_custos = RegistradorCustosTokens(
            token_usage_repository,
            settings.openai_custo_entrada_por_milhao_usd,
            settings.openai_custo_saida_por_milhao_usd,
            settings.openai_custo_embedding_por_milhao_usd,
        )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            await repositorio.inicializar()
            if token_usage_repository is not None:
                await token_usage_repository.inicializar()
            yield
        finally:
            if token_usage_repository is not None:
                await token_usage_repository.fechar()
            await repositorio.fechar()

    app = FastAPI(
        title="Atendente educacional",
        description="API REST para atendimento educacional com IA.",
        version="1.0.0",
        lifespan=lifespan,
    )
    if provedor is None:
        if settings.ia_modo == "openai":
            provedor = ProvedorOpenAI(
                api_key=settings.openai_api_key,
                modelo=settings.openai_modelo,
            )
        else:
            provedor = ProvedorSimulado()
    embeddings = gerador_embedding
    conhecimento = buscador_conhecimento
    if provedor.modo == "openai":
        if embeddings is None:
            embeddings = EmbeddingsOpenAI(
                api_key=settings.openai_api_key,
                modelo=settings.openai_embedding_modelo,
                dimensoes=settings.embedding_dimensions,
            )
        if conhecimento is None:
            conhecimento = ClienteMCPConhecimento(settings.knowledge_mcp_url)
    servico = AtendimentoService(
        repositorio,
        provedor,
        modo=provedor.modo,
        embeddings=embeddings,
        conhecimento=conhecimento,
        registrador_custos=registrador_custos,
        modelo_openai=settings.openai_modelo,
    )

    app.state.repositorio = repositorio
    app.state.atendimento_service = servico
    app.state.embedding_service = embeddings
    app.state.knowledge_client = conhecimento
    app.state.token_usage_repository = token_usage_repository
    app.state.token_usage_recorder = registrador_custos

    @app.get("/health", summary="Verificar disponibilidade da API")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(criar_router(servico))
    return app


app = create_app()
