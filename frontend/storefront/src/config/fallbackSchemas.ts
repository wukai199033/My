import type { BackendPageNode } from '../types';

type NodeProps = Record<string, unknown>;
type NodeStyle = Record<string, string | number>;

function node(id: string, type: BackendPageNode['type'], props: NodeProps, style: NodeStyle = {}, children: BackendPageNode[] = []): BackendPageNode {
  return { id, type, props, style, layout: { x: 0, y: 0, w: 24, h: 2 }, children };
}

function page(id: string, title: string, route: string, children: BackendPageNode[]): BackendPageNode {
  return {
    id,
    type: 'Page',
    props: { title, route },
    style: { backgroundColor: '#f7f8fa', minHeight: '100vh' },
    layout: { width: '100%', minHeight: '100vh' },
    children,
  };
}

function makeCategoryIllustration(label: string, bgStart: string, bgEnd: string, accent: string) {
  const first = String(label || '分').trim().slice(0, 1) || '分';
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" viewBox="0 0 160 160">
      <defs>
        <linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="${bgStart}" />
          <stop offset="100%" stop-color="${bgEnd}" />
        </linearGradient>
      </defs>
      <rect width="160" height="160" rx="40" fill="url(#g)" />
      <circle cx="118" cy="42" r="14" fill="${accent}" fill-opacity="0.18" />
      <circle cx="46" cy="120" r="20" fill="#ffffff" fill-opacity="0.26" />
      <rect x="30" y="34" width="64" height="64" rx="22" fill="#ffffff" fill-opacity="0.94" />
      <text x="62" y="77" text-anchor="middle" font-family="Arial, sans-serif" font-size="30" font-weight="700" fill="${accent}">${first}</text>
      <rect x="30" y="110" width="100" height="12" rx="6" fill="#ffffff" fill-opacity="0.62" />
      <rect x="30" y="128" width="78" height="10" rx="5" fill="#ffffff" fill-opacity="0.4" />
    </svg>
  `;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

const tabs = [
  { label: '首页', icon: 'home', link: { type: 'page', value: '/' } },
  { label: '分类', icon: 'app', link: { type: 'page', value: '/category' } },
  { label: '购物车', icon: 'cart', link: { type: 'page', value: '/cart' } },
  { label: '我的', icon: 'user', link: { type: 'page', value: '/user' } },
];

const homeCategoryItems = [
  {
    name: '服饰上新',
    description: '当季穿搭与潮流单品',
    image: makeCategoryIllustration('服', '#ffe4e6', '#fff1f2', '#e11d48'),
    link: { type: 'page', value: '/goods/list?keyword=服饰' },
  },
  {
    name: '数码潮品',
    description: '人气数码与智能设备',
    image: makeCategoryIllustration('数', '#dbeafe', '#eff6ff', '#2563eb'),
    link: { type: 'page', value: '/goods/list?keyword=数码' },
  },
  {
    name: '家居好物',
    description: '提升生活感的居家精选',
    image: makeCategoryIllustration('家', '#dcfce7', '#f0fdf4', '#16a34a'),
    link: { type: 'page', value: '/goods/list?keyword=家居' },
  },
  {
    name: '美妆个护',
    description: '护肤彩妆与精致日用',
    image: makeCategoryIllustration('美', '#fce7f3', '#fdf2f8', '#db2777'),
    link: { type: 'page', value: '/goods/list?keyword=美妆' },
  },
  {
    name: '母婴亲子',
    description: '亲子必备与成长好物',
    image: makeCategoryIllustration('母', '#fef3c7', '#fffbeb', '#d97706'),
    link: { type: 'page', value: '/goods/list?keyword=母婴' },
  },
];

function isoAfterHours(hours: number) {
  return new Date(Date.now() + hours * 60 * 60 * 1000).toISOString();
}

const makeNav = (active = 0) => node('fallback_bottom_nav', 'BottomNavigation', {
  source: 'manual',
  tabs,
  activeColor: '#ee0a24',
  inactiveColor: '#999999',
  defaultActive: active,
  backgroundColor: '#ffffff',
});

export const homeFallbackSchema = page('fallback_home', '首页', '/', [
  node('home_hero_tag', 'Tag', {
    text: '今日主推',
    color: 'red',
    size: 'large',
    shape: 'round',
  }, {
    marginTop: '8px',
  }),
  node('home_hero_title', 'Text', {
    text: '春季上新会场，爆款低至 5 折',
  }, {
    marginTop: '4px',
    fontSize: '24px',
    fontWeight: 800,
    color: '#1f2329',
    lineHeight: 1.4,
  }),
  node('home_hero_desc', 'Text', {
    text: '支持首页装修、活动承接、购物车下单与售后入口全链路联动。',
  }, {
    marginTop: '4px',
    fontSize: '14px',
    color: '#646a73',
    lineHeight: 1.7,
  }),
  node('home_search', 'SearchBar', {
    placeholder: '搜索商品、品牌或活动',
  }, {
    marginTop: '8px',
    backgroundColor: '#ffffff',
    borderRadius: '20px',
  }),
  node('home_notice', 'ScrollNotice', {
    source: 'manual',
    messages: [
      { text: '春季大促火热进行中，爆款商品下单立减', link: { type: 'page', value: '/activity?slug=activity' } },
      { text: '登录领取新人券包，购物车和我的页面支持快捷直达', link: { type: 'page', value: '/user' } },
      { text: '限时秒杀每 2 小时刷新，先到先得', link: { type: 'page', value: '/goods/list?sort=sales' } },
    ],
  }, {
    marginTop: '4px',
  }),
  node('home_banner', 'Carousel', {
    slides: [
      { title: '春季焕新', image: 'https://images.unsplash.com/photo-1523381210434-271e8be1f52b?auto=format&fit=crop&w=1200&q=80', link: { type: 'page', value: '/activity?slug=activity' } },
      { title: '数码尖货', image: 'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=1200&q=80', link: { type: 'page', value: '/goods/list?keyword=数码' } },
      { title: '家居生活节', image: 'https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=1200&q=80', link: { type: 'page', value: '/goods/list?keyword=家居' } },
    ],
    autoplay: true,
    interval: 3200,
  }, {
    marginTop: '8px',
    borderRadius: '20px',
  }),
  node('home_quick_coupon', 'CouponCard', {
    title: '新人专享礼包',
    subtitle: '首单立减 + 包邮券 + 积分加倍',
    buttonText: '立即领取',
    link: { type: 'page', value: '/user/coupons' },
  }, {
    marginTop: '8px',
    background: 'linear-gradient(135deg, #fff1f0 0%, #ffffff 100%)',
    borderRadius: '20px',
  }),
  node('home_category_title', 'Text', {
    text: '热门分类',
  }, {
    marginTop: '8px',
    fontSize: '18px',
    fontWeight: 700,
    color: '#1f2329',
  }),
  node(
    'home_categories',
    'CategoryPage',
    {
      title: '热门分类',
      sourceMode: 'manual',
      showMode: 'grid',
      showProducts: false,
      clickAction: 'jumpToPage',
      limit: 5,
      items: homeCategoryItems,
    },
    {
      padding: '16px',
      backgroundColor: '#ffffff',
      borderRadius: '20px',
    },
  ),
  node('home_flash_sale', 'CountdownTimer', {
    title: '限时秒杀',
    endTime: isoAfterHours(6),
  }, {
    marginTop: '8px',
    background: 'linear-gradient(135deg, #fff1f0 0%, #fff7e6 100%)',
    borderRadius: '20px',
  }),
  node('home_goods_cta', 'Button', {
    text: '查看全部热卖商品',
    type: 'primary',
    size: 'large',
    shape: 'round',
    link: { type: 'page', value: '/goods/list?sort=sales' },
  }, {
    marginTop: '8px',
    width: '100%',
    height: '44px',
    borderRadius: '999px',
    backgroundColor: '#ee0a24',
    color: '#ffffff',
  }),
  node('home_recommend', 'ProductList', {
    title: '推荐商品',
    layout: 'grid',
    limit: 6,
    showAddToCart: true,
    dataSource: 'recommend',
    sort: 'sales',
  }, {
    padding: '16px',
    backgroundColor: '#ffffff',
    borderRadius: '20px',
  }),
  node('home_after_sale_entry', 'AfterSaleEntry', {
    title: '售后服务中心',
    icon: 'service',
    supportedTypes: ['refund', 'return_refund', 'exchange'],
  }, {
    marginTop: '8px',
  }),
  node('home_service', 'CustomerServiceButton', { text: '客服', position: 'right-bottom' }),
  makeNav(0),
]);

export const homeBrandFallbackSchema = page('fallback_home_brand', '首页', '/', [
  node('home_brand_notice', 'ScrollNotice', {
    source: 'manual',
    messages: [
      { text: '品牌闪购专场开启，限时折扣低至 5 折' },
      { text: '支持品牌墙、爆款瀑布流、会员券与客服转化入口' },
    ],
  }, { marginTop: '8px' }),
  node('home_brand_banner', 'Carousel', {
    slides: [
      { title: '品牌闪购', image: 'https://images.unsplash.com/photo-1441986300917-64674bd600d8?auto=format&fit=crop&w=1200&q=80', link: { type: 'page', value: '/activity?slug=activity&variant=subvenue' } },
      { title: '新品会场', image: 'https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=1200&q=80', link: { type: 'page', value: '/goods/list?sort=newest' } },
    ],
    autoplay: true,
    interval: 3000,
  }, { marginTop: '8px', borderRadius: '24px' }),
  node('home_brand_title', 'Text', { text: '品牌精选墙' }, { marginTop: '10px', fontSize: '22px', fontWeight: 800, color: '#1f2329' }),
  node('home_brand_grid', 'Grid', { columns: 2 }, {
    marginTop: '8px',
  }, [
    node('brand_card_1', 'Image', { src: 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=800&q=80', link: { type: 'page', value: '/goods/list?keyword=运动' } }, { borderRadius: '20px', minHeight: '180px' }),
    node('brand_card_2', 'Image', { src: 'https://images.unsplash.com/photo-1529139574466-a303027c1d8b?auto=format&fit=crop&w=800&q=80', link: { type: 'page', value: '/goods/list?keyword=美妆' } }, { borderRadius: '20px', minHeight: '180px' }),
    node('brand_card_3', 'Image', { src: 'https://images.unsplash.com/photo-1511499767150-a48a237f0083?auto=format&fit=crop&w=800&q=80', link: { type: 'page', value: '/goods/list?keyword=家居' } }, { borderRadius: '20px', minHeight: '180px' }),
    node('brand_card_4', 'Image', { src: 'https://images.unsplash.com/photo-1512436991641-6745cdb1723f?auto=format&fit=crop&w=800&q=80', link: { type: 'page', value: '/goods/list?keyword=服饰' } }, { borderRadius: '20px', minHeight: '180px' }),
  ]),
  node('home_brand_products', 'ProductList', {
    title: '品牌爆款瀑布流',
    layout: 'grid',
    limit: 8,
    showAddToCart: true,
    sort: 'sales',
  }, { padding: '16px', backgroundColor: '#ffffff', borderRadius: '20px' }),
  node('home_brand_coupon', 'CouponCard', {
    title: '品牌馆满减券',
    subtitle: '品牌专区通用，满 299 减 40',
    buttonText: '去领取',
    link: { type: 'page', value: '/user/coupons' },
  }, { marginTop: '8px', background: 'linear-gradient(135deg, #fff1f0 0%, #ffffff 100%)', borderRadius: '20px' }),
  makeNav(0),
]);

export const categoryFallbackSchema = page('fallback_category', '分类', '/category', [
  node('category_notice', 'ScrollNotice', {
    source: 'manual',
    messages: [
      { text: '分类页支持多页面装修与分类商品动态渲染' },
      { text: '选择分类后可直接浏览商品并进入详情' },
    ],
  }, {
    marginTop: '8px',
  }),
  node('category_search', 'SearchBar', {
    placeholder: '搜索分类商品',
  }, {
    marginTop: '8px',
    padding: '10px',
    background: 'linear-gradient(135deg, rgba(255,245,246,0.96), rgba(255,255,255,0.98))',
    borderRadius: '24px',
    boxShadow: '0 14px 36px rgba(238,10,36,0.08)',
  }),
  node('category_title', 'Text', {
    text: '全部分类',
  }, {
    marginTop: '10px',
    padding: '18px 18px 6px 18px',
    fontSize: '22px',
    fontWeight: 800,
    color: '#0f172a',
    lineHeight: '1.3',
    background: 'linear-gradient(180deg, rgba(255,255,255,0.98), rgba(255,245,246,0.9))',
    borderRadius: '22px 22px 0 0',
    boxShadow: '0 12px 30px rgba(15,23,42,0.06)',
  }),
  node('category_subtitle', 'Text', {
    text: '按品类快速浏览热门商品，左侧切换分类，右侧查看精选内容',
  }, {
    marginTop: '0px',
    padding: '0 18px 18px 18px',
    fontSize: '13px',
    fontWeight: 500,
    lineHeight: '1.7',
    color: '#64748b',
    background: 'linear-gradient(180deg, rgba(255,255,255,0.98), rgba(255,245,246,0.9))',
    borderRadius: '0 0 22px 22px',
    boxShadow: '0 12px 30px rgba(15,23,42,0.06)',
  }),
  node(
    'category_tabs',
    'CategoryPage',
    {
      title: '分类导航',
      showMode: 'tabs',
      showProducts: true,
      limit: 12,
      showProductCount: true,
    },
    {
      padding: '18px',
      background: 'linear-gradient(180deg, #ffffff, #fff8f8)',
      borderRadius: '24px',
      boxShadow: '0 16px 36px rgba(15,23,42,0.06)',
    },
  ),
  node('category_recommend_title', 'Text', {
    text: '本周推荐',
  }, {
    marginTop: '8px',
    fontSize: '18px',
    fontWeight: 700,
    color: '#1f2329',
  }),
  node('category_recommend_list', 'ProductList', {
    title: '本周推荐',
    layout: 'list',
    limit: 4,
    showAddToCart: true,
    sort: 'sales',
  }, {
    padding: '16px',
    backgroundColor: '#ffffff',
    borderRadius: '20px',
  }),
  makeNav(1),
]);

export const categoryFloorFallbackSchema = page('fallback_category_floor', '分类', '/category', [
  node('category_floor_search', 'SearchBar', { placeholder: '搜索品类或活动' }, { marginTop: '8px', backgroundColor: '#ffffff', borderRadius: '20px' }),
  node('category_floor_title', 'Text', { text: '专题楼层' }, { marginTop: '8px', fontSize: '20px', fontWeight: 800, color: '#1f2329' }),
  node('category_floor_banner', 'Carousel', {
    slides: [
      { title: '夏季清凉馆', image: 'https://images.unsplash.com/photo-1503342394128-c104d54dba01?auto=format&fit=crop&w=1200&q=80', link: { type: 'page', value: '/goods/list?keyword=夏季' } },
      { title: '家居美学馆', image: 'https://images.unsplash.com/photo-1493666438817-866a91353ca9?auto=format&fit=crop&w=1200&q=80', link: { type: 'page', value: '/goods/list?keyword=家居' } },
    ],
  }, { marginTop: '8px', borderRadius: '20px' }),
  node('category_floor_group_1', 'CategoryPage', {
    title: '主题分类',
    showMode: 'grid',
    showProducts: false,
    clickAction: 'jumpToPage',
    limit: 8,
  }, { padding: '16px', backgroundColor: '#ffffff', borderRadius: '20px' }),
  node('category_floor_products', 'ProductList', {
    title: '楼层热卖',
    layout: 'list',
    limit: 6,
    showAddToCart: true,
    sort: 'sales',
  }, { padding: '16px', backgroundColor: '#ffffff', borderRadius: '20px' }),
  makeNav(1),
]);

export const activityFallbackSchema = page('fallback_activity', '活动页', '/activity', [
  node('activity_notice', 'ScrollNotice', {
    source: 'manual',
    messages: [
      { text: '活动页支持运营拖拽装修，支持一键回传编辑器' },
      { text: '支持优惠券领取、倒计时、商品推荐与自定义底部导航' },
    ],
  }, {
    marginTop: '8px',
  }),
  node('activity_image', 'Image', {
    src: 'https://images.unsplash.com/photo-1512436991641-6745cdb1723f?auto=format&fit=crop&w=1200&q=80',
    alt: 'activity hero',
    link: { type: 'page', value: '/goods/list?keyword=春季' },
  }, {
    width: '100%',
    borderRadius: '24px',
    marginTop: '8px',
  }),
  node('activity_tag', 'Tag', {
    text: '春季大促',
    color: 'red',
    size: 'large',
    shape: 'round',
    tagSource: 'manual',
  }, {
    marginTop: '12px',
  }),
  node('activity_title', 'Text', {
    text: '活动会场',
  }, {
    marginTop: '4px',
    fontSize: '22px',
    fontWeight: 700,
    color: '#1f2329',
  }),
  node('activity_desc', 'Text', {
    text: '精选服饰、数码和家居好物，支持直接进入详情页、加入购物车与参与下单。',
  }, {
    marginTop: '4px',
    fontSize: '14px',
    color: '#666666',
    lineHeight: 1.7,
  }),
  node('activity_countdown', 'CountdownTimer', {
    title: '距活动结束',
    endTime: isoAfterHours(48),
  }, {
    marginTop: '8px',
    background: 'linear-gradient(135deg, #fff1f0 0%, #fff7e6 100%)',
    borderRadius: '20px',
  }),
  node('activity_coupon', 'CouponCard', {
    title: '新人券包',
    subtitle: '登录后可进入个人中心查看可领取优惠券',
    buttonText: '查看优惠券',
    link: { type: 'page', value: '/user' },
  }, {
    marginTop: '8px',
    background: 'linear-gradient(135deg, #fff1f0 0%, #ffffff 100%)',
    borderRadius: '20px',
  }),
  node('activity_floor_nav', 'ActivityFloorNav', {
    title: '活动楼层导航',
    items: [
      { label: '优惠专区', subtitle: '领券立减', targetId: 'activity_promotion_zone' },
      { label: '秒杀专区', subtitle: '限时直降', targetId: 'activity_seckill_zone' },
    ],
  }, {
    marginTop: '8px',
  }),
  node('activity_promotion_zone', 'PromotionZone', {
    title: '活动优惠专区',
    subtitle: '自动承接后台指定商品优惠，展示优惠标签、划线价与优惠价。',
    coverImage: 'https://images.unsplash.com/photo-1520607162513-77705c0f0d4a?auto=format&fit=crop&w=1200&q=80',
    coverAlt: '活动优惠专区头图',
    moreText: '查看更多优惠商品',
    moreLink: { type: 'page', value: '/goods/list?marketing=promotion' },
    limit: 8,
    columns: 2,
    sort: 'sales',
    displayStyle: 'card',
    badgeDisplay: 'promotion',
    priceDisplay: 'promotion',
  }, {
    padding: '16px',
    backgroundColor: '#ffffff',
    borderRadius: '20px',
  }),
  node('activity_seckill_zone', 'SeckillZone', {
    title: '秒杀专区',
    subtitle: '自动聚合后台秒杀活动，商品卡展示秒杀标签、原价和秒杀价。',
    coverImage: 'https://images.unsplash.com/photo-1512436991641-6745cdb1723f?auto=format&fit=crop&w=1200&q=80',
    coverAlt: '活动秒杀专区头图',
    moreText: '查看更多秒杀商品',
    moreLink: { type: 'page', value: '/goods/list?marketing=seckill' },
    limit: 8,
    columns: 2,
    sort: 'newest',
    displayStyle: 'card',
    badgeDisplay: 'seckill',
    priceDisplay: 'seckill',
  }, {
    padding: '16px',
    backgroundColor: '#fff7f7',
    borderRadius: '20px',
  }),
  node('activity_more', 'Button', {
    text: '查看更多活动商品',
    link: { type: 'page', value: '/goods/list?keyword=春季' },
  }, {
    width: '100%',
    height: '44px',
    backgroundColor: '#ee0a24',
    color: '#ffffff',
    borderRadius: '999px',
  }),
  makeNav(0),
]);

export const activitySubvenueFallbackSchema = page('fallback_activity_subvenue', '活动页', '/activity', [
  node('activity_subvenue_tag', 'Tag', { text: '分会场', color: 'red', size: 'large', shape: 'round' }, { marginTop: '8px' }),
  node('activity_subvenue_title', 'Text', { text: '品牌分会场精选' }, { marginTop: '4px', fontSize: '24px', fontWeight: 800, color: '#1f2329' }),
  node('activity_subvenue_desc', 'Text', { text: '支持专题楼层、品牌聚合、优惠券和爆款流量承接。' }, { marginTop: '4px', fontSize: '14px', color: '#646a73', lineHeight: 1.7 }),
  node('activity_subvenue_banner', 'Carousel', {
    slides: [
      { title: '数码分会场', image: 'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=1200&q=80', link: { type: 'page', value: '/goods/list?keyword=数码' } },
      { title: '生活方式馆', image: 'https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=1200&q=80', link: { type: 'page', value: '/goods/list?keyword=生活' } },
    ],
  }, { marginTop: '8px', borderRadius: '24px' }),
  node('activity_subvenue_coupon', 'CouponCard', {
    title: '分会场专享券',
    subtitle: '限时领取，支持详情页与活动页直接核销',
    buttonText: '马上领取',
    link: { type: 'page', value: '/user/coupons' },
  }, { marginTop: '8px', background: 'linear-gradient(135deg, #fff1f0 0%, #ffffff 100%)', borderRadius: '20px' }),
  node('activity_subvenue_floor_nav', 'ActivityFloorNav', {
    title: '分会场楼层导航',
    items: [
      { label: '分会场优惠', subtitle: '领券立减', targetId: 'activity_subvenue_promotion_zone' },
      { label: '分会场秒杀', subtitle: '限时直降', targetId: 'activity_subvenue_seckill_zone' },
    ],
  }, { marginTop: '8px' }),
  node('activity_subvenue_promotion_zone', 'PromotionZone', {
    title: '分会场优惠专区',
    subtitle: '自动承接分会场指定商品优惠，突出优惠标签与优惠价。',
    coverImage: 'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=1200&q=80',
    coverAlt: '分会场优惠专区头图',
    moreText: '查看更多优惠',
    moreLink: { type: 'page', value: '/goods/list?marketing=promotion' },
    limit: 8,
    columns: 2,
    sort: 'sales',
    displayStyle: 'card',
    badgeDisplay: 'promotion',
    priceDisplay: 'promotion',
  }, { padding: '16px', backgroundColor: '#ffffff', borderRadius: '20px' }),
  node('activity_subvenue_seckill_zone', 'SeckillZone', {
    title: '分会场秒杀专区',
    subtitle: '自动聚合分会场秒杀活动，突出秒杀标签与秒杀价。',
    coverImage: 'https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=1200&q=80',
    coverAlt: '分会场秒杀专区头图',
    moreText: '查看更多秒杀',
    moreLink: { type: 'page', value: '/goods/list?marketing=seckill' },
    limit: 8,
    columns: 2,
    sort: 'newest',
    displayStyle: 'card',
    badgeDisplay: 'seckill',
    priceDisplay: 'seckill',
  }, { padding: '16px', backgroundColor: '#fff7f7', borderRadius: '20px' }),
  node('activity_subvenue_after_sale', 'AfterSaleEntry', {
    title: '售后与客服快速入口',
    icon: 'service',
    supportedTypes: ['refund', 'return_refund', 'exchange'],
  }, { marginTop: '8px' }),
  makeNav(0),
]);

export const productDetailFallbackSchema = page('fallback_product_detail', '商品详情', '/goods/detail', [
  node('product_detail_tag', 'Tag', {
    text: '详情承接页',
    color: 'red',
    size: 'large',
    shape: 'round',
  }, {
    marginTop: '8px',
  }),
  node('product_detail_desc', 'Text', {
    text: '支持图文详情、购买转化、优惠券承接与售后服务入口组合装修。',
  }, {
    marginTop: '4px',
    fontSize: '14px',
    color: '#646a73',
    lineHeight: 1.7,
  }),
  node('product_detail_coupon', 'CouponCard', {
    title: '详情页专享券',
    subtitle: '支持改成会员权益、服务卖点或关联活动入口。',
    buttonText: '立即领取',
    link: { type: 'page', value: '/user/coupons' },
  }, {
    marginTop: '8px',
    background: 'linear-gradient(135deg, #fff7e6 0%, #ffffff 100%)',
    borderRadius: '20px',
  }),
  node('product_detail_service_grid', 'ServiceGuaranteeBar', {
    title: '服务保障',
    variant: 'card',
    columns: 4,
    items: [
      { title: '正品保障', description: '官方正品', icon: 'shield', action: 'modal', modalTitle: '正品保障', modalContent: '平台精选官方正品，支持质检与售后保障。' },
      { title: '极速发货', description: '24小时出库', icon: 'truck', action: 'modal', modalTitle: '极速发货', modalContent: '工作日付款后优先配货，最快当天发出。' },
      { title: '7天无忧', description: '售后保障', icon: 'refresh', action: 'modal', modalTitle: '7天无忧', modalContent: '支持退换与售后跟踪，问题订单快速处理。' },
      { title: '在线客服', description: '专属服务', icon: 'service', action: 'contactService' },
    ],
  }, {
    marginTop: '8px',
    padding: '12px',
    backgroundColor: '#ffffff',
    borderRadius: '20px',
  }),
  node('product_detail_core', 'ProductDetailCore', {
    productSource: 'current',
    productId: '',
    showDescription: true,
    showReviews: true,
    showCartIcon: true,
    addToCartText: '加入购物车',
    buyNowText: '立即购买',
    reviewTitle: '用户评价',
    pageSize: 6,
  }, {
    marginTop: '8px',
  }),
  node('product_detail_related_title', 'Text', {
    text: '相关推荐',
    fontSize: 18,
  }, {
    marginTop: '8px',
    fontWeight: 700,
    color: '#1f2329',
  }),
  node('product_detail_related_products', 'ProductList', {
    title: '你可能还喜欢',
    layout: 'grid',
    limit: 4,
    showAddToCart: true,
    sort: 'sales',
  }, {
    marginTop: '8px',
    padding: '12px',
    backgroundColor: '#ffffff',
    borderRadius: '20px',
  }),
  node('product_detail_after_sale', 'AfterSaleEntry', {
    title: '售后与客服入口',
    icon: 'service',
    supportedTypes: ['refund', 'return_refund', 'exchange'],
  }, {
    marginTop: '8px',
  }),
]);

export const cartFallbackSchema = page('fallback_cart', '购物车', '/cart', [
  node('cart_page_title', 'Text', {
    text: '待结算商品',
  }, {
    marginTop: '8px',
    fontSize: '22px',
    fontWeight: 800,
    color: '#1f2329',
  }),
  node('cart_page_desc', 'Text', {
    text: '支持编辑凑单券、购物车主区与推荐商品模块。',
  }, {
    marginTop: '4px',
    fontSize: '14px',
    color: '#646a73',
    lineHeight: 1.7,
  }),
  node('cart_page_coupon', 'CouponCard', {
    title: '购物车凑单券',
    subtitle: '可改成满减提示、活动提醒或换购入口。',
    buttonText: '去凑单',
    link: { type: 'page', value: '/activity?slug=activity' },
  }, {
    marginTop: '8px',
    background: 'linear-gradient(135deg, #fff1f0 0%, #ffffff 100%)',
    borderRadius: '20px',
  }),
  node('cart_page_empty_image', 'Image', {
    src: 'https://images.unsplash.com/photo-1556740749-887f6717d7e4?auto=format&fit=crop&w=900&q=80',
    alt: '空购物车引导',
  }, {
    marginTop: '8px',
    borderRadius: '20px',
  }),
  node('cart_page_empty_text', 'Text', {
    text: '购物车为空时可展示推荐活动、热卖商品或新人引导文案。',
  }, {
    marginTop: '4px',
    fontSize: '14px',
    color: '#646a73',
    lineHeight: 1.7,
    textAlign: 'center',
  }),
  node('cart_page_empty_button', 'Button', {
    text: '去首页逛逛',
    type: 'primary',
    link: { type: 'page', value: '/' },
  }, {
    marginTop: '8px',
  }),
  node('cart_page_core', 'CartList', {
    submitText: '去结算',
  }, {
    marginTop: '8px',
  }),
  node('cart_page_settlement_note', 'Text', {
    text: '结算说明：运费、优惠与赠品规则可在此处承接展示。',
  }, {
    marginTop: '8px',
    padding: '12px',
    backgroundColor: '#ffffff',
    borderRadius: '16px',
    fontSize: '13px',
    color: '#646a73',
  }),
  node('cart_page_recommend', 'ProductList', {
    title: '凑单推荐',
    layout: 'grid',
    limit: 4,
    showAddToCart: true,
    sort: 'sales',
  }, {
    marginTop: '8px',
    padding: '16px',
    backgroundColor: '#ffffff',
    borderRadius: '20px',
  }),
  makeNav(2),
]);

export const userCenterFallbackSchema = page('fallback_user_center', '个人中心', '/user', [
  node('user_center_tag', 'Tag', {
    text: '会员中心',
    color: 'red',
    size: 'large',
    shape: 'round',
  }, {
    marginTop: '8px',
  }),
  node('user_center_desc', 'Text', {
    text: '支持我的订单、优惠券、收藏、地址与售后入口组合装修。',
  }, {
    marginTop: '4px',
    fontSize: '14px',
    color: '#646a73',
    lineHeight: 1.7,
  }),
  node('user_center_coupon', 'CouponCard', {
    title: '会员专享权益',
    subtitle: '支持改成券包、成长值、活动权益或会员说明。',
    buttonText: '查看权益',
    link: { type: 'page', value: '/user/coupons' },
  }, {
    marginTop: '8px',
    background: 'linear-gradient(135deg, #fff7e6 0%, #ffffff 100%)',
    borderRadius: '20px',
  }),
  node('user_center_member_banner', 'Image', {
    src: 'https://images.unsplash.com/photo-1556742049-0cfed4f6a45d?auto=format&fit=crop&w=1200&q=80',
    alt: '会员卡头部',
  }, {
    marginTop: '8px',
    borderRadius: '20px',
  }),
  node('user_center_member_note', 'Text', {
    text: '可在这里展示会员等级、积分说明、生日礼与成长权益。',
  }, {
    marginTop: '4px',
    fontSize: '14px',
    color: '#646a73',
    lineHeight: 1.7,
  }),
  node('user_center_quick_grid', 'QuickEntryGrid', {
    title: '快捷入口',
    variant: 'card',
    columns: 4,
    items: [
      { label: '全部订单', subtitle: '查看全部订单', icon: 'order', unreadCount: 2, link: { type: 'page', value: '/pages/order/list' } },
      { label: '我的优惠券', subtitle: '权益与优惠', icon: 'coupon', badgeText: 'HOT', badgeTone: 'gold', link: { type: 'page', value: '/pages/user/coupons' } },
      { label: '我的收藏', subtitle: '商品与内容', icon: 'favorite', badgeText: 'NEW', badgeTone: 'red', link: { type: 'page', value: '/pages/user/favorites' } },
      { label: '地址管理', subtitle: '收货地址维护', icon: 'address', link: { type: 'page', value: '/pages/user/address/list' } },
    ],
  }, {
    marginTop: '8px',
    padding: '12px',
    backgroundColor: '#ffffff',
    borderRadius: '20px',
  }),
  node('user_center_core', 'UserMenu', {}, {
    marginTop: '8px',
  }),
  node('user_center_orders', 'OrderList', {
    defaultStatus: '',
  }, {
    marginTop: '8px',
  }),
  node('user_center_after_sale', 'AfterSaleEntry', {
    title: '售后服务',
    icon: 'service',
    supportedTypes: ['refund', 'return_refund', 'exchange'],
  }, {
    marginTop: '8px',
  }),
  makeNav(3),
]);

export const loginFallbackSchema = page('fallback_login', '登录', '/login', [
  node('login_panel_banner', 'Image', {
    src: 'https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=1200&q=80',
    alt: '登录欢迎图',
  }, {
    marginTop: '8px',
    borderRadius: '24px',
  }),
  node('login_panel_tag', 'Tag', {
    text: '会员登录',
    color: 'red',
    size: 'large',
    shape: 'round',
  }, {
    marginTop: '8px',
  }),
  node('login_panel_desc', 'Text', {
    text: '可单独编辑欢迎图、登录说明、协议提醒、第三方登录占位和登录核心表单。',
  }, {
    marginTop: '4px',
    fontSize: '14px',
    color: '#646a73',
    lineHeight: 1.7,
  }),
  node('login_panel_core', 'LoginPanel', {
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
  }, {
    marginTop: '8px',
  }),
  node('login_agreement_note', 'Text', {
    text: '登录即表示你已阅读并同意《用户协议》《隐私政策》及平台服务条款。',
  }, {
    marginTop: '8px',
    fontSize: '12px',
    color: '#8c8c8c',
    lineHeight: 1.7,
    textAlign: 'center',
  }),
  node('login_third_party_title', 'Text', {
    text: '第三方快捷登录',
  }, {
    marginTop: '8px',
    fontSize: '14px',
    fontWeight: 700,
    color: '#1f2329',
    textAlign: 'center',
  }),
  node('login_third_party_grid', 'Grid', {
    columns: 3,
  }, {
    marginTop: '8px',
    padding: '12px',
    backgroundColor: '#ffffff',
    borderRadius: '20px',
    gap: '8px',
  }, [
    node('login_third_party_wechat', 'Button', { text: '微信登录', type: 'default' }),
    node('login_third_party_apple', 'Button', { text: 'Apple 登录', type: 'default' }),
    node('login_third_party_sms', 'Button', { text: '短信登录', type: 'default' }),
  ]),
  node('login_guest_button', 'Button', {
    text: '先逛逛商城',
    type: 'default',
    link: { type: 'page', value: '/' },
  }, {
    marginTop: '8px',
  }),
]);

export const orderListFallbackSchema = page('fallback_order_list', '订单列表', '/order/list', [
  node('order_list_core', 'OrderList', {
    defaultStatus: '',
  }, {
    marginTop: '8px',
  }),
  makeNav(3),
]);

export const orderDetailFallbackSchema = page('fallback_order_detail', '订单详情', '/order/detail', [
  node('order_detail_core', 'OrderDetailCore', {}, {
    marginTop: '8px',
  }),
]);

export const checkoutFallbackSchema = page('fallback_order_checkout', '订单结算', '/order/checkout', [
  node('checkout_core', 'CheckoutCore', {
    submitText: '提交订单',
  }, {
    marginTop: '8px',
  }),
]);

export const pointsMallFallbackSchema = page('fallback_points_mall', '积分商城', '/points', [
  node('points_mall_tag', 'Tag', {
    text: '积分兑换',
    color: 'red',
    size: 'large',
    shape: 'round',
  }, {
    marginTop: '8px',
  }),
  node('points_mall_desc', 'Text', {
    text: '支持积分商品列表、筛选推荐、兑换入口与规则说明可视化装修。',
  }, {
    marginTop: '4px',
    fontSize: '14px',
    color: '#646a73',
    lineHeight: 1.7,
  }),
  node('points_mall_core', 'PointsMallCore', {
    title: '积分商城',
    subtitle: '精选好物支持积分兑换，部分商品支持积分加补差购买。',
    showBalance: true,
    showFilters: true,
    defaultSort: 'recommended',
    recommendOnly: false,
    limit: 20,
  }, {
    marginTop: '8px',
  }),
  makeNav(3),
]);

export const pointsDetailFallbackSchema = page('fallback_points_detail', '积分商品详情', '/points/detail', [
  node('points_detail_core', 'PointsProductDetailCore', {
    buyButtonText: '立即兑换',
    showBalance: true,
  }, {
    marginTop: '8px',
  }),
]);

export const pointsCheckoutFallbackSchema = page('fallback_points_checkout', '确认兑换', '/points/checkout', [
  node('points_checkout_core', 'PointsCheckoutCore', {
    submitText: '提交兑换订单',
  }, {
    marginTop: '8px',
  }),
]);

export const pointsRecordsFallbackSchema = page('fallback_points_records', '积分明细', '/user/points', [
  node('points_records_core', 'PointsRecordsCore', {
    title: '当前积分',
    emptyText: '暂无积分记录',
    emptyDescription: '下单赠分、积分兑换和后台调账记录会展示在这里。',
  }, {
    marginTop: '8px',
  }),
  makeNav(3),
]);

export const afterSaleListFallbackSchema = page('fallback_after_sale_list', '售后列表', '/after-sale/list', [
  node('after_sale_list_core', 'AfterSaleList', {}, {
    marginTop: '8px',
  }),
]);

export const afterSaleDetailFallbackSchema = page('fallback_after_sale_detail', '售后详情', '/after-sale/detail', [
  node('after_sale_detail_core', 'AfterSaleDetailCore', {
    showRefundTimeline: true,
    showLogisticsMap: true,
    showRefundSection: true,
    showAddress: true,
    showReturnAddress: true,
    showActionBar: true,
  }, {
    marginTop: '8px',
  }),
]);

export const afterSaleApplyFallbackSchema = page('fallback_after_sale_apply', '申请售后', '/after-sale/apply', [
  node('after_sale_apply_form', 'AfterSaleApplyForm', {
    maxImages: 6,
    showRefundAmount: true,
    submitText: '提交申请',
  }, {
    marginTop: '8px',
  }),
]);

export const returnShipmentFallbackSchema = page('fallback_return_shipment', '退货寄件', '/after-sale/return-ship', [
  node('return_shipment_form', 'ReturnShipmentForm', {
    submitText: '确认提交',
  }, {
    marginTop: '8px',
  }),
]);

export const couponCenterFallbackSchema = page('fallback_coupon_center', '我的优惠券', '/user/coupons', [
  node('coupon_center_core', 'CouponCenter', {}, {
    marginTop: '8px',
  }),
  makeNav(3),
]);

export const favoritesFallbackSchema = page('fallback_favorites', '我的收藏', '/user/favorites', [
  node('favorites_core', 'FavoritesList', {}, {
    marginTop: '8px',
  }),
  makeNav(3),
]);

export const addressBookFallbackSchema = page('fallback_address_book', '收货地址', '/user/address/index', [
  node('address_book_core', 'AddressBook', {}, {
    marginTop: '8px',
  }),
]);

export const addressEditorFallbackSchema = page('fallback_address_editor', '编辑地址', '/user/address/edit', [
  node('address_editor_core', 'AddressEditor', {
    submitText: '保存地址',
  }, {
    marginTop: '8px',
  }),
]);

export const reviewSubmitFallbackSchema = page('fallback_review_submit', '提交评价', '/review/submit', [
  node('review_submit_core', 'ReviewSubmitCore', {
    maxImages: 6,
    showAnonymousOption: true,
    submitText: '提交评价',
  }, {
    marginTop: '8px',
  }),
]);

export const profileEditorFallbackSchema = page('fallback_profile_editor', '个人资料', '/user/profile', [
  node('profile_editor_core', 'ProfileEditor', {
    saveText: '保存资料',
  }, {
    marginTop: '8px',
  }),
  makeNav(3),
]);

export const feedbackFallbackSchema = page('fallback_feedback', '意见反馈', '/user/feedback', [
  node('feedback_form_core', 'FeedbackForm', {
    title: '意见反馈',
    showContactField: true,
    showImageUpload: true,
    maxImages: 6,
    submitText: '提交反馈',
  }, {
    marginTop: '8px',
  }),
]);
