import { AppstoreOutlined, CustomerServiceOutlined, HomeOutlined, MessageOutlined, NotificationOutlined, PhoneOutlined, ShoppingCartOutlined, UserOutlined } from '@ant-design/icons';
import type { Config } from '@measured/puck';
import { Puck, Render } from '@measured/puck';
import { useQueries, useQuery } from '@tanstack/react-query';
import { Alert, Button, Card, Carousel, Checkbox, Col, Empty, Image, Input, InputNumber, Radio, Row, Select, Space, Spin, Tag, Typography } from 'antd';
import { createContext, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { CSSProperties, MouseEvent as ReactMouseEvent, ReactNode } from 'react';
import type {
  AnnouncementLink,
  BackendPageNode,
  CouponTemplate,
  FreightCalculateResult,
  PageNavigationConfig,
  PageSchema,
  ProductCategory,
  PublishedPageResponse,
  PuckContentItem,
  PuckPageData,
} from './api';
import { announcementsApi, couponTemplatesApi, logisticsApi, pagesApi, productsApi, tagsApi, type Product } from './api';

const STYLE_KEYS = [
  'fontSize',
  'color',
  'textAlign',
  'width',
  'height',
  'minHeight',
  'marginTop',
  'marginBottom',
  'padding',
  'backgroundColor',
  'borderRadius',
] as const;

function createPlaceholderDataUrl(label: string) {
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="750" height="320" viewBox="0 0 750 320">
      <defs>
        <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#e6f4ff" />
          <stop offset="100%" stop-color="#f9f0ff" />
        </linearGradient>
      </defs>
      <rect width="750" height="320" rx="24" fill="url(#bg)" />
      <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" fill="#1677ff" font-family="Arial, sans-serif" font-size="36" font-weight="700">${label}</text>
    </svg>
  `;

  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`;
}

const DEFAULT_HERO_BANNER = createPlaceholderDataUrl('Hero Banner');
const DEFAULT_SLIDE_ONE = createPlaceholderDataUrl('Slide 1');
const DEFAULT_SLIDE_TWO = createPlaceholderDataUrl('Slide 2');
const DEFAULT_IMAGE = createPlaceholderDataUrl('Image');
const FORM_ZONE = 'form-fields';
const GRID_ZONE = 'grid-items';
const FORM_FIELD_TYPES = ['Input', 'Textarea', 'Radio', 'Checkbox', 'Select', 'FormInput', 'FormTextarea', 'FormRadio', 'FormCheckbox', 'FormSelect', 'FormImageUpload'];
const DEFAULT_PAGE_NAVIGATION: PageNavigationConfig = {
  tabs: [
    { label: '首页', icon: 'home', link: { type: 'page', value: '/' } },
    { label: '分类', icon: 'appstore', link: { type: 'page', value: '/category' } },
  ],
  activeColor: '#1677ff',
  inactiveColor: '#8c8c8c',
  defaultActive: 0,
  backgroundColor: '#ffffff',
};

const SPECIAL_ICON_OPTIONS = [
  { label: '单 订单', value: 'order' },
  { label: '券 优惠券', value: 'coupon' },
  { label: '藏 收藏', value: 'favorite' },
  { label: '址 地址', value: 'address' },
  { label: '保 保障', value: 'shield' },
  { label: '发 发货', value: 'truck' },
  { label: '退 售后', value: 'refresh' },
  { label: '客 客服', value: 'service' },
  { label: '礼 礼包', value: 'gift' },
  { label: '车 购物车', value: 'cart' },
  { label: '首 首页', value: 'home' },
  { label: '格 宫格', value: 'grid' },
  { label: '我 用户', value: 'user' },
] as const;
const SPECIAL_VARIANT_OPTIONS = [
  { label: '简洁', value: 'simple' },
  { label: '卡片', value: 'card' },
  { label: '线框', value: 'outline' },
  { label: '品牌色', value: 'brand' },
] as const;
const BADGE_TONE_OPTIONS = [
  { label: '红色提醒', value: 'red' },
  { label: '金色权益', value: 'gold' },
  { label: '蓝色通知', value: 'blue' },
  { label: '绿色状态', value: 'green' },
  { label: '深色徽标', value: 'dark' },
] as const;
const SERVICE_ITEM_ACTION_OPTIONS = [
  { label: '无动作', value: 'none' },
  { label: '说明弹层', value: 'modal' },
  { label: '打开客服', value: 'contactService' },
  { label: '自定义跳转', value: 'navigate' },
] as const;

function toPresetVariant(value: unknown) {
  return ['simple', 'card', 'outline', 'brand'].includes(String(value || '')) ? String(value) : 'card';
}

function resolvePresetIcon(value: unknown) {
  switch (String(value || '')) {
    case 'order':
      return '单';
    case 'coupon':
      return '券';
    case 'favorite':
      return '藏';
    case 'address':
      return '址';
    case 'shield':
      return '保';
    case 'truck':
      return '发';
    case 'refresh':
      return '退';
    case 'service':
      return '客';
    case 'gift':
      return '礼';
    case 'cart':
      return '车';
    case 'home':
      return '首';
    case 'grid':
      return '格';
    case 'user':
      return '我';
    default:
      return String(value || '图').slice(0, 1);
  }
}

function getPresetCardStyle(variant: string): CSSProperties {
  if (variant === 'simple') {
    return { padding: 10, background: '#f8fafc', boxShadow: 'none' };
  }
  if (variant === 'outline') {
    return { padding: 10, background: '#ffffff', border: '1px solid #dbe3ee', boxShadow: 'none' };
  }
  if (variant === 'brand') {
    return { padding: 10, background: 'linear-gradient(135deg, rgba(238,10,36,0.08), rgba(255,241,240,0.96))', boxShadow: '0 8px 24px rgba(238,10,36,0.10)' };
  }
  return { padding: 10 };
}

function createNodeId(prefix: string) {
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
}

type FormPreviewFieldMeta = {
  name: string;
  label: string;
  required?: boolean;
};

type FormPreviewContextValue = {
  values: Record<string, unknown>;
  errors: Record<string, string>;
  setValue: (name: string, value: unknown) => void;
  getValue: (name: string) => unknown;
  registerField: (field: FormPreviewFieldMeta) => void;
  setError: (name: string, message?: string) => void;
};

const FormPreviewContext = createContext<FormPreviewContextValue | null>(null);

function formatMoney(value: number | string | undefined | null) {
  return `￥${Number(value ?? 0).toFixed(2)}`;
}

const PREVIEW_PRODUCTS: Product[] = [
  { id: 9001, category_id: 1, name: '示例商品 A', slug: 'preview-product-a', price: 99, stock: 50, sales_count: 120, cover_image: DEFAULT_IMAGE, status: 'active', sku_count: 1 },
  { id: 9002, category_id: 1, name: '示例商品 B', slug: 'preview-product-b', price: 129, stock: 36, sales_count: 88, cover_image: DEFAULT_IMAGE, status: 'active', sku_count: 1 },
  { id: 9003, category_id: 2, name: '示例商品 C', slug: 'preview-product-c', price: 199, stock: 18, sales_count: 64, cover_image: DEFAULT_IMAGE, status: 'active', sku_count: 1 },
];

const PREVIEW_CATEGORIES: ProductCategory[] = [
  { id: 1, name: '示例分类 A', code: 'preview-cat-a', product_count: 2, children: [] },
  { id: 2, name: '示例分类 B', code: 'preview-cat-b', product_count: 1, children: [] },
  { id: 3, name: '示例分类 C', code: 'preview-cat-c', product_count: 0, children: [] },
];

const PREVIEW_REVIEW_SUMMARY = {
  average_rating: 4.8,
  total_reviews: 128,
  breakdown: [
    { star: 5, percentage: 82 },
    { star: 4, percentage: 12 },
    { star: 3, percentage: 4 },
    { star: 2, percentage: 1 },
    { star: 1, percentage: 1 },
  ],
};

const PREVIEW_REVIEWS = [
  {
    id: 1,
    author: { nickname: '演示用户A', avatar_url: '' },
    rating: 5,
    created_at: '2026-05-10 09:30',
    content: '发货快，包装完整，装修组件预览里可以看到评价卡片样式。',
    images: [DEFAULT_IMAGE],
    like_count: 12,
    liked: false,
  },
  {
    id: 2,
    author: { nickname: '演示用户B', avatar_url: '' },
    rating: 4,
    created_at: '2026-05-09 18:20',
    content: '商品规格选择和评价列表都能在活动页里复用。',
    images: [],
    like_count: 5,
    liked: true,
  },
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function toFiniteNumber(value: unknown, fallback: number): number {
  const numericValue = Number(value);
  return Number.isFinite(numericValue) ? numericValue : fallback;
}

function toOptionalFiniteNumber(value: unknown): number | undefined {
  if (value === undefined || value === null || value === '') {
    return undefined;
  }
  const numericValue = Number(value);
  return Number.isFinite(numericValue) ? numericValue : undefined;
}

function normalizeOptions(value: unknown) {
  if (!Array.isArray(value)) {
    return [] as Array<{ label: string; value: string }>;
  }
  return value
    .map((item) => (isRecord(item) ? { label: String(item.label || ''), value: String(item.value || '') } : null))
    .filter((item): item is { label: string; value: string } => Boolean(item?.label));
}

type CarouselSlide = {
  imageUrl?: string;
  alt?: string;
};

type CarouselBlockProps = Record<string, unknown> & {
  slides?: CarouselSlide[];
  interval?: number | string;
  indicatorStyle?: string;
};

type ProductListBlockProps = Record<string, unknown> & {
  limit?: number | string;
  columns?: number | string;
  dataSource?: string;
  source?: string;
  categoryId?: number | string;
  productIds?: string | number[] | string[];
};

type MarketingZoneBlockProps = Record<string, unknown> & {
  title?: string;
  subtitle?: string;
  coverImage?: string;
  moreText?: string;
  limit?: number | string;
  columns?: number | string;
  badgeDisplay?: string;
  priceDisplay?: string;
};

type StorefrontButtonBlockProps = Record<string, unknown> & {
  type?: 'primary' | 'default' | 'link' | 'danger';
  size?: 'small' | 'middle' | 'large';
  text?: string;
  link?: {
    type?: string;
    value?: string;
  };
  backgroundColor?: string;
  color?: string;
  shape?: 'round' | 'default';
  borderRadius?: number | string;
  padding?: string;
  width?: string | number;
};

type TextBlockProps = Record<string, unknown> & {
  text?: string;
  fontSize?: number | string;
  color?: string;
  textAlign?: React.CSSProperties['textAlign'];
};

type ImageBlockProps = Record<string, unknown> & {
  src?: string;
  link?: string;
};

type ScrollNoticeBlockProps = Record<string, unknown> & {
  source?: 'api' | 'manual' | string;
  messages?: Array<{ text?: string; content?: string; link?: string }>;
  speed?: number | string;
};

type SearchBarBlockProps = Record<string, unknown> & {
  placeholder?: string;
  searchButtonText?: string;
  style?: React.CSSProperties;
};

type StorefrontTagBlockProps = Record<string, unknown> & {
  text?: string;
  color?: string;
  size?: 'small' | 'middle' | 'large' | string;
  shape?: 'round' | 'default' | string;
  icon?: string;
  link?: { type?: string; value?: string };
};

type BottomNavigationBlockProps = Record<string, unknown> & {
  tabs?: Array<{ label?: string; icon?: string; link?: { type?: string; value?: string } }>;
  activeColor?: string;
  inactiveColor?: string;
  backgroundColor?: string;
  defaultActive?: number | string;
  source?: 'manual' | 'page' | string;
};

type ActivityFloorNavBlockProps = Record<string, unknown> & {
  title?: string;
  items?: Array<{ label?: string; targetId?: string; subtitle?: string }>;
};

type CountdownTimerBlockProps = Record<string, unknown> & {
  title?: string;
  endTime?: string;
};

type CouponCardBlockProps = Record<string, unknown> & {
  title?: string;
  subtitle?: string;
  buttonText?: string;
  link?: { type?: string; value?: string };
  couponTemplateId?: number | string;
};

type ImageUploadBlockProps = Record<string, unknown> & {
  label?: string;
  required?: boolean;
  maxCount?: number | string;
  maxSize?: number | string;
  accept?: string;
  showPreview?: boolean;
};

function stopInteractiveCanvasMouseDown(event: ReactMouseEvent<HTMLElement>) {
  const target = event.target as HTMLElement | null;
  if (!target) {
    return;
  }
  if (target.closest('input, textarea, select, option, button, label, .ant-input, .ant-input-number, .ant-select, .ant-radio-wrapper, .ant-checkbox-wrapper')) {
    event.stopPropagation();
  }
}

function getZoneNames(type: PuckContentItem['type'] | BackendPageNode['type']) {
  if (type === 'Form') {
    return [FORM_ZONE];
  }
  if (type === 'Grid') {
    return [GRID_ZONE];
  }
  return [] as string[];
}

function resolvePreviewProduct(props: Record<string, unknown>) {
  const requestedId = Number(props.productId || 0);
  if (props.productSource === 'fixed' && requestedId) {
    return PREVIEW_PRODUCTS.find((item) => item.id === requestedId) || PREVIEW_PRODUCTS[0];
  }
  return PREVIEW_PRODUCTS[0];
}

function createProductBindingFields(extraFields: Record<string, unknown> = {}) {
  return {
    productSource: {
      type: 'select',
      label: '商品来源',
      options: [
        { label: '当前上下文', value: 'current' },
        { label: '固定商品', value: 'fixed' },
      ],
    },
    productId: { type: 'number', label: '商品 ID(固定时)' },
    ...extraFields,
  };
}

function createCardStyleField() {
  return {
    type: 'object',
    label: '卡片样式',
    objectFields: {
      backgroundColor: { type: 'text', label: '背景色' },
      borderRadius: { type: 'number', label: '圆角' },
      padding: { type: 'text', label: '内边距' },
    },
  };
}

function normalizeNavigationConfig(value: unknown): PageNavigationConfig {
  if (!isRecord(value) || !Array.isArray(value.tabs)) {
    return DEFAULT_PAGE_NAVIGATION;
  }
  return {
    tabs: value.tabs
      .map((item) =>
        isRecord(item) && isRecord(item.link)
          ? {
              label: String(item.label || ''),
              icon: String(item.icon || ''),
              link: {
                type: String(item.link.type || 'page') as PageNavigationConfig['tabs'][number]['link']['type'],
                value: String(item.link.value || ''),
              },
            }
          : null,
      )
      .filter((item): item is PageNavigationConfig['tabs'][number] => Boolean(item && item.label && item.icon && item.link.value)),
    activeColor: String(value.activeColor || DEFAULT_PAGE_NAVIGATION.activeColor),
    inactiveColor: String(value.inactiveColor || DEFAULT_PAGE_NAVIGATION.inactiveColor),
    defaultActive: Number(value.defaultActive || 0),
    backgroundColor: String(value.backgroundColor || DEFAULT_PAGE_NAVIGATION.backgroundColor),
  };
}

function getBottomNavIcon(icon: string) {
  switch (icon) {
    case 'home':
      return <HomeOutlined />;
    case 'appstore':
      return <AppstoreOutlined />;
    case 'cart':
      return <ShoppingCartOutlined />;
    case 'user':
      return <UserOutlined />;
    case 'message':
      return <MessageOutlined />;
    case 'service':
      return <CustomerServiceOutlined />;
    case 'phone':
      return <PhoneOutlined />;
    default:
      return <AppstoreOutlined />;
  }
}

function navigateByLink(link: unknown) {
  if (!isRecord(link) || !link.type || !link.value) {
    return;
  }
  switch (link.type) {
    case 'page':
      window.location.assign(String(link.value));
      return;
    case 'url':
      window.location.assign(String(link.value));
      return;
    case 'phone':
      window.location.assign(`tel:${String(link.value)}`);
      return;
    case 'miniProgram':
      window.location.assign(String(link.value));
      return;
    default:
      return;
  }
}

function splitProps(source: Record<string, unknown>) {
  const props = { ...source };
  const style: Record<string, string | number> = {};

  for (const key of STYLE_KEYS) {
    const value = props[key];
    if (typeof value === 'string' || typeof value === 'number') {
      style[key] = value;
      delete props[key];
    }
  }

  return { props, style };
}

function toBackendNode(item: PuckContentItem, zones: Record<string, PuckContentItem[]> = {}): BackendPageNode {
  const mergedProps = { ...item.props };
  const nodeId = typeof mergedProps.id === 'string' && mergedProps.id ? mergedProps.id : createNodeId(item.type.toLowerCase());
  delete mergedProps.id;

  const { props, style } = splitProps(mergedProps);
  const paymentChannel = props.paymentChannel ?? 'wechat_pay';
  const orderSourceMode = props.orderSourceMode ?? 'current_order';

  const zoneChildren = getZoneNames(item.type).flatMap((zone) =>
    (zones[`${nodeId}:${zone}`] || []).map((child) => {
      const childNode = toBackendNode(child, zones);
      return {
        ...childNode,
        layout: {
          ...childNode.layout,
          zone,
        },
      };
    }),
  );

  let backendProps: Record<string, unknown> = props;
  if (item.type === 'PaymentButton') {
    backendProps = {
      paymentChannel,
      orderSource: {
        mode: orderSourceMode,
        customAmount: props.customAmount,
      },
      successRedirect: props.successRedirect || '/success',
      buttonText: props.buttonText || '立即支付',
    };
  }

  if (item.type === 'FreightCalculator') {
    backendProps = {
      templateId: props.templateId ? Number(props.templateId) : undefined,
      defaultProvince: props.defaultProvince || '广东',
      city: props.city || '',
      district: props.district || '',
      totalPiece: props.totalPiece ?? 1,
      totalWeight: props.totalWeight ?? 1,
      displayLabel: props.displayLabel || '运费',
    };
  }

  return {
    id: nodeId,
    type: item.type,
    props: backendProps,
    style,
    layout: {},
    children: zoneChildren,
  };
}

function toPuckItem(node: BackendPageNode, zones: Record<string, PuckContentItem[]>): PuckContentItem {
  let item: PuckContentItem;

  if (node.type === 'PaymentButton') {
    const orderSource = (node.props.orderSource as Record<string, unknown> | undefined) ?? {};
    item = {
      type: 'PaymentButton',
      props: {
        id: node.id,
        paymentChannel: node.props.paymentChannel || 'wechat_pay',
        orderSourceMode: orderSource.mode || 'current_order',
        customAmount: orderSource.customAmount ?? 0,
        successRedirect: node.props.successRedirect || '/success',
        buttonText: node.props.buttonText || '立即支付',
        ...node.style,
      },
    };
  } else if (node.type === 'FreightCalculator') {
    item = {
      type: 'FreightCalculator',
      props: {
        id: node.id,
        templateId: node.props.templateId ?? undefined,
        defaultProvince: node.props.defaultProvince || '广东',
        city: node.props.city || '',
        district: node.props.district || '',
        totalPiece: node.props.totalPiece ?? 1,
        totalWeight: node.props.totalWeight ?? 1,
        displayLabel: node.props.displayLabel || '运费',
        ...node.style,
      },
    };
  } else {
    item = {
      type: node.type as PuckContentItem['type'],
      props: {
        id: node.id,
        ...node.props,
        ...node.style,
      },
    };
  }

  getZoneNames(node.type).forEach((zone) => {
    const zoneKey = `${node.id}:${zone}`;
    const zoneChildren = node.children.filter((child) => String(child.layout?.zone || zone) === zone);
    if (zoneChildren.length) {
      zones[zoneKey] = zoneChildren.map((child) => toPuckItem(child, zones));
    }
  });

  return item;
}

export function createDefaultSchema(): PageSchema {
  return {
    id: 'page_root',
    type: 'Page',
    props: { title: '新页面' },
    style: {
      backgroundColor: '#f5f7fa',
      minHeight: 640,
      padding: 16,
    },
    layout: {},
    children: [],
  };
}

export function backendSchemaToPuckData(schema?: PageSchema | null): PuckPageData {
  const safeSchema = schema ?? createDefaultSchema();
  const zones: Record<string, PuckContentItem[]> = {};
  return {
    root: {
      props: {
        ...safeSchema.props,
        ...safeSchema.style,
      },
    },
    content: safeSchema.children.map((item) => toPuckItem(item, zones)),
    zones,
  };
}

export function puckDataToBackendSchema(data: PuckPageData): PageSchema {
  const rootValues = { ...(data.root.props ?? {}) };
  const { props, style } = splitProps(rootValues);

  return {
    id: 'page_root',
    type: 'Page',
    props,
    style,
    layout: {},
    children: data.content.map((item) => toBackendNode(item, data.zones ?? {})),
  };
}

export function extractNavigationFromPuckData(data: PuckPageData): PageNavigationConfig | null {
  const bottomNavigation = data.content.find((item) => item.type === 'BottomNavigation');
  if (!bottomNavigation) {
    return null;
  }
  const props = bottomNavigation.props;
  if (props.source !== 'manual') {
    return null;
  }
  return normalizeNavigationConfig({
    tabs: props.tabs,
    activeColor: props.activeColor,
    inactiveColor: props.inactiveColor,
    defaultActive: props.defaultActive,
    backgroundColor: props.backgroundColor,
  });
}

function CarouselBlock(props: CarouselBlockProps) {
  const slides = Array.isArray(props.slides) ? props.slides : [];

  if (!slides.length) {
    return <Empty description="请配置轮播图图片" />;
  }

  return (
    <Carousel autoplay autoplaySpeed={Number(props.interval) || 3000} dots={props.indicatorStyle !== 'none'}>
      {slides.map((slide, index) => (
        <div key={`${slide.imageUrl || 'slide'}-${index}`}>
          <div className="carousel-slide">
            <img src={slide.imageUrl} alt={slide.alt || `slide-${index + 1}`} />
          </div>
        </div>
      ))}
    </Carousel>
  );
}

function ProductListBlock(props: ProductListBlockProps) {
  const limit = Number(props.limit) || 6;
  const columns = Math.min(Number(props.columns) || 2, 4);
  const dataSource = String(props.dataSource || props.source || 'newest');
  const categoryId = props.categoryId ? Number(props.categoryId) : undefined;
  const productIds =
    Array.isArray(props.productIds)
      ? props.productIds.map((item) => Number(item)).filter((item) => Number.isFinite(item) && item > 0)
      : typeof props.productIds === 'string'
        ? props.productIds.split(',').map((item) => Number(item.trim())).filter((item) => Number.isFinite(item) && item > 0)
        : [];

  const productsQuery = useQuery({
    queryKey: ['editor-products', dataSource, categoryId, productIds.join(','), limit],
    queryFn: () =>
      productsApi.listProducts({
        page: 1,
        page_size: limit,
        category_id: dataSource === 'category' ? categoryId : undefined,
        ids: productIds.length ? productIds : undefined,
        marketing_source: dataSource === 'promotion' || dataSource === 'seckill' ? dataSource : undefined,
        recommend: dataSource === 'recommend' || dataSource === 'recommended' ? true : undefined,
        sort: dataSource === 'newest' || dataSource === 'latest' ? 'newest' : dataSource === 'recommend' || dataSource === 'recommended' ? 'sales' : undefined,
        status: 'active',
      }),
  });

  if (productsQuery.isLoading) {
    return (
      <div className="block-loading">
        <Spin />
      </div>
    );
  }

  if (productsQuery.isError) {
    return (
      <Space direction="vertical" style={{ width: '100%' }}>
        <Alert type="warning" showIcon message="商品列表加载失败，已回退到示例数据。" />
        <ProductGrid products={PREVIEW_PRODUCTS.slice(0, limit)} columns={columns} />
      </Space>
    );
  }

  const items = (productsQuery.data?.items || []).length ? productsQuery.data?.items || [] : PREVIEW_PRODUCTS.slice(0, limit);
  return <ProductGrid products={items} columns={columns} badgeDisplay={String(props.badgeDisplay || 'auto')} priceDisplay={String(props.priceDisplay || 'best')} />;
}

function TextBlock(props: TextBlockProps) {
  const style: React.CSSProperties = {
    fontSize: toFiniteNumber(props.fontSize, 16),
    color: typeof props.color === 'string' ? props.color : '#1f1f1f',
    textAlign: (props.textAlign as React.CSSProperties['textAlign']) || 'left',
  };

  return <div style={style}>{String(props.text || '请输入文本内容')}</div>;
}

function ImageBlock(props: ImageBlockProps) {
  if (!props.src) {
    return <Empty description="请配置图片地址" />;
  }

  const image = <Image src={String(props.src)} alt="装修图片" width="100%" preview={false} />;
  if (props.link) {
    return (
      <a href={String(props.link)} target="_blank" rel="noreferrer">
        {image}
      </a>
    );
  }
  return image;
}

function StorefrontTagBlock(props: StorefrontTagBlockProps) {
  const [libraryTag, setLibraryTag] = useState<Awaited<ReturnType<typeof tagsApi.getTag>> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    if (props.tagSource !== 'library' || !props.libraryTagId) {
      setLibraryTag(null);
      setError(null);
      return;
    }
    setLoading(true);
    setError(null);
    tagsApi
      .getTag(Number(props.libraryTagId))
      .then((tag) => {
        if (!cancelled) {
          setLibraryTag(tag);
        }
      })
      .catch((requestError) => {
        if (!cancelled) {
          setError(requestError instanceof Error ? requestError.message : '标签加载失败');
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [props.libraryTagId, props.tagSource]);

  if (loading) {
    return <Spin size="small" />;
  }
  if (error) {
    return <Alert type="warning" showIcon message={error} />;
  }

  const text = props.tagSource === 'library' ? libraryTag?.name || '标签库标签' : String(props.text || '标签');
  const color = props.tagSource === 'library' ? libraryTag?.color || String(props.color || 'blue') : String(props.color || 'blue');
  const fontSize = props.size === 'small' ? 12 : props.size === 'large' ? 16 : 14;
  const padding = props.size === 'small' ? '0 6px' : props.size === 'large' ? '4px 12px' : '2px 10px';

  return (
    <Tag
      color={color.startsWith('#') ? undefined : color}
      style={{
        backgroundColor: color.startsWith('#') ? color : undefined,
        color: '#ffffff',
        borderRadius: props.shape === 'round' ? 999 : 6,
        fontSize,
        lineHeight: 1.6,
        padding,
        marginInlineEnd: 0,
      }}
    >
      {text}
    </Tag>
  );
}

function ScrollNoticeBlock(props: ScrollNoticeBlockProps) {
  const [apiMessages, setApiMessages] = useState<Array<{ text: string; link?: AnnouncementLink | null }>>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    if (props.source !== 'api') {
      setApiMessages([]);
      setError(null);
      return;
    }
    setLoading(true);
    setError(null);
    announcementsApi
      .listEnabledAnnouncements()
      .then((items) => {
        if (!cancelled) {
          setApiMessages(items.map((item) => ({ text: item.content, link: item.link })));
        }
      })
      .catch((requestError) => {
        if (!cancelled) {
          setError(requestError instanceof Error ? requestError.message : '公告加载失败');
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [props.source]);

  if (loading) {
    return <Spin size="small" />;
  }
  if (error) {
    return <Alert type="warning" showIcon message={error} />;
  }

  const noticeItems =
    props.source === 'api'
      ? apiMessages
      : Array.isArray(props.messages)
        ? props.messages
            .filter((item) => isRecord(item) && item.text)
            .map((item) => ({ text: String(item.text), link: isRecord(item.link) ? item.link : null }))
        : [];

  if (!noticeItems.length) {
    return <Empty description="暂无公告内容" />;
  }

  const direction = props.direction === 'up' ? 'up' : 'left';
  const fontSize = toFiniteNumber(props.fontSize, 14);
  const gap = Number(props.gap || 32);
  const backgroundColor = String(props.backgroundColor || '#fffbe6');
  const textColor = String(props.textColor || '#d48806');
  const speed = Math.max(Number(props.speed || 30), 1);
  const shouldAnimate = noticeItems.length > 1;
  const duplicatedItems = shouldAnimate ? [...noticeItems, ...noticeItems] : noticeItems;
  const horizontalDistance = Math.max(
    noticeItems.reduce((sum, item) => sum + item.text.length * fontSize * 0.75 + gap, 0),
    320,
  );
  const verticalDistance = Math.max(noticeItems.length * (fontSize + gap + 12), 120);
  const duration = (direction === 'left' ? horizontalDistance : verticalDistance) / speed;

  return (
    <div
      className={`scroll-notice-shell ${direction === 'up' ? 'scroll-notice-vertical' : 'scroll-notice-horizontal'} ${shouldAnimate ? '' : 'scroll-notice-static'}`}
      style={{
        backgroundColor,
        color: textColor,
        ['--scroll-duration' as string]: `${Math.max(duration, 6)}s`,
        ['--scroll-gap' as string]: `${gap}px`,
        ['--scroll-font-size' as string]: `${fontSize}px`,
      }}
    >
      {props.showIcon ? <NotificationOutlined className="scroll-notice-icon" /> : null}
      <div className="scroll-notice-viewport">
        <div className="scroll-notice-track">
          {duplicatedItems.map((item, index) => (
            <div
              key={`${item.text}-${index}`}
              className="scroll-notice-item"
              role={item.link ? 'link' : undefined}
              tabIndex={item.link ? 0 : undefined}
              onClick={() => (item.link ? navigateByLink(item.link) : undefined)}
              onKeyDown={(event) => {
                if (item.link && (event.key === 'Enter' || event.key === ' ')) {
                  event.preventDefault();
                  navigateByLink(item.link);
                }
              }}
            >
              {item.text}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function BottomNavigationBlock(props: BottomNavigationBlockProps) {
  const source = props.source === 'page' ? 'page' : 'manual';
  const isPublishedRuntime = window.location.pathname.startsWith('/pages/');
  const navigationQuery = useQuery({
    queryKey: ['editor-page-navigation', props.pageId],
    enabled: source === 'page' && Boolean(props.pageId),
    queryFn: () => (isPublishedRuntime ? pagesApi.getPublishedPageNavigation(Number(props.pageId)) : pagesApi.getPageNavigation(Number(props.pageId))),
  });

  if (navigationQuery.isLoading) {
    return (
      <div className="block-loading">
        <Spin />
      </div>
    );
  }

  if (navigationQuery.isError) {
    return <Alert type="warning" showIcon message="底部导航加载失败，请检查页面导航配置。" />;
  }

  const navigation = source === 'page'
    ? normalizeNavigationConfig(navigationQuery.data)
    : normalizeNavigationConfig({
        tabs: props.tabs,
        activeColor: props.activeColor,
        inactiveColor: props.inactiveColor,
        defaultActive: props.defaultActive,
        backgroundColor: props.backgroundColor,
      });

  return (
    <div
      style={{
        position: 'relative',
        width: '100%',
        background: navigation.backgroundColor,
        borderTop: '1px solid #f0f0f0',
        borderRadius: 12,
        padding: '8px 12px',
      }}
    >
      <Row justify="space-around" align="middle">
        {navigation.tabs.map((tab, index) => {
          const active = index === navigation.defaultActive;
          const color = active ? navigation.activeColor : navigation.inactiveColor;
          return (
            <Col key={`${tab.label}-${index}`} flex={1}>
              <Space direction="vertical" size={4} style={{ width: '100%', alignItems: 'center', color, cursor: isPublishedRuntime ? 'pointer' : 'default' }} onClick={() => (isPublishedRuntime ? navigateByLink(tab.link) : undefined)}>
                <span style={{ fontSize: 18 }}>{getBottomNavIcon(tab.icon)}</span>
                <span style={{ fontSize: 12 }}>{tab.label}</span>
              </Space>
            </Col>
          );
        })}
      </Row>
    </div>
  );
}

function CountdownTimerBlock(props: CountdownTimerBlockProps) {
  const resolveDeadline = () => {
    if (typeof props.endTime === 'number') {
      return props.endTime;
    }
    if (typeof props.endTime === 'string' && props.endTime) {
      return new Date(props.endTime).getTime();
    }
    return Date.now() + 24 * 60 * 60 * 1000;
  };

  const [display, setDisplay] = useState('00:00:00');

  useEffect(() => {
    const update = () => {
      const diff = resolveDeadline() - Date.now();
      if (diff <= 0) {
        setDisplay('00:00:00');
        return;
      }
      const totalSeconds = Math.floor(diff / 1000);
      const hours = String(Math.floor(totalSeconds / 3600)).padStart(2, '0');
      const minutes = String(Math.floor((totalSeconds % 3600) / 60)).padStart(2, '0');
      const seconds = String(totalSeconds % 60).padStart(2, '0');
      setDisplay(`${hours}:${minutes}:${seconds}`);
    };
    update();
    const timer = window.setInterval(update, 1000);
    return () => window.clearInterval(timer);
  }, [props.endTime]);

  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }}>
        <div className="content-strong">{String(props.title || '活动倒计时')}</div>
        <div className="card-price">{display}</div>
      </Space>
    </Card>
  );
}

function CouponCardBlock(props: CouponCardBlockProps) {
  const templateId = Number(props.couponTemplateId || 0);
  const templateQuery = useQuery({
    queryKey: ['editor-coupon-template', templateId],
    queryFn: () => couponTemplatesApi.getCouponTemplate(templateId),
    enabled: Boolean(templateId),
  });

  const template = (templateQuery.data as CouponTemplate | undefined) || null;
  const title = template?.name || String(props.title || '示例优惠券');
  const subtitle = template?.description || String(props.subtitle || '编辑器未连接后端时显示示例券');
  const condition = template ? (Number(template.min_order_amount || 0) > 0 ? `满 ${formatMoney(template.min_order_amount)} 可用` : '无门槛') : '无门槛';
  const validText = template ? `领券后 ${template.valid_days} 天内有效` : '领券后 7 天内有效';
  const valueText = template ? (template.type === 'rate' ? `${template.value}% off` : formatMoney(template.value)) : formatMoney(20);

  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }}>
        {templateQuery.isError ? <Alert type="info" showIcon message="优惠券接口不可用，已展示示例券。" /> : null}
        <div className="content-strong">{title}</div>
        <div className="card-price">{valueText}</div>
        <div className="content-muted">{condition}</div>
        <div className="content-muted">{validText}</div>
        <Button type="primary" block disabled>
          领取
        </Button>
        <div className="content-muted">{subtitle}</div>
      </Space>
    </Card>
  );
}

function ImageUploadBlock(props: ImageUploadBlockProps) {
  const maxCount = Math.max(1, Number(props.maxCount || 1));
  const maxSize = Math.max(1, Number(props.maxSize || 5));
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">{String(props.label || '图片上传')}</div>
        <div className="content-muted">
          {Boolean(props.required) ? '必填' : '选填'} / 最多 {maxCount} 张 / 单张不超过 {maxSize} MB
        </div>
        <Space wrap size={[8, 8]}>
          {Array.from({ length: Math.min(maxCount, 3) }, (_, index) => (
            <div
              key={`basic-upload-preview-${index}`}
              style={{
                width: 72,
                height: 72,
                borderRadius: 12,
                border: '1px dashed #d9d9d9',
                background: '#fafafa',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#8c8c8c',
              }}
            >
              图{index + 1}
            </div>
          ))}
          <Button>{String(props.accept || '选择图片')}</Button>
        </Space>
      </Space>
    </Card>
  );
}

function SearchBarBlock(props: SearchBarBlockProps) {
  return (
    <Space.Compact style={{ width: '100%' }}>
      <Input disabled value="" placeholder={String(props.placeholder || '搜索商品')} />
      <Button type="primary" disabled>
        搜索
      </Button>
    </Space.Compact>
  );
}

function SpacerBlock(props: Record<string, unknown>) {
  const height = Number(props.height || 16);
  return (
    <div
      style={{
        height,
        borderRadius: 8,
        border: '1px dashed #d9d9d9',
        background: 'repeating-linear-gradient(135deg, #fafafa, #fafafa 8px, #f0f0f0 8px, #f0f0f0 16px)',
      }}
    />
  );
}

function GridBlock(props: Record<string, unknown> & { puck?: { renderDropZone: (props: { zone: string; className?: string; minEmptyHeight?: number }) => ReactNode } }) {
  const columns = Math.max(1, Math.min(Number(props.columns) || 2, 4));
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-muted">网格布局：{columns} 列</div>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))`,
            gap: 12,
            width: '100%',
          }}
        >
          {props.puck?.renderDropZone({
            zone: GRID_ZONE,
            className: 'form-dropzone',
            minEmptyHeight: 96,
          })}
        </div>
      </Space>
    </Card>
  );
}

function QuickEntryGridBlock(props: Record<string, unknown>) {
  const items = Array.isArray(props.items) ? props.items.slice(0, 4) : [];
  const columns = Math.max(2, Math.min(Number(props.columns) || 4, 4));
  const variant = toPresetVariant(props.variant);
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">{String(props.title || '快捷入口')}</div>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))`,
            gap: 8,
          }}
        >
          {items.map((item, index) => {
            const current = (item && typeof item === 'object') ? item as Record<string, unknown> : {};
            return (
              <Card key={`quick-entry-${index}`} size="small" styles={{ body: getPresetCardStyle(variant) }}>
                <Space direction="vertical" size={4} style={{ width: '100%' }}>
                  <Space size={6} align="center" wrap>
                    <Tag color="processing">{resolvePresetIcon(current.icon)}</Tag>
                    {current.badgeText ? <Tag color={String(current.badgeTone || 'red')}>{String(current.badgeText)}</Tag> : null}
                    {Number(current.unreadCount || 0) > 0 ? <Tag color="red">{Number(current.unreadCount || 0) > 99 ? '99+' : String(current.unreadCount)}</Tag> : null}
                  </Space>
                  <Typography.Text strong>{String(current.label || `入口${index + 1}`)}</Typography.Text>
                  <Typography.Text type="secondary">{String(current.subtitle || current.icon || '快捷跳转')}</Typography.Text>
                </Space>
              </Card>
            );
          })}
        </div>
      </Space>
    </Card>
  );
}

