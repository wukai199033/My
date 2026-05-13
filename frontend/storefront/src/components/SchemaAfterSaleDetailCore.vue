<template>
  <view class="schema-after-sale-detail" :style="nodeStyle" data-testid="schema-after-sale-detail">
    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="errorMessage" class="error-block compact">
      <view class="error-text">{{ errorMessage }}</view>
      <view class="error-actions">
        <view class="yz-button-secondary" @tap="reloadDetail">重试</view>
      </view>
    </view>
    <view v-else-if="detail" class="detail-stack">
      <view class="yz-card page-card">
        <view class="row-between">
          <view class="title" data-testid="after-sale-detail-no">{{ detail.after_sale_no }}</view>
          <view class="status-chip" data-testid="after-sale-detail-status">{{ statusLabel(detail.status) }}</view>
        </view>
        <view class="desc">{{ typeLabel(detail.type) }} / {{ detail.reason }}</view>
        <view class="desc">预计到账：{{ detail.estimated_refund_arrival_text || '以支付渠道到账为准' }}</view>
      </view>

      <view v-if="showTimeline" class="yz-card page-card">
        <view class="section-title">进度条</view>
        <view v-if="!detail.logs.length" class="empty-tip">暂无进度日志，售后状态更新后会展示在这里。</view>
        <view v-else class="timeline-list">
          <view v-for="item in detail.logs" :key="item.id" class="timeline-item">
            <view class="dot"></view>
            <view class="timeline-body">
              <view class="timeline-content">{{ item.content }}</view>
              <view class="timeline-time">{{ formatDateTime(item.created_at) }}</view>
            </view>
          </view>
        </view>
      </view>

      <view v-if="showLogistics" class="yz-card page-card">
        <view class="section-title">物流地图 / 轨迹</view>
        <view class="map-placeholder">地图能力预留，可接入腾讯地图或高德地图</view>
        <view v-if="!(detail.return_tracks || []).length" class="empty-tip">寄件后可查看退货物流进度。</view>
        <view v-for="track in detail.return_tracks || []" :key="`${track.time}-${track.status}`" class="track-row">
          <view class="track-status">{{ track.content }}</view>
          <view class="track-time">{{ formatDateTime(track.time) }}</view>
        </view>
      </view>

      <view v-if="showRefundSection" class="yz-card page-card">
        <view class="section-title">退款 / 补偿</view>
        <view class="desc">退款金额：{{ money(detail.refund_amount) }}</view>
        <view class="desc">补偿金额：{{ money(detail.compensation_amount) }}</view>
        <view v-if="!detail.refund_records.length" class="empty-tip">暂无退款记录，退款处理完成后会更新到账记录。</view>
        <view v-for="item in detail.refund_records" :key="item.id" class="track-row">
          <view class="track-status">{{ item.refund_no }} / {{ item.status }}</view>
          <view class="track-time">{{ item.refunded_at ? formatDateTime(item.refunded_at) : '处理中' }}</view>
        </view>
      </view>

      <view v-if="showAddress && formatOrderDeliveryAddress(detail.order)" class="yz-card page-card">
        <view class="section-title">收货地址</view>
        <view class="desc">{{ formatOrderDeliveryRecipient(detail.order) || '收货人未填写' }}</view>
        <view class="desc">{{ formatOrderDeliveryAddress(detail.order) }}</view>
      </view>

      <view v-if="showReturnAddress && detail.return_address_snapshot" class="yz-card page-card">
        <view class="section-title">退货地址</view>
        <view class="desc">{{ detail.return_address_snapshot.name || '退货仓' }}</view>
        <view class="desc">{{ detail.return_address_snapshot.contact }} {{ detail.return_address_snapshot.phone }}</view>
        <view class="desc">{{ detail.return_address_snapshot.address }}</view>
        <view class="desc">地址已加密存储，提交物流时会自动验签</view>
      </view>

      <view v-if="showActionBar" class="action-bar">
        <button
          v-if="canReturnShip"
          class="action-btn action-btn--primary"
          data-testid="after-sale-go-return-ship"
          @tap="goReturnShip"
        >
          去寄件
        </button>
        <button
          v-if="canCancel"
          class="action-btn action-btn--secondary"
          data-testid="after-sale-cancel"
          @tap="cancelCase"
        >
          取消售后
        </button>
        <button class="action-btn action-btn--secondary" data-testid="after-sale-add-evidence" @tap="addEvidence">
          追加凭证
        </button>
      </view>
    </view>
    <view v-else class="yz-card empty-card">
      <view class="empty-card__title">售后单不存在</view>
      <view class="empty-card__desc">请返回售后列表重新选择。</view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { storefrontApi } from '../api';
