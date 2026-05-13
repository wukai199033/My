<!--
美化点：
1) 点赞动效升级为“心形放大 1.2 倍再回弹 + 颜色变化”，贴近电商交互手感。
2) 轻量胶囊底与主题红/浅红态统一。
-->
<template>
  <view
    :class="['like-button', likedState ? 'is-liked' : '', animating ? 'is-animating' : '']"
    data-testid="like-button-widget"
    :data-target-type="targetType"
    :data-target-id="resolvedTargetId || ''"
    @tap="toggleLike"
  >
    <text class="like-icon">{{ iconText }}</text>
    <text v-if="showCountState" class="like-count">{{ countState }}</text>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { storefrontApi } from '../api';
import { resolveDynamicTargetId } from '../composables/schemaRuntime';

const props = defineProps<{
  targetType?: 'review' | 'product' | 'post';
  targetId?: number;
  liked?: boolean;
  count?: number;
  icon?: 'heart' | 'thumb';
  showCount?: boolean;
  initialLiked?: boolean;
}>();

const emit = defineEmits<{
  (event: 'change', payload: { liked: boolean; like_count: number }): void;
}>();

const likedState = ref(Boolean(props.liked ?? props.initialLiked));
const countState = ref(Number(props.count || 0));
const loading = ref(false);
const animating = ref(false);
const iconText = computed(() => {
  if (props.icon === 'thumb') {
    return likedState.value ? '👍' : '👍🏻';
  }
  return likedState.value ? '♥' : '♡';
});
const showCountState = computed(() => props.showCount !== false);
const targetType = computed(() => props.targetType || 'review');
const resolvedTargetId = computed(() => resolveDynamicTargetId(Number(props.targetId || 0) || null));

watch(() => props.liked, (value) => {
  likedState.value = Boolean(value ?? props.initialLiked);
});

watch(() => props.count, (value) => {
  countState.value = Number(value || 0);
});

async function toggleLike() {
  if (loading.value) {
    return;
  }
  if (targetType.value !== 'review' || !resolvedTargetId.value) {
    uni.showToast({ title: '当前点赞目标不可用', icon: 'none' });
    return;
  }
  loading.value = true;
  try {
    const payload = await storefrontApi.toggleReviewLike(resolvedTargetId.value);
    likedState.value = payload.liked;
    countState.value = payload.like_count;
    animating.value = true;
    emit('change', payload);
    setTimeout(() => {
      animating.value = false;
    }, 220);
  } catch (error) {
    const message = error instanceof Error ? error.message : '点赞失败';
    uni.showToast({ title: message, icon: 'none' });
  } finally {
    loading.value = false;
  }
}
</script>

<style scoped lang="scss">
.like-button {
  display: inline-flex;
  align-items: center;
  gap: 8rpx;
  padding: 10rpx 16rpx;
  border-radius: 999rpx;
  background: #f7f8fa;
  color: #6b7280;
  transition: background-color 0.18s ease, color 0.18s ease;
}
.like-button.is-liked {
  background: #fff1f0;
  color: #ee0a24;
}
.like-button.is-animating {
  animation: yz-like-pop 0.22s ease both;
}
.like-icon {
  font-size: 26rpx;
  line-height: 1;
}
.like-count {
  font-size: 22rpx;
  line-height: 1;
}

@keyframes yz-like-pop {
  0% { transform: scale(1); }
  50% { transform: scale(1.2); }
  100% { transform: scale(1); }
}
</style>