function ServiceGuaranteeBarBlock(props: Record<string, unknown>) {
  const items = Array.isArray(props.items) ? props.items.slice(0, 4) : [];
  const columns = Math.max(2, Math.min(Number(props.columns) || 4, 4));
  const variant = toPresetVariant(props.variant);
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">{String(props.title || '服务保障')}</div>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))`,
            gap: 8,
          }}
        >
          {items.map((item, index) => {
            const current = (item && typeof item === 'object') ? item as Record<string, unknown> : {};
            return (
              <Card key={`service-item-${index}`} size="small" styles={{ body: getPresetCardStyle(variant) }}>
                <Space direction="vertical" size={4} style={{ width: '100%' }}>
                  <Space size={6} align="center" wrap>
                    <Tag color="processing">{resolvePresetIcon(current.icon)}</Tag>
                    {String(current.action || 'none') !== 'none' ? <Tag color="magenta">{String(current.action || '')}</Tag> : null}
                  </Space>
                  <Typography.Text strong>{String(current.title || `保障${index + 1}`)}</Typography.Text>
                  <Typography.Text type="secondary">{String(current.description || current.icon || '服务说明')}</Typography.Text>
                </Space>
              </Card>
            );
          })}
        </div>
      </Space>
    </Card>
  );
}

function MarketingZoneBlock(props: MarketingZoneBlockProps, marketingSource: 'promotion' | 'seckill') {
  const limit = Number(props.limit) || 6;
  const columns = Math.min(Number(props.columns) || 2, 4);
  const title = String(props.title || (marketingSource === 'promotion' ? '活动优惠专区' : '活动秒杀专区'));
  const subtitle = String(
    props.subtitle
      || (marketingSource === 'promotion'
        ? '自动承接后台指定商品优惠，展示优惠标签、划线价与优惠价。'
        : '自动聚合后台秒杀活动，商品卡展示秒杀标签、原价和秒杀价。'),
  );
  const coverImage = typeof props.coverImage === 'string' ? props.coverImage : '';
  const moreText = String(props.moreText || '查看更多');

  const productsQuery = useQuery({
    queryKey: ['editor-marketing-zone-products', marketingSource, limit],
    queryFn: () =>
      productsApi.listProducts({
        page: 1,
        page_size: limit,
        marketing_source: marketingSource,
        status: 'active',
        sort: 'newest',
      }),
  });

  const items = (productsQuery.data?.items || []).length ? productsQuery.data?.items || [] : PREVIEW_PRODUCTS.slice(0, limit);
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        {coverImage ? <Image src={coverImage} alt={title} width="100%" height={140} preview={false} style={{ objectFit: 'cover', borderRadius: 16 }} /> : null}
        <Space align="start" style={{ width: '100%', justifyContent: 'space-between' }}>
          <Space direction="vertical" size={4}>
            <Typography.Text strong>{title}</Typography.Text>
            <Typography.Text type="secondary">{subtitle}</Typography.Text>
          </Space>
          <Tag color={marketingSource === 'promotion' ? 'gold' : 'magenta'}>{moreText}</Tag>
        </Space>
        {productsQuery.isLoading ? (
          <div className="block-loading">
            <Spin />
          </div>
        ) : productsQuery.isError ? (
          <Space direction="vertical" style={{ width: '100%' }}>
            <Alert type="warning" showIcon message="专区商品加载失败，已回退到示例数据。" />
            <ProductGrid products={PREVIEW_PRODUCTS.slice(0, limit)} columns={columns} badgeDisplay={String(props.badgeDisplay || marketingSource)} priceDisplay={String(props.priceDisplay || marketingSource)} />
          </Space>
        ) : (
          <ProductGrid products={items} columns={columns} badgeDisplay={String(props.badgeDisplay || marketingSource)} priceDisplay={String(props.priceDisplay || marketingSource)} />
        )}
      </Space>
    </Card>
  );
}