import type { AfterSaleDetail, AfterSaleStatus, AfterSaleType, BackendPageNode } from '../types';
import { buildOrderRealtimeWsUrl, ensureAuthenticated, formatCurrency, getAccessToken } from '../utils/http';
import { formatOrderDeliveryAddress, formatOrderDeliveryRecipient } from '../utils/order';
import { storeEncryptedReturnAddress } from '../utils/afterSaleSecure';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const loading = ref(false);
const detail = ref<AfterSaleDetail | null>(null);
const errorMessage = ref('');
const currentAfterSaleId = ref<number | null>(null);
const showTimeline = computed(() => props.node.props.showRefundTimeline !== false);
const showLogistics = computed(() => props.node.props.showLogisticsMap !== false);
const showRefundSection = computed(() => props.node.props.showRefundSection !== false);
const showAddress = computed(() => props.node.props.showAddress !== false);
const showReturnAddress = computed(() => props.node.props.showReturnAddress !== false);
const showActionBar = computed(() => props.node.props.showActionBar !== false);
const canReturnShip = computed(() => Boolean(detail.value && ['approved', 'wait_return'].includes(detail.value.status)));
const canCancel = computed(() => Boolean(detail.value && !['finished', 'closed', 'rejected'].includes(detail.value.status)));
let afterSaleSocket: UniApp.SocketTask | null = null;
let realtimeRefreshPending = false;

function currentPageOptions() {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1] as { options?: Record<string, string | undefined> } | undefined;
  return current?.options || {};
}

