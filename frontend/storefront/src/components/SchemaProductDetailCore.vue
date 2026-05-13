<template>
  <view class="schema-product-detail" :style="nodeStyle" data-testid="schema-product-detail-core">
    <SchemaCartIcon v-if="showCartIcon" :node="cartIconNode" />

    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="error" class="error-block compact">
      <view class="error-text">{{ error }}</view>
      <view class="error-actions">
        <view class="yz-button-secondary" @tap="loadProduct(true)">重试</view>
      </view>
    </view>
    <view v-else-if="!product" class="yz-empty">未找到商品信息</view>

    <template v-else>
      <swiper class="detail-swiper" circular autoplay indicator-dots indicator-color="rgba(255,255,255,0.5)" indicator-active-color="#ee0a24">
        <swiper-item v-for="(image, index) in productImages" :key="`${product.id}-${index}`">
          <AppImage custom-class="detail-image" :src="image" :preview-urls="productImages" :preview-current="image" :cdn-width="960" :cdn-height="960" />
        </swiper-item>
      </swiper>

      <view class="yz-card detail-card">
        <view class="detail-price-row">
          <text class="yz-price">{{ money(selectedSku?.price || product.price) }}</text>
          <text v-if="selectedSku?.market_price || product.market_price" class="detail-market-price">{{ money(selectedSku?.market_price || product.market_price) }}</text>
        </view>
        <view class="detail-title">{{ product.name }}</view>
        <view class="detail-subtitle">{{ product.subtitle || '动态商品详情组件' }}</view>
        <view v-if="showDescription" class="detail-description">{{ product.description || '暂无商品详情描述' }}</view>
      </view>

      <view v-if="(product.specs || []).length" class="yz-card detail-card">
        <view class="detail-section-title">选择规格</view>
        <view v-for="spec in product.specs || []" :key="spec.id" class="detail-spec-group">
          <view class="detail-spec-name">{{ spec.name }}</view>
          <view class="detail-spec-options">
            <view
              v-for="value in spec.values"
              :key="value.id"
              :class="['detail-spec-option', specSelection[spec.name] === value.value ? 'is-active' : '']"
              @tap="selectSpec(spec.name, value.value)"
            >
              {{ value.value }}
            </view>
          </view>
        </view>
      </view>

      <view class="detail-actions">
        <view class="yz-button-secondary detail-action" :class="{ 'is-disabled': actionLoading }" @tap="handleAddToCart">
          {{ actionLoading ? '处理中...' : addToCartText }}
        </view>
        <view class="yz-button-primary detail-action" :class="{ 'is-disabled': actionLoading }" @tap="handleBuyNow">
          {{ actionLoading ? '处理中...' : buyNowText }}
        </view>
      </view>

      <view v-if="showReviews" class="yz-card detail-card">
        <view class="detail-section-head">
          <view class="detail-section-title">{{ reviewTitle }}</view>
          <view class="detail-review-sort">
            <view :class="['sort-chip', reviewSortBy === 'newest' ? 'is-active' : '']" @tap="setSort('newest')">最新</view>
            <view :class="['sort-chip', reviewSortBy === 'hot' ? 'is-active' : '']" @tap="setSort('hot')">最热</view>
          </view>
        </view>
        <view class="detail-review-summary">{{ reviewAverage }} 分 · {{ reviewSummary.total_reviews }} 条评价</view>
        <view v-if="reviewsLoading" class="yz-skeleton"></view>
        <view v-else-if="reviewsError" class="error-block compact">
          <view class="error-text">{{ reviewsError }}</view>
          <view class="error-actions">
            <view class="yz-button-secondary" @tap="loadReviews(true, 1)">重试</view>
          </view>
        </view>
        <view v-else-if="!reviewItems.length" class="yz-empty">暂无评价</view>
        <view v-else class="detail-review-list">
          <view v-for="review in reviewItems" :key="review.id" class="detail-review-item">
            <view class="detail-review-user">
              <image v-if="review.author.avatar_url && !review.is_anonymous" class="detail-review-avatar" :src="review.author.avatar_url" mode="aspectFill"></image>
              <view v-else class="detail-review-avatar detail-review-avatar--fallback">{{ review.author.nickname.slice(0, 1) }}</view>
              <view class="detail-review-meta">
                <view class="detail-review-name">{{ review.author.nickname }}</view>
                <view class="detail-review-time">{{ formatTime(review.created_at) }}</view>
              </view>
              <LikeButton target-type="review" :target-id="review.id" :liked="review.liked" :count="review.like_count" @change="updateLike(review.id, $event)" />
            </view>
            <view class="detail-review-content">{{ review.content }}</view>
          </view>
          <view v-if="canLoadMoreReviews" class="detail-review-more">
            <view class="yz-button-secondary" @tap="loadReviews(false, reviewPage + 1)">{{ reviewsLoadingMore ? '加载中...' : '加载更多' }}</view>
          </view>
        </view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import AppImage from './AppImage.vue';
import LikeButton from './LikeButton.vue';
import SchemaCartIcon from './SchemaCartIcon.vue';
import { useProductReviews } from '../composables/useProductReviews';
import { useSchemaProduct } from '../composables/useSchemaProduct';
import { formatCurrency } from '../utils/http';
import type { BackendPageNode } from '../types';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const {
  product,
  loading,
  error,
  specSelection,
  selectedSku,
  actionLoading,
  loadProduct,
  selectSpec,
  addToCart,
  buyNow,
  resolvedProductId,
} = useSchemaProduct(props.node.props);

