import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import dayjs from 'dayjs';
import { Button, Card, Descriptions, Drawer, Form, Input, Modal, Select, Skeleton, Space, Table, Tag, Typography } from 'antd';
import { logisticsApi, ordersApi, type LogisticsCompanyOption, type Order, type ShipAddressOption } from '../api';
import { appMessage } from '../feedback';
import { formatShipAddressLabel } from '../logistics';

const statusLabelMap: Record<string, string> = {
  pending: '待处理',
  paid: '处理中',
  shipped: '已发货',
  completed: '已完成',
  closed: '已取消',
};

export default function PointsExchangeOrdersPage() {
  const queryClient = useQueryClient();
  const [keyword, setKeyword] = useState('');
  const [status, setStatus] = useState<string | undefined>();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [selectedOrderId, setSelectedOrderId] = useState<number | null>(null);
  const [editOpen, setEditOpen] = useState(false);
  const [shipOpen, setShipOpen] = useState(false);
  const [form] = Form.useForm<Partial<Order>>();
  const [shipForm] = Form.useForm<{ logistics_company_id: number; ship_address_id: number; tracking_number: string }>();

  const logisticsCompaniesQuery = useQuery({
    queryKey: ['exchange-logistics-companies'],
    queryFn: logisticsApi.listEnabledCompanies,
  });
  const shipAddressesQuery = useQuery({
    queryKey: ['exchange-ship-address-options'],
    queryFn: logisticsApi.listShipAddressOptions,
  });

  const ordersQuery = useQuery({
    queryKey: ['points-exchange-orders', keyword, status, page, pageSize],
    queryFn: () =>
      ordersApi.listOrders({
        business_type: 'points_exchange',
        keyword,
        status,
        page,
        page_size: pageSize,
        sort_by: 'created_at',
        sort_order: 'desc',
      }),
  });
  const detailQuery = useQuery({
    queryKey: ['points-exchange-order-detail', selectedOrderId],
    queryFn: () => ordersApi.getOrder(selectedOrderId as number),
    enabled: Boolean(selectedOrderId),
  });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['points-exchange-orders'] });
    queryClient.invalidateQueries({ queryKey: ['points-exchange-order-detail', selectedOrderId] });
  };

  const detailMutation = useMutation({
    mutationFn: (payload: Partial<Order>) => ordersApi.updateExchangeOrderDetail(selectedOrderId as number, payload),
    onSuccess: () => {
      setEditOpen(false);
      appMessage.success('兑换订单信息已更新');
      refresh();
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '更新失败'),
  });
  const statusMutation = useMutation({
    mutationFn: (nextStatus: 'pending' | 'paid' | 'shipped' | 'completed' | 'closed') =>
      ordersApi.updateExchangeOrderStatus(selectedOrderId as number, nextStatus),
    onSuccess: () => {
      appMessage.success('订单状态已更新');
      refresh();
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '状态更新失败'),
  });
  const shipMutation = useMutation({
    mutationFn: (payload: { logistics_company_id: number; ship_address_id: number; tracking_number: string }) =>
      ordersApi.shipOrder(selectedOrderId as number, payload),
    onSuccess: () => {
      setShipOpen(false);
      appMessage.success('兑换订单已发货');
      refresh();
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '发货失败'),
  });

  const selectedOrder = detailQuery.data;
  const logisticsCompanyOptions = logisticsCompaniesQuery.data || [];
  const shipAddressOptions = shipAddressesQuery.data || [];
  const openEdit = () => {
    if (!selectedOrder) return;
    form.setFieldsValue({
      remark: selectedOrder.remark || '',
      delivery_contact: selectedOrder.delivery_contact || '',
      delivery_phone: selectedOrder.delivery_phone || '',
      delivery_province: selectedOrder.delivery_province || '',
      delivery_city: selectedOrder.delivery_city || '',
      delivery_district: selectedOrder.delivery_district || '',
      delivery_detail: selectedOrder.delivery_detail || '',
    });
    setEditOpen(true);
  };
  const openShip = () => {
    if (!selectedOrder) return;
    const defaultCompany = logisticsCompanyOptions[0];
    const defaultAddress = shipAddressOptions.find((item) => item.is_default) || shipAddressOptions[0];
    shipForm.setFieldsValue({
      logistics_company_id: selectedOrder.logistics_company_id || defaultCompany?.id,
      ship_address_id: selectedOrder.ship_address_id || defaultAddress?.id,
      tracking_number: selectedOrder.tracking_number || '',
    });
    setShipOpen(true);
  };

  const companySelectOptions = logisticsCompanyOptions.map((item: LogisticsCompanyOption) => ({
    label: item.name,
    value: item.id,
  }));
  const shipAddressSelectOptions = shipAddressOptions.map((item: ShipAddressOption) => ({
    label: `${item.is_default ? '[默认] ' : ''}${formatShipAddressLabel(item)}`,
    value: item.id,
  }));

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>兑换订单管理</Typography.Title>
          <Typography.Paragraph type="secondary">
            聚合积分兑换订单的筛选、详情、收货信息编辑和状态流转操作。
          </Typography.Paragraph>
        </div>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search placeholder="搜索订单号 / 用户" allowClear onSearch={(value) => { setPage(1); setKeyword(value.trim()); }} />
          <Select
            allowClear
            style={{ width: 180 }}
            placeholder="按兑换状态筛选"
            onChange={(value) => {
              setPage(1);
              setStatus(value);
            }}
            options={[
              { label: '待处理', value: 'pending' },
              { label: '处理中', value: 'paid' },
              { label: '已发货', value: 'shipped' },
              { label: '已完成', value: 'completed' },
              { label: '已取消', value: 'closed' },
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
              title: '用户',
              render: (_, record) => (
                <div>
                  <Typography.Text strong>{record.customer_name || `客户 #${record.customer_id}`}</Typography.Text>
                  <div className="text-secondary">{record.customer_account || '--'}</div>
                </div>
              ),
            },
            { title: '积分', dataIndex: 'points_amount', render: (value: number | undefined) => value || 0 },
            { title: '现金补差', dataIndex: 'cash_amount', render: (value) => `¥${Number(value || 0).toFixed(2)}` },
            {
              title: '状态',
              dataIndex: 'status',
              render: (value: string) => <Tag color={value === 'completed' ? 'green' : value === 'closed' ? 'default' : 'blue'}>{statusLabelMap[value] || value}</Tag>,
            },
            {
              title: '创建时间',
              dataIndex: 'created_at',
              render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm:ss'),
            },
            {
              title: '操作',
              render: (_, record) => (
                <Button type="link" onClick={() => setSelectedOrderId(record.id)}>
                  查看详情
                </Button>
              ),
            },
          ]}
        />
      </Card>

      <Drawer
        width={760}
        title={selectedOrder ? `兑换订单详情 - ${selectedOrder.order_no}` : '兑换订单详情'}
        extra={
          selectedOrder ? (
            <Space wrap>
              <Button onClick={openEdit}>编辑收货与备注</Button>
              {selectedOrder.status === 'pending' ? <Button type="primary" onClick={() => statusMutation.mutate('paid')}>标记处理中</Button> : null}
              {selectedOrder.status === 'paid' ? <Button type="primary" onClick={openShip}>直接发货</Button> : null}
              {selectedOrder.status === 'shipped' ? <Button type="primary" onClick={() => statusMutation.mutate('completed')}>标记完成</Button> : null}
              {(selectedOrder.status === 'pending' || selectedOrder.status === 'paid') ? <Button danger onClick={() => statusMutation.mutate('closed')}>取消订单</Button> : null}
            </Space>
          ) : null
        }
        open={Boolean(selectedOrderId)}
        onClose={() => setSelectedOrderId(null)}
      >
        {selectedOrder ? (
          <>
            <Descriptions bordered column={2}>
              <Descriptions.Item label="订单号">{selectedOrder.order_no}</Descriptions.Item>
              <Descriptions.Item label="兑换状态">{statusLabelMap[selectedOrder.status] || selectedOrder.status}</Descriptions.Item>
              <Descriptions.Item label="兑换积分">{selectedOrder.points_amount || 0}</Descriptions.Item>
              <Descriptions.Item label="现金补差">¥{Number(selectedOrder.cash_amount || 0).toFixed(2)}</Descriptions.Item>
              <Descriptions.Item label="物流状态">{selectedOrder.shipping_status}</Descriptions.Item>
              <Descriptions.Item label="支付状态">{selectedOrder.payment_status}</Descriptions.Item>
              <Descriptions.Item label="物流公司">{selectedOrder.logistics_company?.name || '--'}</Descriptions.Item>
              <Descriptions.Item label="运单号">{selectedOrder.tracking_number || '--'}</Descriptions.Item>
              <Descriptions.Item label="收货人">{selectedOrder.delivery_contact || '--'}</Descriptions.Item>
              <Descriptions.Item label="联系电话">{selectedOrder.delivery_phone || '--'}</Descriptions.Item>
              <Descriptions.Item label="收货地址" span={2}>
                {[selectedOrder.delivery_province, selectedOrder.delivery_city, selectedOrder.delivery_district, selectedOrder.delivery_detail].filter(Boolean).join(' ') || '--'}
              </Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>
                {selectedOrder.remark || '--'}
              </Descriptions.Item>
            </Descriptions>
            <Card title="商品明细" style={{ marginTop: 16 }}>
              <Table<Order['items'][number]>
                rowKey="id"
                pagination={false}
                dataSource={selectedOrder.items}
                columns={[
                  { title: '商品', dataIndex: 'product_name' },
                  { title: '规格编码', dataIndex: 'sku_code', render: (value) => value || '--' },
                  { title: '数量', dataIndex: 'quantity' },
                ]}
              />
            </Card>
          </>
        ) : (
          <Skeleton active />
        )}
      </Drawer>

      <Modal
        title="编辑兑换订单"
        open={editOpen}
        onCancel={() => setEditOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={detailMutation.isPending}
      >
        <Form<Partial<Order>> form={form} layout="vertical" onFinish={(values) => detailMutation.mutate(values)}>
          <Form.Item label="收货人" name="delivery_contact">
            <Input />
          </Form.Item>
          <Form.Item label="联系电话" name="delivery_phone">
            <Input />
          </Form.Item>
          <Form.Item label="省份" name="delivery_province">
            <Input />
          </Form.Item>
          <Form.Item label="城市" name="delivery_city">
            <Input />
          </Form.Item>
          <Form.Item label="区县" name="delivery_district">
            <Input />
          </Form.Item>
          <Form.Item label="详细地址" name="delivery_detail">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item label="备注" name="remark">
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="直接发货"
        open={shipOpen}
        onCancel={() => setShipOpen(false)}
        onOk={() => shipForm.submit()}
        confirmLoading={shipMutation.isPending}
      >
        <Form<{ logistics_company_id: number; ship_address_id: number; tracking_number: string }>
          form={shipForm}
          layout="vertical"
          onFinish={(values) => shipMutation.mutate(values)}
        >
          <Form.Item
            label="物流公司"
            name="logistics_company_id"
            rules={[{ required: true, message: '请选择物流公司' }]}
          >
            <Select
              showSearch
              placeholder="请选择物流公司"
              options={companySelectOptions}
              loading={logisticsCompaniesQuery.isLoading}
            />
          </Form.Item>
          <Form.Item
            label="发货地址"
            name="ship_address_id"
            rules={[{ required: true, message: '请选择发货地址' }]}
          >
            <Select
              showSearch
              placeholder="请选择发货地址"
              options={shipAddressSelectOptions}
              loading={shipAddressesQuery.isLoading}
            />
          </Form.Item>
          <Form.Item
            label="运单号"
            name="tracking_number"
            rules={[{ required: true, message: '请输入运单号' }]}
          >
            <Input placeholder="请输入物流运单号" />
          </Form.Item>
          <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
            该表单直接复用现有订单发货 API，与发货管理页的物流公司、发货地址和运单号结构保持一致。
          </Typography.Paragraph>
        </Form>
      </Modal>
    </div>
  );
}
