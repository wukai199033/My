import { computed, ref } from 'vue';
import { storefrontApi } from '../api';
import { useAuthStore } from '../stores/auth';
import type { CartItem, FavoriteItem } from '../types';

type FavoriteSummary = Pick<FavoriteItem, 'id' | 'product_id' | 'sku_id'>;

export function useFavorites() {
  const authStore = useAuthStore();
  const items = ref<FavoriteSummary[]>([]);
  const loading = ref(false);

  const favoriteSkuMap = computed(() => new Map(items.value.map((item) => [item.sku_id, item])));

  async function loadFavorites(force = false) {
    if (!authStore.loggedIn) {
      items.value = [];
      return [];
    }
    if (items.value.length && !force) {
      return items.value;
    }
    loading.value = true;
    try {
      const payload = await storefrontApi.listFavorites();
      items.value = payload.map((item) => ({ id: item.id, product_id: item.product_id, sku_id: item.sku_id }));
      return items.value;
    } finally {
      loading.value = false;
    }
  }

  function findBySkuId(skuId?: number | null) {
    return skuId ? favoriteSkuMap.value.get(skuId) || null : null;
  }

  async function addFavorite(productId: number, skuId: number) {
    const favoriteItem = await storefrontApi.addFavoriteItem({ product_id: productId, sku_id: skuId });
    items.value = [...items.value.filter((item) => item.id !== favoriteItem.id), { id: favoriteItem.id, product_id: favoriteItem.product_id, sku_id: favoriteItem.sku_id }];
    return favoriteItem;
  }

  async function removeFavorite(favoriteId: number) {
    await storefrontApi.deleteFavoriteItem(favoriteId);
    items.value = items.value.filter((item) => item.id !== favoriteId);
  }

  async function toggleFavorite(productId: number, skuId: number) {
    const existing = findBySkuId(skuId);
    if (existing) {
      await removeFavorite(existing.id);
      return false;
    }
    await addFavorite(productId, skuId);
    return true;
  }

  async function moveCartItemToFavorites(item: CartItem) {
    if (!findBySkuId(item.sku_id)) {
      await addFavorite(item.product_id, item.sku_id);
      return true;
    }
    return false;
  }

  async function moveCartItemsToFavorites(cartItems: CartItem[]) {
    await loadFavorites();
    let addedCount = 0;
    let skippedCount = 0;
    for (const item of cartItems) {
      if (findBySkuId(item.sku_id)) {
        skippedCount += 1;
        continue;
      }
      await addFavorite(item.product_id, item.sku_id);
      addedCount += 1;
    }
    return { addedCount, skippedCount };
  }

  return {
    items,
    loading,
    favoriteSkuMap,
    loadFavorites,
    findBySkuId,
    addFavorite,
    removeFavorite,
    toggleFavorite,
    moveCartItemToFavorites,
    moveCartItemsToFavorites,
  };
}
