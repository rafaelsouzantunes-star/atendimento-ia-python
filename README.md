# Atendente educacional com RAG

API REST de atendimento educacional com memória temporária por conversa, geração
OpenAI opcional e busca semântica em PostgreSQL/pgvector por uma API MCP.

## Executar a stack local

Requer Docker Desktop em execução. O modo padrão é `simulado`, não exige chave
OpenAI e inicia a API, o serviço MCP e o banco local:

```powershell
docker compose up --build -d
docker compose ps
```

Abra http://localhost:8000/docs para usar o Swagger. A API fica em
`http://localhost:8000`; `/health` verifica a aplicação e `/openapi.json` contém
o contrato. O PostgreSQL e o endpoint MCP são acessíveis somente pela rede
interna do Compose. Os chunks persistem no volume Docker `pgvector_data`; o
histórico de conversas fica apenas na memória do processo da API.

O Compose usa a porta de host `127.0.0.1:8000`. Para parar os serviços sem apagar
a base:

```powershell
docker compose down
```

Não use `docker compose down -v` se quiser preservar os dados vetoriais.

## Ativar o atendimento OpenAI/RAG

Copie o exemplo de configuração e edite `.env` localmente:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Configure `OPENAI_API_KEY`, `OPENAI_MODELO` com um modelo Responses disponível
na sua conta, `IA_MODO=openai` e mantenha os valores compatíveis de embedding:

```dotenv
IA_MODO=openai
OPENAI_API_KEY=sua-chave-local
OPENAI_MODELO=seu-modelo-de-respostas
OPENAI_EMBEDDING_MODELO=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536
```

O projeto inclui um documento didático de exemplo em `knowledge/`. A ingestão
envia seu conteúdo à API de embeddings configurada, por isso exige chave válida
e acesso à OpenAI:

```powershell
docker compose --profile tools run --rm ingestao
docker compose up --build -d
```

A ingestão lê arquivos `.md` e `.txt`, divide em trechos de até 1.200 caracteres
com sobreposição de 150 caracteres, gera embeddings em lotes e substitui os
chunks anteriores da mesma fonte em uma transação. Adicione documentos
aprovados a `knowledge/` e repita o comando para atualizar a base. Use o mesmo
modelo e dimensão para documentos e perguntas.

O endpoint de atendimento recebe `nome`, `mensagem` e opcionalmente
`conversa_id`. Cada requisição OpenAI cria o embedding da pergunta, consulta a
ferramenta MCP `search_knowledge_chunks`, incorpora até três trechos ao prompt e
gera a resposta. Para uma busca vazia, o atendimento pode responder sem contexto
recuperado; falhas da OpenAI ou do MCP retornam 503 sem gravar o turno.

Não versione nem compartilhe `.env`. A senha padrão do PostgreSQL no exemplo é
somente para desenvolvimento local; troque-a em qualquer ambiente compartilhado
e não publique as portas do banco ou do MCP.

## Executar localmente sem Docker

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Sem variáveis OpenAI, o modo local permanece simulado. Para usar RAG fora do
Compose, configure as variáveis de ambiente da aplicação e inicie PostgreSQL com
pgvector e a API MCP conforme `docs/02-plano.md`.

## Testes

Os testes unitários não fazem chamadas externas:

```powershell
python -m pytest -q
```

Para validar a integração real com PostgreSQL/pgvector, suba a stack e execute:

```powershell
docker compose up --build -d
docker compose --profile tests run --rm integration_tests
```
