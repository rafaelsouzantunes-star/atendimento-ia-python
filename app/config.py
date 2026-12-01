import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    ia_modo: str = "simulado"
    openai_api_key: str = ""
    openai_modelo: str = ""
    openai_embedding_modelo: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    knowledge_mcp_url: str = "http://knowledge:8001/mcp"

    @classmethod
    def from_env(cls) -> "Settings":
        settings = cls(
            ia_modo=os.getenv("IA_MODO", "simulado").strip().lower(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_modelo=os.getenv("OPENAI_MODELO", "").strip(),
            openai_embedding_modelo=os.getenv(
                "OPENAI_EMBEDDING_MODELO", "text-embedding-3-small"
            ).strip(),
            embedding_dimensions=int(os.getenv("EMBEDDING_DIMENSIONS", "1536")),
            knowledge_mcp_url=os.getenv(
                "KNOWLEDGE_MCP_URL", "http://knowledge:8001/mcp"
            ).strip(),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if self.ia_modo not in {"simulado", "openai"}:
            raise ValueError("IA_MODO deve ser 'simulado' ou 'openai'.")
        if self.ia_modo == "openai":
            if not self.openai_api_key:
                raise ValueError("OPENAI_API_KEY é obrigatória quando IA_MODO=openai.")
            if not self.openai_modelo:
                raise ValueError("OPENAI_MODELO é obrigatório quando IA_MODO=openai.")
            if not self.openai_embedding_modelo:
                raise ValueError(
                    "OPENAI_EMBEDDING_MODELO é obrigatória quando IA_MODO=openai."
                )
            if not 1 <= self.embedding_dimensions <= 16000:
                raise ValueError(
                    "EMBEDDING_DIMENSIONS deve estar entre 1 e 16000."
                )
            if not self.knowledge_mcp_url:
                raise ValueError("KNOWLEDGE_MCP_URL é obrigatória no modo openai.")
