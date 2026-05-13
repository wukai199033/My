import type { BackendPageNode, PageNavigationConfig, PageSchema, PuckContentItem, PuckPageData } from './api';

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

const FORM_ZONE = 'form-fields';
const GRID_ZONE = 'grid-items';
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

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function createNodeId(prefix: string) {
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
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
        title: '推荐商品',
      },
    },
  ],
  zones: {},
};
