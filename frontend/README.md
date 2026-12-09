# Interface web de chat

Aplicação React + TypeScript (Vite) que consome `POST /api/v1/atendimentos`.
Instruções de execução, testes e Docker estão no [README principal](../README.md);
regras e requisitos em [docs/01-especificacao.md](../docs/01-especificacao.md).

```powershell
npm ci
npm run dev    # http://localhost:5173, com proxy de /api/ para http://localhost:8000
npm test
npm run lint
npm run build
```
