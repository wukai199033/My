import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert,
  Button,
  Card,
  Col,
  DatePicker,
  Descriptions,
  Empty,
  Form,
  Image,
  Input,
  InputNumber,
  List,
  Modal,
  Row,
  Select,
  Space,
  Statistic,
  Table,
  Tag,
  Timeline,
  Typography,
} from 'antd';
import dayjs from 'dayjs';
import {
  afterSalesAdminApi,
  customerServiceApi,
  formatCurrency,
  logisticsApi,
  type AfterSaleAuditPayload,
  type AfterSaleListItem,
  type AfterSaleStatus,
  type AfterSaleType,
  type LogisticsCompanyOption,
  type ShipAddressOption,
} from '../api';
import { ChartSuspense, LazyColumnChart, LazyPieChart } from '../components/LazyAntdCharts';
import { appMessage } from '../feedback';

const { RangePicker } = DatePicker;

const statusColorMap: Record<AfterSaleStatus, string> = {
  applied: 'gold',
  approved: 'blue',
  wait_return: 'orange',
  returned: 'cyan',
  checking: 'purple',
  finished: 'green',
  rejected: 'red',
  closed: 'default',
};

const typeOptions: Array<{ label: string; value: AfterSaleType }> = [
  { label: '仅退款', value: 'refund_only' },
  { label: '退货退款', value: 'return_refund' },
  { label: '换货', value: 'exchange' },
  { label: '补发', value: 'reship' },
  { label: '维修', value: 'repair' },
  { label: '价保', value: 'price_guarantee' },
  { label: '补偿', value: 'compensation' },
];

const statusOptions: Array<{ label: string; value: AfterSaleStatus }> = [
  { label: '待审核', value: 'applied' },
  { label: '已通过', value: 'approved' },
  { label: '待退货', value: 'wait_return' },
  { label: '已寄回', value: 'returned' },
  { label: '质检中', value: 'checking' },
  { label: '已完成', value: 'finished' },
  { label: '已拒绝', value: 'rejected' },
  { label: '已关闭', value: 'closed' },
];

