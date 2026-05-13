<template>
  <view class="list-skeleton" :class="[`is-${variant}`]">
    <view v-for="item in items" :key="`${variant}-${item}`" class="list-skeleton__card yz-card">
      <template v-if="variant === 'order'">
        <view class="list-skeleton__row between">
          <view class="yz-skeleton-line short"></view>
          <view class="yz-skeleton-line mini"></view>
        </view>
        <view class="list-skeleton__media-row">
          <view class="yz-skeleton-image"></view>
          <view class="list-skeleton__content">
            <view class="yz-skeleton-line"></view>
            <view class="yz-skeleton-line short"></view>
            <view class="yz-skeleton-line short"></view>
          </view>
        </view>
        <view class="list-skeleton__row between footer">
          <view class="yz-skeleton-line short"></view>
          <view class="list-skeleton__button-row">
            <view class="yz-skeleton-line mini"></view>
            <view class="yz-skeleton-line mini"></view>
          </view>
        </view>
      </template>

      <template v-else-if="variant === 'product'">
        <view class="yz-skeleton-image square"></view>
        <view class="list-skeleton__content compact">
          <view class="yz-skeleton-line"></view>
          <view class="yz-skeleton-line short"></view>
          <view class="list-skeleton__row between footer">
            <view class="yz-skeleton-line short"></view>
            <view class="yz-skeleton-line mini"></view>
          </view>
        </view>
      </template>

      <template v-else-if="variant === 'after-sale'">
        <view class="list-skeleton__row between">
          <view class="yz-skeleton-line short"></view>
          <view class="yz-skeleton-line mini"></view>
        </view>
        <view class="list-skeleton__media-row">
          <view class="yz-skeleton-image small"></view>
          <view class="list-skeleton__content">
            <view class="yz-skeleton-line"></view>
            <view class="yz-skeleton-line short"></view>
            <view class="yz-skeleton-line short"></view>
          </view>
        </view>
        <view class="yz-skeleton-line"></view>
      </template>

      <template v-else>
        <view class="yz-skeleton-line"></view>
        <view class="yz-skeleton-line short"></view>
        <view class="yz-skeleton-line short"></view>
      </template>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue';

const props = withDefaults(
  defineProps<{
    variant?: 'order' | 'product' | 'after-sale' | 'simple';
    count?: number;
  }>(),
  {
    variant: 'simple',
    count: 3,
  },
);

const items = computed(() => Array.from({ length: props.count }, (_, index) => index + 1));
</script>

<style scoped lang="scss">
.list-skeleton {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}

.list-skeleton.is-product {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.list-skeleton__card {
  padding: 24rpx;
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.list-skeleton__row {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.list-skeleton__row.between {
  justify-content: space-between;
}

.list-skeleton__row.footer {
  margin-top: 6rpx;
}

.list-skeleton__media-row {
  display: flex;
  gap: 16rpx;
}

.list-skeleton__content {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}

.list-skeleton__content.compact {
  gap: 10rpx;
}

.list-skeleton__button-row {
  display: flex;
  gap: 10rpx;
}

.yz-skeleton-image.square {
  width: 100%;
  height: 280rpx;
}

.yz-skeleton-line.mini {
  width: 120rpx;
}
</style>