function PromotionZoneBlock(props: MarketingZoneBlockProps) {
  return MarketingZoneBlock(props, 'promotion');
}

function SeckillZoneBlock(props: MarketingZoneBlockProps) {
  return MarketingZoneBlock(props, 'seckill');
}

function ActivityFloorNavBlock(props: ActivityFloorNavBlockProps) {
  const items = Array.isArray(props.items) ? props.items.slice(0, 6) : [];
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <Typography.Text strong>{String(props.title || '活动楼层')}</Typography.Text>
        <Space wrap size={[8, 8]}>
          {items.length
            ? items.map((item, index) => (
              <Tag key={`activity-floor-nav-${index}`} color="red">
                {String(item.label || `楼层${index + 1}`)}
              </Tag>
            ))
            : <Empty description="请配置楼层项" image={Empty.PRESENTED_IMAGE_SIMPLE} />}
        </Space>
      </Space>
    </Card>
  );
}

function FormImageUploadBlock(props: Record<string, unknown>) {
  const maxImages = Math.max(1, Number(props.maxImages || 6));
  return (
    <FormFieldShell label={String(props.label || '图片上传')} required={Boolean(props.required)}>
      <Space wrap size={[8, 8]}>
        {Array.from({ length: Math.min(maxImages, 3) }, (_, index) => (
          <div
            key={`upload-preview-${index}`}
            style={{
              width: 72,
              height: 72,
              borderRadius: 12,
              border: '1px dashed #d9d9d9',
              background: '#fafafa',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#8c8c8c',
            }}
          >
            图{index + 1}
          </div>
        ))}
        <Button disabled>{`最多 ${maxImages} 张`}</Button>
      </Space>
    </FormFieldShell>
  );
}

function ProductImagesBlock(props: Record<string, unknown>) {
  const product = resolvePreviewProduct(props);
  const images = product.images?.length ? product.images : [product.cover_image || DEFAULT_IMAGE];
  return (
    <Carousel autoplay dots>
      {images.map((image, index) => (
        <div key={`${product.id}-${index}`}>
          <div className="carousel-slide">
            <img src={image || DEFAULT_IMAGE} alt={`${product.name}-${index + 1}`} />
          </div>
        </div>
      ))}
    </Carousel>
  );
}

function ProductPriceBlock(props: Record<string, unknown>) {
  const product = resolvePreviewProduct(props);
  const cardStyle = isRecord(props.cardStyle) ? props.cardStyle : {};
  return (
    <Card size="small" style={{ background: typeof cardStyle.backgroundColor === 'string' ? cardStyle.backgroundColor : undefined, borderRadius: Number(cardStyle.borderRadius || 12) }}>
      <Space direction="vertical" style={{ width: '100%' }} size={6}>
        <div className="card-price">{formatMoney(product.price)}</div>
        {product.market_price ? <div className="content-muted">划线价 {formatMoney(product.market_price)}</div> : null}
        <div className="content-strong">{product.name}</div>
        <div className="content-muted">{product.subtitle || '商品价格组件预览'}</div>
      </Space>
    </Card>
  );
}

function ProductSpecSelectorBlock(props: Record<string, unknown>) {
  const cardStyle = isRecord(props.cardStyle) ? props.cardStyle : {};
  const product = resolvePreviewProduct(props);
  return (
    <Card size="small" style={{ background: typeof cardStyle.backgroundColor === 'string' ? cardStyle.backgroundColor : undefined, borderRadius: Number(cardStyle.borderRadius || 12) }}>
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">{product.name}</div>
        <div className="content-muted">示例规格</div>
        <Space wrap>
          <Tag color="blue">黑色</Tag>
          <Tag color="default">白色</Tag>
          <Tag color="default">128G</Tag>
          <Tag color="default">256G</Tag>
        </Space>
      </Space>
    </Card>
  );
}

function AddToCartButtonBlock(props: Record<string, unknown>) {
  const action = props.action === 'buy_now' ? '立即购买' : '加入购物车';
  const text = String(props.buttonText || action);
  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Button type="primary" block>
        {text}
      </Button>
      <div className="content-muted">点击行为：{action}</div>
    </Space>
  );
}

function ProductDetailCoreBlock(props: Record<string, unknown>) {
  const product = resolvePreviewProduct(props);
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">{product.name}</div>
        <div className="card-price">{formatMoney(product.price)}</div>
        <div className="content-muted">{props.showDescription === false ? '已隐藏详情描述' : product.subtitle || '商品详情核心组件预览'}</div>
        <Space wrap>
          <Tag color="red">图集</Tag>
          <Tag color="blue">价格</Tag>
          <Tag color="purple">规格</Tag>
          {props.showReviews !== false ? <Tag color="gold">评价</Tag> : null}
          {props.showCartIcon !== false ? <Tag color="green">购物车角标</Tag> : null}
        </Space>
        <Space.Compact block>
          <Button>{String(props.addToCartText || '加入购物车')}</Button>
          <Button type="primary">{String(props.buyNowText || '立即购买')}</Button>
        </Space.Compact>
      </Space>
    </Card>
  );
}

function CartIconBlock(props: Record<string, unknown>) {
  return (
    <Tag color="red">
      🛒 {props.showLabel === false ? '' : String(props.label || '购物车')} · 3
    </Tag>
  );
}

function CartListBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">购物车列表</div>
        <div className="content-muted">支持数量调整、删除、全选与跳转结算。</div>
        <Card size="small">
          <div className="content-strong">轻奢托特包</div>
          <div className="content-muted">奶油白 / 标准款</div>
          <div className="card-price">{formatMoney(299)}</div>
        </Card>
        <Card size="small">
          <div className="content-strong">氛围香薰礼盒</div>
          <div className="content-muted">节日限定 / 2件</div>
          <div className="card-price">{formatMoney(159)}</div>
        </Card>
        <Button type="primary" block>{String(props.submitText || '去结算')}</Button>
      </Space>
    </Card>
  );
}

function UserMenuBlock(props: Record<string, unknown>) {
  return (
    <Card size="small" style={{ background: 'linear-gradient(135deg, #fff1f0, #ffffff)' }}>
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">个人中心菜单</div>
        <div className="content-muted">聚合资料、订单、优惠券、收藏、地址与反馈入口。</div>
        <Space wrap>
          <Tag color="red">订单</Tag>
          <Tag color="gold">优惠券</Tag>
          <Tag color="blue">地址</Tag>
          <Tag color="purple">收藏</Tag>
          <Tag color="default">反馈</Tag>
        </Space>
        {props.showLoginButton === false ? null : <Button block>登录 / 退出</Button>}
      </Space>
    </Card>
  );
}

function LoginPanelBlock(props: Record<string, unknown>) {
  return (
    <Card size="small" style={{ background: 'linear-gradient(180deg, #fff7f5, #ffffff)' }}>
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <Tag color="red">{String(props.badgeText || '会员中心')}</Tag>
        <div className="content-strong">{String(props.title || '欢迎登录商城')}</div>
        <div className="content-muted">{String(props.subtitle || '登录后即可同步订单、购物车、优惠券与会员资料。')}</div>
        <Card size="small">
          <Space direction="vertical" style={{ width: '100%' }} size="small">
            <Input disabled value={String(props.identifierPlaceholder || '请输入用户名或邮箱')} />
            <Input.Password disabled value="******" placeholder={String(props.passwordPlaceholder || '请输入密码')} />
          </Space>
        </Card>
        <div className="content-muted">
          <input type="checkbox" checked readOnly style={{ marginRight: 8 }} />
          我已阅读并同意《用户协议》《隐私政策》及平台服务条款
        </div>
        <Button type="primary" block>{String(props.submitText || '立即登录')}</Button>
        <div className="content-muted">{String(props.footerPrefix || '还没有账号？')} {String(props.footerActionText || '去注册')}</div>
      </Space>
    </Card>
  );
}

function OrderListBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">订单列表</div>
        <div className="content-muted">默认筛选：{String(props.defaultStatus || '全部订单')}</div>
        <Card size="small">
          <div className="content-strong">NO20260512001</div>
          <div className="content-muted">待支付 · 轻奢托特包</div>
          <div className="card-price">{formatMoney(299)}</div>
        </Card>
        <Card size="small">
          <div className="content-strong">NO20260512002</div>
          <div className="content-muted">待收货 · 香薰礼盒</div>
          <div className="card-price">{formatMoney(159)}</div>
        </Card>
      </Space>
    </Card>
  );
}

function OrderDetailCoreBlock() {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">订单详情核心</div>
        <div className="content-muted">展示订单状态、商品明细、金额汇总、物流与售后入口。</div>
        <Card size="small">
          <div className="content-strong">NO20260512001</div>
          <div className="content-muted">待支付 · 物流待生成</div>
          <div className="card-price">{formatMoney(299)}</div>
        </Card>
        <Space.Compact block>
          <Button>取消订单</Button>
          <Button type="primary">立即支付</Button>
        </Space.Compact>
      </Space>
    </Card>
  );
}

function CheckoutCoreBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">订单结算核心</div>
        <div className="content-muted">整合地址、运费试算、商品清单与提交下单。</div>
        <Card size="small">
          <div className="content-strong">收货地址</div>
          <div className="content-muted">浙江省杭州市滨江区网商路 699 号</div>
        </Card>
        <Card size="small">
          <div className="content-strong">商品金额</div>
          <div className="content-muted">运费实时试算</div>
          <div className="card-price">{formatMoney(458)}</div>
        </Card>
        <Button type="primary" block>{String(props.submitText || '提交订单')}</Button>
      </Space>
    </Card>
  );
}

function PointsMallCoreBlock(props: Record<string, unknown>) {
  return (
    <Card size="small" style={{ background: 'linear-gradient(135deg, #fff1f0, #ffffff)' }}>
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <Tag color="red">积分商城</Tag>
        <div className="content-strong">{String(props.title || '积分商城')}</div>
        <div className="content-muted">{String(props.subtitle || '支持积分商品浏览、筛选推荐和兑换入口。')}</div>
        <Card size="small">
          <div className="content-strong">当前积分 1280</div>
          <div className="content-muted">筛选：推荐排序 / 全部分类</div>
        </Card>
        <Card size="small">
          <div className="content-strong">轻奢保温杯</div>
          <div className="content-muted">限时推荐 · 即将售罄</div>
          <div className="card-price">199 积分</div>
        </Card>
      </Space>
    </Card>
  );
}

function PointsProductDetailCoreBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">积分商品详情核心</div>
        <div className="content-muted">展示积分价、划线价、兑换说明、规格和兑换按钮。</div>
        <Card size="small">
          <div className="content-strong">轻奢保温杯</div>
          <div className="content-muted">当前积分 1280</div>
          <div className="card-price">199 积分</div>
        </Card>
        <Button type="primary" block>{String(props.buyButtonText || '立即兑换')}</Button>
      </Space>
    </Card>
  );
}

function PointsCheckoutCoreBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">积分兑换结算核心</div>
        <div className="content-muted">整合地址、兑换商品、积分汇总与提交兑换。</div>
        <Card size="small">
          <div className="content-strong">收货地址</div>
          <div className="content-muted">杭州市滨江区网商路 699 号</div>
        </Card>
        <Card size="small">
          <div className="content-strong">兑换积分</div>
          <div className="content-muted">积分余额 1280</div>
          <div className="card-price">199 积分</div>
        </Card>
        <Button type="primary" block>{String(props.submitText || '提交兑换订单')}</Button>
      </Space>
    </Card>
  );
}

function PointsRecordsCoreBlock(props: Record<string, unknown>) {
  return (
    <Card size="small" style={{ background: 'linear-gradient(135deg, #fff1f0, #ffffff)' }}>
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">{String(props.title || '积分明细')}</div>
        <Card size="small">
          <div className="content-strong">积分兑换订单</div>
          <div className="content-muted">2026-05-13 18:23:00</div>
          <div className="card-price">-199</div>
        </Card>
        <Card size="small">
          <div className="content-strong">订单支付赠分</div>
          <div className="content-muted">2026-05-12 11:20:00</div>
          <div className="card-price">+30</div>
        </Card>
        <div className="content-muted">{String(props.emptyDescription || '下单赠分、积分兑换和后台调账记录会展示在这里。')}</div>
      </Space>
    </Card>
  );
}

