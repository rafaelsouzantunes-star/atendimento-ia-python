/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string;
  readonly VITE_NOME_ATENDENTE: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
