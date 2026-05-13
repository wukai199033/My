<template>
  <view class="schema-cart-list" :style="nodeStyle" data-testid="schema-cart-list">
    <view v-if="cartStore.loading" class="yz-skeleton"></view>
    <view v-else-if="!cartStore.items.length" class="yz-card cart-empty">
      <view class="cart-empty__title">购物车还是空的</view>
      <view class="cart-empty__desc">去首页或活动页挑几件喜欢的商品吧。</view>
      <view class="yz-button-primary" @tap="goShopping">去逛逛</view>
    </view>
    <template v-else>
      <view class="cart-list">
        <view v-for="item in cartStore.items" :key="item.id" class="yz-card cart-item">
          <AppCheckbox :model-value="selectedIds.includes(item.id)" @update:model-value="toggleSelect(item.id)" />
          <AppImage custom-class="cart-item__image" :src="item.cover_image || item.sku_image || fallbackImage" :cdn-width="240" :cdn-height="240" />
          <view class="cart-item__body">
            <view class="cart-item__title">{{ item.product_name }}</view>
            <view class="cart-item__spec">{{ item.specs.map((spec) => spec.spec_value).join(' / ') || '默认规格' }}</view>
            <view class="cart-item__foot">
              <text class="yz-price">{{ money(item.price) }}</text>
              <AppStepper :model-value="item.quantity" :min="1" :max="Math.max(1, item.stock || 1)" @update:model-value="updateQty(item.id, $event)" />
            </view>
            <view class="cart-item__actions">
              <view class="link-action" @tap="removeItem(item.id)">删除</view>
            </view>
          </view>
        </view>
      </view>

      <view class="yz-card cart-summary">
        <view class="cart-summary__row">
          <view class="cart-summary__toggle" @tap="toggleAll">{{ allSelected ? '取消全选' : '全选' }}</view>
          <view class="cart-summary__meta">已选 {{ selectedIds.length }} 件</view>
        </view>
        <view class="cart-summary__row">
          <text>合计</text>
          <text class="yz-price">{{ money(selectedTotal) }}</text>
        </view>
        <view class="yz-button-primary" :class="{ 'is-disabled': !selectedIds.length }" @tap="goCheckout">{{ submitText }}</view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import AppImage from './AppImage.vue';
import AppCheckbox from './vant/AppCheckbox.vue';
import AppStepper from './vant/AppStepper.vue';
import { useCartStore } from '../stores/cart';
import { DEFAULT_IMAGE_PLACEHOLDER, ensureAuthenticated, formatCurrency } from '../utils/http';
import { navigateToLogin, openStorePath } from '../utils/navigation';
import type { BackendPageNode } from '../types';

const props = defineProps<{ node: BackendPageNode }>();
const cartStore = useCartStore();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const selectedIds = ref<number[]>([]);
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;
const selectedTotal = computed(() =>
  cartStore.items
    .filter((item) => selectedIds.value.includes(item.id))
    .reduce((sum, item) => sum + Number(item.price) * item.quantity, 0),
);
const allSelected = computed(() => cartStore.items.length > 0 && selectedIds.value.length === cartStore.items.length);
const submitText = computed(() => String(props.node.props.submitText || '去结算'));

function money(value?: string | number | null) {
  return formatCurrency(value);
}

async function syncCart() {
  if (!ensureAuthenticated()) {
    return;
  }
  await cartStore.fetchCart();
  selectedIds.value = cartStore.items.map((item) => item.id);
}

function toggleSelect(id: number) {
  selectedIds.value = selectedIds.value.includes(id) ? selectedIds.value.filter((item) => item !== id) : [...selectedIds.value, id];
}

function toggleAll() {
  selectedIds.value = allSelected.value ? [] : cartStore.items.map((item) => item.id);
}

async function updateQty(id: number, quantity: number) {
  await cartStore.updateQuantity(id, quantity);
}

async function removeItem(id: number) {
  await cartStore.removeItem(id);
  selectedIds.value = selectedIds.value.filter((item) => item !== id);
}

function goShopping() {
  openStorePath('/');
}

function goCheckout() {
  if (!ensureAuthenticated()) {
    navigateToLogin({ fallbackPath: '/pages/cart/index' });
    return;
  }
  if (!selectedIds.value.length) {
    uni.showToast({ title: '请先选择商品', icon: 'none' });
    return;
  }
  openStorePath(`/order/checkout?ids=${selectedIds.value.join(',')}`);
}

onMounted(() => {
  void syncCart();
});

onShow(() => {
  void syncCart();
});
</script>

<style scoped lang="scss">
.schema-cart-list { display: flex; flex-direction: column; gap: 20rpx; }
.cart-empty { padding: 40rpx 28rpx; display: flex; flex-direction: column; gap: 16rpx; align-items: center; text-align: center; }
.cart-empty__title { font-size: 32rpx; font-weight: 800; color: #1f2329; }
.cart-empty__desc { font-size: 24rpx; color: #64748b; line-height: 1.6; }
.cart-list { display: flex; flex-direction: column; gap: 16rpx; }
.cart-item { display: flex; align-items: center; gap: 16rpx; padding: 20rpx; }
.cart-item__image { width: 160rpx; height: 160rpx; border-radius: 20rpx; background: #f8fafc; }
.cart-item__body { flex: 1; min-width: 0; }
.cart-item__title { font-size: 28rpx; font-weight: 800; color: #1f2329; line-height: 1.5; }
.cart-item__spec { margin-top: 10rpx; font-size: 22rpx; color: #64748b; }
.cart-item__foot { margin-top: 16rpx; display: flex; align-items: center; justify-content: space-between; gap: 12rpx; }
.cart-item__actions { margin-top: 12rpx; display: flex; justify-content: flex-end; }
.link-action { color: #ee0a24; font-size: 22rpx; }
.cart-summary { padding: 24rpx; display: flex; flex-direction: column; gap: 16rpx; }
.cart-summary__row { display: flex; align-items: center; justify-content: space-between; gap: 12rpx; }
.cart-summary__toggle, .cart-summary__meta { font-size: 24rpx; color: #475569; }
</style>
