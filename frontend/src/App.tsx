import { useCallback, useEffect, useRef, useState } from "react";
import {
  type AtendimentoInput,
  type AtendimentoResult,
  enviarAtendimento,
} from "./api/atendimento";
import {
  type Conversation,
  type Message,
  type Profile,
  createProfile,
  createConversation,
  loadConversations,
  loadProfile,
  saveConversations,
  saveProfile,
} from "./storage/local";
import "./App.css";

const AGENT_NAME = import.meta.env.VITE_NOME_ATENDENTE || "Atendente educacional";

function makeId(): string {
  return crypto.randomUUID();
}

function formatTime(date: string): string {
  return new Intl.DateTimeFormat("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(date));
}

function formatDate(date: string): string {
  const value = new Date(date);
  const today = new Date();
  const yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);
  if (value.toDateString() === today.toDateString()) return "Hoje";
  if (value.toDateString() === yesterday.toDateString()) return "Ontem";
  return new Intl.DateTimeFormat("pt-BR", {
    day: "numeric",
    month: "long",
    year: value.getFullYear() === today.getFullYear() ? undefined : "numeric",
  }).format(value);
}

function latestPreview(conversation: Conversation): string {
  return conversation.messages.at(-1)?.text.replace(/\*\*(.+?)\*\*/g, "$1") ?? "Comece uma nova conversa";
}

// Renders only **bold** from the agent's Markdown, as React elements; never as HTML.
function MessageText({ text }: { text: string }) {
  const parts = text.split(/\*\*(.+?)\*\*/g);
  return <p>{parts.map((part, index) => (index % 2 === 1 ? <strong key={index}>{part}</strong> : part))}</p>;
}

function Icon({
  name,
  size = 20,
}: {
  name: "spark" | "plus" | "arrow" | "back" | "menu" | "close" | "send" | "check" | "alert" | "sun";
  size?: number;
}) {
  const common = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.8,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true as const,
  };
  const paths = {
    spark: <><path d="m12 3 1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2L12 3Z" /><path d="m19 14 1.1 2.9L23 18l-2.9 1.1L19 22l-1.1-2.9L15 18l2.9-1.1L19 14Z" /></>,
    plus: <><path d="M12 5v14" /><path d="M5 12h14" /></>,
    arrow: <><path d="M5 12h14" /><path d="m13 6 6 6-6 6" /></>,
    back: <><path d="m15 18-6-6 6-6" /><path d="M9 12h10" /></>,
    menu: <><path d="M4 6h16" /><path d="M4 12h16" /><path d="M4 18h16" /></>,
    close: <><path d="m18 6-12 12" /><path d="m6 6 12 12" /></>,
    send: <><path d="m22 2-7 20-4-9-9-4Z" /><path d="M22 2 11 13" /></>,
    check: <><path d="m5 12 4 4L19 6" /></>,
    alert: <><path d="M10.3 3.9 1.9 18.4A2 2 0 0 0 3.6 21h16.8a2 2 0 0 0 1.7-2.6L13.7 3.9a2 2 0 0 0-3.4 0Z" /><path d="M12 9v4" /><path d="M12 17h.01" /></>,
    sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2" /><path d="M12 20v2" /><path d="m4.93 4.93 1.42 1.42" /><path d="m17.65 17.65 1.42 1.42" /><path d="M2 12h2" /><path d="M20 12h2" /><path d="m6.35 17.65-1.42 1.42" /><path d="m19.07 4.93-1.42 1.42" /></>,
  };
  return <svg {...common}>{paths[name]}</svg>;
}

