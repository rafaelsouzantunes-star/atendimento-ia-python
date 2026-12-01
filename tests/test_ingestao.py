import asyncio
from types import SimpleNamespace

import knowledge_api.ingestao as ingestao
from knowledge_api.ingestao import dividir_em_chunks
from knowledge_api.repository import KnowledgeRepository


def test_dividir_em_chunks_respeita_limite_e_sobrepoe_conteudo():
    texto = "palavra " * 500

    chunks = dividir_em_chunks(texto)

    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 1200 for chunk in chunks)
    assert chunks[0][-100:] in chunks[1]


def test_dividir_em_chunks_ignora_documento_vazio():
    assert dividir_em_chunks(" \n ") == []


def test_repositorio_valida_dimensao_e_valores_finitos():
    repository = KnowledgeRepository("postgresql://unused", 2)

    try:
        repository.buscar([1.0])
    except ValueError as exc:
        assert "dimensão" in str(exc)
    else:
        raise AssertionError("Vetor com dimensão incorreta deveria ser rejeitado.")

    try:
        repository._vetor_sql([float("nan")])
    except ValueError as exc:
        assert "finitos" in str(exc)
    else:
        raise AssertionError("Vetor não finito deveria ser rejeitado.")


def test_ingestao_gera_embeddings_e_substitui_fontes(monkeypatch, tmp_path):
    class FakeRepository:
        def __init__(self, database_url, dimensions):
            self.fontes = []

        def ensure_schema(self):
            pass

        def substituir_fonte(self, source, chunks):
            self.fontes.append((source, chunks))

    class FakeEmbeddings:
        async def create(self, model, input, dimensions):
            return SimpleNamespace(
                data=[
                    SimpleNamespace(index=index, embedding=[float(index), 1.0])
                    for index, _ in enumerate(input)
                ]
            )

    class FakeClient:
        def __init__(self, **kwargs):
            self.embeddings = FakeEmbeddings()

        async def close(self):
            pass

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_EMBEDDING_MODELO", "test-embedding-model")
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", "2")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused")
    monkeypatch.setattr(ingestao, "KnowledgeRepository", FakeRepository)
    monkeypatch.setattr(ingestao, "AsyncOpenAI", FakeClient)
    (tmp_path / "lesson.md").write_text("API REST " * 200, encoding="utf-8")
    (tmp_path / "ignore.pdf").write_text("ignored", encoding="utf-8")

    quantidade = asyncio.run(ingestao.ingerir(tmp_path))

    assert quantidade > 1
