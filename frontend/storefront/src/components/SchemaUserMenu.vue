<template>
  <view class="schema-user-menu" :style="nodeStyle" data-testid="schema-user-menu">
    <view class="yz-card user-hero">
      <image v-if="avatarUrl" class="user-hero__avatar" :src="avatarUrl" mode="aspectFill"></image>
      <view v-else class="user-hero__avatar user-hero__avatar--fallback">{{ initials }}</view>
      <view class="user-hero__body">
        <view class="user-hero__name">{{ authStore.profile?.username || '访客' }}</view>
        <view class="user-hero__sub">{{ authStore.loggedIn ? '欢迎回来，查看订单与权益' : '登录后同步订单、购物车与优惠券' }}</view>
      </view>
      <view class="yz-button-secondary user-hero__action" @tap="toggleLogin">{{ authStore.loggedIn ? '退出' : '登录' }}</view>
    </view>

    <view class="yz-card user-panel">
      <view class="panel-title">订单快捷入口</view>
      <view class="panel-grid">
        <view class="panel-grid__item" @tap="goOrders('pending_payment')"><text class="panel-grid__icon">付</text><text>待支付</text></view>
        <view class="panel-grid__item" @tap="goOrders('pending_shipment')"><text class="panel-grid__icon is-blue">发</text><text>待发货</text></view>
        <view class="panel-grid__item" @tap="goOrders('pending_receipt')"><text class="panel-grid__icon is-green">收</text><text>待收货</text></view>
        <view class="panel-grid__item" @tap="goOrders('pending_review')"><text class="panel-grid__icon is-amber">评</text><text>待评价</text></view>
        <view class="panel-grid__item" @tap="goAfterSales"><text class="panel-grid__icon is-gray">售</text><text>售后</text></view>
      </view>
    </view>

    <view class="user-stats">
      <view class="yz-card stat-card" @tap="goPointsMall">
        <view class="stat-card__label">当前积分</view>
        <view class="stat-card__value">{{ authStore.profile?.points || 0 }}</view>
      </view>
      <view class="yz-card stat-card" @tap="goCoupons">
        <view class="stat-card__label">可用优惠券</view>
        <view class="stat-card__value">{{ couponCount }}</view>
      </view>
      <view class="yz-card stat-card" @tap="goAddress">
        <view class="stat-card__label">收货地址</view>
        <view class="stat-card__value">{{ addressStore.addressCount }}</view>
      </view>
    </view>

    <view class="yz-card user-panel">
      <view class="panel-title">常用服务</view>
      <view class="menu-list">
        <view class="menu-item" @tap="goProfile"><text>个人资料</text><text>></text></view>
        <view class="menu-item" @tap="goPointsMall"><text>积分商城</text><text>></text></view>
        <view class="menu-item" @tap="goPointsRecords"><text>积分明细</text><text>></text></view>
        <view class="menu-item" @tap="goCoupons"><text>我的优惠券</text><text>></text></view>
        <view class="menu-item" @tap="goFavorites"><text>我的收藏</text><text>></text></view>
        <view class="menu-item" @tap="goAddress"><text>收货地址</text><text>></text></view>
        <view class="menu-item" @tap="goFeedback"><text>意见反馈</text><text>></text></view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { storefrontApi } from '../api';
import { useAddressStore } from '../stores/address';
import { useAuthStore } from '../stores/auth';
import { normalizeAssetUrl } from '../utils/http';
import type { BackendPageNode } from '../types';

const props = defineProps<{ node: BackendPageNode }>();
const authStore = useAuthStore();
const addressStore = useAddressStore();
const couponCount = ref(0);
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const initials = computed(() => (authStore.profile?.username || 'G').slice(0, 1).toUpperCase());
const avatarUrl = computed(() => normalizeAssetUrl(authStore.profile?.avatar_url || null));

