import type { PageNavigationConfig, PageSchema, PageTemplateEntity } from './api';
import { slugify } from './api';
import { createDefaultSchema } from './editorSchema';

export type TemplateCategory =
  | 'home'
  | 'category'
  | 'activity'
  | 'product-detail'
  | 'cart'
  | 'user'
  | 'login'
  | 'order-list'
  | 'order-detail'
  | 'order-checkout'
  | 'after-sale-list'
  | 'after-sale-detail'
  | 'after-sale-apply'
  | 'return-shipment'
  | 'coupons'
  | 'favorites'
  | 'address-book'
  | 'address-editor'
  | 'review-submit'
  | 'profile-editor'
  | 'feedback';
export type TemplateVariant = 'default' | 'brand' | 'floor' | 'subvenue';

export const TEMPLATE_CATEGORY_OPTIONS = [
  { label: '首页模板', value: 'home' },
  { label: '分类模板', value: 'category' },
  { label: '活动模板', value: 'activity' },
  { label: '商品详情模板', value: 'product-detail' },
  { label: '购物车模板', value: 'cart' },
  { label: '个人中心模板', value: 'user' },
  { label: '登录模板', value: 'login' },
  { label: '订单列表模板', value: 'order-list' },
  { label: '订单详情模板', value: 'order-detail' },
  { label: '结算模板', value: 'order-checkout' },
  { label: '售后列表模板', value: 'after-sale-list' },
  { label: '售后详情模板', value: 'after-sale-detail' },
  { label: '售后申请模板', value: 'after-sale-apply' },
  { label: '退货寄件模板', value: 'return-shipment' },
  { label: '优惠券模板', value: 'coupons' },
  { label: '收藏模板', value: 'favorites' },
  { label: '地址簿模板', value: 'address-book' },
  { label: '地址编辑模板', value: 'address-editor' },
  { label: '评价提交模板', value: 'review-submit' },
  { label: '个人资料模板', value: 'profile-editor' },
  { label: '意见反馈模板', value: 'feedback' },
];

export const TEMPLATE_VARIANT_OPTIONS = [
  { label: '默认', value: 'default' },
  { label: '品牌馆', value: 'brand' },
  { label: '楼层页', value: 'floor' },
  { label: '分会场', value: 'subvenue' },
];

export const DEFAULT_TEMPLATE_NAVIGATION: PageNavigationConfig = {
  tabs: [
    { label: '首页', icon: 'home', link: { type: 'page', value: '/' } },
    { label: '分类', icon: 'appstore', link: { type: 'page', value: '/category' } },
    { label: '活动', icon: 'gift', link: { type: 'page', value: '/activity' } },
    { label: '我的', icon: 'user', link: { type: 'page', value: '/user' } },
  ],
  activeColor: '#ee0a24',
  inactiveColor: '#8c8c8c',
  defaultActive: 0,
  backgroundColor: '#ffffff',
};

const TEMPLATE_LABEL_MAP: Record<TemplateCategory, string> = {
  home: '首页默认模板',
  category: '分类默认模板',
  activity: '活动默认模板',
  'product-detail': '商品详情模板',
  cart: '购物车模板',
  user: '个人中心模板',
  login: '登录模板',
  'order-list': '订单列表模板',
  'order-detail': '订单详情模板',
  'order-checkout': '订单结算模板',
  'after-sale-list': '售后列表模板',
  'after-sale-detail': '售后详情模板',
  'after-sale-apply': '售后申请模板',
  'return-shipment': '退货寄件模板',
  coupons: '优惠券模板',
  favorites: '收藏模板',
  'address-book': '地址簿模板',
  'address-editor': '地址编辑模板',
  'review-submit': '评价提交模板',
  'profile-editor': '个人资料模板',
  feedback: '意见反馈模板',
};

function supportsTemplateVariant(category: string | null | undefined) {
  return ['home', 'category', 'activity'].includes(String(category || 'home'));
}

