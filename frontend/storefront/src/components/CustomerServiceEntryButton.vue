<template>
  <view
    :class="[
      'customer-service-entry',
      `customer-service-entry--${variant}`,
      variant === 'floating' && floatingMode === 'fixed' ? position : '',
      variant === 'floating' && floatingMode === 'inline' ? 'is-inline' : '',
      active ? 'is-active' : '',
    ]"
    :style="customStyle || null"
    :data-testid="testId || null"
    @tap="emit('click')"
  >
    <template v-if="variant === 'floating'">
      <text class="customer-service-entry__floating-text">{{ text || label || '客服' }}</text>
      <view v-if="showUnread" class="customer-service-entry__badge customer-service-entry__badge--floating">
        {{ unreadLabel }}
      </view>
    </template>
    <template v-else>
      <view class="customer-service-entry__shortcut-icon">
        {{ iconText || '服' }}
        <view v-if="showUnread" class="customer-service-entry__badge customer-service-entry__badge--shortcut">
          {{ unreadLabel }}
        </view>
      </view>
      <view class="customer-service-entry__shortcut-label">{{ currentLabel }}</view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue';

const props = withDefaults(
  defineProps<{
    variant?: 'floating' | 'shortcut';
    text?: string;
    iconText?: string;
    label?: string;
    activeLabel?: string;
    active?: boolean;
    unreadCount?: number;
    position?: string;
    testId?: string;
    floatingMode?: 'fixed' | 'inline';
    customStyle?: string | Record<string, string | number> | null;
  }>(),
  {
    variant: 'floating',
    text: '客服',
    iconText: '服',
    label: '客服',
    activeLabel: '',
    active: false,
    unreadCount: 0,
    position: 'right-bottom',
    testId: '',
    floatingMode: 'fixed',
    customStyle: null,
  },
);

const emit = defineEmits<{
  click: [];
}>();

const showUnread = computed(() => Number(props.unreadCount || 0) > 0);
const unreadLabel = computed(() => (Number(props.unreadCount || 0) > 99 ? '99+' : String(props.unreadCount)));
const currentLabel = computed(() => (props.active && props.activeLabel ? props.activeLabel : props.label));
</script>

<style scoped lang="scss">
.customer-service-entry {
  position: relative;
}

.customer-service-entry--floating {
  position: fixed;
  z-index: 30;
  min-width: var(--customer-service-size, 104rpx);
  width: var(--customer-service-size, 104rpx);
  height: var(--customer-service-size, 104rpx);
  padding: 0 var(--customer-service-padding, 24rpx);
  border-radius: 50%;
  background: linear-gradient(135deg, #ff6b6b, #ee0a24);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 12rpx 32rpx rgba(238, 10, 36, 0.28);
  box-sizing: border-box;
}

.customer-service-entry--floating.is-inline {
  position: relative;
  z-index: auto;
}

.customer-service-entry--floating.right-bottom {
  right: 24rpx;
  bottom: 180rpx;
}

.customer-service-entry--floating.left-bottom {
  left: 24rpx;
  bottom: 180rpx;
}

.customer-service-entry__floating-text {
  font-size: var(--customer-service-font-size, 26rpx);
  font-weight: 700;
}

.customer-service-entry--shortcut {
  width: 80rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8rpx;
}

.customer-service-entry__shortcut-icon {
  position: relative;
  width: 56rpx;
  height: 56rpx;
  border-radius: 50%;
  background: #f7f8fa;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #1f2329;
  font-size: 24rpx;
  font-weight: 700;
}

.customer-service-entry--shortcut.is-active .customer-service-entry__shortcut-icon {
  background: #fff1f0;
  color: #ee0a24;
}

.customer-service-entry__shortcut-label {
  font-size: 18rpx;
  line-height: 1.2;
  color: #666;
  text-align: center;
}

.customer-service-entry__badge {
  position: absolute;
  top: var(--customer-service-badge-top, -8rpx);
  right: var(--customer-service-badge-right, -8rpx);
  min-width: var(--customer-service-badge-min-width, 36rpx);
  height: var(--customer-service-badge-height, 36rpx);
  padding: 0 var(--customer-service-badge-padding, 8rpx);
  border-radius: 999rpx;
  font-size: var(--customer-service-badge-font-size, 20rpx);
  display: flex;
  align-items: center;
  justify-content: center;
  box-sizing: border-box;
}

.customer-service-entry__badge--floating {
  background: #ffffff;
  color: #ee0a24;
}

.customer-service-entry__badge--shortcut {
  top: -10rpx;
  right: -10rpx;
  min-width: 34rpx;
  height: 34rpx;
  background: #ee0a24;
  color: #ffffff;
  font-size: 18rpx;
  box-shadow: 0 6rpx 12rpx rgba(238, 10, 36, 0.2);
}
</style>
