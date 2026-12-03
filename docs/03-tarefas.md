 # 03 — Tarefas de implementação

Use [01-especificacao.md](01-especificacao.md) como fonte das regras de negócio e [02-plano.md](02-plano.md) para as decisões técnicas. Implemente uma tarefa por vez. Marque o item apenas após verificar seu critério de conclusão.

As etapas 1 a 3 registram a entrega inicial da API de atendimento. A etapa 4 registra a integração RAG e a etapa 5 planeja a memória persistente em MongoDB. A memória em processo descrita nas tarefas concluídas das etapas anteriores corresponde à entrega inicial e será substituída pela etapa 5.

## Etapa 1 — API e fluxo em modo simulado

- [x] **T01 — Criar a estrutura do projeto.** Inspecionar o workspace e criar ou adaptar a aplicação FastAPI, o ambiente de dependências e a rota `GET /health`. **Rastreio** RF-06, RNF-01. **Conclui quando** `/health` responde com o JSON previsto e `/docs` abre localmente.
- [x] **T02 — Definir o contrato HTTP.** Criar os modelos Pydantic e a rota `POST /api/v1/atendimentos`. Validar mensagem e UUID. Declarar exemplos e respostas 200, 404, 422 e 503. **Depende de** T01. **Rastreio** RF-01, RF-03, RNF-01. **Conclui quando** o esquema OpenAPI descreve a rota e entradas inválidas recebem 422.
- [x] **T03 — Implementar atendimento e memória em modo simulado.** Criar o serviço, o repositório e o provedor simulado. Entregar o fluxo completo, preservar o UUID nas continuações, isolar históricos e gravar apenas turnos concluídos. **Depende de** T02. **Rastreio** RF-01, RF-02, RF-04, RF-05, RNF-04. **Conclui quando** é possível iniciar e continuar uma conversa pelo Swagger e receber 404 com um UUID válido desconhecido.

## Etapa 2 — Provedor real e contêiner

- [x] **T04 — Integrar a OpenAI.** Criar o provedor com Responses API, validar a configuração na inicialização e aplicar o tratamento de falhas. Preparar `.env.example` com valores vazios para chave e modelo e incluir as regras de exclusão para o `.env` real. **Depende de** T03. **Rastreio** RF-04, RF-05, RNF-03. **Conclui quando** um cliente SDK substituto comprova a montagem do contexto e o retorno 503 sem alterar o histórico em caso de falha.
- [x] **T05 — Empacotar para Docker.** Criar `Dockerfile`, `compose.yaml` e `.dockerignore`. Publicar a porta local 8000, usar um worker e iniciar em modo simulado por padrão na entrega inicial. A configuração atual usa OpenAI por padrão e exige credenciais, sem fallback para simulação. **Depende de** T04. **Rastreio** RF-06, RNF-02, RNF-03. **Critério validado na entrega inicial:** Compose subiu sem `.env` e a API respondeu em `/health` e no Swagger.

## Etapa 3 — Testes e entrega

- [x] **T06 — Automatizar a validação.** Cobrir saúde, esquema OpenAPI, criação e continuidade de conversa, isolamento por UUID, último conjunto de cinco pares em ordem, UUID desconhecido, limites da mensagem e falhas de geração sem gravação. Cobrir falha tanto na criação quanto na continuação e confirmar memória limpa ao criar outra instância da aplicação. **Depende de** T04. **Rastreio** RF-01 a RF-06, RNF-01, RNF-04. **Conclui quando** `python -m pytest -q` passa sem chave e sem rede.
- [x] **T07 — Preparar e executar o roteiro de demonstração.** Documentar no README a execução local e com Docker, os endereços das rotas, como ativar a OpenAI e como reutilizar o UUID no Swagger. Registrar o resultado dos testes e da demonstração em Docker. **Depende de** T05 e T06. **Rastreio** RNF-01 a RNF-04. **Conclui quando** o roteiro reproduz o fluxo descrito na especificação em modo simulado.

## Etapa 4 — Base de conhecimento RAG

