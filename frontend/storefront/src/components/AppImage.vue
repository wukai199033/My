<!--
美化点：
1) 图片默认浅灰底占位，懒加载启用。
2) 图片加载完成后渐现（opacity 0→1, 300ms），提升卡片质感与一致性。
-->
<template>
  <image
    :class="['app-image', customClass, loaded ? 'is-loaded' : '']"
    :src="resolvedSrc"
    :mode="mode"
    :lazy-load="lazy"
    @error="handleError"
    @load="handleLoad"
    @tap="handleTap"
  ></image>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { buildImageUrl, DEFAULT_IMAGE_PLACEHOLDER, type ImageCdnProvider } from '../utils/http';

type ImageResizeMode = 'cover' | 'contain';

const emit = defineEmits<{
  (event: 'tap'): void;
}>();

const props = withDefaults(
  defineProps<{
    src?: string | null;
    fallback?: string;
    mode?: 'scaleToFill' | 'aspectFit' | 'aspectFill' | 'widthFix' | 'heightFix' | 'top' | 'bottom' | 'center' | 'left' | 'right' | 'top left' | 'top right' | 'bottom left' | 'bottom right';
    previewUrls?: string[];
    previewCurrent?: string;
    enablePreview?: boolean;
    lazy?: boolean;
    cdnWidth?: number;
    cdnHeight?: number;
    cdnMode?: ImageResizeMode;
    cdnProvider?: ImageCdnProvider;
    customClass?: string;
  }>(),
  {
    fallback: DEFAULT_IMAGE_PLACEHOLDER,
    mode: 'aspectFill',
    previewUrls: undefined,
    previewCurrent: undefined,
    enablePreview: false,
    lazy: true,
    cdnWidth: undefined,
    cdnHeight: undefined,
    cdnMode: 'cover',
    cdnProvider: 'auto',
    customClass: '',
  },
);

const hasError = ref(false);
const loaded = ref(false);

watch(
  () => props.src,
  () => {
    hasError.value = false;
    loaded.value = false;
  },
);

const resolvedSrc = computed(() => {
  if (hasError.value) {
    return props.fallback;
  }
  const rawSrc = props.src || '';
  if (/unsplash\.com/i.test(rawSrc)) {
    return props.fallback;
  }
  return (
    buildImageUrl(props.src, {
      width: props.cdnWidth,
      height: props.cdnHeight,
      mode: props.cdnMode,
      provider: props.cdnProvider,
    }) || props.fallback
  );
});

function handleError() {
  hasError.value = true;
  loaded.value = true;
}

function handleLoad() {
  loaded.value = true;
}

function handleTap() {
  emit('tap');
  handlePreview();
}

function handlePreview() {
  if (!props.enablePreview) {
    return;
  }
  const urls = (props.previewUrls?.length ? props.previewUrls : [resolvedSrc.value]).filter(Boolean) as string[];
  if (!urls.length) {
    return;
  }
  uni.previewImage({
    urls,
    current: props.previewCurrent || resolvedSrc.value,
  });
}
</script>

<style scoped lang="scss">
.app-image {
  display: block;
  background: #f5f5f5;
  opacity: 0;
  transform: translateZ(0);
  transition: opacity 0.3s ease;
}
.app-image.is-loaded {
  opacity: 1;
}
</style>
