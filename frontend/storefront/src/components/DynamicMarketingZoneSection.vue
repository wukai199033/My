<template>
  <view
    class="block-marketing-zone yz-card"
    :class="`is-${theme}`"
    :style="styleMap"
    :data-node-id="nodeId"
    :data-node-type="nodeType"
    :data-testid="`${theme}-zone-section`"
  >
    <AppImage
      v-if="coverImage"
      custom-class="marketing-zone-cover"
      :src="coverImage"
      mode="aspectFill"
      :lazy="true"
      @tap="handleOptionalLink(coverLink)"
    />
    <view class="marketing-zone-header">
      <view class="marketing-zone-copy">
        <text class="marketing-zone-title">{{ title }}</text>
        <text v-if="subtitle" class="marketing-zone-subtitle">{{ subtitle }}</text>
      </view>
      <text v-if="moreText" class="marketing-zone-more" @tap="handleMoreClick">{{ moreText }}</text>
    </view>
    <DynamicProductListSection
      :node-id="nodeId"
      :loading="loadingProducts"
      :loading-more="loadingMoreProducts"
      :error="productError"
      :items="productItems"
      :layout="productLayout"
      :display-style="productDisplayStyle"
      :badge-display="productBadgeDisplay"
      :price-display="productPriceDisplay"
      :can-load-more="canLoadMoreProducts"
      :skeleton-count="productSkeletonItems.length"
      :fallback-image="fallbackImage"
      :show-header="false"
      @go-list="handleMoreClick"
      @retry="retryProducts"
      @open-detail="openDetail"
      @quick-add="quickAdd"
      @load-more="loadMoreProducts"
    />
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import AppImage from './AppImage.vue';
import DynamicProductListSection from './DynamicProductListSection.vue';
import { useDynamicProductList } from '../composables/useDynamicProductList';
import { useProductActions } from '../composables/useProductActions';
import type { NavigationLink } from '../types';
import { DEFAULT_IMAGE_PLACEHOLDER, normalizeAssetUrl } from '../utils/http';
import { navigateByLink, openProductDetail } from '../utils/navigation';

type MarketingZoneProps = Record<string, unknown> & {
  title?: string;
  subtitle?: string;
  coverImage?: string;
  coverAlt?: string;
  coverLink?: NavigationLink;
  coverPagePath?: string;
  moreText?: string;
  moreLink?: NavigationLink;
  morePagePath?: string;
  limit?: number | string;
  columns?: number | string;
  sort?: string;
  displayStyle?: 'card' | 'minimal' | string;
  badgeDisplay?: 'auto' | 'none' | 'promotion' | 'seckill' | 'all' | string;
  priceDisplay?: 'default' | 'promotion' | 'seckill' | 'best' | string;
  listPagePath?: string;
};

const props = withDefaults(
  defineProps<{
    nodeId?: string;
    nodeType?: string;
    styleMap?: Record<string, string | number>;
    nodeProps?: MarketingZoneProps;
    currentPageVersion?: number;
    theme: 'promotion' | 'seckill';
  }>(),
  {
    nodeId: '',
    nodeType: '',
    styleMap: undefined,
    nodeProps: undefined,
    currentPageVersion: 0,
  },
);

const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;
const { quickAddByProductId } = useProductActions();
const resolvedProps = computed<MarketingZoneProps>(() => props.nodeProps || {});
const title = computed(() =>
  String(
    resolvedProps.value.title
      || (props.theme === 'promotion' ? '活动优惠专区' : '活动秒杀专区'),
  ),
);
const subtitle = computed(() =>
  String(
    resolvedProps.value.subtitle
      || (props.theme === 'promotion'
        ? '自动承接后台指定商品优惠，展示优惠标签、划线价与优惠价。'
        : '自动聚合后台秒杀活动，商品卡展示秒杀标签、原价和秒杀价。'),
  ),
);
const moreText = computed(() => String(resolvedProps.value.moreText || '查看更多'));
const coverImage = computed(() => normalizeAssetUrl(typeof resolvedProps.value.coverImage === 'string' ? resolvedProps.value.coverImage : '') || '');
const coverLink = computed(() => resolveNavigationLink(resolvedProps.value.coverLink, resolvedProps.value.coverPagePath));
const moreLink = computed(() => resolveNavigationLink(resolvedProps.value.moreLink, resolvedProps.value.morePagePath));
const zoneProductProps = computed(() => ({
  ...resolvedProps.value,
  dataSource: props.theme,
  badgeDisplay: resolvedProps.value.badgeDisplay || props.theme,
  priceDisplay: resolvedProps.value.priceDisplay || props.theme,
}));

const {
  productItems,
  loadingProducts,
  loadingMoreProducts,
  productError,
  productLayout,
  productDisplayStyle,
  productBadgeDisplay,
  productPriceDisplay,
  productSkeletonItems,
  canLoadMoreProducts,
  goList,
  loadMoreProducts,
  retryProducts,
} = useDynamicProductList({
  enabled: computed(() => true),
  nodeProps: zoneProductProps,
  currentPageVersion: computed(() => Number(props.currentPageVersion || 0)),
});

function resolveNavigationLink(link?: NavigationLink, pagePath?: string) {
  if (link && typeof link === 'object' && typeof link.type === 'string' && typeof link.value === 'string') {
    return link;
  }
  return typeof pagePath === 'string' && pagePath ? { type: 'page' as const, value: pagePath } : undefined;
}

function handleOptionalLink(link?: NavigationLink) {
  if (link) {
    navigateByLink(link);
  }
}

function handleMoreClick() {
  if (moreLink.value) {
    navigateByLink(moreLink.value);
    return;
  }
  goList();
}

function openDetail(productId: number) {
  openProductDetail(productId);
}

async function quickAdd(productId: number) {
  await quickAddByProductId(productId);
}
</script>

<style scoped lang="scss">
.block-marketing-zone {
  padding: 24rpx;
}

.marketing-zone-cover {
  width: 100%;
  height: 220rpx;
  border-radius: 24rpx;
}

.marketing-zone-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20rpx;
  margin-top: 20rpx;
  margin-bottom: 20rpx;
}

.marketing-zone-copy {
  display: flex;
  flex: 1;
  min-width: 0;
  flex-direction: column;
  gap: 8rpx;
}

.marketing-zone-title {
  font-size: 34rpx;
  font-weight: 800;
  color: #111827;
}

.marketing-zone-subtitle {
  font-size: 24rpx;
  line-height: 1.6;
  color: #6b7280;
}

.marketing-zone-more {
  flex-shrink: 0;
  padding: 10rpx 18rpx;
  border-radius: 999rpx;
  font-size: 22rpx;
  font-weight: 700;
}

.block-marketing-zone.is-promotion {
  background: linear-gradient(180deg, #ffffff 0%, #fff8ef 100%);
}

.block-marketing-zone.is-promotion .marketing-zone-more {
  background: rgba(245, 158, 11, 0.12);
  color: #d97706;
}

.block-marketing-zone.is-seckill {
  background: linear-gradient(180deg, #fff7f7 0%, #fff0f6 100%);
}

.block-marketing-zone.is-seckill .marketing-zone-more {
  background: rgba(236, 72, 153, 0.12);
  color: #db2777;
}
</style>
