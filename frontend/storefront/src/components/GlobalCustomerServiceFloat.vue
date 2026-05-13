<template>
  <view class="global-customer-service">
    <view
      class="global-customer-service__button"
      :style="buttonContainerStyle"
      @touchstart.stop.prevent="handleTouchStart"
      @mousedown.stop.prevent="handleMouseStart"
    >
      <CustomerServiceEntryButton
        variant="floating"
        floating-mode="inline"
        :text="buttonText"
        :unread-count="chatUnreadCount"
        :custom-style="buttonStyle"
        test-id="global-customer-service-entry"
      />
    </view>

    <CustomerServiceChatPanel
      :open="chatOpen"
      :error="chatError"
      :notice="chatNotice"
      :loading="chatLoading"
      :messages="sortedChatMessages"
      :conversation-id="conversation?.id || null"
      :customer-name="conversation?.customer_name || ''"
      :customer-avatar-url="conversation?.customer_avatar_url || ''"
      :active-staff-count="chatAvailability?.active_staff_count || 0"
      :working-hours="chatAvailability?.working_hours || ''"
      :status-text="socketStatusText"
      :input-value="chatInput"
      :sending="sendingChat"
      :last-sent-message-id="lastSentMessageId"
      :bottom-anchor-id="chatBottomAnchorId"
      :scroll-into-view="chatScrollAnchor"
      message-anchor-prefix="global-customer-message"
      @toggle="toggleChat"
      @send="sendChat"
      @update:input-value="chatInput = $event"
    />
  </view>
</template>

<script setup lang="ts">
import { onShow } from '@dcloudio/uni-app';
import { computed, onBeforeUnmount, onMounted, ref, watch, type StyleValue } from 'vue';
import CustomerServiceChatPanel from './CustomerServiceChatPanel.vue';
import CustomerServiceEntryButton from './CustomerServiceEntryButton.vue';
import { useCustomerServiceChat } from '../composables/useCustomerServiceChat';
import { useAuthStore } from '../stores/auth';

const props = withDefaults(defineProps<{
  showTabbar?: boolean;
  text?: string;
}>(), {
  showTabbar: true,
  text: '客服',
});

type DragPoint = { x: number; y: number };
type FloatingPositionState = {
  x: number;
  y: number;
  xRatio: number;
  yRatio: number;
};
type FloatingMetrics = {
  buttonSize: number;
  edgeOffset: number;
};

const STORAGE_KEY = 'storefront.customer-service-floating-position.v1';
const CLICK_THRESHOLD = 8;
const chatBottomAnchorId = 'global-customer-chat-anchor';
const authStore = useAuthStore();
const viewportWidth = ref(0);
const viewportHeight = ref(0);
const floatingPosition = ref<DragPoint>({ x: 0, y: 0 });
const positionReady = ref(false);
const dragState = ref<{
  dragging: boolean;
  moved: boolean;
  startPointerX: number;
  startPointerY: number;
  startLeft: number;
  startTop: number;
} | null>(null);

const {
  chatOpen,
  chatInput,
  chatLoading,
  chatError,
  chatNotice,
  chatUnreadCount,
  conversation,
  chatAvailability,
  sendingChat,
  lastSentMessageId,
  sortedChatMessages,
  socketStatusText,
  initializeChat,
  recoverRealtimeSession,
  toggleChat,
  sendChat,
} = useCustomerServiceChat();

const buttonText = computed(() => props.text || '客服');
const buttonMetrics = computed<FloatingMetrics>(() => {
  if (viewportWidth.value >= 1200) {
    return { buttonSize: 72, edgeOffset: 28 };
  }
  if (viewportWidth.value >= 768) {
    return { buttonSize: 64, edgeOffset: 22 };
  }
  return { buttonSize: 56, edgeOffset: 16 };
});
const chatScrollAnchor = computed(() =>
  sortedChatMessages.value.length
    ? `global-customer-message-${sortedChatMessages.value[sortedChatMessages.value.length - 1].id}`
    : chatBottomAnchorId,
);
const buttonContainerStyle = computed<StyleValue>(() => ({
  left: `${floatingPosition.value.x}px`,
  top: `${floatingPosition.value.y}px`,
  width: `${buttonMetrics.value.buttonSize}px`,
  height: `${buttonMetrics.value.buttonSize}px`,
  opacity: positionReady.value && !chatOpen.value ? 1 : 0,
  pointerEvents: chatOpen.value ? 'none' : 'auto',
  transform: chatOpen.value ? 'translateY(12px) scale(0.92)' : 'translateY(0) scale(1)',
}));
const buttonStyle = computed(() => {
  const size = buttonMetrics.value.buttonSize;
  const fontSize = viewportWidth.value >= 1200 ? 18 : viewportWidth.value >= 768 ? 16 : 15;
  const badgeSize = viewportWidth.value >= 1200 ? 24 : 22;
  return {
    '--customer-service-size': `${size}px`,
    '--customer-service-padding': '0px',
    '--customer-service-font-size': `${fontSize}px`,
    '--customer-service-badge-min-width': `${badgeSize}px`,
    '--customer-service-badge-height': `${badgeSize}px`,
    '--customer-service-badge-padding': '0 6px',
    '--customer-service-badge-font-size': `${viewportWidth.value >= 768 ? 11 : 10}px`,
    '--customer-service-badge-top': `${Math.max(-6, Math.round(size * -0.08))}px`,
    '--customer-service-badge-right': `${Math.max(-4, Math.round(size * -0.08))}px`,
  } as Record<string, string>;
});

