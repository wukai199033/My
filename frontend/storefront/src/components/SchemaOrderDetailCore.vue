<template>
  <view class="schema-order-detail" :style="nodeStyle" data-testid="schema-order-detail-core">
    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="errorMessage" class="error-block compact">
      <view class="error-text">{{ errorMessage }}</view>
      <view class="error-actions">
        <view class="yz-button-secondary" @tap="reloadOrder">重试</view>
      </view>
    </view>
    <view v-else-if="order" class="detail-stack">
      <view class="yz-card detail-card">
        <view class="detail-head">
          <view class="detail-head__no">{{ order.order_no }}</view>
          <view class="detail-head__badge">{{ statusLabel(order) }}</view>
        </view>
        <view class="detail-state">支付：{{ formatPaymentStatus(order.payment_status) }}</view>
        <view class="detail-state">配送：{{ formatShippingStatus(order.shipping_status) }}</view>
        <view v-if="statusHintText" class="detail-hint">{{ statusHintText }}</view>
      </view>

      <view class="yz-card detail-card">
        <view v-for="item in order.items" :key="item.id" class="item-line">
          <AppImage custom-class="item-line__image" :src="item.sku_image || fallbackImage" :cdn-width="240" :cdn-height="240" />
          <view class="item-line__body">
            <view class="item-line__title">{{ item.product_name }}</view>
            <view class="item-line__meta">{{ item.sku_specs?.map((spec) => spec.spec_value).join(' / ') || '默认规格' }}</view>
            <view class="item-line__foot">
              <text>x{{ item.quantity }}</text>
              <text class="yz-price">{{ money(item.subtotal) }}</text>
            </view>
          </view>
          <view class="item-line__actions">
            <view v-if="reviewTargetMap[item.id]" class="link-action" @tap.stop="goReview(item.product_id, reviewTargetMap[item.id].order_item_id)">去评价</view>
            <view v-if="canApplyAfterSale(item.id)" class="link-action link-action--light" @tap.stop="goAfterSaleApply(item.id)">申请售后</view>
          </view>
        </view>
      </view>

      <view class="yz-card detail-card">
        <view class="sum-row"><text>商品总额</text><text>{{ money(order.total_amount) }}</text></view>
        <view v-if="order.business_type === 'points_exchange'" class="sum-row">
          <text>兑换积分</text>
          <text>{{ order.points_amount || 0 }} 积分</text>
        </view>
        <view class="sum-row"><text>运费</text><text>{{ Number(order.freight_amount || 0) <= 0 ? '免运费' : money(order.freight_amount) }}</text></view>
        <view class="sum-row"><text>优惠金额</text><text>{{ money(order.discount_amount) }}</text></view>
        <view class="sum-row sum-row--total"><text>应付金额</text><text class="yz-price">{{ money(order.payable_amount) }}</text></view>
      </view>

      <view v-if="formatOrderDeliveryAddress(order)" class="yz-card detail-card">
        <view class="section-title">收货地址</view>
        <view class="address-text">{{ formatOrderDeliveryRecipient(order) || '收货人未填写' }}</view>
        <view class="address-text">{{ formatOrderDeliveryAddress(order) }}</view>
      </view>

      <view v-if="showTracking" class="yz-card detail-card">
        <view class="section-title">物流信息</view>
        <view class="detail-state">物流公司：{{ order.logistics_company?.name || '待确认' }}</view>
        <view class="detail-state">运单号：{{ order.tracking_number || '--' }}</view>
        <view v-if="tracking?.tracks?.length" class="tracking-list">
          <view v-for="track in tracking.tracks.slice(0, 3)" :key="`${track.time}-${track.content}`" class="tracking-item">
            <view class="tracking-item__title">{{ track.content }}</view>
            <view class="tracking-item__meta">{{ track.location || '物流节点更新中' }}</view>
            <view class="tracking-item__meta">{{ track.time }}</view>
          </view>
        </view>
      </view>

      <view v-if="order.payment_status === 'pending'" class="action-bar">
        <view class="yz-button-secondary action-bar__btn" @tap="cancelOrder">{{ cancellingOrder ? '取消中...' : '取消订单' }}</view>
        <view class="yz-button-primary action-bar__btn" @tap="payNow">立即支付</view>
      </view>
      <view v-else-if="canConfirmReceipt" class="action-bar">
        <view class="yz-button-secondary action-bar__btn" @tap="refreshTracking(true)">刷新物流</view>
        <view class="yz-button-primary action-bar__btn" @tap="confirmReceipt">{{ confirmingReceipt ? '处理中...' : '确认收货' }}</view>
      </view>
    </view>
    <view v-else class="yz-card empty-card">
      <view class="empty-card__title">订单不存在</view>
      <view class="empty-card__desc">请返回订单列表重新选择。</view>
      <view class="yz-button-primary" @tap="handleBack">返回列表</view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import AppImage from './AppImage.vue';
