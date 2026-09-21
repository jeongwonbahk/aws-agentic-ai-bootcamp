import React from 'react';
import Header from '@cloudscape-design/components/header';
import SpaceBetween from '@cloudscape-design/components/space-between';
import Box from '@cloudscape-design/components/box';
import Button from '@cloudscape-design/components/button';

const rowStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: 12,
  paddingBottom: 12,
  borderBottom: '1px solid #eee',
};

const qtyControlStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: 6,
};

export default function Cart({
  cart,
  menuById,
  cartTotal,
  onIncrement,
  onDecrement,
  onRemove,
  onClear,
}) {
  return (
    <SpaceBetween size="l">
      <Header
        variant="h2"
        actions={
          <Button onClick={onClear} disabled={cart.length === 0}>
            비우기
          </Button>
        }
      >
        🛒 장바구니 ({cart.reduce((sum, c) => sum + c.quantity, 0)})
      </Header>

      {cart.length === 0 ? (
        <Box textAlign="center" color="text-body-secondary" padding="l">
          장바구니가 비어있습니다
        </Box>
      ) : (
        <>
          <SpaceBetween size="m">
            {cart.map((c) => {
              const item = menuById[c.id];
              if (!item) return null;
              return (
                <div key={c.id} style={rowStyle}>
                  <div style={{ flex: 1 }}>
                    <Box fontWeight="bold">{item.name}</Box>
                    <Box color="text-body-secondary" fontSize="body-s">
                      {item.price.toLocaleString()}원
                    </Box>
                    <div style={qtyControlStyle}>
                      <Button onClick={() => onDecrement(c.id)} disabled={c.quantity <= 1}>
                        −
                      </Button>
                      <Box padding={{ horizontal: 'xs' }}>{c.quantity}</Box>
                      <Button onClick={() => onIncrement(c.id)}>+</Button>
                    </div>
                  </div>
                  <Box fontWeight="bold" color="text-status-info" textAlign="right">
                    {(item.price * c.quantity).toLocaleString()}원
                  </Box>
                  <Button onClick={() => onRemove(c.id)} variant="normal">
                    삭제
                  </Button>
                </div>
              );
            })}
          </SpaceBetween>

          <Box fontSize="heading-m" fontWeight="bold" textAlign="right">
            합계 {cartTotal.toLocaleString()}원
          </Box>
        </>
      )}
    </SpaceBetween>
  );
}
