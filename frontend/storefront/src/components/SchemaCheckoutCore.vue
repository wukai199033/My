<template>
  <view class="schema-checkout-core" :style="nodeStyle" data-testid="schema-checkout-core">
    <view class="yz-card checkout-address" @tap="chooseAddress">
      <view class="checkout-address__label">收货地址</view>
      <view class="checkout-address__value">{{ addressSummary }}</view>
      <view class="checkout-address__arrow">></view>
    </view>

    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="!checkoutItems.length" class="yz-card empty-card">
      <view class="empty-card__title">暂无待结算商品</view>
      <view class="empty-card__desc">请先从购物车勾选商品后再进入结算页。</view>
      <view class="yz-button-primary" @tap="goBackCart">返回购物车</view>
    </view>
    <template v-else>
      <view class="yz-card checkout-card">
        <view class="section-title">结算商品</view>
        <view v-for="item in checkoutItems" :key="item.id" class="checkout-item">
          <AppImage custom-class="checkout-item__image" :src="item.cover_image || item.sku_image || fallbackImage" :cdn-width="240" :cdn-height="240" />
          <view class="checkout-item__body">
            <view class="checkout-item__title">{{ item.product_name }}</view>
            <view class="checkout-item__meta">{{ item.specs.map((spec) => spec.spec_value).join(' / ') || '默认规格' }}</view>
            <view class="checkout-item__footer">
              <text class="yz-price">{{ money(item.price) }}</text>
              <text class="checkout-item__qty">x{{ item.quantity }}</text>
            </view>
          </view>
        </view>
      </view>

      <view class="yz-card checkout-card">
        <view class="section-title">费用明细</view>
        <view class="checkout-row"><text>商品金额</text><text>{{ money(goodsAmount) }}</text></view>
        <FreightInfoRow :loading="freightLoading" :amount="freightAmount" :free-shipping="freightFreeShipping" :placeholder="freightHint" clickable @click="chooseAddress" />
        <view class="checkout-row checkout-row--coupon">
          <text>优惠券</text>
          <text class="checkout-row__coupon-value">{{ selectedCouponDiscount > 0 ? `- ${money(selectedCouponDiscount)}` : '暂无减免' }}</text>
        </view>
        <view v-if="availableCoupons.length" class="coupon-selector">
          <view
            v-for="coupon in availableCoupons"
            :key="coupon.id"
            class="coupon-selector__item"
            :class="{ 'is-active': selectedCouponId === coupon.id, 'is-disabled': !couponPreviewMap[coupon.id]?.eligible }"
            @tap="toggleCoupon(coupon.id)"
          >
            <view class="coupon-selector__title">{{ coupon.template_name }}</view>
            <view class="coupon-selector__meta">
              {{ couponPreviewMap[coupon.id]?.eligible ? `预计减 ${money(couponPreviewMap[coupon.id]?.discount || 0)}` : (couponPreviewMap[coupon.id]?.reason || '下单校验') }}
            </view>
            <view class="coupon-selector__tag">{{ selectedCouponId === coupon.id ? '已选' : (couponPreviewMap[coupon.id]?.eligible ? '可用' : '待校验') }}</view>
          </view>
        </view>
        <view class="checkout-row checkout-row--total"><text>应付金额</text><text class="yz-price">{{ money(payableAmount) }}</text></view>
      </view>

      <view class="checkout-bar">
        <view class="checkout-bar__summary">
          <view class="summary-label">应付</view>
          <view class="yz-price">{{ money(payableAmount) }}</view>
        </view>
        <view class="yz-button-primary checkout-bar__button" @tap="submitOrder">{{ submitting ? '提交中...' : submitText }}</view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import AppImage from './AppImage.vue';