import { storefrontApi } from '../api';
import type { BackendPageNode, Order, OrderTrackingSnapshot, ReviewPermissionItem } from '../types';
import { DEFAULT_IMAGE_PLACEHOLDER, ensureAuthenticated, formatCurrency } from '../utils/http';
import {
  formatOrderDeliveryAddress,
  formatOrderDeliveryRecipient,
  formatPaymentStatus,
  formatShippingStatus,
  orderStatusHint,
  statusLabel,
} from '../utils/order';
import { startRealtimeOrderPayment } from '../utils/payment';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const loading = ref(true);
const order = ref<Order | null>(null);
const tracking = ref<OrderTrackingSnapshot | null>(null);
const errorMessage = ref('');
const reviewTargetMap = ref<Record<number, ReviewPermissionItem>>({});
const afterSaleEligibilityMap = ref<Record<number, boolean>>({});
const currentOrderId = ref<number | null>(null);
const confirmingReceipt = ref(false);
const cancellingOrder = ref(false);
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;

const showTracking = computed(() => Boolean(order.value?.tracking_number && order.value?.logistics_company));
const canConfirmReceipt = computed(() => Boolean(tracking.value?.can_confirm_receipt || order.value?.status === 'shipped'));
const statusHintText = computed(() => (order.value ? orderStatusHint(order.value) : ''));

function currentPageOptions() {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1] as { options?: Record<string, string | undefined> } | undefined;
  return current?.options || {};
}

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function canApplyAfterSale(orderItemId: number) {
  const baseEligible = ['paid', 'shipped', 'completed', 'refunded'].includes(order.value?.status || '') || ['success', 'refund'].includes(order.value?.payment_status || '');
  return baseEligible && Boolean(afterSaleEligibilityMap.value[orderItemId]);
}

async function loadOrder(id: number) {
  if (!ensureAuthenticated()) {
    loading.value = false;
    order.value = null;
    errorMessage.value = '';
    return;
  }
  loading.value = true;
  errorMessage.value = '';
  try {
    order.value = await storefrontApi.getOrder(id);
    if (order.value?.items?.length) {
      const permissionGroups = await Promise.all(
        order.value.items.map(async (item) => {
          try {
            return await storefrontApi.getReviewPermission(item.product_id);
          } catch {
            return { can_review: false, pending_items: [] };
          }
        }),
      );
      const nextMap: Record<number, ReviewPermissionItem> = {};
      const afterSaleMap: Record<number, boolean> = {};
      await Promise.all(
        order.value.items.map(async (item, index) => {
          const pendingItem = permissionGroups[index].pending_items.find((candidate) => candidate.order_id === order.value?.id && candidate.order_item_id === item.id);
          if (pendingItem) {
            nextMap[item.id] = pendingItem;
          }
          try {
            const meta = await storefrontApi.getAfterSaleMeta({ order_id: order.value?.id, order_item_id: item.id });
            afterSaleMap[item.id] = Boolean(meta.eligibility?.can_apply);
          } catch {
            afterSaleMap[item.id] = false;
          }
        }),
      );
      reviewTargetMap.value = nextMap;
      afterSaleEligibilityMap.value = afterSaleMap;
    }
    await refreshTracking(false);
  } catch (error) {
    order.value = null;
    errorMessage.value = error instanceof Error ? error.message : '订单加载失败';
  } finally {
    loading.value = false;
  }
}

async function refreshTracking(forceRefresh = false) {
  if (!order.value?.id || !showTracking.value) {
    tracking.value = null;
    return;
  }
  try {
    tracking.value = await storefrontApi.getOrderTracking(order.value.id, forceRefresh);
  } catch {
    tracking.value = null;
  }
}

function reloadOrder() {
  if (currentOrderId.value) {
    void loadOrder(currentOrderId.value);
  }
}

function goReview(productId: number, orderItemId: number) {
  uni.navigateTo({ url: `/pages/review/submit?product_id=${productId}&order_item_id=${orderItemId}` });
}

function goAfterSaleApply(orderItemId: number) {
  if (!order.value) return;
  uni.navigateTo({ url: `/pages/after-sale/apply?order_id=${order.value.id}&order_item_id=${orderItemId}` });
}

async function payNow() {
  if (!order.value) return;
  try {
    const payment = await startRealtimeOrderPayment(order.value.id);
    if (payment) {
      void loadOrder(order.value.id);
    }
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '发起支付失败', icon: 'none' });
  }
}

