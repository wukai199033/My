import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Button, Card, Descriptions, Drawer, Form, Input, InputNumber, Select, Space, Table, Tag, Typography } from 'antd';
import dayjs from 'dayjs';
import { afterSalesAdminApi, formatCurrency, type AfterSaleTransactionTrace, type AfterSaleTransactionTraceQuery } from '../api';

const branchStatusOptions = [
  { label: '全部状态', value: '' },
  { label: '成功', value: 'success' },
  { label: '失败', value: 'failed' },
  { label: '回滚', value: 'rollback' },
];

export default function AfterSaleTransactionTracePage() {
  const [form] = Form.useForm<AfterSaleTransactionTraceQuery>();
  const [filters, setFilters] = useState<AfterSaleTransactionTraceQuery>({ page: 1, page_size: 20 });
  const [selectedTrace, setSelectedTrace] = useState<AfterSaleTransactionTrace | null>(null);

  const listQuery = useQuery({
    queryKey: ['after-sale-transaction-traces', filters],
    queryFn: () => afterSalesAdminApi.listAllTransactionTraces(filters),
  });

  const detailQuery = useQuery({
    queryKey: ['after-sale-trace-after-sale-detail', selectedTrace?.after_sale_id],
    queryFn: () => afterSalesAdminApi.get(selectedTrace!.after_sale_id),
    enabled: Boolean(selectedTrace?.after_sale_id),
  });

  const rows = useMemo(() => listQuery.data?.items || [], [listQuery.data?.items]);

  const submitFilters = async () => {
    const values = await form.validateFields();
    setFilters({
      page: 1,
      page_size: 20,
      after_sale_id: typeof values.after_sale_id === 'number' ? values.after_sale_id : undefined,
      trace_id: values.trace_id || undefined,
      branch_name: values.branch_name || undefined,
      branch_status: values.branch_status || undefined,
    });
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>事务追踪</Typography.Title>
          <Typography.Paragraph type="secondary">
            查看售后状态更新、退款、消息推送等分支链路，辅助排查补偿、回滚和并发问题。
          </Typography.Paragraph>
        </div>
      </div>

      <Card size="small" style={{ marginBottom: 16 }}>
        <Form form={form} layout="inline" initialValues={{ branch_status: '' }}>
          <Form.Item label="售后单 ID" name="after_sale_id">
            <InputNumber min={1} precision={0} placeholder="如 1001" style={{ width: 160 }} />
          </Form.Item>
          <Form.Item label="事务号" name="trace_id">
            <Input placeholder="如 tx-AS2026..." />
          </Form.Item>
          <Form.Item label="分支名" name="branch_name">
            <Input placeholder="如 status_update" />
          </Form.Item>
          <Form.Item label="分支状态" name="branch_status">
            <Select style={{ width: 140 }} options={branchStatusOptions} />
          </Form.Item>
          <Form.Item>
            <Space>
              <Button type="primary" onClick={() => void submitFilters()}>
                查询
              </Button>
              <Button
                onClick={() => {
                  form.resetFields();
                  setFilters({ page: 1, page_size: 20 });
                }}
              >
                重置
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Card>

      <Table
        rowKey="id"
        loading={listQuery.isLoading}
        dataSource={rows}
        pagination={{
          current: listQuery.data?.page || filters.page || 1,
          pageSize: listQuery.data?.page_size || filters.page_size || 20,
          total: listQuery.data?.total || 0,
          onChange: (page, pageSize) => setFilters((prev) => ({ ...prev, page, page_size: pageSize })),
        }}
        onRow={(record) => ({
          onClick: () => setSelectedTrace(record),
        })}
        columns={[
          { title: '事务号', dataIndex: 'trace_id', width: 220 },
          { title: '售后单 ID', dataIndex: 'after_sale_id', width: 110 },
          { title: '分支名', dataIndex: 'branch_name', width: 160 },
          {
            title: '分支状态',
            dataIndex: 'branch_status',
            width: 120,
            render: (value: string) => <Tag color={value === 'success' ? 'green' : value === 'rollback' ? 'orange' : 'red'}>{value}</Tag>,
          },
          {
            title: '创建时间',
            dataIndex: 'created_at',
            width: 180,
            render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm:ss'),
          },
          {
            title: '摘要',
            key: 'summary',
            render: (_, record) => record.rollback_log || JSON.stringify(record.payload || {}),
          },
        ]}
      />

      <Drawer
        width={860}
        open={Boolean(selectedTrace)}
        onClose={() => setSelectedTrace(null)}
        title={selectedTrace ? `事务详情：${selectedTrace.trace_id}` : '事务详情'}
      >
        {selectedTrace ? (
          <Space direction="vertical" size="large" style={{ width: '100%' }}>
            <Descriptions bordered column={2} size="small">
              <Descriptions.Item label="事务号">{selectedTrace.trace_id}</Descriptions.Item>
              <Descriptions.Item label="售后单 ID">{selectedTrace.after_sale_id}</Descriptions.Item>
              <Descriptions.Item label="分支名">{selectedTrace.branch_name}</Descriptions.Item>
              <Descriptions.Item label="分支状态">
                <Tag color={selectedTrace.branch_status === 'success' ? 'green' : selectedTrace.branch_status === 'rollback' ? 'orange' : 'red'}>
                  {selectedTrace.branch_status}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="创建时间">{dayjs(selectedTrace.created_at).format('YYYY-MM-DD HH:mm:ss')}</Descriptions.Item>
              <Descriptions.Item label="更新时间">{dayjs(selectedTrace.updated_at).format('YYYY-MM-DD HH:mm:ss')}</Descriptions.Item>
            </Descriptions>

            {detailQuery.data ? (
              <Card size="small" title="关联售后单">
                <Descriptions bordered column={2} size="small">
                  <Descriptions.Item label="售后单号">{detailQuery.data.after_sale_no}</Descriptions.Item>
                  <Descriptions.Item label="状态">
                    {detailQuery.data.status} / flow {detailQuery.data.flow_status}
                  </Descriptions.Item>
                  <Descriptions.Item label="商品">{detailQuery.data.product_name || detailQuery.data.order_item.product_name}</Descriptions.Item>
                  <Descriptions.Item label="退款金额">{formatCurrency(detailQuery.data.refund_amount)}</Descriptions.Item>
                  <Descriptions.Item label="运单号">{detailQuery.data.return_tracking_no || '-'}</Descriptions.Item>
                  <Descriptions.Item label="版本号">{detailQuery.data.status_version}</Descriptions.Item>
                </Descriptions>
              </Card>
            ) : null}

            <Card size="small" title="分支载荷">
              <pre style={{ margin: 0, whiteSpace: 'pre-wrap', wordBreak: 'break-all' }}>
                {JSON.stringify(selectedTrace.payload || {}, null, 2)}
              </pre>
            </Card>

            <Card size="small" title="回滚日志">
              <pre style={{ margin: 0, whiteSpace: 'pre-wrap', wordBreak: 'break-all' }}>{selectedTrace.rollback_log || '无'}</pre>
            </Card>
          </Space>
        ) : null}
      </Drawer>
    </div>
  );
}
