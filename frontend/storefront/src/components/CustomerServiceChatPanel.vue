<template>
  <view>
    <view v-if="open" class="chat-mask" @tap="handleMaskTap"></view>
    <view
      v-if="open"
      class="chat-panel yz-card"
      :class="{ 'is-compact': isSmallScreen, 'is-keyboard-open': keyboardVisible }"
      :style="panelStyle"
      @tap="handlePanelTap"
    >
      <view class="chat-header">
        <view class="chat-header__main">
          <view class="chat-title">{{ title }}</view>
          <view class="chat-status">{{ statusText }}</view>
        </view>
        <view class="chat-close" @tap.stop="emit('toggle')">{{ closeText }}</view>
      </view>
      <view class="chat-layout">
        <view class="chat-sidebar">
          <view class="chat-section">
            <view class="chat-section__label">客服会话</view>
            <view class="chat-session-card">
              <image
                v-if="customerAvatarUrl"
                class="chat-session-card__avatar"
                :src="customerAvatarUrl"
                mode="aspectFill"
              />
              <view v-else class="chat-session-card__avatar chat-session-card__avatar--fallback">
                {{ getInitial(customerName || title) }}
              </view>
              <view class="chat-session-card__body">
                <view class="chat-session-card__name">{{ customerDisplayName }}</view>
                <view class="chat-session-card__subtext">会话 ID #{{ conversationDisplayId }}</view>
              </view>
            </view>
          </view>

          <view class="chat-section">
            <view class="chat-section__label">会话概览</view>
            <view class="chat-meta-list">
              <view class="chat-meta-item">
                <text class="chat-meta-item__key">连接状态</text>
                <text class="chat-meta-item__value">{{ statusText }}</text>
              </view>
              <view class="chat-meta-item">
                <text class="chat-meta-item__key">在线客服</text>
                <text class="chat-meta-item__value">{{ activeStaffCountText }}</text>
              </view>
              <view class="chat-meta-item">
                <text class="chat-meta-item__key">服务时间</text>
                <text class="chat-meta-item__value">{{ workingHoursText }}</text>
              </view>
            </view>
          </view>

          <view v-if="notice" class="chat-side-notice">
            {{ notice }}
          </view>
          <view v-if="error" class="chat-side-error">
            {{ error }}
          </view>
        </view>

        <view class="chat-main">
          <view class="chat-main__header">
            <view class="chat-main__headline">
              <view class="chat-main__title">用户会话</view>
              <view class="chat-main__subtitle">消息即时同步显示</view>
            </view>
            <view class="chat-main__summary">
              <text class="chat-main__summary-item">{{ customerDisplayName }}</text>
              <text class="chat-main__summary-item">{{ activeStaffCountText }}在线</text>
            </view>
          </view>

          <view v-if="notice && isSmallScreen" class="chat-inline-notice">
            {{ notice }}
          </view>
          <view v-if="error && isSmallScreen" class="chat-inline-error">
            {{ error }}
          </view>

          <scroll-view
            class="chat-messages"
            scroll-y
            scroll-with-animation
            :scroll-into-view="resolvedScrollIntoView || undefined"
            @scroll="handleMessageScroll"
            @touchstart="handleMessageTouchStart"
            @touchmove="handleMessageTouchMove"
            @touchend="handleMessageTouchEnd"
          >
            <view v-if="loading" class="chat-empty">{{ loadingText }}</view>
            <view v-else-if="!messages.length" class="chat-empty">{{ emptyText }}</view>
            <view v-else class="chat-message-list">
              <view
                v-for="message in messages"
                :key="message.id"
                :id="messageAnchorPrefix ? `${messageAnchorPrefix}-${message.id}` : undefined"
                :class="['chat-row', message.sender_type === 'customer' ? 'is-self' : 'is-staff']"
              >
                <image
                  v-if="message.sender_avatar_url"
                  class="chat-avatar"
                  :class="{ 'is-self': message.sender_type === 'customer' }"
                  :src="message.sender_avatar_url"
                  mode="aspectFill"
                />
                <view
                  v-else
                  class="chat-avatar chat-avatar--fallback"
                  :class="{ 'is-self': message.sender_type === 'customer' }"
                >
                  {{ getInitial(message.sender_name) }}
                </view>
                <view :class="['chat-bubble', message.sender_type === 'customer' ? 'is-self' : 'is-staff', lastSentMessageId === message.id ? 'is-bounce' : '']">
                  <view class="chat-bubble__meta chat-bubble__meta--stack">
                    <text>{{ message.sender_name }}</text>
                    <text>{{ formatTime(message.created_at) }}</text>
                  </view>
                  <view class="chat-bubble__content">{{ message.content }}</view>
                </view>
              </view>
            </view>
            <view v-if="bottomAnchorId" :id="bottomAnchorId"></view>
          </scroll-view>

          <view class="chat-input-shell" @tap.stop>
            <view class="chat-input-row">
              <input
                ref="inputRef"
                :value="inputValue"
                class="chat-input"
                :placeholder="placeholder"
                confirm-type="send"
                @tap.stop
                @focus="handleInputFocus"
                @blur="handleInputBlur"
                @input="handleInput"
                @confirm="emit('send')"
              />
              <view
                v-if="keyboardVisible"
                class="chat-keyboard-toggle"
                @tap.stop="dismissKeyboardAndRestore"
              >
                {{ keyboardDismissText }}
              </view>
              <view class="chat-send" :class="{ 'is-disabled': sending }" @tap.stop="emit('send')">
                {{ sending ? sendingText : sendText }}
              </view>
            </view>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import type { CustomerServiceMessage } from '../types';