async function cancelOrder() {
  if (!order.value || cancellingOrder.value) return;
  cancellingOrder.value = true;
  try {
    order.value = await storefrontApi.cancelOrder(order.value.id);
    uni.showToast({ title: '订单已取消', icon: 'none' });
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '取消订单失败', icon: 'none' });
  } finally {
    cancellingOrder.value = false;
  }
}

async function confirmReceipt() {
  if (!order.value || confirmingReceipt.value) return;
  confirmingReceipt.value = true;
  try {
    order.value = await storefrontApi.confirmReceipt(order.value.id);
    uni.showToast({ title: '确认收货成功', icon: 'none' });
    await loadOrder(order.value.id);
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '确认收货失败', icon: 'none' });
  } finally {
    confirmingReceipt.value = false;
  }
}

function handleBack() {
  uni.navigateTo({ url: '/pages/order/list' });
}

onMounted(() => {
  currentOrderId.value = Number(currentPageOptions().id || 0) || null;
  if (currentOrderId.value) {
    void loadOrder(currentOrderId.value);
  } else {
    loading.value = false;
  }
});

onShow(() => {
  currentOrderId.value = Number(currentPageOptions().id || 0) || null;
  if (currentOrderId.value) {
    void loadOrder(currentOrderId.value);
  }
});
</script>

<style scoped lang="scss">
.schema-order-detail { display: flex; flex-direction: column; gap: 20rpx; padding-bottom: 120rpx; }
.detail-stack { display: flex; flex-direction: column; gap: 20rpx; }
.detail-card { padding: 24rpx; }
.detail-head { display: flex; align-items: center; justify-content: space-between; gap: 12rpx; }
.detail-head__no { font-size: 26rpx; font-weight: 800; color: #1f2329; }
.detail-head__badge { padding: 8rpx 16rpx; border-radius: 999rpx; background: rgba(238, 10, 36, 0.12); color: #ee0a24; font-size: 22rpx; font-weight: 700; }
.detail-state, .detail-hint { margin-top: 10rpx; font-size: 24rpx; color: #64748b; }
.item-line { display: flex; gap: 16rpx; }
.item-line + .item-line { margin-top: 18rpx; padding-top: 18rpx; border-top: 1px solid rgba(148, 163, 184, 0.14); }
.item-line__image { width: 132rpx; height: 132rpx; border-radius: 16rpx; background: #f8fafc; }
.item-line__body { flex: 1; min-width: 0; }
.item-line__title { font-size: 28rpx; font-weight: 800; color: #1f2329; line-height: 1.5; }
.item-line__meta { margin-top: 8rpx; font-size: 22rpx; color: #64748b; }
.item-line__foot { margin-top: 14rpx; display: flex; align-items: center; justify-content: space-between; gap: 12rpx; font-size: 22rpx; color: #64748b; }
.item-line__actions { display: flex; flex-direction: column; justify-content: center; gap: 10rpx; }
.link-action { color: #ee0a24; font-size: 22rpx; white-space: nowrap; }
.link-action--light { color: #2563eb; }
.sum-row { display: flex; align-items: center; justify-content: space-between; gap: 12rpx; font-size: 24rpx; color: #475569; }
.sum-row + .sum-row { margin-top: 14rpx; }
.sum-row--total { color: #1f2329; font-weight: 800; }
.section-title { font-size: 28rpx; font-weight: 800; color: #1f2329; }
.address-text { margin-top: 10rpx; font-size: 24rpx; color: #64748b; line-height: 1.6; }
.tracking-list { margin-top: 16rpx; display: flex; flex-direction: column; gap: 14rpx; }
.tracking-item__title { font-size: 24rpx; color: #1f2329; }
.tracking-item__meta { margin-top: 4rpx; font-size: 22rpx; color: #64748b; }
.action-bar { position: fixed; left: 24rpx; right: 24rpx; bottom: calc(24rpx + env(safe-area-inset-bottom)); display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16rpx; padding: 20rpx 24rpx; border-radius: 28rpx; background: rgba(255,255,255,0.98); box-shadow: 0 -12rpx 40rpx rgba(15,23,42,0.08); }
.action-bar__btn { text-align: center; }
.empty-card { padding: 40rpx 28rpx; display: flex; flex-direction: column; align-items: center; gap: 16rpx; text-align: center; }
.empty-card__title { font-size: 32rpx; font-weight: 800; color: #1f2329; }
.empty-card__desc { font-size: 24rpx; color: #64748b; line-height: 1.6; }
</style>