function AfterSaleListBlock() {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">售后列表</div>
        <Space wrap>
          <Tag color="gold">待审核</Tag>
          <Tag color="blue">处理中</Tag>
          <Tag color="green">已完成</Tag>
        </Space>
        <Card size="small">
          <div className="content-strong">AS20260512001</div>
          <div className="content-muted">退货退款 · 轻奢托特包</div>
          <div className="content-muted">退款金额 {formatMoney(299)}</div>
        </Card>
      </Space>
    </Card>
  );
}

function CouponCenterBlock() {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">优惠券中心</div>
        <Card size="small">
          <div className="card-price">{formatMoney(50)}</div>
          <div className="content-strong">满 299 可用</div>
          <div className="content-muted">618 限时券</div>
        </Card>
      </Space>
    </Card>
  );
}

function FavoritesListBlock() {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">收藏列表</div>
        <Card size="small">
          <div className="content-strong">极简通勤双肩包</div>
          <div className="content-muted">黑色 / 标准款</div>
          <div className="card-price">{formatMoney(259)}</div>
        </Card>
        <Space.Compact block>
          <Button type="primary">加入购物车</Button>
          <Button>取消收藏</Button>
        </Space.Compact>
      </Space>
    </Card>
  );
}

function AddressBookBlock() {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">地址簿</div>
        <Card size="small">
          <div className="content-strong">动态页会员 13800000000</div>
          <div className="content-muted">浙江省杭州市滨江区网商路 699 号</div>
        </Card>
        <Space wrap>
          <Tag color="red">默认地址</Tag>
          <Tag>编辑</Tag>
          <Tag>删除</Tag>
          <Tag>设为默认</Tag>
        </Space>
      </Space>
    </Card>
  );
}

function AfterSaleDetailCoreBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">售后详情核心</div>
        <div className="content-muted">售后单号：AS20260512001</div>
        <div className="content-muted">状态：待用户寄回商品</div>
        <Space wrap>
          {props.showRefundTimeline === false ? null : <Tag color="blue">时间线</Tag>}
          {props.showLogisticsMap === false ? null : <Tag color="gold">物流轨迹</Tag>}
          {props.showRefundSection === false ? null : <Tag color="green">退款记录</Tag>}
          {props.showAddress === false ? null : <Tag color="purple">收货地址</Tag>}
          {props.showReturnAddress === false ? null : <Tag color="cyan">退货地址</Tag>}
          {props.showActionBar === false ? null : <Tag color="red">操作栏</Tag>}
        </Space>
        <Card size="small">
          <div className="content-strong">最近进度</div>
          <div className="content-muted">商家审核通过，请尽快寄回商品并填写物流单号。</div>
        </Card>
      </Space>
    </Card>
  );
}

function AfterSaleApplyFormBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">售后申请表单</div>
        <div className="content-muted">{`订单上下文：#${String(props.orderId || 'current')} / 子项 #${String(props.orderItemId || 'current')}`}</div>
        <Space wrap>
          <Tag color="gold">退货退款</Tag>
          <Tag color="blue">仅退款</Tag>
          <Tag color="purple">换货</Tag>
        </Space>
        <Input.TextArea rows={3} disabled placeholder="问题描述 / 图片凭证 / 退款金额" />
        <div className="content-muted">{`最多上传 ${Math.max(1, Number(props.maxImages || 6))} 张凭证`}</div>
        <Button type="primary" block disabled>
          {String(props.submitText || '提交申请')}
        </Button>
      </Space>
    </Card>
  );
}

function ReturnShipmentFormBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">退货寄件表单</div>
        <div className="content-muted">{`售后单：#${String(props.afterSaleId || 'current')}`}</div>
        <Card size="small">
          <div className="content-strong">签名退货地址</div>
          <div className="content-muted">浙江省杭州市滨江区网商路 699 号</div>
        </Card>
        <Input disabled placeholder="快递公司" />
        <Input disabled placeholder="快递单号" />
        <Button type="primary" block disabled>
          {String(props.submitText || '确认提交')}
        </Button>
      </Space>
    </Card>
  );
}

function AddressEditorBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">地址编辑器</div>
        <Input disabled placeholder="收货人" />
        <Input disabled placeholder="手机号" />
        <Input disabled placeholder="省 / 市 / 区" />
        <Input.TextArea rows={3} disabled placeholder="详细地址" />
        <Checkbox checked disabled>
          设为默认地址
        </Checkbox>
        <Button type="primary" block disabled>
          {String(props.submitText || '保存地址')}
        </Button>
      </Space>
    </Card>
  );
}

function ReviewSubmitCoreBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">评价提交核心</div>
        <div className="content-muted">待评价商品将自动按订单权限筛选，可在运行时选择具体 SKU。</div>
        <div style={{ color: '#faad14', fontSize: 24 }}>★★★★★</div>
        <Input.TextArea rows={4} disabled placeholder="请输入评价内容" />
        <div className="content-muted">{`最多上传 ${Math.max(1, Number(props.maxImages || 6))} 张图片`}</div>
        {props.showAnonymousOption === false ? null : <Checkbox checked={false} disabled>匿名评价</Checkbox>}
        <Button type="primary" block disabled>
          {String(props.submitText || '提交评价')}
        </Button>
      </Space>
    </Card>
  );
}

function ProfileEditorBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">个人资料编辑器</div>
        <Space align="center">
          <div
            style={{
              width: 56,
              height: 56,
              borderRadius: '50%',
              background: '#ff7875',
              color: '#ffffff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontWeight: 700,
            }}
          >
            U
          </div>
          <Button disabled>更换头像</Button>
        </Space>
        <Input disabled placeholder="昵称" value="动态页会员" />
        <Input disabled placeholder="手机号" value="13800000000" />
        <Button type="primary" block disabled>
          {String(props.saveText || '保存资料')}
        </Button>
      </Space>
    </Card>
  );
}

function ProductReviewsBlock(props: Record<string, unknown>) {
  const pageSize = Math.max(1, Number(props.pageSize || 10));
  const showSummary = props.showRatingSummary !== false;
  const showLoadMore = props.showLoadMore !== false;
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">{String(props.title || '商品评价')}</div>
        <div className="content-muted">默认排序：{props.sortBy === 'hot' ? '最热' : '最新'}</div>
        {showSummary ? (
          <Space direction="vertical" style={{ width: '100%' }} size={6}>
            <div className="card-price">{PREVIEW_REVIEW_SUMMARY.average_rating.toFixed(1)}</div>
            <div className="content-muted">{PREVIEW_REVIEW_SUMMARY.total_reviews} 条评价</div>
            {PREVIEW_REVIEW_SUMMARY.breakdown.map((item) => (
              <div key={`breakdown-${item.star}`} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span style={{ width: 36 }}>{item.star}星</span>
                <div style={{ flex: 1, height: 8, borderRadius: 999, background: '#f0f0f0', overflow: 'hidden' }}>
                  <div style={{ width: `${item.percentage}%`, height: '100%', background: '#1677ff' }} />
                </div>
                <span>{item.percentage}%</span>
              </div>
            ))}
          </Space>
        ) : null}
        {PREVIEW_REVIEWS.slice(0, Math.min(pageSize, 2)).map((review) => (
          <Card key={review.id} size="small">
            <Space direction="vertical" style={{ width: '100%' }} size={4}>
              <div className="content-strong">{review.author.nickname}</div>
              <div className="content-muted">{`${review.rating} 星 · ${review.created_at}`}</div>
              <div>{review.content}</div>
              <div className="content-muted">{`点赞 ${review.like_count}`}</div>
            </Space>
          </Card>
        ))}
        {showLoadMore ? <Button block disabled>加载更多</Button> : null}
      </Space>
    </Card>
  );
}

function ReviewSubmitFormBlock(props: Record<string, unknown>) {
  const maxImages = Math.max(1, Number(props.maxImages || 6));
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">{String(props.title || '发表评价')}</div>
        <div style={{ color: '#faad14', fontSize: 24 }}>★★★★★</div>
        <Input.TextArea rows={4} placeholder="请输入评价内容" disabled />
        <div className="content-muted">{`最多上传 ${maxImages} 张图片`}</div>
        {props.showAnonymousOption !== false ? <Checkbox checked={false} disabled>匿名评价</Checkbox> : null}
        <Button type="primary" block disabled>
          {String(props.submitText || '发表评价')}
        </Button>
      </Space>
    </Card>
  );
}

function FeedbackFormBlock(props: Record<string, unknown>) {
  const feedbackTypes = normalizeOptions(props.feedbackTypes).length
    ? normalizeOptions(props.feedbackTypes)
    : [
        { label: '建议', value: 'suggestion' },
        { label: '问题反馈', value: 'bug' },
        { label: '其他', value: 'other' },
      ];
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        <div className="content-strong">{String(props.title || '意见反馈')}</div>
        <Radio.Group disabled options={feedbackTypes} value={feedbackTypes[0]?.value} />
        <Input.TextArea rows={4} placeholder="请输入反馈内容" disabled />
        {props.showContactField !== false ? <Input disabled placeholder="手机号 / 邮箱" /> : null}
        {props.showImageUpload !== false ? <div className="content-muted">{`允许上传，最多 ${Math.max(1, Number(props.maxImages || 6))} 张`}</div> : null}
        <Button type="primary" block disabled>
          {String(props.submitText || '提交反馈')}
        </Button>
      </Space>
    </Card>
  );
}

function LikeButtonPreviewBlock(props: Record<string, unknown>) {
  const liked = Boolean(props.initialLiked);
  const icon = props.icon === 'thumb' ? '👍' : liked ? '♥' : '♡';
  return (
    <Tag color={liked ? 'red' : 'default'}>
      {icon} {props.showCount !== false ? Number(props.count || 12) : ''}
    </Tag>
  );
}

function AfterSaleEntryBlock(props: Record<string, unknown>) {
  const supportedTypes = Array.isArray(props.supportedTypes) ? props.supportedTypes : [];
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size={8}>
        <div className="content-strong">{String(props.title || '申请售后')}</div>
        <div className="content-muted">入口图标：{String(props.icon || 'service')}</div>
        <div className="content-muted">支持类型：{supportedTypes.length ? supportedTypes.join(' / ') : 'refund / return_refund / exchange'}</div>
        <Button type="primary" block>
          打开售后入口
        </Button>
      </Space>
    </Card>
  );
}

function AfterSaleProgressBlock(props: Record<string, unknown>) {
  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }} size={8}>
        <div className="content-strong">最近售后进度</div>
        <div className="content-muted">状态：商家审核通过，等待用户寄回商品</div>
        <div className="content-muted">退款时间线：{props.showRefundTimeline === false ? '隐藏' : '显示'}</div>
        <div className="content-muted">物流轨迹：{props.showLogisticsMap === false ? '隐藏' : '显示'}</div>
      </Space>
    </Card>
  );
}

function PaymentButtonBlock(props: Record<string, unknown>) {
  const amountLabel = props.orderSourceMode === 'custom_amount' ? `自定义金额 ￥${props.customAmount || 0}` : '当前订单金额';
  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Button type="primary" size="large" block>
        {String(props.buttonText || '立即支付')}
      </Button>
      <div className="content-muted">
        渠道：{props.paymentChannel === 'alipay' ? '支付宝' : '微信支付'} | 金额来源：{amountLabel}
      </div>
    </Space>
  );
}

function StorefrontButtonBlock(props: StorefrontButtonBlockProps) {
  const buttonType = props.type === 'danger' ? 'default' : props.type;
  const link = isRecord(props.link) ? props.link : {};
  const customStyle: CSSProperties = {
    backgroundColor: typeof props.backgroundColor === 'string' ? props.backgroundColor : undefined,
    color: typeof props.color === 'string' ? props.color : undefined,
    borderRadius: props.shape === 'round' ? 999 : props.borderRadius ? Number(props.borderRadius) : undefined,
    padding: typeof props.padding === 'string' ? props.padding : undefined,
    width: typeof props.width === 'string' || typeof props.width === 'number' ? props.width : undefined,
  };

  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Button type={buttonType} danger={props.type === 'danger'} size={props.size || 'middle'} style={customStyle}>
        {String(props.text || '按钮')}
      </Button>
      {link.type && link.value ? (
        <div className="content-muted">
          跳转：{String(link.type)} / {String(link.value)}
        </div>
      ) : null}
    </Space>
  );
}

function FormFieldShell({
  label,
  required,
  children,
}: {
  label: string;
  required?: boolean;
  children: ReactNode;
}) {
  return (
    <div className="form-field-shell" onMouseDownCapture={stopInteractiveCanvasMouseDown}>
      <div className="content-strong">
        {label}
        {required ? <span className="form-required-mark"> *</span> : null}
      </div>
      {children}
    </div>
  );
}

function FormInputBlock(props: Record<string, unknown>) {
  const form = useContext(FormPreviewContext);
  const name = String(props.name || 'inputField');
  useEffect(() => {
    form?.registerField({ name, label: String(props.label || '单行文本'), required: Boolean(props.required) });
  }, [form, name, props.label, props.required]);
  return (
    <FormFieldShell label={String(props.label || '单行文本')} required={Boolean(props.required)}>
      <Input
        value={String((form?.getValue(name) as string | undefined) || '')}
        placeholder={String(props.placeholder || '请输入')}
        onChange={(event) => form?.setValue(name, event.target.value)}
        style={{
          width: props.width ? Number(props.width) : undefined,
          fontSize: toOptionalFiniteNumber(props.fontSize),
        }}
      />
      {form?.errors[name] ? <div className="form-error-text">{form.errors[name]}</div> : null}
    </FormFieldShell>
  );
}

function FormTextareaBlock(props: Record<string, unknown>) {
  const form = useContext(FormPreviewContext);
  const name = String(props.name || 'textareaField');
  useEffect(() => {
    form?.registerField({ name, label: String(props.label || '多行文本'), required: Boolean(props.required) });
  }, [form, name, props.label, props.required]);
  return (
    <FormFieldShell label={String(props.label || '多行文本')} required={Boolean(props.required)}>
      <Input.TextArea value={String((form?.getValue(name) as string | undefined) || '')} rows={Number(props.rows) || 4} placeholder={String(props.placeholder || '请输入')} onChange={(event) => form?.setValue(name, event.target.value)} />
      {form?.errors[name] ? <div className="form-error-text">{form.errors[name]}</div> : null}
    </FormFieldShell>
  );
}

function FormRadioBlock(props: Record<string, unknown>) {
  const form = useContext(FormPreviewContext);
  const name = String(props.name || 'radioField');
  useEffect(() => {
    form?.registerField({ name, label: String(props.label || '单选项'), required: Boolean(props.required) });
  }, [form, name, props.label, props.required]);
  const options = normalizeOptions(props.options);
  return (
    <FormFieldShell label={String(props.label || '单选项')} required={Boolean(props.required)}>
      <Radio.Group value={form?.getValue(name) as string | undefined} options={options} onChange={(event) => form?.setValue(name, event.target.value)} />
      {form?.errors[name] ? <div className="form-error-text">{form.errors[name]}</div> : null}
    </FormFieldShell>
  );
}

function FormCheckboxBlock(props: Record<string, unknown>) {
  const form = useContext(FormPreviewContext);
  const name = String(props.name || 'checkboxField');
  useEffect(() => {
    form?.registerField({ name, label: String(props.label || '多选项'), required: Boolean(props.required) });
  }, [form, name, props.label, props.required]);
  const options = normalizeOptions(props.options);
  return (
    <FormFieldShell label={String(props.label || '多选项')} required={Boolean(props.required)}>
      <Checkbox.Group value={(form?.getValue(name) as string[] | undefined) || []} options={options} onChange={(value) => form?.setValue(name, value)} />
      {form?.errors[name] ? <div className="form-error-text">{form.errors[name]}</div> : null}
    </FormFieldShell>
  );
}

function FormSelectBlock(props: Record<string, unknown>) {
  const form = useContext(FormPreviewContext);
  const name = String(props.name || 'selectField');
  useEffect(() => {
    form?.registerField({ name, label: String(props.label || '下拉选择'), required: Boolean(props.required) });
  }, [form, name, props.label, props.required]);
  const options = normalizeOptions(props.options);
  return (
    <FormFieldShell label={String(props.label || '下拉选择')} required={Boolean(props.required)}>
      <Select
        value={form?.getValue(name) as string | string[] | undefined}
        mode={props.mode === 'multiple' ? 'multiple' : undefined}
        options={options}
        placeholder={String(props.placeholder || '请选择')}
        onChange={(value) => form?.setValue(name, value)}
        style={{ width: '100%' }}
      />
      {form?.errors[name] ? <div className="form-error-text">{form.errors[name]}</div> : null}
    </FormFieldShell>
  );
}

function FormBlock(props: Record<string, unknown> & { id?: string; puck?: { renderDropZone: (props: { zone: string; allow?: string[]; className?: string; minEmptyHeight?: number }) => ReactNode } }) {
  const action = isRecord(props.action) ? props.action : {};
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const fieldRegistryRef = useRef<Record<string, FormPreviewFieldMeta>>({});

  const contextValue = useMemo<FormPreviewContextValue>(
    () => ({
      values,
      errors,
      setValue(name, value) {
        setValues((current) => ({ ...current, [name]: value }));
        setErrors((current) => {
          if (!current[name]) {
            return current;
          }
          const next = { ...current };
          delete next[name];
          return next;
        });
      },
      getValue(name) {
        return values[name];
      },
      registerField(field) {
        fieldRegistryRef.current[field.name] = field;
      },
      setError(name, message) {
        setErrors((current) => {
          const next = { ...current };
          if (message) {
            next[name] = message;
          } else {
            delete next[name];
          }
          return next;
        });
      },
    }),
    [errors, values],
  );

  const handleSubmit = () => {
    const nextErrors: Record<string, string> = {};
    Object.values(fieldRegistryRef.current).forEach((field) => {
      if (!field.required) {
        return;
      }
      const value = values[field.name];
      const empty = value === undefined || value === null || value === '' || (Array.isArray(value) && value.length === 0);
      if (empty) {
        nextErrors[field.name] = `${field.label}为必填项`;
      }
    });
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) {
      return;
    }
    window.alert(JSON.stringify(values, null, 2));
  };

  return (
    <FormPreviewContext.Provider value={contextValue}>
      <Card size="small" title={String(props.title || '表单容器')} onMouseDownCapture={stopInteractiveCanvasMouseDown}>
        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <div className="form-dropzone-shell">
            {props.puck?.renderDropZone({
              zone: FORM_ZONE,
              allow: FORM_FIELD_TYPES,
              className: 'form-dropzone',
              minEmptyHeight: 96,
            })}
          </div>
          {props.showSubmit !== false ? (
            <Button type="primary" block onClick={handleSubmit}>
              {String(props.submitText || '提交')}
            </Button>
          ) : null}
          {action.type || action.value ? (
            <div className="content-muted">
              提交动作：{String(action.type || 'none')} {action.value ? `/ ${String(action.value)}` : ''}
            </div>
          ) : null}
        </Space>
      </Card>
    </FormPreviewContext.Provider>
  );
}

