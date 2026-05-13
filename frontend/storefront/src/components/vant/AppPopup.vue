<template>
  <!-- #ifdef H5 -->
  <VanPopup
    :show="show"
    :position="position"
    :round="round"
    :close-on-click-overlay="closeOnClickOverlay"
    safe-area-inset-bottom
    @update:show="handleH5Change"
    @click-overlay="closePopup"
  >
    <slot />
  </VanPopup>
  <!-- #endif -->

  <!-- #ifdef MP-WEIXIN -->
  <van-popup
    :show="show"
    :position="position"
    :round="round"
    :close-on-click-overlay="closeOnClickOverlay"
    safe-area-inset-bottom
    @close="closePopup"
    @click-overlay="closePopup"
  >
    <slot />
  </van-popup>
  <!-- #endif -->
</template>

<script setup lang="ts">
// #ifdef H5
import { Popup as VanPopup } from 'vant';
import 'vant/es/popup/style';
// #endif

withDefaults(
  defineProps<{
    show: boolean;
    position?: 'center' | 'top' | 'bottom' | 'left' | 'right';
    round?: boolean;
    closeOnClickOverlay?: boolean;
  }>(),
  {
    position: 'bottom',
    round: true,
    closeOnClickOverlay: true,
  },
);

const emit = defineEmits<{
  (event: 'update:show', value: boolean): void;
}>();

function handleH5Change(value: boolean) {
  emit('update:show', value);
}

function closePopup() {
  emit('update:show', false);
}
</script>
