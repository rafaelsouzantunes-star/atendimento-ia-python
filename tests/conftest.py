import os


os.environ["IA_MODO"] = "simulado"


class FakeConversaRepository:
    def __init__(self):
        self.interacoes = []

    async def inicializar(self):
        return None

    async def fechar(self):
        return None

    async def conversa_pertence_ao_usuario(self, usuario_id, conversa_id):
        return any(
            item["usuario_id"] == usuario_id
            and item["conversa_id"] == str(conversa_id)
            for item in self.interacoes
        )

    async def obter_historico(self, usuario_id):
        return self.historico_do_usuario(usuario_id)

    def historico_do_usuario(self, usuario_id):
        return [
            (item["pergunta"], item["resposta"])
            for item in self.interacoes
            if item["usuario_id"] == usuario_id
        ][-5:]

    async def adicionar(self, usuario_id, conversa_id, pergunta, resposta):
        self.interacoes.append(
            {
                "usuario_id": usuario_id,
                "conversa_id": str(conversa_id),
                "pergunta": pergunta,
                "resposta": resposta,
            }
        )


class FakeTokenUsageRepository:
    def __init__(self):
        self.registros = []

    async def inicializar(self):
        return None

    async def registrar(self, registro):
        self.registros.append(registro)

    async def fechar(self):
        return None
