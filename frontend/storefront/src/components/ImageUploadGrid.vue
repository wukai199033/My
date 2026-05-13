<template>
  <view class="upload-grid">
    <view v-for="(image, index) in images" :key="`${image}-${index}`" class="upload-item">
      <AppImage
        custom-class="upload-image"
        :src="image"
        @tap.stop="emit('preview', index)"
      />
      <view class="upload-remove" @tap.stop="emit('remove', index)">×</view>
    </view>
    <view v-if="images.length < max" class="upload-item upload-trigger" :class="{ 'is-disabled': loading }" @tap="emit('choose')">
      {{ loading ? '上传中...' : triggerText }}
    </view>
  </view>
</template>

<script setup lang="ts">
import AppImage from './AppImage.vue';

withDefaults(
  defineProps<{
    images: string[];
    max: number;
    loading?: boolean;
    triggerText?: string;
  }>(),
  {
    loading: false,
    triggerText: '+ 上传',
  },
);

const emit = defineEmits<{
  choose: [];
  remove: [index: number];
  preview: [index: number];
}>();
</script>

<style scoped lang="scss">
.upload-grid {
  margin-top: 16rpx;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16rpx;
}
.upload-item {
  position: relative;
  height: 200rpx;
  border-radius: 20rpx;
  overflow: hidden;
  background: #f7f8fa;
}
.upload-image {
  width: 100%;
  height: 100%;
}
.upload-trigger {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #ee0a24;
  font-size: 28rpx;
  border: 2rpx dashed rgba(238, 10, 36, 0.18);
}
.upload-trigger.is-disabled {
  opacity: 0.7;
}
.upload-remove {
  position: absolute;
  top: 8rpx;
  right: 8rpx;
  width: 40rpx;
  height: 40rpx;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.45);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
