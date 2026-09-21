import React, { useEffect, useRef, useState } from 'react';
import AppLayout from '@cloudscape-design/components/app-layout';
import ContentLayout from '@cloudscape-design/components/content-layout';
import Header from '@cloudscape-design/components/header';
import Cards from '@cloudscape-design/components/cards';
import Badge from '@cloudscape-design/components/badge';
import Box from '@cloudscape-design/components/box';
import Button from '@cloudscape-design/components/button';
import SpaceBetween from '@cloudscape-design/components/space-between';
import TextFilter from '@cloudscape-design/components/text-filter';
import Grid from '@cloudscape-design/components/grid';
import menuData from './data/menu.json';
import Cart from './Cart';
import useCart from './useCart';
import useChat from './useChat';
import ChatPanel from './ChatPanel';
import RecommendationForm from './RecommendationForm';

const CATEGORIES = ['애피타이저', '수프', '샐러드', '파스타', '메인', '디저트', '와인'];

const TAG_COLORS = {
  인기: 'blue',
  추천: 'green',
  매운맛: 'red',
  고급: 'green',
  해물: 'blue',
  채식: 'green',
  채식가능: 'green',
  건강: 'green',
  레드: 'red',
  화이트: 'blue',
  스파클링: 'green',
  로제: 'grey',
  디저트와인: 'grey',
};

const tagColor = (tag) => TAG_COLORS[tag] || 'grey';

const spicyLabel = (spicy) => (spicy > 0 ? '🌶️'.repeat(spicy) : '순한맛');

const imageStyle = {
  width: '100%',
  height: 140,
  objectFit: 'cover',
  borderRadius: 8,
  display: 'block',
};

const placeholderStyle = {
  width: '100%',
  height: 140,
  backgroundColor: '#e9e9e9',
  color: '#888',
  borderRadius: 8,
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  fontSize: 13,
};

function MenuImage({ src, alt }) {
  // 0=원본, 1=1회 재시도, 2=최종 실패(플레이스홀더)
  // 외부 이미지 서비스(loremflickr)의 간헐적 오류에 대비해 1회 자동 재시도
  const [attempt, setAttempt] = useState(0);

  if (!src || attempt >= 2) {
    return <div style={placeholderStyle}>🍽️ 이미지 준비중</div>;
  }

  const url = attempt === 0 ? src : `${src}${src.includes('?') ? '&' : '?'}retry=${attempt}`;

  return (
    <img
      key={attempt}
      src={url}
      alt={alt}
      loading="lazy"
      onError={() => setAttempt((a) => a + 1)}
      style={imageStyle}
    />
  );
}

const groupedMenu = menuData.reduce((acc, item) => {
  if (!acc[item.category]) acc[item.category] = [];
  acc[item.category].push(item);
  return acc;
}, {});

const menuById = menuData.reduce((acc, item) => {
  acc[item.id] = item;
  return acc;
}, {});

const cardHeader = (item) => (
  <SpaceBetween direction="horizontal" size="xs">
    <span style={{ fontSize: '1.1em', fontWeight: 'bold' }}>{item.name}</span>
    {item.tags.map((tag) => (
      <Badge key={tag} color={tagColor(tag)}>{tag}</Badge>
    ))}
  </SpaceBetween>
);

const priceSection = {
  id: 'price',
  header: '가격',
  content: (item) => (
    <Box fontSize="heading-m" fontWeight="bold" color="text-status-info">
      {item.price.toLocaleString()}원
    </Box>
  ),
};

const allergenSection = {
  id: 'allergens',
  header: '알레르기 정보',
  content: (item) => (
    <Box color="text-body-secondary" fontSize="body-s">
      {item.allergens.length ? item.allergens.join(', ') : '해당 없음'}
    </Box>
  ),
};

const imageSection = {
  id: 'image',
  content: (item) => <MenuImage src={item.image} alt={item.name} />,
};

const descSection = {
  id: 'desc',
  content: (item) => <Box color="text-body-secondary">{item.description}</Box>,
};

const cartActionSection = (onAddToCart) => ({
  id: 'cart-action',
  content: (item) => (
    <Button onClick={() => onAddToCart(item)} variant="primary">
      담기
    </Button>
  ),
});

const buildFoodCardDefinition = (onAddToCart) => ({
  header: cardHeader,
  sections: [
    imageSection,
    descSection,
    { id: 'spicy', header: '매운맛', content: (item) => <Box>{spicyLabel(item.spicy)}</Box> },
    priceSection,
    allergenSection,
    cartActionSection(onAddToCart),
  ],
});

const buildWineCardDefinition = (onAddToCart) => ({
  header: cardHeader,
  sections: [
    imageSection,
    descSection,
    { id: 'type', header: '타입 · 도수', content: (item) => <Box>{item.type} · {item.abv}%</Box> },
    { id: 'pairing', header: '추천 페어링', content: (item) => <Box>{item.pairing}</Box> },
    priceSection,
    allergenSection,
    cartActionSection(onAddToCart),
  ],
});

const navBarStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: 8,
  position: 'sticky',
  top: 0,
  zIndex: 10,
  backgroundColor: '#fff',
  padding: '8px 0',
};

const navScrollerStyle = {
  display: 'flex',
  gap: 8,
  overflowX: 'auto',
  flex: 1,
  minWidth: 0,
};

const cartPillStyle = {
  whiteSpace: 'nowrap',
  padding: '8px 16px',
  borderRadius: 20,
  borderWidth: 1,
  borderStyle: 'solid',
  borderColor: '#c41e3a',
  backgroundColor: '#c41e3a',
  color: '#fff',
  fontSize: 14,
  fontWeight: 500,
  cursor: 'pointer',
  flexShrink: 0,
};

