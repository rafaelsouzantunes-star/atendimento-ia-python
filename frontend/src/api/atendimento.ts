export type AtendimentoInput = {
  usuario_id: string;
  nome: string;
  mensagem: string;
  conversa_id: string | null;
};

type AtendimentoResponse = {
  conversa_id: string;
  resposta: string;
  modo: "simulado" | "openai";
};

export type AtendimentoResult =
  | ({ kind: "success" } & AtendimentoResponse)
  | { kind: "not-found" }
  | { kind: "validation"; message: string }
  | { kind: "unavailable"; message: string };

const TIMEOUT_MS = 120_000;

function endpoint(): string {
  const base = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
  return `${base}/api/v1/atendimentos`;
}

export async function enviarAtendimento(
  input: AtendimentoInput,
  fetcher: typeof fetch = fetch,
): Promise<AtendimentoResult> {
  const controller = new AbortController();
  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, TIMEOUT_MS);

  try {
    const response = await fetcher(endpoint(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
      signal: controller.signal,
    });

    if (response.status === 404) return { kind: "not-found" };
    if (response.status === 422) {
      return { kind: "validation", message: "Não foi possível enviar. Confira os dados e tente novamente." };
    }
    if (response.status === 503) {
      return { kind: "unavailable", message: "O atendimento está temporariamente indisponível. Tente novamente em instantes." };
    }
    if (!response.ok) {
      return { kind: "unavailable", message: "Não foi possível concluir o envio. Tente novamente." };
    }

    const data: unknown = await response.json();
    if (
      typeof data === "object" &&
      data !== null &&
      "conversa_id" in data &&
      typeof data.conversa_id === "string" &&
      "resposta" in data &&
      typeof data.resposta === "string" &&
      "modo" in data &&
      (data.modo === "simulado" || data.modo === "openai")
    ) {
      return {
        kind: "success",
        conversa_id: data.conversa_id,
        resposta: data.resposta,
        modo: data.modo,
      };
    }
    return { kind: "unavailable", message: "O serviço retornou uma resposta inválida. Tente novamente." };
  } catch {
    return timedOut
      ? { kind: "unavailable", message: "A resposta está demorando mais que o esperado. Tente novamente." }
      : { kind: "unavailable", message: "Não foi possível conectar ao atendimento. Verifique sua conexão e tente novamente." };
  } finally {
    clearTimeout(timeout);
  }
}
