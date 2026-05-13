<template>
  <view v-if="showTabbar" class="app-tabbar">
    <view
      v-for="(tab, index) in tabs"
      :key="`${tab.label}-${index}`"
      class="app-tabbar__item yz-tap"
      :data-testid="`tabbar-item-${index}`"
      :data-structured-parent-id="navigationStore.ownerNodeId || undefined"
      data-structured-key="tabs"
      :data-structured-index="String(index)"
      :data-structured-number="String(index + 1)"
      @tap="handleClick(tab.link)"
    >
      <view class="app-tabbar__icon" :class="{ 'is-active': activeIndex === index }" :style="iconStyle(index)">
        {{ tab.icon || '•' }}
        <view v-if="getBadgeLabel(tab)" class="app-tabbar__badge">{{ getBadgeLabel(tab) }}</view>
      </view>
      <view class="app-tabbar__label" :class="{ 'is-active': activeIndex === index }" :style="labelStyle(index)">
        {{ tab.label }}
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, watch } from 'vue';
import type { NavigationLink } from '../types';
import { useAuthStore } from '../stores/auth';
import { useCartStore } from '../stores/cart';
import { useNavigationStore } from '../stores/navigation';
import { getCurrentStorePagePath, navigateByLink, resolveStoreTabIndex } from '../utils/navigation';

const props = withDefaults(defineProps<{ visible?: boolean }>(), {
  visible: true,
});

const navigationStore = useNavigationStore();
const authStore = useAuthStore();
const cartStore = useCartStore();
const CART_BADGE_REFRESH_TTL = 15_000;
let lastCartSyncedAt = 0;
const currentPath = computed(() => getCurrentStorePagePath().split('?')[0]);
const tabs = computed(() => navigationStore.resolvedConfig.tabs || []);
const activeIndex = computed(() => {
  const resolved = resolveStoreTabIndex(currentPath.value);
  if (resolved < tabs.value.length) {
    return resolved;
  }
  return Number(navigationStore.resolvedConfig.defaultActive || 0);
});
const showTabbar = computed(() => props.visible && navigationStore.visible && tabs.value.length > 0);

function isCartTab(link?: NavigationLink | null) {
  return link?.type === 'page' && link.value === '/cart';
}

function getBadgeLabel(tab: { link?: NavigationLink | null }) {
  if (!isCartTab(tab.link) || cartStore.count <= 0) {
    return '';
  }
  return cartStore.count > 99 ? '99+' : String(cartStore.count);
}

function iconStyle(index: number) {
  return {
    color: activeIndex.value === index ? navigationStore.resolvedConfig.activeColor : navigationStore.resolvedConfig.inactiveColor,
  };
}

function labelStyle(index: number) {
  return {
    color: activeIndex.value === index ? navigationStore.resolvedConfig.activeColor : navigationStore.resolvedConfig.inactiveColor,
  };
}

function handleClick(link?: NavigationLink | null) {
  navigateByLink(link || undefined);
}

function syncCartBadge(force = false) {
  if (!authStore.loggedIn) {
    cartStore.items = [];
    lastCartSyncedAt = 0;
    return Promise.resolve();
  }
  if (cartStore.loading) {
    return Promise.resolve();
  }
  if (!force && Date.now() - lastCartSyncedAt < CART_BADGE_REFRESH_TTL) {
    return Promise.resolve();
  }
  return cartStore.fetchCart().catch(() => {
    // Keep the current badge state when the local dev API is temporarily unavailable.
  }).then(() => {
    lastCartSyncedAt = Date.now();
  });
}

onMounted(() => {
  void syncCartBadge();
});

watch(() => authStore.loggedIn, (loggedIn) => {
  if (!loggedIn) {
    cartStore.items = [];
    lastCartSyncedAt = 0;
    return;
  }
  void syncCartBadge(true);
});
</script>

<style scoped lang="scss">
.app-tabbar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 60;
  display: flex;
  align-items: stretch;
  justify-content: space-around;
  padding: 14rpx 20rpx calc(14rpx + env(safe-area-inset-bottom));
  background: rgba(255, 255, 255, 0.96);
  border-top: 1rpx solid rgba(15, 23, 42, 0.06);
  box-shadow: 0 -12rpx 40rpx rgba(15, 23, 42, 0.08);
  backdrop-filter: blur(20rpx);
}

.app-tabbar__item {
  min-width: 120rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8rpx;
}

.app-tabbar__icon {
  position: relative;
  min-width: 56rpx;
  height: 56rpx;
  padding: 0 14rpx;
  border-radius: 999rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24rpx;
  font-weight: 800;
  background: transparent;
  transition: all 0.2s ease;
}

.app-tabbar__badge {
  position: absolute;
  top: -10rpx;
  right: -18rpx;
  min-width: 32rpx;
  height: 32rpx;
  padding: 0 8rpx;
  border-radius: 999rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #ff6b6b, #ee0a24);
  color: #ffffff;
  font-size: 18rpx;
  font-weight: 800;
  line-height: 1;
  box-shadow: 0 6rpx 14rpx rgba(238, 10, 36, 0.28);
  animation: tabbar-badge-pop 0.22s ease-out;
}

.app-tabbar__icon.is-active {
  background: rgba(238, 10, 36, 0.12);
}

.app-tabbar__label {
  font-size: 22rpx;
  font-weight: 600;
  line-height: 1;
}

.app-tabbar__label.is-active {
  font-weight: 800;
}

@keyframes tabbar-badge-pop {
  0% {
    opacity: 0;
    transform: scale(0.6);
  }
  100% {
    opacity: 1;
    transform: scale(1);
  }
}
</style>
