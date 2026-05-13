<template>
  <!-- #ifdef H5 -->
  <VanStepper
    :model-value="modelValue"
    :min="min"
    :max="max"
    :step="step"
    :integer="integer"
    :theme="theme"
    :disable-input="disableInput"
    @update:model-value="handleH5Change"
  />
  <!-- #endif -->

  <!-- #ifdef MP-WEIXIN -->
  <van-stepper
    :value="modelValue"
    :min="min"
    :max="max"
    :step="step"
    :integer="integer"
    :theme="theme"
    :disable-input="disableInput"
    @change="handleMpChange"
  />
  <!-- #endif -->
</template>

<script setup lang="ts">
// #ifdef H5
import { Stepper as VanStepper } from 'vant';
import 'vant/es/stepper/style';
// #endif

const props = withDefaults(
  defineProps<{
    modelValue: number;
    min?: number;
    max?: number;
    step?: number;
    integer?: boolean;
    theme?: 'round' | 'normal';
    disableInput?: boolean;
  }>(),
  {
    min: 1,
    max: Number.MAX_SAFE_INTEGER,
    step: 1,
    integer: true,
    theme: 'round',
    disableInput: false,
  },
);

const emit = defineEmits<{
  (event: 'update:modelValue', value: number): void;
}>();

function normalizeNumber(value: unknown) {
  const numeric = Number(value);
  return Number.isFinite(numeric) ? numeric : props.min;
}

function handleH5Change(value: string | number) {
  emit('update:modelValue', normalizeNumber(value));
}

function handleMpChange(event: { detail?: number | string }) {
  emit('update:modelValue', normalizeNumber(event?.detail));
}
</script>
