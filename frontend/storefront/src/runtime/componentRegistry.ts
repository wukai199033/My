import type { ComponentType } from '../types';

type ComponentCapability = {
  label: string;
  dataSources?: string[];
};

export const runtimeComponentRegistry: Record<ComponentType, ComponentCapability> = {
  Page: { label: '页面容器' },
  Banner: { label: '横幅轮播' },
  Carousel: { label: '轮播图' },
  ActivityFloorNav: { label: '活动楼层导航' },
  ProductList: { label: '商品列表', dataSources: ['products', 'promotion', 'seckill'] },
  PromotionZone: { label: '优惠专区', dataSources: ['promotion'] },
  SeckillZone: { label: '秒杀专区', dataSources: ['seckill'] },
  Text: { label: '文本' },
  Image: { label: '图片' },
  Button: { label: '按钮' },
  ImageUpload: { label: '图片上传' },
  Form: { label: '表单' },
  Input: { label: '输入框' },
  Textarea: { label: '多行输入框' },
  Radio: { label: '单选框' },
  Checkbox: { label: '多选框' },
  Select: { label: '选择器' },
  FormInput: { label: '输入框' },
  FormTextarea: { label: '多行输入框' },
  FormRadio: { label: '单选框' },
  FormCheckbox: { label: '多选框' },
  FormSelect: { label: '选择器' },
  FormImageUpload: { label: '图片上传' },
  CategoryPage: { label: '分类页', dataSources: ['categories', 'products'] },
  CustomerServiceButton: { label: '客服按钮', dataSources: ['customer_service'] },
  BottomNavigation: { label: '底部导航', dataSources: ['page_navigation'] },
  ScrollNotice: { label: '滚动公告', dataSources: ['announcements'] },
  Tag: { label: '标签' },
  CountdownTimer: { label: '倒计时' },
  CouponCard: { label: '优惠券卡片', dataSources: ['coupon_templates'] },
  SearchBar: { label: '搜索框' },
  Spacer: { label: '间距块' },
  Grid: { label: '网格布局' },
  CouponBanner: { label: '优惠券横幅', dataSources: ['coupon_templates'] },
  PaymentButton: { label: '支付按钮', dataSources: ['orders', 'payments'] },
  FreightCalculator: { label: '运费计算器' },
  ProductImages: { label: '商品图集', dataSources: ['products'] },
  ProductPrice: { label: '商品价格', dataSources: ['products'] },
  ProductSpecSelector: { label: '规格选择器', dataSources: ['products'] },
  ProductDetailCore: { label: '商品详情核心', dataSources: ['products', 'reviews', 'cart'] },
  AddToCartButton: { label: '加购按钮', dataSources: ['products', 'cart'] },
  CartIcon: { label: '购物车图标', dataSources: ['cart'] },
  CartList: { label: '购物车列表', dataSources: ['cart', 'addresses'] },
  UserMenu: { label: '个人中心菜单', dataSources: ['profile', 'orders', 'addresses', 'coupons'] },
  OrderList: { label: '订单列表', dataSources: ['orders'] },
  OrderDetailCore: { label: '订单详情核心', dataSources: ['orders', 'payments', 'after_sales'] },
  CheckoutCore: { label: '订单结算核心', dataSources: ['cart', 'addresses', 'orders'] },
  PointsMallCore: { label: '积分商城核心', dataSources: ['points_exchange', 'products', 'profile'] },
  PointsProductDetailCore: { label: '积分商品详情核心', dataSources: ['points_exchange', 'products', 'profile'] },
  PointsCheckoutCore: { label: '积分兑换结算核心', dataSources: ['points_exchange', 'orders', 'addresses', 'profile'] },
  PointsRecordsCore: { label: '积分明细核心', dataSources: ['points_exchange', 'profile'] },
  AfterSaleList: { label: '售后列表', dataSources: ['after_sales'] },
  CouponCenter: { label: '优惠券中心', dataSources: ['coupons'] },
  FavoritesList: { label: '收藏列表', dataSources: ['favorites', 'cart'] },
  AddressBook: { label: '地址簿', dataSources: ['addresses'] },
  AfterSaleDetailCore: { label: '售后详情核心', dataSources: ['after_sales'] },
  AfterSaleApplyForm: { label: '售后申请表单', dataSources: ['after_sales', 'orders'] },
  ReturnShipmentForm: { label: '退货寄件表单', dataSources: ['after_sales', 'logistics'] },
  AddressEditor: { label: '地址编辑器', dataSources: ['addresses', 'regions'] },
  ReviewSubmitCore: { label: '评价提交核心', dataSources: ['reviews', 'products'] },
  ProfileEditor: { label: '个人资料编辑器', dataSources: ['profile'] },
  ProductReviews: { label: '商品评价', dataSources: ['products', 'reviews'] },
  ReviewSubmit: { label: '评价提交表单', dataSources: ['products', 'reviews'] },
  ReviewSubmitForm: { label: '评价提交表单', dataSources: ['products', 'reviews'] },
  FeedbackForm: { label: '意见反馈表单', dataSources: ['feedbacks'] },
  LoginPanel: { label: '登录面板', dataSources: ['auth', 'profile'] },
  LikeButton: { label: '点赞按钮', dataSources: ['reviews'] },
  AfterSaleEntry: { label: '售后入口', dataSources: ['after_sales'] },
  AfterSaleProgress: { label: '售后进度', dataSources: ['after_sales'] },
  QuickEntryGrid: { label: '快捷入口宫格', dataSources: ['profile', 'orders', 'coupons', 'addresses'] },
  ServiceGuaranteeBar: { label: '服务保障条' },
};

export function isSupportedRuntimeComponentType(type: string): type is ComponentType {
  return Object.prototype.hasOwnProperty.call(runtimeComponentRegistry, type);
}

export function getRuntimeComponentLabel(type: string) {
  return isSupportedRuntimeComponentType(type) ? runtimeComponentRegistry[type].label : type;
}
