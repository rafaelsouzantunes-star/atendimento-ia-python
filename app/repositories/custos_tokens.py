from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

import psycopg


class FalhaRepositorioCustosTokens(Exception):
    pass


@dataclass(frozen=True)
class RegistroCustosTokens:
    request_id: UUID
    modelo: str
    modelo_embedding: str
    ocorrido_em: datetime
    tokens_entrada: int
    tokens_saida: int
    tokens_embeddings: int
    custo_total_usd: Decimal


class RepositorioCustosTokens(Protocol):
    async def inicializar(self) -> None: ...

    async def registrar(self, registro: RegistroCustosTokens) -> None: ...

    async def fechar(self) -> None: ...


class PostgresCustosTokensRepository:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    async def inicializar(self) -> None:
        try:
            async with await psycopg.AsyncConnection.connect(
                self.database_url,
                connect_timeout=5,
            ) as connection:
                await connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ai_token_usage (
                        request_id UUID PRIMARY KEY,
                        model TEXT NOT NULL,
                        embedding_model TEXT NOT NULL,
                        occurred_at TIMESTAMPTZ NOT NULL,
                        input_tokens INTEGER NOT NULL CHECK (input_tokens >= 0),
                        output_tokens INTEGER NOT NULL CHECK (output_tokens >= 0),
                        embedding_tokens INTEGER NOT NULL
                            CHECK (embedding_tokens >= 0),
                        total_cost_usd NUMERIC(24, 12) NOT NULL
                            CHECK (total_cost_usd >= 0)
                    )
                    """
                )
                await connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS ai_token_usage_occurred_at_idx
                    ON ai_token_usage (occurred_at DESC)
                    """
                )
        except psycopg.Error as exc:
            raise FalhaRepositorioCustosTokens() from exc

    async def registrar(self, registro: RegistroCustosTokens) -> None:
        try:
            async with await psycopg.AsyncConnection.connect(
                self.database_url,
                connect_timeout=5,
            ) as connection:
                await connection.execute(
                    """
                    INSERT INTO ai_token_usage (
                        request_id,
                        model,
                        embedding_model,
                        occurred_at,
                        input_tokens,
                        output_tokens,
                        embedding_tokens,
                        total_cost_usd
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        registro.request_id,
                        registro.modelo,
                        registro.modelo_embedding,
                        registro.ocorrido_em,
                        registro.tokens_entrada,
                        registro.tokens_saida,
                        registro.tokens_embeddings,
                        registro.custo_total_usd,
                    ),
                )
        except psycopg.Error as exc:
            raise FalhaRepositorioCustosTokens() from exc

    async def fechar(self) -> None:
        return None
