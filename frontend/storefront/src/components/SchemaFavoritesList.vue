<template>
  <view class="schema-favorites-list" :style="nodeStyle" data-testid="schema-favorites-list">
    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="errorMessage" class="error-block compact">
      <view class="error-text">{{ errorMessage }}</view>
      <view class="error-actions">
        <view class="yz-button-secondary" @tap="loadFavorites">重试</view>
      </view>
    </view>
    <view v-else-if="!favorites.length" class="yz-card empty-card">
      <view class="empty-card__title">暂无收藏商品</view>
      <view class="empty-card__desc">收藏喜欢的商品，方便下次快速找到。</view>
      <view class="yz-button-primary" @tap="goHome">去逛逛</view>
    </view>
    <view v-else class="favorites-list">
      <view v-for="item in favorites" :key="item.id" class="yz-card favorite-item">
        <AppImage custom-class="favorite-item__image" :src="item.sku_image || item.cover_image || fallbackImage" :cdn-width="320" :cdn-height="320" @tap="goDetail(item.product_id)" />
        <view class="favorite-item__body" @tap="goDetail(item.product_id)">
          <view class="favorite-item__title">{{ item.product_name }}</view>
          <view class="favorite-item__spec">{{ item.specs.map((spec) => spec.spec_value).join(' / ') || '默认规格' }}</view>
          <view class="favorite-item__meta">
            <text class="yz-price">{{ money(item.price) }}</text>
            <text class="favorite-item__stock">库存 {{ item.stock }}</text>
          </view>
        </view>
        <view class="favorite-item__actions">
          <view class="yz-button-primary action-btn" @tap.stop="addToCart(item)">{{ addingCartId === item.id ? '加入中...' : '加入购物车' }}</view>
          <view class="yz-button-secondary action-btn action-btn--danger" @tap.stop="removeFavorite(item.id)">{{ removingId === item.id ? '移除中...' : '取消收藏' }}</view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import AppImage from './AppImage.vue';
import { storefrontApi } from '../api';
import { useFavorites } from '../composables/useFavorites';
import { useProductActions } from '../composables/useProductActions';
import type { BackendPageNode, FavoriteItem } from '../types';
import { DEFAULT_IMAGE_PLACEHOLDER, ensureAuthenticated, formatCurrency } from '../utils/http';
import { openStorePath } from '../utils/navigation';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const { removeFavorite: removeFavoriteItem } = useFavorites();
const { addSkuToCart } = useProductActions();
const favorites = ref<FavoriteItem[]>([]);
const loading = ref(false);
const errorMessage = ref('');
const removingId = ref<number | null>(null);
const addingCartId = ref<number | null>(null);
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function goHome() {
  openStorePath('/', { replace: true });
}

function goDetail(productId: number) {
  uni.navigateTo({ url: `/pages/goods/detail?id=${productId}` });
}

async function loadFavorites() {
  if (!ensureAuthenticated()) {
    favorites.value = [];
    errorMessage.value = '';
    loading.value = false;
    return;
  }
  loading.value = true;
  errorMessage.value = '';
  try {
    favorites.value = await storefrontApi.listFavorites();
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '收藏夹加载失败';
  } finally {
    loading.value = false;
  }
}

async function removeFavorite(favoriteItemId: number) {
  if (removingId.value) {
    return;
  }
  removingId.value = favoriteItemId;
  try {
    await removeFavoriteItem(favoriteItemId);
    favorites.value = favorites.value.filter((item) => item.id !== favoriteItemId);
    uni.showToast({ title: '已取消收藏', icon: 'none' });
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '取消收藏失败', icon: 'none' });
  } finally {
    removingId.value = null;
  }
}

async function addToCart(item: FavoriteItem) {
  if (addingCartId.value) {
    return;
  }
  addingCartId.value = item.id;
  try {
    await addSkuToCart(item.product_id, item.sku_id, 1);
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '加入购物车失败', icon: 'none' });
  } finally {
    addingCartId.value = null;
  }
}

onMounted(() => {
  void loadFavorites();
});

onShow(() => {
  void loadFavorites();
});
</script>

<style scoped lang="scss">
.schema-favorites-list { display: flex; flex-direction: column; gap: 20rpx; }
.favorites-list { display: flex; flex-direction: column; gap: 16rpx; }
.favorite-item { display: flex; gap: 16rpx; padding: 24rpx; }
.favorite-item__image { width: 168rpx; height: 168rpx; border-radius: 18rpx; background: #f8fafc; flex-shrink: 0; }
.favorite-item__body { flex: 1; min-width: 0; }
.favorite-item__title { font-size: 28rpx; font-weight: 800; color: #1f2329; line-height: 1.5; }
.favorite-item__spec { margin-top: 10rpx; font-size: 22rpx; color: #64748b; }
.favorite-item__meta { margin-top: 16rpx; display: flex; align-items: center; justify-content: space-between; gap: 12rpx; }
.favorite-item__stock { font-size: 22rpx; color: #94a3b8; }
.favorite-item__actions { display: flex; flex-direction: column; justify-content: flex-end; gap: 12rpx; }
.action-btn { min-width: 150rpx; text-align: center; }
.action-btn--danger { color: #ee0a24; border-color: rgba(238, 10, 36, 0.16); }
.empty-card { padding: 40rpx 28rpx; display: flex; flex-direction: column; align-items: center; gap: 16rpx; text-align: center; }
.empty-card__title { font-size: 32rpx; font-weight: 800; color: #1f2329; }
.empty-card__desc { font-size: 24rpx; color: #64748b; line-height: 1.6; }
</style>
