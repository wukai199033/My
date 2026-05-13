<template>
  <view class="store-shell">
    <view v-if="showHeader" class="store-shell__header">
      <view class="store-shell__side">
        <view v-if="shouldShowBack" class="store-shell__back" @tap="handleBack">
          <text class="store-shell__back-icon"><</text>
          <text class="store-shell__back-text">{{ backLabel }}</text>
        </view>
      </view>
      <view class="store-shell__title">{{ resolvedTitle }}</view>
      <view class="store-shell__side"></view>
    </view>

    <view class="store-shell__body" :class="{ 'without-tabbar': !showTabbar }">
      <slot />
    </view>

    <AppBottomTabbar :visible="showTabbar" />
    <GlobalCustomerServiceFloat :show-tabbar="showTabbar" />
  </view>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue';
import AppBottomTabbar from './AppBottomTabbar.vue';
import GlobalCustomerServiceFloat from './GlobalCustomerServiceFloat.vue';
import { useNavigationStore } from '../stores/navigation';
import { useSiteStore } from '../stores/site';
import {
  getCurrentStorePagePath,
  isStoreRootPath,
  openStorePath,
  resolveStoreTitle,
} from '../utils/navigation';

const props = withDefaults(defineProps<{
  title?: string;
  backTarget?: string;
  showHeader?: boolean;
  showBack?: boolean;
  showTabbar?: boolean;
}>(), {
  title: '',
  backTarget: '',
  showHeader: false,
  showBack: undefined,
  showTabbar: true,
});

const currentPath = computed(() => getCurrentStorePagePath());
const currentPathname = computed(() => currentPath.value.split('?')[0]);
const isRootPage = computed(() => isStoreRootPath(currentPathname.value));
const siteStore = useSiteStore();
const resolvedTitle = computed(() => props.title || siteStore.resolveTitleByPath(currentPathname.value) || resolveStoreTitle(currentPathname.value));
const shouldShowBack = computed(() => (props.showBack === undefined ? !isRootPage.value : props.showBack));
const navigationStore = useNavigationStore();
const backLabel = computed(() => {
  const pages = getCurrentPages();
  return pages.length > 1 ? '返回' : '首页';
});

watch(
  () => props.showTabbar,
  (value) => {
    navigationStore.setVisible(value);
  },
  { immediate: true },
);

watch(
  () => siteStore.settings.app_shell,
  () => {
    if (siteStore.settings.default_navigation?.tabs?.length && navigationStore.source === 'default') {
      navigationStore.applyNavigation(siteStore.settings.default_navigation, 'default');
    }
  },
  { immediate: true, deep: true },
);

function handleBack() {
  const pages = getCurrentPages();
  if (pages.length > 1) {
    uni.navigateBack({ delta: 1 });
    return;
  }
  openStorePath(props.backTarget || '/');
}
</script>

<style scoped lang="scss">
.store-shell {
  --store-bottom-nav-height: calc(112rpx + env(safe-area-inset-bottom));
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.store-shell__header {
  position: sticky;
  top: 0;
  z-index: 40;
  display: grid;
  grid-template-columns: 160rpx minmax(0, 1fr) 160rpx;
  align-items: center;
  min-height: 96rpx;
  padding: 0 24rpx;
  background: rgba(255, 255, 255, 0.96);
  backdrop-filter: blur(16rpx);
  border-bottom: 1rpx solid rgba(15, 23, 42, 0.06);
}

.store-shell__side {
  min-width: 0;
}

.store-shell__back {
  display: inline-flex;
  align-items: center;
  gap: 8rpx;
  color: #1f2329;
  font-size: 24rpx;
  font-weight: 600;
}

.store-shell__back-icon {
  font-size: 32rpx;
  line-height: 1;
}

.store-shell__title {
  text-align: center;
  font-size: 30rpx;
  font-weight: 700;
  color: #1f2329;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.store-shell__body {
  flex: 1;
  position: relative;
  z-index: 1;
  padding-bottom: calc(var(--store-bottom-nav-height) + 24rpx);
}

.store-shell__body.without-tabbar {
  padding-bottom: 24rpx;
}

</style>
