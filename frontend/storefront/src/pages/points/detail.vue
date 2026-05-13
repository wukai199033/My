<template>
  <scroll-view scroll-y class="points-detail-page">
    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="!product" class="yz-card empty-card">
      <view class="empty-card__title">商品不存在</view>
      <view class="empty-card__desc">请返回积分商城重新选择商品。</view>
    </view>
    <view v-else class="detail-stack">
      <image class="hero-image" :src="product.cover_image || fallbackImage" mode="aspectFill"></image>
      <view class="yz-card detail-card">
        <view class="detail-title">{{ product.name }}</view>
        <view class="detail-price">{{ priceLabel }}</view>
        <view class="detail-market">划线价 {{ money(product.market_price || product.price) }}</view>
        <view class="detail-balance">当前可用积分：{{ authStore.profile?.points || 0 }}</view>
      </view>

      <view class="yz-card detail-card">
        <view class="section-title">规格选择</view>
        <view v-for="spec in product.specs || []" :key="spec.id" class="spec-block">
          <view class="spec-block__title">{{ spec.name }}</view>
          <view class="spec-block__values">
            <view
              v-for="value in spec.values"
              :key="value.id"
              :class="['spec-chip', specSelection[spec.name] === value.value ? 'is-active' : '']"
              @tap="selectSpec(spec.name, value.value)"
            >
              {{ value.value }}
            </view>
          </view>
        </view>
        <view class="sum-line">
          <text>兑换库存</text>
          <text>{{ product.points_exchange_stock || 0 }}</text>
        </view>
        <view class="sum-line">
          <text>单次数量</text>
          <view class="quantity-stepper">
            <text class="step-btn" @tap="changeQuantity(-1)">-</text>
            <text>{{ quantity }}</text>
            <text class="step-btn" @tap="changeQuantity(1)">+</text>
          </view>
        </view>
      </view>

      <view class="yz-card detail-card">
        <view class="section-title">兑换说明</view>
        <view class="detail-desc">{{ product.points_exchange_description || settings?.rules_text || '请在提交订单前确认积分余额、收货地址和兑换限制。' }}</view>
      </view>
    </view>
  </scroll-view>

  <view v-if="product" class="action-bar">
    <view class="action-bar__summary">
      <view class="action-bar__price">{{ priceLabel }}</view>
      <view class="action-bar__meta">已兑 {{ product.points_exchange_sold_count || 0 }}</view>
    </view>
    <view class="yz-button-primary action-bar__btn" @tap="goCheckout">立即兑换</view>
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue';
import { onLoad, onShow } from '@dcloudio/uni-app';
import { storefrontApi } from '../../api';
import { useAuthStore } from '../../stores/auth';
import type { PointsExchangeSettings, Product, ProductSku } from '../../types';
import { DEFAULT_IMAGE_PLACEHOLDER, ensureAuthenticated, formatCurrency } from '../../utils/http';
import { navigateToLogin } from '../../utils/navigation';

const authStore = useAuthStore();
const loading = ref(false);
const product = ref<Product | null>(null);
const settings = ref<PointsExchangeSettings | null>(null);
const productId = ref(0);
const quantity = ref(1);
const specSelection = reactive<Record<string, string>>({});
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;

const selectedSku = computed<ProductSku | undefined>(() => {
  if (!product.value?.skus?.length) {
    return undefined;
  }
  return (
    product.value.skus.find((sku) => sku.specs.every((item) => specSelection[item.spec_name] === item.spec_value)) ||
    product.value.skus.find((sku) => sku.is_default) ||
    product.value.skus[0]
  );
});

const priceLabel = computed(() => {
  const current = product.value;
  if (!current) return '';
  const points = Number(current.points_exchange_points || 0) * quantity.value;
  const cash = Number(current.points_exchange_cash_amount || 0) * quantity.value;
  if (current.points_exchange_price_type === 'money_points') {
    return `${points} 积分 + ${money(cash)}`;
  }
  if (current.points_exchange_price_type === 'money') {
    return money(cash || Number(selectedSku.value?.price || current.price) * quantity.value);
  }
  return `${points} 积分`;
});

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function selectSpec(specName: string, value: string) {
  specSelection[specName] = value;
}

function changeQuantity(step: number) {
  const nextValue = Math.max(1, quantity.value + step);
  quantity.value = nextValue;
}

