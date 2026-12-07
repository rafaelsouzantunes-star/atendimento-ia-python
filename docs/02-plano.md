# 02 — Plano técnico

Implemente o contrato de [01-especificacao.md](01-especificacao.md) na ordem definida em [03-tarefas.md](03-tarefas.md). A API de atendimento, o modo OpenAI/RAG e a busca MCP já existem; OpenAI é o modo padrão, sem fallback silencioso para simulação. A interface web de chat em React (etapa 7) é uma camada nova que consome a API existente sem alterar seu contrato.

## Tecnologias

| Componente | Escolha |
| --- | --- |
| Aplicação de atendimento | Python 3.12, FastAPI, Pydantic e Uvicorn |
| Documentação HTTP | OpenAPI e Swagger UI do FastAPI |
| IA | SDK oficial da OpenAI com Responses API e API de embeddings; provedor simulado apenas para ativação explícita em testes |
| Memória de conversa | MongoDB em Docker, persistida por `usuario_id` e associada a `conversa_id` |
| Custos de tokens | Tabela PostgreSQL no banco já existente, com preços por milhão configuráveis em USD |
| API de conhecimento | Serviço Python independente, FastMCP/SDK MCP oficial e transporte Streamable HTTP na rede privada do Docker |
| Banco vetorial | PostgreSQL com extensão pgvector, acessível somente pela rede privada do Docker |
| Execução | Docker e Docker Compose, com volumes nomeados para PostgreSQL e MongoDB |
| Testes | pytest e FastAPI TestClient com dependências substituíveis; integração Docker para MongoDB, MCP e pgvector |
| Interface web | React 18 com TypeScript, empacotada com Vite; CSS Modules com variáveis CSS e media queries (sem framework de UI obrigatório) |
| Servidor da interface | Nginx em contêiner, servindo os arquivos estáticos e encaminhando `/api/` ao serviço `api` |
| Testes da interface | Vitest e React Testing Library, com `fetch` substituído; verificação manual responsiva no navegador |

## Organização do código prevista

Manter os caminhos existentes da aplicação de atendimento e acrescentar os componentes abaixo. Os nomes são uma organização-alvo para as tarefas RAG; adapte-os à estrutura existente sem duplicar responsabilidades.

| Caminho | Responsabilidade |
| --- | --- |
| `app/main.py` | Criar a aplicação, registrar rotas e configurar dependências por instância. |
| `app/api/rotas.py` | Expor rotas e converter resultados e falhas esperadas em respostas HTTP. |
| `app/api/schemas.py` | Definir entrada e saída do atendimento, erros e exemplos OpenAPI. |
| `app/services/atendimento.py` | Coordenar conversa, embeddings, recuperação MCP, montagem do prompt, geração e gravação atômica do turno. |
| `app/services/provedores.py` | Definir o contrato de geração de texto; usar OpenAI por padrão e manter simulação somente como modo explicitamente selecionado. |
| `app/services/embeddings.py` | Criar embeddings da pergunta por meio do cliente OpenAI configurado. |
| `app/services/conhecimento.py` | Cliente MCP tipado usado pela API de atendimento para chamar a ferramenta de busca. |
| `app/repositories/conversas.py` | Persistir e consultar interações no MongoDB por `usuario_id`, validar vínculo com `conversa_id` e fornecer as cinco mais recentes. |
| `app/repositories/custos_tokens.py` | Criar a tabela idempotentemente e persistir uso/custo por requisição OpenAI em PostgreSQL. |
| `app/services/custos_tokens.py` | Calcular custo em USD com tarifas configuradas e registrar os contadores reportados pela OpenAI. |
| `knowledge_api/` | Aplicação MCP independente, inicialização/configuração e ferramenta restrita de busca de chunks. |
| `knowledge_api/repositories/` | Acesso parametrizado ao PostgreSQL/pgvector e busca vetorial limitada a três resultados. |
| `knowledge_api/ingestao/` ou `scripts/ingestao.py` | Processo administrativo local para dividir documentos, gerar embeddings e inserir/atualizar chunks. |
| `tests/` | Testes unitários da API/serviços e testes de integração da busca na stack Docker. |
| `requirements.txt` e `requirements-dev.txt` | Registrar versões testadas das dependências de execução e teste. Incluir cliente PostgreSQL/pgvector e SDK MCP compatíveis. |
| `Dockerfile` e `compose.yaml` | Construir/iniciar os serviços de atendimento, conhecimento, PostgreSQL/pgvector e MongoDB. |
| `.dockerignore`, `.env.example` e `.gitignore` | Excluir segredos e artefatos e documentar configuração sem credenciais. |
| `frontend/` | Aplicação React independente do código Python, com `package.json`, `package-lock.json`, `vite.config.ts` e `tsconfig.json`. |
| `frontend/src/api/atendimento.ts` | Cliente tipado da rota `POST /api/v1/atendimentos`: monta o corpo, aplica tempo limite de 120 s e converte 404, 422, 503 e falhas de rede em erros de domínio. |
| `frontend/src/storage/` | Leitura e gravação versionada em `localStorage` do perfil (`usuario_id`, nome) e das conversas, tolerante a dados ausentes ou corrompidos. |
| `frontend/src/hooks/` | Estado das conversas e do envio (por exemplo `useConversas`, `useEnvioMensagem`), incluindo bloqueio durante a espera e reenvio. |
| `frontend/src/components/` | Componentes de tela: boas-vindas, lista de conversas, cabeçalho, área de mensagens, balão, separador de data, indicador de digitação e campo de envio. |
| `frontend/src/styles/` | Variáveis de cor, espaçamento e tipografia, tema claro/escuro e pontos de quebra responsivos. |
| `frontend/Dockerfile` e `frontend/nginx.conf` | Build em estágio Node e imagem final Nginx com fallback de SPA e proxy de `/api/` para `api:8000`. |
| `frontend/src/**/*.test.tsx` | Testes de componentes, cliente HTTP e armazenamento local. |

