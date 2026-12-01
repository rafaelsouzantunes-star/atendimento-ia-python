import json
import os

from mcp.server.fastmcp import FastMCP

from knowledge_api.repository import KnowledgeRepository


def _configuracao() -> tuple[str, int]:
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql://rag:rag@db:5432/knowledge",
    )
    try:
        dimensions = int(os.getenv("EMBEDDING_DIMENSIONS", "1536"))
    except ValueError as exc:
        raise ValueError("EMBEDDING_DIMENSIONS deve ser um inteiro.") from exc
    return database_url, dimensions


database_url, embedding_dimensions = _configuracao()
repository = KnowledgeRepository(database_url, embedding_dimensions)
mcp = FastMCP(
    "API de conhecimento",
    host="0.0.0.0",
    port=8001,
    stateless_http=True,
    json_response=True,
)


@mcp.tool()
def search_knowledge_chunks(embedding: list[float]) -> str:
    """Busca até três trechos de conhecimento por similaridade vetorial."""
    if len(embedding) != embedding_dimensions:
        raise ValueError("A dimensão do embedding não corresponde à configuração.")
    return json.dumps(repository.buscar(embedding), ensure_ascii=False)


def main() -> None:
    repository.ensure_schema()
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
