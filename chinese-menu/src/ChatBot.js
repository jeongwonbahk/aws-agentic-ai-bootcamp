/**
 * ChatBot 컴포넌트
 * 우측 하단 플로팅 챗봇 위젯
 * - session_id를 localStorage에 저장해 대화 이력 유지
 * - API Gateway → Lambda → Bedrock Nova Lite 호출
 * - DynamoDB에 세션별 대화 기록 저장
 */

import React, { useState, useEffect, useRef } from 'react';

// API 엔드포인트 (배포 시 환경변수로 주입, 로컬 테스트 시 직접 입력)
const API_ENDPOINT = process.env.REACT_APP_API_ENDPOINT || '';

/** localStorage에서 session_id 조회 또는 신규 생성 */
function getOrCreateSessionId() {
  const key = 'chinese_menu_session_id';
  let sid = localStorage.getItem(key);
  if (!sid) {
    // uuid v4 간단 구현 (crypto API 사용)
    sid = ([1e7] + -1e3 + -4e3 + -8e3 + -1e11).replace(/[018]/g, (c) =>
      (c ^ (crypto.getRandomValues(new Uint8Array(1))[0] & (15 >> (c / 4)))).toString(16)
    );
    localStorage.setItem(key, sid);
  }
  return sid;
}

export default function ChatBot() {
  const [isOpen, setIsOpen] = useState(false);           // 챗봇 창 열림 여부
  const [messages, setMessages] = useState([]);           // 화면 표시용 메시지 목록
  const [inputText, setInputText] = useState('');         // 입력창 텍스트
  const [isLoading, setIsLoading] = useState(false);      // API 호출 중 여부
  const [sessionId] = useState(getOrCreateSessionId);     // 세션 ID (불변)
  const messagesEndRef = useRef(null);                    // 스크롤 앵커
  const inputRef = useRef(null);                          // 입력창 ref

  // 챗봇 열릴 때 환영 메시지 추가
  useEffect(() => {
    if (isOpen && messages.length === 0) {
      setMessages([{
        role: 'assistant',
        content: '안녕하세요! 🍷 메종 도레 비스트로 AI 소믈리에입니다.\n메뉴 추천, 와인 페어링, 가격 문의, 무엇이든 물어보세요!',
        timestamp: new Date().toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' }),
      }]);
    }
  }, [isOpen, messages.length]);

  // 새 메시지 도착 시 자동 스크롤
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // 챗봇 열릴 때 입력창 포커스
  useEffect(() => {
    if (isOpen) {
      setTimeout(() => inputRef.current?.focus(), 100);
    }
  }, [isOpen]);

  /** 메시지 전송 */
  const sendMessage = async () => {
    const text = inputText.trim();
    if (!text || isLoading) return;

    // API 엔드포인트 미설정 안내
    if (!API_ENDPOINT) {
      setMessages((prev) => [...prev, {
        role: 'assistant',
        content: '⚠️ API 엔드포인트가 설정되지 않았습니다.\ndeploy.sh를 실행해 배포 후 사용하세요.',
        timestamp: new Date().toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' }),
      }]);
      return;
    }

    const userMsg = {
      role: 'user',
      content: text,
      timestamp: new Date().toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInputText('');
    setIsLoading(true);

    try {
      const res = await fetch(API_ENDPOINT, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, message: text }),
      });

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const data = await res.json();
      const botMsg = {
        role: 'assistant',
        content: data.reply || '응답을 받지 못했습니다.',
        timestamp: new Date().toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' }),
      };
      setMessages((prev) => [...prev, botMsg]);

    } catch (err) {
      console.error('API 호출 오류:', err);
      setMessages((prev) => [...prev, {
        role: 'assistant',
        content: `❌ 오류가 발생했습니다: ${err.message}\n잠시 후 다시 시도해주세요.`,
        timestamp: new Date().toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' }),
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  /** 엔터 키 전송 (Shift+Enter는 줄바꿈) */
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  /** 대화 초기화 (새 세션 시작) */
  const resetSession = () => {
    localStorage.removeItem('chinese_menu_session_id');
    window.location.reload();
  };

  return (
    <>
      {/* ── 플로팅 버튼 ─────────────────────────────── */}
      <button
        onClick={() => setIsOpen((v) => !v)}
        style={styles.floatBtn}
        title="AI 소믈리에에게 질문하기"
        aria-label="챗봇 열기"
      >
        {isOpen ? '✕' : '🤖'}
      </button>

      {/* ── 챗봇 창 ─────────────────────────────────── */}
      {isOpen && (
        <div style={styles.chatWindow} role="dialog" aria-label="AI 챗봇">
          {/* 헤더 */}
          <div style={styles.header}>
            <span>🍷 메종 도레 AI 소믈리에</span>
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                onClick={resetSession}
                style={styles.headerBtn}
                title="새 대화 시작"
                aria-label="새 대화 시작"
              >
                🔄
              </button>
              <button
                onClick={() => setIsOpen(false)}
                style={styles.headerBtn}
                aria-label="닫기"
              >
                ✕
              </button>
            </div>
          </div>

          {/* 메시지 목록 */}
          <div style={styles.messageList} role="log" aria-live="polite">
            {messages.map((msg, idx) => (
              <div
                key={idx}
                style={{
                  ...styles.messageBubble,
                  ...(msg.role === 'user' ? styles.userBubble : styles.botBubble),
                }}
              >
                <div style={styles.bubbleContent}>
                  {/* 줄바꿈 처리 */}
                  {msg.content.split('\n').map((line, i) => (
                    <span key={i}>
                      {line}
                      {i < msg.content.split('\n').length - 1 && <br />}
                    </span>
                  ))}
                </div>
                <div style={styles.timestamp}>{msg.timestamp}</div>
              </div>
            ))}

            {/* 로딩 인디케이터 */}
            {isLoading && (
              <div style={{ ...styles.messageBubble, ...styles.botBubble }}>
                <div style={styles.loadingDots}>
                  <span>●</span><span>●</span><span>●</span>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* 빠른 질문 버튼 */}
          <div style={styles.quickButtons}>
            {['와인 추천해줘', '인기 메뉴 추천', '오늘 특선', '아까 뭐 물어봤지?'].map((q) => (
              <button
                key={q}
                style={styles.quickBtn}
                onClick={() => { setInputText(q); inputRef.current?.focus(); }}
              >
                {q}
              </button>
            ))}
          </div>

          {/* 입력창 */}
          <div style={styles.inputArea}>
            <textarea
              ref={inputRef}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="메뉴에 대해 질문해보세요..."
              style={styles.textarea}
              rows={2}
              disabled={isLoading}
              aria-label="메시지 입력"
            />
            <button
              onClick={sendMessage}
              disabled={isLoading || !inputText.trim()}
              style={{
                ...styles.sendBtn,
                opacity: isLoading || !inputText.trim() ? 0.5 : 1,
              }}
              aria-label="전송"
            >
              ➤
            </button>
          </div>
        </div>
      )}

      {/* 로딩 애니메이션 CSS */}
      <style>{`
        @keyframes bounce {
          0%, 80%, 100% { transform: scale(0); opacity: 0.3; }
          40% { transform: scale(1); opacity: 1; }
        }
        .loading-dot span {
          animation: bounce 1.4s infinite ease-in-out;
        }
        .loading-dot span:nth-child(1) { animation-delay: -0.32s; }
        .loading-dot span:nth-child(2) { animation-delay: -0.16s; }
      `}</style>
    </>
  );
}

// ── 인라인 스타일 ─────────────────────────────────────────────
const styles = {
  floatBtn: {
    position: 'fixed',
    bottom: 24,
    right: 24,
    width: 56,
    height: 56,
    borderRadius: '50%',
    backgroundColor: '#c41e3a',
    color: 'white',
    border: 'none',
    fontSize: 24,
    cursor: 'pointer',
    boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
    zIndex: 1000,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    transition: 'transform 0.2s',
  },
  chatWindow: {
    position: 'fixed',
    bottom: 90,
    right: 24,
    width: 360,
    height: 520,
    backgroundColor: '#fff',
    borderRadius: 16,
    boxShadow: '0 8px 32px rgba(0,0,0,0.2)',
    display: 'flex',
    flexDirection: 'column',
    zIndex: 999,
    overflow: 'hidden',
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
  },
  header: {
    backgroundColor: '#c41e3a',
    color: 'white',
    padding: '12px 16px',
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    fontWeight: 'bold',
    fontSize: 15,
  },
  headerBtn: {
    background: 'none',
    border: 'none',
    color: 'white',
    cursor: 'pointer',
    fontSize: 16,
    padding: '2px 6px',
    borderRadius: 4,
  },
  messageList: {
    flex: 1,
    overflowY: 'auto',
    padding: '12px 12px',
    display: 'flex',
    flexDirection: 'column',
    gap: 8,
    backgroundColor: '#f5f5f5',
  },
  messageBubble: {
    maxWidth: '80%',
    padding: '8px 12px',
    borderRadius: 12,
    fontSize: 14,
    lineHeight: 1.5,
    wordBreak: 'break-word',
  },
  userBubble: {
    alignSelf: 'flex-end',
    backgroundColor: '#c41e3a',
    color: 'white',
    borderBottomRightRadius: 4,
  },
  botBubble: {
    alignSelf: 'flex-start',
    backgroundColor: 'white',
    color: '#333',
    borderBottomLeftRadius: 4,
    boxShadow: '0 1px 4px rgba(0,0,0,0.1)',
  },
  bubbleContent: {
    lineHeight: 1.6,
  },
  timestamp: {
    fontSize: 10,
    opacity: 0.6,
    marginTop: 4,
    textAlign: 'right',
  },
  loadingDots: {
    display: 'flex',
    gap: 4,
    padding: '4px 0',
    fontSize: 12,
    color: '#999',
    className: 'loading-dot',
  },
  quickButtons: {
    display: 'flex',
    gap: 6,
    padding: '8px 12px',
    backgroundColor: '#fff',
    borderTop: '1px solid #eee',
    overflowX: 'auto',
  },
  quickBtn: {
    whiteSpace: 'nowrap',
    padding: '4px 10px',
    borderRadius: 20,
    border: '1px solid #c41e3a',
    backgroundColor: 'white',
    color: '#c41e3a',
    fontSize: 12,
    cursor: 'pointer',
  },
  inputArea: {
    display: 'flex',
    padding: '8px 12px',
    gap: 8,
    backgroundColor: 'white',
    borderTop: '1px solid #eee',
    alignItems: 'flex-end',
  },
  textarea: {
    flex: 1,
    resize: 'none',
    border: '1px solid #ddd',
    borderRadius: 8,
    padding: '8px 10px',
    fontSize: 14,
    outline: 'none',
    fontFamily: 'inherit',
    lineHeight: 1.4,
  },
  sendBtn: {
    backgroundColor: '#c41e3a',
    color: 'white',
    border: 'none',
    borderRadius: 8,
    width: 40,
    height: 40,
    cursor: 'pointer',
    fontSize: 18,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    flexShrink: 0,
  },
};