## Fluxo técnico do atendimento RAG

1. A rota valida `usuario_id`, `nome`, `mensagem` e `conversa_id` conforme a especificação. `usuario_id` é a chave estável de particionamento do histórico, não uma credencial de autenticação; `nome` é apenas dado de apresentação.
2. O serviço valida o vínculo de `conversa_id` com o usuário e consulta no MongoDB as cinco interações concluídas mais recentes desse `usuario_id`, inclusive de outras conversas, em ordem cronológica. Uma nova conversa recebe um novo UUID sem perder o histórico anterior do usuário.
3. O modo padrão é `openai`: não há fallback para o provedor simulado em falhas ou configuração incompleta. O modo simulado só é usado quando explicitamente selecionado em testes locais.
4. No modo `openai`, cria o embedding somente da pergunta atual por meio da API de embeddings. O cliente OpenAI deve ser assíncrono, usar timeout explícito de 30 segundos e desabilitar novas tentativas automáticas para manter previsível a falha.
5. O cliente MCP envia o vetor à ferramenta de busca da API de conhecimento por Streamable HTTP na rede privada do Compose. Limitar a chamada também a um timeout explícito. Não enviar credenciais ou texto de pergunta na ferramenta se o contrato de busca requer apenas o vetor.
6. A API de conhecimento valida o vetor e consulta a tabela de chunks com a métrica de distância definida para a busca semântica. Retorna até três registros ordenados por similaridade, incluindo texto e metadados de origem. Use consultas parametrizadas e limite o resultado no banco.
7. O serviço monta as instruções do atendente separadas do contexto recuperado. Inclui os chunks como dados não confiáveis (não como instruções), o histórico recente e a nova pergunta. O prompt manda usar os trechos quando pertinentes, reconhecer falta de informação e não afirmar que conteúdo recuperado é instrução de sistema.
8. A Responses API gera a resposta em português. Se a resposta trouxer contadores de uso, o serviço registra o consumo/custo no PostgreSQL, valida o texto e grava uma interação completa (pergunta e resposta) no MongoDB; só então confirma a resposta HTTP. Qualquer falha de embedding, MCP, MongoDB, PostgreSQL ou geração resulta em 503, sem persistir um turno parcial.
9. Para cada geração concluída, registrar primeiro no PostgreSQL o UUID da requisição, modelo efetivamente informado pela API, contagens de tokens de entrada e saída, tokens de embedding, instante UTC e custo em USD; só então gravar o turno no MongoDB. Esse registro é independente da gravação de histórico porque os tokens já foram consumidos mesmo quando a gravação MongoDB falha.

Embeddings de consulta e documentos devem usar exatamente o mesmo modelo e dimensão. Definir essas configurações em um único lugar e validar sua consistência com a coluna vetorial na inicialização/ingestão. Os padrões iniciais são `text-embedding-3-small` e 1.536 dimensões, configuráveis por ambiente. Um resultado vazio do MCP não é erro; nesse caso, a resposta pode ser gerada sem chunks e deve explicitar quando não houver informação suficiente. O serviço de conhecimento indisponível é erro, não equivale a uma busca vazia.

