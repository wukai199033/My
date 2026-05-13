<!--
美化点：
1) 商品卡片：白底、10px 圆角、轻阴影，价格红色加粗/原价灰色删除线。
2) 图片：懒加载灰底 + 渐现（复用 AppImage），整体更干净有品质。
3) 推荐位：两列网格默认展示“热卖”角标（基于销量阈值）。
-->
<template>
  <view
    class="block-products"
    :style="styleMap"
    data-testid="product-list-section"
    :data-node-id="nodeId"
  >
    <view v-if="showHeader" class="section-title-row">
      <text class="section-title">{{ title || '商品推荐' }}</text>
      <text class="section-link" @tap="emit('go-list')">{{ linkText }}</text>
    </view>
    <view v-if="loading" class="skeleton-list">
      <view v-for="item in skeletonItems" :key="`skeleton-${item}`" class="product-card yz-card skeleton-card">
        <view class="yz-skeleton-image"></view>
        <view class="product-body">
          <view class="yz-skeleton-line"></view>
          <view class="yz-skeleton-line short"></view>
          <view class="yz-skeleton-line short"></view>
        </view>
      </view>
    </view>
    <view v-else-if="error" class="error-block">
      <view class="error-text">{{ error }}</view>
      <view class="error-actions">
        <view class="yz-button-secondary" @tap="emit('retry')">重新加载</view>
      </view>
    </view>
    <view v-else-if="!items.length" class="yz-empty">暂无商品</view>
    <view v-else>
      <view :class="['product-list', layout === 'list' ? 'product-list-list' : 'product-list-grid']">
        <view
          v-for="item in items"
          :key="item.id"
          class="product-card yz-card yz-tap"
          data-testid="product-card"
          :data-product-id="item.id"
          @tap="emit('open-detail', item.id)"
        >
          <view v-if="resolveBadges(item).length" class="product-badges">
            <view
              v-for="badge in resolveBadges(item)"
              :key="`${item.id}-${badge.type}-${badge.text}`"
              class="product-badge"
              :class="`is-${badge.type}`"
            >
              {{ badge.text }}
            </view>
          </view>
          <AppImage
            custom-class="product-image"
            :src="item.cover_image || (item.images && item.images[0]) || fallbackImage"
            :cdn-width="520"
            :cdn-height="520"
          />
          <view class="product-body" :class="`is-${displayStyle}`">
            <view class="product-name">{{ item.name }}</view>
            <view class="product-subtitle">{{ item.subtitle || '多规格精选好物' }}</view>
            <view class="product-price-row">
              <text class="yz-price">{{ money(resolvePrimaryPrice(item)) }}</text>
              <text v-if="resolveStrikePrice(item)" class="product-market">{{ money(resolveStrikePrice(item)) }}</text>
            </view>
            <view v-if="resolvePriceHint(item)" class="product-price-hint">{{ resolvePriceHint(item) }}</view>
            <view class="product-actions">
              <view class="add-cart yz-tap" @tap.stop="emit('quick-add', item.id)">加购</view>
            </view>
          </view>
        </view>
      </view>
      <view v-if="canLoadMore" class="load-more-wrap">
        <view class="yz-button-secondary" :class="{ 'is-disabled': loadingMore }" @tap="emit('load-more')">
          {{ loadingMore ? '加载中...' : '加载更多' }}
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { Product } from '../types';
import { DEFAULT_IMAGE_PLACEHOLDER, formatCurrency } from '../utils/http';
import AppImage from './AppImage.vue';

