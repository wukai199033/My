import { lazy, Suspense, useEffect, useMemo, useState, type ReactNode } from 'react';
import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import dayjs from 'dayjs';
import {
  BarsOutlined,
  DashboardOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  PictureOutlined,
  PlusOutlined,
  SafetyOutlined,
  SendOutlined,
  SettingOutlined,
  ShoppingCartOutlined,
  ShopOutlined,
  TeamOutlined,
  UserOutlined,
} from '@ant-design/icons';
import type { MenuProps } from 'antd';
import {
  App as AntdApp,
  Avatar,
  Breadcrumb,
  Button,
  Card,
  ConfigProvider,
  Descriptions,
  Divider,
  Drawer,
  Dropdown,
  Form,
  Input,
  InputNumber,
  Layout,
  Menu,
  Modal,
  Popconfirm,
  Result,
  Select,
  Skeleton,
  Space,
  Spin,
  Table,
  Tag,
  Tabs,
  Timeline,
  Typography,
} from 'antd';
import zhCN from 'antd/locale/zh_CN';
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import {
  authApi,
  customerServiceApi,
  customersApi,
  formatCurrency,
  hasAdminAccess,
  hasSuperuserAccess,
  logisticsApi,
  memberLevelsApi,
  ordersApi,
  productsApi,
  tagsApi,
  useAuthStore,
  type Customer,
  type CartItem,
  type CustomerPayload,
  type FavoriteItem,
  type LoginPayload,
  type LogisticsCompanyOption,
  type Order,
  type PointsAdjustPayload,
  type PointsRecord,
  type PointsRecordType,
  type Product,
  type ProductQuery,
  type RefundOrderPayload,
  type ShipAddressOption,
  type ShipOrderPayload,
} from './api';
import {
  CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY,
  CustomerServiceMenuBadge,
  getUnreadSummaryCount,
} from './customerServiceUnread';
import { FeedbackRegistrar } from './feedback';
import { flattenProductCategories } from './productCategories';
import './index.css';

const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const MarketingPage = lazy(() => import('./pages/MarketingPage'));
const AnnouncementsPage = lazy(() => import('./pages/AnnouncementsPage'));
const CouponTemplatesPage = lazy(() => import('./pages/CouponTemplatesPage'));
const SeckillPage = lazy(() => import('./pages/SeckillPage'));
const ReviewAuditPage = lazy(() => import('./pages/ReviewAuditPage'));
const ReviewLikeListPage = lazy(() => import('./pages/ReviewLikeListPage'));
const PointsRulesPage = lazy(() => import('./pages/PointsRulesPage'));
const PointsExchangeSettingsPage = lazy(() => import('./pages/PointsExchangeSettingsPage'));
const PointsExchangeDashboardPage = lazy(() => import('./pages/PointsExchangeDashboardPage'));
const PointsExchangeOrdersPage = lazy(() => import('./pages/PointsExchangeOrdersPage'));
const OrderFulfillmentSettingsPage = lazy(() => import('./pages/OrderFulfillmentSettingsPage'));
const PaymentConfigsPage = lazy(() => import('./pages/PaymentConfigsPage'));
const PageEditorPage = lazy(() => import('./pages/PageEditorPage'));
const PagePreviewSettingsPage = lazy(() => import('./pages/PagePreviewSettingsPage'));
const TemplateManagerPage = lazy(() => import('./pages/TemplateManagerPage'));
const PublishExportPage = lazy(() => import('./pages/PublishExportPage'));
const ProductEditorPage = lazy(() => import('./pages/ProductEditorPage'));
const ProductCategorySettingsPage = lazy(() => import('./pages/ProductCategorySettingsPage'));
const TagSettingsPage = lazy(() => import('./pages/TagSettingsPage'));
const MemberLevelsPage = lazy(() => import('./pages/MemberLevelsPage'));
const CustomerServicePage = lazy(() => import('./pages/CustomerServicePage'));
const AfterSalesPage = lazy(() => import('./pages/AfterSalesPage'));
const AfterSaleTypeSettingsPage = lazy(() => import('./pages/AfterSaleTypeSettingsPage'));
const AfterSaleQualityCenterPage = lazy(() => import('./pages/AfterSaleQualityCenterPage'));
const AfterSaleTransactionTracePage = lazy(() => import('./pages/AfterSaleTransactionTracePage'));
const FeedbackHandlePage = lazy(() => import('./pages/FeedbackHandlePage'));
const CartOrdersPage = lazy(() => import('./pages/CartOrdersPage'));
const UserManagementPage = lazy(() => import('./pages/UserManagementPage'));
const LegalDocumentsPage = lazy(() => import('./pages/LegalDocumentsPage'));
const PreviewRoutePage = lazy(async () => ({ default: (await import('./pages/PageEditorPage')).PreviewRoutePage }));
const PublishedPageRoutePage = lazy(async () => ({ default: (await import('./pages/PageEditorPage')).PublishedPageRoutePage }));
const LogisticsCompaniesPage = lazy(async () => ({ default: (await import('./logistics')).LogisticsCompaniesPage }));
const ShipAddressesPage = lazy(async () => ({ default: (await import('./logistics')).ShipAddressesPage }));
const FreightTemplatesPage = lazy(async () => ({ default: (await import('./logistics')).FreightTemplatesPage }));
const LogisticsApiSettingsPage = lazy(async () => ({ default: (await import('./logistics')).LogisticsApiSettingsPage }));
const ShippingManagementPage = lazy(() => import('./pages/ShippingManagementPage'));
const formatShipAddressLabel = async (address: ShipAddressOption) => (await import('./logistics')).formatShipAddressLabel(address);

const { Header, Sider, Content } = Layout;
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
      staleTime: 60_000,
    },
    mutations: {
      retry: 0,
    },
  },
});

const statusColorMap: Record<string, string> = {
  pending: 'gold',
  paid: 'blue',
  shipped: 'green',
  completed: 'cyan',
  closed: 'default',
  refunding: 'orange',
  refunded: 'red',
  success: 'green',
  failed: 'red',
  refund: 'orange',
};

const breadcrumbLabelMap: Record<string, string> = {
  dashboard: '数据看板',
  products: '商品管理',
  orders: '订单管理',
  'shipping-management': '发货管理',
  cart: '购物车',
  customers: '客户管理',
  service: '售后服务',
  'customer-service': '客服中心',
  'after-sales': '售后处理',
  'after-sale-types': '售后类型配置',
  'quality-center': '质检中心',
  'transaction-traces': '事务追踪',
  marketing: '营销活动',
  'coupon-templates': '优惠券模板',
  announcements: '公告管理',
  seckill: '秒杀活动',
  reviews: '评价审核',
  'review-likes': '评论点赞',
  editor: '站点编辑器',
  settings: '系统设置',
  logistics: '物流设置',
  companies: '物流公司',
  addresses: '发货地址',
  'freight-templates': '运费模板',
  payment: '支付配置',
  tags: '标签管理',
  categories: '分类管理',
  'points-rules': '积分规则',
  'points-exchange': '积分兑换',
  'exchange-dashboard': '兑换看板',
  'exchange-orders': '兑换订单',
  'member-levels': '会员等级',
  'page-preview': '手机预览配置',
  'user-management': '用户管理',
  feedbacks: '反馈处理',
  templates: '模板管理',
  publish: '发布导出',
  preview: '页面预览',
  login: '登录',
};