const props = withDefaults(
  defineProps<{
    open?: boolean;
    title?: string;
    closeText?: string;
    statusText?: string;
    error?: string;
    notice?: string;
    loading?: boolean;
    loadingText?: string;
    emptyText?: string;
    messages: CustomerServiceMessage[];
    conversationId?: number | null;
    customerName?: string;
    customerAvatarUrl?: string | null;
    activeStaffCount?: number;
    workingHours?: string;
    inputValue?: string;
    placeholder?: string;
    sendText?: string;
    sendingText?: string;
    sending?: boolean;
    lastSentMessageId?: number | null;
    messageAnchorPrefix?: string;
    bottomAnchorId?: string;
    scrollIntoView?: string;
    keyboardDismissText?: string;
  }>(),
  {
    open: false,
    title: '在线客服',
    closeText: '收起',
    statusText: '离线',
    error: '',
    notice: '',
    loading: false,
    loadingText: '正在同步消息...',
    emptyText: '您好，欢迎咨询商品、订单和活动问题。',
    conversationId: null,
    customerName: '',
    customerAvatarUrl: '',
    activeStaffCount: 0,
    workingHours: '',
    inputValue: '',
    placeholder: '请输入咨询内容',
    sendText: '发送',
    sendingText: '发送中',
    sending: false,
    lastSentMessageId: null,
    messageAnchorPrefix: '',
    bottomAnchorId: '',
    scrollIntoView: '',
    keyboardDismissText: '收键盘',
  },
);

const emit = defineEmits<{
  toggle: [];
  send: [];
  'update:inputValue': [value: string];
}>();

