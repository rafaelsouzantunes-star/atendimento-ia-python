# Atendente educacional com RAG

API REST de atendimento educacional com histórico persistente por usuário em MongoDB,
embeddings OpenAI e busca semântica em PostgreSQL/pgvector por uma API MCP,
seguida de geração de resposta pela OpenAI Responses API.

## Executar a stack local

Requer Docker Desktop e uma chave/modelo OpenAI configurados. A API inicia em
modo `openai` por padrão: sem credenciais válidas ela falha explicitamente, sem
responder com conteúdo simulado. Prepare o arquivo local sem sobrescrever uma
configuração existente:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Edite OPENAI_API_KEY e as tarifas atuais de tokens no arquivo .env
docker compose up --build -d
docker compose ps
```

Abra http://localhost:8000/docs para usar o Swagger. A API fica em
`http://localhost:8000`; `/health` verifica a aplicação e `/openapi.json` contém
o contrato. O PostgreSQL e o endpoint MCP são acessíveis somente pela rede
interna do Compose. Os chunks persistem no volume Docker `pgvector_data`; o
histórico de interações persiste no volume `mongodb_data`. O MongoDB, o
PostgreSQL e o endpoint MCP não publicam portas no host.

O Compose usa a porta de host `127.0.0.1:8000`. Para parar os serviços sem apagar
a base:

```powershell
docker compose down
```

Não use `docker compose down -v` se quiser preservar o histórico ou os dados
vetoriais.

## Configuração OpenAI/RAG

Confirme no `.env` que o modo é `openai`, informe uma chave válida e um modelo
compatível com a Responses API. O modo `simulado` só é ativado se selecionado
explicitamente e não é o padrão da stack.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Configure `OPENAI_API_KEY`, `OPENAI_MODELO` com um modelo Responses disponível
na sua conta, `IA_MODO=openai` e mantenha os valores compatíveis de embedding:

```dotenv
IA_MODO=openai
OPENAI_API_KEY=sua-chave-local
OPENAI_MODELO=gpt-6-luna
OPENAI_EMBEDDING_MODELO=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536
OPENAI_CUSTO_ENTRADA_POR_MILHAO_USD=
OPENAI_CUSTO_SAIDA_POR_MILHAO_USD=
OPENAI_CUSTO_EMBEDDING_POR_MILHAO_USD=
```

As três tarifas devem ser valores decimais não negativos em USD por milhão de
tokens, conferidos para os modelos habilitados na sua conta. Elas são obrigatórias
no modo `openai`; o projeto não presume preços para `gpt-6-luna`. Esse nome é o
modelo padrão solicitado, mas confirme sua disponibilidade na conta antes de
iniciar.

O Compose também configura o MongoDB local. `MONGODB_USER`, `MONGODB_PASSWORD`,
`MONGODB_URI` e `MONGODB_DATABASE` ficam no `.env`; altere as credenciais
locais antes de compartilhar o ambiente e mantenha usuário/senha da URI
compatíveis com os valores usados para inicializar o container.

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

O endpoint de atendimento recebe `usuario_id`, `nome`, `mensagem` e,
opcionalmente, `conversa_id`. Use o mesmo `usuario_id` estável nas solicitações
do mesmo usuário; ele particiona o histórico, mas não autentica o solicitante.
Cada chamada carrega as cinco interações concluídas mais recentes desse usuário
no MongoDB, inclusive de outras conversas, e as inclui no prompt. Após uma
resposta válida, a pergunta e a resposta são persistidas juntas. Cada requisição
OpenAI também cria o embedding da pergunta, consulta a ferramenta MCP
`search_knowledge_chunks`, incorpora até três trechos ao prompt e gera a
resposta. Para uma busca vazia, o atendimento pode responder sem contexto
recuperado; falhas da OpenAI, MCP ou MongoDB retornam 503 sem gravar um turno
parcial.
Execute a ingestão ao adicionar ou alterar documentos; sem chunks na base, a
busca retorna vazia e a resposta não terá referências recuperadas.

Cada atendimento OpenAI que retorna qualquer contador de uso registra UUID,
modelo de resposta e de embeddings, horário UTC, tokens de entrada/saída/
embeddings e custo total em USD na tabela `ai_token_usage` do PostgreSQL. Os
contadores vêm da API OpenAI e os custos são calculados com as tarifas
configuradas acima. A tabela é criada automaticamente; falha ao gravar custos
resulta em HTTP 503 e impede a gravação do turno no MongoDB. O modo simulado não
registra uso de tokens.

Não versione nem compartilhe `.env`. A senha padrão do PostgreSQL no exemplo é
somente para desenvolvimento local; troque-a em qualquer ambiente compartilhado
e não publique as portas do banco ou do MCP.

## Executar localmente sem Docker

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Configure `.env` antes de iniciar. Sem a chave ou o modelo, a aplicação não
inicia em modo de atendimento. Para usar a API fora do Compose, configure
`MONGODB_URI` para um MongoDB acessível pelo host e inicie também PostgreSQL com
pgvector e a API MCP conforme `docs/02-plano.md`.

## Testes

Os testes unitários não fazem chamadas externas:

```powershell
python -m pytest -q
```

Para validar as integrações reais com MongoDB e PostgreSQL/pgvector, suba a
stack e execute:

```powershell
docker compose up --build -d
docker compose --profile tests run --build --rm integration_tests
```

### Validação registrada

- `python -m pytest -q`: 29 testes passaram; 5 testes de integração foram
  ignorados por exigirem a stack Docker.
- `docker compose --profile tests run --build --rm integration_tests`: 5 testes
  de integração passaram, validando a busca MCP/pgvector, memória MongoDB e
  registro de custo de tokens no PostgreSQL.
- Demonstração da entrega inicial: `/health` e `/docs` responderam HTTP 200 e
  uma conversa de teste foi continuada com o mesmo UUID. O registro de validação
  no PostgreSQL permaneceu após reiniciar o serviço do banco.
- A execução atual usa `openai` por padrão. A simulação fica restrita à seleção
  explícita de `IA_MODO=simulado`, usada também nos testes automatizados.
