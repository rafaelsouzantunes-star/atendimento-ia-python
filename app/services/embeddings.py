import asyncio
import math
from typing import Protocol

from openai import APIError, AsyncOpenAI


class FalhaEmbedding(Exception):
    pass


class GeradorEmbedding(Protocol):
    async def criar(self, texto: str) -> list[float]: ...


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
        try:
            resultado = await self.cliente.embeddings.create(
                model=self.modelo,
                input=texto,
                dimensions=self.dimensoes,
            )
        except (APIError, asyncio.TimeoutError) as exc:
            raise FalhaEmbedding() from exc

        vetor = resultado.data[0].embedding if resultado.data else []
        if (
            len(vetor) != self.dimensoes
            or any(not math.isfinite(valor) for valor in vetor)
        ):
            raise FalhaEmbedding()
        return vetor
