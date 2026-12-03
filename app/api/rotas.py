from fastapi import APIRouter, HTTPException, status

from app.api.schemas import AtendimentoRequest, AtendimentoResponse, DetailError
from app.services.atendimento import (
    AtendimentoService,
    ConversaNaoEncontrada,
    FalhaGeracao,
)


def criar_router(servico: AtendimentoService) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/api/v1/atendimentos",
        response_model=AtendimentoResponse,
        summary="Iniciar ou continuar um atendimento",
        responses={
            404: {
                "model": DetailError,
                "description": "Conversa não encontrada.",
                "content": {
                    "application/json": {
                        "example": {"detail": "Conversa não encontrada."}
                    }
                },
            },
            422: {
                "model": DetailError,
                "description": "Entrada inválida.",
            },
            503: {
                "model": DetailError,
                "description": "Falha temporária ao gerar resposta.",
                "content": {
                    "application/json": {
                        "example": {
                            "detail": "Serviço de atendimento temporariamente indisponível."
                        }
                    }
                },
            },
        },
    )
    async def atendimento(dados: AtendimentoRequest) -> AtendimentoResponse:
        try:
            conversa_id, resposta, modo = await servico.atender(
                dados.usuario_id,
                dados.nome,
                dados.mensagem,
                dados.conversa_id,
            )
        except ConversaNaoEncontrada as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversa não encontrada.",
            ) from exc
        except FalhaGeracao as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Serviço de atendimento temporariamente indisponível.",
            ) from exc

        return AtendimentoResponse(
            conversa_id=conversa_id,
            resposta=resposta,
            modo=modo,
        )

    return router
