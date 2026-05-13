<template>
  <view class="points-checkout-core">
    <view v-if="loading" class="yz-card state-card">兑换确认页加载中...</view>
    <view v-else-if="!product" class="yz-card state-card">
      <view class="state-card__title">兑换商品不存在</view>
      <view class="state-card__desc">请返回积分商城重新选择商品。</view>
    </view>
    <template v-else>
      <view class="yz-card section-card" @tap="goAddressManage">
        <view class="section-title">收货地址</view>
        <view v-if="selectedAddress" class="address-content">
          <view class="address-content__title">{{ selectedAddress.contact }} {{ selectedAddress.phone }}</view>
          <view class="address-content__desc">{{ addressText }}</view>
        </view>
        <view v-else class="address-content__desc">请先选择收货地址</view>
      </view>
      <view class="yz-card section-card">
        <view class="product-line">
          <image class="product-line__image" :src="product.cover_image || fallbackImage" mode="aspectFill"></image>
          <view class="product-line__body">
            <view class="product-line__title">{{ product.name }}</view>
            <view class="product-line__meta">{{ selectedSkuLabel }}</view>
            <view class="product-line__price">{{ priceLabel }}</view>
            <view class="product-line__qty">x{{ quantity }}</view>
          </view>
        </view>
      </view>
      <view class="yz-card section-card">
        <view class="section-title">兑换备注</view>
        <textarea v-model="remark" class="remark-box" placeholder="选填，补充收货说明或兑换备注"></textarea>
      </view>
      <view class="yz-card section-card">
        <view class="sum-row"><text>兑换积分</text><text>{{ pointsTotal }} 积分</text></view>
        <view class="sum-row"><text>现金补差</text><text>{{ money(cashTotal) }}</text></view>
        <view class="sum-row"><text>当前积分余额</text><text>{{ authStore.profile?.points || 0 }} 积分</text></view>
      </view>
      <view class="action-bar">
        <view class="action-bar__summary">
          <view class="action-bar__price">{{ priceLabel }}</view>
          <view class="action-bar__meta">提交后将校验积分、库存与限购规则</view>
        </view>
        <view class="yz-button-primary action-bar__btn" @tap="submitOrder">{{ submitButtonText }}</view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onMounted } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { storefrontApi } from '../api';
import { useAuthStore } from '../stores/auth';
import type { BackendPageNode, Product, ProductSku, UserAddress } from '../types';
import { DEFAULT_IMAGE_PLACEHOLDER, ensureAuthenticated, formatCurrency } from '../utils/http';
import { navigateToLogin } from '../utils/navigation';

const props = defineProps<{ node: BackendPageNode }>();

const authStore = useAuthStore();
const loading = ref(false);
const submitting = ref(false);
const product = ref<Product | null>(null);
const productId = ref(0);
const skuId = ref<number | null>(null);
const quantity = ref(1);
const selectedAddress = ref<UserAddress | null>(null);
const remark = ref('');
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;

const submitButtonText = computed(() => (submitting.value ? '提交中...' : String(props.node.props.submitText || '提交兑换订单')));

function currentPageOptions() {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1] as { options?: Record<string, string | undefined> } | undefined;
  return current?.options || {};
}

const selectedSku = computed<ProductSku | undefined>(() =>
  product.value?.skus?.find((item) => item.id === skuId.value)
  || product.value?.skus?.find((item) => item.is_default)
  || product.value?.skus?.[0],
);
const selectedSkuLabel = computed(() => selectedSku.value?.specs?.map((item) => item.spec_value).join(' / ') || '默认规格');
const pointsTotal = computed(() => Number(product.value?.points_exchange_points || 0) * quantity.value);
const cashTotal = computed(() => {
  const current = product.value;
  if (!current) return 0;
  if (current.points_exchange_price_type === 'money') {
    return Number(current.points_exchange_cash_amount || selectedSku.value?.price || current.price || 0) * quantity.value;
  }
  if (current.points_exchange_price_type === 'money_points') {
    return Number(current.points_exchange_cash_amount || 0) * quantity.value;
  }
  return 0;
});
const addressText = computed(() =>
  selectedAddress.value
    ? [selectedAddress.value.province, selectedAddress.value.city, selectedAddress.value.district, selectedAddress.value.detail].filter(Boolean).join(' ')
    : '',
);
const priceLabel = computed(() => {
  const current = product.value;
  if (!current) return '';
  if (current.points_exchange_price_type === 'money_points') {
    return `${pointsTotal.value} 积分 + ${money(cashTotal.value)}`;
  }
  if (current.points_exchange_price_type === 'money') {
    return money(cashTotal.value);
  }
  return `${pointsTotal.value} 积分`;
});

function money(value?: string | number | null) {
  return formatCurrency(value);
}

