import { computed, ref } from 'vue';
import { defineStore } from 'pinia';
import localSiteConfig from '@/config/site.js';
import { storefrontApi } from '../api';
import type { SiteAppShellConfig, SiteLegalDocuments, SiteRouteBinding, SiteSettings, SiteThemeConfig } from '../types';
import { getCurrentStorePagePath } from '../utils/navigation';

const DEFAULT_THEME: SiteThemeConfig = {
  primaryColor: '#ee0a24',
  accentColor: '#ff6b6b',
  pageBackground: '#f5f5f5',
  cardBackground: '#ffffff',
  textColor: '#1f2329',
  mutedTextColor: '#8c8c8c',
};

const DEFAULT_APP_SHELL: SiteAppShellConfig = {
  showHeader: false,
  headerTitle: 'Youzan Lite',
  headerBackground: '#ffffff',
  headerTextColor: '#1f2329',
  showGlobalCustomerService: true,
};

const DEFAULT_LEGAL_DOCUMENTS: SiteLegalDocuments = {
  userAgreement: {
    title: '用户协议',
    content: '欢迎使用本平台。用户在注册、登录、浏览、下单及使用平台服务前，应当仔细阅读并遵守用户协议内容。若继续使用，即表示你已理解并同意相关约定。',
  },
  privacyPolicy: {
    title: '隐私政策',
    content: '平台将根据业务需要收集和使用必要的个人信息，用于账号登录、订单履约、售后服务与安全风控，并依法采取措施保护你的信息安全。',
  },
  platformServiceTerms: {
    title: '平台服务条款',
    content: '平台提供商品展示、交易撮合、订单处理、售后服务等能力。用户应合法合规使用平台服务，不得利用平台从事任何违法违规活动。',
  },
};

const DEFAULT_ROUTE_BINDINGS: SiteRouteBinding[] = [
  { key: 'home', path: '/pages/index/index', slug: 'home', title: '首页', enabled: true },
  { key: 'category', path: '/pages/category/index', slug: 'category', title: '分类', enabled: true },
  { key: 'activity', path: '/pages/activity/index', slug: 'activity', title: '活动页', enabled: true },
  { key: 'product-detail', path: '/pages/goods/detail', slug: 'product-detail', title: '商品详情', enabled: true },
  { key: 'cart', path: '/pages/cart/index', slug: 'cart', title: '购物车', enabled: true },
  { key: 'user', path: '/pages/user/index', slug: 'user', title: '我的', enabled: true },
  { key: 'login', path: '/pages/login/index', slug: 'login', title: '登录', enabled: true },
  { key: 'order-list', path: '/pages/order/list', slug: 'order-list', title: '订单列表', enabled: true },
  { key: 'order-detail', path: '/pages/order/detail', slug: 'order-detail', title: '订单详情', enabled: true },
  { key: 'order-checkout', path: '/pages/order/checkout', slug: 'order-checkout', title: '订单结算', enabled: true },
  { key: 'points-mall', path: '/pages/points/index', slug: 'points-mall', title: '积分商城', enabled: true },
  { key: 'points-detail', path: '/pages/points/detail', slug: 'points-detail', title: '积分商品详情', enabled: true },
  { key: 'points-checkout', path: '/pages/points/checkout', slug: 'points-checkout', title: '确认兑换', enabled: true },
  { key: 'points-records', path: '/pages/user/points', slug: 'points-records', title: '积分明细', enabled: true },
  { key: 'after-sale-list', path: '/pages/after-sale/list', slug: 'after-sale-list', title: '售后列表', enabled: true },
  { key: 'after-sale-detail', path: '/pages/after-sale/detail', slug: 'after-sale-detail', title: '售后详情', enabled: true },
  { key: 'after-sale-apply', path: '/pages/after-sale/apply', slug: 'after-sale-apply', title: '申请售后', enabled: true },
  { key: 'return-shipment', path: '/pages/after-sale/return-ship', slug: 'return-shipment', title: '退货寄件', enabled: true },
  { key: 'coupons', path: '/pages/user/coupons', slug: 'coupons', title: '我的优惠券', enabled: true },
  { key: 'favorites', path: '/pages/user/favorites', slug: 'favorites', title: '我的收藏', enabled: true },
  { key: 'address-book', path: '/pages/user/address/index', slug: 'address-book', title: '收货地址', enabled: true },
  { key: 'address-editor', path: '/pages/user/address/edit', slug: 'address-editor', title: '编辑地址', enabled: true },
  { key: 'review-submit', path: '/pages/review/submit', slug: 'review-submit', title: '提交评价', enabled: true },
  { key: 'profile-editor', path: '/pages/user/profile', slug: 'profile-editor', title: '个人资料', enabled: true },
  { key: 'feedback', path: '/pages/user/feedback', slug: 'feedback', title: '意见反馈', enabled: true },
];