import FreightInfoRow from './FreightInfoRow.vue';
import { storefrontApi } from '../api';
import { useAddressStore } from '../stores/address';
import { useCartStore } from '../stores/cart';
import type { BackendPageNode, UserAddress, UserCoupon } from '../types';
import { DEFAULT_IMAGE_PLACEHOLDER, ensureAuthenticated, formatCurrency } from '../utils/http';
import { calculateGroupedFreight, consumeSelectedAddressId, formatAddressSummary, pickAddress } from '../utils/freight';
import { getCurrentStorePagePath, openStorePath } from '../utils/navigation';
import { setAddressReturnPath } from '../utils/addressReturn';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const cartStore = useCartStore();
const addressStore = useAddressStore();
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;
const loading = ref(true);
const submitting = ref(false);
const checkoutIds = ref<number[]>([]);
const selectedAddress = ref<UserAddress | null>(null);
const availableCoupons = ref<UserCoupon[]>([]);
const selectedCouponId = ref<number | null>(null);
const freightLoading = ref(false);
const freightAmount = ref<number | null>(null);
const freightFreeShipping = ref(false);
const freightHint = ref('按收货地址计算');
const submitText = computed(() => String(props.node.props.submitText || '提交订单'));

const checkoutItems = computed(() => cartStore.items.filter((item) => checkoutIds.value.includes(item.id)));
const goodsAmount = computed(() => checkoutItems.value.reduce((sum, item) => sum + Number(item.price) * item.quantity, 0));
const couponPreviewMap = computed<Record<number, { discount: number; eligible: boolean; reason: string }>>(() => {
  const result: Record<number, { discount: number; eligible: boolean; reason: string }> = {};
  const goodsTotal = goodsAmount.value;
  for (const coupon of availableCoupons.value) {
    const scopeIdsRaw = coupon.scope_detail?.ids;
    const scopeIds = Array.isArray(scopeIdsRaw)
      ? scopeIdsRaw.map((item: string | number) => Number(item)).filter((item: number) => Number.isFinite(item))
      : [];
    const matchedTotal = checkoutItems.value.reduce((sum, item) => {
      if (coupon.goods_scope === 'all') {
        return sum + Number(item.price) * item.quantity;
      }
      if (coupon.goods_scope === 'products' && scopeIds.includes(item.product_id)) {
        return sum + Number(item.price) * item.quantity;
      }
      return sum;
    }, 0);
    const minOrderAmount = Number(coupon.min_order_amount || 0);
    const categoryScope = coupon.goods_scope === 'category';
    const eligible = !categoryScope && matchedTotal > 0 && matchedTotal >= minOrderAmount;
    let discount = 0;
    if (eligible) {
      if (coupon.template_type === 'rate') {
        discount = Math.min(matchedTotal * (100 - Number(coupon.template_value || 0)) / 100, matchedTotal);
      } else {
        discount = Math.min(Number(coupon.template_value || 0), matchedTotal);
      }
    }
    result[coupon.id] = {
      discount,
      eligible,
      reason: categoryScope ? '分类券下单校验' : matchedTotal <= 0 ? '当前商品不适用' : matchedTotal < minOrderAmount ? `未满 ${money(minOrderAmount)}` : '',
    };
  }
  return result;
});
const recommendedCouponId = computed<number | null>(() => {
  let bestCouponId: number | null = null;
  let bestDiscount = 0;
  for (const coupon of availableCoupons.value) {
    const preview = couponPreviewMap.value[coupon.id];
    if (!preview?.eligible) continue;
    if (preview.discount > bestDiscount) {
      bestDiscount = preview.discount;
      bestCouponId = coupon.id;
    }
  }
  return bestCouponId;
});
const selectedCouponDiscount = computed(() => {
  if (!selectedCouponId.value) {
    return 0;
  }
  const preview = couponPreviewMap.value[selectedCouponId.value];
  return preview?.eligible ? preview.discount : 0;
});
const payableAmount = computed(() => goodsAmount.value + Number(freightAmount.value || 0) - selectedCouponDiscount.value);
const addressSummary = computed(() => formatAddressSummary(selectedAddress.value));
const freightWatchKey = computed(() => checkoutItems.value.map((item) => `${item.id}:${item.quantity}:${item.freight_template_id || 0}:${item.weight || 0}`).join('|'));

