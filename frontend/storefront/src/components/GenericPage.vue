<template>
  <SchemaPage :slug="resolvedSlug" :page-title="resolvedTitle" :fallback-schema="resolvedFallbackSchema" />
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import {
  activityFallbackSchema,
  addressEditorFallbackSchema,
  addressBookFallbackSchema,
  afterSaleApplyFallbackSchema,
  afterSaleDetailFallbackSchema,
  afterSaleListFallbackSchema,
  cartFallbackSchema,
  categoryFallbackSchema,
  checkoutFallbackSchema,
  couponCenterFallbackSchema,
  favoritesFallbackSchema,
  feedbackFallbackSchema,
  homeFallbackSchema,
  loginFallbackSchema,
  orderListFallbackSchema,
  orderDetailFallbackSchema,
  pointsCheckoutFallbackSchema,
  pointsDetailFallbackSchema,
  pointsMallFallbackSchema,
  pointsRecordsFallbackSchema,
  profileEditorFallbackSchema,
  productDetailFallbackSchema,
  returnShipmentFallbackSchema,
  reviewSubmitFallbackSchema,
  userCenterFallbackSchema,
} from '@/config/fallbackSchemas';
import type { BackendPageNode } from '../types';
import { getCurrentStorePagePath } from '../utils/navigation';
import { useSiteStore } from '../stores/site';
import SchemaPage from './SchemaPage.vue';

const props = defineProps<{
  slug?: string;
  title?: string;
  fallbackSchema?: BackendPageNode;
}>();

const siteStore = useSiteStore();

function buildDefaultFallbackSchema(title: string, slug: string): BackendPageNode {
  return {
    id: `generic_page_${slug || 'runtime'}`,
    type: 'Page',
    props: { title, route: getCurrentStorePagePath() },
    style: { backgroundColor: '#f7f8fa', minHeight: '100vh' },
    layout: {},
    children: [
      {
        id: `generic_page_text_${slug || 'runtime'}`,
        type: 'Text',
        props: { text: `${title} 正在等待站点编辑器发布页面配置。` },
        style: { marginTop: '16px', fontSize: '16px', color: '#646a73', lineHeight: 1.8 },
        layout: {},
        children: [],
      },
    ],
  };
}

const routeBinding = computed(() => siteStore.resolveBindingByPath(getCurrentStorePagePath()));
const resolvedSlug = computed(() => props.slug || routeBinding.value?.slug || 'home');
const resolvedTitle = computed(() => props.title || routeBinding.value?.title || siteStore.settings.app_shell.headerTitle || '商城');
const resolvedFallbackSchema = computed(() => {
  if (props.fallbackSchema) {
    return props.fallbackSchema;
  }
  if (resolvedSlug.value === 'home') {
    return homeFallbackSchema;
  }
  if (resolvedSlug.value === 'category') {
    return categoryFallbackSchema;
  }
  if (resolvedSlug.value === 'activity') {
    return activityFallbackSchema;
  }
  if (resolvedSlug.value === 'product-detail') {
    return productDetailFallbackSchema;
  }
  if (resolvedSlug.value === 'cart') {
    return cartFallbackSchema;
  }
  if (resolvedSlug.value === 'user') {
    return userCenterFallbackSchema;
  }
  if (resolvedSlug.value === 'login') {
    return loginFallbackSchema;
  }
  if (resolvedSlug.value === 'order-list') {
    return orderListFallbackSchema;
  }
  if (resolvedSlug.value === 'order-detail') {
    return orderDetailFallbackSchema;
  }
  if (resolvedSlug.value === 'order-checkout') {
    return checkoutFallbackSchema;
  }
  if (resolvedSlug.value === 'points-mall') {
    return pointsMallFallbackSchema;
  }
  if (resolvedSlug.value === 'points-detail') {
    return pointsDetailFallbackSchema;
  }
  if (resolvedSlug.value === 'points-checkout') {
    return pointsCheckoutFallbackSchema;
  }
  if (resolvedSlug.value === 'points-records') {
    return pointsRecordsFallbackSchema;
  }
  if (resolvedSlug.value === 'after-sale-list') {
    return afterSaleListFallbackSchema;
  }
  if (resolvedSlug.value === 'after-sale-detail') {
    return afterSaleDetailFallbackSchema;
  }
  if (resolvedSlug.value === 'after-sale-apply') {
    return afterSaleApplyFallbackSchema;
  }
  if (resolvedSlug.value === 'return-shipment') {
    return returnShipmentFallbackSchema;
  }
  if (resolvedSlug.value === 'coupons') {
    return couponCenterFallbackSchema;
  }
  if (resolvedSlug.value === 'favorites') {
    return favoritesFallbackSchema;
  }
  if (resolvedSlug.value === 'address-book') {
    return addressBookFallbackSchema;
  }
  if (resolvedSlug.value === 'address-editor') {
    return addressEditorFallbackSchema;
  }
  if (resolvedSlug.value === 'review-submit') {
    return reviewSubmitFallbackSchema;
  }
  if (resolvedSlug.value === 'profile-editor') {
    return profileEditorFallbackSchema;
  }
  if (resolvedSlug.value === 'feedback') {
    return feedbackFallbackSchema;
  }
  return buildDefaultFallbackSchema(resolvedTitle.value, resolvedSlug.value);
});

onMounted(() => {
  void siteStore.ensureLoaded();
});

onShow(() => {
  void siteStore.ensureLoaded();
});
</script>