function mergeRouteBindings(payloadBindings?: Array<Partial<SiteRouteBinding>> | null) {
  const merged = [...(payloadBindings || [])];
  const existingKeys = new Set(merged.map((item) => String(item.key || '')).filter(Boolean));
  const existingPaths = new Set(merged.map((item) => String(item.path || '')).filter(Boolean));
  DEFAULT_ROUTE_BINDINGS.forEach((item) => {
    if (existingKeys.has(item.key) || existingPaths.has(item.path)) {
      return;
    }
    merged.push(item);
  });
  return merged;
}

function normalizeSiteSettings(payload?: Partial<SiteSettings> | null): SiteSettings {
  return {
    theme: {
      ...DEFAULT_THEME,
      ...(localSiteConfig.theme || {}),
      ...(payload?.theme || {}),
    },
    app_shell: {
      ...DEFAULT_APP_SHELL,
      ...(localSiteConfig.app_shell || {}),
      ...(payload?.app_shell || {}),
    },
    legal_documents: {
      ...DEFAULT_LEGAL_DOCUMENTS,
      ...(localSiteConfig.legal_documents || {}),
      ...(payload?.legal_documents || {}),
    },
    default_navigation: payload?.default_navigation || localSiteConfig.default_navigation || {
      tabs: [],
      activeColor: DEFAULT_THEME.primaryColor,
      inactiveColor: DEFAULT_THEME.mutedTextColor,
      defaultActive: 0,
      backgroundColor: '#ffffff',
    },
    route_bindings: (mergeRouteBindings((payload?.route_bindings || localSiteConfig.route_bindings || DEFAULT_ROUTE_BINDINGS) as Array<Partial<SiteRouteBinding>>)).filter(
      (item): item is SiteRouteBinding => Boolean(item?.path && item?.slug),
    ),
    updated_at: payload?.updated_at || null,
  };
}

export const useSiteStore = defineStore('storefront-site', () => {
  const settings = ref<SiteSettings>(normalizeSiteSettings(localSiteConfig));
  const loading = ref(false);
  const loaded = ref(false);

  const routeBindings = computed(() => settings.value.route_bindings || []);

  function resolveBindingByPath(path?: string | null) {
    const normalizedPath = (path || getCurrentStorePagePath()).split('?')[0];
    return routeBindings.value.find((item) => item.path === normalizedPath && item.enabled);
  }

  function resolveSlugByPath(path?: string | null) {
    return resolveBindingByPath(path)?.slug || '';
  }

  function resolveTitleByPath(path?: string | null) {
    return resolveBindingByPath(path)?.title || settings.value.app_shell.headerTitle || '商城';
  }

  async function ensureLoaded(force = false) {
    if (loading.value || (loaded.value && !force)) {
      return settings.value;
    }
    loading.value = true;
    try {
      const remote = await storefrontApi.getPublishedSiteSettings();
      settings.value = normalizeSiteSettings(remote);
      loaded.value = true;
      return settings.value;
    } catch {
      loaded.value = true;
      return settings.value;
    } finally {
      loading.value = false;
    }
  }

  return {
    settings,
    routeBindings,
    loading,
    loaded,
    ensureLoaded,
    resolveBindingByPath,
    resolveSlugByPath,
    resolveTitleByPath,
  };
});
