import { useState, useRef, useEffect, FormEvent } from 'react';
import { sendChatMessage } from '../../services/api';
import type { ChatMessage } from '../../types';
import './ChatWidget.css';

export function ChatWidget() {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | undefined>();
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || isLoading) return;

    const userMsg: ChatMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      content: text,
      timestamp: Date.now(),
    };

    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setIsLoading(true);

    const assistantMsgId = crypto.randomUUID();

    // Add empty assistant message that will be updated as chunks stream in
    setMessages(prev => [...prev, {
      id: assistantMsgId,
      role: 'assistant',
      content: '',
      timestamp: Date.now(),
    }]);

    try {
      const res = await sendChatMessage(text, sessionId, (streamedText) => {
        setMessages(prev => prev.map(m =>
          m.id === assistantMsgId ? { ...m, content: streamedText } : m
        ));
      });
      setSessionId(res.sessionId);
      // Final update with complete reply
      setMessages(prev => prev.map(m =>
        m.id === assistantMsgId ? { ...m, content: res.reply } : m
      ));
    } catch (err) {
      setMessages(prev => prev.map(m =>
        m.id === assistantMsgId
          ? { ...m, content: err instanceof Error ? err.message : 'Something went wrong.' }
          : m
      ));
    } finally {
      setIsLoading(false);
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }

  return (
    <>
      {isOpen && (
        <div className="chat-panel" role="dialog" aria-label="Chat assistant">
          <div className="chat-panel-header">
            <span>Hospitality Insights Assistant</span>
            <button onClick={() => setIsOpen(false)} aria-label="Close chat">✕</button>
          </div>

          <div className="chat-panel-messages" role="log" aria-live="polite">
            {messages.length === 0 && (
              <div className="chat-welcome-msg">
                Ask about sentiment trends, insights, or platform data
              </div>
            )}
            {messages.map(msg => (
              <div key={msg.id} className={`chat-msg ${msg.role}`}>
                {msg.content}
              </div>
            ))}
            {isLoading && <div className="chat-typing-indicator">Thinking…</div>}
            <div ref={messagesEndRef} />
          </div>

          <form className="chat-panel-input" onSubmit={handleSubmit}>
            <label htmlFor="chat-widget-input" className="sr-only">Message</label>
            <input
              ref={inputRef}
              id="chat-widget-input"
              type="text"
              value={input}
              onChange={e => setInput(e.target.value)}
              placeholder="Ask a question…"
              disabled={isLoading}
              autoComplete="off"
            />
            <button type="submit" disabled={isLoading || !input.trim()}>Send</button>
          </form>
        </div>
      )}

      <button
        className="chat-bubble"
        onClick={() => setIsOpen(o => !o)}
        aria-label={isOpen ? 'Close chat' : 'Open chat'}
      >
        <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
          {isOpen ? (
            <path d="M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z" />
          ) : (
            <path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H6l-2 2V4h16v12z" />
          )}
        </svg>
      </button>
    </>
  );
}
