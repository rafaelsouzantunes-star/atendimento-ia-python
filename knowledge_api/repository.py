import math

import psycopg


class KnowledgeRepository:
    def __init__(self, database_url: str, dimensions: int) -> None:
        if dimensions < 1 or dimensions > 16000:
            raise ValueError("A dimensão do embedding deve estar entre 1 e 16000.")
        self.database_url = database_url
        self.dimensions = dimensions

    @staticmethod
    def _vetor_sql(embedding: list[float]) -> str:
        if not embedding or any(not math.isfinite(value) for value in embedding):
            raise ValueError("O embedding deve conter somente números finitos.")
        return "[" + ",".join(repr(float(value)) for value in embedding) + "]"

    def ensure_schema(self) -> None:
        with psycopg.connect(self.database_url, connect_timeout=5) as connection:
            connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
            connection.execute(
                f"""
                CREATE TABLE IF NOT EXISTS knowledge_chunks (
                    id BIGSERIAL PRIMARY KEY,
                    content TEXT NOT NULL,
                    embedding vector({self.dimensions}) NOT NULL,
                    source TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    UNIQUE (source, chunk_index)
                )
                """
            )

    def buscar(self, embedding: list[float]) -> list[dict[str, object]]:
        if len(embedding) != self.dimensions:
            raise ValueError("A dimensão do embedding não corresponde à configuração.")
        vetor = self._vetor_sql(embedding)
        with psycopg.connect(self.database_url, connect_timeout=5) as connection:
            registros = connection.execute(
                """
                SELECT id, content, source, chunk_index,
                       1 - (embedding <=> %s::vector) AS similarity
                FROM knowledge_chunks
                ORDER BY embedding <=> %s::vector
                LIMIT 3
                """,
                (vetor, vetor),
            ).fetchall()
        return [
            {
                "id": registro[0],
                "content": registro[1],
                "source": registro[2],
                "chunk_index": registro[3],
                "similarity": float(registro[4]),
            }
            for registro in registros
        ]

    def substituir_fonte(
        self,
        source: str,
        chunks: list[tuple[str, list[float]]],
    ) -> None:
        if not source:
            raise ValueError("A fonte é obrigatória.")
        for _, embedding in chunks:
            if len(embedding) != self.dimensions:
                raise ValueError("A dimensão do embedding não corresponde à configuração.")
            self._vetor_sql(embedding)

        with psycopg.connect(self.database_url, connect_timeout=5) as connection:
            connection.execute(
                "DELETE FROM knowledge_chunks WHERE source = %s",
                (source,),
            )
            if chunks:
                connection.cursor().executemany(
                    """
                    INSERT INTO knowledge_chunks
                        (content, embedding, source, chunk_index)
                    VALUES (%s, %s::vector, %s, %s)
                    """,
                    [
                        (content, self._vetor_sql(embedding), source, index)
                        for index, (content, embedding) in enumerate(chunks)
                    ],
                )