function ProductGrid({
  products,
  columns,
  badgeDisplay = 'auto',
  priceDisplay = 'best',
}: {
  products: Array<{
    id: number;
    name: string;
    price: string | number;
    cover_image?: string | null;
    promotion_preview?: { badge_text: string; discounted_price: string | number } | null;
    seckill_preview?: { label: string; seckill_price: string | number } | null;
  }>;
  columns: number;
  badgeDisplay?: string;
  priceDisplay?: string;
}) {
  const span = 24 / Math.max(1, Math.min(columns, 4));
  return (
    <Row gutter={[12, 12]}>
      {products.map((product) => (
        <Col key={product.id} span={span}>
          <Card hoverable size="small" cover={product.cover_image ? <img src={product.cover_image} alt={product.name} /> : undefined}>
            <Space size={6} wrap style={{ marginBottom: 8 }}>
              {badgeDisplay !== 'none' && product.promotion_preview ? <Tag color="gold">{product.promotion_preview.badge_text}</Tag> : null}
              {badgeDisplay !== 'none' && product.seckill_preview ? <Tag color="magenta">{product.seckill_preview.label}</Tag> : null}
            </Space>
            <div className="content-strong">{product.name}</div>
            <div className="card-price">
              ￥
              {priceDisplay === 'promotion' && product.promotion_preview
                ? product.promotion_preview.discounted_price
                : priceDisplay === 'seckill' && product.seckill_preview
                  ? product.seckill_preview.seckill_price
                  : priceDisplay === 'best'
                    ? Math.min(
                      Number(product.price || 0),
                      product.promotion_preview ? Number(product.promotion_preview.discounted_price || product.price) : Number(product.price || 0),
                      product.seckill_preview ? Number(product.seckill_preview.seckill_price || product.price) : Number(product.price || 0),
                    )
                    : product.price}
            </div>
          </Card>
        </Col>
      ))}
    </Row>
  );
}

function CategoryPageBlock(props: Record<string, unknown>) {
  const sourceMode = props.sourceMode === 'manual' ? 'manual' : 'auto';
  const clickAction = props.clickAction === 'jumpToPage' ? 'jumpToPage' : 'showProducts';
  const showMode = (props.showMode as 'tabs' | 'grid' | 'list') || 'tabs';
  const manualCategories = Array.isArray(props.manualCategories)
    ? props.manualCategories
        .map((item) =>
          isRecord(item)
            ? {
                id: Number(item.id || 0),
                name: String(item.name || ''),
                pagePath: item.pagePath ? String(item.pagePath) : '',
              }
            : null,
        )
        .filter((item): item is { id: number; name: string; pagePath: string } => Boolean(item && item.id && item.name))
    : [];

  const categoriesQuery = useQuery({
    queryKey: ['editor-category-page-categories', sourceMode],
    queryFn: () => productsApi.listStoreCategories(),
    enabled: sourceMode === 'auto',
  });

  const hasRemoteCategoryError = sourceMode === 'auto' && categoriesQuery.isError;
  const categories = (
    sourceMode === 'manual' ? manualCategories : categoriesQuery.data || (hasRemoteCategoryError ? PREVIEW_CATEGORIES : [])
  ) as Array<ProductCategory | { id: number; name: string; pagePath?: string }>;
  const [selectedCategoryId, setSelectedCategoryId] = useState<number | undefined>(undefined);
  const limit = Number(props.limit) || 6;
  const columns = Number(props.columns) || 3;
  const jumpPagePath = typeof props.jumpPagePath === 'string' ? props.jumpPagePath : '';

  useEffect(() => {
    if (!categories.length) {
      setSelectedCategoryId(undefined);
      return;
    }
    setSelectedCategoryId((current) => current ?? categories[0].id);
  }, [categories]);

  const countQueries = useQueries({
    queries: categories.map((category) => ({
      queryKey: ['editor-category-page-count', category.id],
      queryFn: () =>
        productsApi.listProducts({
          page: 1,
          page_size: 1,
          category_id: category.id,
          status: 'active',
        }),
      enabled: Boolean(props.showProductCount) && categories.length <= 12,
      staleTime: 60_000,
    })),
  });

  const countMap = useMemo(
    () =>
      Object.fromEntries(
        categories.map((category, index) => [category.id, countQueries[index]?.data?.total || 0]),
      ) as Record<number, number>,
    [categories, countQueries],
  );

  const productsQuery = useQuery({
    queryKey: ['editor-category-page-products', selectedCategoryId, limit],
    enabled: clickAction === 'showProducts' && Boolean(selectedCategoryId) && !hasRemoteCategoryError,
    queryFn: () =>
      productsApi.listProducts({
        page: 1,
        page_size: limit,
        category_id: selectedCategoryId,
        status: 'active',
      }),
  });

  const selectedCategory = categories.find((item) => item.id === selectedCategoryId);
  const renderCategoryLabel = (category: { id: number; name: string }) => (
    <Space size={8}>
      <span>{category.name}</span>
      {props.showProductCount ? <Tag color="blue">{countMap[category.id] || 0}</Tag> : null}
    </Space>
  );

  const handleCategoryClick = (category: { id: number; pagePath?: string }) => {
    setSelectedCategoryId(category.id);
  };

  const productPanel = (() => {
    if (clickAction === 'jumpToPage') {
      const target = selectedCategory && 'pagePath' in selectedCategory ? selectedCategory.pagePath || jumpPagePath : jumpPagePath;
      return (
        <Alert
          type="info"
          showIcon
          message={selectedCategory ? `当前分类：${selectedCategory.name}` : '请选择分类'}
          description={target ? `编辑器预览不执行真实跳转；运行时会跳转到 ${target} 并附带 categoryId 参数。` : '编辑器预览不执行真实跳转；运行时会按组件配置携带 categoryId 参数跳转。'}
        />
      );
    }
    if (hasRemoteCategoryError) {
      const previewItems = PREVIEW_PRODUCTS.filter((item) => !selectedCategoryId || item.category_id === selectedCategoryId).slice(0, limit);
      return (
        <Space direction="vertical" size="middle" style={{ width: '100%' }}>
          <Alert type="info" showIcon message="分类或商品接口不可用，已展示示例分类与示例商品。" />
          <ProductGrid products={previewItems.length ? previewItems : PREVIEW_PRODUCTS.slice(0, limit)} columns={columns} />
        </Space>
      );
    }
    if (productsQuery.isLoading) {
      return (
        <div className="block-loading">
          <Spin />
        </div>
      );
    }
    if (productsQuery.isError) {
      return <Alert type="warning" showIcon message="分类商品加载失败，请检查分类接口或代理配置。" />;
    }
    if (!(productsQuery.data?.items || []).length) {
      return <Empty description="当前分类暂无上架商品" />;
    }
    return <ProductGrid products={productsQuery.data?.items || []} columns={columns} />;
  })();

  if (categoriesQuery.isLoading) {
    return (
      <div className="block-loading">
        <Spin />
      </div>
    );
  }

  if (!categories.length) {
    return <Empty description="暂无可展示分类" />;
  }

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <h4 className="section-title">{String(props.title || '分类页')}</h4>
      {hasRemoteCategoryError ? <Alert type="info" showIcon message="分类接口不可用，已回退到示例分类预览。" /> : null}
      {showMode === 'tabs' ? (
        <>
          <Space wrap size={[8, 8]}>
            {categories.map((category) => (
              <Button
                key={category.id}
                type={selectedCategoryId === category.id ? 'primary' : 'default'}
                onClick={() => handleCategoryClick(category)}
              >
                {renderCategoryLabel(category)}
              </Button>
            ))}
          </Space>
          {productPanel}
        </>
      ) : null}
      {showMode === 'grid' ? (
        <>
          <Row gutter={[12, 12]}>
            {categories.map((category) => (
              <Col key={category.id} span={8}>
                <Card
                  hoverable
                  size="small"
                  className={selectedCategoryId === category.id ? 'category-card category-card-active' : 'category-card'}
                  onClick={() => handleCategoryClick(category)}
                >
                  {renderCategoryLabel(category)}
                </Card>
              </Col>
            ))}
          </Row>
          {productPanel}
        </>
      ) : null}
      {showMode === 'list' ? (
        <>
          <Space direction="vertical" style={{ width: '100%' }}>
            {categories.map((category) => (
              <Card
                key={category.id}
                size="small"
                className={selectedCategoryId === category.id ? 'category-card category-card-active' : 'category-card'}
                onClick={() => handleCategoryClick(category)}
              >
                {renderCategoryLabel(category)}
              </Card>
            ))}
          </Space>
          {productPanel}
        </>
      ) : null}
    </Space>
  );
}

function getCustomerServiceIcon(icon?: string) {
  if (icon === 'phone') {
    return <PhoneOutlined />;
  }
  if (icon === 'message') {
    return <MessageOutlined />;
  }
  return <CustomerServiceOutlined />;
}

function CustomerServiceButtonBlock(props: Record<string, unknown>) {
  const [panelOpen, setPanelOpen] = useState(false);
  const [draft, setDraft] = useState('');
  const messages: Array<{ id: string; sender: 'customer' | 'staff'; content: string }> = [
    { id: 'preview-msg-1', sender: 'staff', content: '您好，这里是在线客服，请问有什么可以帮您？' },
    { id: 'preview-msg-2', sender: 'customer', content: '我想咨询一下活动商品什么时候发货。' },
  ];

  const sendMessage = () => {
    const content = draft.trim();
    if (!content) {
      return;
    }
    setDraft('');
    window.alert(`编辑器预览不创建真实会话，仅模拟发送：${content}`);
  };

  const positionStyle: CSSProperties =
    props.position === 'left-bottom'
      ? { position: 'fixed', left: 24, bottom: 24, zIndex: 1200 }
      : { position: 'fixed', right: 24, bottom: 24, zIndex: 1200 };

  const panelStyle: CSSProperties =
    props.position === 'left-bottom'
      ? { position: 'fixed', left: 24, bottom: 88, zIndex: 1200, width: 340 }
      : { position: 'fixed', right: 24, bottom: 88, zIndex: 1200, width: 340 };

  return (
    <>
      <div style={positionStyle}>
        <Button
          type="primary"
          size="large"
          icon={getCustomerServiceIcon(typeof props.icon === 'string' ? props.icon : undefined)}
          style={{
            backgroundColor: typeof props.color === 'string' ? props.color : '#1677ff',
            borderColor: typeof props.color === 'string' ? props.color : '#1677ff',
            borderRadius: 999,
          }}
          onClick={() => setPanelOpen((current) => !current)}
        >
          {String(props.text || '在线客服')}
        </Button>
      </div>
      {panelOpen ? (
        <Card
          title="在线客服"
          extra={<Tag color="default">preview</Tag>}
          style={panelStyle}
          className="customer-service-panel"
        >
          <Space direction="vertical" style={{ width: '100%' }} size="middle">
            <Alert type="info" showIcon message="编辑器预览使用静态客服示例，不会创建真实会话。" />
            <div className="content-muted">工作时间：09:00-18:00</div>
            <div className="customer-service-messages">
              {messages.length ? (
                messages.map((message) => (
                  <div
                    key={message.id}
                    className={message.sender === 'customer' ? 'customer-service-bubble customer-service-bubble-self' : 'customer-service-bubble'}
                  >
                    <div>{message.content}</div>
                  </div>
                ))
              ) : (
                <Empty description="暂无消息记录" image={Empty.PRESENTED_IMAGE_SIMPLE} />
              )}
            </div>
            <Space.Compact style={{ width: '100%' }}>
              <Input
                value={draft}
                placeholder="请输入消息内容"
                onChange={(event) => setDraft(event.target.value)}
                onPressEnter={(event) => {
                  event.preventDefault();
                  sendMessage();
                }}
              />
              <Button type="primary" onClick={sendMessage}>
                发送
              </Button>
            </Space.Compact>
          </Space>
        </Card>
      ) : null}
    </>
  );
}

function FreightCalculatorBlock(props: Record<string, unknown>) {
  const [templateId, setTemplateId] = useState(Number(props.templateId) || 0);
  const [province, setProvince] = useState(String(props.defaultProvince || '广东'));
  const city = String(props.city || '');
  const district = String(props.district || '');
  const [totalPiece, setTotalPiece] = useState(Number(props.totalPiece) || 1);
  const [totalWeight, setTotalWeight] = useState(Number(props.totalWeight) || 1);

  const freightTemplatesQuery = useQuery({
    queryKey: ['editor-freight-templates'],
    queryFn: () => logisticsApi.listFreightTemplates({ page: 1, page_size: 100 }),
  });
  const templateOptions = (freightTemplatesQuery.data?.items || []).map((item: { id: number; name: string; billing_type: 'by_piece' | 'by_weight' }) => ({
    label: item.name,
    value: item.id,
    billing_type: item.billing_type,
  }));
  const selectedTemplateId = templateId || Number(props.templateId || templateOptions[0]?.value || 0);
  const selectedTemplate = templateOptions.find((item: { value: number }) => item.value === selectedTemplateId);

  const freightQuery = useQuery({
    queryKey: ['editor-freight-calc', selectedTemplateId, province, city, district, totalPiece, totalWeight],
    enabled: Boolean(selectedTemplateId),
    queryFn: () =>
      logisticsApi.calculateFreight({
        template_id: selectedTemplateId,
        province,
        city,
        district,
        total_piece: selectedTemplate?.billing_type === 'by_piece' ? totalPiece : undefined,
        total_weight: selectedTemplate?.billing_type === 'by_weight' ? totalWeight : undefined,
      }),
  });

  const result = freightQuery.data as FreightCalculateResult | undefined;

  return (
    <Card size="small">
      <Space direction="vertical" style={{ width: '100%' }}>
        <div className="content-strong">{String(props.displayLabel || '运费')}</div>
        <Select
          value={selectedTemplateId || undefined}
          options={templateOptions}
          placeholder="选择运费模板"
          onChange={(value) => setTemplateId(Number(value))}
        />
        <Select value={province} options={[{ label: '北京', value: '北京' }, { label: '上海', value: '上海' }, { label: '广东', value: '广东' }, { label: '浙江', value: '浙江' }, { label: '江苏', value: '江苏' }, { label: '四川', value: '四川' }, { label: '湖北', value: '湖北' }, { label: '新疆', value: '新疆' }, { label: '西藏', value: '西藏' }]} onChange={setProvince} />
        {selectedTemplate?.billing_type === 'by_weight' ? (
          <InputNumber min={0.01} precision={2} value={totalWeight} onChange={(value) => setTotalWeight(Number(value) || 1)} style={{ width: '100%' }} placeholder="总重量（kg）" />
        ) : (
          <InputNumber min={1} precision={0} value={totalPiece} onChange={(value) => setTotalPiece(Number(value) || 1)} style={{ width: '100%' }} placeholder="总件数（件）" />
        )}
        {freightQuery.isLoading ? <Spin size="small" /> : null}
        {freightQuery.isError ? <Alert type="warning" showIcon message="运费计算失败，请检查模板配置。" /> : null}
        {result ? (
          <Space direction="vertical" size={4}>
            <div className="content-strong">{result.free_shipping ? '包邮' : `￥${result.amount}`}</div>
            <div className="content-muted">
              匹配区域：{result.matched_regions.join('、')} {result.condition ? `| ${result.condition}` : ''}
            </div>
          </Space>
        ) : null}
      </Space>
    </Card>
  );
}

export const initialPuckData: PuckPageData = {
  root: {
    props: {
      title: '店铺首页',
      backgroundColor: '#f5f7fa',
      minHeight: 640,
      padding: 16,
    },
  },
  content: [
    {
      type: 'Text',
      props: {
        id: 'text_intro',
        text: '欢迎来到店铺首页',
        fontSize: 28,
        color: '#1f1f1f',
        textAlign: 'center',
      },
    },
    {
      type: 'Image',
      props: {
        id: 'image_banner',
        src: DEFAULT_HERO_BANNER,
        link: '',
      },
    },
    {
      type: 'ProductList',
      props: {
        id: 'product_list_main',
        dataSource: 'newest',
        categoryId: '',
        productIds: '',
        limit: 4,
        columns: 2,
        displayStyle: 'card',
      },
    },
  ],
  zones: {},
};

