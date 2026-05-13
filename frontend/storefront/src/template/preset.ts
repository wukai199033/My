import {
  activityFallbackSchema,
  activitySubvenueFallbackSchema,
  categoryFallbackSchema,
  categoryFloorFallbackSchema,
  homeBrandFallbackSchema,
  homeFallbackSchema,
} from '../config/fallbackSchemas';
import type { StoreTemplatePageDefinition, StorefrontTemplatePreset } from './types';

export const defaultStorefrontTemplate: StorefrontTemplatePreset = {
  key: 'youzan-lite-commerce',
  name: '有赞轻商城客户端模板',
  description: '与管理端 Puck 页面装修、后端发布页 schema、商品交易链路保持同步的 UniApp 双端模板。',
  platforms: ['h5', 'mp-weixin'],
  theme: {
    primary: '#ee0a24',
    primarySoft: '#fff1f0',
    text: '#1f2329',
    subtext: '#646a73',
    border: '#f0f0f0',
    background: '#f7f8fa',
    card: '#ffffff',
    radius: '20rpx',
    shadow: '0 12rpx 36rpx rgba(31, 35, 41, 0.08)',
  },
  pages: {
    home: {
      key: 'home',
      slug: 'home',
      title: '首页',
      path: '/pages/index/index',
      fallbackSchema: homeFallbackSchema,
      fallbackVariants: {
        default: homeFallbackSchema,
        brand: homeBrandFallbackSchema,
      },
      defaultVariant: 'default',
    },
    category: {
      key: 'category',
      slug: 'category',
      title: '分类',
      path: '/pages/category/index',
      fallbackSchema: categoryFallbackSchema,
      fallbackVariants: {
        default: categoryFallbackSchema,
        floor: categoryFloorFallbackSchema,
      },
      defaultVariant: 'default',
    },
    activity: {
      key: 'activity',
      slug: 'activity',
      title: '活动页',
      path: '/pages/activity/index',
      fallbackSchema: activityFallbackSchema,
      fallbackVariants: {
        default: activityFallbackSchema,
        subvenue: activitySubvenueFallbackSchema,
      },
      defaultVariant: 'default',
      allowSlugOverride: true,
    },
  },
};

export function resolveTemplatePage(pageKey: string, variant?: string): StoreTemplatePageDefinition {
  const definition = defaultStorefrontTemplate.pages[pageKey] || defaultStorefrontTemplate.pages.home;
  const resolvedVariant = variant || definition.defaultVariant;
  if (!resolvedVariant || !definition.fallbackVariants?.[resolvedVariant]) {
    return definition;
  }
  return {
    ...definition,
    fallbackSchema: definition.fallbackVariants[resolvedVariant],
  };
}
