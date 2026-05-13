<!--
美化点：
1) 顶部搜索栏：白色胶囊 + 轻透明背景 + 搜索图标，符合“有赞风”首页搜索规范。
2) 商品卡片：白底大圆角 + 轻阴影 + 图片懒加载渐现，价格红色加粗。
3) 空状态：插图 + 提示文字 + 主按钮，引导继续浏览。
-->
<template>
  <StorefrontPageShell title="商品列表" back-target="/">
    <view class="yz-page yz-container" data-testid="goods-list-page">
    <view class="list-toolbar" data-testid="goods-list-toolbar">
      <view class="list-search yz-card">
        <text class="search-icon">⌕</text>
        <input v-model="keyword" class="search-input" placeholder="搜索商品" confirm-type="search" @confirm="loadProducts" />
        <view class="search-btn yz-tap" @tap="loadProducts">搜索</view>
      </view>
    </view>

    <AppListSkeleton v-if="loading" variant="product" :count="4" />
    <AppEmpty
      v-else-if="!products.length"
      title="暂无商品"
      description="试试换个关键词，或去首页逛逛"
      action-text="去首页"
      @action="goHome"
    />
      <view v-else class="list-grid">
      <view
        v-for="item in products"
        :key="item.id"
        class="yz-card list-card yz-tap"
        data-testid="goods-list-card"
        :data-product-id="item.id"
        @tap="goDetail(item.id)"
      >
        <view v-if="Number(item.sales_count || 0) >= 80" class="hot-badge">热卖</view>
        <AppImage
          data-testid="goods-list-image"
          custom-class="list-image"
          :src="item.cover_image || fallbackImage"
          :cdn-width="520"
          :cdn-height="520"
        />
        <view class="list-body">
          <view class="item-title">{{ item.name }}</view>
          <view class="yz-subtitle">{{ item.subtitle || '精选商城好物' }}</view>
          <view class="list-footer">
            <text class="yz-price">{{ money(item.price) }}</text>
            <button class="add-button yz-tap" @click.stop="quickAdd(item.id)">加购</button>
          </view>
        </view>
      </view>
    </view>
    </view>
  </StorefrontPageShell>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import AppEmpty from '../../components/AppEmpty.vue';
import AppImage from '../../components/AppImage.vue';
import AppListSkeleton from '../../components/AppListSkeleton.vue';
import { storefrontApi } from '../../api';
import { useProductActions } from '../../composables/useProductActions';
import type { Product } from '../../types';
import { DEFAULT_IMAGE_PLACEHOLDER, formatCurrency } from '../../utils/http';
import { openStorePath } from '../../utils/navigation';

const { quickAddByProductId } = useProductActions();
const keyword = ref('');
const categoryId = ref<number | null>(null);
const productIds = ref<number[]>([]);
const products = ref<Product[]>([]);
const loading = ref(true);
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;
type PageQuery = Record<string, string | string[] | undefined>;

async function loadProducts() {
  loading.value = true;
  try {
    const response = await storefrontApi.listProducts({
      page: 1,
      page_size: 20,
      status: 'active',
      keyword: keyword.value,
      category_id: categoryId.value || undefined,
      ids: productIds.value.length ? productIds.value : undefined,
    });
    products.value = response.items || [];
  } finally {
    loading.value = false;
  }
}

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function goDetail(id: number) {
  uni.navigateTo({ url: `/pages/goods/detail?id=${id}` });
}

function goHome() {
  openStorePath('/', { replace: true });
}

async function quickAdd(productId: number) {
  await quickAddByProductId(productId);
}

onLoad((query) => {
  const pageQuery = (query || {}) as PageQuery;
  if (typeof pageQuery.keyword === 'string') {
    keyword.value = pageQuery.keyword;
  }
  if (typeof pageQuery.category_id === 'string' && pageQuery.category_id) {
    categoryId.value = Number(pageQuery.category_id);
  }
  if (typeof pageQuery.ids === 'string' && pageQuery.ids) {
    productIds.value = pageQuery.ids
      .split(',')
      .map((item) => Number(item.trim()))
      .filter((item) => Number.isFinite(item) && item > 0);
  }
  void loadProducts();
});
</script>

<style scoped lang="scss">
.list-toolbar { margin-bottom: 24rpx; }
.list-search {
  display: flex;
  align-items: center;
  gap: 12rpx;
  padding: 14rpx 16rpx;
  border-radius: 999rpx;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: var(--yz-shadow-card);
  backdrop-filter: blur(14rpx);
}
.search-icon {
  flex-shrink: 0;
  width: 56rpx;
  height: 56rpx;
  border-radius: 50%;
  background: rgba(238, 10, 36, 0.08);
  color: var(--yz-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28rpx;
  font-weight: 800;
}
.search-input { flex: 1; height: 72rpx; padding: 0 20rpx; border-radius: 999rpx; background: rgba(245, 245, 245, 0.9); }
.search-btn { padding: 0 22rpx; min-height: 72rpx; border-radius: 999rpx; background: var(--yz-primary); color: #fff; display: flex; align-items: center; justify-content: center; font-weight: 800; }
.list-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20rpx; }
.list-card { overflow: hidden; position: relative; border-radius: 20rpx; box-shadow: var(--yz-shadow-card); }
.list-image { width: 100%; height: 280rpx; }
.list-body { padding: 18rpx 18rpx 16rpx; display: flex; flex-direction: column; gap: 10rpx; }
.item-title { font-size: 28rpx; font-weight: 800; color: var(--yz-text); line-height: 1.4; }
.list-footer { margin-top: 10rpx; display: flex; align-items: center; justify-content: space-between; }
.add-button { min-width: 104rpx; height: 56rpx; padding: 0 18rpx; border-radius: 999rpx; background: rgba(238, 10, 36, 0.1); color: var(--yz-primary); display: flex; align-items: center; justify-content: center; font-size: 24rpx; font-weight: 900; border: 0; }
.hot-badge {
  position: absolute;
  top: 14rpx;
  left: 14rpx;
  z-index: 2;
  padding: 8rpx 14rpx;
  border-radius: 12rpx;
  background: rgba(238, 10, 36, 0.92);
  color: #ffffff;
  font-size: 22rpx;
  font-weight: 900;
  box-shadow: 0 6rpx 16rpx rgba(238, 10, 36, 0.22);
}
</style>