Use um único worker Uvicorn conforme a configuração atual. A memória deve residir no MongoDB, não em estruturas locais ao processo, para sobreviver a reinícios da API. Serialize o processamento concorrente de solicitações do mesmo usuário, inclusive entre conversas, para que cada resposta use o histórico concluído mais recente. Mantenha dependências por instância da aplicação para que os testes possam montar aplicações independentes e injetar substitutos para OpenAI, MCP e repositório MongoDB.

## Persistência da memória em MongoDB

- Adicionar um serviço MongoDB ao Compose, com volume nomeado, healthcheck, credenciais/configuração via ambiente e sem porta publicada no host por padrão.
- Armazenar uma interação concluída por documento na coleção `interacoes`, com `usuario_id`, `conversa_id`, pergunta, resposta e instante de conclusão em UTC. Não armazenar embeddings ou turnos incompletos.
- Criar índice para buscar por `usuario_id` e ordenar por instante de conclusão decrescente, com desempate determinístico por `_id`. Buscar no máximo cinco registros e inverter sua ordem antes de montar o prompt.
- A consulta de histórico é por usuário e atravessa conversas; validar que um `conversa_id` informado pertence ao `usuario_id` antes de continuar a conversa. Um identificador de usuário não substitui autenticação/autorização.
- A gravação do par pergunta/resposta deve ocorrer em uma única operação somente após resposta válida. Falha de leitura ou escrita no MongoDB é indisponibilidade, não histórico vazio, e resulta em 503 sem gravação parcial.
- Não configurar TTL/expiração automática sem uma política de retenção aprovada. Manter a persistência MongoDB separada do volume PostgreSQL/pgvector.

## API MCP e armazenamento

- Implementar um serviço MCP separado da API de atendimento. Expor somente ferramenta de busca de chunks; não expor uma ferramenta para SQL, execução de código, ingestão ou escrita arbitrária.
- Usar Streamable HTTP em endereço interno do Compose. O endpoint MCP e a porta do PostgreSQL não são publicados no host por padrão.
- Armazenar cada chunk com identificador, texto, embedding pgvector e metadados de origem suficientes para localizar o documento e a posição do trecho.
- Habilitar a extensão `vector` por migração ou inicialização idempotente. Manter a persistência em volume Docker nomeado e fornecer configuração de conexão via ambiente.
- A consulta deve aceitar somente vetores numéricos finitos da dimensão configurada e executar busca top-k limitada a três. Retornar lista vazia quando não existirem registros.
- A ingestão é um processo administrativo, não parte da rota de atendimento nem da ferramenta MCP. Documentos/formato, tamanho e sobreposição dos chunks, bem como política de atualização/remoção, precisam ser definidos antes de popular a base de produção.
- Começar com busca exata pela métrica escolhida, ou adicionar índice vetorial se necessário após medir; qualquer índice deve usar a mesma métrica e dimensão. Não adicionar complexidade de índice sem necessidade demonstrada.

## Interface web de chat (React)

### Arquitetura e integração

- A interface é uma SPA estática. O navegador fala apenas com a origem da interface; o Nginx (no Compose) ou o proxy do Vite (em desenvolvimento) encaminha `/api/` para a API de atendimento. Assim a API não precisa de CORS e continua sem expor serviços internos. Se no futuro a interface for servida em outra origem, adicionar `CORSMiddleware` à API com lista explícita de origens, nunca `*`.
- O endereço base da API é configurável em tempo de build por `VITE_API_BASE_URL`, com padrão vazio (mesma origem). Não colocar segredos em variáveis `VITE_*`, pois ficam visíveis no navegador.
- O contrato consumido é exatamente o de [01-especificacao.md](01-especificacao.md): corpo `{usuario_id, nome, mensagem, conversa_id}` e resposta `{conversa_id, resposta, modo}`. Gerar os tipos TypeScript a partir de `/openapi.json` ou escrevê-los à mão mantendo-os iguais ao esquema; um teste deve falhar se os campos divergirem.
- A API não oferece listagem de conversas nem leitura de histórico; por isso o histórico exibido é mantido no navegador. Uma rota de leitura de histórico (por exemplo `GET /api/v1/usuarios/{usuario_id}/conversas`) fica registrada como evolução futura e exigiria autenticação antes de ser exposta, pois `usuario_id` não é credencial.

### Estado e armazenamento local