function currentPageOptions() {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1] as { options?: Record<string, string | undefined> } | undefined;
  return current?.options || {};
}

function parseIds(rawValue?: string) {
  return String(rawValue || '').split(',').map((item) => Number(item.trim())).filter((item) => Number.isFinite(item) && item > 0);
}

function money(value?: string | number | null) {
  return formatCurrency(value);
}

async function syncSelectedAddress() {
  const selectedAddressId = consumeSelectedAddressId();
  const addresses = await addressStore.fetchAddresses();
  selectedAddress.value = pickAddress(addresses, selectedAddressId);
}

async function refreshFreight() {
  if (!checkoutItems.value.length) {
    freightAmount.value = null;
    freightFreeShipping.value = false;
    freightHint.value = '请选择结算商品';
    return;
  }
  if (!selectedAddress.value) {
    freightAmount.value = null;
    freightFreeShipping.value = false;
    freightHint.value = '按收货地址计算';
    return;
  }
  freightLoading.value = true;
  try {
    const summary = await calculateGroupedFreight(checkoutItems.value, selectedAddress.value);
    freightAmount.value = summary.amount;
    freightFreeShipping.value = summary.freeShipping;
    freightHint.value = summary.missingTemplateIds.length ? '运费模板不可用' : '按收货地址计算';
  } catch {
    freightAmount.value = null;
    freightFreeShipping.value = false;
    freightHint.value = '运费暂不可用';
  } finally {
    freightLoading.value = false;
  }
}

async function loadCoupons() {
  if (!ensureAuthenticated()) {
    availableCoupons.value = [];
    selectedCouponId.value = null;
    return;
  }
  try {
    availableCoupons.value = (await storefrontApi.listCoupons()).filter((item) => item.status === 'available');
  } catch {
    availableCoupons.value = [];
  }
}

function toggleCoupon(couponId: number) {
  if (selectedCouponId.value === couponId) {
    selectedCouponId.value = null;
    return;
  }
  selectedCouponId.value = couponId;
}

function chooseAddress() {
  if (!ensureAuthenticated()) return;
  setAddressReturnPath(getCurrentStorePagePath());
  uni.navigateTo({ url: '/pages/user/address/index?mode=select' });
}

function goBackCart() {
  openStorePath('/cart', { replace: true });
}

async function loadCheckoutData() {
  if (!ensureAuthenticated()) {
    loading.value = false;
    selectedAddress.value = null;
    return;
  }
  loading.value = true;
  try {
    checkoutIds.value = parseIds(currentPageOptions().ids);
    await cartStore.fetchCart();
    await loadCoupons();
    if (cartStore.items.length) {
      await syncSelectedAddress();
    } else {
      selectedAddress.value = null;
    }
  } finally {
    loading.value = false;
  }
}

async function submitOrder() {
  if (!ensureAuthenticated()) return;
  if (!checkoutItems.value.length) {
    uni.showToast({ title: '请选择结算商品', icon: 'none' });
    return;
  }
  if (!selectedAddress.value) {
    uni.showToast({ title: '请选择收货地址', icon: 'none' });
    chooseAddress();
    return;
  }
  if (submitting.value) return;
  submitting.value = true;
  try {
    const order = await storefrontApi.createOrder({
      address_id: selectedAddress.value.id,
      items: checkoutItems.value.map((item) => ({ product_id: item.product_id, sku_id: item.sku_id, quantity: item.quantity })),
      user_coupon_id: selectedCouponId.value,
    });
    uni.setStorageSync('last_order_id', order.id);
    openStorePath(`/order/detail?id=${order.id}`, { replace: true });
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '提交订单失败', icon: 'none' });
  } finally {
    submitting.value = false;
  }
}