const pointsTypeLabelMap: Record<PointsRecordType, string> = {
  earn: '赚取',
  spend: '消耗',
  adjust: '调整',
};

const pointsTypeColorMap: Record<PointsRecordType, string> = {
  earn: 'green',
  spend: 'red',
  adjust: 'blue',
};

function RouteLoading() {
  return (
    <div className="fullscreen-loading">
      <Spin size="large" />
    </div>
  );
}

function LazyPage({ children }: { children: ReactNode }) {
  return <Suspense fallback={<RouteLoading />}>{children}</Suspense>;
}

function RequireAuth() {
  const location = useLocation();
  const { accessToken, user, setUser, clearAuth } = useAuthStore();

  const profileQuery = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: authApi.me,
    enabled: Boolean(accessToken) && !user,
    retry: false,
  });

  useEffect(() => {
    if (profileQuery.data) {
      setUser(profileQuery.data);
    }
  }, [profileQuery.data, setUser]);

  useEffect(() => {
    if (profileQuery.isError) {
      clearAuth();
    }
  }, [clearAuth, profileQuery.isError]);

  if (!accessToken) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (profileQuery.isLoading && !user) {
    return <RouteLoading />;
  }

  return <Outlet />;
}

function GuestOnlyRoute() {
  const { accessToken } = useAuthStore();
  return accessToken ? <Navigate to="/dashboard" replace /> : <Outlet />;
}

function AdminOnlyRoute() {
  const { user } = useAuthStore();
  if (!hasAdminAccess(user)) {
    return (
      <div className="page-shell center-shell">
        <Result status="403" title="403" subTitle="当前账号没有访问系统设置的权限。" />
      </div>
    );
  }
  return <Outlet />;
}

function SuperAdminOnlyRoute() {
  const { user } = useAuthStore();
  if (!hasSuperuserAccess(user)) {
    return (
      <div className="page-shell center-shell">
        <Result status="403" title="403" subTitle="仅超级管理员可访问用户管理模块。" />
      </div>
    );
  }
  return <Outlet />;
}

function AppLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, clearAuth } = useAuthStore();
  const [collapsed, setCollapsed] = useState(false);
  const isAdmin = hasAdminAccess(user);
  const isSuperuser = hasSuperuserAccess(user);
  const queryClient = useQueryClient();
  const unreadSummaryQuery = useQuery({
    queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY,
    queryFn: customerServiceApi.getUnreadSummary,
    enabled: isAdmin,
    staleTime: 10_000,
    gcTime: 30_000,
    refetchOnWindowFocus: false,
    refetchInterval: 10_000,
    refetchIntervalInBackground: false,
  });
  const unreadSummaryCount = getUnreadSummaryCount(unreadSummaryQuery.data);

  const flattenMenuKeys = (items: MenuProps['items']): string[] => {
    if (!items) return [];
    return items.flatMap((item) => {
      if (item && 'children' in item && item.children) {
        return flattenMenuKeys(item.children as MenuProps['items']);
      }
      return item && 'key' in item && typeof item.key === 'string' ? [item.key] : [];
    });
  };

  const menuItems = useMemo<MenuProps['items']>(
    () => {
      const customerServiceMenu = CustomerServiceMenuBadge({
        count: unreadSummaryCount,
        collapsed,
        icon: <TeamOutlined />,
        label: '客服中心',
      });

      const adminLogistics: MenuProps['items'] = [
        { key: '/settings/logistics/companies', label: '物流公司' },
        { key: '/settings/logistics/addresses', label: '发货地址' },
        { key: '/settings/logistics/freight-templates', label: '运费模板' },
        { key: '/settings/logistics-api', label: '物流 API 配置' },
      ];

      const adminAfterSales: MenuProps['items'] = [
        { key: '/service/after-sales', label: '售后处理' },
        { key: '/service/after-sale-types', label: '售后类型配置' },
        { key: '/service/quality-center', label: '质检中心' },
        { key: '/service/transaction-traces', label: '事务追踪' },
      ];

      const adminCustomer: MenuProps['items'] = [
        { key: '/customer-service', label: customerServiceMenu.label, icon: customerServiceMenu.icon },
        { key: '/settings/member-levels', label: '会员等级' },
        { key: '/settings/points-rules', label: '积分规则' },
        { key: '/settings/points-exchange', label: '积分兑换配置' },
        { key: '/points-exchange/orders', label: '兑换订单' },
      ];

      const adminSystem: MenuProps['items'] = [
        ...(isSuperuser ? [{ key: '/settings/user-management', label: '用户管理' }] : []),
        { key: '/settings/legal-documents', label: '用户协议' },
        { key: '/settings/payment', label: '支付配置' },
      ];

      return [
        {
          key: 'group-dashboard',
          label: '数据看板',
          icon: <DashboardOutlined />,
          children: [
            { key: '/dashboard', label: '总览数据' },
            ...(isAdmin ? [{ key: '/points-exchange/dashboard', label: '积分兑换看板' }] : []),
          ],
        },
        {
          key: 'group-products',
          label: '商品中心',
          icon: <ShopOutlined />,
          children: [
            { key: '/products', label: '商品管理' },
            ...(isAdmin ? [
              { key: '/settings/categories', label: '分类管理' },
              { key: '/settings/tags', label: '标签管理' },
            ] : []),
          ],
        },
        {
          key: 'group-orders',
          label: '交易履约',
          icon: <ShoppingCartOutlined />,
          children: [
            { key: '/orders', label: '订单管理' },
            { key: '/shipping-management', label: '发货管理' },
            ...(isAdmin ? [
              { key: '/cart/orders', label: '购物车订单' },
              { key: '/settings/order-fulfillment', label: '订单履约设置' },
            ] : []),
          ],
        },
        ...(isAdmin
          ? [{
              key: 'group-logistics',
              label: '物流管理',
              icon: <SendOutlined />,
              children: adminLogistics,
            }]
          : []),
        {
          key: 'group-crm',
          label: '客户营销',
          icon: <TeamOutlined />,
          children: [
            { key: '/customers', label: '客户管理' },
            { key: '/marketing', label: '营销活动' },
            ...(isAdmin ? adminCustomer : []),
          ],
        },
        ...(isAdmin
          ? [{
              key: 'group-after-sales',
              label: '售后服务',
              icon: <SafetyOutlined />,
              children: adminAfterSales,
            }]
          : []),
        {
          key: 'group-pages',
          label: '页面装修',
          icon: <PictureOutlined />,
          children: [
            { key: '/editor', label: '站点编辑器' },
            { key: '/templates', label: '模板管理' },
            ...(isAdmin ? [
              { key: '/settings/page-preview', label: '手机预览配置' },
              { key: '/publish', label: '发布导出' },
            ] : []),
          ],
        },
        ...(isAdmin
          ? [{
              key: 'group-system',
              label: '系统设置',
              icon: <SettingOutlined />,
              children: adminSystem,
            }]
          : []),
      ];
    },
    [collapsed, isAdmin, isSuperuser, unreadSummaryCount],
  );

  const selectedKey = useMemo(() => {
    const keys = flattenMenuKeys(menuItems);
    return keys.find((k) => location.pathname.startsWith(k)) ?? '';
  }, [menuItems, location.pathname]);

  const breadcrumbItems = useMemo(
    () =>
      location.pathname
        .split('/')
        .filter(Boolean)
        .map((segment) => ({ title: breadcrumbLabelMap[segment] ?? segment })),
    [location.pathname],
  );

  const dropdownItems: MenuProps['items'] = [
    {
      key: 'profile',
      label: `${user?.username || '当前用户'} (${user?.roles.map((role) => role.name).join(', ') || '访客'})`,
      icon: <UserOutlined />,
      disabled: true,
    },
    { type: 'divider' },
    {
      key: 'logout',
      label: '退出登录',
      icon: <LogoutOutlined />,
      onClick: () => {
        clearAuth();
        navigate('/login', { replace: true });
      },
    },
  ];

  return (
    <Layout className="app-layout">
      <Sider collapsible collapsed={collapsed} trigger={null} width={240}>
        <div className="app-logo">
          <BarsOutlined />
          {!collapsed && <span>有赞风格电商管理台</span>}
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={selectedKey ? [String(selectedKey)] : []}
          items={menuItems}
          onClick={({ key }: { key: string }) => {
            if (location.pathname === key) {
              void queryClient.invalidateQueries();
            }
            navigate(key);
          }}
        />
      </Sider>
      <Layout>
        <Header className="app-header">
          <Space size="middle">
            <Button type="text" icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />} onClick={() => setCollapsed((value) => !value)} />
            <Breadcrumb items={breadcrumbItems} />
          </Space>
          <Dropdown menu={{ items: dropdownItems }} trigger={['click']}>
            <Space className="header-user" size="middle">
              <Avatar icon={<UserOutlined />} />
              <div>
                <Typography.Text strong>{user?.username || '未命名用户'}</Typography.Text>
                <br />
                <Typography.Text type="secondary">{user?.email || '暂无邮箱'}</Typography.Text>
              </div>
            </Space>
          </Dropdown>
        </Header>
        <Content className="app-content">
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}

