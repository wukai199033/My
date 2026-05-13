import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, Card, Descriptions, Drawer, Form, Image, Input, InputNumber, Space, Table, Tag, Typography, Upload, type UploadProps } from 'antd';
import dayjs from 'dayjs';
import { afterSalesAdminApi, formatCurrency, productsApi, type AfterSaleQualityInspectPayload, type AfterSaleStatus } from '../api';
import { appMessage } from '../feedback';

const SENSITIVE_WORDS = ['投诉平台', '诈骗', '违法', '涉黄', '政治'];

const statusOptions: Array<{ label: string; value: AfterSaleStatus }> = [
  { label: '待退货', value: 'wait_return' },
  { label: '已寄回', value: 'returned' },
  { label: '质检中', value: 'checking' },
];

type InspectFormValues = AfterSaleQualityInspectPayload;

export default function AfterSaleQualityCenterPage() {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [statusFilter, setStatusFilter] = useState<AfterSaleStatus>('returned');
  const [form] = Form.useForm<InspectFormValues>();

  const listQuery = useQuery({
    queryKey: ['after-sale-quality-center', statusFilter],
    queryFn: () => afterSalesAdminApi.list({ page: 1, page_size: 50, status: statusFilter }),
  });
  const detailQuery = useQuery({
    queryKey: ['after-sale-quality-detail', selectedId],
    queryFn: () => afterSalesAdminApi.get(selectedId as number),
    enabled: selectedId !== null,
  });
  const tracesQuery = useQuery({
    queryKey: ['after-sale-quality-traces', selectedId],
    queryFn: () => afterSalesAdminApi.listTransactionTraces(selectedId as number),
    enabled: selectedId !== null,
  });

  const inspectMutation = useMutation({
    mutationFn: ({ afterSaleId, values }: { afterSaleId: number; values: InspectFormValues }) => afterSalesAdminApi.qualityInspect(afterSaleId, values),
    onSuccess: () => {
      appMessage.success('质检结果已提交');
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['after-sale-quality-center'] });
      queryClient.invalidateQueries({ queryKey: ['after-sale-quality-detail'] });
      queryClient.invalidateQueries({ queryKey: ['after-sale-quality-traces'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '质检提交失败'),
  });

  const selected = detailQuery.data;

  const uploadProps: UploadProps = {
    listType: 'picture-card',
    multiple: true,
    customRequest: async ({ file, onSuccess, onError }) => {
      try {
        const reserved = await productsApi.reserveImageUpload();
        await productsApi.uploadToObjectStorage(reserved.upload_url, file as File);
        onSuccess?.({ public_url: reserved.public_url });
      } catch (error) {
        onError?.(error as Error);
      }
    },
    onChange: ({ fileList }) => {
      form.setFieldValue(
        'package_photos',
        fileList.map((item) => ((item.response as { public_url?: string } | undefined)?.public_url || item.url)).filter(Boolean),
      );
    },
  };

  const rejectReasonCount = Form.useWatch('reject_reason', form)?.length || 0;
  const filteredRows = useMemo(() => listQuery.data?.items || [], [listQuery.data?.items]);

  const submitInspection = async (passed: boolean) => {
    if (!selected) {
      return;
    }
    const values = await form.validateFields();
    const sensitiveText = `${values.note || ''} ${values.reject_reason || ''}`;
    if (SENSITIVE_WORDS.some((word) => sensitiveText.includes(word))) {
      appMessage.warning('存在敏感词，请修改备注或驳回原因');
      return;
    }
    inspectMutation.mutate({
      afterSaleId: selected.id,
      values: {
        ...values,
        passed,
        tracking_no: values.tracking_no || selected.return_tracking_no || undefined,
      },
    });
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>质检中心</Typography.Title>
          <Typography.Paragraph type="secondary">
            处理退货包裹、上传包裹照片、过滤敏感词，并在质检通过后联动退款与事务追踪。
          </Typography.Paragraph>
        </div>
        <Space>
          {statusOptions.map((item) => (
            <Button key={item.value} type={statusFilter === item.value ? 'primary' : 'default'} onClick={() => setStatusFilter(item.value)}>
              {item.label}
            </Button>
          ))}
        </Space>
      </div>

      <Table
        rowKey="id"
        loading={listQuery.isLoading}
        dataSource={filteredRows}
        onRow={(record) => ({
          onClick: () => {
            setSelectedId(record.id);
            form.setFieldsValue({
              passed: true,
              tracking_no: record.return_tracking_no || undefined,
              package_photos: record.inspection_photos || [],
              note: record.inspection_note || undefined,
              reject_reason: record.inspection_reject_reason || undefined,
              refund_amount: Number(record.refund_amount || 0),
            });
          },
        })}
        columns={[
          { title: '售后单号', dataIndex: 'after_sale_no', width: 180 },
          { title: '商品', dataIndex: 'product_name' },
          { title: '物流单号', dataIndex: 'return_tracking_no', width: 160 },
          { title: '退款金额', dataIndex: 'refund_amount', width: 120, render: (value) => formatCurrency(value) },
          {
            title: '质检状态',
            dataIndex: 'inspection_status',
            width: 120,
            render: (value?: string | null) => <Tag color={value === 'passed' ? 'green' : value === 'rejected' ? 'red' : 'blue'}>{value || '待处理'}</Tag>,
          },
          { title: '更新时间', dataIndex: 'updated_at', width: 180, render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm:ss') },
        ]}
      />

      <Drawer width={760} open={Boolean(selectedId)} onClose={() => setSelectedId(null)} title="质检处理">
        {selected ? (
          <Space direction="vertical" size="large" style={{ width: '100%' }}>
            <Descriptions bordered column={2} size="small">
              <Descriptions.Item label="售后单号">{selected.after_sale_no}</Descriptions.Item>
              <Descriptions.Item label="当前状态">{selected.status}</Descriptions.Item>
              <Descriptions.Item label="商品">{selected.product_name}</Descriptions.Item>
              <Descriptions.Item label="用户">{selected.customer_name}</Descriptions.Item>
              <Descriptions.Item label="退货运单">{selected.return_tracking_no || '-'}</Descriptions.Item>
              <Descriptions.Item label="退款金额">{formatCurrency(selected.refund_amount)}</Descriptions.Item>
            </Descriptions>

            <Card size="small" title="包裹照片">
              <Upload {...uploadProps}>
                <button type="button">上传照片</button>
              </Upload>
              {!!selected.inspection_photos?.length && (
                <Space wrap>
                  {selected.inspection_photos.map((item) => (
                    <Image key={item} width={80} height={80} src={item} />
                  ))}
                </Space>
              )}
            </Card>

            <Card size="small" title="质检结果">
              <Form<InspectFormValues> form={form} layout="vertical">
                <Form.Item label="扫描运单" name="tracking_no">
                  <Input placeholder="可扫码枪回填或手动录入" />
                </Form.Item>
                <Form.Item label="退款金额" name="refund_amount">
                  <InputNumber min={0.01} precision={2} style={{ width: '100%' }} />
                </Form.Item>
                <Form.Item label="质检备注" name="note">
                  <Input.TextArea rows={4} placeholder="记录包裹外观、附件完整性和质检结果" />
                </Form.Item>
                <Form.Item
                  label={`驳回原因（${rejectReasonCount}/500）`}
                  name="reject_reason"
                  rules={[{ max: 500, message: '驳回原因最多 500 字' }]}
                >
                  <Input.TextArea rows={3} placeholder="驳回时必填，支持实时字数统计" />
                </Form.Item>
              </Form>
              <Space>
                <Button danger onClick={() => void submitInspection(false)} loading={inspectMutation.isPending}>
                  质检驳回
                </Button>
                <Button type="primary" onClick={() => void submitInspection(true)} loading={inspectMutation.isPending}>
                  质检通过并联动退款
                </Button>
              </Space>
            </Card>

            <Card size="small" title="事务链路追踪">
              <Space direction="vertical" style={{ width: '100%' }}>
                {(tracesQuery.data || []).map((item) => (
                  <Card key={item.id} size="small">
                    <Typography.Text strong>{item.branch_name}</Typography.Text>
                    <Tag color={item.branch_status === 'success' ? 'green' : 'red'} style={{ marginLeft: 8 }}>
                      {item.branch_status}
                    </Tag>
                    <div style={{ marginTop: 8, color: '#666' }}>{item.rollback_log || JSON.stringify(item.payload || {})}</div>
                  </Card>
                ))}
              </Space>
            </Card>
          </Space>
        ) : null}
      </Drawer>
    </div>
  );
}
