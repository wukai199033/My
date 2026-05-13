<template>
  <view class="schema-after-sale-list" :style="nodeStyle" data-testid="schema-after-sale-list">
    <view class="filter-row">
      <view v-for="item in tabs" :key="String(item.value)" :class="['filter-chip', status === item.value ? 'is-active' : '']" @tap="switchStatus(item.value)">
        {{ item.label }}
      </view>
    </view>
    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="!items.length" class="yz-card empty-card">
      <view class="empty-card__title">暂无售后记录</view>
      <view class="empty-card__desc">下单后可在订单详情或个人中心发起售后申请。</view>
      <view class="yz-button-primary" @tap="openOrderList">去订单列表</view>
    </view>
    <view v-else class="list-stack">
      <view v-for="item in items" :key="item.id" class="yz-card list-item" @tap="openDetail(item.id)">
        <view class="row-between">
          <view class="case-no">{{ item.after_sale_no }}</view>
          <view class="status-chip" :class="`is-${item.status}`">{{ statusLabel(item.status) }}</view>
        </view>
        <view class="product-row">
          <image v-if="item.sku_image" :src="item.sku_image" class="thumb" mode="aspectFill"></image>
          <view class="product-main">
            <view class="product-name">{{ item.product_name || '售后商品' }}</view>
            <view class="product-meta">{{ typeLabel(item.type) }} / {{ item.reason }}</view>
            <view class="product-meta">退款金额：{{ money(item.refund_amount) }}</view>
          </view>
        </view>
        <view class="row-between foot-note">
          <text>{{ item.order_no }}</text>
          <text>{{ formatTime(item.created_at) }}</text>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow, onUnload } from '@dcloudio/uni-app';
import { storefrontApi } from '../api';
import type { AfterSaleListItem, AfterSaleStatus, AfterSaleType, BackendPageNode } from '../types';
import { buildOrderRealtimeWsUrl, ensureAuthenticated, formatCurrency, getAccessToken } from '../utils/http';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const tabs: Array<{ label: string; value?: AfterSaleStatus }> = [
  { label: '全部', value: undefined },
  { label: '待审核', value: 'applied' },
  { label: '待退货', value: 'wait_return' },
  { label: '处理中', value: 'checking' },
  { label: '已完成', value: 'finished' },
];

const loading = ref(false);
const items = ref<AfterSaleListItem[]>([]);
const status = ref<AfterSaleStatus | undefined>();
let afterSaleSocket: UniApp.SocketTask | null = null;

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function formatTime(value: string) {
  return value.replace('T', ' ').slice(0, 16);
}

function statusLabel(value: AfterSaleStatus) {
  const map: Record<AfterSaleStatus, string> = {
    applied: '待审核',
    approved: '已通过',
    wait_return: '待退货',
    returned: '已寄回',
    checking: '质检中',
    finished: '已完成',
    rejected: '已拒绝',
    closed: '已关闭',
  };
  return map[value];
}

function typeLabel(value: AfterSaleType) {
  const map: Record<AfterSaleType, string> = {
    refund_only: '仅退款',
    return_refund: '退货退款',
    exchange: '换货',
    reship: '补发',
    repair: '维修',
    price_guarantee: '价保',
    compensation: '补偿',
  };
  return map[value];
}

async function loadData() {
  if (!ensureAuthenticated()) {
    items.value = [];
    loading.value = false;
    return;
  }
  loading.value = true;
  try {
    const result = await storefrontApi.listAfterSales({ page: 1, page_size: 20, status: status.value });
    items.value = result.items || [];
  } finally {
    loading.value = false;
  }
}

function disconnectRealtime() {
  if (!afterSaleSocket) return;
  try {
    afterSaleSocket.close({});
  } catch {
    // ignore close failures
  }
  afterSaleSocket = null;
}

function connectRealtime() {
  if (afterSaleSocket || !getAccessToken()) return;
  afterSaleSocket = uni.connectSocket({ url: buildOrderRealtimeWsUrl(getAccessToken()), complete: () => {} });
  afterSaleSocket.onMessage((event) => {
    try {
      const payload = JSON.parse(event.data as string) as { type?: string };
      if (payload.type && payload.type.startsWith('after_sale.') && payload.type !== 'connected') {
        void loadData();
      }
    } catch {
      // ignore malformed payload
    }
  });
  afterSaleSocket.onClose(() => {
    afterSaleSocket = null;
  });
  afterSaleSocket.onError(() => {
    disconnectRealtime();
  });
}

function switchStatus(next?: AfterSaleStatus) {
  status.value = next;
  void loadData();
}

function openDetail(id: number) {
  uni.navigateTo({ url: `/pages/after-sale/detail?id=${id}` });
}

function openOrderList() {
  uni.navigateTo({ url: '/pages/order/list' });
}

onMounted(() => {
  connectRealtime();
  void loadData();
});

onShow(() => {
  connectRealtime();
  void loadData();
});

onUnload(() => {
  disconnectRealtime();
});
</script>

<style scoped lang="scss">
.schema-after-sale-list { display: flex; flex-direction: column; gap: 20rpx; }
.filter-row { display: flex; gap: 12rpx; overflow-x: auto; white-space: nowrap; }
.filter-chip { flex-shrink: 0; padding: 16rpx 24rpx; border-radius: 999rpx; background: rgba(255,255,255,0.96); color: #334155; font-size: 24rpx; box-shadow: 0 6rpx 16rpx rgba(15,23,42,0.04); }
.filter-chip.is-active { background: linear-gradient(135deg, #ff6b6b, #ee0a24); color: #ffffff; font-weight: 700; }
.list-stack { display: flex; flex-direction: column; gap: 16rpx; }
.list-item { padding: 24rpx; }
.row-between { display: flex; align-items: center; justify-content: space-between; gap: 16rpx; }
.case-no { font-size: 26rpx; font-weight: 800; color: #1f2329; }
.status-chip { padding: 8rpx 16rpx; border-radius: 999rpx; font-size: 22rpx; background: rgba(15,23,42,0.08); color: #475569; }
.status-chip.is-applied, .status-chip.is-wait_return { background: rgba(250, 140, 22, 0.16); color: #d46b08; }
.status-chip.is-approved, .status-chip.is-returned, .status-chip.is-checking { background: rgba(59, 130, 246, 0.14); color: #1d4ed8; }
.status-chip.is-finished { background: rgba(34, 197, 94, 0.14); color: #15803d; }
.product-row { display: flex; gap: 16rpx; margin-top: 16rpx; }
.thumb { width: 132rpx; height: 132rpx; border-radius: 16rpx; background: #f5f5f5; }
.product-main { flex: 1; min-width: 0; }
.product-name { font-size: 28rpx; font-weight: 800; color: #1f2329; }
.product-meta { margin-top: 8rpx; font-size: 24rpx; color: #64748b; }
.foot-note { margin-top: 16rpx; color: #94a3b8; font-size: 22rpx; }
.empty-card { padding: 40rpx 28rpx; display: flex; flex-direction: column; align-items: center; gap: 16rpx; text-align: center; }
.empty-card__title { font-size: 32rpx; font-weight: 800; color: #1f2329; }
.empty-card__desc { font-size: 24rpx; color: #64748b; line-height: 1.6; }
</style>
