import { useState } from 'react';

// ⚠️ 배포 후 API Gateway .../ask 로 교체
const API_ENDPOINT = 'https://kfizxw20k9.execute-api.us-east-1.amazonaws.com/ask';

const SESSION_KEY = 'chat_session_id';

/**
 * UUID v4 생성.
 * crypto.randomUUID() 는 보안 컨텍스트(HTTPS/localhost)에서만 동작하므로,
 * HTTP 로 서빙되는 S3 정적 웹사이트에서는 getRandomValues 기반 폴백을 사용한다.
 */
function makeUuid() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  if (typeof crypto !== 'undefined' && typeof crypto.getRandomValues === 'function') {
    const b = crypto.getRandomValues(new Uint8Array(16));
    b[6] = (b[6] & 0x0f) | 0x40; // version 4
    b[8] = (b[8] & 0x3f) | 0x80; // variant
    const h = [...b].map((x) => x.toString(16).padStart(2, '0'));
    return `${h[0]}${h[1]}${h[2]}${h[3]}-${h[4]}${h[5]}-${h[6]}${h[7]}-${h[8]}${h[9]}-${h[10]}${h[11]}${h[12]}${h[13]}${h[14]}${h[15]}`;
  }
  return `sid-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

/** localStorage 에서 세션 ID 조회, 없으면 새로 생성 */
function getOrCreateSessionId() {
  let sid = localStorage.getItem(SESSION_KEY);
  if (!sid) {
    sid = makeUuid();
    localStorage.setItem(SESSION_KEY, sid);
  }
  return sid;
}

/**
 * 챗봇 대화 상태를 관리하는 공유 훅.
 * - messages: { role: 'user' | 'assistant' | 'error', text } 목록
 * - loading: API 호출 중 여부
 * - ask(question): 질문을 API로 전송하고 응답을 messages에 추가
 * ChatPanel과 RecommendationForm이 같은 훅 인스턴스를 공유해 하나의 대화창에 표시된다.
 */
export default function useChat() {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  // 컴포넌트가 처음 마운트될 때(챗봇창이 처음 열릴 때) 세션 ID 생성/재사용
  const [sessionId] = useState(getOrCreateSessionId);

  const ask = async (question) => {
    const q = (question || '').trim();
    if (!q || loading) return;

    setMessages((prev) => [...prev, { role: 'user', text: q }]);
    setLoading(true);

    try {
      const res = await fetch(API_ENDPOINT, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ question: q, sessionId }),
      });

      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const data = await res.json();
      if (data.answer) {
        setMessages((prev) => [...prev, { role: 'assistant', text: data.answer }]);
      } else {
        setMessages((prev) => [
          ...prev,
          { role: 'error', text: data.error || '응답을 받지 못했습니다.' },
        ]);
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'error', text: `오류가 발생했습니다: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return { messages, loading, sessionId, ask };
}