function updateViewportSize() {
  if (typeof window === 'undefined') {
    return;
  }
  viewportWidth.value = window.innerWidth;
  viewportHeight.value = window.innerHeight;
}

function clampPosition(x: number, y: number) {
  const maxX = Math.max(buttonMetrics.value.edgeOffset, viewportWidth.value - buttonMetrics.value.buttonSize - buttonMetrics.value.edgeOffset);
  const maxY = Math.max(buttonMetrics.value.edgeOffset, viewportHeight.value - buttonMetrics.value.buttonSize - buttonMetrics.value.edgeOffset);
  return {
    x: Math.min(Math.max(buttonMetrics.value.edgeOffset, x), maxX),
    y: Math.min(Math.max(buttonMetrics.value.edgeOffset, y), maxY),
  };
}

function getDefaultPosition() {
  const bottomOffset = props.showTabbar ? 96 : 28;
  return clampPosition(
    viewportWidth.value - buttonMetrics.value.buttonSize - buttonMetrics.value.edgeOffset,
    viewportHeight.value - buttonMetrics.value.buttonSize - bottomOffset,
  );
}

function persistPosition() {
  const maxX = Math.max(1, viewportWidth.value - buttonMetrics.value.buttonSize - buttonMetrics.value.edgeOffset * 2);
  const maxY = Math.max(1, viewportHeight.value - buttonMetrics.value.buttonSize - buttonMetrics.value.edgeOffset * 2);
  const payload: FloatingPositionState = {
    x: floatingPosition.value.x,
    y: floatingPosition.value.y,
    xRatio: Number(((floatingPosition.value.x - buttonMetrics.value.edgeOffset) / maxX).toFixed(4)),
    yRatio: Number(((floatingPosition.value.y - buttonMetrics.value.edgeOffset) / maxY).toFixed(4)),
  };
  uni.setStorageSync(STORAGE_KEY, payload);
}

function restorePosition() {
  updateViewportSize();
  const stored = uni.getStorageSync(STORAGE_KEY) as Partial<FloatingPositionState> | undefined;
  if (!stored || (typeof stored !== 'object')) {
    floatingPosition.value = getDefaultPosition();
    positionReady.value = true;
    return;
  }
  const movableWidth = Math.max(0, viewportWidth.value - buttonMetrics.value.buttonSize - buttonMetrics.value.edgeOffset * 2);
  const movableHeight = Math.max(0, viewportHeight.value - buttonMetrics.value.buttonSize - buttonMetrics.value.edgeOffset * 2);
  const resolvedX = typeof stored.xRatio === 'number'
    ? buttonMetrics.value.edgeOffset + movableWidth * Math.min(Math.max(stored.xRatio, 0), 1)
    : Number(stored.x || 0);
  const resolvedY = typeof stored.yRatio === 'number'
    ? buttonMetrics.value.edgeOffset + movableHeight * Math.min(Math.max(stored.yRatio, 0), 1)
    : Number(stored.y || 0);
  floatingPosition.value = clampPosition(resolvedX, resolvedY);
  positionReady.value = true;
}

function resolvePointer(clientX: number, clientY: number) {
  return { x: clientX, y: clientY };
}

function beginDrag(clientX: number, clientY: number) {
  if (!positionReady.value) {
    return;
  }
  dragState.value = {
    dragging: true,
    moved: false,
    startPointerX: clientX,
    startPointerY: clientY,
    startLeft: floatingPosition.value.x,
    startTop: floatingPosition.value.y,
  };
}

