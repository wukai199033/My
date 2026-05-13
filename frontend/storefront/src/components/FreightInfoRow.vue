<template>
  <view :class="['freight-row', clickable ? 'is-clickable' : '']" @tap="handleClick">
    <view class="freight-row__label">{{ label }}</view>
    <view class="freight-row__value">
      <text v-if="loading" class="freight-row__text freight-row__text--muted">计算中...</text>
      <text v-else-if="freeShipping" class="freight-row__text freight-row__text--free">免运费</text>
      <text v-else-if="amount !== null && amount !== undefined" class="freight-row__text freight-row__text--amount">{{ money(amount) }}</text>
      <text v-else class="freight-row__text freight-row__text--muted">{{ placeholder }}</text>
      <text v-if="clickable" class="freight-row__arrow">></text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { formatCurrency } from '../utils/http';

const props = withDefaults(
  defineProps<{
    label?: string;
    loading?: boolean;
    amount?: number | null;
    freeShipping?: boolean;
    placeholder?: string;
    clickable?: boolean;
  }>(),
  {
    label: '运费',
    loading: false,
    amount: null,
    freeShipping: false,
    placeholder: '按收货地址计算',
    clickable: false,
  },
);

const emit = defineEmits<{
  (event: 'click'): void;
}>();

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function handleClick() {
  if (props.clickable) {
    emit('click');
  }
}
</script>

<style scoped lang="scss">
.freight-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24rpx;
  padding-top: 16rpx;
  font-size: 24rpx;
  color: #666;
}

.freight-row.is-clickable {
  cursor: pointer;
}

.freight-row__label {
  color: #666;
}

.freight-row__value {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10rpx;
  flex: 1;
  min-width: 0;
}

.freight-row__text {
  font-size: 24rpx;
}

.freight-row__text--muted {
  color: #999;
}

.freight-row__text--free {
  color: #16a34a;
  font-weight: 700;
}

.freight-row__text--amount {
  color: #1f2329;
  font-weight: 700;
}

.freight-row__arrow {
  color: #bfbfbf;
  font-size: 22rpx;
  line-height: 1;
}
</style>