const resolvedScrollIntoView = ref('');
const inputRef = ref<HTMLInputElement | null>(null);
const isInputFocused = ref(false);
const viewportWidth = ref(0);
const viewportHeight = ref(0);
const safeAreaInsetBottom = ref(0);
const keyboardHeight = ref(0);
const messageScrollTop = ref(0);
const touchStartY = ref(0);
const pullDistance = ref(0);
const customerDisplayName = computed(() => props.customerName || '当前访客');
const conversationDisplayId = computed(() => props.conversationId || '--');
const activeStaffCountText = computed(() => `${Math.max(0, Number(props.activeStaffCount || 0))} 人`);
const workingHoursText = computed(() => props.workingHours || '待同步');
const isSmallScreen = computed(() => viewportWidth.value > 0 && viewportWidth.value <= 375);
const supportsVisualViewport = computed(() => typeof window !== 'undefined' && typeof window.visualViewport !== 'undefined');
const keyboardVisible = computed(() =>
  supportsVisualViewport.value
    ? keyboardHeight.value > 0
    : isSmallScreen.value && isInputFocused.value,
);
const panelStyle = computed<Record<string, string>>(() => {
  if (!isSmallScreen.value) {
    return {
      '--chat-safe-area-bottom': `${safeAreaInsetBottom.value}px`,
      '--chat-keyboard-height': '0px',
    };
  }
  const topGap = 72;
  const bottomGap = 10;
  const fallbackHeight = Math.max(280, Math.round(viewportHeight.value * 0.6));
  const style: Record<string, string> = {
    '--chat-safe-area-bottom': `${safeAreaInsetBottom.value}px`,
    '--chat-keyboard-height': `${keyboardHeight.value}px`,
    '--chat-panel-top-gap': `${topGap}px`,
    '--chat-panel-bottom-gap': `${bottomGap}px`,
  };
  if (supportsVisualViewport.value) {
    style.height = `calc(100dvh - ${topGap}px - ${bottomGap}px - ${safeAreaInsetBottom.value}px - ${keyboardHeight.value}px)`;
  } else {
    style.height = `${fallbackHeight}px`;
  }
  return style;
});

function updateViewportMetrics() {
  if (typeof window === 'undefined') {
    return;
  }
  viewportWidth.value = Math.round(window.innerWidth || 0);
  viewportHeight.value = Math.round(window.innerHeight || 0);
}

function measureSafeAreaInsetBottom() {
  if (typeof document === 'undefined') {
    safeAreaInsetBottom.value = 0;
    return;
  }
  const probe = document.createElement('div');
  probe.style.position = 'fixed';
  probe.style.left = '0';
  probe.style.bottom = '0';
  probe.style.visibility = 'hidden';
  probe.style.pointerEvents = 'none';
  probe.style.paddingBottom = 'env(safe-area-inset-bottom)';
  document.body.appendChild(probe);
  safeAreaInsetBottom.value = parseFloat(window.getComputedStyle(probe).paddingBottom || '0') || 0;
  document.body.removeChild(probe);
}

function updateKeyboardMetrics() {
  updateViewportMetrics();
  if (!supportsVisualViewport.value || typeof window === 'undefined' || !window.visualViewport) {
    keyboardHeight.value = 0;
    return;
  }
  const visualViewport = window.visualViewport;
  const nextKeyboardHeight = Math.max(
    0,
    Math.round((window.innerHeight || 0) - visualViewport.height - visualViewport.offsetTop),
  );
  keyboardHeight.value = nextKeyboardHeight > 80 ? nextKeyboardHeight : 0;
}

function getBottomScrollTarget() {
  const latestMessage = props.messages[props.messages.length - 1];
  if (latestMessage && props.messageAnchorPrefix) {
    return `${props.messageAnchorPrefix}-${latestMessage.id}`;
  }
  return props.bottomAnchorId || props.scrollIntoView || '';
}

function scheduleScrollToBottom() {
  const target = getBottomScrollTarget();
  if (!props.open || !target) {
    return;
  }
  resolvedScrollIntoView.value = '';
  nextTick(() => {
    setTimeout(() => {
      resolvedScrollIntoView.value = target;
    }, 0);
  });
}

function blurInput() {
  inputRef.value?.blur?.();
}

function dismissKeyboardAndRestore() {
  blurInput();
  setTimeout(() => {
    updateKeyboardMetrics();
    scheduleScrollToBottom();
  }, 60);
}

function handleMaskTap() {
  dismissKeyboardAndRestore();
  emit('toggle');
}

function handlePanelTap() {
  if (!keyboardVisible.value) {
    return;
  }
  dismissKeyboardAndRestore();
}