export const puckConfig: Config = {
  categories: {
    basic: {
      title: '基础组件',
      components: ['Text', 'Image', 'Banner', 'Carousel', 'Button', 'Tag', 'ImageUpload', 'SearchBar', 'Spacer', 'Grid'],
      defaultExpanded: true,
    },
    marketing: {
      title: '营销组件',
      components: ['ScrollNotice', 'CouponCard', 'CouponBanner', 'CountdownTimer'],
      defaultExpanded: true,
    },
    form: {
      title: '表单组件',
      components: ['Form', 'Input', 'Textarea', 'Radio', 'Checkbox', 'Select', 'FormInput', 'FormTextarea', 'FormRadio', 'FormCheckbox', 'FormSelect', 'FormImageUpload', 'FeedbackForm'],
      defaultExpanded: true,
    },
    business: {
      title: '业务组件',
      components: ['ProductList', 'CategoryPage', 'ProductImages', 'ProductPrice', 'ProductSpecSelector', 'ProductDetailCore', 'AddToCartButton', 'CartIcon', 'CartList', 'UserMenu', 'QuickEntryGrid', 'ServiceGuaranteeBar', 'LoginPanel', 'OrderList', 'OrderDetailCore', 'CheckoutCore', 'PointsMallCore', 'PointsProductDetailCore', 'PointsCheckoutCore', 'PointsRecordsCore', 'CouponCenter', 'FavoritesList', 'AddressBook', 'AddressEditor', 'ProductReviews', 'ReviewSubmit', 'ReviewSubmitForm', 'ReviewSubmitCore', 'ProfileEditor', 'LikeButton', 'PaymentButton', 'FreightCalculator'],
      defaultExpanded: true,
    },
    navigation: {
      title: '导航组件',
      components: ['BottomNavigation'],
      defaultExpanded: true,
    },
    afterSale: {
      title: '售后组件',
      components: ['AfterSaleEntry', 'AfterSaleProgress', 'AfterSaleList', 'AfterSaleDetailCore', 'AfterSaleApplyForm', 'ReturnShipmentForm'],
      defaultExpanded: true,
    },
    customerService: {
      title: '客服组件',
      components: ['CustomerServiceButton'],
      defaultExpanded: true,
    },
  },
  root: {
    render: (props: { children?: ReactNode } & Record<string, unknown>) => <div className="page-root">{props.children}</div>,
  },
  components: {
    Banner: {
      label: '横幅轮播',
      defaultProps: {
        slides: [
          { imageUrl: DEFAULT_SLIDE_ONE, alt: 'Slide 1', link: '' },
          { imageUrl: DEFAULT_SLIDE_TWO, alt: 'Slide 2', link: '' },
        ],
        interval: 3000,
        indicatorStyle: 'dots',
      },
      fields: {
        slides: {
          type: 'array',
          arrayFields: {
            imageUrl: { type: 'text', label: '图片地址' },
            alt: { type: 'text', label: '图片描述' },
            link: { type: 'text', label: '跳转链接' },
          },
        },
        interval: { type: 'number', label: '切换间隔(ms)' },
        indicatorStyle: {
          type: 'select',
          label: '指示器样式',
          options: [
            { label: '圆点', value: 'dots' },
            { label: '无', value: 'none' },
          ],
        },
      },
      render: CarouselBlock,
    },
    Carousel: {
      label: '轮播图',
      defaultProps: {
        slides: [
          { imageUrl: DEFAULT_SLIDE_ONE, alt: 'Slide 1', link: '' },
          { imageUrl: DEFAULT_SLIDE_TWO, alt: 'Slide 2', link: '' },
        ],
        interval: 3000,
        indicatorStyle: 'dots',
      },
      fields: {
        slides: {
          type: 'array',
          arrayFields: {
            imageUrl: { type: 'text', label: '图片地址' },
            alt: { type: 'text', label: '图片描述' },
            link: { type: 'text', label: '跳转链接' },
          },
        },
        interval: { type: 'number', label: '切换间隔(ms)' },
        indicatorStyle: {
          type: 'select',
          label: '指示器样式',
          options: [
            { label: '圆点', value: 'dots' },
            { label: '无', value: 'none' },
          ],
        },
      },
      render: CarouselBlock,
    },
    ActivityFloorNav: {
      label: '活动楼层导航',
      defaultProps: {
        title: '活动楼层',
        items: [
          { label: '优惠专区', targetId: 'activity_promotion_zone', subtitle: '领券立减' },
          { label: '秒杀专区', targetId: 'activity_seckill_zone', subtitle: '限时秒杀' },
        ],
      },
      fields: {
        title: { type: 'text', label: '标题' },
      },
      render: ActivityFloorNavBlock,
    },
    ProductList: {
      label: '商品列表',
      defaultProps: {
        dataSource: 'newest',
        categoryId: '',
        productIds: '',
        limit: 6,
        columns: 2,
        displayStyle: 'card',
        badgeDisplay: 'auto',
        priceDisplay: 'best',
      },
      fields: {
        dataSource: {
          type: 'select',
          label: '数据来源',
          options: [
            { label: '最新商品', value: 'newest' },
            { label: '按分类', value: 'category' },
            { label: '推荐商品', value: 'recommend' },
            { label: '指定商品', value: 'manual' },
            { label: '优惠商品', value: 'promotion' },
            { label: '秒杀商品', value: 'seckill' },
          ],
        },
        categoryId: { type: 'text', label: '分类 ID' },
        productIds: { type: 'text', label: '商品 ID 列表(逗号分隔)' },
        limit: { type: 'number', label: '展示数量' },
        columns: {
          type: 'select',
          label: '每行数量',
          options: [
            { label: '2 列', value: 2 },
            { label: '3 列', value: 3 },
            { label: '4 列', value: 4 },
          ],
        },
        displayStyle: {
          type: 'select',
          label: '展示样式',
          options: [
            { label: '卡片', value: 'card' },
            { label: '极简', value: 'minimal' },
          ],
        },
        badgeDisplay: {
          type: 'select',
          label: '标签展示',
          options: [
            { label: '自动', value: 'auto' },
            { label: '全部标签', value: 'all' },
            { label: '仅优惠', value: 'promotion' },
            { label: '仅秒杀', value: 'seckill' },
            { label: '不展示', value: 'none' },
          ],
        },
        priceDisplay: {
          type: 'select',
          label: '价格策略',
          options: [
            { label: '最低价优先', value: 'best' },
            { label: '默认售价', value: 'default' },
            { label: '优惠价优先', value: 'promotion' },
            { label: '秒杀价优先', value: 'seckill' },
          ],
        },
      },
      render: ProductListBlock,
    },
    PromotionZone: {
      label: '优惠专区',
      defaultProps: {
        title: '活动优惠专区',
        subtitle: '自动承接后台指定商品优惠，展示优惠标签、划线价与优惠价。',
        coverImage: 'https://images.unsplash.com/photo-1520607162513-77705c0f0d4a?auto=format&fit=crop&w=1200&q=80',
        moreText: '查看更多',
        limit: 6,
        columns: 2,
        displayStyle: 'card',
        badgeDisplay: 'promotion',
        priceDisplay: 'promotion',
      },
      fields: {
        title: { type: 'text', label: '标题' },
        subtitle: { type: 'textarea', label: '副标题' },
        coverImage: { type: 'text', label: '头图地址' },
        moreText: { type: 'text', label: '查看更多文案' },
        limit: { type: 'number', label: '展示数量' },
        columns: {
          type: 'select',
          label: '每行数量',
          options: [
            { label: '2 列', value: 2 },
            { label: '3 列', value: 3 },
            { label: '4 列', value: 4 },
          ],
        },
      },
      render: PromotionZoneBlock,
    },
    SeckillZone: {
      label: '秒杀专区',
      defaultProps: {
        title: '活动秒杀专区',
        subtitle: '自动聚合后台秒杀活动，商品卡展示秒杀标签、原价和秒杀价。',
        coverImage: 'https://images.unsplash.com/photo-1512436991641-6745cdb1723f?auto=format&fit=crop&w=1200&q=80',
        moreText: '查看更多',
        limit: 6,
        columns: 2,
        displayStyle: 'card',
        badgeDisplay: 'seckill',
        priceDisplay: 'seckill',
      },
      fields: {
        title: { type: 'text', label: '标题' },
        subtitle: { type: 'textarea', label: '副标题' },
        coverImage: { type: 'text', label: '头图地址' },
        moreText: { type: 'text', label: '查看更多文案' },
        limit: { type: 'number', label: '展示数量' },
        columns: {
          type: 'select',
          label: '每行数量',
          options: [
            { label: '2 列', value: 2 },
            { label: '3 列', value: 3 },
            { label: '4 列', value: 4 },
          ],
        },
      },
      render: SeckillZoneBlock,
    },
    CountdownTimer: {
      label: '倒计时',
      defaultProps: {
        title: '活动倒计时',
        endTime: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
      },
      fields: {
        title: { type: 'text', label: '标题' },
        endTime: { type: 'text', label: '结束时间 ISO/时间戳' },
      },
      render: CountdownTimerBlock,
    },
    CouponCard: {
      label: '优惠券',
      defaultProps: {
        couponTemplateId: 1,
        title: '新人券',
        subtitle: '领取后下单可用',
      },
      fields: {
        couponTemplateId: { type: 'number', label: '优惠券模板 ID' },
        title: { type: 'text', label: '兜底标题' },
        subtitle: { type: 'text', label: '兜底说明' },
      },
      render: CouponCardBlock,
    },
    CouponBanner: {
      label: '优惠券横幅',
      defaultProps: {
        couponTemplateId: 1,
        couponCode: 'WELCOME10',
        title: '新人专享券',
        subtitle: '领券后下单可用',
        buttonText: '立即领取',
      },
      fields: {
        couponTemplateId: { type: 'number', label: '优惠券模板 ID' },
        couponCode: { type: 'text', label: '优惠码' },
        title: { type: 'text', label: '标题' },
        subtitle: { type: 'text', label: '副标题' },
        buttonText: { type: 'text', label: '按钮文案' },
      },
      render: CouponCardBlock,
    },
    Text: {
      label: '文本',
      defaultProps: {
        text: '请输入文本内容',
        fontSize: 16,
        color: '#1f1f1f',
        textAlign: 'left',
      },
      fields: {
        text: { type: 'textarea', label: '文本内容' },
        fontSize: { type: 'number', label: '字体大小' },
        color: { type: 'text', label: '颜色' },
        textAlign: {
          type: 'select',
          label: '对齐方式',
          options: [
            { label: '左对齐', value: 'left' },
            { label: '居中', value: 'center' },
            { label: '右对齐', value: 'right' },
          ],
        },
      },
      render: TextBlock,
    },
    Image: {
      label: '图片',
      defaultProps: {
        src: DEFAULT_IMAGE,
        link: '',
      },
      fields: {
        src: { type: 'text', label: '图片 URL' },
        link: { type: 'text', label: '跳转链接' },
      },
      render: ImageBlock,
    },
    SearchBar: {
      label: '搜索框',
      defaultProps: {
        placeholder: '搜索商品',
      },
      fields: {
        placeholder: { type: 'text', label: '占位文案' },
      },
      render: SearchBarBlock,
    },
    Spacer: {
      label: '间距块',
      defaultProps: {
        height: 16,
      },
      fields: {
        height: { type: 'number', label: '高度(px)' },
      },
      render: SpacerBlock,
    },
    Grid: {
      label: '网格布局',
      defaultProps: {
        columns: 2,
      },
      fields: {
        columns: {
          type: 'select',
          label: '列数',
          options: [
            { label: '1 列', value: 1 },
            { label: '2 列', value: 2 },
            { label: '3 列', value: 3 },
            { label: '4 列', value: 4 },
          ],
        },
      },
      render: GridBlock,
    },
    Tag: {
      label: '标签',
      defaultProps: {
        text: '新品',
        color: 'blue',
        size: 'middle',
        shape: 'default',
        tagSource: 'manual',
        libraryTagId: '',
      },
      fields: {
        text: { type: 'text', label: '文字' },
        color: { type: 'text', label: '颜色(预设或Hex)' },
        size: {
          type: 'select',
          label: '尺寸',
          options: [
            { label: '小', value: 'small' },
            { label: '中', value: 'middle' },
            { label: '大', value: 'large' },
          ],
        },
        shape: {
          type: 'select',
          label: '形状',
          options: [
            { label: '默认', value: 'default' },
            { label: '圆角', value: 'round' },
          ],
        },
        tagSource: {
          type: 'select',
          label: '数据来源',
          options: [
            { label: '手动', value: 'manual' },
            { label: '标签库', value: 'library' },
          ],
        },
        libraryTagId: { type: 'number', label: '标签库 ID' },
      },
      render: StorefrontTagBlock,
    },
    ScrollNotice: {
      label: '滚动通知',
      defaultProps: {
        source: 'manual',
        messages: [
          { text: '欢迎来到店铺首页', link: { type: 'page', value: '/pages/home' } },
          { text: '新品上架，点击查看', link: { type: 'page', value: '/pages/activity' } },
        ],
        speed: 30,
        direction: 'left',
        backgroundColor: '#fffbe6',
        textColor: '#d48806',
        fontSize: 14,
        showIcon: true,
        gap: 32,
      },
      fields: {
        source: {
          type: 'select',
          label: '数据来源',
          options: [
            { label: '手动输入', value: 'manual' },
            { label: '公告接口', value: 'api' },
          ],
        },
        messages: {
          type: 'array',
          label: '手动公告',
          defaultItemProps: { text: '新公告', link: { type: 'page', value: '/pages/home' } },
          arrayFields: {
            text: { type: 'text', label: '公告内容' },
            link: {
              type: 'object',
              label: '跳转配置',
              objectFields: {
                type: {
                  type: 'select',
                  label: '跳转类型',
                  options: [
                    { label: '页面', value: 'page' },
                    { label: '外链', value: 'url' },
                    { label: '拨号', value: 'phone' },
                    { label: '小程序', value: 'miniProgram' },
                  ],
                },
                value: { type: 'text', label: '跳转值' },
              },
            },
          },
        },
        speed: { type: 'number', label: '滚动速度(px/s)' },
        direction: {
          type: 'select',
          label: '滚动方向',
          options: [
            { label: '向左', value: 'left' },
            { label: '向上', value: 'up' },
          ],
        },
        backgroundColor: { type: 'text', label: '背景色' },
        textColor: { type: 'text', label: '文字颜色' },
        fontSize: { type: 'number', label: '字号' },
        showIcon: {
          type: 'radio',
          label: '显示图标',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        gap: { type: 'number', label: '公告间距' },
      },
      render: ScrollNoticeBlock,
    },
    Button: {
      label: '按钮',
      defaultProps: {
        text: '立即查看',
        type: 'primary',
        size: 'middle',
        shape: 'round',
        link: {
          type: 'page',
          value: '',
        },
        backgroundColor: '#1677ff',
        color: '#ffffff',
        borderRadius: 999,
        padding: '0 20px',
      },
      fields: {
        text: { type: 'text', label: '按钮文字' },
        type: {
          type: 'select',
          label: '按钮类型',
          options: [
            { label: '主按钮', value: 'primary' },
            { label: '默认', value: 'default' },
            { label: '危险', value: 'danger' },
            { label: '链接', value: 'link' },
          ],
        },
        size: {
          type: 'select',
          label: '按钮大小',
          options: [
            { label: '小', value: 'small' },
            { label: '中', value: 'middle' },
            { label: '大', value: 'large' },
          ],
        },
        shape: {
          type: 'select',
          label: '按钮形状',
          options: [
            { label: '圆角', value: 'round' },
            { label: '方角', value: 'square' },
          ],
        },
        link: {
          type: 'object',
          label: '跳转配置',
          objectFields: {
            type: {
              type: 'select',
              label: '跳转类型',
              options: [
                { label: '页面', value: 'page' },
                { label: '外链', value: 'url' },
                { label: '拨号', value: 'phone' },
                { label: '小程序', value: 'miniProgram' },
              ],
            },
            value: { type: 'text', label: '跳转值' },
          },
        },
        backgroundColor: { type: 'text', label: '背景色' },
        color: { type: 'text', label: '文字颜色' },
        borderRadius: { type: 'number', label: '圆角' },
        padding: { type: 'text', label: '内边距' },
      },
      render: StorefrontButtonBlock,
    },
    ImageUpload: {
      label: '图片上传',
      defaultProps: {
        label: '图片上传',
        required: false,
        maxCount: 3,
        maxSize: 5,
        accept: 'image/*',
        showPreview: true,
      },
      fields: {
        label: { type: 'text', label: '标题' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        maxCount: { type: 'number', label: '最大数量' },
        maxSize: { type: 'number', label: '最大大小(MB)' },
        accept: { type: 'text', label: '文件类型' },
        showPreview: {
          type: 'radio',
          label: '显示预览',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
      },
      render: ImageUploadBlock,
    },
    Form: {
      label: '表单容器',
      defaultProps: {
        title: '信息收集',
        submitText: '提交',
        showSubmit: true,
        action: {
          type: 'submit',
          value: '',
        },
      },
      fields: {
        title: { type: 'text', label: '标题' },
        submitText: { type: 'text', label: '提交按钮文案' },
        showSubmit: {
          type: 'radio',
          label: '显示提交按钮',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        action: {
          type: 'object',
          label: '提交动作',
          objectFields: {
            type: { type: 'text', label: '动作类型' },
            value: { type: 'text', label: '动作值' },
          },
        },
      },
      render: FormBlock,
    },
    Input: {
      label: '输入框',
      defaultProps: {
        label: '输入框',
        name: 'inputField',
        required: false,
        placeholder: '请输入',
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        placeholder: { type: 'text', label: '占位提示' },
      },
      render: FormInputBlock,
    },
    FormInput: {
      label: '单行输入框',
      defaultProps: {
        label: '单行文本',
        name: 'inputField',
        required: true,
        placeholder: '请输入',
        width: 320,
        fontSize: 14,
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        placeholder: { type: 'text', label: '占位提示' },
        width: { type: 'number', label: '宽度' },
        fontSize: { type: 'number', label: '字体大小' },
      },
      render: FormInputBlock,
    },
    Textarea: {
      label: '多行输入',
      defaultProps: {
        label: '多行输入',
        name: 'textareaField',
        required: false,
        placeholder: '请输入',
        rows: 4,
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        placeholder: { type: 'text', label: '占位提示' },
        rows: { type: 'number', label: '行数' },
      },
      render: FormTextareaBlock,
    },
    FormTextarea: {
      label: '多行输入框',
      defaultProps: {
        label: '多行文本',
        name: 'textareaField',
        required: false,
        placeholder: '请输入',
        rows: 4,
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        placeholder: { type: 'text', label: '占位提示' },
        rows: { type: 'number', label: '行数' },
      },
      render: FormTextareaBlock,
    },
    Radio: {
      label: '单选',
      defaultProps: {
        label: '单选项',
        name: 'radioField',
        required: false,
        options: [
          { label: '选项一', value: 'option-1' },
          { label: '选项二', value: 'option-2' },
        ],
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        options: {
          type: 'array',
          label: '选项列表',
          defaultItemProps: { label: '新选项', value: 'new-option' },
          arrayFields: {
            label: { type: 'text', label: '文案' },
            value: { type: 'text', label: '值' },
          },
        },
      },
      render: FormRadioBlock,
    },
    FormRadio: {
      label: '单选框组',
      defaultProps: {
        label: '单选项',
        name: 'radioField',
        required: false,
        placeholder: '',
        options: [
          { label: '选项一', value: 'option-1' },
          { label: '选项二', value: 'option-2' },
        ],
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        placeholder: { type: 'text', label: '占位提示' },
        options: {
          type: 'array',
          label: '选项列表',
          defaultItemProps: { label: '新选项', value: 'new-option' },
          arrayFields: {
            label: { type: 'text', label: '文案' },
            value: { type: 'text', label: '值' },
          },
        },
      },
      render: FormRadioBlock,
    },
    Checkbox: {
      label: '多选',
      defaultProps: {
        label: '多选项',
        name: 'checkboxField',
        required: false,
        options: [
          { label: '选项一', value: 'option-1' },
          { label: '选项二', value: 'option-2' },
        ],
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        options: {
          type: 'array',
          label: '选项列表',
          defaultItemProps: { label: '新选项', value: 'new-option' },
          arrayFields: {
            label: { type: 'text', label: '文案' },
            value: { type: 'text', label: '值' },
          },
        },
      },
      render: FormCheckboxBlock,
    },
    FormCheckbox: {
      label: '多选框组',
      defaultProps: {
        label: '多选项',
        name: 'checkboxField',
        required: false,
        placeholder: '',
        options: [
          { label: '选项一', value: 'option-1' },
          { label: '选项二', value: 'option-2' },
        ],
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        placeholder: { type: 'text', label: '占位提示' },
        options: {
          type: 'array',
          label: '选项列表',
          defaultItemProps: { label: '新选项', value: 'new-option' },
          arrayFields: {
            label: { type: 'text', label: '文案' },
            value: { type: 'text', label: '值' },
          },
        },
      },
      render: FormCheckboxBlock,
    },
    Select: {
      label: '下拉选择',
      defaultProps: {
        label: '下拉选择',
        name: 'selectField',
        required: false,
        placeholder: '请选择',
        mode: 'single',
        options: [
          { label: '选项一', value: 'option-1' },
          { label: '选项二', value: 'option-2' },
        ],
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        placeholder: { type: 'text', label: '占位提示' },
        mode: {
          type: 'select',
          label: '选择模式',
          options: [
            { label: '单选', value: 'single' },
            { label: '多选', value: 'multiple' },
          ],
        },
        options: {
          type: 'array',
          label: '选项列表',
          defaultItemProps: { label: '新选项', value: 'new-option' },
          arrayFields: {
            label: { type: 'text', label: '文案' },
            value: { type: 'text', label: '值' },
          },
        },
      },
      render: FormSelectBlock,
    },
    FormSelect: {
      label: '下拉选择框',
      defaultProps: {
        label: '下拉选择',
        name: 'selectField',
        required: false,
        placeholder: '请选择',
        mode: 'single',
        options: [
          { label: '选项一', value: 'option-1' },
          { label: '选项二', value: 'option-2' },
        ],
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        placeholder: { type: 'text', label: '占位提示' },
        mode: {
          type: 'select',
          label: '选择模式',
          options: [
            { label: '单选', value: 'single' },
            { label: '多选', value: 'multiple' },
          ],
        },
        options: {
          type: 'array',
          label: '选项列表',
          defaultItemProps: { label: '新选项', value: 'new-option' },
          arrayFields: {
            label: { type: 'text', label: '文案' },
            value: { type: 'text', label: '值' },
          },
        },
      },
      render: FormSelectBlock,
    },
    FormImageUpload: {
      label: '图片上传框',
      defaultProps: {
        label: '图片上传',
        name: 'images',
        required: false,
        maxImages: 6,
      },
      fields: {
        label: { type: 'text', label: '标签' },
        name: { type: 'text', label: '字段标识' },
        required: {
          type: 'radio',
          label: '是否必填',
          options: [
            { label: '是', value: true },
            { label: '否', value: false },
          ],
        },
        maxImages: { type: 'number', label: '最大上传数' },
      },
      render: FormImageUploadBlock,
    },
    PaymentButton: {
      label: '支付按钮',
      defaultProps: {
        buttonText: '立即支付',
        paymentChannel: 'wechat_pay',
        orderSourceMode: 'current_order',
        customAmount: 99,
        successRedirect: '/success',
      },
      fields: {
        buttonText: { type: 'text', label: '按钮文案' },
        paymentChannel: {
          type: 'select',
          label: '支付通道',
          options: [
            { label: '微信支付', value: 'wechat_pay' },
            { label: '支付宝', value: 'alipay' },
          ],
        },
        orderSourceMode: {
          type: 'select',
          label: '金额来源',
          options: [
            { label: '当前订单', value: 'current_order' },
            { label: '自定义金额', value: 'custom_amount' },
          ],
        },
        customAmount: { type: 'number', label: '自定义金额' },
        successRedirect: { type: 'text', label: '成功跳转页' },
      },
      render: PaymentButtonBlock,
    },
    CategoryPage: {
      label: '分类页',
      defaultProps: {
        title: '商品分类',
        sourceMode: 'auto',
        showMode: 'tabs',
        showProductCount: true,
        clickAction: 'showProducts',
        jumpPagePath: '',
        limit: 6,
        columns: 3,
        manualCategories: [
          { id: 1, name: '默认分类', pagePath: '/category' },
        ],
      },
      fields: {
        title: { type: 'text', label: '标题' },
        sourceMode: {
          type: 'select',
          label: '分类来源',
          options: [
            { label: '自动获取', value: 'auto' },
            { label: '手动配置', value: 'manual' },
          ],
        },
        manualCategories: {
          type: 'array',
          label: '手动分类',
          defaultItemProps: { id: 1, name: '新分类', pagePath: '/category' },
          arrayFields: {
            id: { type: 'number', label: '分类 ID' },
            name: { type: 'text', label: '分类名称' },
            pagePath: { type: 'text', label: '跳转页面' },
          },
        },
        showMode: {
          type: 'select',
          label: '展示方式',
          options: [
            { label: '标签页', value: 'tabs' },
            { label: '网格', value: 'grid' },
            { label: '列表', value: 'list' },
          ],
        },
        showProductCount: {
          type: 'radio',
          label: '显示商品数量',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        clickAction: {
          type: 'select',
          label: '点击行为',
          options: [
            { label: '展示商品', value: 'showProducts' },
            { label: '跳转页面', value: 'jumpToPage' },
          ],
        },
        jumpPagePath: { type: 'text', label: '目标页面路径' },
        limit: { type: 'number', label: '商品数量' },
        columns: {
          type: 'select',
          label: '商品列数',
          options: [
            { label: '2 列', value: 2 },
            { label: '3 列', value: 3 },
            { label: '4 列', value: 4 },
          ],
        },
      },
      render: CategoryPageBlock,
    },
    ProductImages: {
      label: '商品图集',
      defaultProps: {
        productSource: 'current',
        productId: '',
      },
      fields: createProductBindingFields(),
      render: ProductImagesBlock,
    },
    ProductPrice: {
      label: '商品价格',
      defaultProps: {
        productSource: 'current',
        productId: '',
        cardStyle: {
          backgroundColor: '#ffffff',
          borderRadius: 12,
        },
      },
      fields: createProductBindingFields({
        cardStyle: createCardStyleField(),
      }),
      render: ProductPriceBlock,
    },
    ProductSpecSelector: {
      label: '规格选择器',
      defaultProps: {
        productSource: 'current',
        productId: '',
        cardStyle: {
          backgroundColor: '#ffffff',
          borderRadius: 12,
        },
      },
      fields: createProductBindingFields({
        cardStyle: createCardStyleField(),
      }),
      render: ProductSpecSelectorBlock,
    },
    ProductDetailCore: {
      label: '商品详情核心',
      defaultProps: {
        productSource: 'current',
        productId: '',
        showDescription: true,
        showReviews: true,
        showCartIcon: true,
        addToCartText: '加入购物车',
        buyNowText: '立即购买',
        reviewTitle: '商品评价',
        pageSize: 6,
      },
      fields: createProductBindingFields({
        showDescription: {
          type: 'radio',
          label: '显示详情描述',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showReviews: {
          type: 'radio',
          label: '显示评价区',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showCartIcon: {
          type: 'radio',
          label: '显示购物车图标',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        addToCartText: { type: 'text', label: '加购文案' },
        buyNowText: { type: 'text', label: '购买文案' },
        reviewTitle: { type: 'text', label: '评价标题' },
        pageSize: { type: 'number', label: '评价条数' },
      }),
      render: ProductDetailCoreBlock,
    },
    AddToCartButton: {
      label: '加购按钮',
      defaultProps: {
        productSource: 'current',
        productId: '',
        buttonText: '加入购物车',
        action: 'add_to_cart',
      },
      fields: createProductBindingFields({
        buttonText: { type: 'text', label: '按钮文案' },
        action: {
          type: 'select',
          label: '点击行为',
          options: [
            { label: '加入购物车', value: 'add_to_cart' },
            { label: '立即购买', value: 'buy_now' },
          ],
        },
      }),
      render: AddToCartButtonBlock,
    },
    CartIcon: {
      label: '购物车图标',
      defaultProps: {
        label: '购物车',
        showLabel: true,
      },
      fields: {
        label: { type: 'text', label: '文案' },
        showLabel: {
          type: 'radio',
          label: '显示文案',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
      },
      render: CartIconBlock,
    },
    CartList: {
      label: '购物车列表',
      defaultProps: {
        submitText: '去结算',
      },
      fields: {
        submitText: { type: 'text', label: '结算文案' },
      },
      render: CartListBlock,
    },
    UserMenu: {
      label: '个人中心菜单',
      defaultProps: {
        showLoginButton: true,
      },
      fields: {
        showLoginButton: {
          type: 'radio',
          label: '显示登录按钮',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
      },
      render: UserMenuBlock,
    },
    QuickEntryGrid: {
      label: '快捷入口宫格',
      defaultProps: {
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
      fields: {
        title: { type: 'text', label: '标题' },
        variant: {
          type: 'select',
          label: '样式方案',
          options: SPECIAL_VARIANT_OPTIONS.map((item) => ({ label: item.label, value: item.value })),
        },
        columns: {
          type: 'select',
          label: '列数',
          options: [
            { label: '2 列', value: 2 },
            { label: '3 列', value: 3 },
            { label: '4 列', value: 4 },
          ],
        },
        items: {
          type: 'array',
          label: '入口项',
          defaultItemProps: { label: '新入口', subtitle: '入口说明', icon: 'grid', badgeText: '', badgeTone: 'red', unreadCount: 0, link: { type: 'page', value: '/' } },
          arrayFields: {
            label: { type: 'text', label: '名称' },
            subtitle: { type: 'text', label: '副标题' },
            icon: {
              type: 'select',
              label: '图标',
              options: SPECIAL_ICON_OPTIONS.map((item) => ({ label: item.label, value: item.value })),
            },
            badgeText: { type: 'text', label: '角标文案' },
            badgeTone: {
              type: 'select',
              label: '徽标色调',
              options: BADGE_TONE_OPTIONS.map((item) => ({ label: item.label, value: item.value })),
            },
            unreadCount: { type: 'number', label: '未读数' },
            link: {
              type: 'object',
              label: '跳转配置',
              objectFields: {
                type: {
                  type: 'select',
                  label: '跳转类型',
                  options: [
                    { label: '页面', value: 'page' },
                    { label: '外链', value: 'url' },
                    { label: '拨号', value: 'phone' },
                    { label: '小程序', value: 'miniProgram' },
                  ],
                },
                value: { type: 'text', label: '跳转值' },
              },
            },
          },
        },
      },
      render: QuickEntryGridBlock,
    },
    ServiceGuaranteeBar: {
      label: '服务保障条',
      defaultProps: {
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
      fields: {
        title: { type: 'text', label: '标题' },
        variant: {
          type: 'select',
          label: '样式方案',
          options: SPECIAL_VARIANT_OPTIONS.map((item) => ({ label: item.label, value: item.value })),
        },
        columns: {
          type: 'select',
          label: '列数',
          options: [
            { label: '2 列', value: 2 },
            { label: '3 列', value: 3 },
            { label: '4 列', value: 4 },
          ],
        },
        items: {
          type: 'array',
          label: '保障项',
          defaultItemProps: { title: '新保障', description: '服务说明', icon: 'shield', action: 'none' },
          arrayFields: {
            title: { type: 'text', label: '标题' },
            description: { type: 'text', label: '说明' },
            icon: {
              type: 'select',
              label: '图标',
              options: SPECIAL_ICON_OPTIONS.map((item) => ({ label: item.label, value: item.value })),
            },
            action: {
              type: 'select',
              label: '点击动作',
              options: SERVICE_ITEM_ACTION_OPTIONS.map((item) => ({ label: item.label, value: item.value })),
            },
            modalTitle: { type: 'text', label: '弹层标题' },
            modalContent: { type: 'textarea', label: '弹层内容' },
            link: {
              type: 'object',
              label: '跳转配置',
              objectFields: {
                type: {
                  type: 'select',
                  label: '跳转类型',
                  options: [
                    { label: '页面', value: 'page' },
                    { label: '外链', value: 'url' },
                    { label: '拨号', value: 'phone' },
                    { label: '小程序', value: 'miniProgram' },
                  ],
                },
                value: { type: 'text', label: '跳转值' },
              },
            },
          },
        },
      },
      render: ServiceGuaranteeBarBlock,
    },
    LoginPanel: {
      label: '登录面板',
      defaultProps: {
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
      fields: {
        badgeText: { type: 'text', label: '徽标文案' },
        title: { type: 'text', label: '标题' },
        subtitle: { type: 'textarea', label: '副标题' },
        tipText: { type: 'textarea', label: '提示文案' },
        submitText: { type: 'text', label: '提交文案' },
        loadingText: { type: 'text', label: '加载文案' },
        footerPrefix: { type: 'text', label: '底部前缀' },
        footerActionText: { type: 'text', label: '底部动作文案' },
        identifierPlaceholder: { type: 'text', label: '账号占位文案' },
        passwordPlaceholder: { type: 'text', label: '密码占位文案' },
        redirectPath: { type: 'text', label: '登录成功跳转' },
        registerPath: { type: 'text', label: '注册链接' },
      },
      render: LoginPanelBlock,
    },
    OrderList: {
      label: '订单列表',
      defaultProps: {
        defaultStatus: '',
      },
      fields: {
        defaultStatus: {
          type: 'select',
          label: '默认筛选',
          options: [
            { label: '全部订单', value: '' },
            { label: '待支付', value: 'pending_payment' },
            { label: '待发货', value: 'pending_shipment' },
            { label: '待收货', value: 'pending_receipt' },
            { label: '待评价', value: 'pending_review' },
          ],
        },
      },
      render: OrderListBlock,
    },
    OrderDetailCore: {
      label: '订单详情核心',
      defaultProps: {
        showPaymentTimeline: true,
        showLogisticsTimeline: true,
        showOrderStatus: true,
        title: '订单详情',
        emptyText: '暂无订单信息',
      },
      fields: {
        showPaymentTimeline: {
          type: 'radio',
          label: '显示支付时间线',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showLogisticsTimeline: {
          type: 'radio',
          label: '显示物流轨迹',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showOrderStatus: {
          type: 'radio',
          label: '显示订单状态',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        title: { type: 'text', label: '标题' },
        emptyText: { type: 'text', label: '空态文案' },
      },
      render: OrderDetailCoreBlock,
    },
    CheckoutCore: {
      label: '订单结算核心',
      defaultProps: {
        submitText: '提交订单',
      },
      fields: {
        submitText: { type: 'text', label: '提交文案' },
      },
      render: CheckoutCoreBlock,
    },
    PointsMallCore: {
      label: '积分商城核心',
      defaultProps: {
        title: '积分商城',
        subtitle: '精选好物支持积分兑换，部分商品支持积分加补差购买。',
        showBalance: true,
        showFilters: true,
        defaultSort: 'recommended',
        recommendOnly: false,
        limit: 20,
        emptyTitle: '暂无可兑换商品',
        emptyDescription: '运营配置完成后，积分商城商品会展示在这里。',
      },
      fields: {
        title: { type: 'text', label: '标题' },
        subtitle: { type: 'textarea', label: '副标题' },
        showBalance: {
          type: 'radio',
          label: '显示积分余额',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showFilters: {
          type: 'radio',
          label: '显示筛选条',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        defaultSort: {
          type: 'select',
          label: '默认排序',
          options: [
            { label: '推荐排序', value: 'recommended' },
            { label: '积分从低到高', value: 'points_asc' },
            { label: '积分从高到低', value: 'points_desc' },
            { label: '最新上架', value: 'newest' },
          ],
        },
        recommendOnly: {
          type: 'radio',
          label: '默认只看推荐',
          options: [
            { label: '否', value: false },
            { label: '是', value: true },
          ],
        },
        limit: { type: 'number', label: '加载数量' },
        emptyTitle: { type: 'text', label: '空态标题' },
        emptyDescription: { type: 'textarea', label: '空态说明' },
      },
      render: PointsMallCoreBlock,
    },
    PointsProductDetailCore: {
      label: '积分商品详情核心',
      defaultProps: {
        buyButtonText: '立即兑换',
        showBalance: true,
      },
      fields: {
        buyButtonText: { type: 'text', label: '按钮文案' },
        showBalance: {
          type: 'radio',
          label: '显示积分余额',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
      },
      render: PointsProductDetailCoreBlock,
    },
    PointsCheckoutCore: {
      label: '积分兑换结算核心',
      defaultProps: {
        submitText: '提交兑换订单',
      },
      fields: {
        submitText: { type: 'text', label: '提交文案' },
      },
      render: PointsCheckoutCoreBlock,
    },
    PointsRecordsCore: {
      label: '积分明细核心',
      defaultProps: {
        title: '当前积分',
        emptyText: '暂无积分记录',
        emptyDescription: '下单赠分、积分兑换和后台调账记录会展示在这里。',
      },
      fields: {
        title: { type: 'text', label: '标题' },
        emptyText: { type: 'text', label: '空态标题' },
        emptyDescription: { type: 'textarea', label: '空态说明' },
      },
      render: PointsRecordsCoreBlock,
    },
    AfterSaleList: {
      label: '售后列表',
      defaultProps: {
        defaultStatus: '',
        pageSize: 10,
        title: '售后列表',
        emptyText: '暂无售后订单',
      },
      fields: {
        defaultStatus: {
          type: 'select',
          label: '默认筛选状态',
          options: [
            { label: '全部', value: '' },
            { label: '待审核', value: 'pending_audit' },
            { label: '待退款', value: 'pending_refund' },
            { label: '待退货', value: 'pending_return' },
            { label: '已完成', value: 'completed' },
          ],
        },
        pageSize: { type: 'number', label: '每页数量' },
        title: { type: 'text', label: '标题' },
        emptyText: { type: 'text', label: '空态文案' },
      },
      render: AfterSaleListBlock,
    },
    AfterSaleDetailCore: {
      label: '售后详情核心',
      defaultProps: {
        afterSaleId: '',
        showRefundTimeline: true,
        showLogisticsMap: true,
        showRefundSection: true,
        showAddress: true,
        showReturnAddress: true,
        showActionBar: true,
      },
      fields: {
        afterSaleId: { type: 'number', label: '固定售后单 ID' },
        showRefundTimeline: {
          type: 'radio',
          label: '显示时间线',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showLogisticsMap: {
          type: 'radio',
          label: '显示物流轨迹',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showRefundSection: {
          type: 'radio',
          label: '显示退款信息',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showAddress: {
          type: 'radio',
          label: '显示收货地址',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showReturnAddress: {
          type: 'radio',
          label: '显示退货地址',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showActionBar: {
          type: 'radio',
          label: '显示操作栏',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
      },
      render: AfterSaleDetailCoreBlock,
    },
    AfterSaleApplyForm: {
      label: '售后申请表单',
      defaultProps: {
        orderId: '',
        orderItemId: '',
        maxImages: 6,
        showRefundAmount: true,
        submitText: '提交申请',
      },
      fields: {
        orderId: { type: 'number', label: '固定订单 ID' },
        orderItemId: { type: 'number', label: '固定订单项 ID' },
        maxImages: { type: 'number', label: '最大凭证数' },
        showRefundAmount: {
          type: 'radio',
          label: '显示退款金额',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        submitText: { type: 'text', label: '提交文案' },
      },
      render: AfterSaleApplyFormBlock,
    },
    ReturnShipmentForm: {
      label: '退货寄件表单',
      defaultProps: {
        afterSaleId: '',
        submitText: '确认提交',
      },
      fields: {
        afterSaleId: { type: 'number', label: '固定售后单 ID' },
        submitText: { type: 'text', label: '提交文案' },
      },
      render: ReturnShipmentFormBlock,
    },
    CouponCenter: {
      label: '优惠券中心',
      defaultProps: {
        title: '领券中心',
        defaultTab: 'available',
        showFilters: true,
        columns: 2,
        emptyText: '暂无可领优惠券',
      },
      fields: {
        title: { type: 'text', label: '标题' },
        defaultTab: {
          type: 'select',
          label: '默认标签页',
          options: [
            { label: '可领取', value: 'available' },
            { label: '已领取', value: 'claimed' },
            { label: '已使用', value: 'used' },
            { label: '已过期', value: 'expired' },
          ],
        },
        showFilters: {
          type: 'radio',
          label: '显示筛选',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        columns: {
          type: 'select',
          label: '每行列数',
          options: [
            { label: '1 列', value: 1 },
            { label: '2 列', value: 2 },
          ],
        },
        emptyText: { type: 'text', label: '空态文案' },
      },
      render: CouponCenterBlock,
    },
    FavoritesList: {
      label: '收藏列表',
      defaultProps: {
        title: '我的收藏',
        emptyText: '暂无收藏',
        columns: 2,
        pageSize: 20,
        showLoadMore: true,
      },
      fields: {
        title: { type: 'text', label: '标题' },
        emptyText: { type: 'text', label: '空态文案' },
        columns: {
          type: 'select',
          label: '每行列数',
          options: [
            { label: '2 列', value: 2 },
            { label: '3 列', value: 3 },
            { label: '4 列', value: 4 },
          ],
        },
        pageSize: { type: 'number', label: '每页数量' },
        showLoadMore: {
          type: 'radio',
          label: '显示加载更多',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
      },
      render: FavoritesListBlock,
    },
    AddressBook: {
      label: '地址簿',
      defaultProps: {
        maxAddresses: 20,
        addButtonText: '添加新地址',
        emptyText: '暂无收货地址',
        emptyDescription: '点击下方按钮添加您的收货地址',
        showDefaultBadge: true,
      },
      fields: {
        maxAddresses: { type: 'number', label: '最大地址数量' },
        addButtonText: { type: 'text', label: '新增按钮文案' },
        emptyText: { type: 'text', label: '空态标题' },
        emptyDescription: { type: 'textarea', label: '空态说明' },
        showDefaultBadge: {
          type: 'radio',
          label: '显示默认标签',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
      },
      render: AddressBookBlock,
    },
    AddressEditor: {
      label: '地址编辑器',
      defaultProps: {
        submitText: '保存地址',
      },
      fields: {
        submitText: { type: 'text', label: '提交文案' },
      },
      render: AddressEditorBlock,
    },
    ProductReviews: {
      label: '商品评价',
      defaultProps: {
        title: '商品评价',
        productSource: 'current',
        productId: '',
        showRatingSummary: true,
        sortBy: 'newest',
        pageSize: 10,
        showLoadMore: true,
        cardStyle: {
          backgroundColor: '#ffffff',
          borderRadius: 12,
        },
      },
      fields: createProductBindingFields({
        title: { type: 'text', label: '标题' },
        showRatingSummary: {
          type: 'radio',
          label: '显示评分统计',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        sortBy: {
          type: 'select',
          label: '默认排序',
          options: [
            { label: '最新', value: 'newest' },
            { label: '最热', value: 'hot' },
          ],
        },
        pageSize: { type: 'number', label: '每页条数' },
        showLoadMore: {
          type: 'radio',
          label: '显示加载更多',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        cardStyle: createCardStyleField(),
      }),
      render: ProductReviewsBlock,
    },
    ReviewSubmit: {
      label: '评价提交',
      defaultProps: {
        title: '发表评价',
        productSource: 'current',
        productId: '',
        showAnonymousOption: true,
        maxImages: 6,
        submitText: '发表评价',
      },
      fields: createProductBindingFields({
        title: { type: 'text', label: '标题' },
        showAnonymousOption: {
          type: 'radio',
          label: '匿名选项',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        maxImages: { type: 'number', label: '最多上传图片' },
        submitText: { type: 'text', label: '提交文案' },
      }),
      render: ReviewSubmitFormBlock,
    },
    ReviewSubmitForm: {
      label: '评价提交表单',
      defaultProps: {
        title: '发表评价',
        productSource: 'current',
        productId: '',
        showAnonymousOption: true,
        maxImages: 6,
        submitText: '发表评价',
        successRedirect: {
          type: 'page',
          value: '/pages/order/list',
        },
        cardStyle: {
          backgroundColor: '#ffffff',
          borderRadius: 12,
        },
      },
      fields: createProductBindingFields({
        title: { type: 'text', label: '标题' },
        showAnonymousOption: {
          type: 'radio',
          label: '显示匿名开关',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        maxImages: { type: 'number', label: '最大上传数' },
        submitText: { type: 'text', label: '提交文案' },
        successRedirect: {
          type: 'object',
          label: '成功跳转',
          objectFields: {
            type: {
              type: 'select',
              label: '跳转类型',
              options: [
                { label: '页面', value: 'page' },
                { label: '外链', value: 'url' },
                { label: '拨号', value: 'phone' },
                { label: '小程序', value: 'miniProgram' },
              ],
            },
            value: { type: 'text', label: '跳转值' },
          },
        },
        cardStyle: createCardStyleField(),
      }),
      render: ReviewSubmitFormBlock,
    },
    ReviewSubmitCore: {
      label: '评价提交核心',
      defaultProps: {
        productSource: 'current',
        productId: '',
        showAnonymousOption: true,
        maxImages: 6,
        submitText: '提交评价',
      },
      fields: createProductBindingFields({
        showAnonymousOption: {
          type: 'radio',
          label: '显示匿名开关',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        maxImages: { type: 'number', label: '最大上传数' },
        submitText: { type: 'text', label: '提交文案' },
      }),
      render: ReviewSubmitCoreBlock,
    },
    ProfileEditor: {
      label: '个人资料编辑器',
      defaultProps: {
        saveText: '保存资料',
      },
      fields: {
        saveText: { type: 'text', label: '保存文案' },
      },
      render: ProfileEditorBlock,
    },
    FeedbackForm: {
      label: '意见反馈表单',
      defaultProps: {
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
        cardStyle: {
          backgroundColor: '#ffffff',
          borderRadius: 12,
        },
      },
      fields: {
        title: { type: 'text', label: '标题' },
        feedbackTypes: {
          type: 'array',
          label: '反馈类型',
          defaultItemProps: { label: '新类型', value: 'new-type' },
          arrayFields: {
            label: { type: 'text', label: '文案' },
            value: { type: 'text', label: '值' },
          },
        },
        showContactField: {
          type: 'radio',
          label: '显示联系方式',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showImageUpload: {
          type: 'radio',
          label: '允许上传图片',
          options: [
            { label: '允许', value: true },
            { label: '禁用', value: false },
          ],
        },
        maxImages: { type: 'number', label: '最大上传数' },
        submitText: { type: 'text', label: '提交文案' },
        cardStyle: createCardStyleField(),
      },
      render: FeedbackFormBlock,
    },
    LikeButton: {
      label: '点赞按钮',
      defaultProps: {
        targetType: 'review',
        targetId: '',
        icon: 'heart',
        showCount: true,
        initialLiked: false,
        count: 12,
      },
      fields: {
        targetType: {
          type: 'select',
          label: '目标类型',
          options: [
            { label: '评价', value: 'review' },
            { label: '商品', value: 'product' },
            { label: '内容', value: 'post' },
          ],
        },
        targetId: { type: 'number', label: '目标 ID(留空走动态上下文)' },
        icon: {
          type: 'select',
          label: '图标',
          options: [
            { label: '心形', value: 'heart' },
            { label: '拇指', value: 'thumb' },
          ],
        },
        showCount: {
          type: 'radio',
          label: '显示数量',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        initialLiked: {
          type: 'radio',
          label: '初始状态',
          options: [
            { label: '未点赞', value: false },
            { label: '已点赞', value: true },
          ],
        },
        count: { type: 'number', label: '预览数量' },
      },
      render: LikeButtonPreviewBlock,
    },
    FreightCalculator: {
      label: '运费组件',
      defaultProps: {
        templateId: '',
        defaultProvince: '广东',
        city: '',
        district: '',
        totalPiece: 1,
        totalWeight: 1,
        displayLabel: '运费',
      },
      fields: {
        templateId: { type: 'number', label: '运费模板 ID' },
        defaultProvince: { type: 'text', label: '默认省份' },
        city: { type: 'text', label: '默认城市' },
        district: { type: 'text', label: '默认区县' },
        totalPiece: { type: 'number', label: '默认总件数' },
        totalWeight: { type: 'number', label: '默认总重量' },
        displayLabel: { type: 'text', label: '展示标题' },
      },
      render: FreightCalculatorBlock,
    },
    AfterSaleEntry: {
      label: '售后入口',
      defaultProps: {
        title: '申请售后',
        icon: 'service',
        supportedTypes: ['refund', 'return_refund', 'exchange'],
      },
      fields: {
        title: { type: 'text', label: '标题' },
        icon: { type: 'text', label: '图标' },
        supportedTypes: {
          type: 'array',
          label: '支持类型',
          defaultItemProps: { value: 'refund' },
          arrayFields: {
            value: { type: 'text', label: '类型值' },
          },
        },
      },
      render: AfterSaleEntryBlock,
    },
    AfterSaleProgress: {
      label: '售后进度',
      defaultProps: {
        showLogisticsMap: true,
        showRefundTimeline: true,
      },
      fields: {
        showLogisticsMap: {
          type: 'radio',
          label: '显示物流轨迹',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
        showRefundTimeline: {
          type: 'radio',
          label: '显示退款时间线',
          options: [
            { label: '显示', value: true },
            { label: '隐藏', value: false },
          ],
        },
      },
      render: AfterSaleProgressBlock,
    },
    BottomNavigation: {
      label: '底部导航',
      defaultProps: {
        source: 'manual',
        pageId: '',
        tabs: DEFAULT_PAGE_NAVIGATION.tabs,
        activeColor: DEFAULT_PAGE_NAVIGATION.activeColor,
        inactiveColor: DEFAULT_PAGE_NAVIGATION.inactiveColor,
        defaultActive: DEFAULT_PAGE_NAVIGATION.defaultActive,
        backgroundColor: DEFAULT_PAGE_NAVIGATION.backgroundColor,
      },
      fields: {
        source: {
          type: 'select',
          label: '来源',
          options: [
            { label: '手动配置', value: 'manual' },
            { label: '引用页面', value: 'page' },
          ],
        },
        pageId: { type: 'number', label: '导航页面 ID' },
        tabs: {
          type: 'array',
          label: '导航项',
          defaultItemProps: { label: '首页', icon: 'home', link: { type: 'page', value: '/' } },
          arrayFields: {
            label: { type: 'text', label: '名称' },
            icon: { type: 'text', label: '图标(home/appstore/cart/user)' },
            link: {
              type: 'object',
              label: '跳转',
              objectFields: {
                type: {
                  type: 'select',
                  label: '类型',
                  options: [
                    { label: '页面', value: 'page' },
                    { label: '外链', value: 'url' },
                    { label: '拨号', value: 'phone' },
                    { label: '小程序', value: 'miniProgram' },
                  ],
                },
                value: { type: 'text', label: '值' },
              },
            },
          },
        },
        activeColor: { type: 'text', label: '选中颜色' },
        inactiveColor: { type: 'text', label: '未选中颜色' },
        defaultActive: { type: 'number', label: '默认选中索引' },
        backgroundColor: { type: 'text', label: '背景色' },
      },
      render: BottomNavigationBlock,
    },
    CustomerServiceButton: {
      label: '在线客服',
      defaultProps: {
        position: 'right-bottom',
        icon: 'service',
        text: '在线客服',
        color: '#1677ff',
      },
      fields: {
        position: {
          type: 'select',
          label: '位置',
          options: [
            { label: '左下角', value: 'left-bottom' },
            { label: '右下角', value: 'right-bottom' },
          ],
        },
        icon: {
          type: 'select',
          label: '图标',
          options: [
            { label: '客服', value: 'service' },
            { label: '消息', value: 'message' },
            { label: '电话', value: 'phone' },
          ],
        },
        text: { type: 'text', label: '文字' },
        color: { type: 'text', label: '按钮颜色' },
      },
      render: CustomerServiceButtonBlock,
    },
  },
};

export const previewWidths = {
  mobile: 375,
  miniapp: 375,
  web: 960,
} as const;

export function PuckEditor({
  data,
  onChange,
}: {
  data: PuckPageData;
  onChange: (data: PuckPageData) => void;
}) {
  return <Puck config={puckConfig} data={data} onChange={(nextData) => onChange(nextData as PuckPageData)} headerTitle="店铺装修编辑器" />;
}

export function PreviewRenderer({ schema }: { schema: PageSchema }) {
  const puckData = useMemo(() => backendSchemaToPuckData(schema), [schema]);
  return <Render config={puckConfig} data={puckData} />;
}

export function PreviewPage({ storageKey, pageId, slug }: { storageKey?: string; pageId?: number; slug?: string }) {
  const [localSchema, setLocalSchema] = useState<PageSchema | null>(null);

  const publishedQuery = useQuery({
    queryKey: ['page-preview', pageId, slug],
    queryFn: () => (slug ? pagesApi.getPublishedPageBySlug(slug) : pagesApi.getPublishedPage(pageId as number)),
    enabled: Boolean(pageId || slug),
  });

  useEffect(() => {
    if (!storageKey) {
      return;
    }

    const syncFromStorage = () => {
      const raw = localStorage.getItem(storageKey);
      if (!raw) {
        setLocalSchema(createDefaultSchema());
        return;
      }

      try {
        setLocalSchema(JSON.parse(raw) as PageSchema);
      } catch {
        setLocalSchema(createDefaultSchema());
      }
    };

    syncFromStorage();
    const messageHandler = (event: MessageEvent) => {
      if (event.data?.type === 'puck-preview-update' && event.data?.storageKey === storageKey && event.data?.schema) {
        setLocalSchema(event.data.schema as PageSchema);
      }
    };
    const handler = (event: StorageEvent) => {
      if (event.key === storageKey) {
        syncFromStorage();
      }
    };
    window.addEventListener('message', messageHandler);
    window.addEventListener('storage', handler);
    return () => {
      window.removeEventListener('message', messageHandler);
      window.removeEventListener('storage', handler);
    };
  }, [storageKey]);

  const schema = storageKey ? localSchema : (publishedQuery.data as PublishedPageResponse | undefined)?.schema;

  if (publishedQuery.isLoading && !storageKey) {
    return (
      <div className="preview-page-shell">
        <Spin />
      </div>
    );
  }

  if (!schema) {
    return (
      <div className="preview-page-shell">
        <Empty description="暂无可预览页面" />
      </div>
    );
  }

  return (
    <div className="preview-page-shell">
      <PreviewRenderer schema={schema} />
    </div>
  );
}
