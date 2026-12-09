import { describe, expect, it, vi } from "vitest";
import { enviarAtendimento, type AtendimentoInput } from "./atendimento";

const input: AtendimentoInput = {
  usuario_id: "uuid-do-usuario",
  nome: "Rafa",
  mensagem: "O que é uma API?",
  conversa_id: null,
};

function response(status: number, body: unknown = {}) {
  return { status, ok: status >= 200 && status < 300, json: async () => body } as Response;
}

describe("enviarAtendimento", () => {
  it("envia o contrato da API e converte a resposta de sucesso", async () => {
    const fetcher = vi.fn<typeof fetch>().mockResolvedValue(response(200, {
      conversa_id: "conversa-123",
      resposta: "Uma API conecta sistemas.",
      modo: "simulado",
    }));

    await expect(enviarAtendimento(input, fetcher)).resolves.toEqual({
      kind: "success",
      conversa_id: "conversa-123",
      resposta: "Uma API conecta sistemas.",
      modo: "simulado",
    });
    expect(fetcher).toHaveBeenCalledWith("/api/v1/atendimentos", expect.objectContaining({
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    }));
  });

  it.each([
    [404, "not-found"],
    [422, "validation"],
    [503, "unavailable"],
  ] as const)("converte HTTP %i em resultado de domínio", async (status, kind) => {
    const fetcher = vi.fn<typeof fetch>().mockResolvedValue(response(status));
    await expect(enviarAtendimento(input, fetcher)).resolves.toMatchObject({ kind });
  });

  it("converte falha de rede e resposta inválida sem expor erro técnico", async () => {
    const network = vi.fn<typeof fetch>().mockRejectedValue(new Error("ECONNREFUSED"));
    await expect(enviarAtendimento(input, network)).resolves.toMatchObject({
      kind: "unavailable",
      message: expect.not.stringContaining("ECONNREFUSED"),
    });
    const malformed = vi.fn<typeof fetch>().mockResolvedValue(response(200, { raw: "<script>" }));
    await expect(enviarAtendimento(input, malformed)).resolves.toMatchObject({ kind: "unavailable" });
  });

  it("reconhece timeout de 120 segundos", async () => {
    vi.useFakeTimers();
    const fetcher = vi.fn<typeof fetch>().mockImplementation((_url, options) =>
      new Promise((_resolve, reject) => {
        options?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
      }),
    );
    const request = enviarAtendimento(input, fetcher);
    await vi.advanceTimersByTimeAsync(120_000);
    await expect(request).resolves.toMatchObject({ kind: "unavailable", message: expect.stringContaining("demorando") });
    vi.useRealTimers();
  });
});
