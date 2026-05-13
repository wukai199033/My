<template>
  <!-- #ifdef H5 -->
  <VanSwipeCell :disabled="disabled">
    <slot />
    <template #right>
      <slot name="right" />
    </template>
  </VanSwipeCell>
  <!-- #endif -->

  <!-- #ifdef MP-WEIXIN -->
  <van-swipe-cell :disabled="disabled" :right-width="rightWidth">
    <slot />
    <view slot="right">
      <slot name="right" />
    </view>
  </van-swipe-cell>
  <!-- #endif -->
</template>

<script setup lang="ts">
// #ifdef H5
import { SwipeCell as VanSwipeCell } from 'vant';
import 'vant/es/swipe-cell/style';
// #endif

withDefaults(
  defineProps<{
    disabled?: boolean;
    rightWidth?: number;
  }>(),
  {
    disabled: false,
    rightWidth: 96,
  },
);
</script>
