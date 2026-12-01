from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AtendimentoRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "nome": "Ana",
                    "conversa_id": None,
                    "mensagem": "O que é uma API REST?",
                },
                {
                    "nome": "Ana",
                    "conversa_id": "5ac95013-8f19-4384-8356-bc9318df1ca0",
                    "mensagem": "Pode dar um exemplo em Python?",
                },
            ]
        }
    )

    nome: str = Field(
        description="Nome informado pelo cliente, com entre 1 e 100 caracteres.",
        examples=["Ana"],
    )
    conversa_id: UUID | None = None
    mensagem: str = Field(
        description="Pergunta do cliente, com entre 1 e 2000 caracteres.",
        examples=["O que é uma API REST?"],
    )

    @field_validator("nome")
    @classmethod
    def validar_nome(cls, nome: str) -> str:
        nome = nome.strip()
        if not nome or len(nome) > 100:
            raise ValueError("O nome deve conter entre 1 e 100 caracteres.")
        return nome

    @field_validator("mensagem")
    @classmethod
    def validar_mensagem(cls, mensagem: str) -> str:
        mensagem = mensagem.strip()
        if len(mensagem) < 1 or len(mensagem) > 2000:
            raise ValueError("A mensagem deve conter entre 1 e 2000 caracteres.")
        return mensagem


class AtendimentoResponse(BaseModel):
    conversa_id: UUID
    resposta: str
    modo: Literal["simulado", "openai"]


class DetailError(BaseModel):
    detail: str