function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { setAuth, setUser } = useAuthStore();

  const loginMutation = useMutation({
    mutationFn: async (payload: LoginPayload) => {
      const token = await authApi.login(payload);
      setAuth(token);
      const profile = await authApi.me();
      setUser(profile);
      return profile;
    },
    onSuccess: () => {
      const nextPath = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || '/dashboard';
      navigate(nextPath, { replace: true });
    },
  });

  return (
    <div className="login-shell">
      <Card className="login-card">
        <Typography.Title level={2}>有赞风格电商管理台</Typography.Title>
        <Typography.Paragraph type="secondary">
          使用 FastAPI 后端返回的 JWT 完成登录，并自动加载当前账号角色。开发环境首次登录可使用默认管理员
          `admin@example.com / Admin@123456`。
        </Typography.Paragraph>
        <Form<LoginPayload> layout="vertical" onFinish={(values) => loginMutation.mutate(values)}>
          <Form.Item label="用户名 / 邮箱" name="username" rules={[{ required: true, message: '请输入用户名或邮箱' }]}>
            <Input autoComplete="username" placeholder="请输入用户名或邮箱" />
          </Form.Item>
          <Form.Item label="密码" name="password" rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password autoComplete="current-password" placeholder="请输入密码" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block size="large" loading={loginMutation.isPending}>
            登录管理台
          </Button>
        </Form>
      </Card>
    </div>
  );
}

function ProductsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [filters, setFilters] = useState<ProductQuery>({ page: 1, page_size: 10, keyword: '' });

  const categoriesQuery = useQuery({ queryKey: ['product-categories'], queryFn: productsApi.listCategories });
  const productsQuery = useQuery({ queryKey: ['products', filters], queryFn: () => productsApi.listProducts(filters) });

  const archiveMutation = useMutation({
    mutationFn: (productId: number) => productsApi.deleteProduct(productId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['products'] }),
  });

  const statusMutation = useMutation({
    mutationFn: ({ productId, status }: { productId: number; status: string }) => productsApi.updateProduct(productId, { status }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['products'] }),
  });

  const categoryOptions = flattenProductCategories(categoriesQuery.data || []).map((item) => ({
    label: item.pathLabel,
    value: item.id,
  }));

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>商品管理</Typography.Title>
          <Typography.Paragraph type="secondary">支持分页筛选、上下架，以及进入独立编辑页维护多规格与规格组合。</Typography.Paragraph>
        </div>
        <Space>
          <Button onClick={() => navigate('/settings/categories')}>分类管理</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => navigate('/products/new')}>
            新增商品
          </Button>
        </Space>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search allowClear placeholder="搜索商品名称或页面标识" onSearch={(keyword) => setFilters((prev) => ({ ...prev, page: 1, keyword }))} />
          <Select allowClear placeholder="按分类筛选" style={{ width: 220 }} options={categoryOptions} onChange={(category_id) => setFilters((prev) => ({ ...prev, page: 1, category_id }))} />
          <Select allowClear placeholder="按状态筛选" style={{ width: 180 }} options={[{ label: '草稿', value: 'draft' }, { label: '已上架', value: 'active' }, { label: '已归档', value: 'archived' }]} onChange={(status) => setFilters((prev) => ({ ...prev, page: 1, status }))} />
        </Space>
        <Table<Product>
          rowKey="id"
          loading={productsQuery.isLoading}
          dataSource={productsQuery.data?.items || []}
          pagination={{
            current: filters.page,
            pageSize: filters.page_size,
            total: productsQuery.data?.total || 0,
            onChange: (page, pageSize) => setFilters((prev) => ({ ...prev, page, page_size: pageSize })),
          }}
          columns={[
            {
              title: '商品',
              dataIndex: 'name',
              render: (_, record) => (
                <Space>
                  {record.cover_image ? <img className="table-thumb" src={record.cover_image} alt={record.name} /> : null}
                  <div>
                    <Typography.Text strong>{record.name}</Typography.Text>
                    <div className="text-secondary">页面标识：{record.slug}</div>
                  </div>
                </Space>
              ),
            },
            { title: '价格', dataIndex: 'price', render: (value) => formatCurrency(value) },
            { title: '库存', dataIndex: 'stock' },
            {
              title: '积分兑换',
              key: 'points_exchange',
              render: (_, record) =>
                record.is_points_exchange_enabled ? (
                  <Space direction="vertical" size={0}>
                    <Typography.Text>{`${record.points_exchange_points || 0} 积分`}</Typography.Text>
                    <Typography.Text type="secondary">{`库存 ${record.points_exchange_stock} / 已兑 ${record.points_exchange_sold_count}`}</Typography.Text>
                  </Space>
                ) : (
                  <Tag>未启用</Tag>
                ),
            },
            { title: '规格数', dataIndex: 'sku_count' },
            { title: '销量', dataIndex: 'sales_count' },
            { title: '状态', dataIndex: 'status', render: (status: string) => <Tag color={status === 'active' ? 'green' : status === 'archived' ? 'red' : 'gold'}>{status === 'active' ? '已上架' : status === 'draft' ? '草稿' : status === 'archived' ? '已归档' : status}</Tag> },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space wrap>
                  <Button type="link" onClick={() => navigate(`/products/${record.id}/edit`)}>
                    编辑
                  </Button>
                  <Button type="link" onClick={() => statusMutation.mutate({ productId: record.id, status: record.status === 'active' ? 'draft' : 'active' })}>
                    {record.status === 'active' ? '下架' : '上架'}
                  </Button>
                  <Popconfirm title="确认归档该商品吗？" onConfirm={() => archiveMutation.mutate(record.id)}>
                    <Button type="link" danger>
                      删除
                    </Button>
                  </Popconfirm>
                </Space>
              ),
            },
          ]}
        />
      </Card>
    </div>
  );
}

