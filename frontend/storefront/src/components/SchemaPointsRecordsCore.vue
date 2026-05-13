<template>
  <view class="points-records-core">
    <view class="yz-card summary-card">
      <view class="summary-card__title">{{ titleText }}</view>
      <view class="summary-card__value">{{ authStore.profile?.points || 0 }}</view>
    </view>
    <view v-if="loading" class="yz-card state-card">积分记录加载中...</view>
    <view v-else-if="!records.length" class="yz-card state-card">
      <view class="state-card__title">{{ emptyText }}</view>
      <view class="state-card__desc">{{ emptyDescription }}</view>
    </view>
    <view v-else class="record-list">
      <view v-for="record in records" :key="record.id" class="yz-card record-card">
        <view class="record-card__head">
          <text class="record-card__title">{{ record.description || record.source }}</text>
          <text :class="['record-card__value', record.points_change >= 0 ? 'is-plus' : 'is-minus']">
            {{ record.points_change >= 0 ? '+' : '' }}{{ record.points_change }}
          </text>
        </view>
        <view class="record-card__meta">类型：{{ record.type }} ｜ 余额：{{ record.balance_after }}</view>
        <view class="record-card__meta">{{ formatTime(record.created_at) }}</view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onMounted } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { storefrontApi } from '../api';
import { useAuthStore } from '../stores/auth';
import type { BackendPageNode, PointsRecord } from '../types';
import { ensureAuthenticated } from '../utils/http';
import { navigateToLogin } from '../utils/navigation';

const props = defineProps<{ node: BackendPageNode }>();

const authStore = useAuthStore();
const loading = ref(false);
const records = ref<PointsRecord[]>([]);

const titleText = computed(() => String(props.node.props.title || '当前积分'));
const emptyText = computed(() => String(props.node.props.emptyText || '暂无积分记录'));
const emptyDescription = computed(() => String(props.node.props.emptyDescription || '下单赠分、积分兑换和后台调账记录会展示在这里。'));

function formatTime(value: string) {
  return String(value || '').replace('T', ' ').slice(0, 19);
}

async function loadData() {
  if (!ensureAuthenticated()) {
    navigateToLogin({ fallbackPath: '/pages/user/points' });
    return;
  }
  loading.value = true;
  try {
    await authStore.fetchProfile();
    records.value = (await storefrontApi.listPointsRecords()) || [];
  } catch (error) {
    records.value = [];
    uni.showToast({ title: error instanceof Error ? error.message : '积分记录加载失败', icon: 'none' });
  } finally {
    loading.value = false;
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
.points-records-core { display: flex; flex-direction: column; gap: 20rpx; }
.summary-card { padding: 28rpx; background: linear-gradient(135deg, #ee0a24, #ff7a45); color: #fff; }
.summary-card__title { font-size: 26rpx; }
.summary-card__value { margin-top: 10rpx; font-size: 46rpx; font-weight: 900; }
.state-card { padding: 40rpx 28rpx; text-align: center; color: #64748b; }
.state-card__title { font-size: 30rpx; font-weight: 800; color: #1f2329; }
.state-card__desc { margin-top: 10rpx; font-size: 22rpx; line-height: 1.6; }
.record-list { display: flex; flex-direction: column; gap: 16rpx; }
.record-card { padding: 24rpx; }
.record-card__head { display: flex; justify-content: space-between; gap: 16rpx; }
.record-card__title { flex: 1; min-width: 0; font-size: 28rpx; font-weight: 800; color: #1f2329; }
.record-card__value { font-size: 30rpx; font-weight: 900; }
.record-card__value.is-plus { color: #16a34a; }
.record-card__value.is-minus { color: #ee0a24; }
.record-card__meta { margin-top: 10rpx; font-size: 22rpx; color: #64748b; }
</style>
