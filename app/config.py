import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


def _decimal_env(nome: str) -> Decimal | None:
    valor = os.getenv(nome, "").strip()
    if not valor:
        return None
    try:
        return Decimal(valor)
    except InvalidOperation as exc:
        raise ValueError(f"{nome} deve ser um valor decimal válido.") from exc


@dataclass(frozen=True)
class Settings:
    ia_modo: str = "openai"
    openai_api_key: str = ""
    openai_modelo: str = "gpt-6-luna"
    openai_embedding_modelo: str = "text-embedding-3-small"
    openai_custo_entrada_por_milhao_usd: Decimal | None = None
    openai_custo_saida_por_milhao_usd: Decimal | None = None
    openai_custo_embedding_por_milhao_usd: Decimal | None = None
    embedding_dimensions: int = 1536
    knowledge_mcp_url: str = "http://knowledge:8001/mcp"
    database_url: str = ""
    mongodb_uri: str = (
        "mongodb://atendimento:altere-esta-senha-local@mongo:27017/?authSource=admin"
    )
    mongodb_database: str = "atendimento"

    @classmethod
    def from_env(cls) -> "Settings":
        settings = cls(
            ia_modo=os.getenv("IA_MODO", "openai").strip().lower(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_modelo=os.getenv("OPENAI_MODELO", "gpt-6-luna").strip(),
            openai_embedding_modelo=os.getenv(
                "OPENAI_EMBEDDING_MODELO", "text-embedding-3-small"
            ).strip(),
            openai_custo_entrada_por_milhao_usd=_decimal_env(
                "OPENAI_CUSTO_ENTRADA_POR_MILHAO_USD"
            ),
            openai_custo_saida_por_milhao_usd=_decimal_env(
                "OPENAI_CUSTO_SAIDA_POR_MILHAO_USD"
            ),
            openai_custo_embedding_por_milhao_usd=_decimal_env(
                "OPENAI_CUSTO_EMBEDDING_POR_MILHAO_USD"
            ),
            embedding_dimensions=int(os.getenv("EMBEDDING_DIMENSIONS", "1536")),
            knowledge_mcp_url=os.getenv(
                "KNOWLEDGE_MCP_URL", "http://knowledge:8001/mcp"
            ).strip(),
            database_url=os.getenv("DATABASE_URL", "").strip(),
            mongodb_uri=os.getenv(
                "MONGODB_URI",
                "mongodb://atendimento:altere-esta-senha-local@mongo:27017/"
                "?authSource=admin",
            ).strip(),
            mongodb_database=os.getenv(
                "MONGODB_DATABASE", "atendimento"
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
            if not self.database_url:
                raise ValueError("DATABASE_URL é obrigatória no modo openai.")
            custos = (
                self.openai_custo_entrada_por_milhao_usd,
                self.openai_custo_saida_por_milhao_usd,
                self.openai_custo_embedding_por_milhao_usd,
            )
            if any(
                custo is None or not custo.is_finite() or custo < 0
                for custo in custos
            ):
                raise ValueError(
                    "Configure custos não negativos por milhão de tokens para "
                    "entrada, saída e embeddings."
                )
        if not self.mongodb_uri:
            raise ValueError("MONGODB_URI é obrigatória.")
        if not self.mongodb_database:
            raise ValueError("MONGODB_DATABASE é obrigatória.")