export function getTemplateDisplayName(category: string | null | undefined, variant: string | null | undefined) {
  const normalizedCategory = (category || 'home') as TemplateCategory;
  const normalizedVariant = supportsTemplateVariant(normalizedCategory) ? ((variant || 'default') as TemplateVariant) : 'default';

  if (normalizedCategory === 'home' && normalizedVariant === 'brand') return '首页品牌馆模板';
  if (normalizedCategory === 'category' && normalizedVariant === 'floor') return '分类楼层模板';
  if (normalizedCategory === 'activity' && normalizedVariant === 'subvenue') return '活动分会场模板';
  if (normalizedCategory === 'category') return '分类默认模板';
  if (normalizedCategory === 'activity') return '活动默认模板';
  return TEMPLATE_LABEL_MAP[normalizedCategory] || '首页默认模板';
}

export function buildVariantPageSeed(category: string | null | undefined, variant: string | null | undefined, templateName?: string | null) {
  const baseName = templateName || getTemplateDisplayName(category, variant);
  const normalizedCategory = category || 'home';
  const normalizedVariant = supportsTemplateVariant(normalizedCategory) ? (variant || 'default') : 'default';
  const suffix = normalizedVariant === 'default' ? normalizedCategory : `${normalizedCategory}-${normalizedVariant}`;
  return {
    name: `${baseName}页面`,
    slug: slugify(`${suffix}-page`),
  };
}

