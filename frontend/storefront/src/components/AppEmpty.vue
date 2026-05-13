<template>
  <view class="yz-state-block" :class="[`is-${variant}`, compact ? 'is-compact' : '']">
    <view class="yz-state-block__illus"></view>
    <view class="yz-state-block__title">{{ title }}</view>
    <view v-if="description" class="yz-state-block__desc">{{ description }}</view>
    <button v-if="actionText" class="yz-button-primary yz-tap yz-state-block__action" @tap="$emit('action')">
      {{ actionText }}
    </button>
  </view>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    title?: string;
    description?: string;
    actionText?: string;
    variant?: 'empty' | 'error';
    compact?: boolean;
  }>(),
  {
    title: '暂无内容',
    description: '',
    actionText: '',
    variant: 'empty',
    compact: false,
  },
);

defineEmits<{
  (event: 'action'): void;
}>();
</script>
