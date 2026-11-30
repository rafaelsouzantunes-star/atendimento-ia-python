import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    ia_modo: str = "simulado"
    openai_api_key: str = ""
    openai_modelo: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        settings = cls(
            ia_modo=os.getenv("IA_MODO", "simulado").strip().lower(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_modelo=os.getenv("OPENAI_MODELO", "").strip(),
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
