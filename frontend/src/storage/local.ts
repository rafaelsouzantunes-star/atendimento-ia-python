export type Profile = {
  usuarioId: string;
  nome: string;
  criadoEm: string;
};

export type Message = {
  idLocal: string;
  author: "usuario" | "atendente";
  text: string;
  createdAt: string;
  status: "enviando" | "enviado" | "erro";
};

export type Conversation = {
  idLocal: string;
  conversaId: string | null;
  title: string;
  updatedAt: string;
  messages: Message[];
  unavailable?: boolean;
};

const PROFILE_KEY = "atendimento.v1.perfil";
const CONVERSATIONS_KEY = "atendimento.v1.conversas";
const MAX_CONVERSATIONS = 50;
const MAX_MESSAGES = 500;

function readJson(key: string): unknown {
  try {
    const value = window.localStorage.getItem(key);
    return value ? JSON.parse(value) as unknown : null;
  } catch {
    return null;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function loadProfile(): Profile | null {
  const value = readJson(PROFILE_KEY);
  if (
    !isRecord(value) ||
    value.version !== 1 ||
    !isRecord(value.data) ||
    typeof value.data.usuario_id !== "string" ||
    typeof value.data.nome !== "string" ||
    typeof value.data.criado_em !== "string"
  ) return null;

  const nome = value.data.nome.trim();
  if (!value.data.usuario_id || !nome || nome.length > 100) return null;
  return { usuarioId: value.data.usuario_id, nome, criadoEm: value.data.criado_em };
}

export function createProfile(nome: string): Profile {
  if (!crypto.randomUUID) throw new Error("Este navegador não oferece suporte à criação de identificadores seguros.");
  return { usuarioId: crypto.randomUUID(), nome: nome.trim(), criadoEm: new Date().toISOString() };
}

export function saveProfile(profile: Profile): void {
  window.localStorage.setItem(PROFILE_KEY, JSON.stringify({
    version: 1,
    data: { usuario_id: profile.usuarioId, nome: profile.nome, criado_em: profile.criadoEm },
  }));
}

function parseMessage(value: unknown): Message | null {
  if (
    !isRecord(value) ||
    typeof value.id_local !== "string" ||
    (value.autor !== "usuario" && value.autor !== "atendente") ||
    typeof value.texto !== "string" ||
    typeof value.criada_em !== "string" ||
    (value.status !== "enviando" && value.status !== "enviado" && value.status !== "erro")
  ) return null;
  return {
    idLocal: value.id_local,
    author: value.autor,
    text: value.texto,
    createdAt: value.criada_em,
    status: value.status === "enviando" ? "erro" : value.status,
  };
}

function parseConversation(value: unknown): Conversation | null {
  if (
    !isRecord(value) ||
    typeof value.id_local !== "string" ||
    (typeof value.conversa_id !== "string" && value.conversa_id !== null) ||
    typeof value.titulo !== "string" ||
    typeof value.atualizada_em !== "string" ||
    !Array.isArray(value.mensagens)
  ) return null;
  const messages = value.mensagens.flatMap((message) => {
    const parsed = parseMessage(message);
    return parsed ? [parsed] : [];
  });
  if (messages.length !== value.mensagens.length) return null;
  return {
    idLocal: value.id_local,
    conversaId: value.conversa_id,
    title: value.titulo,
    updatedAt: value.atualizada_em,
    messages: messages.slice(-MAX_MESSAGES),
    unavailable: value.indisponivel === true,
  };
}

export function loadConversations(): Conversation[] {
  const value = readJson(CONVERSATIONS_KEY);
  if (!isRecord(value) || value.version !== 1 || !Array.isArray(value.data)) return [];
  return value.data
    .map(parseConversation)
    .filter((conversation): conversation is Conversation => conversation !== null)
    .sort((first, second) => second.updatedAt.localeCompare(first.updatedAt))
    .slice(0, MAX_CONVERSATIONS);
}

export function saveConversations(conversations: Conversation[]): void {
  const limited = [...conversations]
    .sort((first, second) => second.updatedAt.localeCompare(first.updatedAt))
    .slice(0, MAX_CONVERSATIONS)
    .map((conversation) => ({
      id_local: conversation.idLocal,
      conversa_id: conversation.conversaId,
      titulo: conversation.title,
      atualizada_em: conversation.updatedAt,
      indisponivel: conversation.unavailable === true,
      mensagens: conversation.messages.slice(-MAX_MESSAGES).map((message) => ({
        id_local: message.idLocal,
        autor: message.author,
        texto: message.text,
        criada_em: message.createdAt,
        status: message.status,
      })),
    }));
  window.localStorage.setItem(CONVERSATIONS_KEY, JSON.stringify({ version: 1, data: limited }));
}

export function createConversation(): Conversation {
  return {
    idLocal: crypto.randomUUID(),
    conversaId: null,
    title: "",
    updatedAt: new Date().toISOString(),
    messages: [],
  };
}