export default function AfterSalesPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [status, setStatus] = useState<AfterSaleStatus | undefined>();
  const [type, setType] = useState<AfterSaleType | undefined>();
  const [handlerId, setHandlerId] = useState<number | undefined>();
  const [timeRange, setTimeRange] = useState<[dayjs.Dayjs | null, dayjs.Dayjs | null] | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [selectedRowKeys, setSelectedRowKeys] = useState<number[]>([]);
  const [auditOpen, setAuditOpen] = useState(false);
  const [batchAuditOpen, setBatchAuditOpen] = useState(false);
  const [refundOpen, setRefundOpen] = useState(false);
  const [reshipOpen, setReshipOpen] = useState(false);
  const [auditForm] = Form.useForm<AfterSaleAuditPayload>();
  const [batchAuditForm] = Form.useForm<AfterSaleAuditPayload>();
  const [refundForm] = Form.useForm<{ amount?: number; remark?: string }>();
  const [reshipForm] = Form.useForm<{ logistics_company_id?: number; ship_address_id?: number; tracking_number?: string }>();

  const startTime = timeRange?.[0]?.toISOString();
  const endTime = timeRange?.[1]?.toISOString();

  const listQuery = useQuery({
    queryKey: ['after-sales', page, pageSize, keyword, status, type, handlerId, startTime, endTime],
    queryFn: () =>
      afterSalesAdminApi.list({
        page,
        page_size: pageSize,
        keyword: keyword || undefined,
        status,
        type,
        handler_id: handlerId,
        start_time: startTime,
        end_time: endTime,
      }),
  });
  const metaQuery = useQuery({ queryKey: ['after-sales-meta'], queryFn: afterSalesAdminApi.meta });
  const dashboardQuery = useQuery({
    queryKey: ['after-sales-dashboard', startTime, endTime, status, type, handlerId],
    queryFn: () => afterSalesAdminApi.dashboard({ start_time: startTime, end_time: endTime, status, type, handler_id: handlerId }),
  });
  const detailQuery = useQuery({
    queryKey: ['after-sale-detail', selectedId],
    queryFn: () => afterSalesAdminApi.get(selectedId as number),
    enabled: selectedId !== null,
  });
  const logisticsCompaniesQuery = useQuery({
    queryKey: ['after-sales-logistics-companies'],
    queryFn: () => logisticsApi.listEnabledCompanies(),
  });
  const shipAddressesQuery = useQuery({
    queryKey: ['after-sales-ship-addresses'],
    queryFn: () => logisticsApi.listShipAddressOptions(),
  });
  const conversationQuery = useQuery({
    queryKey: ['after-sale-conversations', detailQuery.data?.customer_name],
    queryFn: () => customerServiceApi.listConversations({ keyword: detailQuery.data?.customer_name || undefined, page: 1, page_size: 5 }),
    enabled: Boolean(detailQuery.data?.customer_name),
  });
  const sameUserCasesQuery = useQuery({
    queryKey: ['after-sale-same-user', detailQuery.data?.customer_account],
    queryFn: () => afterSalesAdminApi.list({ page: 1, page_size: 5, keyword: detailQuery.data?.customer_account || undefined }),
    enabled: Boolean(detailQuery.data?.customer_account),
  });

  useEffect(() => {
    if (selectedId == null && listQuery.data?.items?.length) {
      setSelectedId(listQuery.data.items[0].id);
    }
  }, [listQuery.data?.items, selectedId]);

  const refreshAll = () => {
    queryClient.invalidateQueries({ queryKey: ['after-sales'] });
    queryClient.invalidateQueries({ queryKey: ['after-sale-detail'] });
    queryClient.invalidateQueries({ queryKey: ['after-sales-dashboard'] });
  };

  const auditMutation = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: AfterSaleAuditPayload }) => afterSalesAdminApi.audit(id, payload),
    onSuccess: () => {
      appMessage.success('审核已提交');
      setAuditOpen(false);
      auditForm.resetFields();
      refreshAll();
    },
  });
  const batchAuditMutation = useMutation({
    mutationFn: (payload: AfterSaleAuditPayload) =>
      afterSalesAdminApi.batchAudit(
        selectedRowKeys.map((after_sale_id) => ({
          after_sale_id,
          ...payload,
        })),
      ),
    onSuccess: (result) => {
      appMessage.success(`已批量处理 ${result.count} 条售后单`);
      setBatchAuditOpen(false);
      setSelectedRowKeys([]);
      batchAuditForm.resetFields();
      refreshAll();
    },
  });
  const refundMutation = useMutation({
    mutationFn: ({ id, amount, remark }: { id: number; amount?: number; remark?: string }) => afterSalesAdminApi.refund(id, { amount, remark }),
    onSuccess: () => {
      appMessage.success('退款已执行');
      setRefundOpen(false);
      refundForm.resetFields();
      refreshAll();
    },
  });
  const reshipMutation = useMutation({
    mutationFn: (payload: { id: number; logistics_company_id?: number; ship_address_id?: number; tracking_number?: string }) =>
      afterSalesAdminApi.reship(payload.id, payload),
    onSuccess: () => {
      appMessage.success('补发/换货已出库');
      setReshipOpen(false);
      reshipForm.resetFields();
      refreshAll();
    },
  });
  const closeMutation = useMutation({
    mutationFn: (id: number) => afterSalesAdminApi.close(id, '管理端强制关闭'),
    onSuccess: () => {
      appMessage.success('售后单已关闭');
      refreshAll();
    },
  });

  const selected = detailQuery.data || listQuery.data?.items.find((item) => item.id === selectedId) || null;
  const summaryMetrics = dashboardQuery.data?.summary || [];
  const selectedCount = selectedRowKeys.length;
  const chartData = useMemo(
    () => ({
      reasonDistribution: (dashboardQuery.data?.reason_distribution || []).map((item) => ({
        reason: String(item.reason || '其他'),
        count: Number(item.count || 0),
      })),
      returnRateTrend: (dashboardQuery.data?.return_rate_trend || []).map((item) => ({
        date: String(item.date || '-'),
        count: Number(item.count || 0),
      })),
      refundEfficiency: (dashboardQuery.data?.refund_efficiency || []).map((item) => ({
        status: String(item.status || 'unknown'),
        count: Number(item.count || 0),
      })),
      staffRankings: (dashboardQuery.data?.staff_rankings || []).map((item) => ({
        handler_name: String(item.handler_name || '未分配'),
        count: Number(item.count || 0),
      })),
    }),
    [dashboardQuery.data],
  );

  const downloadCsv = async () => {
    const blob = await afterSalesAdminApi.exportCsv({
      keyword: keyword || undefined,
      status,
      type,
      handler_id: handlerId,
      start_time: startTime,
      end_time: endTime,
    });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'after-sales.csv';
    link.click();
    window.URL.revokeObjectURL(url);
  };

  const openAudit = (approved: boolean) => {
    auditForm.setFieldsValue({ approved, compensation_amount: Number(selected?.compensation_amount || 0) || undefined });
    setAuditOpen(true);
  };

  const openBatchAudit = (approved: boolean) => {
    batchAuditForm.setFieldsValue({ approved });
    setBatchAuditOpen(true);
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>售后处理工作台</Typography.Title>
          <Typography.Paragraph type="secondary">
            聚合售后列表、风险高亮、退款与补发操作，右侧支持查看单据详情、物流轨迹、退款记录与客服线索。
          </Typography.Paragraph>
        </div>
        <Space>
          <Button onClick={downloadCsv}>批量导出</Button>
        </Space>
      </div>

      <Row gutter={16} style={{ marginBottom: 16 }}>
        {summaryMetrics.map((metric) => (
          <Col span={6} key={metric.label}>
            <Card>
              <Statistic title={metric.label} value={metric.value as number | string} />
            </Card>
          </Col>
        ))}
      </Row>

      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col span={12}>
          <Card title="售后原因分布">
            {chartData.reasonDistribution.length ? (
              <ChartSuspense>
                <LazyPieChart data={chartData.reasonDistribution} angleField="count" colorField="reason" label={{ text: 'count' }} legend={{ color: { title: false } }} />
              </ChartSuspense>
            ) : (
              <Empty description="暂无售后原因数据" />
            )}
          </Card>
        </Col>
        <Col span={12}>
          <Card title="退货率趋势">
            {chartData.returnRateTrend.length ? (
              <ChartSuspense>
                <LazyColumnChart data={chartData.returnRateTrend} xField="date" yField="count" colorField="date" />
              </ChartSuspense>
            ) : (
              <Empty description="暂无趋势数据" />
            )}
          </Card>
        </Col>
        <Col span={12}>
          <Card title="退款处理分布">
            {chartData.refundEfficiency.length ? (
              <ChartSuspense>
                <LazyColumnChart data={chartData.refundEfficiency} xField="status" yField="count" colorField="status" />
              </ChartSuspense>
            ) : (
              <Empty description="暂无退款效率数据" />
            )}
          </Card>
        </Col>
        <Col span={12}>
          <Card title="客服处理量排名">
            {chartData.staffRankings.length ? (
              <ChartSuspense>
                <LazyColumnChart data={chartData.staffRankings} xField="handler_name" yField="count" colorField="handler_name" />
              </ChartSuspense>
            ) : (
              <Empty description="暂无客服处理数据" />
            )}
          </Card>
        </Col>
      </Row>

      <Row gutter={16} align="top">
        <Col span={11}>
          <Card>
            <Space wrap className="toolbar-row">
              <Input.Search allowClear placeholder="搜索售后单号 / 订单号 / 商品 / 用户" onSearch={(value) => { setPage(1); setKeyword(value); }} />
              <Select allowClear placeholder="售后状态" style={{ width: 140 }} value={status} onChange={(value) => { setPage(1); setStatus(value); }} options={statusOptions} />
              <Select allowClear placeholder="售后类型" style={{ width: 160 }} value={type} onChange={(value) => { setPage(1); setType(value); }} options={typeOptions} />
              <Select
                allowClear
                placeholder="客服处理人"
                style={{ width: 180 }}
                value={handlerId}
                onChange={(value) => {
                  setPage(1);
                  setHandlerId(value);
                }}
                options={(chartData.staffRankings || []).map((item) => ({
                  label: `${item.handler_name} (${item.count})`,
                  value: Number((item as { handler_id?: number | null }).handler_id ?? undefined) || undefined,
                }))}
              />
              <RangePicker
                showTime
                value={timeRange}
                onChange={(value) => {
                  setPage(1);
                  setTimeRange(value ? [value[0], value[1]] : null);
                }}
              />
            </Space>
            {selectedCount ? (
              <Alert
                style={{ margin: '16px 0' }}
                type="info"
                showIcon
                message={`已选择 ${selectedCount} 条售后单，可直接批量通过或批量拒绝。`}
                action={
                  <Space>
                    <Button size="small" type="primary" onClick={() => openBatchAudit(true)}>
                      批量通过
                    </Button>
                    <Button size="small" danger onClick={() => openBatchAudit(false)}>
                      批量拒绝
                    </Button>
                  </Space>
                }
              />
            ) : null}
            <Table<AfterSaleListItem>
              rowKey="id"
              loading={listQuery.isLoading}
              dataSource={listQuery.data?.items || []}
              rowSelection={{
                type: 'checkbox',
                selectedRowKeys,
                onChange: (keys) => {
                  const nextKeys = keys.map((key) => Number(key)).filter((key) => Number.isFinite(key));
                  setSelectedRowKeys(nextKeys);
                  if (nextKeys.length && !nextKeys.includes(selectedId || -1)) {
                    setSelectedId(nextKeys[0]);
                  }
                },
              }}
              pagination={{
                current: page,
                pageSize,
                total: listQuery.data?.total || 0,
                onChange: (nextPage, nextPageSize) => {
                  setPage(nextPage);
                  setPageSize(nextPageSize);
                },
              }}
              onRow={(record) => ({
                onClick: () => setSelectedId(record.id),
              })}
              columns={[
                { title: '售后单号', dataIndex: 'after_sale_no', width: 180 },
                { title: '商品', dataIndex: 'product_name', ellipsis: true },
                {
                  title: '类型',
                  dataIndex: 'type',
                  width: 110,
                  render: (value: AfterSaleType) => typeOptions.find((item) => item.value === value)?.label || value,
                },
                {
                  title: '状态',
                  dataIndex: 'status',
                  width: 110,
                  render: (value: AfterSaleStatus, record) => (
                    <Space>
                      <Tag color={statusColorMap[value]}>{statusOptions.find((item) => item.value === value)?.label || value}</Tag>
                      {record.is_highlighted ? <Tag color="red">风险</Tag> : null}
                    </Space>
                  ),
                },
                { title: '退款金额', dataIndex: 'refund_amount', width: 120, render: (value: number | string) => formatCurrency(value) },
                { title: '创建时间', dataIndex: 'created_at', width: 180, render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm') },
              ]}
            />
          </Card>
        </Col>

        <Col span={13}>
          <Card loading={detailQuery.isLoading} title={selected ? `售后详情 - ${selected.after_sale_no}` : '售后详情'}>
            {!selected ? (
              <Empty description="请选择左侧售后单" />
            ) : (
              <Space direction="vertical" size="large" style={{ width: '100%' }}>
                <Descriptions bordered size="small" column={2}>
                  <Descriptions.Item label="订单号">{selected.order_no}</Descriptions.Item>
                  <Descriptions.Item label="申请用户">{selected.customer_name || '-'}</Descriptions.Item>
                  <Descriptions.Item label="售后类型">{typeOptions.find((item) => item.value === selected.type)?.label || selected.type}</Descriptions.Item>
                  <Descriptions.Item label="售后状态">
                    <Tag color={statusColorMap[selected.status]}>{statusOptions.find((item) => item.value === selected.status)?.label || selected.status}</Tag>
                  </Descriptions.Item>
                  <Descriptions.Item label="原因">{selected.reason}</Descriptions.Item>
                  <Descriptions.Item label="退款金额">{formatCurrency(selected.refund_amount)}</Descriptions.Item>
                  <Descriptions.Item label="补偿金额">{formatCurrency(selected.compensation_amount)}</Descriptions.Item>
                  <Descriptions.Item label="处理人">{selected.handler_name || '-'}</Descriptions.Item>
                  <Descriptions.Item label="物流状态">{selected.return_status}</Descriptions.Item>
                  <Descriptions.Item label="退货单号">{selected.return_tracking_no || '-'}</Descriptions.Item>
                </Descriptions>

                <Card size="small" title="商品与凭证">
                  <Space align="start">
                    {selected.sku_image ? <Image width={96} height={96} src={selected.sku_image} style={{ objectFit: 'cover' }} /> : null}
                    <div>
                      <Typography.Text strong>{selected.product_name}</Typography.Text>
                      <div style={{ marginTop: 8 }}>{selected.description || '未填写补充说明'}</div>
                      <div style={{ marginTop: 8 }}>
                        {(selected.tags || []).map((item) => (
                          <Tag key={item}>{item}</Tag>
                        ))}
                      </div>
                    </div>
                  </Space>
                  <Space wrap style={{ marginTop: 16 }}>
                    {(detailQuery.data?.evidences || []).map((item) => (
                      <Image key={item.id} width={88} height={88} src={item.url} />
                    ))}
                  </Space>
                </Card>

                <Card size="small" title="操作区">
                  <Space wrap>
                    <Button type="primary" onClick={() => openAudit(true)} disabled={selected.status === 'finished' || selected.status === 'closed'}>
                      通过
                    </Button>
                    <Button danger onClick={() => openAudit(false)} disabled={selected.status === 'finished' || selected.status === 'closed'}>
                      拒绝
                    </Button>
                    <Button onClick={() => setRefundOpen(true)} disabled={!['approved', 'checking', 'returned'].includes(selected.status)}>
                      执行退款
                    </Button>
                    <Button onClick={() => setReshipOpen(true)} disabled={!['approved', 'checking'].includes(selected.status)}>
                      补发/换货
                    </Button>
                    <Button onClick={() => closeMutation.mutate(selected.id)} disabled={selected.status === 'finished' || closeMutation.isPending}>
                      强制关闭
                    </Button>
                    <Button onClick={() => window.open(`/api/admin/after-sales/${selected.id}/return-label`, '_blank')}>打印退货面单</Button>
                  </Space>
                </Card>

                <Row gutter={16}>
                  <Col span={12}>
                    <Card size="small" title="用户聊天与工单线索">
                      <List
                        locale={{ emptyText: '暂无客服会话' }}
                        dataSource={conversationQuery.data?.items || []}
                        renderItem={(item) => (
                          <List.Item>
                            <List.Item.Meta title={`会话 #${item.id}`} description={`状态：${item.status}，访客：${item.visitor_identifier}`} />
                          </List.Item>
                        )}
                      />
                    </Card>
                  </Col>
                  <Col span={12}>
                    <Card size="small" title="历史售后与快捷话术">
                      <List
                        size="small"
                        locale={{ emptyText: '暂无历史售后' }}
                        dataSource={(sameUserCasesQuery.data?.items || []).filter((item) => item.id !== selected.id)}
                        renderItem={(item) => (
                          <List.Item>{`${item.after_sale_no} / ${item.reason} / ${item.status}`}</List.Item>
                        )}
                      />
                      <Space wrap style={{ marginTop: 12 }}>
                        <Tag color="blue">同意退款</Tag>
                        <Tag color="green">同意退货</Tag>
                        <Tag color="orange">请补充凭证</Tag>
                        <Tag color="purple">已为您安排补发</Tag>
                      </Space>
                    </Card>
                  </Col>
                </Row>

                <Card size="small" title="流转时间线">
                  <Timeline
                    items={(detailQuery.data?.logs || []).map((item) => ({
                      color: item.action.includes('reject') ? 'red' : item.action.includes('finish') ? 'green' : 'blue',
                      children: `${dayjs(item.created_at).format('YYYY-MM-DD HH:mm:ss')} ${item.operator} ${item.content}`,
                    }))}
                  />
                </Card>
              </Space>
            )}
          </Card>
        </Col>
      </Row>

      <Modal
        title="售后审核"
        open={auditOpen}
        onCancel={() => setAuditOpen(false)}
        onOk={() => auditForm.submit()}
        confirmLoading={auditMutation.isPending}
      >
        <Form
          form={auditForm}
          layout="vertical"
          onFinish={(values) => selectedId && auditMutation.mutate({ id: selectedId, payload: values })}
        >
          <Form.Item name="approved" label="审核结果" rules={[{ required: true }]}>
            <Select options={[{ label: '通过', value: true }, { label: '拒绝', value: false }]} />
          </Form.Item>
          <Form.Item name="handler_note" label="处理备注">
            <Input.TextArea rows={4} placeholder="填写处理意见、话术备注、补偿说明" />
          </Form.Item>
          <Form.Item name="return_warehouse_id" label="退货仓库">
            <Select allowClear options={(metaQuery.data?.warehouses || []).map((item) => ({ label: `${item.name} / ${item.address}`, value: item.id }))} />
          </Form.Item>
          <Form.Item name="compensation_amount" label="补偿金额">
            <InputNumber style={{ width: '100%' }} min={0} precision={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="批量审核"
        open={batchAuditOpen}
        onCancel={() => setBatchAuditOpen(false)}
        onOk={() => batchAuditForm.submit()}
        confirmLoading={batchAuditMutation.isPending}
      >
        <Form
          form={batchAuditForm}
          layout="vertical"
          onFinish={(values) => batchAuditMutation.mutate(values)}
        >
          <Form.Item name="approved" label="审核结果" rules={[{ required: true }]}>
            <Select options={[{ label: '批量通过', value: true }, { label: '批量拒绝', value: false }]} />
          </Form.Item>
          <Form.Item name="handler_note" label="处理备注">
            <Input.TextArea rows={4} placeholder="批量填写处理意见或统一客服话术" />
          </Form.Item>
          <Form.Item name="return_warehouse_id" label="退货仓库">
            <Select allowClear options={(metaQuery.data?.warehouses || []).map((item) => ({ label: `${item.name} / ${item.address}`, value: item.id }))} />
          </Form.Item>
          <Form.Item name="compensation_amount" label="补偿金额">
            <InputNumber style={{ width: '100%' }} min={0} precision={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title="执行退款" open={refundOpen} onCancel={() => setRefundOpen(false)} onOk={() => refundForm.submit()} confirmLoading={refundMutation.isPending}>
        <Form form={refundForm} layout="vertical" onFinish={(values) => selectedId && refundMutation.mutate({ id: selectedId, ...values })}>
          <Form.Item name="amount" label="退款金额">
            <InputNumber style={{ width: '100%' }} min={0} precision={2} />
          </Form.Item>
          <Form.Item name="remark" label="退款备注">
            <Input.TextArea rows={3} placeholder="例如：原路退回，预计 1-3 个工作日到账" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title="补发 / 换货出库" open={reshipOpen} onCancel={() => setReshipOpen(false)} onOk={() => reshipForm.submit()} confirmLoading={reshipMutation.isPending}>
        <Form form={reshipForm} layout="vertical" onFinish={(values) => selectedId && reshipMutation.mutate({ id: selectedId, ...values })}>
          <Form.Item name="logistics_company_id" label="物流公司">
            <Select allowClear options={(logisticsCompaniesQuery.data || []).map((item: LogisticsCompanyOption) => ({ label: item.name, value: item.id }))} />
          </Form.Item>
          <Form.Item name="ship_address_id" label="发货仓地址">
            <Select allowClear options={(shipAddressesQuery.data || []).map((item: ShipAddressOption) => ({ label: `${item.contact} / ${item.province}${item.city}${item.district}${item.detail}`, value: item.id }))} />
          </Form.Item>
          <Form.Item name="tracking_number" label="物流单号">
            <Input placeholder="可选，填写后自动标记已出库" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