const navPillStyle = {
  whiteSpace: 'nowrap',
  padding: '8px 16px',
  borderRadius: 20,
  borderWidth: 1,
  borderStyle: 'solid',
  borderColor: '#ddd',
  backgroundColor: '#fff',
  color: '#333',
  fontSize: 14,
  fontWeight: 500,
  cursor: 'pointer',
};

const navPillActiveStyle = {
  backgroundColor: '#0972d3',
  borderColor: '#0972d3',
  color: '#fff',
};

export default function App() {
  const [filterText, setFilterText] = useState('');
  const [activeCategory, setActiveCategory] = useState(CATEGORIES[0]);
  const [toolsOpen, setToolsOpen] = useState(false);
  const sectionRefs = useRef({});
  const navRefs = useRef({});
  const navBarRef = useRef(null);

  const {
    cart,
    addToCart,
    incrementItem,
    decrementItem,
    removeItem,
    clearCart,
    cartCount,
    cartTotal,
  } = useCart(menuById);

  // 추천 폼과 챗봇이 공유하는 대화 상태
  const { messages, loading: chatLoading, ask } = useChat();

  const foodCardDefinition = buildFoodCardDefinition(addToCart);
  const wineCardDefinition = buildWineCardDefinition(addToCart);

  const visibleCategories = CATEGORIES.filter((cat) => groupedMenu[cat]?.length);

  const filteredByCategory = {};
  visibleCategories.forEach((cat) => {
    const items = groupedMenu[cat].filter(
      (item) => item.name.includes(filterText) || item.description.includes(filterText)
    );
    if (items.length) filteredByCategory[cat] = items;
  });
  const categoriesWithResults = visibleCategories.filter((cat) => filteredByCategory[cat]);
  const categoriesKey = categoriesWithResults.join('|');

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((entry) => entry.isIntersecting);
        if (visible.length === 0) return;
        const top = visible.reduce((a, b) =>
          a.boundingClientRect.top < b.boundingClientRect.top ? a : b
        );
        const cat = top.target.getAttribute('data-category');
        if (cat) setActiveCategory(cat);
      },
      { rootMargin: '-120px 0px -70% 0px', threshold: 0 }
    );

    categoriesWithResults.forEach((cat) => {
      const el = sectionRefs.current[cat];
      if (el) observer.observe(el);
    });

    return () => observer.disconnect();
  }, [categoriesKey]);

  useEffect(() => {
    const btn = navRefs.current[activeCategory];
    const bar = navBarRef.current;
    if (!btn || !bar) return;
    bar.scrollTo({
      left: btn.offsetLeft - bar.clientWidth / 2 + btn.clientWidth / 2,
      behavior: 'smooth',
    });
  }, [activeCategory]);

  const scrollToCategory = (cat) => {
    sectionRefs.current[cat]?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <>
      <AppLayout
        navigationHide
        toolsOpen={toolsOpen}
        onToolsChange={({ detail }) => setToolsOpen(detail.open)}
        tools={
          <Cart
            cart={cart}
            menuById={menuById}
            cartTotal={cartTotal}
            onIncrement={incrementItem}
            onDecrement={decrementItem}
            onRemove={removeItem}
            onClear={clearCart}
          />
        }
        content={
          <ContentLayout
            header={
              <Header
                variant="h1"
                description="정통 유러피안 다이닝 · 와인 페어링 상담 가능"
              >
                🍷 메종 도레 비스트로 메뉴판
              </Header>
            }
          >
            <SpaceBetween size="l">
              <Grid
                gridDefinition={[
                  { colspan: { default: 12, s: 6 } },
                  { colspan: { default: 12, s: 6 } },
                ]}
              >
                <RecommendationForm onRecommend={ask} loading={chatLoading} />
                <ChatPanel messages={messages} loading={chatLoading} onAsk={ask} />
              </Grid>

              <div style={{ position: 'relative' }}>
              <div style={navBarStyle}>
                <div style={navScrollerStyle} ref={navBarRef}>
                  {visibleCategories.map((cat) => (
                    <button
                      key={cat}
                      ref={(el) => { navRefs.current[cat] = el; }}
                      onClick={() => scrollToCategory(cat)}
                      style={{
                        ...navPillStyle,
                        ...(activeCategory === cat ? navPillActiveStyle : {}),
                      }}
                    >
                      {cat} ({groupedMenu[cat].length})
                    </button>
                  ))}
                </div>
                <button onClick={() => setToolsOpen(true)} style={cartPillStyle}>
                  🛒 {cartCount} · {cartTotal.toLocaleString()}원
                </button>
              </div>

              <SpaceBetween size="l">
              <TextFilter
                filteringText={filterText}
                filteringPlaceholder="메뉴 검색..."
                onChange={({ detail }) => setFilterText(detail.filteringText)}
              />

              {categoriesWithResults.length === 0 && (
                <Box textAlign="center" color="text-body-secondary" padding="xl">
                  검색 결과가 없습니다
                </Box>
              )}

              {categoriesWithResults.map((cat) => (
                <div
                  key={cat}
                  data-category={cat}
                  ref={(el) => { sectionRefs.current[cat] = el; }}
                >
                  <SpaceBetween size="m">
                    <Header variant="h2">{cat} ({filteredByCategory[cat].length})</Header>
                    <Cards
                      trackBy="id"
                      cardDefinition={cat === '와인' ? wineCardDefinition : foodCardDefinition}
                      cardsPerRow={[{ cards: 1 }, { minWidth: 500, cards: 2 }, { minWidth: 800, cards: 3 }]}
                      items={filteredByCategory[cat]}
                    />
                  </SpaceBetween>
                </div>
              ))}
              </SpaceBetween>
              </div>
            </SpaceBetween>
          </ContentLayout>
        }
      />
    </>
  );
}
