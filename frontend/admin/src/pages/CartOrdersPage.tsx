import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import dayjs, { type Dayjs } from 'dayjs';
import {
  App as AntdApp,
  Avatar,
  Button,
  Card,
  DatePicker,
  Divider,
  Empty,
  Input,
  InputNumber,
  Space,
  Table,
  Tag,
  Tooltip,
  Typography,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';

import { cartOrdersApi, formatCurrency, type CartOrder } from '../api';

const { RangePicker } = DatePicker;

export default function CartOrdersPage() {
  const queryClient = useQueryClient();
  const { message, modal } = AntdApp.useApp();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [customerId, setCustomerId] = useState<number | undefined>();
  const [timeRange, setTimeRange] = useState<[Dayjs | null, Dayjs | null] | null>(null);
  const [selectedCustomerIds, setSelectedCustomerIds] = useState<number[]>([]);

  const queryParams = useMemo(
    () => ({
      page,
      page_size: pageSize,
      keyword: keyword || undefined,
      customer_id: customerId,
      start_time: timeRange?.[0]?.startOf('day').toISOString(),
      end_time: timeRange?.[1]?.endOf('day').toISOString(),
    }),
    [customerId, keyword, page, pageSize, timeRange],
  );

  const cartOrdersQuery = useQuery({
    queryKey: ['cart-orders', queryParams],
    queryFn: () => cartOrdersApi.listCartOrders(queryParams),
  });

  const deleteMutation = useMutation({
    mutationFn: (customerIds: number[]) => cartOrdersApi.batchDeleteCartOrders(customerIds),
    onSuccess: (data) => {
      message.success(data.detail);
      setSelectedCustomerIds([]);
      queryClient.invalidateQueries({ queryKey: ['cart-orders'] });
    },
  });

  const checkoutMutation = useMutation({
    mutationFn: (customerIds: number[]) => cartOrdersApi.batchCheckoutCartOrders(customerIds.map((id) => ({ customer_id: id }))),
    onSuccess: (data) => {
      message.success(data.detail);
      setSelectedCustomerIds([]);
      queryClient.invalidateQueries({ queryKey: ['cart-orders'] });
      queryClient.invalidateQueries({ queryKey: ['orders'] });
    },
  });

  const moveToFavoritesMutation = useMutation({
    mutationFn: (customerIds: number[]) => cartOrdersApi.batchMoveToFavorites(customerIds),
    onSuccess: (data) => {
      message.success(data.detail);
      setSelectedCustomerIds([]);
      queryClient.invalidateQueries({ queryKey: ['cart-orders'] });
      queryClient.invalidateQueries({ queryKey: ['customers'] });
    },
  });

  const columns = useMemo<ColumnsType<CartOrder>>(
    () => [
      {
        title: '客户',
        dataIndex: 'user',
        width: 220,
        render: (user: CartOrder['user']) => (
          <div>
            <Typography.Text strong>{user.customer_name}</Typography.Text>
            <br />
            <Typography.Text type="secondary">客户 ID：{user.customer_id}</Typography.Text>
          </div>
        ),
      },
      {
        title: '联系方式',
        dataIndex: 'user',
        width: 220,
        render: (user: CartOrder['user']) => (
          <div>
            <Typography.Text>{user.phone || '--'}</Typography.Text>
            <br />
            <Typography.Text type="secondary">{user.email || '--'}</Typography.Text>
          </div>
        ),
      },
      {
        title: '商品明细',
        dataIndex: 'items',
        render: (items: CartOrder['items']) =>
          items.length ? (
            <div>
              {items.map((item, index) => (
                <div key={item.id}>
                  <Space align="start" size={12}>
                    <Avatar shape="square" size={48} src={item.sku_image || item.cover_image || undefined}>
                      {item.product_name.slice(0, 1).toUpperCase()}
                    </Avatar>
                    <div>
                      <Typography.Text strong>{item.product_name}</Typography.Text>
                      <br />
                      <Typography.Text type="secondary">
                        SKU：{item.sku_code} | 数量：{item.quantity}
                      </Typography.Text>
                      <br />
                      <Typography.Text type="secondary">
                        单价：{formatCurrency(item.unit_price)} | 小计：{formatCurrency(item.subtotal)}
                      </Typography.Text>
                    </div>
                  </Space>
                  {index < items.length - 1 ? <Divider style={{ margin: '12px 0' }} /> : null}
                </div>
              ))}
            </div>
          ) : (
            '--'
          ),
      },
      {
        title: '总数量',
        dataIndex: 'total_quantity',
        width: 100,
      },
      {
        title: '总金额',
        dataIndex: 'total_amount',
        width: 120,
        render: (value: CartOrder['total_amount']) => formatCurrency(value),
      },
      {
        title: '创建时间',
        dataIndex: 'created_at',
        width: 180,
        render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm:ss'),
      },
      {
        title: '最后更新',
        dataIndex: 'updated_at',
        width: 180,
        defaultSortOrder: 'descend',
        render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm:ss'),
      },
      {
        title: '状态',
        dataIndex: 'status',
        width: 100,
        render: () => <Tag color="gold">已加购物车</Tag>,
      },
    ],
    [],
  );

  const selectedCount = selectedCustomerIds.length;

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>购物车订单</Typography.Title>
          <Typography.Paragraph type="secondary">
            展示已加购物车但尚未生成待支付订单的数据，支持批量删除、批量移入收藏夹和一键结算。
          </Typography.Paragraph>
        </div>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search
            allowClear
            placeholder="搜索客户名称 / 商品名称 / SKU"
            onSearch={(value) => {
              setPage(1);
              setKeyword(value);
            }}
            style={{ width: 260 }}
          />
          <InputNumber
            min={1}
            placeholder="客户 ID"
            style={{ width: 140 }}
            value={customerId}
            onChange={(value) => {
              setPage(1);
              setCustomerId(typeof value === 'number' ? value : undefined);
            }}
          />
          <RangePicker
            showTime
            onChange={(value) => {
              setPage(1);
              setTimeRange(value);
            }}
          />
        </Space>
        <Space wrap style={{ marginBottom: 16 }}>
          <Button
            danger
            disabled={!selectedCount || deleteMutation.isPending}
            onClick={() =>
              modal.confirm({
                title: '确认批量删除这些购物车吗？',
                content: `将删除选中的 ${selectedCount} 个购物车订单记录。`,
                okButtonProps: { danger: true, loading: deleteMutation.isPending },
                onOk: async () => deleteMutation.mutateAsync(selectedCustomerIds),
              })
            }
          >
            批量删除
          </Button>
          <Tooltip title="将选中客户的购物车项转移到收藏夹，并从购物车中移除">
            <Button
              disabled={!selectedCount || moveToFavoritesMutation.isPending}
              loading={moveToFavoritesMutation.isPending}
              onClick={() =>
                modal.confirm({
                  title: '确认批量移入收藏夹吗？',
                  content: `将把选中的 ${selectedCount} 个客户购物车项移入收藏夹，并从购物车中删除。`,
                  onOk: async () => moveToFavoritesMutation.mutateAsync(selectedCustomerIds),
                })
              }
            >
              批量移入收藏夹
            </Button>
          </Tooltip>
          <Button
            type="primary"
            disabled={!selectedCount || checkoutMutation.isPending}
            loading={checkoutMutation.isPending}
            onClick={() =>
              modal.confirm({
                title: '确认一键结算选中的购物车吗？',
                content: `将为选中的 ${selectedCount} 个客户生成待支付订单，并消耗其当前购物车项。`,
                onOk: async () => checkoutMutation.mutateAsync(selectedCustomerIds),
              })
            }
          >
            一键结算
          </Button>
        </Space>
        <Table<CartOrder>
          rowKey="customer_id"
          loading={cartOrdersQuery.isLoading}
          dataSource={cartOrdersQuery.data?.items || []}
          columns={columns}
          rowSelection={{
            selectedRowKeys: selectedCustomerIds,
            onChange: (keys) => setSelectedCustomerIds(keys.map((item) => Number(item))),
          }}
          locale={{
            emptyText: <Empty description="购物车为空，快去挑选商品" />,
          }}
          pagination={{
            current: page,
            pageSize,
            total: cartOrdersQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          scroll={{ x: 1400 }}
        />
      </Card>
    </div>
  );
}
