import { useEffect, useState } from 'react';

const STORAGE_KEY = 'maison-doree-cart';

function loadCart() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export default function useCart(menuById) {
  const [cart, setCart] = useState(loadCart);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(cart));
  }, [cart]);

  const addToCart = (item) => {
    setCart((prev) => {
      const existing = prev.find((c) => c.id === item.id);
      if (existing) {
        return prev.map((c) =>
          c.id === item.id ? { ...c, quantity: c.quantity + 1 } : c
        );
      }
      return [...prev, { id: item.id, quantity: 1 }];
    });
  };

  const incrementItem = (id) => {
    setCart((prev) =>
      prev.map((c) => (c.id === id ? { ...c, quantity: c.quantity + 1 } : c))
    );
  };

  const decrementItem = (id) => {
    setCart((prev) =>
      prev.map((c) =>
        c.id === id && c.quantity > 1 ? { ...c, quantity: c.quantity - 1 } : c
      )
    );
  };

  const removeItem = (id) => {
    setCart((prev) => prev.filter((c) => c.id !== id));
  };

  const clearCart = () => setCart([]);

  const cartCount = cart.reduce((sum, c) => sum + c.quantity, 0);
  const cartTotal = cart.reduce(
    (sum, c) => sum + (menuById[c.id]?.price || 0) * c.quantity,
    0
  );

  return {
    cart,
    addToCart,
    incrementItem,
    decrementItem,
    removeItem,
    clearCart,
    cartCount,
    cartTotal,
  };
}
