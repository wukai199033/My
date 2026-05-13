<template>
  <view class="points-mall-core">
    <view class="points-hero yz-card">
      <view class="points-hero__title">{{ titleText }}</view>
      <view v-if="showBalance" class="points-hero__value">{{ authStore.profile?.points || 0 }} 积分</view>
      <view class="points-hero__desc">{{ subtitleText }}</view>
    </view>

    <view v-if="showFilters" class="yz-card toolbar-card">
      <picker :range="categoryOptions" range-key="label" @change="handleCategoryChange">
        <view class="toolbar-chip">{{ selectedCategoryLabel }}</view>
      </picker>
      <picker :range="sortOptions" range-key="label" @change="handleSortChange">
        <view class="toolbar-chip">{{ selectedSortLabel }}</view>
      </picker>
      <view class="toolbar-chip" @tap="toggleRecommend">
        {{ filters.recommend_only ? '只看推荐' : '全部商品' }}
      </view>
    </view>

    <view v-if="loading" class="yz-card state-card">积分商品加载中...</view>
    <view v-else-if="!products.length" class="yz-card state-card">
      <view class="state-card__title">{{ emptyTitle }}</view>
      <view class="state-card__desc">{{ emptyDescription }}</view>
    </view>
    <view v-else class="product-list">
      <view v-for="item in products" :key="item.id" class="yz-card product-card" @tap="goDetail(item.id)">
        <image class="product-card__image" :src="item.cover_image || fallbackImage" mode="aspectFill"></image>
        <view class="product-card__body">
          <view class="product-card__title">{{ item.name }}</view>
          <view class="product-card__tags">
            <text v-if="item.points_exchange_recommend" class="tag tag--red">限时推荐</text>
            <text v-if="Number(item.points_exchange_stock || 0) <= 5" class="tag tag--amber">即将售罄</text>
          </view>
          <view class="product-card__price">{{ exchangePriceLabel(item) }}</view>
          <view class="product-card__market">划线价 {{ money(item.market_price || item.price) }}</view>
          <view class="product-card__meta">
            <text>已兑 {{ item.points_exchange_sold_count || 0 }}</text>
            <text>剩余 {{ item.points_exchange_stock || 0 }}</text>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onMounted } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { storefrontApi } from '../api';
import { useAuthStore } from '../stores/auth';
import type { BackendPageNode, Product, ProductCategory } from '../types';
import { DEFAULT_IMAGE_PLACEHOLDER, formatCurrency } from '../utils/http';

const props = defineProps<{ node: BackendPageNode }>();

const authStore = useAuthStore();
const loading = ref(false);
const products = ref<Product[]>([]);
const categories = ref<ProductCategory[]>([]);
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;
const filters = ref({
  category_id: '',
  sort: String(props.node.props.defaultSort || 'recommended'),
  recommend_only: Boolean(props.node.props.recommendOnly),
});

const sortOptions = [
  { label: '推荐排序', value: 'recommended' },
  { label: '积分从低到高', value: 'points_asc' },
  { label: '积分从高到低', value: 'points_desc' },
  { label: '最新上架', value: 'newest' },
];

const showBalance = computed(() => props.node.props.showBalance !== false);
const showFilters = computed(() => props.node.props.showFilters !== false);
const titleText = computed(() => String(props.node.props.title || '积分商城'));
const subtitleText = computed(() => String(props.node.props.subtitle || '精选好物支持积分兑换，部分商品支持积分加补差购买。'));
const emptyTitle = computed(() => String(props.node.props.emptyTitle || '暂无可兑换商品'));
const emptyDescription = computed(() => String(props.node.props.emptyDescription || '运营配置完成后，积分商城商品会展示在这里。'));
const categoryOptions = computed(() => [{ label: '全部分类', value: '' }, ...categories.value.map((item) => ({ label: item.name, value: String(item.id) }))]);
const selectedCategoryLabel = computed(() => categoryOptions.value.find((item) => item.value === filters.value.category_id)?.label || '全部分类');
const selectedSortLabel = computed(() => sortOptions.find((item) => item.value === filters.value.sort)?.label || '推荐排序');

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function exchangePriceLabel(product: Product) {
  const points = Number(product.points_exchange_points || 0);
  const cash = Number(product.points_exchange_cash_amount || 0);
  if (product.points_exchange_price_type === 'money_points') {
    return `${points} 积分 + ${money(cash)}`;
  }
  if (product.points_exchange_price_type === 'money') {
    return money(cash || product.price);
  }
  return `${points} 积分`;
}

