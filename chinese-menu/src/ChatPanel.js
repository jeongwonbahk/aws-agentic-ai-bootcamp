import React, { useEffect, useRef, useState } from 'react';
import Container from '@cloudscape-design/components/container';
import Header from '@cloudscape-design/components/header';
import SpaceBetween from '@cloudscape-design/components/space-between';
import Input from '@cloudscape-design/components/input';
import Button from '@cloudscape-design/components/button';
import Box from '@cloudscape-design/components/box';
import Spinner from '@cloudscape-design/components/spinner';

const messageAreaStyle = {
  height: 320,
  overflowY: 'auto',
  padding: '8px 4px',
  display: 'flex',
  flexDirection: 'column',
  gap: 8,
  backgroundColor: '#fafafa',
  borderRadius: 8,
};

const bubbleBase = {
  maxWidth: '85%',
  padding: '8px 12px',
  borderRadius: 12,
  fontSize: 14,
  lineHeight: 1.5,
  whiteSpace: 'pre-wrap',
  wordBreak: 'break-word',
};

const bubbleByRole = {
  user: {
    alignSelf: 'flex-end',
    backgroundColor: '#0972d3',
    color: '#fff',
    borderBottomRightRadius: 4,
  },
  assistant: {
    alignSelf: 'flex-start',
    backgroundColor: '#fff',
    color: '#16191f',
    border: '1px solid #e9ebed',
    borderBottomLeftRadius: 4,
  },
  error: {
    alignSelf: 'flex-start',
    backgroundColor: '#fff0f0',
    color: '#d91515',
    border: '1px solid #ffcccc',
    borderBottomLeftRadius: 4,
  },
};

function MessageBubble({ msg }) {
  const roleStyle = bubbleByRole[msg.role] || bubbleByRole.assistant;
  const label = msg.role === 'user' ? '나' : msg.role === 'error' ? '오류' : '봇';
  return (
    <div style={{ ...bubbleBase, ...roleStyle }}>
      <div style={{ fontSize: 11, opacity: 0.7, marginBottom: 2 }}>{label}</div>
      {msg.text}
    </div>
  );
}

export default function ChatPanel({ messages, loading, onAsk }) {
  const [text, setText] = useState('');
  const listRef = useRef(null);

  // 새 메시지/로딩 시 대화 목록 '안에서만' 맨 아래로 스크롤
  // (scrollIntoView 는 페이지 전체를 끌어내리므로 컨테이너 scrollTop 을 직접 조정)
  useEffect(() => {
    const el = listRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, loading]);

  const submit = () => {
    const q = text.trim();
    if (!q || loading) return;
    onAsk(q);
    setText('');
  };

  return (
    <Container header={<Header variant="h2">💬 메뉴 안내 챗봇</Header>}>
      <SpaceBetween size="m">
        <div style={messageAreaStyle} ref={listRef}>
          {messages.length === 0 && !loading && (
            <Box color="text-body-secondary" textAlign="center" padding="m">
              메뉴, 가격, 추천, 알레르기 등 무엇이든 물어보세요!
            </Box>
          )}
          {messages.map((m, i) => (
            <MessageBubble key={i} msg={m} />
          ))}
          {loading && (
            <Box textAlign="center" padding="xs" color="text-body-secondary">
              <Spinner /> 답변을 생성하고 있어요...
            </Box>
          )}
        </div>

        <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
          <div style={{ flex: 1 }}>
            <Input
              value={text}
              onChange={({ detail }) => setText(detail.value)}
              onKeyDown={({ detail }) => {
                if (detail.key === 'Enter') submit();
              }}
              placeholder="질문을 입력하세요..."
              disabled={loading}
            />
          </div>
          <Button
            variant="primary"
            onClick={submit}
            loading={loading}
            disabled={loading || !text.trim()}
          >
            문의
          </Button>
        </div>
      </SpaceBetween>
    </Container>
  );
}