- [x] **T08 — Fechar as decisões de embeddings e ingestão.** Selecionar um modelo de embeddings compatível com a conta OpenAI e registrar sua dimensão; definir documentos/fontes e formato inicial, estratégia de chunking (tamanho e sobreposição) e política de reprocessamento/remoção. Atualizar especificação e plano se as decisões alterarem o contrato. **Rastreio** RF-08, RNF-03. **Conclui quando** a configuração da API, a ingestão e o esquema vetorial compartilham um modelo e dimensão definidos, e o procedimento de ingestão tem entradas e regras reproduzíveis.
- [x] **T09 — Preparar PostgreSQL com pgvector.** Acrescentar ao Compose o serviço PostgreSQL com pgvector, volume persistente, credenciais locais configuráveis e healthcheck. Criar inicialização/migração idempotente para a extensão e tabela de chunks com embedding e metadados de origem. Manter banco sem porta publicada no host. **Depende de** T08. **Rastreio** RF-07, RF-08, RNF-02, RNF-03, RNF-04. **Conclui quando** o contêiner fica saudável, a tabela é criada com a dimensão definida e os dados permanecem após reiniciar o serviço.
- [x] **T10 — Criar ingestão local de documentos.** Implementar o processo administrativo definido em T08 para ler fontes aprovadas, dividir conteúdo, gerar embeddings pelo modelo configurado e inserir/atualizar chunks e metadados no PostgreSQL. Manter a ingestão fora das rotas públicas e das ferramentas MCP. **Depende de** T09. **Rastreio** RF-08, RNF-03, RNF-04. **Conclui quando** uma fonte de teste produz chunks consultáveis, repetição do processo segue a política definida e falhas não deixam registros parcialmente válidos.
- [x] **T11 — Expor busca vetorial por MCP.** Criar o serviço separado de conhecimento com ferramenta tipada de busca, transporte Streamable HTTP na rede interna do Compose e acesso parametrizado ao repositório pgvector. Validar valores e dimensão do vetor e retornar no máximo três resultados ordenados, com texto e metadados; uma base vazia retorna lista vazia. Não expor SQL arbitrário, escrita ou porta MCP no host. **Depende de** T09. **Rastreio** RF-07, RNF-02, RNF-03. **Conclui quando** cliente MCP de teste recupera os chunks esperados e respeita dimensão, ordenação e limite de resultados.
- [x] **T12 — Integrar RAG ao atendimento OpenAI.** Tornar `nome` obrigatório no contrato, criar embedding da pergunta, chamar a ferramenta MCP, compor o prompt com contexto/histórico/pergunta e gerar a resposta pela Responses API. Não usar simulação como padrão nem como fallback; mantê-la somente para ativação explícita em testes. Tratar resultado vazio conforme a especificação e retornar 503 sem gravação parcial em falha de embedding, MCP ou geração. **Depende de** T04, T10 e T11. **Rastreio** RF-01 a RF-05, RNF-03, RNF-04. **Conclui quando** testes com OpenAI e MCP substitutos comprovam o fluxo, o contexto enviado e a integridade da memória em falhas.
- [x] **T13 — Validar stack e documentar execução RAG.** Cobrir contrato atualizado, chamada de embeddings, busca MCP, resultado vazio, indisponibilidade, limite de três chunks e composição segura do prompt. Executar testes de integração com PostgreSQL/pgvector no Docker; atualizar o README com configuração, ingestão, inicialização dos serviços e roteiro Swagger. **Depende de** T12. **Rastreio** RF-01 a RF-08, RNF-01 a RNF-05. **Conclui quando** testes unitários passam sem credenciais/rede, testes de integração validam busca real e o README permite reproduzir o fluxo local.

## Etapa 5 — Memória conversacional persistente por usuário

- [x] **T14 — Definir o contrato de identidade e histórico.** Tornar `usuario_id` obrigatório e estável, distinto de `nome` e `conversa_id`; definir validação, consulta das cinco interações mais recentes entre conversas do mesmo usuário e validação de propriedade da conversa. Documentar que `usuario_id` não é autenticação. **Rastreio** RF-02, RF-03, RF-09, RNF-03. **Conclui quando** contrato, isolamento por usuário e formato dos registros MongoDB estão especificados.
- [x] **T15 — Adicionar MongoDB à stack Docker.** Incluir serviço MongoDB com volume persistente, credenciais/configuração via ambiente, healthcheck e dependência de inicialização da API; não publicar a porta do banco no host. **Depende de** T14. **Rastreio** RF-09, RNF-02, RNF-03, RNF-04. **Conclui quando** MongoDB fica saudável, acessível apenas na rede interna e preserva dados após reinício.
- [x] **T16 — Persistir e recuperar interações por usuário.** Implementar repositório MongoDB; aceitar `usuario_id`; validar vínculo entre usuário e conversa; carregar as cinco interações concluídas mais recentes do usuário em ordem cronológica, inclusive entre conversas; incluir o histórico no prompt e gravar pergunta/resposta somente após geração válida. Tratar indisponibilidade do MongoDB como 503 sem gravação parcial. **Depende de** T14 e T15. **Rastreio** RF-01 a RF-05, RF-09, RNF-03, RNF-04. **Conclui quando** o histórico persiste após reiniciar a API e é isolado por usuário.
- [x] **T17 — Validar a memória conversacional persistente.** Cobrir contrato e validação de `usuario_id`, limite e ordem das cinco interações, compartilhamento entre conversas do mesmo usuário, isolamento entre usuários, conversa inexistente ou de outro usuário, persistência após reinício e falhas sem gravação parcial. Executar testes de integração com MongoDB no Docker. **Depende de** T16. **Rastreio** RF-01 a RF-06, RF-09, RNF-01 a RNF-05. **Conclui quando** testes unitários passam sem serviços externos e testes de integração verificam persistência e isolamento reais.

## Primeiro prompt para o GitHub Copilot no VS Code

Abra a pasta do projeto com estes três arquivos na raiz. Adicione-os ao contexto do Copilot e use o modo Agente com este prompt.

```text
Leia por inteiro 01-especificacao.md, 02-plano.md e 03-tarefas.md.
Inspecione o projeto e implemente somente a tarefa T01, aproveitando a estrutura
existente quando ela atender ao plano. Execute as verificações previstas para
T01 e relate os arquivos alterados, os comandos executados e seus resultados.
Se encontrar uma contradição que bloqueie a tarefa, indique os trechos em questão.
Marque T01 em 03-tarefas.md apenas se o critério de conclusão for verificado.
Depois, pare para revisão.
```

Após revisar o resultado, use o mesmo prompt com o identificador da próxima tarefa. Se uma regra de negócio mudar, atualize primeiro a especificação e revise os itens afetados no plano e na lista de tarefas.