function handleInput(event: Event | { detail?: { value?: string } }) {
  emit('update:inputValue', (event as { detail?: { value?: string } })?.detail?.value || '');
}

function handleInputFocus() {
  isInputFocused.value = true;
  setTimeout(() => {
    updateKeyboardMetrics();
    scheduleScrollToBottom();
  }, 80);
}

function handleInputBlur() {
  isInputFocused.value = false;
  setTimeout(() => {
    updateKeyboardMetrics();
    scheduleScrollToBottom();
  }, 60);
}

function handleMessageScroll(event: { detail?: { scrollTop?: number } }) {
  messageScrollTop.value = Number(event?.detail?.scrollTop || 0);
}

function handleMessageTouchStart(event: TouchEvent) {
  touchStartY.value = event.touches?.[0]?.clientY || 0;
  pullDistance.value = 0;
}

function handleMessageTouchMove(event: TouchEvent) {
  if (!isSmallScreen.value || messageScrollTop.value > 0) {
    pullDistance.value = 0;
    return;
  }
  const clientY = event.touches?.[0]?.clientY || 0;
  pullDistance.value = Math.max(0, clientY - touchStartY.value);
}

function handleMessageTouchEnd() {
  if (isSmallScreen.value && messageScrollTop.value <= 0 && pullDistance.value >= 40) {
    dismissKeyboardAndRestore();
    emit('toggle');
  }
  pullDistance.value = 0;
}

function formatTime(value: string) {
  return value.replace('T', ' ').slice(11, 16);
}

function getInitial(value?: string) {
  return (value || '?').slice(0, 1).toUpperCase();
}

watch(
  () => [props.open, props.messages[props.messages.length - 1]?.id || 0, props.loading, props.scrollIntoView],
  ([open]) => {
    if (open) {
      updateViewportMetrics();
      updateKeyboardMetrics();
      scheduleScrollToBottom();
    }
  },
  { immediate: true },
);

watch(
  () => keyboardVisible.value,
  (visible) => {
    if (visible) {
      scheduleScrollToBottom();
      return;
    }
    setTimeout(() => {
      scheduleScrollToBottom();
    }, 50);
  },
);

onMounted(() => {
  updateViewportMetrics();
  measureSafeAreaInsetBottom();
  updateKeyboardMetrics();
  if (typeof window !== 'undefined') {
    window.addEventListener('resize', updateViewportMetrics);
    window.addEventListener('resize', updateKeyboardMetrics);
    window.visualViewport?.addEventListener('resize', updateKeyboardMetrics);
    window.visualViewport?.addEventListener('scroll', updateKeyboardMetrics);
  }
});

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('resize', updateViewportMetrics);
    window.removeEventListener('resize', updateKeyboardMetrics);
    window.visualViewport?.removeEventListener('resize', updateKeyboardMetrics);
    window.visualViewport?.removeEventListener('scroll', updateKeyboardMetrics);
  }
});
</script>