function Welcome({ onStart }: { onStart: (name: string) => void }) {
  const [name, setName] = useState("");
  const [error, setError] = useState("");

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanName = name.trim();
    if (!cleanName || cleanName.length > 100) {
      setError("Digite um nome com até 100 caracteres.");
      return;
    }
    onStart(cleanName);
  }

  return (
    <main className="welcome-screen">
      <div className="welcome-card">
        <div className="welcome-mark"><Icon name="spark" size={25} /></div>
        <p className="eyebrow">UM LUGAR PARA DESCOBRIR</p>
        <h1>Aprender começa<br />com uma boa conversa.</h1>
        <p className="welcome-copy">Tire suas dúvidas, explore ideias e siga aprendendo no seu ritmo.</p>
        <form onSubmit={submit} className="welcome-form">
          <label htmlFor="visitor-name">Como podemos chamar você?</label>
          <input
            id="visitor-name"
            autoComplete="given-name"
            maxLength={100}
            placeholder="Seu nome"
            value={name}
            onChange={(event) => {
              setName(event.target.value);
              setError("");
            }}
          />
          {error && <p className="field-error" role="alert">{error}</p>}
          <button className="primary-button" type="submit">Começar a conversar <Icon name="arrow" size={17} /></button>
        </form>
        <p className="privacy-note"><Icon name="sun" size={15} /> Suas conversas ficam salvas somente neste dispositivo.</p>
      </div>
      <div className="welcome-decoration" aria-hidden="true"><span>Curiosidade</span><span>↗</span><span>ideias que florescem</span></div>
    </main>
  );
}

