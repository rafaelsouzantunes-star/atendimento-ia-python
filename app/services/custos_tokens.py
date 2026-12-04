from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from app.repositories.custos_tokens import (
    FalhaRepositorioCustosTokens,
    RegistroCustosTokens,
    RepositorioCustosTokens,
)


class FalhaRegistroCustosTokens(Exception):
    pass


class RegistradorCustosTokens:
    def __init__(
        self,
        repositorio: RepositorioCustosTokens,
        custo_entrada_por_milhao_usd: Decimal,
        custo_saida_por_milhao_usd: Decimal,
        custo_embedding_por_milhao_usd: Decimal,
    ) -> None:
        self.repositorio = repositorio
        self.custo_entrada_por_milhao_usd = custo_entrada_por_milhao_usd
        self.custo_saida_por_milhao_usd = custo_saida_por_milhao_usd
        self.custo_embedding_por_milhao_usd = custo_embedding_por_milhao_usd

    async def registrar(
        self,
        request_id: UUID,
        modelo: str,
        modelo_embedding: str,
        tokens_entrada: int,
        tokens_saida: int,
        tokens_embeddings: int,
    ) -> None:
        custos = (
            (tokens_entrada * self.custo_entrada_por_milhao_usd)
            + (tokens_saida * self.custo_saida_por_milhao_usd)
            + (tokens_embeddings * self.custo_embedding_por_milhao_usd)
        ) / Decimal(1_000_000)
        registro = RegistroCustosTokens(
            request_id=request_id,
            modelo=modelo,
            modelo_embedding=modelo_embedding,
            ocorrido_em=datetime.now(timezone.utc),
            tokens_entrada=tokens_entrada,
            tokens_saida=tokens_saida,
            tokens_embeddings=tokens_embeddings,
            custo_total_usd=custos.quantize(
                Decimal("0.000000000001"),
                rounding=ROUND_HALF_UP,
            ),
        )
        try:
            await self.repositorio.registrar(registro)
        except FalhaRepositorioCustosTokens as exc:
            raise FalhaRegistroCustosTokens() from exc
