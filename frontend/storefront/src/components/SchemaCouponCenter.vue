<template>
  <view class="schema-coupon-center" :style="nodeStyle" data-testid="schema-coupon-center">
    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="errorMessage" class="error-block compact">
      <view class="error-text">{{ errorMessage }}</view>
      <view class="error-actions">
        <view class="yz-button-secondary" @tap="loadCoupons">重试</view>
      </view>
    </view>
    <view v-else-if="!coupons.length" class="yz-card empty-card">
      <view class="empty-card__title">暂无可用优惠券</view>
      <view class="empty-card__desc">去首页或活动页看看是否有新的促销活动。</view>
      <view class="yz-button-primary" @tap="goHome">去首页</view>
    </view>
    <view v-else class="coupon-list">
      <view v-for="coupon in coupons" :key="coupon.id" class="yz-card coupon-item">
        <view class="coupon-item__left">
          <view class="coupon-item__amount">{{ money(coupon.template_value) }}</view>
          <view class="coupon-item__tip">满 {{ money(coupon.min_order_amount) }} 可用</view>
        </view>
        <view class="coupon-item__body">
          <view class="coupon-item__title">{{ coupon.template_name }}</view>
          <view class="coupon-item__meta">有效期至 {{ coupon.expires_at }}</view>
          <view class="coupon-item__status">{{ coupon.status === 'used' ? '已使用' : '可使用' }}</view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { storefrontApi } from '../api';
import type { BackendPageNode, UserCoupon } from '../types';
import { ensureAuthenticated, formatCurrency } from '../utils/http';
import { openStorePath } from '../utils/navigation';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const coupons = ref<UserCoupon[]>([]);
const loading = ref(false);
const errorMessage = ref('');

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function goHome() {
  openStorePath('/', { replace: true });
}

async function loadCoupons() {
  if (!ensureAuthenticated()) {
    coupons.value = [];
    errorMessage.value = '';
    loading.value = false;
    return;
  }
  loading.value = true;
  errorMessage.value = '';
  try {
    coupons.value = await storefrontApi.listCoupons();
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '优惠券加载失败';
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void loadCoupons();
});

onShow(() => {
  void loadCoupons();
});
</script>

<style scoped lang="scss">
.schema-coupon-center { display: flex; flex-direction: column; gap: 20rpx; }
.coupon-list { display: flex; flex-direction: column; gap: 16rpx; }
.coupon-item { display: flex; overflow: hidden; padding: 0; }
.coupon-item__left { width: 220rpx; padding: 28rpx 20rpx; background: linear-gradient(135deg, rgba(238, 10, 36, 0.12), rgba(238, 10, 36, 0.04)); border-right: 2rpx dashed rgba(15, 23, 42, 0.08); display: flex; flex-direction: column; align-items: center; justify-content: center; }
.coupon-item__amount { font-size: 38rpx; font-weight: 900; color: #ee0a24; }
.coupon-item__tip { margin-top: 10rpx; font-size: 22rpx; color: #64748b; text-align: center; }
.coupon-item__body { flex: 1; padding: 24rpx; display: flex; flex-direction: column; justify-content: center; gap: 10rpx; }
.coupon-item__title { font-size: 28rpx; font-weight: 800; color: #1f2329; }
.coupon-item__meta, .coupon-item__status { font-size: 22rpx; color: #64748b; }
.empty-card { padding: 40rpx 28rpx; display: flex; flex-direction: column; align-items: center; gap: 16rpx; text-align: center; }
.empty-card__title { font-size: 32rpx; font-weight: 800; color: #1f2329; }
.empty-card__desc { font-size: 24rpx; color: #64748b; line-height: 1.6; }
</style>
