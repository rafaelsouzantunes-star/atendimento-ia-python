import asyncio
import math
from dataclasses import dataclass
from typing import Protocol

from openai import APIError, AsyncOpenAI


class FalhaEmbedding(Exception):
    pass


class GeradorEmbedding(Protocol):
    async def criar(self, texto: str) -> list[float]: ...

    async def criar_com_uso(self, texto: str) -> "ResultadoEmbedding": ...


@dataclass(frozen=True)
class ResultadoEmbedding:
    embedding: list[float]
    modelo: str
    tokens: int


class EmbeddingsOpenAI:
    def __init__(
        self,
        api_key: str,
        modelo: str,
        dimensoes: int,
        cliente: AsyncOpenAI | None = None,
    ) -> None:
        self.modelo = modelo
        self.dimensoes = dimensoes
        self.cliente = cliente or AsyncOpenAI(
            api_key=api_key,
            timeout=30.0,
            max_retries=0,
        )

    async def criar(self, texto: str) -> list[float]:
        resultado = await self.criar_com_uso(texto)
        return resultado.embedding

    async def criar_com_uso(self, texto: str) -> ResultadoEmbedding:
        try:
            resultado = await self.cliente.embeddings.create(
                model=self.modelo,
                input=texto,
                dimensions=self.dimensoes,
            )
        except (APIError, asyncio.TimeoutError) as exc:
            raise FalhaEmbedding() from exc

        vetor = resultado.data[0].embedding if resultado.data else []
        uso = getattr(resultado, "usage", None)
        modelo = getattr(resultado, "model", None)
        tokens = getattr(uso, "prompt_tokens", None)
        if (
            len(vetor) != self.dimensoes
            or any(not math.isfinite(valor) for valor in vetor)
            or not isinstance(modelo, str)
            or not modelo
            or type(tokens) is not int
            or tokens < 0
        ):
            raise FalhaEmbedding()
        return ResultadoEmbedding(embedding=vetor, modelo=modelo, tokens=tokens)