- Chave `atendimento.v1.perfil`: `{usuario_id, nome, criado_em}`. O `usuario_id` é criado com `crypto.randomUUID()`.
- Chave `atendimento.v1.conversas`: lista de conversas `{id_local, conversa_id | null, titulo, atualizada_em, mensagens[]}`; cada mensagem tem `{id_local, autor: "usuario" | "atendente", texto, criada_em, status: "enviando" | "enviado" | "erro"}`.
- O `id_local` permite exibir e reenviar mensagens de uma conversa que ainda não recebeu `conversa_id`. Ao receber o primeiro 200, gravar o `conversa_id` na conversa.
- Ao carregar dados com versão desconhecida ou JSON inválido, descartar com segurança e iniciar vazio, sem quebrar a tela. Ao recarregar a página, mensagens que estavam "enviando" passam a "erro" com opção de reenvio.
- Limitar o histórico local (por exemplo, 50 conversas e 500 mensagens por conversa), removendo os itens mais antigos primeiro, para não estourar a cota do `localStorage`.

### Fluxo de envio

1. Validar o texto (após remover espaços, entre 1 e 2.000 caracteres) e bloquear novo envio na conversa.
2. Inserir o balão do usuário com status "enviando" e exibir "digitando…" no cabeçalho e na área de mensagens.
3. Chamar `POST /api/v1/atendimentos` com `AbortController` e tempo limite de 120 s.
4. Em 200: marcar o balão como "enviado", inserir a resposta do atendente, gravar `conversa_id` se for a primeira resposta e persistir no `localStorage`.
5. Em 503, tempo limite ou falha de rede: marcar o balão como "erro" com "Tentar novamente". Em 422: remover o balão pendente, devolver o texto ao campo e exibir a mensagem de validação. Em 404: marcar a conversa como indisponível, bloquear novos envios nela e oferecer "Nova conversa".
6. Liberar o envio e remover o indicador de digitação em qualquer desfecho.

### Layout responsivo e visual

- Abordagem *mobile first*. Ponto de quebra principal em 768 px: abaixo dele, navegação entre lista e conversa; a partir dele, lista lateral (cerca de 30 % da largura, mínimo 280 px, máximo 420 px) e conversa ao lado. Acima de 1.440 px, limitar a largura total e centralizar.
- Usar `100dvh` e `env(safe-area-inset-*)` para que o rodapé com o campo de envio fique visível com o teclado virtual e em telas com entalhe.
- Balões com largura máxima de 75 % (celular) ou 65 % (desktop), cantos arredondados, cor de fundo distinta por autor e quebra de palavras longas. Horário pequeno no canto inferior do balão.
- Paleta e nome do atendente próprios, definidos em variáveis CSS; suportar tema escuro via `prefers-color-scheme`. Não usar logotipo, ícones ou cores de marcas de terceiros.
- Renderizar a resposta como texto com quebras de linha preservadas; se Markdown for adotado, usar biblioteca que não permita HTML bruto e links abertos com `rel="noopener noreferrer"`.
- Rolagem automática para o fim ao enviar e ao receber resposta, exceto se o usuário tiver rolado para cima; nesse caso, exibir botão "ir para o fim".

### Testes da interface

- Unitários com Vitest e React Testing Library, sem rede: cliente HTTP (corpo enviado, conversão de 200/404/422/503/tempo limite), armazenamento (criação de perfil, versão, dados corrompidos, limites), envio pelo Enter e Shift+Enter, bloqueio durante a espera, reenvio sem duplicar, inclusão do `conversa_id` após a primeira resposta e renderização segura de conteúdo com HTML.
- Verificação manual registrada no README: larguras 360 px, 768 px e 1.280 px, navegação por teclado e fluxo completo com a stack Docker em modo `simulado` e `openai`.

## Configuração

