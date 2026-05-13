<template>
  <scroll-view scroll-y class="points-record-page">
    <view class="yz-card summary-card">
      <view class="summary-card__title">当前积分</view>
      <view class="summary-card__value">{{ authStore.profile?.points || 0 }}</view>
    </view>
    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="!records.length" class="yz-card empty-card">
      <view class="empty-card__title">暂无积分记录</view>
      <view class="empty-card__desc">下单赠分、积分兑换和后台调账记录会展示在这里。</view>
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
  </scroll-view>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { onLoad, onShow } from '@dcloudio/uni-app';
import { storefrontApi } from '../../api';
import { useAuthStore } from '../../stores/auth';
import type { PointsRecord } from '../../types';
import { ensureAuthenticated } from '../../utils/http';
import { navigateToLogin } from '../../utils/navigation';

const authStore = useAuthStore();
const loading = ref(false);
const records = ref<PointsRecord[]>([]);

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
    const [profile, recordPayload] = await Promise.all([authStore.fetchProfile(), storefrontApi.listPointsRecords()]);
    if (profile) {
      authStore.persistProfile(profile);
    }
    records.value = recordPayload || [];
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '积分记录加载失败', icon: 'none' });
    records.value = [];
  } finally {
    loading.value = false;
  }
}

onLoad(() => {
  void loadData();
});

onShow(() => {
  void loadData();
});
</script>

<style scoped lang="scss">
.points-record-page { min-height: 100vh; background: #f5f7fb; padding: 24rpx; box-sizing: border-box; }
.summary-card { padding: 28rpx; background: linear-gradient(135deg, #ee0a24, #ff7a45); color: #fff; }
.summary-card__title { font-size: 26rpx; }
.summary-card__value { margin-top: 10rpx; font-size: 46rpx; font-weight: 900; }
.record-list { margin-top: 20rpx; display: flex; flex-direction: column; gap: 16rpx; }
.record-card { padding: 24rpx; }
.record-card__head { display: flex; justify-content: space-between; gap: 16rpx; }
.record-card__title { flex: 1; min-width: 0; font-size: 28rpx; font-weight: 800; color: #1f2329; }
.record-card__value { font-size: 30rpx; font-weight: 900; }
.record-card__value.is-plus { color: #16a34a; }
.record-card__value.is-minus { color: #ee0a24; }
.record-card__meta { margin-top: 10rpx; font-size: 22rpx; color: #64748b; }
.empty-card { margin-top: 20rpx; padding: 40rpx 28rpx; text-align: center; }
.empty-card__title { font-size: 30rpx; font-weight: 800; color: #1f2329; }
.empty-card__desc { margin-top: 10rpx; font-size: 22rpx; color: #64748b; line-height: 1.6; }
</style>