export function OrdersPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [sortBy, setSortBy] = useState<'created_at' | 'updated_at' | 'payable_amount' | 'status' | 'order_no'>('created_at');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const [selectedOrderId, setSelectedOrderId] = useState<number | null>(null);
  const [shipModalOpen, setShipModalOpen] = useState(false);
  const [refundModalOpen, setRefundModalOpen] = useState(false);
  const [shipForm] = Form.useForm<ShipOrderPayload>();
  const [refundForm] = Form.useForm<RefundOrderPayload>();
  const [shipAddressLabels, setShipAddressLabels] = useState<Record<number, string>>({});

  const ordersQuery = useQuery({
    queryKey: ['orders', keyword, statusFilter, page, pageSize, sortBy, sortOrder],
    queryFn: () => ordersApi.listOrders({ keyword, status: statusFilter, page, page_size: pageSize, sort_by: sortBy, sort_order: sortOrder }),
    refetchInterval: 2000,
  });
  const detailQuery = useQuery({
    queryKey: ['orders', selectedOrderId],
    queryFn: () => ordersApi.getOrder(selectedOrderId as number),
    enabled: Boolean(selectedOrderId),
    refetchInterval: selectedOrderId ? 2000 : false,
  });
  const logisticsCompaniesQuery = useQuery({ queryKey: ['enabled-logistics-companies'], queryFn: logisticsApi.listEnabledCompanies });
  const shipAddressesQuery = useQuery({ queryKey: ['ship-address-options'], queryFn: logisticsApi.listShipAddressOptions });

  useEffect(() => {
    const loadLabels = async () => {
      const options = shipAddressesQuery.data || [];
      const entries = await Promise.all(options.map(async (item) => [item.id, `${item.is_default ? '[默认] ' : ''}${await formatShipAddressLabel(item)}`] as const));
      setShipAddressLabels(Object.fromEntries(entries));
    };
    void loadLabels();
  }, [shipAddressesQuery.data]);

  const shipMutation = useMutation({
    mutationFn: (payload: ShipOrderPayload) => ordersApi.shipOrder(selectedOrderId as number, payload),
    onSuccess: () => {
      setShipModalOpen(false);
      shipForm.resetFields();
      queryClient.invalidateQueries({ queryKey: ['orders'] });
      queryClient.invalidateQueries({ queryKey: ['orders', selectedOrderId] });
    },
  });

  const refundMutation = useMutation({
    mutationFn: (payload: RefundOrderPayload) => ordersApi.refundOrder(selectedOrderId as number, payload),
    onSuccess: () => {
      setRefundModalOpen(false);
      refundForm.resetFields();
      queryClient.invalidateQueries({ queryKey: ['orders'] });
      queryClient.invalidateQueries({ queryKey: ['orders', selectedOrderId] });
    },
  });

  const closeMutation = useMutation({
    mutationFn: (orderId: number) => ordersApi.closeOrder(orderId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['orders'] }),
  });

  const selectedOrder = detailQuery.data;
  const shipAddressOptions = useMemo(() => shipAddressesQuery.data || [], [shipAddressesQuery.data]);
  const logisticsCompanyOptions = useMemo(() => logisticsCompaniesQuery.data || [], [logisticsCompaniesQuery.data]);
  const defaultShipAddress = shipAddressOptions.find((item) => item.is_default) || shipAddressOptions[0];

  useEffect(() => {
    if (!shipModalOpen) {
      return;
    }
    if (!defaultShipAddress) {
      shipForm.setFieldValue('ship_address_id', undefined);
      return;
    }
    const currentAddressId = shipForm.getFieldValue('ship_address_id');
    const hasCurrentAddress = shipAddressOptions.some((item) => item.id === currentAddressId);
    if (!currentAddressId || !hasCurrentAddress) {
      shipForm.setFieldValue('ship_address_id', defaultShipAddress.id);
    }
  }, [defaultShipAddress, shipAddressOptions, shipForm, shipModalOpen]);

  useEffect(() => {
    if (!shipModalOpen) {
      return;
    }
    const currentCompanyId = shipForm.getFieldValue('logistics_company_id');
    const hasCurrentCompany = logisticsCompanyOptions.some((item) => item.id === currentCompanyId);
    if ((!currentCompanyId || !hasCurrentCompany) && logisticsCompanyOptions.length) {
      shipForm.setFieldValue('logistics_company_id', logisticsCompanyOptions[0].id);
    }
  }, [logisticsCompanyOptions, shipForm, shipModalOpen]);

  const openShipModal = (orderId: number) => {
    setSelectedOrderId(orderId);
    setShipModalOpen(true);
  };

  const formatOrderItemSpecs = (item: Order['items'][number]) =>
    item.sku_specs?.map((spec) => `${spec.spec_name}：${spec.spec_value}`).join(' / ') || '--';
  const formatDeliveryRecipient = (order: Order) => [order.delivery_contact, order.delivery_phone].filter(Boolean).join(' ');
  const formatDeliveryAddress = (order: Order) =>
    [order.delivery_province, order.delivery_city, order.delivery_district, order.delivery_detail].filter(Boolean).join('');

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>订单管理</Typography.Title>
          <Typography.Paragraph type="secondary">展示订单状态、付款状态与商品明细，并支持单个发货、退款、关闭订单等流转操作；批量发货与面单打印已迁移到独立发货管理页。</Typography.Paragraph>
        </div>
        <Space wrap>
          <Button type="primary" onClick={() => navigate('/shipping-management')}>
            前往发货管理
          </Button>
        </Space>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search placeholder="搜索订单号 / 客户名称 / 客户账号" allowClear onSearch={(value) => { setPage(1); setKeyword(value.trim()); }} />
          <Select allowClear style={{ width: 180 }} placeholder="按订单状态筛选" onChange={(value) => { setPage(1); setStatusFilter(value); }} options={[{ label: '待支付', value: 'pending' }, { label: '已支付', value: 'paid' }, { label: '已发货', value: 'shipped' }, { label: '已完成', value: 'completed' }, { label: '已关闭', value: 'closed' }, { label: '已退款', value: 'refunded' }]} />
          <Select
            style={{ width: 180 }}
            value={`${sortBy}:${sortOrder}`}
            onChange={(value) => {
              const [nextSortBy, nextSortOrder] = value.split(':') as [typeof sortBy, typeof sortOrder];
              setPage(1);
              setSortBy(nextSortBy);
              setSortOrder(nextSortOrder);
            }}
            options={[
              { label: '按创建时间倒序', value: 'created_at:desc' },
              { label: '按创建时间正序', value: 'created_at:asc' },
              { label: '按金额倒序', value: 'payable_amount:desc' },
              { label: '按金额正序', value: 'payable_amount:asc' },
              { label: '按订单号倒序', value: 'order_no:desc' },
              { label: '按订单号正序', value: 'order_no:asc' },
            ]}
          />
        </Space>
        <Table<Order>
          rowKey="id"
          loading={ordersQuery.isLoading}
          dataSource={ordersQuery.data?.items || []}
          pagination={{
            current: page,
            pageSize,
            total: ordersQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            { title: '订单号', dataIndex: 'order_no' },
            {
              title: '客户',
              key: 'customer',
              render: (_, record) => (
                <div>
                  <Typography.Text strong>{record.customer_name || `客户 #${record.customer_id}`}</Typography.Text>
                  <br />
                  <Typography.Text type="secondary">{record.customer_account || `客户 ID：${record.customer_id}`}</Typography.Text>
                </div>
              ),
            },
            {
              title: '商品信息',
              key: 'items',
              render: (_, record) => {
                if (!record.items.length) {
                  return '--';
                }
                return (
                  <div>
                    {record.items.map((item, index) => (
                      <div key={item.id}>
                        <Space align="start" size={12}>
                          <Avatar shape="square" size={48} src={item.sku_image || undefined}>
                            {item.product_name.slice(0, 1).toUpperCase()}
                          </Avatar>
                          <div>
                            <Typography.Text strong>{item.product_name}</Typography.Text>
                            <br />
                            <Typography.Text type="secondary">
                              规格编码：{item.sku_code || '--'}
                              {formatOrderItemSpecs(item) !== '--' ? ` | ${formatOrderItemSpecs(item)}` : ''}
                            </Typography.Text>
                          </div>
                        </Space>
                        {index < record.items.length - 1 ? (
                          <>
                          <br />
                            <Divider style={{ margin: '12px 0' }} />
                          </>
                        ) : null}
                      </div>
                    ))}
                  </div>
                );
              },
            },
            {
              title: '收货地址',
              key: 'delivery_address',
              width: 260,
              render: (_, record) => {
                const address = formatDeliveryAddress(record);
                if (!address) {
                  return '--';
                }
                return (
                  <div>
                    <Typography.Text>{formatDeliveryRecipient(record) || '--'}</Typography.Text>
                    <br />
                    <Typography.Text type="secondary">{address}</Typography.Text>
                  </div>
                );
              },
            },
            {
              title: '数量',
              key: 'quantity',
              render: (_, record) => {
                if (!record.items.length) {
                  return '--';
                }
                return (
                  <div>
                    {record.items.map((item, index) => (
                      <div key={item.id}>
                        <Typography.Text>{item.quantity}</Typography.Text>
                        {index < record.items.length - 1 ? <Divider style={{ margin: '12px 0' }} /> : null}
                      </div>
                    ))}
                  </div>
                );
              },
            },
            { title: '金额', dataIndex: 'payable_amount', render: (value) => formatCurrency(value) },
            { title: '订单状态', dataIndex: 'status', render: (status: string) => <Tag color={statusColorMap[status] || 'default'}>{status}</Tag> },
            { title: '支付状态', dataIndex: 'payment_status', render: (status: string) => <Tag color={statusColorMap[status] || 'default'}>{status}</Tag> },
            {
              title: '面单状态',
              dataIndex: 'is_waybill_printed',
              render: (value: boolean) => <Tag color={value ? 'green' : 'default'}>{value ? '已打印' : '未打印'}</Tag>,
            },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space wrap>
                  <Button type="link" onClick={() => setSelectedOrderId(record.id)}>
                    查看详情
                  </Button>
                  <Button type="link" disabled={record.status !== 'paid'} onClick={() => openShipModal(record.id)}>
                    发货
                  </Button>
                  <Button
                    type="link"
                    disabled={record.payment_status !== 'success'}
                    onClick={() => {
                      setSelectedOrderId(record.id);
                      setRefundModalOpen(true);
                    }}
                  >
                    退款
                  </Button>
                  <Popconfirm title="确认关闭该订单吗？" disabled={record.status !== 'pending'} onConfirm={() => closeMutation.mutate(record.id)}>
                    <Button type="link" disabled={record.status !== 'pending'}>
                      关闭
                    </Button>
                  </Popconfirm>
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Drawer width={720} title={selectedOrder ? `订单详情 - ${selectedOrder.order_no}` : '订单详情'} extra={selectedOrder?.status === 'paid' ? <Button type="primary" onClick={() => openShipModal(selectedOrder.id)}>去发货</Button> : null} open={Boolean(selectedOrderId)} onClose={() => setSelectedOrderId(null)}>
        {selectedOrder ? (
          <>
            <Descriptions bordered column={2}>
              <Descriptions.Item label="订单号">{selectedOrder.order_no}</Descriptions.Item>
              <Descriptions.Item label="客户名称">{selectedOrder.customer_name || `客户 #${selectedOrder.customer_id}`}</Descriptions.Item>
              <Descriptions.Item label="客户账号">{selectedOrder.customer_account || `客户 ID：${selectedOrder.customer_id}`}</Descriptions.Item>
              <Descriptions.Item label="客户 ID">{selectedOrder.customer_id}</Descriptions.Item>
              <Descriptions.Item label="订单状态">{selectedOrder.status}</Descriptions.Item>
              <Descriptions.Item label="支付状态">{selectedOrder.payment_status}</Descriptions.Item>
              <Descriptions.Item label="物流状态">{selectedOrder.shipping_status}</Descriptions.Item>
              <Descriptions.Item label="应付金额">{formatCurrency(selectedOrder.payable_amount)}</Descriptions.Item>
              <Descriptions.Item label="物流公司">{selectedOrder.logistics_company?.name || '--'}</Descriptions.Item>
              <Descriptions.Item label="物流单号">{selectedOrder.tracking_number || '--'}</Descriptions.Item>
              <Descriptions.Item label="面单打印">{selectedOrder.is_waybill_printed ? '已打印' : '未打印'}</Descriptions.Item>
              <Descriptions.Item label="打印时间">{selectedOrder.waybill_printed_at || '--'}</Descriptions.Item>
              <Descriptions.Item label="收货地址" span={2}>
                {formatDeliveryAddress(selectedOrder)
                  ? `${formatDeliveryRecipient(selectedOrder) || ''} ${formatDeliveryAddress(selectedOrder)}`.trim()
                  : '暂无收货地址'}
              </Descriptions.Item>
              <Descriptions.Item label="发货地址" span={2}>
                {selectedOrder.ship_address ? shipAddressLabels[selectedOrder.ship_address.id] || '暂无发货地址' : '暂无发货地址'}
              </Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>
                {selectedOrder.remark || '暂无备注'}
              </Descriptions.Item>
            </Descriptions>
            <Divider />
            <Typography.Title level={5}>商品明细</Typography.Title>
            <Table
              rowKey="id"
              pagination={false}
              dataSource={selectedOrder.items}
              columns={[
                {
                  title: '商品',
                  key: 'product',
                  render: (_, item) => (
                    <Space align="start" size={12}>
                      <Avatar shape="square" size={48} src={item.sku_image || undefined}>
                        {item.product_name.slice(0, 1).toUpperCase()}
                      </Avatar>
                      <Typography.Text strong>{item.product_name}</Typography.Text>
                    </Space>
                  ),
                },
                { title: '规格编码', dataIndex: 'sku_code', render: (value) => value || '--' },
                { title: '规格', key: 'sku_specs', render: (_, item) => formatOrderItemSpecs(item) },
                { title: '单价', dataIndex: 'unit_price', render: (value) => formatCurrency(value) },
                { title: '数量', dataIndex: 'quantity' },
                { title: '小计', dataIndex: 'subtotal', render: (value) => formatCurrency(value) },
              ]}
            />
            <Divider />
            <Typography.Title level={5}>操作日志</Typography.Title>
            <Timeline items={[{ color: 'blue', children: `订单创建成功，当前状态：${selectedOrder.status}` }, { color: selectedOrder.paid_at ? 'green' : 'gray', children: selectedOrder.paid_at ? `支付完成：${selectedOrder.paid_at}` : '尚未完成支付' }, { color: selectedOrder.shipped_at ? 'green' : 'gray', children: selectedOrder.shipped_at ? `订单已发货：${selectedOrder.shipped_at}` : '尚未发货' }, { color: selectedOrder.refunded_at ? 'red' : 'gray', children: selectedOrder.refunded_at ? `订单已退款：${selectedOrder.refunded_at}` : '暂无退款记录' }]} />
          </>
        ) : (
          <Skeleton active />
        )}
      </Drawer>

      <Modal title="订单发货" open={shipModalOpen} forceRender onCancel={() => setShipModalOpen(false)} onOk={() => !shipMutation.isPending && shipForm.submit()} okButtonProps={{ disabled: shipMutation.isPending }} confirmLoading={shipMutation.isPending}>
        <Form<ShipOrderPayload> layout="vertical" form={shipForm} onFinish={(values) => !shipMutation.isPending && shipMutation.mutate(values)}>
          <Form.Item label="物流公司" name="logistics_company_id" rules={[{ required: true, message: '请选择物流公司' }]}>
            <Select placeholder="请选择物流公司" loading={logisticsCompaniesQuery.isLoading} options={logisticsCompanyOptions.map((item: LogisticsCompanyOption) => ({ label: `${item.name} (${item.code})`, value: item.id }))} />
          </Form.Item>
          <Form.Item label="发货地址" name="ship_address_id" rules={[{ required: true, message: '请选择发货地址' }]}>
            <Select placeholder="请选择发货地址" loading={shipAddressesQuery.isLoading} options={shipAddressOptions.map((item: ShipAddressOption) => ({ label: shipAddressLabels[item.id] || item.contact, value: item.id }))} />
          </Form.Item>
          <Form.Item label="物流单号" name="tracking_number" rules={[{ required: true, message: '请输入物流单号' }]}>
            <Input placeholder="请输入物流单号" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title="订单退款" open={refundModalOpen} forceRender onCancel={() => setRefundModalOpen(false)} onOk={() => refundForm.submit()} confirmLoading={refundMutation.isPending}>
        <Form<RefundOrderPayload> layout="vertical" form={refundForm} onFinish={(values) => refundMutation.mutate(values)}>
          <Form.Item label="退款金额" name="amount">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="退款原因" name="reason">
            <Input.TextArea rows={4} placeholder="请输入退款原因" />
          </Form.Item>
        </Form>
      </Modal>

    </div>
  );
}

function CustomersPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [tagFilter, setTagFilter] = useState<string | undefined>();
  const [editingCustomer, setEditingCustomer] = useState<Customer | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedCustomerId, setSelectedCustomerId] = useState<number | null>(null);
  const [adjustModalOpen, setAdjustModalOpen] = useState(false);
  const [recordPage, setRecordPage] = useState(1);
  const [recordPageSize, setRecordPageSize] = useState(10);
  const [recordType, setRecordType] = useState<PointsRecordType | undefined>();
  const [form] = Form.useForm<CustomerPayload>();
  const [adjustForm] = Form.useForm<PointsAdjustPayload>();
  const memberLevelsQuery = useQuery({ queryKey: ['member-levels-options'], queryFn: memberLevelsApi.listMemberLevels });

  const customersQuery = useQuery({ queryKey: ['customers', keyword, tagFilter, page, pageSize], queryFn: () => customersApi.listCustomers({ keyword, tag: tagFilter, page, page_size: pageSize }) });
  const tagsQuery = useQuery({ queryKey: ['tag-libraries-customer'], queryFn: () => tagsApi.listTags({ page: 1, page_size: 100, sort_by: 'name', sort_order: 'asc' }) });
  const customerDetailQuery = useQuery({ queryKey: ['customer-detail', selectedCustomerId], queryFn: () => customersApi.getCustomer(selectedCustomerId as number), enabled: Boolean(selectedCustomerId) });
  const pointsRecordsQuery = useQuery({
    queryKey: ['customer-points-records', selectedCustomerId, recordPage, recordPageSize, recordType],
    queryFn: () =>
      customersApi.listPointsRecords(selectedCustomerId as number, {
        page: recordPage,
        page_size: recordPageSize,
        type: recordType,
      }),
    enabled: Boolean(selectedCustomerId),
  });
  const customerCartQuery = useQuery({
    queryKey: ['customer-cart', selectedCustomerId],
    queryFn: () => customersApi.getCustomerCart(selectedCustomerId as number),
    enabled: Boolean(selectedCustomerId),
  });
  const customerFavoritesQuery = useQuery({
    queryKey: ['customer-favorites', selectedCustomerId],
    queryFn: () => customersApi.getCustomerFavorites(selectedCustomerId as number),
    enabled: Boolean(selectedCustomerId),
  });

  const saveMutation = useMutation({
    mutationFn: async (payload: CustomerPayload) => (editingCustomer ? customersApi.updateCustomer(editingCustomer.id, payload) : customersApi.createCustomer(payload)),
    onSuccess: () => {
      setModalOpen(false);
      setEditingCustomer(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['customers'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (customerId: number) => customersApi.deleteCustomer(customerId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['customers'] }),
  });

  const adjustPointsMutation = useMutation({
    mutationFn: (payload: PointsAdjustPayload) => customersApi.adjustPoints(selectedCustomerId as number, payload),
    onSuccess: () => {
      setAdjustModalOpen(false);
      adjustForm.resetFields();
      queryClient.invalidateQueries({ queryKey: ['customers'] });
      queryClient.invalidateQueries({ queryKey: ['customer-detail', selectedCustomerId] });
      queryClient.invalidateQueries({ queryKey: ['customer-points-records', selectedCustomerId] });
    },
  });

  const tagOptions = (tagsQuery.data?.items || []).map((tag) => ({ label: tag.name, value: tag.name, color: tag.color }));
  const tagColorMap = Object.fromEntries((tagsQuery.data?.items || []).map((tag) => [tag.name, tag.color]));
  const memberLevelOptions = (memberLevelsQuery.data || []).map((item) => ({ label: item.name, value: item.id }));
  const selectedCustomer = customerDetailQuery.data;

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>客户管理</Typography.Title>
          <Typography.Paragraph type="secondary">支持会员列表、标签筛选、积分查看与手动调整；客户详情内嵌积分流水分页查询。</Typography.Paragraph>
        </div>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            setEditingCustomer(null);
            form.setFieldsValue({ name: '', email: '', phone: '', tags: [], member_level_id: undefined, avatar_url: '' });
            setModalOpen(true);
          }}
        >
          新增客户
        </Button>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search placeholder="搜索姓名 / 手机 / 邮箱" allowClear onSearch={setKeyword} />
          <Select allowClear placeholder="按标签筛选" style={{ width: 220 }} options={tagOptions} onChange={setTagFilter} />
        </Space>
        <Table<Customer>
          rowKey="id"
          loading={customersQuery.isLoading}
          dataSource={customersQuery.data?.items || []}
          pagination={{
            current: page,
            pageSize,
            total: customersQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            {
              title: '客户名',
              dataIndex: 'name',
              render: (_, record) => (
                <Space>
                  <Avatar src={record.avatar_url || undefined}>{record.name.slice(0, 1).toUpperCase()}</Avatar>
                  <span>{record.name}</span>
                </Space>
              ),
            },
            { title: '邮箱', dataIndex: 'email', render: (value) => value || '--' },
            { title: '手机号', dataIndex: 'phone', render: (value) => value || '--' },
            { title: '会员等级', dataIndex: ['member_level', 'name'], render: (value?: string) => value || '--' },
            { title: '标签', dataIndex: 'tags', render: (tags?: string[]) => (tags?.length ? tags.map((tag) => <Tag key={tag} color={tagColorMap[tag]}>{tag}</Tag>) : '--') },
            { title: '积分', dataIndex: 'points' },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space>
                  <Button
                    type="link"
                    onClick={() => {
                      setSelectedCustomerId(record.id);
                      setRecordPage(1);
                      setRecordPageSize(10);
                      setRecordType(undefined);
                    }}
                  >
                    详情
                  </Button>
                  <Button
                    type="link"
                    onClick={() => {
                      setEditingCustomer(record);
                      form.setFieldsValue({ name: record.name, email: record.email || '', phone: record.phone || '', tags: record.tags || [], member_level_id: record.member_level_id || undefined, avatar_url: record.avatar_url || '' });
                      setModalOpen(true);
                    }}
                  >
                    编辑
                  </Button>
                  <Popconfirm title="确认删除该客户吗？" onConfirm={() => deleteMutation.mutate(record.id)}>
                    <Button type="link" danger>
                      删除
                    </Button>
                  </Popconfirm>
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Modal destroyOnHidden forceRender title={editingCustomer ? '编辑客户' : '新增客户'} open={modalOpen} onCancel={() => setModalOpen(false)} onOk={() => form.submit()} confirmLoading={saveMutation.isPending}>
        <Form<CustomerPayload> form={form} layout="vertical" onFinish={(values) => saveMutation.mutate(values)}>
          <Form.Item label="客户名称" name="name" rules={[{ required: true, message: '请输入客户名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="邮箱" name="email">
            <Input />
          </Form.Item>
          <Form.Item label="手机号" name="phone">
            <Input />
          </Form.Item>
          <Form.Item label="头像 URL" name="avatar_url">
            <Input placeholder="/uploads/avatars/xxx.png" />
          </Form.Item>
          <Form.Item label="会员等级" name="member_level_id">
            <Select allowClear options={memberLevelOptions} placeholder="请选择会员等级" />
          </Form.Item>
          <Form.Item label="标签" name="tags">
            <Select mode="multiple" showSearch optionFilterProp="label" options={tagOptions} placeholder="请选择标签库标签" />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer width={760} title={selectedCustomer ? `客户详情 - ${selectedCustomer.name}` : '客户详情'} open={Boolean(selectedCustomerId)} onClose={() => setSelectedCustomerId(null)}>
        {selectedCustomer ? (
          <Tabs
            items={[
              {
                key: 'profile',
                label: '基础信息',
                children: (
                  <Descriptions bordered column={2}>
                    <Descriptions.Item label="客户名称">{selectedCustomer.name}</Descriptions.Item>
                    <Descriptions.Item label="当前积分">
                      <Space>
                        <Typography.Text strong>{selectedCustomer.points}</Typography.Text>
                        <Button
                          size="small"
                          type="primary"
                          onClick={() => {
                            adjustForm.setFieldsValue({ points_change: undefined, description: '' });
                            setAdjustModalOpen(true);
                          }}
                        >
                          调整积分
                        </Button>
                      </Space>
                    </Descriptions.Item>
                    <Descriptions.Item label="邮箱">{selectedCustomer.email || '--'}</Descriptions.Item>
                    <Descriptions.Item label="手机号">{selectedCustomer.phone || '--'}</Descriptions.Item>
                    <Descriptions.Item label="会员等级">{selectedCustomer.member_level?.name || '--'}</Descriptions.Item>
                    <Descriptions.Item label="头像">
                      {selectedCustomer.avatar_url ? <Avatar src={selectedCustomer.avatar_url} shape="square" size={48} /> : '--'}
                    </Descriptions.Item>
                    <Descriptions.Item label="标签" span={2}>
                      {selectedCustomer.tags?.length ? selectedCustomer.tags.map((tag) => <Tag key={tag} color={tagColorMap[tag]}>{tag}</Tag>) : '--'}
                    </Descriptions.Item>
                  </Descriptions>
                ),
              },
              {
                key: 'points',
                label: '积分流水',
                children: (
                  <>
                    <div className="page-title-row">
                      <Typography.Title level={5} style={{ margin: 0 }}>
                        积分变动记录
                      </Typography.Title>
                      <Select<PointsRecordType> allowClear style={{ width: 180 }} placeholder="类型筛选" value={recordType} onChange={(value) => { setRecordType(value); setRecordPage(1); }} options={[{ label: '赚取', value: 'earn' }, { label: '消耗', value: 'spend' }, { label: '调整', value: 'adjust' }]} />
                    </div>
                    <Table<PointsRecord>
                      rowKey="id"
                      loading={pointsRecordsQuery.isLoading}
                      dataSource={pointsRecordsQuery.data?.items || []}
                      pagination={{
                        current: recordPage,
                        pageSize: recordPageSize,
                        total: pointsRecordsQuery.data?.total || 0,
                        onChange: (nextPage, nextPageSize) => {
                          setRecordPage(nextPage);
                          setRecordPageSize(nextPageSize);
                        },
                      }}
                      columns={[
                        { title: '时间', dataIndex: 'created_at', render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm:ss') },
                        { title: '类型', dataIndex: 'type', render: (value: PointsRecordType) => <Tag color={pointsTypeColorMap[value]}>{pointsTypeLabelMap[value]}</Tag> },
                        { title: '变动数量', dataIndex: 'points_change', render: (value: number) => <Typography.Text type={value >= 0 ? 'success' : 'danger'}>{value > 0 ? `+${value}` : value}</Typography.Text> },
                        { title: '余额', dataIndex: 'balance_after' },
                        { title: '备注', dataIndex: 'description', render: (value?: string | null) => value || '--' },
                      ]}
                    />
                  </>
                ),
              },
              {
                key: 'cart',
                label: '购物车',
                children: (
                  <Table<CartItem>
                    rowKey="id"
                    loading={customerCartQuery.isLoading}
                    pagination={false}
                    locale={{ emptyText: '当前购物车为空' }}
                    dataSource={customerCartQuery.data || []}
                    columns={[
                      {
                        title: '商品',
                        dataIndex: 'product_name',
                        render: (_, record) => (
                          <Space>
                            {record.sku_image || record.cover_image ? <img className="table-thumb" src={record.sku_image || record.cover_image || ''} alt={record.product_name} /> : null}
                            <div>
                              <Typography.Text strong>{record.product_name}</Typography.Text>
                              <div className="text-secondary">{record.specs.length ? record.specs.map((item) => `${item.spec_name}: ${item.spec_value}`).join(' / ') : '默认规格'}</div>
                            </div>
                          </Space>
                        ),
                      },
                      { title: '规格编码', dataIndex: 'sku_code' },
                      { title: '单价', dataIndex: 'price', render: (value) => formatCurrency(value) },
                      { title: '数量', dataIndex: 'quantity' },
                      { title: '可售库存', dataIndex: 'stock' },
                    ]}
                  />
                ),
              },
              {
                key: 'favorites',
                label: '收藏夹',
                children: (
                  <Table<FavoriteItem>
                    rowKey="id"
                    loading={customerFavoritesQuery.isLoading}
                    pagination={false}
                    locale={{ emptyText: '当前收藏夹为空' }}
                    dataSource={customerFavoritesQuery.data || []}
                    columns={[
                      {
                        title: '商品',
                        dataIndex: 'product_name',
                        render: (_, record) => (
                          <Space>
                            {record.sku_image || record.cover_image ? <img className="table-thumb" src={record.sku_image || record.cover_image || ''} alt={record.product_name} /> : null}
                            <div>
                              <Typography.Text strong>{record.product_name}</Typography.Text>
                              <div className="text-secondary">{record.specs.length ? record.specs.map((item) => `${item.spec_name}: ${item.spec_value}`).join(' / ') : '默认规格'}</div>
                            </div>
                          </Space>
                        ),
                      },
                      { title: '规格编码', dataIndex: 'sku_code' },
                      { title: '价格', dataIndex: 'price', render: (value) => formatCurrency(value) },
                      { title: '可售库存', dataIndex: 'stock' },
                      { title: '收藏时间', dataIndex: 'updated_at', render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm:ss') },
                    ]}
                  />
                ),
              },
            ]}
          />
        ) : (
          <Skeleton active />
        )}
      </Drawer>

      <Modal destroyOnHidden forceRender title="调整积分" open={adjustModalOpen} onCancel={() => setAdjustModalOpen(false)} onOk={() => adjustForm.submit()} confirmLoading={adjustPointsMutation.isPending}>
        <Form<PointsAdjustPayload> form={adjustForm} layout="vertical" onFinish={(values) => adjustPointsMutation.mutate(values)}>
          <Form.Item
            label="变动数值"
            name="points_change"
            rules={[
              { required: true, message: '请输入积分变动值' },
              {
                validator: async (_, value) => {
                  if (typeof value !== 'number' || Number.isNaN(value)) {
                    throw new Error('请输入有效的积分变动值');
                  }
                  if (value === 0) {
                    throw new Error('积分变动值不能为 0');
                  }
                },
              },
            ]}
          >
            <InputNumber precision={0} style={{ width: '100%' }} placeholder="正数为增加，负数为扣减" />
          </Form.Item>
          <Form.Item label="备注" name="description" rules={[{ required: true, message: '请输入调整备注' }]}>
            <Input.TextArea rows={4} placeholder="例如：管理员补偿积分" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}

function NotFoundPage() {
  return (
    <div className="page-shell center-shell">
      <Result status="404" title="404" subTitle="页面不存在" />
    </div>
  );
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/preview" element={<LazyPage><PreviewRoutePage /></LazyPage>} />
      <Route path="/preview/:pageId" element={<LazyPage><PreviewRoutePage /></LazyPage>} />
      <Route path="/pages/:slug" element={<LazyPage><PublishedPageRoutePage /></LazyPage>} />

      <Route element={<GuestOnlyRoute />}>
        <Route path="/login" element={<LoginPage />} />
      </Route>

      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<LazyPage><DashboardPage /></LazyPage>} />
          <Route path="/products" element={<ProductsPage />} />
          <Route path="/products/new" element={<LazyPage><ProductEditorPage /></LazyPage>} />
          <Route path="/products/:productId/edit" element={<LazyPage><ProductEditorPage /></LazyPage>} />
          <Route path="/orders" element={<OrdersPage />} />
          <Route path="/shipping-management" element={<LazyPage><ShippingManagementPage /></LazyPage>} />
          <Route path="/customers" element={<CustomersPage />} />
          <Route path="/marketing" element={<LazyPage><MarketingPage /></LazyPage>} />
          <Route path="/marketing/announcements" element={<LazyPage><AnnouncementsPage /></LazyPage>} />
          <Route path="/marketing/coupon-templates" element={<LazyPage><CouponTemplatesPage /></LazyPage>} />
          <Route path="/marketing/seckill" element={<LazyPage><SeckillPage /></LazyPage>} />
          <Route path="/marketing/reviews" element={<LazyPage><ReviewAuditPage /></LazyPage>} />
          <Route path="/editor" element={<LazyPage><PageEditorPage /></LazyPage>} />
          <Route path="/editor/:pageId" element={<LazyPage><PageEditorPage /></LazyPage>} />
          <Route path="/templates" element={<LazyPage><TemplateManagerPage /></LazyPage>} />
          <Route element={<AdminOnlyRoute />}>
            <Route path="/publish" element={<LazyPage><PublishExportPage /></LazyPage>} />
            <Route path="/customer-service" element={<LazyPage><CustomerServicePage /></LazyPage>} />
              <Route path="/service/after-sales" element={<LazyPage><AfterSalesPage /></LazyPage>} />
            <Route path="/service/after-sale-types" element={<LazyPage><AfterSaleTypeSettingsPage /></LazyPage>} />
            <Route path="/service/quality-center" element={<LazyPage><AfterSaleQualityCenterPage /></LazyPage>} />
            <Route path="/service/transaction-traces" element={<LazyPage><AfterSaleTransactionTracePage /></LazyPage>} />
            <Route path="/customer-service/feedbacks" element={<LazyPage><FeedbackHandlePage /></LazyPage>} />
            <Route path="/marketing/review-likes" element={<LazyPage><ReviewLikeListPage /></LazyPage>} />
            <Route path="/cart/orders" element={<LazyPage><CartOrdersPage /></LazyPage>} />
            <Route element={<SuperAdminOnlyRoute />}>
              <Route path="/settings/user-management" element={<LazyPage><UserManagementPage /></LazyPage>} />
            </Route>
            <Route path="/settings/categories" element={<LazyPage><ProductCategorySettingsPage /></LazyPage>} />
            <Route path="/settings/payment" element={<LazyPage><PaymentConfigsPage /></LazyPage>} />
            <Route path="/settings/tags" element={<LazyPage><TagSettingsPage /></LazyPage>} />
            <Route path="/settings/page-preview" element={<LazyPage><PagePreviewSettingsPage /></LazyPage>} />
              <Route path="/settings/member-levels" element={<LazyPage><MemberLevelsPage /></LazyPage>} />
            <Route path="/settings/logistics-api" element={<LazyPage><LogisticsApiSettingsPage /></LazyPage>} />
            <Route path="/settings/logistics/companies" element={<LazyPage><LogisticsCompaniesPage /></LazyPage>} />
            <Route path="/settings/logistics/addresses" element={<LazyPage><ShipAddressesPage /></LazyPage>} />
            <Route path="/settings/logistics/freight-templates" element={<LazyPage><FreightTemplatesPage /></LazyPage>} />
            <Route path="/settings/order-fulfillment" element={<LazyPage><OrderFulfillmentSettingsPage /></LazyPage>} />
            <Route path="/settings/points-rules" element={<LazyPage><PointsRulesPage /></LazyPage>} />
            <Route path="/settings/points-exchange" element={<LazyPage><PointsExchangeSettingsPage /></LazyPage>} />
            <Route path="/settings/legal-documents" element={<LazyPage><LegalDocumentsPage /></LazyPage>} />
            <Route path="/points-exchange/dashboard" element={<LazyPage><PointsExchangeDashboardPage /></LazyPage>} />
            <Route path="/points-exchange/orders" element={<LazyPage><PointsExchangeOrdersPage /></LazyPage>} />
          </Route>
        </Route>
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

function App() {
  return (
    <ConfigProvider locale={zhCN} theme={{ token: { colorPrimary: '#1677ff', borderRadius: 10 } }}>
      <AntdApp>
        <FeedbackRegistrar />
        <QueryClientProvider client={queryClient}>
          <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <AppRoutes />
          </BrowserRouter>
        </QueryClientProvider>
      </AntdApp>
    </ConfigProvider>
  );
}

export default App;
