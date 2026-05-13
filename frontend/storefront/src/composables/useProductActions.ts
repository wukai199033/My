import { ref } from 'vue';
import { storefrontApi } from '../api';
import { useAuthStore } from '../stores/auth';
import { useCartStore } from '../stores/cart';
import type { Product, ProductSku } from '../types';
import { navigateToLogin, openStorePath } from '../utils/navigation';

type CartSelection = {
  product: Product | null;
  sku: ProductSku | undefined;
  quantity?: number;
  missingSkuMessage?: string;
};

function redirectToLogin() {
  navigateToLogin();
}

export function useProductActions() {
  const authStore = useAuthStore();
  const cartStore = useCartStore();
  const loading = ref(false);

  function ensureLoggedIn() {
    if (authStore.loggedIn) {
      return true;
    }
    redirectToLogin();
    return false;
  }

  async function addSelectedToCart(selection: CartSelection) {
    if (!ensureLoggedIn()) {
      return false;
    }
    if (!selection.product || !selection.sku) {
      uni.showToast({ title: selection.missingSkuMessage || '请选择可用规格', icon: 'none' });
      return false;
    }
    loading.value = true;
    try {
      await cartStore.addItem({
        product_id: selection.product.id,
        sku_id: selection.sku.id,
        quantity: selection.quantity || 1,
      });
      uni.showToast({ title: '已加入购物车', icon: 'none' });
      return true;
    } finally {
      loading.value = false;
    }
  }

  async function addSkuToCart(productId: number, skuId: number, quantity = 1) {
    if (!ensureLoggedIn()) {
      return false;
    }
    loading.value = true;
    try {
      await cartStore.addItem({ product_id: productId, sku_id: skuId, quantity });
      uni.showToast({ title: '已加入购物车', icon: 'none' });
      return true;
    } finally {
      loading.value = false;
    }
  }

  async function quickAddByProductId(productId: number) {
    if (!ensureLoggedIn()) {
      return false;
    }
    const detail = await storefrontApi.getProduct(productId);
    const sku = detail.skus?.find((item) => item.is_default) || detail.skus?.[0];
    if (!sku) {
      uni.showToast({ title: '暂无可选规格', icon: 'none' });
      return false;
    }
    return addSkuToCart(productId, sku.id, 1);
  }

  async function buyNow(selection: CartSelection) {
    const added = await addSelectedToCart(selection);
    if (added) {
      openStorePath('/cart');
    }
    return added;
  }

  return {
    loading,
    ensureLoggedIn,
    addSkuToCart,
    addSelectedToCart,
    quickAddByProductId,
    buyNow,
  };
}