const props = withDefaults(
  defineProps<{
    title?: string;
    nodeId?: string;
    styleMap?: Record<string, string | number>;
    loading?: boolean;
    loadingMore?: boolean;
    error?: string;
    items: Product[];
    layout?: 'grid' | 'list' | string;
    displayStyle?: 'card' | 'minimal' | string;
    badgeDisplay?: 'auto' | 'none' | 'promotion' | 'seckill' | 'all' | string;
    priceDisplay?: 'default' | 'promotion' | 'seckill' | 'best' | string;
    canLoadMore?: boolean;
    skeletonCount?: number;
    fallbackImage?: string;
    showHeader?: boolean;
    linkText?: string;
  }>(),
  {
    title: '商品推荐',
    nodeId: undefined,
    styleMap: undefined,
    loading: false,
    loadingMore: false,
    error: '',
    layout: 'grid',
    displayStyle: 'card',
    badgeDisplay: 'auto',
    priceDisplay: 'best',
    canLoadMore: false,
    skeletonCount: 6,
    fallbackImage: DEFAULT_IMAGE_PLACEHOLDER,
    showHeader: true,
    linkText: '更多',
  },
);

const emit = defineEmits<{
  retry: [];
  'go-list': [];
  'open-detail': [productId: number];
  'quick-add': [productId: number];
  'load-more': [];
}>();

const skeletonItems = computed(() => Array.from({ length: Math.max(2, props.skeletonCount) }, (_, index) => index));

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function showHotBadge(item: Product) {
  const threshold = Number(props.layout === 'list' ? 200 : 80);
  return Number(item.sales_count || 0) >= threshold;
}

function resolveBadges(item: Product) {
  if (props.badgeDisplay === 'none') {
    return [];
  }
  const badges: Array<{ type: 'hot' | 'promotion' | 'seckill'; text: string }> = [];
  if (showHotBadge(item) && props.badgeDisplay !== 'promotion' && props.badgeDisplay !== 'seckill') {
    badges.push({ type: 'hot', text: '热卖' });
  }
  const canShowPromotion = props.badgeDisplay === 'all' || props.badgeDisplay === 'auto' || props.badgeDisplay === 'promotion';
  const canShowSeckill = props.badgeDisplay === 'all' || props.badgeDisplay === 'auto' || props.badgeDisplay === 'seckill';
  if (canShowPromotion && item.promotion_preview) {
    badges.push({ type: 'promotion', text: item.promotion_preview.badge_text });
  }
  if (canShowSeckill && item.seckill_preview) {
    badges.push({ type: 'seckill', text: item.seckill_preview.label });
  }
  return badges.slice(0, 2);
}

function resolvePrimaryPrice(item: Product) {
  const basePrice = Number(item.price || 0);
  const promotionPrice = item.promotion_preview ? Number(item.promotion_preview.discounted_price || basePrice) : null;
  const seckillPrice = item.seckill_preview ? Number(item.seckill_preview.seckill_price || basePrice) : null;
  if (props.priceDisplay === 'promotion' && promotionPrice !== null) {
    return promotionPrice;
  }
  if (props.priceDisplay === 'seckill' && seckillPrice !== null) {
    return seckillPrice;
  }
  if (props.priceDisplay === 'best') {
    return Math.min(...[basePrice, promotionPrice ?? basePrice, seckillPrice ?? basePrice]);
  }
  return basePrice;
}

function resolveStrikePrice(item: Product) {
  const basePrice = Number(item.price || 0);
  const marketPrice = item.market_price ? Number(item.market_price) : null;
  const primaryPrice = resolvePrimaryPrice(item);
  if (primaryPrice < basePrice) {
    return basePrice;
  }
  return marketPrice && marketPrice > primaryPrice ? marketPrice : null;
}

function resolvePriceHint(item: Product) {
  const basePrice = Number(item.price || 0);
  const primaryPrice = resolvePrimaryPrice(item);
  if (primaryPrice >= basePrice) {
    return '';
  }
  if (item.seckill_preview && Number(item.seckill_preview.seckill_price) === primaryPrice) {
    return `秒杀价 ${money(primaryPrice)}`;
  }
  if (item.promotion_preview && Number(item.promotion_preview.discounted_price) === primaryPrice) {
    return item.promotion_preview.discount_label || `优惠价 ${money(primaryPrice)}`;
  }
  return '';
}
</script>

