<template>
  <view
    class="block-activity-floor-nav yz-card"
    :style="styleMap"
    :data-node-id="nodeId"
    :data-node-type="nodeType"
    data-testid="activity-floor-nav"
  >
    <view v-if="title" class="activity-floor-nav-title">{{ title }}</view>
    <scroll-view scroll-x class="activity-floor-nav-scroll" show-scrollbar="false">
      <view class="activity-floor-nav-list">
        <view
          v-for="(item, index) in items"
          :key="`${nodeId || 'floor-nav'}-${index}`"
          class="activity-floor-nav-item yz-tap"
          @tap="scrollToTarget(String(item.targetId || ''))"
        >
          <text class="activity-floor-nav-label">{{ item.label }}</text>
          <text v-if="item.subtitle" class="activity-floor-nav-subtitle">{{ item.subtitle }}</text>
        </view>
      </view>
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
type FloorNavItem = {
  label: string;
  targetId: string;
  subtitle?: string;
};

const props = withDefaults(
  defineProps<{
    title?: string;
    items?: FloorNavItem[];
    nodeId?: string;
    nodeType?: string;
    styleMap?: Record<string, string | number>;
  }>(),
  {
    title: '活动楼层',
    items: () => [],
    nodeId: '',
    nodeType: 'ActivityFloorNav',
    styleMap: undefined,
  },
);

function scrollToTarget(targetId: string) {
  if (!targetId) {
    return;
  }
  const query = uni.createSelectorQuery();
  let viewport: { scrollTop?: number } | null = null;
  let targetRect: { top?: number } | null = null;
  query.selectViewport().scrollOffset((result) => {
    viewport = result as { scrollTop?: number } | null;
  });
  query.select(`[data-node-id="${targetId}"]`).boundingClientRect((result) => {
    targetRect = result as { top?: number } | null;
  });
  query.exec((result) => {
    if (typeof targetRect?.top !== 'number') {
      return;
    }
    uni.pageScrollTo({
      scrollTop: Math.max(0, Number(viewport?.scrollTop || 0) + targetRect.top - 88),
      duration: 280,
    });
  });
}
</script>

<style scoped lang="scss">
.block-activity-floor-nav {
  padding: 20rpx;
}

.activity-floor-nav-title {
  font-size: 28rpx;
  font-weight: 700;
  color: #111827;
}

.activity-floor-nav-scroll {
  width: 100%;
  margin-top: 16rpx;
  white-space: nowrap;
}

.activity-floor-nav-list {
  display: inline-flex;
  gap: 12rpx;
  padding-right: 8rpx;
}

.activity-floor-nav-item {
  display: flex;
  min-width: 160rpx;
  flex-direction: column;
  gap: 4rpx;
  padding: 16rpx 20rpx;
  border-radius: 20rpx;
  background: linear-gradient(135deg, rgba(238, 10, 36, 0.08), rgba(255, 255, 255, 0.96));
  border: 2rpx solid rgba(238, 10, 36, 0.08);
}

.activity-floor-nav-label {
  font-size: 24rpx;
  font-weight: 700;
  color: #111827;
}

.activity-floor-nav-subtitle {
  font-size: 20rpx;
  color: #6b7280;
}
</style>
