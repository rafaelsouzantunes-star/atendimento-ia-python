import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  createProfile,
  loadConversations,
  loadProfile,
  saveConversations,
  saveProfile,
  type Conversation,
} from "./local";

describe("armazenamento local versionado", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.stubGlobal("crypto", { randomUUID: () => "uuid-local" });
  });

  it("cria e reutiliza perfil com usuario_id estável", () => {
    const profile = createProfile("  Ana  ");
    saveProfile(profile);
    expect(profile.nome).toBe("Ana");
    expect(loadProfile()).toEqual(profile);
  });

  it("descarta JSON corrompido e versões desconhecidas", () => {
    window.localStorage.setItem("atendimento.v1.perfil", "{");
    window.localStorage.setItem("atendimento.v1.conversas", JSON.stringify({ version: 8, data: [] }));
    expect(loadProfile()).toBeNull();
    expect(loadConversations()).toEqual([]);
  });

  it("limita conversas e mensagens e transforma envio pendente em falha ao restaurar", () => {
    const conversations: Conversation[] = Array.from({ length: 51 }, (_, index) => ({
      idLocal: `conversation-${index}`,
      conversaId: null,
      title: `Conversa ${index}`,
      updatedAt: new Date(2025, 0, index + 1).toISOString(),
      messages: Array.from({ length: 501 }, (_item, message) => ({
        idLocal: `message-${message}`,
        author: "usuario" as const,
        text: `mensagem ${message}`,
        createdAt: new Date().toISOString(),
        status: message === 500 ? "enviando" as const : "enviado" as const,
      })),
    }));
    saveConversations(conversations);
    const loaded = loadConversations();
    expect(loaded).toHaveLength(50);
    expect(loaded[0].messages).toHaveLength(500);
    expect(loaded[0].messages.at(-1)?.status).toBe("erro");
  });
});