<style scoped lang="scss">
.block-products {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}
.section-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.section-title {
  font-size: 36rpx;
  font-weight: 800;
  color: var(--yz-text);
}
.section-link {
  font-size: 24rpx;
  color: #ee0a24;
}
.product-list {
  display: grid;
  gap: 20rpx;
}
.product-list-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.product-list-list {
  grid-template-columns: 1fr;
}
.product-card {
  overflow: hidden;
  border-radius: 20rpx;
  box-shadow: var(--yz-shadow-card);
  position: relative;
}
.product-badges {
  position: absolute;
  top: 16rpx;
  left: 16rpx;
  z-index: 2;
  display: flex;
  gap: 8rpx;
  flex-wrap: wrap;
}
.product-badge {
  padding: 6rpx 14rpx;
  border-radius: 999rpx;
  font-size: 20rpx;
  font-weight: 700;
  color: #ffffff;
}
.product-badge.is-hot { background: linear-gradient(135deg, #fb7185, #ef4444); }
.product-badge.is-promotion { background: linear-gradient(135deg, #f59e0b, #f97316); }
.product-badge.is-seckill { background: linear-gradient(135deg, #7c3aed, #ec4899); }
.product-image {
  width: 100%;
  height: 280rpx;
  border-radius: 0;
}
.product-body {
  display: flex;
  flex-direction: column;
  gap: 10rpx;
  padding: 18rpx 18rpx 16rpx;
}
.product-body.is-minimal {
  gap: 8rpx;
  padding-top: 14rpx;
}
.product-name {
  font-size: 28rpx;
  font-weight: 700;
  color: var(--yz-text);
  line-height: 1.4;
}
.product-subtitle {
  font-size: 22rpx;
  color: var(--yz-subtext);
}
.product-price-row {
  display: flex;
  align-items: baseline;
  gap: 12rpx;
}
.yz-price { font-size: 32rpx; }
.product-price-hint {
  font-size: 22rpx;
  color: #f97316;
  font-weight: 600;
}
.product-market {
  font-size: 22rpx;
  color: #9ca3af;
  text-decoration: line-through;
}
.product-actions {
  display: flex;
  justify-content: flex-end;
}
.add-cart,
.yz-button-secondary {
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 999rpx;
}
.add-cart {
  min-width: 120rpx;
  min-height: 56rpx;
  background: rgba(238, 10, 36, 0.1);
  color: var(--yz-primary);
  font-size: 24rpx;
  font-weight: 700;
}
.yz-button-secondary {
  padding: 0 24rpx;
  min-height: 72rpx;
  border: 2rpx solid #d9d9d9;
  color: #4b5563;
  background: #ffffff;
}
.yz-button-secondary.is-disabled {
  opacity: 0.7;
}
.load-more-wrap,
.error-actions {
  display: flex;
  justify-content: center;
}
.skeleton-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20rpx;
}
.skeleton-card {
  padding: 16rpx;
}
.yz-skeleton-image {
  width: 100%;
  height: 280rpx;
  border-radius: 20rpx;
  background: linear-gradient(90deg, #f3f4f6 25%, #e5e7eb 37%, #f3f4f6 63%);
  background-size: 400% 100%;
  animation: skeleton 1.4s ease infinite;
}
.yz-skeleton-line {
  height: 24rpx;
  border-radius: 999rpx;
  background: linear-gradient(90deg, #f3f4f6 25%, #e5e7eb 37%, #f3f4f6 63%);
  background-size: 400% 100%;
  animation: skeleton 1.4s ease infinite;
}
.yz-skeleton-line.short {
  width: 70%;
}
.yz-empty,
.error-text {
  text-align: center;
  color: var(--yz-subtext);
}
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
  font-weight: 800;
  box-shadow: 0 6rpx 16rpx rgba(238, 10, 36, 0.22);
}
@keyframes skeleton {
  0% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0 50%;
  }
}
</style>
