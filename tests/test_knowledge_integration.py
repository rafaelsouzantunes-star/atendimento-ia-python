import asyncio
import os
from types import SimpleNamespace
from uuid import uuid4

import psycopg
import pytest

from app.services.conhecimento import ClienteMCPConhecimento
import knowledge_api.ingestao as ingestao
from knowledge_api.repository import KnowledgeRepository


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_KNOWLEDGE_INTEGRATION") != "1",
    reason="Defina RUN_KNOWLEDGE_INTEGRATION=1 na stack Docker.",
)


def test_mcp_retorna_os_tres_chunks_mais_semelhantes():
    dimensions = int(os.getenv("EMBEDDING_DIMENSIONS", "1536"))
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql://rag:rag@db:5432/knowledge",
    )
    mcp_url = os.getenv("KNOWLEDGE_MCP_URL", "http://knowledge:8001/mcp")
    source = f"__integration__/{uuid4()}.md"
    repository = KnowledgeRepository(database_url, dimensions)
    consulta = [0.0] * dimensions
    consulta[0] = 1.0
    vetores = []
    for primeiro, segundo in [(1.0, 0.0), (0.8, 0.6), (0.6, 0.8), (0.0, 1.0)]:
        vetor = [0.0] * dimensions
        vetor[0] = primeiro
        vetor[1] = segundo
        vetores.append(vetor)
    repository.ensure_schema()
    repository.substituir_fonte(
        source,
        [
            (f"Trecho {index}", vetor)
            for index, vetor in enumerate(vetores)
        ],
    )

    try:
        chunks = asyncio.run(ClienteMCPConhecimento(mcp_url).buscar(consulta))
        assert len(chunks) == 3
        assert [chunk["content"] for chunk in chunks] == [
            "Trecho 0",
            "Trecho 1",
            "Trecho 2",
        ]
        assert chunks[0]["similarity"] >= chunks[1]["similarity"]
        assert chunks[1]["similarity"] >= chunks[2]["similarity"]
    finally:
        with psycopg.connect(database_url) as connection:
            connection.execute(
                "DELETE FROM knowledge_chunks WHERE source = %s",
                (source,),
            )


def test_ingestao_mockada_persiste_e_atualiza_fonte_no_pgvector(
    monkeypatch,
    tmp_path,
):
    dimensions = int(os.getenv("EMBEDDING_DIMENSIONS", "1536"))
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql://rag:rag@db:5432/knowledge",
    )
    source = f"__integration__/{uuid4()}.md"
    source_path = tmp_path / source
    source_path.parent.mkdir(parents=True, exist_ok=True)
    source_path.write_text("Conteúdo inicial do documento.", encoding="utf-8")

    class FakeEmbeddings:
        async def create(self, model, input, dimensions):
            vetor = [0.0] * dimensions
            vetor[0] = 1.0
            return SimpleNamespace(
                data=[
                    SimpleNamespace(index=index, embedding=vetor)
                    for index, _ in enumerate(input)
                ]
            )

    class FakeClient:
        def __init__(self, **kwargs):
            self.embeddings = FakeEmbeddings()

        async def close(self):
            pass

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", str(dimensions))
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setattr(ingestao, "AsyncOpenAI", FakeClient)
    repository = KnowledgeRepository(database_url, dimensions)
    repository.ensure_schema()

    try:
        assert asyncio.run(ingestao.ingerir(tmp_path)) == 1
        first = repository.buscar([1.0] + [0.0] * (dimensions - 1))
        assert any(chunk["source"] == source for chunk in first)

        source_path.write_text("Conteúdo atualizado.", encoding="utf-8")
        assert asyncio.run(ingestao.ingerir(tmp_path)) == 1
        updated = repository.buscar([1.0] + [0.0] * (dimensions - 1))
        stored = [chunk for chunk in updated if chunk["source"] == source]
        assert len(stored) == 1
        assert stored[0]["content"] == "Conteúdo atualizado."

        source_path.write_text("   ", encoding="utf-8")
        assert asyncio.run(ingestao.ingerir(tmp_path)) == 0
        remaining = repository.buscar([1.0] + [0.0] * (dimensions - 1))
        assert all(chunk["source"] != source for chunk in remaining)
    finally:
        with psycopg.connect(database_url) as connection:
            connection.execute(
                "DELETE FROM knowledge_chunks WHERE source = %s",
                (source,),
            )
