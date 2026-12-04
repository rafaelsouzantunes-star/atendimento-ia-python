import asyncio
import os
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import psycopg
import pytest

from app.repositories.custos_tokens import (
    PostgresCustosTokensRepository,
    RegistroCustosTokens,
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_POSTGRES_INTEGRATION") != "1",
    reason="Requer PostgreSQL da stack Docker.",
)


def test_uso_de_tokens_persiste_no_postgresql():
    async def verificar():
        database_url = os.environ["DATABASE_URL"]
        request_id = uuid4()
        repository = PostgresCustosTokensRepository(database_url)
        registro = RegistroCustosTokens(
            request_id=request_id,
            modelo="gpt-6-luna",
            modelo_embedding="text-embedding-3-small",
            ocorrido_em=datetime.now(timezone.utc),
            tokens_entrada=100,
            tokens_saida=25,
            tokens_embeddings=12,
            custo_total_usd=Decimal("0.000123456789"),
        )

        await repository.inicializar()
        try:
            await repository.registrar(registro)
            async with await psycopg.AsyncConnection.connect(database_url) as connection:
                row = await (
                    await connection.execute(
                        """
                        SELECT model, embedding_model, occurred_at, input_tokens,
                               output_tokens, embedding_tokens, total_cost_usd
                        FROM ai_token_usage
                        WHERE request_id = %s
                        """,
                        (request_id,),
                    )
                ).fetchone()

            assert row == (
                "gpt-6-luna",
                "text-embedding-3-small",
                registro.ocorrido_em,
                100,
                25,
                12,
                Decimal("0.000123456789"),
            )
        finally:
            async with await psycopg.AsyncConnection.connect(database_url) as connection:
                await connection.execute(
                    "DELETE FROM ai_token_usage WHERE request_id = %s",
                    (request_id,),
                )
            await repository.fechar()

    asyncio.run(verificar())