async function loadData() {
  if (!authStore.loggedIn) {
    couponCount.value = 0;
    return;
  }
  try {
    await Promise.all([authStore.fetchProfile(), addressStore.fetchAddresses()]);
    const couponPayload = await storefrontApi.getCouponCount();
    couponCount.value = Number(couponPayload.available_coupon_count || 0);
  } catch {
    couponCount.value = 0;
  }
}

function open(url: string) {
  uni.navigateTo({ url });
}

function goOrders(status?: string) {
  const query = status ? `?status=${encodeURIComponent(status)}` : '';
  open(`/pages/order/list${query}`);
}

function goCoupons() {
  open('/pages/user/coupons');
}

function goPointsMall() {
  open('/pages/points/index');
}

function goPointsRecords() {
  open('/pages/user/points');
}

function goProfile() {
  open('/pages/user/profile');
}

function goFavorites() {
  open('/pages/user/favorites');
}

function goAddress() {
  open('/pages/user/address/index');
}

function goFeedback() {
  open('/pages/user/feedback');
}

function goAfterSales() {
  open('/pages/after-sale/list');
}

function toggleLogin() {
  if (authStore.loggedIn) {
    authStore.logout();
    couponCount.value = 0;
    return;
  }
  open('/pages/login/index');
}

onMounted(() => {
  void loadData();
});

onShow(() => {
  void loadData();
});
</script>

<style scoped lang="scss">
.schema-user-menu { display: flex; flex-direction: column; gap: 20rpx; }
.user-hero { display: flex; align-items: center; gap: 20rpx; padding: 28rpx; background: linear-gradient(135deg, #ff4d4f, #ee0a24); color: #ffffff; }
.user-hero__avatar { width: 120rpx; height: 120rpx; border-radius: 50%; background: rgba(255,255,255,0.18); }
.user-hero__avatar--fallback { display: flex; align-items: center; justify-content: center; font-size: 40rpx; font-weight: 800; }
.user-hero__body { flex: 1; min-width: 0; }
.user-hero__name { font-size: 34rpx; font-weight: 800; }
.user-hero__sub { margin-top: 8rpx; font-size: 22rpx; opacity: 0.92; line-height: 1.5; }
.user-hero__action { white-space: nowrap; }
.user-panel { padding: 24rpx; }
.panel-title { font-size: 28rpx; font-weight: 800; color: #1f2329; }
.panel-grid { margin-top: 20rpx; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12rpx; }
.panel-grid__item { display: flex; flex-direction: column; align-items: center; gap: 10rpx; font-size: 22rpx; color: #475569; }
.panel-grid__icon { width: 64rpx; height: 64rpx; border-radius: 18rpx; background: rgba(238, 10, 36, 0.12); color: #ee0a24; display: flex; align-items: center; justify-content: center; font-size: 28rpx; font-weight: 800; }
.panel-grid__icon.is-blue { background: rgba(59, 130, 246, 0.14); color: #2563eb; }
.panel-grid__icon.is-green { background: rgba(22, 163, 74, 0.14); color: #16a34a; }
.panel-grid__icon.is-amber { background: rgba(245, 158, 11, 0.16); color: #d97706; }
.panel-grid__icon.is-gray { background: rgba(100, 116, 139, 0.14); color: #475569; }
.user-stats { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16rpx; }
.stat-card { padding: 24rpx; }
.stat-card__label { font-size: 24rpx; color: #64748b; }
.stat-card__value { margin-top: 10rpx; font-size: 40rpx; font-weight: 900; color: #ee0a24; }
.menu-list { margin-top: 16rpx; display: flex; flex-direction: column; }
.menu-item { display: flex; align-items: center; justify-content: space-between; padding: 24rpx 0; border-bottom: 1px solid rgba(148, 163, 184, 0.14); font-size: 26rpx; color: #1f2329; }
.menu-item:last-child { border-bottom: none; padding-bottom: 0; }
</style>