function moveDrag(clientX: number, clientY: number) {
  if (!dragState.value?.dragging) {
    return;
  }
  const deltaX = clientX - dragState.value.startPointerX;
  const deltaY = clientY - dragState.value.startPointerY;
  if (!dragState.value.moved && (Math.abs(deltaX) > CLICK_THRESHOLD || Math.abs(deltaY) > CLICK_THRESHOLD)) {
    dragState.value.moved = true;
  }
  floatingPosition.value = clampPosition(
    dragState.value.startLeft + deltaX,
    dragState.value.startTop + deltaY,
  );
}

function finishDrag() {
  if (!dragState.value) {
    return;
  }
  const moved = dragState.value.moved;
  dragState.value = null;
  floatingPosition.value = clampPosition(floatingPosition.value.x, floatingPosition.value.y);
  persistPosition();
  if (!moved) {
    void toggleChat();
  }
}

function handleTouchStart(event: TouchEvent | { touches?: ArrayLike<{ clientX: number; clientY: number }> }) {
  const touch = event.touches?.[0];
  if (!touch) {
    return;
  }
  const pointer = resolvePointer(touch.clientX, touch.clientY);
  beginDrag(pointer.x, pointer.y);
}

function handleMouseStart(event: MouseEvent) {
  const pointer = resolvePointer(event.clientX, event.clientY);
  beginDrag(pointer.x, pointer.y);
}

function handleMouseMove(event: MouseEvent) {
  moveDrag(event.clientX, event.clientY);
}

function handleTouchMove(event: TouchEvent) {
  const touch = event.touches?.[0];
  if (!touch) {
    return;
  }
  event.preventDefault();
  moveDrag(touch.clientX, touch.clientY);
}

function handleWindowResize() {
  updateViewportSize();
  if (!positionReady.value) {
    restorePosition();
    return;
  }
  floatingPosition.value = clampPosition(floatingPosition.value.x, floatingPosition.value.y);
  persistPosition();
}

function handleVisibilityChange() {
  if (isAdminPreview) return;
  if (typeof document === 'undefined' || document.visibilityState !== 'visible') {
    return;
  }
  void recoverRealtimeSession();
}

function handleWindowOnline() {
  if (isAdminPreview) return;
  void recoverRealtimeSession();
}

function handlePageShow() {
  if (isAdminPreview) return;
  void recoverRealtimeSession();
}

const isAdminPreview = typeof window !== 'undefined' && window.location.search.includes('adminPreview=1');

onMounted(() => {
  if (isAdminPreview) return;
  restorePosition();
  void initializeChat();
  if (typeof window !== 'undefined') {
    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', finishDrag);
    window.addEventListener('touchmove', handleTouchMove, { passive: false });
    window.addEventListener('touchend', finishDrag);
    window.addEventListener('touchcancel', finishDrag);
    window.addEventListener('resize', handleWindowResize);
    window.addEventListener('online', handleWindowOnline);
    window.addEventListener('pageshow', handlePageShow);
  }
  if (typeof document !== 'undefined') {
    document.addEventListener('visibilitychange', handleVisibilityChange);
  }
});

onShow(() => {
  if (isAdminPreview) return;
  void recoverRealtimeSession();
});

watch(
  () => authStore.loggedIn,
  () => {
    if (isAdminPreview) return;
    void initializeChat(true);
  },
);

watch(
  () => props.showTabbar,
  () => {
    if (!positionReady.value) {
      return;
    }
    floatingPosition.value = clampPosition(floatingPosition.value.x, floatingPosition.value.y);
    persistPosition();
  },
);

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('mousemove', handleMouseMove);
    window.removeEventListener('mouseup', finishDrag);
    window.removeEventListener('touchmove', handleTouchMove);
    window.removeEventListener('touchend', finishDrag);
    window.removeEventListener('touchcancel', finishDrag);
    window.removeEventListener('resize', handleWindowResize);
    window.removeEventListener('online', handleWindowOnline);
    window.removeEventListener('pageshow', handlePageShow);
  }
  if (typeof document !== 'undefined') {
    document.removeEventListener('visibilitychange', handleVisibilityChange);
  }
});
</script>

<style scoped lang="scss">
.global-customer-service {
  position: relative;
  z-index: 60;
}

.global-customer-service__button {
  position: fixed;
  z-index: 60;
  touch-action: none;
  user-select: none;
  transition: box-shadow 0.18s ease, transform 0.18s ease, opacity 0.18s ease;
}

.global-customer-service__button:active {
  transform: scale(0.96);
}
</style>
