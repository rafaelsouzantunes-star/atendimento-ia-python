import argparse
import asyncio
import os
from pathlib import Path

from openai import AsyncOpenAI

from knowledge_api.repository import KnowledgeRepository


CHUNK_SIZE = 1200
CHUNK_OVERLAP = 150
EMBEDDING_BATCH_SIZE = 64


def dividir_em_chunks(texto: str) -> list[str]:
    texto = texto.strip()
    if not texto:
        return []

    chunks: list[str] = []
    inicio = 0
    while inicio < len(texto):
        fim = min(inicio + CHUNK_SIZE, len(texto))
        if fim < len(texto):
            limite = inicio + CHUNK_SIZE // 2
            quebra = texto.rfind("\n\n", limite, fim)
            if quebra == -1:
                quebra = texto.rfind(" ", limite, fim)
            if quebra > inicio:
                fim = quebra
        conteudo = texto[inicio:fim].strip()
        if conteudo:
            chunks.append(conteudo)
        if fim >= len(texto):
            break
        inicio = max(inicio + 1, fim - CHUNK_OVERLAP)
    return chunks


async def _embeddings(
    cliente: AsyncOpenAI,
    modelo: str,
    dimensoes: int,
    textos: list[str],
) -> list[list[float]]:
    vetores: list[list[float]] = []
    for inicio in range(0, len(textos), EMBEDDING_BATCH_SIZE):
        resultado = await cliente.embeddings.create(
            model=modelo,
            input=textos[inicio : inicio + EMBEDDING_BATCH_SIZE],
            dimensions=dimensoes,
        )
        dados = sorted(resultado.data, key=lambda item: item.index)
        vetores.extend(item.embedding for item in dados)
    return vetores


async def ingerir(diretorio: Path) -> int:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("OPENAI_API_KEY é obrigatória para a ingestão.")
    modelo = os.getenv("OPENAI_EMBEDDING_MODELO", "text-embedding-3-small").strip()
    dimensoes = int(os.getenv("EMBEDDING_DIMENSIONS", "1536"))
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql://rag:rag@db:5432/knowledge",
    )
    arquivos = sorted(
        path
        for path in diretorio.rglob("*")
        if path.is_file() and path.suffix.lower() in {".md", ".txt"}
    )
    if not arquivos:
        raise ValueError(f"Nenhum arquivo Markdown ou texto encontrado em {diretorio}.")

    repository = KnowledgeRepository(database_url, dimensoes)
    repository.ensure_schema()
    cliente = AsyncOpenAI(api_key=api_key, timeout=30.0, max_retries=0)
    quantidade = 0
    try:
        for arquivo in arquivos:
            texto = arquivo.read_text(encoding="utf-8")
            chunks = dividir_em_chunks(texto)
            fonte = arquivo.relative_to(diretorio).as_posix()
            if not chunks:
                repository.substituir_fonte(fonte, [])
                continue
            vetores = await _embeddings(cliente, modelo, dimensoes, chunks)
            if len(vetores) != len(chunks) or any(
                len(vetor) != dimensoes for vetor in vetores
            ):
                raise ValueError("A API de embeddings devolveu vetores incompatíveis.")
            repository.substituir_fonte(fonte, list(zip(chunks, vetores)))
            quantidade += len(chunks)
    finally:
        await cliente.close()
    return quantidade


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Gera embeddings e carrega arquivos .md/.txt na base vetorial."
    )
    parser.add_argument(
        "--diretorio",
        type=Path,
        default=Path(os.getenv("KNOWLEDGE_SOURCE_DIR", "knowledge")),
    )
    args = parser.parse_args()
    quantidade = asyncio.run(ingerir(args.diretorio))
    print(f"Ingestão concluída: {quantidade} chunks processados.")


if __name__ == "__main__":
    main()
