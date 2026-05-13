import { defineStore } from 'pinia';
import type { CartItem } from '../types';
import { storefrontApi } from '../api';

let fetchCartPromise: Promise<void> | null = null;

export const useCartStore = defineStore('cart', {
  state: () => ({
    items: [] as CartItem[],
    loading: false,
  }),
  getters: {
    count: (state) => state.items.reduce((sum, item) => sum + item.quantity, 0),
    totalAmount: (state) => state.items.reduce((sum, item) => sum + Number(item.price) * item.quantity, 0),
  },
  actions: {
    async fetchCart() {
      if (fetchCartPromise) {
        return fetchCartPromise;
      }
      this.loading = true;
      fetchCartPromise = (async () => {
        try {
          this.items = await storefrontApi.getCart();
        } finally {
          this.loading = false;
          fetchCartPromise = null;
        }
      })();
      return fetchCartPromise;
    },
    async addItem(payload: { product_id: number; sku_id: number; quantity: number }) {
      await storefrontApi.addCartItem(payload);
      await this.fetchCart();
    },
    async updateQuantity(itemId: number, quantity: number) {
      await storefrontApi.updateCartItem(itemId, quantity);
      await this.fetchCart();
    },
    async removeItem(itemId: number) {
      await storefrontApi.deleteCartItem(itemId);
      this.items = this.items.filter((item) => item.id !== itemId);
    },
    async clear() {
      await storefrontApi.clearCart();
      this.items = [];
    },
  },
});