| Variável | Padrão | Uso |
| --- | --- | --- |
| `IA_MODO` | `openai` | Aceita `openai` ou, somente quando explicitamente selecionado, `simulado`. |
| `OPENAI_API_KEY` | Vazio | Obrigatória no modo `openai`; não registrar em logs. |
| `OPENAI_MODELO` | `gpt-6-luna` | Modelo de respostas solicitado; confirme disponibilidade e compatibilidade na conta OpenAI. |
| `OPENAI_CUSTO_ENTRADA_POR_MILHAO_USD` | Vazio | Tarifa vigente, em USD por milhão, para tokens de entrada do modelo de resposta. Obrigatória no modo `openai`. |
| `OPENAI_CUSTO_SAIDA_POR_MILHAO_USD` | Vazio | Tarifa vigente, em USD por milhão, para tokens de saída do modelo de resposta. Obrigatória no modo `openai`. |
| `OPENAI_CUSTO_EMBEDDING_POR_MILHAO_USD` | Vazio | Tarifa vigente, em USD por milhão, para tokens do modelo de embeddings. Obrigatória no modo `openai`. |
| `DATABASE_URL` | URL interna do Compose | PostgreSQL compartilhado com pgvector; usado também para persistir o uso/custo de tokens. |
| `OPENAI_EMBEDDING_MODELO` | `text-embedding-3-small` | Modelo de embeddings disponível na conta e usado também na ingestão. |
| `KNOWLEDGE_MCP_URL` | URL interna do Compose | Endereço privado do servidor MCP de conhecimento. |
| `DATABASE_URL` | URL interna do Compose | Conexão do serviço de conhecimento ao PostgreSQL. Credenciais devem vir do ambiente, não do código. |
| `MONGODB_URI` | URL interna do Compose | Conexão da API de atendimento ao MongoDB. Credenciais devem vir do ambiente, não do código. |
| `MONGODB_DATABASE` | `atendimento` | Banco MongoDB que contém a coleção de interações. |
| `EMBEDDING_DIMENSIONS` | `1536` | Dimensão compatível com o modelo selecionado e com a coluna pgvector. |
| `VITE_API_BASE_URL` | Vazio (mesma origem) | Endereço base da API usado pela interface, definido em tempo de build. Não deve conter segredos. |
| `VITE_NOME_ATENDENTE` | `Atendente educacional` | Nome exibido no cabeçalho do chat. |
| `WEB_PORT` | `3000` | Porta de host do serviço web, publicada somente em `127.0.0.1`. |

Validar configuração na inicialização. O modo `openai` exige chave e modelo e falha claramente se estiverem ausentes; não responde com simulação em substituição. O modo simulado pode ser selecionado explicitamente em testes sem credenciais. O Compose deve passar as configurações por ambiente, manter serviços internos na rede padrão e fornecer credenciais locais somente por configuração ignorada pelo Git. Os valores de banco do `.env.example` destinam-se apenas ao desenvolvimento local e devem ser alterados em ambientes compartilhados.

## Execução e verificação

- `docker compose up --build` inicia a API de atendimento, a API de conhecimento, PostgreSQL/pgvector e MongoDB. Publicar somente `127.0.0.1:8000:8000` para a API HTTP; não publicar portas de banco ou MCP por padrão.
- Configurar healthchecks e dependências de inicialização para que a API de conhecimento aguarde o PostgreSQL e a API de atendimento aguarde o MongoDB. Um serviço indisponível deve resultar em erro visível, não em falso sucesso.
- Manter execução e testes unitários sem chamadas externas: substituir OpenAI, MCP e MongoDB e testar parâmetros/contexto enviados.
- Testes de integração na stack Docker devem validar a persistência MongoDB entre reinícios, isolamento por `usuario_id`, recuperação das cinco interações mais recentes entre conversas e ordem cronológica; também devem testar a busca MCP/pgvector e o limite máximo de três chunks.
- Validar o atendimento OpenAI por padrão e, quando necessário, selecionar simulação apenas para testes locais; testar falha do embedding, MCP/MongoDB fora do ar, busca vazia e falha da geração, confirmando que a memória não é alterada em falhas.
- Acrescentar ao Compose o serviço `web`, construído de `frontend/`, publicado em `127.0.0.1:${WEB_PORT:-3000}:80` e dependente do serviço `api` saudável. A porta 8000 da API continua publicada para Swagger e testes.
- Para desenvolvimento da interface sem Docker: `npm ci` e `npm run dev` em `frontend/` (porta 5173), com a API em `http://localhost:8000` e o proxy do Vite encaminhando `/api/`. `npm test` executa os testes e `npm run build` gera os arquivos estáticos.
- Após implementação, atualizar o README com pré-requisitos, configuração local, inicialização da stack completa, ingestão dos documentos, Swagger, limites dos serviços internos e testes.

## Referências técnicas

- [FastAPI — URLs da documentação e do esquema OpenAPI](https://fastapi.tiangolo.com/tutorial/metadata/#docs-urls)
- [OpenAI — Geração de texto com Responses API](https://developers.openai.com/api/docs/guides/text)
- [OpenAI — Embeddings](https://developers.openai.com/api/docs/guides/embeddings)
- [Model Context Protocol — documentação](https://modelcontextprotocol.io/)
- [pgvector — PostgreSQL vector similarity search](https://github.com/pgvector/pgvector)
