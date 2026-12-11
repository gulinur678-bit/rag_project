import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { ApiError, api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { BookIcon, MenuIcon, PlusIcon, SendIcon, SparkIcon, TrashIcon } from "../components/icons";
import Modal from "../components/Modal";
import { formatShortDate, initials, percent } from "../lib/format";
import type {
  ChatResponse,
  Conversation,
  ConversationDetail,
  Message,
  Source,
} from "../types";

const SUGGESTIONS = [
  "Yillik ta'til necha ish kuni?",
  "Masofadan ishlash qoidalari qanday?",
  "Komandirovka xarajatlari qanday qoplanadi?",
  "Parol siyosati haqida aytib bering",
];

function SourceList({ sources }: { sources: Source[] }) {
  return (
    <div className="sources">
      <div className="sources-title">
        <BookIcon size={15} />
        Manbalar
        <span className="sources-count">{sources.length}</span>
      </div>
      <div className="source-list">
        {sources.map((source) => (
          <article className="source-card" key={`${source.document_id}-${source.page}-${source.ref}`}>
            <span className="cite-ref">[{source.ref}]</span>
            <div className="source-body">
              <div className="source-head">
                <strong>{source.document_title}</strong>
                <span className="source-score">{percent(source.score)} moslik</span>
              </div>
              <span className="source-meta">
                {source.filename} · {source.page}-sahifa
              </span>
              <p>{source.snippet}</p>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}

export default function ChatPage() {
  const { user } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [loadingConversations, setLoadingConversations] = useState(true);
  const [loadingThread, setLoadingThread] = useState(false);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Conversation | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [threadsOpen, setThreadsOpen] = useState(false);

  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const loadConversations = useCallback(async () => {
    const list = await api.get<Conversation[]>("/conversations");
    setConversations(list);
    return list;
  }, []);

  const openConversation = useCallback(async (id: string) => {
    setActiveId(id);
    setLoadingThread(true);
    setError(null);
    setThreadsOpen(false);
    try {
      const detail = await api.get<ConversationDetail>(`/conversations/${id}`);
      setMessages(detail.messages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Suhbatni yuklab bo'lmadi.");
      setMessages([]);
    } finally {
      setLoadingThread(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const list = await api.get<Conversation[]>("/conversations");
        if (cancelled) return;
        setConversations(list);
        if (list.length > 0) await openConversation(list[0].id);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Suhbatlarni yuklab bo'lmadi.");
        }
      } finally {
        if (!cancelled) setLoadingConversations(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [openConversation]);

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, sending]);

  useEffect(() => {
    const element = textareaRef.current;
    if (!element) return;
    element.style.height = "auto";
    element.style.height = `${Math.min(element.scrollHeight, 150)}px`;
  }, [question]);

  function startNewChat() {
    setActiveId(null);
    setMessages([]);
    setQuestion("");
    setError(null);
    setThreadsOpen(false);
    textareaRef.current?.focus();
  }

  async function ask(raw?: string) {
    const text = (raw ?? question).trim();
    if (!text || sending) return;

    const optimistic: Message = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: text,
      sources: null,
      created_at: new Date().toISOString(),
    };
    setMessages((previous) => [...previous, optimistic]);
    setQuestion("");
    setSending(true);
    setError(null);

    let response: ChatResponse;
    try {
      response = await api.post<ChatResponse>("/chat", {
        question: text,
        conversation_id: activeId,
      });
    } catch (err) {
      setMessages((previous) => previous.filter((message) => message.id !== optimistic.id));
      setQuestion(text);
      setError(
        err instanceof ApiError
          ? err.message
          : "Javob olishda xatolik yuz berdi. Qaytadan urinib ko'ring.",
      );
      setSending(false);
      return;
    }

    setActiveId(response.conversation_id);
    try {
      const detail = await api.get<ConversationDetail>(
        `/conversations/${response.conversation_id}`,
      );
      setMessages(detail.messages);
    } catch {
      setMessages((previous) => [
        ...previous.filter((message) => message.id !== optimistic.id),
        optimistic,
        response.message,
      ]);
    }
    setSending(false);
    loadConversations().catch(() => undefined);
    textareaRef.current?.focus();
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void ask();
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.delete(`/conversations/${deleteTarget.id}`);
      if (activeId === deleteTarget.id) {
        setActiveId(null);
        setMessages([]);
      }
      await loadConversations();
      setDeleteTarget(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Suhbatni o'chirib bo'lmadi.");
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  }

  const activeConversation = conversations.find((item) => item.id === activeId);

  return (
    <div className="chat-page">
      <aside className={`thread-sidebar${threadsOpen ? " thread-sidebar--open" : ""}`}>
        <div className="thread-sidebar-head">
          <div>
            <strong>Suhbatlar</strong>
            <span>{conversations.length} ta</span>
          </div>
          <button type="button" className="icon-btn icon-btn--soft" onClick={startNewChat} title="Yangi suhbat">
            <PlusIcon />
          </button>
        </div>

        <div className="thread-list">
          {loadingConversations ? (
            <div className="thread-loading">
              <span className="spinner spinner--dark" />
            </div>
          ) : conversations.length === 0 ? (
            <p className="thread-empty">Hali suhbat yo'q. Birinchi savolingizni bering.</p>
          ) : (
            conversations.map((conversation) => (
              <div
                key={conversation.id}
                className={`thread-item${conversation.id === activeId ? " thread-item--active" : ""}`}
              >
                <button
                  type="button"
                  className="thread-btn"
                  onClick={() => openConversation(conversation.id)}
                >
                  <span className="thread-title">{conversation.title}</span>
                  <span className="thread-date">{formatShortDate(conversation.updated_at)}</span>
                </button>
                <button
                  type="button"
                  className="thread-delete"
                  title="Suhbatni o'chirish"
                  onClick={() => setDeleteTarget(conversation)}
                >
                  <TrashIcon size={15} />
                </button>
              </div>
            ))
          )}
        </div>

        <button type="button" className="btn btn--soft btn--block" onClick={startNewChat}>
          <PlusIcon size={17} />
          Yangi suhbat
        </button>
      </aside>

      {threadsOpen && <div className="sidebar-overlay" onClick={() => setThreadsOpen(false)} />}

      <section className="chat-main">
        <header className="chat-header">
          <button
            type="button"
            className="icon-btn chat-menu-btn"
            onClick={() => setThreadsOpen(true)}
            aria-label="Suhbatlar ro'yxati"
          >
            <MenuIcon />
          </button>
          <div className="chat-header-copy">
            <h1>{activeConversation?.title ?? "Yangi suhbat"}</h1>
            <p>
              <span className="live-dot" /> Hujjatlar asosida javob beradi
            </p>
          </div>
          <button type="button" className="btn btn--ghost btn--sm chat-new-btn" onClick={startNewChat}>
            <PlusIcon size={16} />
            Yangi
          </button>
        </header>

        {error && (
          <div className="chat-error">
            <div className="alert alert--error">{error}</div>
            <button type="button" className="icon-btn" onClick={() => setError(null)} aria-label="Xatoni yopish">
              ×
            </button>
          </div>
        )}

        <div className="chat-scroll" ref={scrollRef}>
          {loadingThread ? (
            <div className="chat-loading">
              <span className="spinner spinner--dark" />
              Suhbat yuklanmoqda...
            </div>
          ) : messages.length === 0 ? (
            <div className="chat-empty">
              <div className="chat-orb">
                <SparkIcon size={30} />
              </div>
              <h2>Bugun qanday yordam bera olaman?</h2>
              <p>
                Kompaniya hujjatlari bo'yicha savol bering. Har bir javob manba hujjati va
                sahifa raqami bilan birga keladi.
              </p>
              <div className="suggestions">
                {SUGGESTIONS.map((suggestion) => (
                  <button
                    type="button"
                    className="suggestion"
                    key={suggestion}
                    onClick={() => {
                      setQuestion(suggestion);
                      void ask(suggestion);
                    }}
                  >
                    {suggestion}
                    <span>→</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="thread-messages">
              {messages.map((message) =>
                message.role === "user" ? (
                  <div className="msg msg--user" key={message.id}>
                    <div className="bubble bubble--user">{message.content}</div>
                    <div className="avatar avatar--sm">{initials(user?.full_name ?? "S")}</div>
                  </div>
                ) : (
                  <div className="msg msg--assistant" key={message.id}>
                    <div className="assistant-avatar">
                      <SparkIcon size={17} />
                    </div>
                    <div className="assistant-body">
                      <div className="bubble bubble--assistant">
                        <ReactMarkdown
                          remarkPlugins={[remarkGfm]}
                          components={{
                            a: (props) => (
                              <a {...props} target="_blank" rel="noreferrer noopener" />
                            ),
                          }}
                        >
                          {message.content}
                        </ReactMarkdown>
                      </div>
                      {message.sources && message.sources.length > 0 && (
                        <SourceList sources={message.sources} />
                      )}
                    </div>
                  </div>
                ),
              )}

              {sending && (
                <div className="msg msg--assistant">
                  <div className="assistant-avatar">
                    <SparkIcon size={17} />
                  </div>
                  <div className="bubble bubble--assistant typing">
                    <span />
                    <span />
                    <span />
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="composer-area">
          <form className="composer" onSubmit={handleSubmit}>
            <textarea
              ref={textareaRef}
              rows={1}
              placeholder="Savolingizni yozing..."
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  void ask();
                }
              }}
              aria-label="Savol"
            />
            <button
              type="submit"
              className="send-btn"
              disabled={!question.trim() || sending}
              aria-label="Yuborish"
            >
              {sending ? <span className="spinner" /> : <SendIcon size={19} />}
            </button>
          </form>
          <p className="composer-hint">
            Enter — yuborish · Shift+Enter — yangi qator · Javoblar faqat yuklangan
            hujjatlarga asoslanadi
          </p>
        </div>
      </section>

      <Modal
        open={Boolean(deleteTarget)}
        title="Suhbatni o'chirish"
        onClose={() => setDeleteTarget(null)}
        footer={
          <>
            <button type="button" className="btn btn--ghost" onClick={() => setDeleteTarget(null)}>
              Bekor qilish
            </button>
            <button type="button" className="btn btn--danger" onClick={confirmDelete} disabled={deleting}>
              {deleting ? <span className="spinner" /> : <TrashIcon size={16} />}
              O'chirish
            </button>
          </>
        }
      >
        <p>
          <strong>«{deleteTarget?.title}»</strong> suhbati butun tarixi bilan o'chiriladi. Bu amalni
          qaytarib bo'lmaydi.
        </p>
      </Modal>
    </div>
  );
}
