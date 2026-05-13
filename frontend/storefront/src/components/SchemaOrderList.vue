<template>
  <view class="schema-order-list" :style="nodeStyle" data-testid="schema-order-list">
    <view class="status-tabs yz-card">
      <view v-for="item in tabs" :key="item.value" :class="['status-tab', status === item.value ? 'is-active' : '']" @tap="switchStatus(item.value)">
        {{ item.label }}
      </view>
    </view>
    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="!orders.length" class="yz-card empty-card">
      <view class="empty-card__title">暂无订单</view>
      <view class="empty-card__desc">登录后可查看下单、支付、收货与评价进度。</view>
      <view class="yz-button-primary" @tap="goHome">去首页</view>
    </view>
    <view v-else class="order-list">
      <view v-for="order in orders" :key="order.id" class="yz-card order-card" @tap="goDetail(order.id)">
        <view class="order-card__head">
          <text class="order-card__no">{{ order.order_no }}</text>
          <text class="order-card__status">{{ statusLabel(order) }}</text>
        </view>
        <view v-if="order.items.length" class="order-card__item">
          <AppImage custom-class="order-card__image" :src="order.items[0].sku_image || fallbackImage" :cdn-width="240" :cdn-height="240" />
          <view class="order-card__body">
            <view class="order-card__title">{{ order.items[0].product_name }}</view>
            <view class="order-card__sub">{{ order.items[0].sku_specs?.map((spec) => spec.spec_value).join(' / ') || '默认规格' }}</view>
            <view class="order-card__meta">
              <text>x{{ order.items[0].quantity }}</text>
              <text class="yz-price">{{ order.business_type === 'points_exchange' ? `${order.points_amount || 0} 积分${Number(order.cash_amount || 0) > 0 ? ` + ${money(order.cash_amount)}` : ''}` : money(order.items[0].subtotal) }}</text>
            </view>
          </view>
        </view>
        <view class="order-card__foot">
          <text>{{ order.items.length }} 件商品</text>
          <text class="yz-price">{{ order.business_type === 'points_exchange' ? `${order.points_amount || 0} 积分${Number(order.cash_amount || 0) > 0 ? ` + ${money(order.cash_amount)}` : ''}` : money(order.payable_amount) }}</text>
        </view>
      </view>
      <view v-if="orders.length < total" class="load-more">{{ loadingMore ? '加载中...' : '继续上滑加载更多' }}</view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onReachBottom, onShow } from '@dcloudio/uni-app';
import AppImage from './AppImage.vue';
import { storefrontApi } from '../api';
import type { BackendPageNode, Order } from '../types';
import { DEFAULT_IMAGE_PLACEHOLDER, ensureAuthenticated, formatCurrency } from '../utils/http';
import { navigateToLogin, openStorePath } from '../utils/navigation';
import { ORDER_FILTER_TABS, matchesOrderFilter, normalizeOrderFilter, statusLabel, type OrderFilterKey } from '../utils/order';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const tabs = ORDER_FILTER_TABS;
const orders = ref<Order[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = 10;
const loading = ref(false);
const loadingMore = ref(false);
const status = ref<OrderFilterKey>(normalizeOrderFilter(String(props.node.props.defaultStatus || '')));
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;

function money(value?: string | number | null) {
  return formatCurrency(value);
}

async function loadOrders(reset = true) {
  if (!ensureAuthenticated()) {
    orders.value = [];
    total.value = 0;
    return;
  }
  if (reset) {
    loading.value = true;
    page.value = 1;
  } else {
    loadingMore.value = true;
  }
  try {
    const payload = await storefrontApi.listOrders({
      status: status.value || undefined,
      page: page.value,
      page_size: pageSize,
      sort_by: 'created_at',
      sort_order: 'desc',
    });
    const nextItems = (payload.items || []).filter((order) => matchesOrderFilter(order, status.value));
    total.value = Number(payload.total || 0);
    orders.value = reset ? nextItems : [...orders.value, ...nextItems];
  } finally {
    loading.value = false;
    loadingMore.value = false;
  }
}

function switchStatus(value: OrderFilterKey) {
  status.value = value;
  void loadOrders(true);
}

function goHome() {
  openStorePath('/');
}

function goDetail(id: number) {
  openStorePath(`/order/detail?id=${id}`);
}

onMounted(() => {
  if (!ensureAuthenticated()) {
    navigateToLogin({ fallbackPath: '/pages/order/list' });
    return;
  }
  void loadOrders(true);
});

onShow(() => {
  void loadOrders(true);
});

onReachBottom(() => {
  if (loading.value || loadingMore.value || orders.value.length >= total.value) {
    return;
  }
  page.value += 1;
  void loadOrders(false);
});
</script>

<style scoped lang="scss">
.schema-order-list { display: flex; flex-direction: column; gap: 20rpx; }
.status-tabs { display: flex; padding: 8rpx; border-radius: 999rpx; overflow: hidden; }
.status-tab { flex: 1; text-align: center; padding: 16rpx 0; font-size: 22rpx; color: #64748b; font-weight: 700; border-radius: 999rpx; }
.status-tab.is-active { background: #ee0a24; color: #ffffff; }
.empty-card { padding: 40rpx 28rpx; display: flex; flex-direction: column; align-items: center; gap: 16rpx; text-align: center; }
.empty-card__title { font-size: 32rpx; font-weight: 800; color: #1f2329; }
.empty-card__desc { font-size: 24rpx; color: #64748b; line-height: 1.6; }
.order-list { display: flex; flex-direction: column; gap: 16rpx; }
.order-card { padding: 24rpx; }
.order-card__head, .order-card__foot { display: flex; align-items: center; justify-content: space-between; gap: 12rpx; }
.order-card__no { font-size: 24rpx; font-weight: 800; color: #1f2329; }
.order-card__status { font-size: 22rpx; color: #ee0a24; font-weight: 700; }
.order-card__item { margin-top: 18rpx; display: flex; gap: 16rpx; }
.order-card__image { width: 150rpx; height: 150rpx; border-radius: 18rpx; background: #f8fafc; }
.order-card__body { flex: 1; min-width: 0; }
.order-card__title { font-size: 28rpx; font-weight: 800; color: #1f2329; line-height: 1.5; }
.order-card__sub { margin-top: 8rpx; font-size: 22rpx; color: #64748b; }
.order-card__meta { margin-top: 16rpx; display: flex; align-items: center; justify-content: space-between; font-size: 22rpx; color: #64748b; }
.order-card__foot { margin-top: 18rpx; font-size: 22rpx; color: #64748b; }
.load-more { text-align: center; font-size: 22rpx; color: #94a3b8; padding-bottom: 12rpx; }
</style>