function App() {
  const [profile, setProfile] = useState<Profile | null>(() => loadProfile());
  const [conversations, setConversations] = useState<Conversation[]>(() => loadConversations());
  const conversationsRef = useRef(conversations);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [mobileChatOpen, setMobileChatOpen] = useState(false);
  const [pendingIds, setPendingIds] = useState<string[]>([]);
  const [draft, setDraft] = useState("");
  const [notice, setNotice] = useState("");
  const [demoMode, setDemoMode] = useState(false);
  const [showMenu, setShowMenu] = useState(false);
  const [dialog, setDialog] = useState<"name" | "clear" | null>(null);
  const [newName, setNewName] = useState("");
  const [scrollToEndVisible, setScrollToEndVisible] = useState(false);
  const messageListRef = useRef<HTMLDivElement>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const stickToEnd = useRef(true);

  const selected = conversations.find((item) => item.idLocal === selectedId) ?? null;
  const messageCount = selected?.messages.length ?? 0;
  const isPending = selected ? pendingIds.includes(selected.idLocal) : false;
  const sortedConversations = [...conversations].sort(
    (first, second) => second.updatedAt.localeCompare(first.updatedAt),
  );

  const commitConversations = useCallback(
    (update: (current: Conversation[]) => Conversation[]) => {
      const next = update(conversationsRef.current);
      conversationsRef.current = next;
      setConversations(next);
      saveConversations(next);
    },
    [],
  );

  useEffect(() => {
    if (!selectedId || !stickToEnd.current) return;
    const list = messageListRef.current;
    if (list) list.scrollTop = list.scrollHeight;
  }, [messageCount, isPending, selectedId]);

  useEffect(() => {
    const textarea = composerRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    if (draft) textarea.style.height = `${Math.min(textarea.scrollHeight, 120)}px`;
  }, [draft]);

  useEffect(() => {
    if (!dialog && !showMenu) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setDialog(null);
      setShowMenu(false);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [dialog, showMenu]);

  function startProfile(name: string) {
    const next = createProfile(name);
    saveProfile(next);
    setProfile(next);
  }

  function startConversation() {
    const conversation = createConversation();
    commitConversations((current) => [conversation, ...current]);
    setSelectedId(conversation.idLocal);
    setDraft("");
    setNotice("");
    setMobileChatOpen(true);
    setShowMenu(false);
  }

  function setMessageStatus(conversationId: string, messageId: string, status: Message["status"]) {
    commitConversations((current) =>
      current.map((conversation) =>
        conversation.idLocal === conversationId
          ? {
              ...conversation,
              messages: conversation.messages.map((message) =>
                message.idLocal === messageId ? { ...message, status } : message,
              ),
            }
          : conversation,
      ),
    );
  }

  async function sendMessage(text: string, conversation: Conversation, existingMessage?: Message) {
    const cleanText = text.trim();
    if (!profile || !cleanText || cleanText.length > 2000 || pendingIds.includes(conversation.idLocal)) return;
    if (conversation.unavailable) {
      setNotice("Esta conversa não está mais disponível. Inicie uma nova para continuar.");
      return;
    }

    const now = new Date().toISOString();
    const userMessage: Message = existingMessage ?? {
      idLocal: makeId(),
      author: "usuario",
      text: cleanText,
      createdAt: now,
      status: "enviando",
    };
    const conversationBeforeSend = conversationsRef.current.find(
      (item) => item.idLocal === conversation.idLocal,
    ) ?? conversation;
    const messages = existingMessage
      ? conversationBeforeSend.messages.map((message) =>
          message.idLocal === existingMessage.idLocal ? { ...message, status: "enviando" as const } : message,
        )
      : [...conversationBeforeSend.messages, userMessage];

    commitConversations((current) =>
      current.map((item) =>
        item.idLocal === conversation.idLocal
          ? {
              ...item,
              title: item.title || cleanText.slice(0, 52),
              updatedAt: now,
              messages,
            }
          : item,
      ),
    );
    setPendingIds((current) => [...current, conversation.idLocal]);
    setNotice("");
    setDraft("");

    const body: AtendimentoInput = {
      usuario_id: profile.usuarioId,
      nome: profile.nome,
      mensagem: cleanText,
      conversa_id: conversationBeforeSend.conversaId,
    };
    let result: AtendimentoResult;
    try {
      result = await enviarAtendimento(body);
    } finally {
      setPendingIds((current) => current.filter((id) => id !== conversation.idLocal));
    }

    if (result.kind === "success") {
      const responseMessage: Message = {
        idLocal: makeId(),
        author: "atendente",
        text: result.resposta,
        createdAt: new Date().toISOString(),
        status: "enviado",
      };
      commitConversations((current) =>
        current.map((item) => {
          if (item.idLocal !== conversation.idLocal) return item;
          const sentMessages: Message[] = item.messages.map((message) =>
            message.idLocal === userMessage.idLocal ? { ...message, status: "enviado" } : message,
          );
          return {
            ...item,
            conversaId: result.conversa_id,
            updatedAt: responseMessage.createdAt,
            messages: [...sentMessages, responseMessage],
          };
        }),
      );
      setDemoMode(result.modo === "simulado");
      setNotice("");
      return;
    }

    if (result.kind === "validation") {
      commitConversations((current) =>
        current.map((item) =>
          item.idLocal === conversation.idLocal
            ? { ...item, messages: item.messages.filter((message) => message.idLocal !== userMessage.idLocal) }
            : item,
        ),
      );
      setDraft(cleanText);
      setNotice(result.message);
      return;
    }

    setMessageStatus(conversation.idLocal, userMessage.idLocal, "erro");
    if (result.kind === "not-found") {
      commitConversations((current) =>
        current.map((item) => item.idLocal === conversation.idLocal ? { ...item, unavailable: true } : item),
      );
      setNotice("Esta conversa não está mais disponível. Inicie uma nova conversa.");
    } else {
      setNotice(result.message);
    }
  }

  function submitDraft(event?: React.FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    if (!selected || isPending || selected.unavailable) return;
    void sendMessage(draft, selected);
  }

  function handleComposerKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submitDraft();
    }
  }

  function selectConversation(conversation: Conversation) {
    setSelectedId(conversation.idLocal);
    setDraft("");
    setNotice("");
    setMobileChatOpen(true);
    setDemoMode(false);
  }

  function changeName(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = newName.trim();
    if (!profile || !name || name.length > 100) return;
    const nextProfile = { ...profile, nome: name };
    saveProfile(nextProfile);
    setProfile(nextProfile);
    setDialog(null);
  }

  function clearData() {
    window.localStorage.removeItem("atendimento.v1.perfil");
    window.localStorage.removeItem("atendimento.v1.conversas");
    conversationsRef.current = [];
    setConversations([]);
    setProfile(null);
    setSelectedId(null);
    setDialog(null);
    setShowMenu(false);
  }

  function handleScroll() {
    const list = messageListRef.current;
    if (!list) return;
    const atEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 72;
    stickToEnd.current = atEnd;
    setScrollToEndVisible(!atEnd);
  }

  if (!profile) return <Welcome onStart={startProfile} />;

  return (
    <main className={`app-shell ${mobileChatOpen ? "mobile-chat-open" : ""}`}>
      <aside className="sidebar" aria-label="Suas conversas">
        <div className="sidebar-brand">
          <span className="brand-icon"><Icon name="spark" size={20} /></span>
          <span>entrelinhas<span className="brand-period">.</span></span>
          <span className="brand-caption">ESPAÇO DE APRENDIZAGEM</span>
        </div>
        <button className="new-conversation-button" onClick={startConversation}>
          <Icon name="plus" size={18} /> Nova conversa
        </button>
        <div className="conversation-heading">
          <span>SUAS CONVERSAS</span>
          <span className="conversation-count">{conversations.length}</span>
        </div>
        <nav className="conversation-list" aria-label="Conversas recentes">
          {sortedConversations.length === 0 ? (
            <p className="empty-list">Suas conversas aparecerão aqui.</p>
          ) : sortedConversations.map((conversation) => (
            <button
              className={`conversation-item ${selectedId === conversation.idLocal ? "active" : ""}`}
              key={conversation.idLocal}
              onClick={() => selectConversation(conversation)}
              aria-current={selectedId === conversation.idLocal ? "page" : undefined}
            >
              <span className="conversation-item-icon"><Icon name="sun" size={17} /></span>
              <span className="conversation-item-content">
                <span className="conversation-title">{conversation.title || "Nova conversa"}</span>
                <span className="conversation-preview">{latestPreview(conversation)}</span>
              </span>
              <span className="conversation-time">{formatTime(conversation.updatedAt)}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="profile-avatar" aria-hidden="true">{profile.nome.slice(0, 1).toUpperCase()}</div>
          <div className="profile-detail"><strong>{profile.nome}</strong><span>Suas conversas ficam no dispositivo</span></div>
          <div className="profile-menu-wrap">
            <button className="icon-button profile-menu-button" aria-label="Abrir opções do perfil" aria-expanded={showMenu} onClick={() => setShowMenu(!showMenu)}><Icon name="menu" /></button>
            {showMenu && (
              <div className="profile-menu">
                <button onClick={() => { setNewName(profile.nome); setDialog("name"); setShowMenu(false); }}>Alterar nome</button>
                <button className="danger-menu-item" onClick={() => { setDialog("clear"); setShowMenu(false); }}>Limpar dados deste navegador</button>
              </div>
            )}
          </div>
        </div>
      </aside>

      <section className="chat-panel" aria-label="Atendimento educacional">
        <header className="chat-header">
          <div className="header-identity">
            <button className="icon-button back-button" aria-label="Voltar às conversas" onClick={() => setMobileChatOpen(false)}><Icon name="back" /></button>
            <div className="agent-avatar"><Icon name="spark" size={19} /></div>
            <div className="agent-title"><strong>{AGENT_NAME}</strong><span>{isPending ? "digitando…" : <><i className="online-dot" /> online</>}</span></div>
          </div>
          <span className="header-note">UM PASSO DE CADA VEZ</span>
        </header>

        {!selected ? (
          <div className="empty-chat">
            <div className="empty-art"><span className="art-sun"><Icon name="sun" size={32} /></span><span className="art-leaf">✳</span><span className="art-line" /></div>
            <p className="eyebrow">OLÁ, {profile.nome.toLocaleUpperCase("pt-BR")}</p>
            <h1>O que você gostaria<br />de aprender hoje?</h1>
            <p>Uma pergunta pode ser o começo de algo incrível.</p>
            <button className="primary-button" onClick={startConversation}>Iniciar uma conversa <Icon name="arrow" size={17} /></button>
          </div>
        ) : (
          <>
            <div
              className="message-list"
              ref={messageListRef}
              onScroll={handleScroll}
              role="log"
              aria-label="Mensagens da conversa"
              aria-live="polite"
              aria-relevant="additions text"
            >
              <div className="conversation-intro">
                <div className="intro-flower"><Icon name="spark" size={21} /></div>
                <p>Que bom ter você por aqui, {profile.nome}.</p>
                <span>Este é um espaço para perguntar, descobrir e crescer.</span>
              </div>
              {selected.messages.map((message, index) => {
                const previous = selected.messages[index - 1];
                const showDate = !previous || new Date(previous.createdAt).toDateString() !== new Date(message.createdAt).toDateString();
                return (
                  <div key={message.idLocal}>
                    {showDate && <div className="date-divider"><span>{formatDate(message.createdAt)}</span></div>}
                    <div className={`message-row ${message.author === "usuario" ? "from-user" : "from-agent"}`}>
                      {message.author === "atendente" && <div className="message-avatar"><Icon name="spark" size={14} /></div>}
                      <div className={`message-bubble ${message.author === "usuario" ? "user-bubble" : "agent-bubble"}`}>
                        {message.author === "atendente" ? <MessageText text={message.text} /> : <p>{message.text}</p>}
                        <div className="message-meta">
                          <time dateTime={message.createdAt}>{formatTime(message.createdAt)}</time>
                          {message.author === "usuario" && <span className={`message-status ${message.status}`} aria-label={message.status === "enviado" ? "Enviado" : message.status === "erro" ? "Falha no envio" : "Enviando"}>
                            {message.status === "enviado" ? <Icon name="check" size={13} /> : message.status === "erro" ? <Icon name="alert" size={13} /> : <span className="sending-dot" />}
                          </span>}
                        </div>
                        {message.author === "usuario" && message.status === "erro" && !selected.unavailable && (
                          <button
                            className="retry-button"
                            onClick={() => void sendMessage(message.text, selected, message)}
                            disabled={isPending}
                          >Tentar novamente</button>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
              {isPending && <div className="typing-indicator" aria-label="Atendente digitando"><span /><span /><span /><span>digitando…</span></div>}
              <div className="message-end" />
            </div>
            {scrollToEndVisible && <button className="scroll-end-button" onClick={() => { stickToEnd.current = true; messageListRef.current?.scrollTo({ top: messageListRef.current.scrollHeight, behavior: "smooth" }); setScrollToEndVisible(false); }}>Ir para o fim <Icon name="arrow" size={15} /></button>}
            {demoMode && <div className="demo-banner" role="status">Modo de demonstração — as respostas são simuladas.</div>}
            {notice && <div className="notice-banner" role="alert">{notice}{selected.unavailable && <button onClick={startConversation}>Nova conversa</button>}</div>}
            <form className="composer" onSubmit={submitDraft}>
              <div className="composer-box">
                <label className="visually-hidden" htmlFor="message-draft">Escreva sua mensagem</label>
                <textarea
                  id="message-draft"
                  ref={composerRef}
                  rows={1}
                  maxLength={2000}
                  placeholder={selected.unavailable ? "Inicie uma nova conversa para continuar" : "Escreva sua mensagem…"}
                  value={draft}
                  disabled={selected.unavailable}
                  onChange={(event) => {
                    setDraft(event.target.value);
                    setNotice("");
                  }}
                  onKeyDown={handleComposerKeyDown}
                  aria-describedby="composer-help"
                />
                <div className="composer-tools">
                  <span id="composer-help" className={`character-count ${draft.length > 1800 ? "visible" : ""}`}>{draft.length}/2000</span>
                  <span className="composer-hint">Enter para enviar · Shift + Enter para pular linha</span>
                  <button className="send-button" type="submit" aria-label="Enviar mensagem" disabled={!draft.trim() || isPending || selected.unavailable}>
                    {isPending ? <span className="send-spinner" aria-hidden="true" /> : <Icon name="send" size={17} />}
                  </button>
                </div>
              </div>
              <p className="composer-disclaimer">O atendente pode cometer erros. Confira informações importantes.</p>
            </form>
          </>
        )}
      </section>

      {dialog && (
        <div className="dialog-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setDialog(null); }}>
          <section className="dialog-card" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
            <button className="icon-button dialog-close" aria-label="Fechar" onClick={() => setDialog(null)}><Icon name="close" /></button>
            {dialog === "name" ? (
              <form onSubmit={changeName}>
                <p className="eyebrow">SEU PERFIL</p>
                <h2 id="dialog-title">Como devemos chamar você?</h2>
                <label htmlFor="edit-name">Seu nome</label>
                <input id="edit-name" maxLength={100} value={newName} onChange={(event) => setNewName(event.target.value)} autoFocus />
                <button className="primary-button" type="submit" disabled={!newName.trim()}>Salvar nome</button>
              </form>
            ) : (
              <>
                <p className="eyebrow">ATENÇÃO</p>
                <h2 id="dialog-title">Limpar dados deste navegador?</h2>
                <p className="dialog-copy">Seu nome, identificador e conversas salvos neste dispositivo serão removidos. Isso não apaga o histórico no servidor.</p>
                <div className="dialog-actions"><button className="secondary-button" onClick={() => setDialog(null)}>Cancelar</button><button className="danger-button" onClick={clearData}>Limpar dados</button></div>
              </>
            )}
          </section>
        </div>
      )}
    </main>
  );
}

export default App;
