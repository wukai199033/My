<template>
  <!-- #ifdef H5 -->
  <VanCheckbox
    :model-value="modelValue"
    :disabled="disabled"
    :icon-size="iconSize"
    :checked-color="checkedColor"
    @update:model-value="handleH5Change"
  >
    <slot />
  </VanCheckbox>
  <!-- #endif -->

  <!-- #ifdef MP-WEIXIN -->
  <van-checkbox
    :value="modelValue"
    :checked="modelValue"
    :disabled="disabled"
    :icon-size="iconSize"
    :checked-color="checkedColor"
    @change="handleMpChange"
  >
    <slot />
  </van-checkbox>
  <!-- #endif -->
</template>

<script setup lang="ts">
// #ifdef H5
import { Checkbox as VanCheckbox } from 'vant';
import 'vant/es/checkbox/style';
// #endif

const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    disabled?: boolean;
    iconSize?: string | number;
    checkedColor?: string;
  }>(),
  {
    disabled: false,
    iconSize: 20,
    checkedColor: '#ee0a24',
  },
);

const emit = defineEmits<{
  (event: 'update:modelValue', value: boolean): void;
}>();

function handleH5Change(value: boolean) {
  emit('update:modelValue', value);
}

function handleMpChange(event: { detail?: boolean | { value?: boolean } }) {
  const detail = event?.detail;
  emit('update:modelValue', typeof detail === 'boolean' ? detail : Boolean(detail?.value));
}

void props;
</script>
