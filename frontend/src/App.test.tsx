import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";

const fetchMock = vi.fn<typeof fetch>();

function successfulResponse(conversaId = "conversa-servidor", resposta = "Resposta do atendente") {
  return {
    ok: true,
    status: 200,
    json: async () => ({ conversa_id: conversaId, resposta, modo: "simulado" }),
  } as Response;
}

describe("chat", () => {
  beforeEach(() => {
    window.localStorage.clear();
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
    let id = 0;
    vi.stubGlobal("crypto", { randomUUID: () => `uuid-${++id}` });
  });

  it("pede o nome, mantém conversa e escapa HTML enviado pelo atendente", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByLabelText("Como podemos chamar você?"), "Ana");
    await user.click(screen.getByRole("button", { name: /começar a conversar/i }));
    await user.click(screen.getByRole("button", { name: /iniciar uma conversa/i }));
    fetchMock.mockResolvedValue(successfulResponse("conversa-1", "<img src=x onerror=alert(1)>"));
    await user.type(screen.getByLabelText("Escreva sua mensagem"), "O que é React?");
    await user.keyboard("{Enter}");

    expect(await within(screen.getByRole("log")).findByText("<img src=x onerror=alert(1)>")).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();
    fetchMock.mockResolvedValueOnce(successfulResponse("conversa-1", "Ligue para **(21) 2262-9043** <b>x</b>"));
    await user.type(screen.getByLabelText("Escreva sua mensagem"), "Telefone?");
    await user.keyboard("{Enter}");
    const bold = await within(screen.getByRole("log")).findByText("(21) 2262-9043");
    expect(bold.tagName).toBe("STRONG");
    expect(within(screen.getByRole("log")).getByText(/<b>x<\/b>/)).toBeInTheDocument();
    await waitFor(() => expect(JSON.parse(window.localStorage.getItem("atendimento.v1.conversas") ?? "{}").data[0].conversa_id).toBe("conversa-1"));

    await user.type(screen.getByLabelText("Escreva sua mensagem"), "E TypeScript?");
    await user.keyboard("{Enter}");
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(3));
    expect(JSON.parse(String(fetchMock.mock.calls[2][1]?.body)).conversa_id).toBe("conversa-1");
    expect(screen.getByText(/modo de demonstração/i)).toBeInTheDocument();
  });

  it("usa Shift+Enter para quebra de linha e bloqueia envio concorrente", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByLabelText("Como podemos chamar você?"), "Ana");
    await user.click(screen.getByRole("button", { name: /começar a conversar/i }));
    await user.click(screen.getByRole("button", { name: /iniciar uma conversa/i }));
    let finish!: (value: Response) => void;
    fetchMock.mockReturnValue(new Promise((resolve) => { finish = resolve; }));
    const textarea = screen.getByLabelText("Escreva sua mensagem");
    await user.type(textarea, "linha um");
    await user.keyboard("{Shift>}{Enter}{/Shift}");
    await user.type(textarea, "linha dois");
    expect(textarea).toHaveValue("linha um\nlinha dois");
    await user.keyboard("{Enter}");
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(screen.getByRole("button", { name: "Enviar mensagem" })).toBeDisabled();
    finish(successfulResponse());
    await within(screen.getByRole("log")).findByText("Resposta do atendente");
  });

  it("permite reenviar sem duplicar o balão e devolve texto após 422", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByLabelText("Como podemos chamar você?"), "Ana");
    await user.click(screen.getByRole("button", { name: /começar a conversar/i }));
    await user.click(screen.getByRole("button", { name: /iniciar uma conversa/i }));
    fetchMock.mockResolvedValueOnce({ ok: false, status: 503 } as Response).mockResolvedValueOnce(successfulResponse());
    await user.type(screen.getByLabelText("Escreva sua mensagem"), "Como estudar?");
    await user.keyboard("{Enter}");
    await user.click(await screen.findByRole("button", { name: "Tentar novamente" }));
    expect(await within(screen.getByRole("log")).findByText("Resposta do atendente")).toBeInTheDocument();
    expect(within(screen.getByRole("log")).getAllByText("Como estudar?")).toHaveLength(1);

    fetchMock.mockResolvedValueOnce({ ok: false, status: 422 } as Response);
    await user.type(screen.getByLabelText("Escreva sua mensagem"), "Nova pergunta");
    await user.keyboard("{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent(/Confira os dados/);
    expect(screen.getByLabelText("Escreva sua mensagem")).toHaveValue("Nova pergunta");
  });

  it("envia conversa_id nulo na primeira mensagem e bloqueia a conversa após 404", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByLabelText("Como podemos chamar você?"), "Ana");
    await user.click(screen.getByRole("button", { name: /começar a conversar/i }));
    await user.click(screen.getByRole("button", { name: /iniciar uma conversa/i }));
    fetchMock.mockResolvedValueOnce({ ok: false, status: 404 } as Response);
    await user.type(screen.getByLabelText("Escreva sua mensagem"), "Olá");
    await user.keyboard("{Enter}");

    const body = JSON.parse(String(fetchMock.mock.calls[0][1]?.body));
    expect(body).toMatchObject({ nome: "Ana", mensagem: "Olá", conversa_id: null });
    expect(await screen.findByRole("alert")).toHaveTextContent(/não está mais disponível/);
    expect(screen.getByLabelText("Escreva sua mensagem")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Tentar novamente" })).toBeNull();
    expect(within(screen.getByRole("alert")).getByRole("button", { name: "Nova conversa" })).toBeInTheDocument();
  });

  it("permite limpar dados locais mediante confirmação", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByLabelText("Como podemos chamar você?"), "Ana");
    await user.click(screen.getByRole("button", { name: /começar a conversar/i }));
    await user.click(screen.getByRole("button", { name: "Abrir opções do perfil" }));
    await user.click(screen.getByRole("button", { name: /limpar dados deste navegador/i }));
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Limpar dados" }));
    expect(window.localStorage.getItem("atendimento.v1.perfil")).toBeNull();
    expect(screen.getByLabelText("Como podemos chamar você?")).toBeInTheDocument();
  });
});
