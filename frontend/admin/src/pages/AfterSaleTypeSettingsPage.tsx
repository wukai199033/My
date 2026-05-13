import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, Form, Input, InputNumber, Modal, Select, Space, Switch, Table, Tag, Typography } from 'antd';
import { afterSalesAdminApi, productsApi, type AfterSaleTypeConfig } from '../api';
import { appMessage } from '../feedback';
import { flattenProductCategories } from '../productCategories';

type TypeConfigFormValues = {
  code: string;
  name: string;
  applicable_categories?: number[];
  validity_days: number;
  evidence_template_text?: string;
  status: boolean;
};

export default function AfterSaleTypeSettingsPage() {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<AfterSaleTypeConfig | null>(null);
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm<TypeConfigFormValues>();

  const listQuery = useQuery({
    queryKey: ['after-sale-type-configs'],
    queryFn: afterSalesAdminApi.listTypeConfigs,
  });
  const categoriesQuery = useQuery({
    queryKey: ['after-sale-type-config-categories'],
    queryFn: productsApi.listCategories,
  });

  const categoryOptions = useMemo(
    () =>
      flattenProductCategories(categoriesQuery.data || []).map((item) => ({
        label: item.pathLabel,
        value: item.id,
      })),
    [categoriesQuery.data],
  );

  const refresh = () => queryClient.invalidateQueries({ queryKey: ['after-sale-type-configs'] });

  const createMutation = useMutation({
    mutationFn: async (values: TypeConfigFormValues) =>
      afterSalesAdminApi.createTypeConfig({
        code: values.code,
        name: values.name,
        applicable_categories: values.applicable_categories,
        validity_days: values.validity_days,
        evidence_template: values.evidence_template_text ? JSON.parse(values.evidence_template_text) : null,
        status: values.status,
      }),
    onSuccess: () => {
      appMessage.success('售后类型已创建');
      setOpen(false);
      form.resetFields();
      refresh();
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '创建失败'),
  });

  const updateMutation = useMutation({
    mutationFn: async ({
      configId,
      values,
    }: {
      configId: number;
      values: TypeConfigFormValues;
    }) =>
      afterSalesAdminApi.updateTypeConfig(configId, {
        name: values.name,
        applicable_categories: values.applicable_categories,
        validity_days: values.validity_days,
        evidence_template: values.evidence_template_text ? JSON.parse(values.evidence_template_text) : null,
        status: values.status,
      }),
    onSuccess: () => {
      appMessage.success('售后类型已更新');
      setOpen(false);
      setEditing(null);
      form.resetFields();
      refresh();
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '更新失败'),
  });

  const submit = async () => {
    const values = await form.validateFields();
    if (editing) {
      updateMutation.mutate({ configId: editing.id, values });
      return;
    }
    createMutation.mutate(values);
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>售后类型配置</Typography.Title>
          <Typography.Paragraph type="secondary">
            维护售后类型、适用品类、有效期与举证模板。保存后后端会刷新 Redis 缓存并通知客户端拉取新配置。
          </Typography.Paragraph>
        </div>
        <Button
          type="primary"
          onClick={() => {
            setEditing(null);
            form.setFieldsValue({ code: '', name: '', validity_days: 15, status: true, applicable_categories: [], evidence_template_text: '{"tips":[]}' });
            setOpen(true);
          }}
        >
          新增售后类型
        </Button>
      </div>

      <Table
        rowKey="id"
        loading={listQuery.isLoading}
        dataSource={listQuery.data || []}
        pagination={false}
        columns={[
          { title: '编码', dataIndex: 'code', width: 160 },
          { title: '名称', dataIndex: 'name', width: 140 },
          {
            title: '适用品类',
            dataIndex: 'applicable_categories',
            render: (value?: number[] | null) =>
              value?.length ? value.map((id) => categoryOptions.find((item) => item.value === id)?.label || `分类#${id}`).join('、') : '全部类目',
          },
          { title: '有效期', dataIndex: 'validity_days', width: 100, render: (value: number) => `${value} 天` },
          {
            title: '状态',
            dataIndex: 'status',
            width: 100,
            render: (value: boolean) => (value ? <Tag color="green">启用</Tag> : <Tag>停用</Tag>),
          },
          {
            title: '操作',
            key: 'actions',
            width: 220,
            render: (_, record: AfterSaleTypeConfig) => (
              <Space>
                <Button
                  size="small"
                  onClick={() => {
                    setEditing(record);
                    form.setFieldsValue({
                      code: record.code,
                      name: record.name,
                      applicable_categories: record.applicable_categories || [],
                      validity_days: record.validity_days,
                      evidence_template_text: JSON.stringify(record.evidence_template || { tips: [] }, null, 2),
                      status: record.status,
                    });
                    setOpen(true);
                  }}
                >
                  编辑
                </Button>
                <Switch
                  checked={record.status}
                  checkedChildren="启用"
                  unCheckedChildren="停用"
                  onChange={(checked) =>
                    updateMutation.mutate({
                      configId: record.id,
                      values: {
                        code: record.code,
                        name: record.name,
                        applicable_categories: record.applicable_categories || [],
                        validity_days: record.validity_days,
                        evidence_template_text: JSON.stringify(record.evidence_template || { tips: [] }),
                        status: checked,
                      },
                    })
                  }
                />
              </Space>
            ),
          },
        ]}
      />

      <Modal
        destroyOnHidden
        open={open}
        title={editing ? '编辑售后类型' : '新增售后类型'}
        onCancel={() => {
          setOpen(false);
          setEditing(null);
        }}
        onOk={submit}
        confirmLoading={createMutation.isPending || updateMutation.isPending}
      >
        <Form<TypeConfigFormValues> form={form} layout="vertical">
          <Form.Item label="编码" name="code" rules={[{ required: true, message: '请输入编码' }]} extra="建议与后端枚举保持一致，如 refund_only、return_refund">
            <Input disabled={Boolean(editing)} />
          </Form.Item>
          <Form.Item label="名称" name="name" rules={[{ required: true, message: '请输入名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="适用品类" name="applicable_categories">
            <Select mode="multiple" allowClear options={categoryOptions} placeholder="不选表示全部类目" />
          </Form.Item>
          <Form.Item label="有效期（天）" name="validity_days" rules={[{ required: true, message: '请输入有效期' }]}>
            <InputNumber min={1} max={365} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="举证模板 JSON" name="evidence_template_text" rules={[{ required: true, message: '请输入举证模板 JSON' }]}>
            <Input.TextArea rows={6} />
          </Form.Item>
          <Form.Item label="启用状态" name="status" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