async function loadData() {
  loading.value = true;
  try {
    if (authStore.loggedIn) {
      await authStore.fetchProfile();
    }
    const [productsPayload, categoriesPayload] = await Promise.all([
      storefrontApi.listPointsExchangeProducts({
        category_id: filters.value.category_id || undefined,
        sort: filters.value.sort,
        recommend_only: filters.value.recommend_only || undefined,
        page: 1,
        page_size: Number(props.node.props.limit || 50),
      }),
      storefrontApi.listCategories(),
    ]);
    products.value = productsPayload.items || [];
    categories.value = categoriesPayload || [];
  } catch (error) {
    products.value = [];
    uni.showToast({ title: error instanceof Error ? error.message : '积分商品加载失败', icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function handleCategoryChange(event: { detail: { value: number } }) {
  filters.value.category_id = categoryOptions.value[event.detail.value]?.value || '';
  void loadData();
}

function handleSortChange(event: { detail: { value: number } }) {
  filters.value.sort = sortOptions[event.detail.value]?.value || 'recommended';
  void loadData();
}

function toggleRecommend() {
  filters.value.recommend_only = !filters.value.recommend_only;
  void loadData();
}

function goDetail(productId: number) {
  uni.navigateTo({ url: `/pages/points/detail?id=${productId}` });
}

onMounted(() => {
  void loadData();
});

onShow(() => {
  void loadData();
});
</script>

<style scoped lang="scss">
.points-mall-core { display: flex; flex-direction: column; gap: 20rpx; }
.points-hero { padding: 28rpx; background: linear-gradient(135deg, #ee0a24, #ff7a45); color: #fff; }
.points-hero__title { font-size: 30rpx; font-weight: 800; }
.points-hero__value { margin-top: 12rpx; font-size: 46rpx; font-weight: 900; }
.points-hero__desc { margin-top: 12rpx; font-size: 22rpx; line-height: 1.6; opacity: 0.94; white-space: pre-wrap; }
.toolbar-card { display: flex; gap: 16rpx; padding: 20rpx 24rpx; flex-wrap: wrap; }
.toolbar-chip { padding: 14rpx 22rpx; border-radius: 999rpx; background: #f8fafc; font-size: 22rpx; color: #334155; }
.state-card { padding: 40rpx 28rpx; text-align: center; color: #64748b; }
.state-card__title { font-size: 30rpx; font-weight: 800; color: #1f2329; }
.state-card__desc { margin-top: 10rpx; font-size: 22rpx; line-height: 1.6; }
.product-list { display: flex; flex-direction: column; gap: 16rpx; }
.product-card { display: flex; gap: 20rpx; padding: 20rpx; }
.product-card__image { width: 180rpx; height: 180rpx; border-radius: 20rpx; background: #f8fafc; flex-shrink: 0; }
.product-card__body { flex: 1; min-width: 0; }
.product-card__title { font-size: 28rpx; font-weight: 800; color: #1f2329; line-height: 1.5; }
.product-card__tags { margin-top: 10rpx; display: flex; gap: 10rpx; flex-wrap: wrap; }
.tag { padding: 6rpx 14rpx; border-radius: 999rpx; font-size: 20rpx; font-weight: 700; }
.tag--red { background: rgba(238, 10, 36, 0.12); color: #ee0a24; }
.tag--amber { background: rgba(245, 158, 11, 0.14); color: #d97706; }
.product-card__price { margin-top: 18rpx; font-size: 32rpx; font-weight: 900; color: #ee0a24; }
.product-card__market { margin-top: 8rpx; font-size: 22rpx; color: #94a3b8; text-decoration: line-through; }
.product-card__meta { margin-top: 14rpx; display: flex; justify-content: space-between; font-size: 22rpx; color: #64748b; }
</style>