<style scoped lang="scss">
.chat-mask {
  position: fixed;
  inset: 0;
  z-index: 29;
  background: rgba(15, 23, 42, 0.22);
  backdrop-filter: blur(8px);
}
.chat-panel {
  position: fixed;
  left: 24rpx;
  right: 24rpx;
  bottom: calc(20rpx + var(--chat-safe-area-bottom, env(safe-area-inset-bottom)));
  z-index: 31;
  height: min(74vh, 920rpx);
  display: flex;
  flex-direction: column;
  padding: 20rpx;
  gap: 16rpx;
  border: 1rpx solid rgba(148, 163, 184, 0.2);
  border-radius: 28rpx;
  background: #f8fafc;
  box-shadow: 0 24rpx 60rpx rgba(15, 23, 42, 0.16);
  contain: layout style;
}
.chat-header,
.chat-header__main,
.chat-main__header {
  display: flex;
  align-items: center;
}
.chat-header,
.chat-main__header {
  justify-content: space-between;
  gap: 16rpx;
}
.chat-header {
  padding: 6rpx 4rpx 0;
}
.chat-header__main {
  flex-direction: column;
  align-items: flex-start;
  gap: 6rpx;
}
.chat-title {
  font-size: 30rpx;
  font-weight: 700;
  color: #0f172a;
}
.chat-status {
  font-size: 22rpx;
  color: #64748b;
}
.chat-close {
  padding: 10rpx 18rpx;
  border-radius: 999rpx;
  background: #e2e8f0;
  color: #334155;
  font-size: 24rpx;
}
.chat-layout {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 18rpx;
}
.chat-sidebar {
  width: 232rpx;
  flex: 0 0 232rpx;
  display: flex;
  flex-direction: column;
  gap: 16rpx;
  min-height: 0;
}
.chat-section {
  padding: 18rpx;
  border: 1rpx solid rgba(148, 163, 184, 0.22);
  border-radius: 22rpx;
  background: #ffffff;
  box-shadow: 0 8rpx 22rpx rgba(15, 23, 42, 0.05);
}
.chat-section__label,
.chat-main__title {
  font-size: 24rpx;
  font-weight: 700;
  color: #1e293b;
}
.chat-section__label {
  margin-bottom: 14rpx;
}
.chat-session-card {
  display: flex;
  align-items: center;
  gap: 14rpx;
  padding: 16rpx;
  border-radius: 18rpx;
  background: #f8fafc;
}
.chat-session-card__avatar,
.chat-session-card__avatar--fallback {
  width: 72rpx;
  height: 72rpx;
  border-radius: 18rpx;
  flex: 0 0 72rpx;
}
.chat-session-card__avatar--fallback {
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #cbd5e1, #94a3b8);
  color: #ffffff;
  font-size: 28rpx;
  font-weight: 700;
}
.chat-session-card__body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6rpx;
}
.chat-session-card__name {
  font-size: 24rpx;
  font-weight: 600;
  color: #0f172a;
  word-break: break-all;
}
.chat-session-card__subtext,
.chat-main__subtitle {
  font-size: 22rpx;
  color: #64748b;
}
.chat-meta-list {
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}
.chat-meta-item {
  display: flex;
  flex-direction: column;
  gap: 6rpx;
  padding: 14rpx 16rpx;
  border-radius: 16rpx;
  background: #f8fafc;
}
.chat-meta-item__key {
  font-size: 20rpx;
  color: #64748b;
}
.chat-meta-item__value {
  font-size: 24rpx;
  color: #0f172a;
  line-height: 1.5;
}
.chat-side-notice,
.chat-side-error {
  padding: 16rpx 18rpx;
  border-radius: 18rpx;
  font-size: 22rpx;
  line-height: 1.6;
}
.chat-side-notice {
  background: #eff6ff;
  color: #1d4ed8;
  border: 1rpx solid rgba(96, 165, 250, 0.25);
}
.chat-side-error {
  background: #fff7ed;
  color: #c2410c;
  border: 1rpx solid rgba(251, 146, 60, 0.3);
}
.chat-main {
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 14rpx;
  padding: 18rpx;
  border: 1rpx solid rgba(148, 163, 184, 0.22);
  border-radius: 24rpx;
  background: #ffffff;
  box-shadow: 0 8rpx 22rpx rgba(15, 23, 42, 0.05);
  contain: layout style;
}
.chat-messages {
  flex: 1;
  min-height: 0;
  padding: 10rpx;
  border-radius: 20rpx;
  background: #f8fafc;
  overscroll-behavior: contain;
  -webkit-overflow-scrolling: touch;
}
.chat-message-list {
  display: flex;
  flex-direction: column;
  gap: 18rpx;
}
.chat-row {
  display: flex;
  align-items: flex-start;
  width: 100%;
  gap: 12rpx;
}
.chat-row.is-staff {
  justify-content: flex-start;
}
.chat-row.is-self {
  justify-content: flex-end;
  flex-direction: row-reverse;
}
.chat-avatar {
  width: 64rpx;
  height: 64rpx;
  border-radius: 18rpx;
  flex: 0 0 64rpx;
  background: #e2e8f0;
}
.chat-avatar--fallback {
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #cbd5e1, #94a3b8);
  color: #fff;
  font-size: 26rpx;
  font-weight: 700;
}
.chat-bubble {
  width: min(78%, 560rpx);
  padding: 18rpx 22rpx;
  border: 1rpx solid rgba(148, 163, 184, 0.2);
  border-radius: 22rpx;
  background: #ffffff;
  color: #0f172a;
  box-shadow: 0 8rpx 18rpx rgba(15, 23, 42, 0.06);
}
.chat-bubble.is-staff {
  background: #f8fafc;
}
.chat-bubble.is-self {
  background: #eff6ff;
  border-color: rgba(96, 165, 250, 0.28);
}
.chat-bubble__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16rpx;
  margin-bottom: 10rpx;
  font-size: 22rpx;
  color: #6b7280;
}
.chat-bubble__meta--stack {
  flex-direction: column;
  align-items: flex-start;
  gap: 4rpx;
}
.chat-bubble__content {
  font-size: 26rpx;
  line-height: 1.6;
  color: #111827;
  white-space: pre-wrap;
  word-break: break-word;
}
.chat-bubble.is-bounce {
  animation: bounce 0.45s ease;
}
.chat-input-shell {
  position: sticky;
  bottom: 0;
  padding-top: 8rpx;
  padding-bottom: calc(8rpx + var(--chat-safe-area-bottom, env(safe-area-inset-bottom)));
  background: linear-gradient(180deg, rgba(255, 255, 255, 0), #ffffff 24rpx);
}
.chat-input-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12rpx;
}
.chat-input {
  flex: 1;
  min-height: 72rpx;
  padding: 0 24rpx;
  background: #f8fafc;
  border-radius: 18rpx;
  box-shadow: inset 0 0 0 1rpx rgba(148, 163, 184, 0.24);
}
.chat-keyboard-toggle,
.chat-send {
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 104rpx;
  min-height: 72rpx;
  padding: 0 22rpx;
  border-radius: 18rpx;
  font-size: 24rpx;
}
.chat-keyboard-toggle {
  min-width: 120rpx;
  background: #e2e8f0;
  color: #334155;
}
.chat-send {
  background: linear-gradient(135deg, #60a5fa, #2563eb);
  color: #ffffff;
  transition: transform 0.1s ease, opacity 0.18s ease;
}
.chat-send:active {
  transform: scale(0.96);
}
.chat-send.is-disabled {
  opacity: 0.7;
}
.chat-empty,
.chat-error {
  text-align: center;
  color: #64748b;
}
.chat-main__headline,
.chat-main__summary {
  min-width: 0;
}
.chat-main__headline {
  display: flex;
  flex-direction: column;
  gap: 4rpx;
}
.chat-main__summary {
  display: flex;
  align-items: center;
  gap: 10rpx;
  flex-wrap: wrap;
  justify-content: flex-end;
}
.chat-main__summary-item {
  padding: 8rpx 14rpx;
  border-radius: 999rpx;
  background: #f1f5f9;
  font-size: 20rpx;
  color: #475569;
}
.chat-inline-notice,
.chat-inline-error {
  padding: 14rpx 16rpx;
  border-radius: 16rpx;
  font-size: 22rpx;
  line-height: 1.6;
}
.chat-inline-notice {
  background: #eff6ff;
  color: #1d4ed8;
}
.chat-inline-error {
  background: #fff7ed;
  color: #c2410c;
}
@keyframes bounce {
  0% {
    transform: scale(0.92);
  }
  60% {
    transform: scale(1.02);
  }
  100% {
    transform: scale(1);
  }
}
@media (max-width: 959px) {
  .chat-panel {
    height: min(82vh, 1100rpx);
  }
  .chat-layout {
    flex-direction: column;
  }
  .chat-sidebar {
    width: 100%;
    flex: none;
  }
}
</style>
<style scoped lang="scss">
@import '../styles/customer-service-chat-small-screen.scss';
</style>