const {
  items: reviewItems,
  summary: reviewSummary,
  loading: reviewsLoading,
  loadingMore: reviewsLoadingMore,
  error: reviewsError,
  page: reviewPage,
  canLoadMore: canLoadMoreReviews,
  sortBy: reviewSortBy,
  load: loadReviews,
  setSort,
  updateLike,
} = useProductReviews(resolvedProductId, { pageSize: Number(props.node.props.pageSize || 6), sortBy: props.node.props.sortBy === 'hot' ? 'hot' : 'newest' });

const productImages = computed(() => product.value?.images?.length ? product.value.images : [product.value?.cover_image || '']);
const showDescription = computed(() => props.node.props.showDescription !== false);
const showReviews = computed(() => props.node.props.showReviews !== false);
const showCartIcon = computed(() => props.node.props.showCartIcon !== false);
const addToCartText = computed(() => String(props.node.props.addToCartText || '加入购物车'));
const buyNowText = computed(() => String(props.node.props.buyNowText || '立即购买'));
const reviewTitle = computed(() => String(props.node.props.reviewTitle || '商品评价'));
const reviewAverage = computed(() => Number(reviewSummary.value.average_rating || 0).toFixed(1));
const cartIconNode = computed<BackendPageNode>(() => ({
  id: `${props.node.id}_cart_icon`,
  type: 'CartIcon',
  props: { label: props.node.props.cartIconText || '购物车', showLabel: true },
  style: { marginBottom: '12px', alignSelf: 'flex-start' },
  layout: {},
  children: [],
}));

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function formatTime(value: string) {
  return value.replace('T', ' ').slice(0, 16);
}

function handleAddToCart() {
  void addToCart(Number(props.node.props.quantity || 1));
}

function handleBuyNow() {
  void buyNow(Number(props.node.props.quantity || 1));
}

async function bootstrap(force = false) {
  await loadProduct(force);
  if (showReviews.value) {
    await loadReviews(force, 1);
  }
}

onMounted(() => {
  void bootstrap();
});

onShow(() => {
  void bootstrap();
});
</script>

<style scoped lang="scss">
.schema-product-detail { display: flex; flex-direction: column; gap: 20rpx; }
.detail-swiper { width: 100%; height: 720rpx; border-radius: 28rpx; overflow: hidden; }
.detail-image { width: 100%; height: 720rpx; background: #f5f5f5; }
.detail-card { padding: 28rpx; }
.detail-price-row { display: flex; align-items: baseline; gap: 12rpx; }
.detail-market-price { font-size: 24rpx; color: #94a3b8; text-decoration: line-through; }
.detail-title { margin-top: 12rpx; font-size: 34rpx; font-weight: 800; color: #1f2329; line-height: 1.4; }
.detail-subtitle, .detail-description { margin-top: 10rpx; font-size: 24rpx; color: #64748b; line-height: 1.7; }
.detail-section-title { font-size: 28rpx; font-weight: 800; color: #1f2329; }
.detail-spec-group + .detail-spec-group { margin-top: 20rpx; }
.detail-spec-name { margin-bottom: 12rpx; font-size: 24rpx; color: #475569; }
.detail-spec-options { display: flex; flex-wrap: wrap; gap: 12rpx; }
.detail-spec-option { padding: 14rpx 24rpx; border-radius: 999rpx; background: #f8fafc; color: #475569; font-size: 22rpx; }
.detail-spec-option.is-active { background: #ee0a24; color: #ffffff; }
.detail-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16rpx; }
.detail-action { text-align: center; }
.detail-section-head { display: flex; align-items: center; justify-content: space-between; gap: 16rpx; }
.detail-review-sort { display: flex; gap: 12rpx; }
.sort-chip { padding: 8rpx 18rpx; border-radius: 999rpx; background: #f8fafc; color: #64748b; font-size: 22rpx; }
.sort-chip.is-active { background: rgba(238, 10, 36, 0.12); color: #ee0a24; }
.detail-review-summary { margin-top: 12rpx; font-size: 22rpx; color: #64748b; }
.detail-review-list { margin-top: 16rpx; display: flex; flex-direction: column; gap: 20rpx; }
.detail-review-item { padding-bottom: 20rpx; border-bottom: 1px solid rgba(148, 163, 184, 0.14); }
.detail-review-user { display: flex; align-items: center; gap: 14rpx; }
.detail-review-avatar { width: 64rpx; height: 64rpx; border-radius: 50%; background: #f1f5f9; }
.detail-review-avatar--fallback { display: flex; align-items: center; justify-content: center; color: #ee0a24; font-weight: 800; }
.detail-review-meta { flex: 1; min-width: 0; }
.detail-review-name { font-size: 24rpx; font-weight: 700; color: #1f2329; }
.detail-review-time { margin-top: 4rpx; font-size: 20rpx; color: #94a3b8; }
.detail-review-content { margin-top: 12rpx; font-size: 24rpx; color: #334155; line-height: 1.7; }
.detail-review-more { margin-top: 8rpx; }
</style>