export function buildTemplateDefaultSchema(category: string | null | undefined, variant: string | null | undefined, title?: string): PageSchema {
  const schema = createDefaultSchema();
  const normalizedCategory = (category || 'home') as TemplateCategory;
  const normalizedVariant = supportsTemplateVariant(normalizedCategory) ? ((variant || 'default') as TemplateVariant) : 'default';
  const resolvedTitle = title || getTemplateDisplayName(normalizedCategory, normalizedVariant);

  const children: PageSchema['children'] = [
    {
      id: `${normalizedCategory}_${normalizedVariant}_hero_title`,
      type: 'Text',
      props: { text: resolvedTitle, fontSize: 24, color: '#1f2329', textAlign: 'left' },
      style: { marginTop: 8, fontWeight: 800 },
      layout: {},
      children: [],
    },
    {
      id: `${normalizedCategory}_${normalizedVariant}_hero_desc`,
      type: 'Text',
      props: {
        text:
          normalizedVariant === 'brand'
            ? '品牌馆模板，适合品牌墙、爆款专区和券包承接。'
            : normalizedVariant === 'floor'
              ? '楼层模板，适合分类楼层、专题推荐和分类热卖。'
              : normalizedVariant === 'subvenue'
                ? '分会场模板，适合活动楼层、券场和专题承接。'
                : '默认模板，适合快速开始页面装修。',
        fontSize: 14,
        color: '#646a73',
        textAlign: 'left',
      },
      style: { marginTop: 4, lineHeight: 1.7 },
      layout: {},
      children: [],
    },
  ];

  if (normalizedCategory === 'home') {
    children.push(
      {
        id: `${normalizedCategory}_${normalizedVariant}_search`,
        type: 'SearchBar',
        props: { placeholder: '搜索商品、品牌或活动' },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_carousel`,
        type: 'Carousel',
        props: {
          slides: [
            { imageUrl: 'https://via.placeholder.com/1200x480?text=Banner+1', alt: 'Banner 1' },
            { imageUrl: 'https://via.placeholder.com/1200x480?text=Banner+2', alt: 'Banner 2' },
          ],
          interval: 3000,
        },
        style: { marginTop: 8, borderRadius: 24 },
        layout: {},
        children: [],
      },
      normalizedVariant === 'brand'
        ? {
            id: `${normalizedCategory}_${normalizedVariant}_product_list`,
            type: 'ProductList',
            props: { title: '品牌爆款', layout: 'grid', limit: 8, showAddToCart: true, sort: 'sales' },
            style: { marginTop: 8 },
            layout: {},
            children: [],
          }
        : {
            id: `${normalizedCategory}_${normalizedVariant}_category`,
            type: 'CategoryPage',
            props: { title: '热门分类', showMode: 'grid', showProductCount: true, clickAction: 'showProducts', limit: 8 },
            style: { marginTop: 8 },
            layout: {},
            children: [],
          },
    );
  }

  if (normalizedCategory === 'category') {
    children.push(
      {
        id: `${normalizedCategory}_${normalizedVariant}_search`,
        type: 'SearchBar',
        props: { placeholder: '搜索分类商品' },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_category_page`,
        type: 'CategoryPage',
        props: {
          title: normalizedVariant === 'floor' ? '专题楼层' : '分类导航',
          showMode: normalizedVariant === 'floor' ? 'grid' : 'tabs',
          showProductCount: true,
          clickAction: normalizedVariant === 'floor' ? 'jumpToPage' : 'showProducts',
          limit: 8,
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_products`,
        type: 'ProductList',
        props: { title: '分类热卖', layout: 'list', limit: 6, showAddToCart: true, sort: 'sales' },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
    );
  }

  if (normalizedCategory === 'activity') {
    children.push(
      {
        id: `${normalizedCategory}_${normalizedVariant}_countdown`,
        type: 'CountdownTimer',
        props: { title: normalizedVariant === 'subvenue' ? '分会场限时倒计时' : '活动倒计时', endTime: new Date(Date.now() + 6 * 3600 * 1000).toISOString() },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_floor_nav`,
        type: 'ActivityFloorNav',
        props: {
          title: normalizedVariant === 'subvenue' ? '分会场楼层导航' : '活动楼层导航',
          items: [
            {
              label: normalizedVariant === 'subvenue' ? '分会场优惠' : '优惠专区',
              subtitle: '领券立减',
              targetId: `${normalizedCategory}_${normalizedVariant}_promotion_zone`,
            },
            {
              label: normalizedVariant === 'subvenue' ? '分会场秒杀' : '秒杀专区',
              subtitle: '限时直降',
              targetId: `${normalizedCategory}_${normalizedVariant}_seckill_zone`,
            },
          ],
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_coupon`,
        type: 'CouponCard',
        props: {
          title: normalizedVariant === 'subvenue' ? '分会场专享券' : '活动专享券',
          subtitle: '可在活动页、详情页与结算页承接转化',
          buttonText: '立即领取',
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_promotion_zone`,
        type: 'PromotionZone',
        props: {
          title: normalizedVariant === 'subvenue' ? '分会场优惠专区' : '活动优惠专区',
          subtitle: normalizedVariant === 'subvenue' ? '自动承接分会场指定商品优惠，突出优惠标签、划线价和优惠价。' : '自动聚合后台指定商品优惠，展示优惠标签、划线价与优惠价。',
          coverImage:
            normalizedVariant === 'subvenue'
              ? 'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=1200&q=80'
              : 'https://images.unsplash.com/photo-1520607162513-77705c0f0d4a?auto=format&fit=crop&w=1200&q=80',
          coverAlt: normalizedVariant === 'subvenue' ? '分会场优惠专区头图' : '活动优惠专区头图',
          moreText: normalizedVariant === 'subvenue' ? '查看更多优惠' : '查看更多优惠商品',
          moreLink: { type: 'page', value: '/goods/list?marketing=promotion' },
          limit: 8,
          columns: 2,
          sort: 'sales',
          displayStyle: 'card',
          badgeDisplay: 'promotion',
          priceDisplay: 'promotion',
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_seckill_zone`,
        type: 'SeckillZone',
        props: {
          title: normalizedVariant === 'subvenue' ? '分会场秒杀专区' : '秒杀专区',
          subtitle: normalizedVariant === 'subvenue' ? '自动聚合分会场秒杀活动，商品卡展示秒杀标签、原价和秒杀价。' : '自动聚合后台秒杀活动，商品卡展示秒杀标签、原价和秒杀价。',
          coverImage:
            normalizedVariant === 'subvenue'
              ? 'https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=1200&q=80'
              : 'https://images.unsplash.com/photo-1512436991641-6745cdb1723f?auto=format&fit=crop&w=1200&q=80',
          coverAlt: normalizedVariant === 'subvenue' ? '分会场秒杀专区头图' : '活动秒杀专区头图',
          moreText: normalizedVariant === 'subvenue' ? '查看更多秒杀' : '查看更多秒杀商品',
          moreLink: { type: 'page', value: '/goods/list?marketing=seckill' },
          limit: 8,
          columns: 2,
          sort: 'newest',
          displayStyle: 'card',
          badgeDisplay: 'seckill',
          priceDisplay: 'seckill',
        },
        style: { marginTop: 8, padding: 12, backgroundColor: '#fff7f7', borderRadius: 20 },
        layout: {},
        children: [],
      },
    );
  }

  if (normalizedCategory === 'product-detail') {
    children.push(
      {
        id: `${normalizedCategory}_${normalizedVariant}_tag`,
        type: 'Tag',
        props: { text: '详情承接页', color: 'red', size: 'large', shape: 'round', tagSource: 'manual' },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_selling_desc`,
        type: 'Text',
        props: {
          text: '支持商品图文、规格购买、购物车跳转、评价与售后入口联动。',
          fontSize: 14,
          color: '#646a73',
          textAlign: 'left',
        },
        style: { marginTop: 4, lineHeight: 1.7 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_coupon`,
        type: 'CouponCard',
        props: {
          title: '详情页专享券',
          subtitle: '支持详情页直接承接转化，也可改成会员权益或服务说明。',
          buttonText: '立即领取',
          link: { type: 'page', value: '/user/coupons' },
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_service_grid`,
        type: 'ServiceGuaranteeBar',
        props: {
          title: '服务保障',
          variant: 'card',
          columns: 4,
          items: [
            { title: '正品保障', description: '官方正品', icon: 'shield', action: 'modal', modalTitle: '正品保障', modalContent: '平台精选官方正品，支持质检与售后保障。' },
            { title: '极速发货', description: '24小时出库', icon: 'truck', action: 'modal', modalTitle: '极速发货', modalContent: '工作日付款后优先配货，最快当天发出。' },
            { title: '7天无忧', description: '售后保障', icon: 'refresh', action: 'modal', modalTitle: '7天无忧', modalContent: '支持退换与售后跟踪，问题订单快速处理。' },
            { title: '在线客服', description: '专属服务', icon: 'service', action: 'contactService' },
          ],
        },
        style: { marginTop: 8, padding: 12, backgroundColor: '#ffffff', borderRadius: 20 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_core`,
        type: 'ProductDetailCore',
        props: {
          productSource: 'current',
          productId: '',
          showDescription: true,
          showReviews: true,
          showCartIcon: true,
          addToCartText: '加入购物车',
          buyNowText: '立即购买',
          reviewTitle: '用户评价',
          pageSize: 6,
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_related_title`,
        type: 'Text',
        props: { text: '相关推荐', fontSize: 18, color: '#1f2329', textAlign: 'left' },
        style: { marginTop: 8, fontWeight: 700 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_related_products`,
        type: 'ProductList',
        props: { title: '你可能还喜欢', layout: 'grid', limit: 4, showAddToCart: true, sort: 'sales' },
        style: { marginTop: 8, padding: 12, backgroundColor: '#ffffff', borderRadius: 20 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_service_entry`,
        type: 'AfterSaleEntry',
        props: {
          title: '售后与客服入口',
          icon: 'service',
          supportedTypes: ['refund', 'return_refund', 'exchange'],
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
    );
  }

  if (normalizedCategory === 'cart') {
    children.push(
      {
        id: `${normalizedCategory}_${normalizedVariant}_summary_title`,
        type: 'Text',
        props: { text: '待结算商品', fontSize: 20, color: '#1f2329', textAlign: 'left' },
        style: { marginTop: 8, fontWeight: 800 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_summary_desc`,
        type: 'Text',
        props: { text: '可在这里编辑凑单提示、活动券承接和购物车核心区样式。', fontSize: 14, color: '#646a73', textAlign: 'left' },
        style: { marginTop: 4, lineHeight: 1.7 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_coupon`,
        type: 'CouponCard',
        props: {
          title: '购物车凑单券',
          subtitle: '支持改成满减提示、换购活动或结算前提醒。',
          buttonText: '去看看',
          link: { type: 'page', value: '/activity?slug=activity' },
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_empty_guide_image`,
        type: 'Image',
        props: {
          src: 'https://images.unsplash.com/photo-1556740749-887f6717d7e4?auto=format&fit=crop&w=900&q=80',
          alt: '空购物车引导',
        },
        style: { marginTop: 8, borderRadius: 20 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_empty_guide_text`,
        type: 'Text',
        props: { text: '购物车为空时可展示推荐活动、热卖商品或新人引导文案。', fontSize: 14, color: '#646a73', textAlign: 'center' },
        style: { marginTop: 4, lineHeight: 1.7 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_empty_guide_button`,
        type: 'Button',
        props: {
          text: '去首页逛逛',
          type: 'primary',
          link: { type: 'page', value: '/' },
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_cart`,
        type: 'CartList',
        props: { submitText: '去结算' },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_settlement_note`,
        type: 'Text',
        props: { text: '结算说明：运费、优惠与赠品规则可在此处承接展示。', fontSize: 13, color: '#646a73', textAlign: 'left' },
        style: { marginTop: 8, padding: 12, backgroundColor: '#ffffff', borderRadius: 16 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_recommend_products`,
        type: 'ProductList',
        props: { title: '凑单推荐', layout: 'grid', limit: 4, showAddToCart: true, sort: 'sales' },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
    );
  }

  if (normalizedCategory === 'user') {
    children.push(
      {
        id: `${normalizedCategory}_${normalizedVariant}_hero_tag`,
        type: 'Tag',
        props: { text: '会员中心', color: 'red', size: 'large', shape: 'round', tagSource: 'manual' },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_hero_desc`,
        type: 'Text',
        props: { text: '支持我的订单、优惠券、收藏、地址与售后入口组合装修。', fontSize: 14, color: '#646a73', textAlign: 'left' },
        style: { marginTop: 4, lineHeight: 1.7 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_coupon`,
        type: 'CouponCard',
        props: {
          title: '会员专享权益',
          subtitle: '支持改成成长值、会员券包或活动权益提醒。',
          buttonText: '查看权益',
          link: { type: 'page', value: '/user/coupons' },
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_member_card_banner`,
        type: 'Image',
        props: {
          src: 'https://images.unsplash.com/photo-1556742049-0cfed4f6a45d?auto=format&fit=crop&w=1200&q=80',
          alt: '会员卡头部',
        },
        style: { marginTop: 8, borderRadius: 20 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_member_card_note`,
        type: 'Text',
        props: { text: '可在这里展示会员等级、积分说明、生日礼与成长权益。', fontSize: 14, color: '#646a73', textAlign: 'left' },
        style: { marginTop: 4, lineHeight: 1.7 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_quick_grid`,
        type: 'QuickEntryGrid',
        props: {
          title: '快捷入口',
          variant: 'card',
          columns: 4,
          items: [
            { label: '全部订单', subtitle: '查看全部订单', icon: 'order', unreadCount: 2, link: { type: 'page', value: '/pages/order/list' } },
            { label: '我的优惠券', subtitle: '权益与优惠', icon: 'coupon', badgeText: 'HOT', badgeTone: 'gold', link: { type: 'page', value: '/pages/user/coupons' } },
            { label: '我的收藏', subtitle: '商品与内容', icon: 'favorite', badgeText: 'NEW', badgeTone: 'red', link: { type: 'page', value: '/pages/user/favorites' } },
            { label: '地址管理', subtitle: '收货地址维护', icon: 'address', link: { type: 'page', value: '/pages/user/address/list' } },
          ],
        },
        style: { marginTop: 8, padding: 12, backgroundColor: '#ffffff', borderRadius: 20 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_user`,
        type: 'UserMenu',
        props: { showLoginButton: true },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_orders`,
        type: 'OrderList',
        props: { defaultStatus: '' },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_after_sale`,
        type: 'AfterSaleEntry',
        props: { title: '售后服务', icon: 'service', supportedTypes: ['refund', 'return_refund', 'exchange'] },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
    );
  }

  if (normalizedCategory === 'login') {
    children.push(
      {
        id: `${normalizedCategory}_${normalizedVariant}_banner`,
        type: 'Image',
        props: {
          src: 'https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=1200&q=80',
          alt: '登录欢迎图',
        },
        style: { marginTop: 8, borderRadius: 24 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_benefit_tag`,
        type: 'Tag',
        props: { text: '会员登录', color: 'red', size: 'large', shape: 'round', tagSource: 'manual' },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_benefit_desc`,
        type: 'Text',
        props: { text: '可单独编辑欢迎图、登录说明、协议提醒、第三方登录占位和登录核心表单。', fontSize: 14, color: '#646a73', textAlign: 'left' },
        style: { marginTop: 4, lineHeight: 1.7 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_login`,
        type: 'LoginPanel',
        props: {
          badgeText: '会员中心',
          title: '欢迎登录商城',
          subtitle: '登录后即可同步订单、购物车、优惠券与会员资料。',
          tipText: '支持用户名或邮箱登录，认证成功后自动返回上一业务页。',
          submitText: '立即登录',
          loadingText: '登录中...',
          footerPrefix: '还没有账号？',
          footerActionText: '去注册',
          identifierPlaceholder: '请输入用户名或邮箱',
          passwordPlaceholder: '请输入密码',
          redirectPath: '/pages/user/index',
          registerPath: '/pages/register/index',
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_agreement_note`,
        type: 'Text',
        props: { text: '登录即表示你已阅读并同意《用户协议》《隐私政策》及平台服务条款。', fontSize: 12, color: '#8c8c8c', textAlign: 'center' },
        style: { marginTop: 8, lineHeight: 1.7 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_third_party_title`,
        type: 'Text',
        props: { text: '第三方快捷登录', fontSize: 14, color: '#1f2329', textAlign: 'center' },
        style: { marginTop: 8, fontWeight: 700 },
        layout: {},
        children: [],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_third_party_grid`,
        type: 'Grid',
        props: { columns: 3 },
        style: { marginTop: 8, padding: 12, backgroundColor: '#ffffff', borderRadius: 20, gap: 8 },
        layout: {},
        children: [
          {
            id: `${normalizedCategory}_${normalizedVariant}_wechat_login`,
            type: 'Button',
            props: { text: '微信登录', type: 'default' },
            style: {},
            layout: {},
            children: [],
          },
          {
            id: `${normalizedCategory}_${normalizedVariant}_apple_login`,
            type: 'Button',
            props: { text: 'Apple 登录', type: 'default' },
            style: {},
            layout: {},
            children: [],
          },
          {
            id: `${normalizedCategory}_${normalizedVariant}_sms_login`,
            type: 'Button',
            props: { text: '短信登录', type: 'default' },
            style: {},
            layout: {},
            children: [],
          },
        ],
      },
      {
        id: `${normalizedCategory}_${normalizedVariant}_guest_button`,
        type: 'Button',
        props: {
          text: '先逛逛商城',
          type: 'default',
          link: { type: 'page', value: '/' },
        },
        style: { marginTop: 8 },
        layout: {},
        children: [],
      },
    );
  }

  if (normalizedCategory === 'order-list') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_orders`,
      type: 'OrderList',
      props: { defaultStatus: '' },
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'order-detail') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_order_detail`,
      type: 'OrderDetailCore',
      props: {},
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'order-checkout') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_checkout`,
      type: 'CheckoutCore',
      props: { submitText: '提交订单' },
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'after-sale-list') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_after_sale_list`,
      type: 'AfterSaleList',
      props: {},
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'after-sale-detail') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_after_sale_detail`,
      type: 'AfterSaleDetailCore',
      props: {
        afterSaleId: '',
        showRefundTimeline: true,
        showLogisticsMap: true,
        showRefundSection: true,
        showAddress: true,
        showReturnAddress: true,
        showActionBar: true,
      },
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'after-sale-apply') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_after_sale_apply`,
      type: 'AfterSaleApplyForm',
      props: {
        orderId: '',
        orderItemId: '',
        maxImages: 6,
        showRefundAmount: true,
        submitText: '提交申请',
      },
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'return-shipment') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_return_shipment`,
      type: 'ReturnShipmentForm',
      props: {
        afterSaleId: '',
        submitText: '确认提交',
      },
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'coupons') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_coupon_center`,
      type: 'CouponCenter',
      props: {},
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'favorites') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_favorites`,
      type: 'FavoritesList',
      props: {},
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'address-book') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_address_book`,
      type: 'AddressBook',
      props: {},
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'address-editor') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_address_editor`,
      type: 'AddressEditor',
      props: { submitText: '保存地址' },
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'review-submit') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_review_submit`,
      type: 'ReviewSubmitCore',
      props: {
        productSource: 'current',
        productId: '',
        showAnonymousOption: true,
        maxImages: 6,
        submitText: '提交评价',
      },
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'profile-editor') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_profile_editor`,
      type: 'ProfileEditor',
      props: { saveText: '保存资料' },
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (normalizedCategory === 'feedback') {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_feedback`,
      type: 'FeedbackForm',
      props: {
        title: '意见反馈',
        feedbackTypes: [
          { label: '建议', value: 'suggestion' },
          { label: '问题反馈', value: 'bug' },
          { label: '其他', value: 'other' },
        ],
        showContactField: true,
        showImageUpload: true,
        maxImages: 6,
        submitText: '提交反馈',
      },
      style: { marginTop: 8 },
      layout: {},
      children: [],
    });
  }

  if (['home', 'category', 'activity', 'cart', 'user', 'order-list', 'coupons', 'favorites', 'address-book', 'profile-editor', 'feedback'].includes(normalizedCategory)) {
    children.push({
      id: `${normalizedCategory}_${normalizedVariant}_bottom_nav`,
      type: 'BottomNavigation',
      props: {
        source: 'manual',
        tabs: DEFAULT_TEMPLATE_NAVIGATION.tabs,
        activeColor: DEFAULT_TEMPLATE_NAVIGATION.activeColor,
        inactiveColor: DEFAULT_TEMPLATE_NAVIGATION.inactiveColor,
        defaultActive: normalizedCategory === 'home' ? 0 : normalizedCategory === 'category' ? 1 : normalizedCategory === 'cart' ? 2 : 3,
        backgroundColor: DEFAULT_TEMPLATE_NAVIGATION.backgroundColor,
      },
      style: { marginTop: 12 },
      layout: {},
      children: [],
    });
  }

  return {
    ...schema,
    props: {
      ...schema.props,
      title: resolvedTitle,
    },
    children,
  };
}

export function getTemplateOptionLabel(template: Pick<PageTemplateEntity, 'name' | 'category' | 'variant'>) {
  return `${template.name} / ${template.category || 'home'} / ${template.variant || 'default'}`;
}
