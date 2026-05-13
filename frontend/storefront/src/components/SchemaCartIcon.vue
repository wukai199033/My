<template>
  <view class="schema-cart-icon yz-tap" :style="nodeStyle" @tap="goCart">
    <text class="schema-cart-icon__emoji">🛒</text>
    <text v-if="cartStore.count" class="schema-cart-icon__badge">{{ badgeText }}</text>
    <text v-if="showLabel" class="schema-cart-icon__label">{{ labelText }}</text>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import type { BackendPageNode } from '../types';
import { useCartStore } from '../stores/cart';
import { openStorePath } from '../utils/navigation';

const props = defineProps<{ node: BackendPageNode }>();
const cartStore = useCartStore();

const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const showLabel = computed(() => props.node.props.showLabel !== false);
const labelText = computed(() => String(props.node.props.label || '购物车'));
const badgeText = computed(() => {
  const count = Number(cartStore.count || 0);
  return count > 99 ? '99+' : String(count);
});

async function syncCart() {
  try {
    await cartStore.fetchCart();
  } catch {
    // Ignore cart preload failures in icon mode.
  }
}

function goCart() {
  openStorePath('/cart');
}

onMounted(() => {
  void syncCart();
});

onShow(() => {
  void syncCart();
});
</script>

<style scoped lang="scss">
.schema-cart-icon {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 10rpx;
  padding: 18rpx 24rpx;
  border-radius: 999rpx;
  background: #ffffff;
  box-shadow: 0 10rpx 24rpx rgba(15, 23, 42, 0.08);
}
.schema-cart-icon__emoji { font-size: 34rpx; line-height: 1; }
.schema-cart-icon__label { font-size: 24rpx; font-weight: 700; color: #1f2329; }
.schema-cart-icon__badge {
  min-width: 36rpx;
  height: 36rpx;
  padding: 0 10rpx;
  border-radius: 999rpx;
  background: #ee0a24;
  color: #ffffff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 20rpx;
  font-weight: 800;
}
</style>