async function loadDetail() {
  if (!productId.value) return;
  loading.value = true;
  try {
    const [detailPayload, settingsPayload] = await Promise.all([
      storefrontApi.getPointsExchangeProduct(productId.value),
      storefrontApi.getPointsExchangeSettings(),
    ]);
    product.value = detailPayload;
    settings.value = settingsPayload;
    if (authStore.loggedIn) {
      await authStore.fetchProfile();
      void storefrontApi.createPointsExchangeVisit(productId.value).catch(() => undefined);
    }
    detailPayload.specs?.forEach((spec) => {
      if (!specSelection[spec.name] && spec.values[0]) {
        specSelection[spec.name] = spec.values[0].value;
      }
    });
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '商品加载失败', icon: 'none' });
    product.value = null;
  } finally {
    loading.value = false;
  }
}

function goCheckout() {
  if (!ensureAuthenticated()) {
    navigateToLogin({ fallbackPath: `/pages/points/detail?id=${productId.value}` });
    return;
  }
  const query = [
    `product_id=${productId.value}`,
    `quantity=${quantity.value}`,
    selectedSku.value?.id ? `sku_id=${selectedSku.value.id}` : '',
  ]
    .filter(Boolean)
    .join('&');
  uni.navigateTo({ url: `/pages/points/checkout?${query}` });
}

onLoad((options) => {
  productId.value = Number(options?.id || 0);
  void loadDetail();
});

onShow(() => {
  if (productId.value) {
    void loadDetail();
  }
});
</script>

<style scoped lang="scss">
.points-detail-page { min-height: 100vh; background: #f5f7fb; padding-bottom: 140rpx; }
.detail-stack { display: flex; flex-direction: column; gap: 20rpx; padding: 24rpx; }
.hero-image { width: 100%; height: 640rpx; background: #f8fafc; }
.detail-card { padding: 24rpx; }
.detail-title { font-size: 34rpx; font-weight: 900; color: #1f2329; line-height: 1.5; }
.detail-price { margin-top: 16rpx; font-size: 40rpx; font-weight: 900; color: #ee0a24; }
.detail-market { margin-top: 8rpx; font-size: 22rpx; color: #94a3b8; text-decoration: line-through; }
.detail-balance { margin-top: 16rpx; font-size: 24rpx; color: #334155; }
.section-title { font-size: 28rpx; font-weight: 800; color: #1f2329; }
.spec-block + .spec-block { margin-top: 20rpx; }
.spec-block__title { margin-top: 16rpx; font-size: 24rpx; color: #475569; }
.spec-block__values { margin-top: 12rpx; display: flex; gap: 12rpx; flex-wrap: wrap; }
.spec-chip { padding: 14rpx 22rpx; border-radius: 999rpx; background: #f8fafc; color: #334155; font-size: 22rpx; }
.spec-chip.is-active { background: rgba(238, 10, 36, 0.12); color: #ee0a24; font-weight: 700; }
.sum-line { margin-top: 24rpx; display: flex; align-items: center; justify-content: space-between; font-size: 24rpx; color: #475569; }
.quantity-stepper { display: flex; align-items: center; gap: 18rpx; }
.step-btn { width: 52rpx; height: 52rpx; line-height: 52rpx; text-align: center; border-radius: 50%; background: #f8fafc; font-size: 30rpx; color: #1f2329; }
.detail-desc { margin-top: 18rpx; font-size: 24rpx; color: #64748b; line-height: 1.7; white-space: pre-wrap; }
.action-bar { position: fixed; left: 24rpx; right: 24rpx; bottom: calc(24rpx + env(safe-area-inset-bottom)); display: flex; gap: 20rpx; align-items: center; padding: 20rpx 24rpx; border-radius: 28rpx; background: rgba(255,255,255,0.98); box-shadow: 0 -12rpx 40rpx rgba(15,23,42,0.08); }
.action-bar__summary { flex: 1; min-width: 0; }
.action-bar__price { font-size: 30rpx; font-weight: 900; color: #ee0a24; }
.action-bar__meta { margin-top: 6rpx; font-size: 22rpx; color: #64748b; }
.action-bar__btn { min-width: 220rpx; text-align: center; }
.empty-card { margin: 24rpx; padding: 40rpx 28rpx; text-align: center; }
.empty-card__title { font-size: 30rpx; font-weight: 800; color: #1f2329; }
.empty-card__desc { margin-top: 10rpx; font-size: 22rpx; color: #64748b; line-height: 1.6; }
</style>