async function loadData() {
  const options = currentPageOptions();
  productId.value = Number(options.product_id || props.node.props.productId || 0);
  skuId.value = options.sku_id ? Number(options.sku_id) : (props.node.props.skuId ? Number(props.node.props.skuId) : null);
  quantity.value = Math.max(1, Number(options.quantity || props.node.props.quantity || 1));
  if (!productId.value) {
    product.value = null;
    return;
  }
  if (!ensureAuthenticated()) {
    navigateToLogin({ fallbackPath: `/pages/points/checkout?product_id=${productId.value}` });
    return;
  }
  loading.value = true;
  try {
    await authStore.fetchProfile();
    const [productPayload, addressPayload] = await Promise.all([
      storefrontApi.getPointsExchangeProduct(productId.value),
      storefrontApi.getDefaultAddress(),
    ]);
    product.value = productPayload;
    selectedAddress.value = addressPayload;
    if (!skuId.value) {
      skuId.value = productPayload.skus?.find((item) => item.is_default)?.id || productPayload.skus?.[0]?.id || null;
    }
  } catch (error) {
    product.value = null;
    uni.showToast({ title: error instanceof Error ? error.message : '兑换确认页加载失败', icon: 'none' });
  } finally {
    loading.value = false;
  }
}

function goAddressManage() {
  uni.navigateTo({ url: '/pages/user/address/index' });
}

async function submitOrder() {
  if (!product.value || !selectedAddress.value || submitting.value) {
    if (!selectedAddress.value) {
      uni.showToast({ title: '请先选择收货地址', icon: 'none' });
    }
    return;
  }
  submitting.value = true;
  try {
    const order = await storefrontApi.createPointsExchangeOrder({
      product_id: product.value.id,
      sku_id: skuId.value || undefined,
      quantity: quantity.value,
      address_id: selectedAddress.value.id,
      remark: remark.value || undefined,
    });
    await authStore.fetchProfile();
    uni.showToast({ title: order.payment_status === 'pending' ? '订单已创建，请继续支付' : '兑换成功', icon: 'none' });
    uni.redirectTo({ url: `/pages/order/detail?id=${order.id}` });
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '提交兑换订单失败', icon: 'none' });
  } finally {
    submitting.value = false;
  }
}

onMounted(() => {
  void loadData();
});

onShow(() => {
  void loadData();
});
</script>

<style scoped lang="scss">
.points-checkout-core { display: flex; flex-direction: column; gap: 20rpx; padding-bottom: 140rpx; }
.section-card { padding: 24rpx; }
.section-title { font-size: 28rpx; font-weight: 800; color: #1f2329; }
.state-card { padding: 40rpx 28rpx; text-align: center; color: #64748b; }
.state-card__title { font-size: 30rpx; font-weight: 800; color: #1f2329; }
.state-card__desc { margin-top: 10rpx; font-size: 22rpx; line-height: 1.6; }
.address-content__title { margin-top: 12rpx; font-size: 26rpx; font-weight: 700; color: #1f2329; }
.address-content__desc { margin-top: 10rpx; font-size: 22rpx; color: #64748b; line-height: 1.6; }
.product-line { display: flex; gap: 16rpx; }
.product-line__image { width: 160rpx; height: 160rpx; border-radius: 20rpx; background: #f8fafc; flex-shrink: 0; }
.product-line__body { flex: 1; min-width: 0; }
.product-line__title { font-size: 28rpx; font-weight: 800; color: #1f2329; line-height: 1.5; }
.product-line__meta { margin-top: 8rpx; font-size: 22rpx; color: #64748b; }
.product-line__price { margin-top: 18rpx; font-size: 30rpx; font-weight: 900; color: #ee0a24; }
.product-line__qty { margin-top: 8rpx; font-size: 22rpx; color: #64748b; }
.remark-box { width: 100%; min-height: 160rpx; margin-top: 16rpx; border-radius: 20rpx; background: #f8fafc; padding: 20rpx; box-sizing: border-box; font-size: 24rpx; color: #1f2329; }
.sum-row { display: flex; justify-content: space-between; gap: 12rpx; font-size: 24rpx; color: #475569; }
.sum-row + .sum-row { margin-top: 16rpx; }
.action-bar { position: sticky; bottom: 0; display: flex; gap: 20rpx; align-items: center; padding: 20rpx 24rpx; border-radius: 28rpx; background: rgba(255,255,255,0.98); box-shadow: 0 -12rpx 40rpx rgba(15,23,42,0.08); }
.action-bar__summary { flex: 1; min-width: 0; }
.action-bar__price { font-size: 30rpx; font-weight: 900; color: #ee0a24; }
.action-bar__meta { margin-top: 6rpx; font-size: 22rpx; color: #64748b; }
.action-bar__btn { min-width: 260rpx; text-align: center; }
</style>