function resolveAfterSaleId() {
  const queryId = Number(currentPageOptions().id || 0);
  const fixedId = Number(props.node.props.afterSaleId || 0);
  return queryId || fixedId || 0;
}

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function formatDateTime(value?: string | null) {
  if (!value) {
    return '--';
  }
  return value.replace('T', ' ').slice(0, 19);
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

async function loadDetail(id: number) {
  currentAfterSaleId.value = id;
  if (!ensureAuthenticated()) {
    loading.value = false;
    detail.value = null;
    errorMessage.value = '';
    return;
  }
  loading.value = true;
  errorMessage.value = '';
  try {
    detail.value = await storefrontApi.getAfterSale(id);
    currentAfterSaleId.value = detail.value?.id || id;
    if (detail.value?.return_address_token) {
      storeEncryptedReturnAddress(id, {
        token: detail.value.return_address_token,
        snapshot: detail.value.return_address_snapshot,
      });
    }
    connectRealtime();
  } catch (error) {
    detail.value = null;
    errorMessage.value = error instanceof Error ? error.message : '售后详情加载失败';
  } finally {
    loading.value = false;
  }
}

function reloadDetail() {
  if (currentAfterSaleId.value) {
    void loadDetail(currentAfterSaleId.value);
  }
}

function disconnectRealtime() {
  if (!afterSaleSocket) {
    return;
  }
  try {
    afterSaleSocket.close({});
  } catch {
    // ignore close failures from already closed sockets
  }
  afterSaleSocket = null;
}

function scheduleRealtimeRefresh() {
  if (realtimeRefreshPending || !currentAfterSaleId.value) {
    return;
  }
  realtimeRefreshPending = true;
  void loadDetail(currentAfterSaleId.value).finally(() => {
    realtimeRefreshPending = false;
  });
}

function connectRealtime() {
  if (!currentAfterSaleId.value || afterSaleSocket || !getAccessToken()) {
    return;
  }
  afterSaleSocket = uni.connectSocket({
    url: buildOrderRealtimeWsUrl(getAccessToken()),
    complete: () => {},
  });
  afterSaleSocket.onMessage((event) => {
    try {
      const payload = JSON.parse(event.data as string) as {
        type?: string;
        after_sale_id?: number;
      };
      if (
        payload.type
        && payload.type.startsWith('after_sale.')
        && payload.type !== 'connected'
        && Number(payload.after_sale_id || 0) === currentAfterSaleId.value
      ) {
        scheduleRealtimeRefresh();
      }
    } catch {
      // ignore malformed realtime payloads
    }
  });
  afterSaleSocket.onClose(() => {
    afterSaleSocket = null;
  });
  afterSaleSocket.onError(() => {
    disconnectRealtime();
  });
}

function goReturnShip() {
  if (!detail.value) {
    return;
  }
  uni.navigateTo({ url: `/pages/after-sale/return-ship?id=${detail.value.id}` });
}

async function cancelCase() {
  if (!detail.value) {
    return;
  }
  await storefrontApi.cancelAfterSale(detail.value.id, '用户主动取消');
  uni.showToast({ title: '已取消', icon: 'none' });
  await loadDetail(detail.value.id);
}

async function addEvidence() {
  if (!detail.value) {
    return;
  }
  const chooseResult = await uni.chooseImage({ count: 1 });
  const imagePath = chooseResult.tempFilePaths?.[0];
  if (!imagePath) {
    return;
  }
  const upload = await storefrontApi.uploadAfterSaleImage(imagePath);
  await storefrontApi.uploadAfterSaleEvidence(detail.value.id, { type: 'image', url: upload.image_url });
  uni.showToast({ title: '凭证已上传', icon: 'none' });
  await loadDetail(detail.value.id);
}

onMounted(() => {
  const afterSaleId = resolveAfterSaleId();
  if (afterSaleId) {
    void loadDetail(afterSaleId);
  }
});

onShow(() => {
  const afterSaleId = resolveAfterSaleId();
  if (afterSaleId) {
    connectRealtime();
    void loadDetail(afterSaleId);
  }
});

onUnmounted(() => {
  disconnectRealtime();
});
</script>

<style scoped lang="scss">
.schema-after-sale-detail {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
  padding-bottom: 140rpx;
}
.detail-stack {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}
.page-card {
  padding: 24rpx;
}
.row-between {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16rpx;
}
.title {
  font-size: 30rpx;
  font-weight: 800;
  color: #1f2329;
}
.status-chip {
  padding: 10rpx 18rpx;
  border-radius: 999rpx;
  background: rgba(59, 130, 246, 0.14);
  color: #1d4ed8;
  font-size: 22rpx;
}
.desc,
.timeline-time,
.track-time {
  margin-top: 10rpx;
  font-size: 24rpx;
  color: #64748b;
}
.section-title {
  font-size: 28rpx;
  font-weight: 700;
  color: #1f2329;
  margin-bottom: 12rpx;
}
.timeline-list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}
.timeline-item {
  display: flex;
  gap: 16rpx;
}
.dot {
  width: 16rpx;
  height: 16rpx;
  margin-top: 12rpx;
  border-radius: 50%;
  background: var(--yz-primary);
}
.timeline-body {
  flex: 1;
}
.timeline-content,
.track-status {
  color: #1f2329;
  font-size: 24rpx;
}
.map-placeholder,
.empty-tip {
  padding: 24rpx;
  border-radius: 16rpx;
  background: #f7f8fa;
  color: #64748b;
  font-size: 24rpx;
  line-height: 1.7;
}
.track-row {
  padding: 16rpx 0;
  border-bottom: 1rpx solid rgba(0, 0, 0, 0.06);
}
.track-row:last-child {
  border-bottom: 0;
}
.action-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 16rpx 24rpx calc(16rpx + env(safe-area-inset-bottom));
  background: rgba(255, 255, 255, 0.96);
  display: flex;
  gap: 16rpx;
  box-shadow: 0 -8rpx 24rpx rgba(0, 0, 0, 0.08);
}
.action-btn {
  flex: 1;
  height: 84rpx;
  border-radius: 999rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28rpx;
  font-weight: 800;
}
.action-btn--primary {
  background: var(--yz-primary);
  color: #fff;
}
.action-btn--secondary {
  background: #fff;
  color: #111827;
  border: 2rpx solid rgba(0, 0, 0, 0.14);
}
.empty-card {
  padding: 40rpx 28rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16rpx;
  text-align: center;
}
.empty-card__title {
  font-size: 32rpx;
  font-weight: 800;
  color: #1f2329;
}
.empty-card__desc {
  font-size: 24rpx;
  color: #64748b;
  line-height: 1.6;
}
.error-block {
  padding: 20rpx;
  border-radius: 16rpx;
  background: #fef2f2;
}
.error-block.compact {
  margin-bottom: 16rpx;
}
.error-text {
  color: #dc2626;
  font-size: 22rpx;
  line-height: 1.5;
}
.error-actions {
  margin-top: 20rpx;
}
.yz-button-secondary {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 72rpx;
  padding: 0 24rpx;
  border-radius: 999rpx;
  border: 2rpx solid #d9d9d9;
  color: #4b5563;
  background: #ffffff;
}
</style>