onMounted(() => {
  checkoutIds.value = parseIds(currentPageOptions().ids);
  void loadCheckoutData();
});

onShow(() => {
  checkoutIds.value = parseIds(currentPageOptions().ids);
  void loadCheckoutData();
});

watch([freightWatchKey, () => selectedAddress.value?.id], () => {
  void refreshFreight();
});

watch([couponPreviewMap, recommendedCouponId], () => {
  if (selectedCouponId.value && couponPreviewMap.value[selectedCouponId.value]?.eligible) {
    return;
  }
  selectedCouponId.value = recommendedCouponId.value;
});
</script>

<style scoped lang="scss">
.schema-checkout-core { display: flex; flex-direction: column; gap: 20rpx; padding-bottom: 140rpx; }
.checkout-address, .checkout-card { padding: 24rpx 28rpx; }
.checkout-address { display: flex; align-items: center; gap: 16rpx; }
.checkout-address__label { flex-shrink: 0; font-size: 24rpx; color: #64748b; }
.checkout-address__value { flex: 1; min-width: 0; font-size: 24rpx; color: #1f2329; }
.checkout-address__arrow { color: #94a3b8; }
.section-title { font-size: 28rpx; font-weight: 800; color: #1f2329; }
.checkout-item { display: flex; gap: 16rpx; margin-top: 20rpx; }
.checkout-item__image { width: 132rpx; height: 132rpx; border-radius: 16rpx; background: #f8fafc; }
.checkout-item__body { flex: 1; min-width: 0; }
.checkout-item__title { font-size: 28rpx; font-weight: 800; color: #1f2329; }
.checkout-item__meta { margin-top: 8rpx; font-size: 22rpx; color: #64748b; }
.checkout-item__footer { margin-top: 14rpx; display: flex; align-items: center; justify-content: space-between; }
.checkout-item__qty { font-size: 22rpx; color: #64748b; }
.checkout-row { display: flex; align-items: center; justify-content: space-between; gap: 12rpx; margin-top: 16rpx; font-size: 24rpx; color: #475569; }
.checkout-row--total { color: #1f2329; font-weight: 700; }
.checkout-row__coupon-value { color: #ee0a24; font-weight: 700; }
.coupon-selector { margin-top: 16rpx; display: flex; flex-direction: column; gap: 12rpx; }
.coupon-selector__item { display: flex; align-items: center; justify-content: space-between; gap: 16rpx; padding: 20rpx 24rpx; border-radius: 20rpx; background: #fff7ed; border: 2rpx solid transparent; }
.coupon-selector__item.is-active { border-color: #fb923c; }
.coupon-selector__item.is-disabled { opacity: 0.72; }
.coupon-selector__title { flex: 1; min-width: 0; font-size: 24rpx; font-weight: 700; color: #1f2329; }
.coupon-selector__meta { flex: 1; min-width: 0; font-size: 22rpx; color: #64748b; }
.coupon-selector__tag { flex-shrink: 0; font-size: 22rpx; color: #ea580c; }
.checkout-bar { position: fixed; left: 24rpx; right: 24rpx; bottom: calc(24rpx + env(safe-area-inset-bottom)); padding: 20rpx 24rpx; border-radius: 28rpx; background: rgba(255,255,255,0.98); box-shadow: 0 -12rpx 40rpx rgba(15,23,42,0.08); display: flex; align-items: center; justify-content: space-between; gap: 16rpx; }
.checkout-bar__summary { min-width: 0; }
.summary-label { font-size: 22rpx; color: #64748b; }
.checkout-bar__button { min-width: 220rpx; text-align: center; }
.empty-card { padding: 40rpx 28rpx; display: flex; flex-direction: column; align-items: center; gap: 16rpx; text-align: center; }
.empty-card__title { font-size: 32rpx; font-weight: 800; color: #1f2329; }
.empty-card__desc { font-size: 24rpx; color: #64748b; line-height: 1.6; }
</style>
