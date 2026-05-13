<template>
  <!-- #ifdef H5 -->
  <VanSkeleton :loading="loading" :row="row" :title="title" :avatar="avatar" animate>
    <slot />
  </VanSkeleton>
  <!-- #endif -->

  <!-- #ifdef MP-WEIXIN -->
  <van-skeleton :loading="loading" :row="row" :title="title" :avatar="avatar">
    <slot />
  </van-skeleton>
  <!-- #endif -->
</template>

<script setup lang="ts">
// #ifdef H5
import { Skeleton as VanSkeleton } from 'vant';
import 'vant/es/skeleton/style';
// #endif

withDefaults(
  defineProps<{
    loading: boolean;
    row?: number;
    title?: boolean;
    avatar?: boolean;
  }>(),
  {
    row: 3,
    title: true,
    avatar: false,
  },
);
</script>
