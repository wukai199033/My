import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, Card, Collapse, Drawer, Form, Input, Modal, Popconfirm, Select, Space, Switch, Table, Tag, Typography, Upload } from 'antd';
import { PlusOutlined, UploadOutlined } from '@ant-design/icons';
import type { UploadProps } from 'antd';
import {
  paymentConfigsApi,
  safeJsonParse,
  type PaymentConfig,
  type PaymentConfigPayload,
  type PaymentCredentialAssetEntry,
  type PaymentCredentialAssetListResponse,
} from '../api';
import { appMessage } from '../feedback';

interface PaymentFormValues extends Omit<PaymentConfigPayload, 'extra_config'> {
  extra_config_json?: string;
}

interface CredentialUploadFormValues {
  field_name: string;
  file_name: string;
  raw_text?: string;
  delete_file_on_unbind?: boolean;
}

const channelOptions = [
  { label: '微信支付', value: 'wechat_pay' },
  { label: '支付宝', value: 'alipay' },
];

const objectCredentialOptions = [
  { label: '通用私钥', value: 'private_key' },
  { label: '通用公钥', value: 'public_key' },
  { label: '微信商户私钥文件', value: 'wechat_private_key_path' },
  { label: '微信平台公钥文件', value: 'wechat_platform_public_key_path' },
  { label: '支付宝应用私钥文件', value: 'alipay_private_key_path' },
  { label: '支付宝平台公钥文件', value: 'alipay_public_key_path' },
];

function labelFieldName(fieldName: string) {
  return objectCredentialOptions.find((item) => item.value === fieldName)?.label || fieldName;
}

export default function PaymentConfigsPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [channelFilter, setChannelFilter] = useState<'wechat_pay' | 'alipay' | undefined>();
  const [editingConfig, setEditingConfig] = useState<PaymentConfig | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [credentialDrawerOpen, setCredentialDrawerOpen] = useState(false);
  const [credentialModalOpen, setCredentialModalOpen] = useState(false);
  const [selectedConfig, setSelectedConfig] = useState<PaymentConfig | null>(null);
  const [fileContent, setFileContent] = useState('');
  const [fileList, setFileList] = useState<UploadProps['fileList']>([]);
  const [form] = Form.useForm<PaymentFormValues>();
  const [credentialForm] = Form.useForm<CredentialUploadFormValues>();

  const paymentConfigsQuery = useQuery({
    queryKey: ['payment-configs', page, pageSize, channelFilter],
    queryFn: () => paymentConfigsApi.listPaymentConfigs({ page, page_size: pageSize, channel: channelFilter }),
  });

  const assetsQuery = useQuery<PaymentCredentialAssetListResponse>({
    queryKey: ['payment-config-assets', selectedConfig?.id],
    queryFn: () => paymentConfigsApi.listCredentialAssets(selectedConfig!.id),
    enabled: credentialDrawerOpen && Boolean(selectedConfig?.id),
  });

  const saveMutation = useMutation({
    mutationFn: async (values: PaymentFormValues) => {
      const payload: PaymentConfigPayload = {
        channel: values.channel,
        merchant_name: values.merchant_name,
        merchant_id: values.merchant_id,
        app_id: values.app_id,
        api_key: values.api_key,
        private_key: values.private_key,
        public_key: values.public_key,
        callback_url: values.callback_url,
        is_sandbox: values.is_sandbox,
        is_active: values.is_active,
        extra_config: values.extra_config_json ? safeJsonParse(values.extra_config_json, {}) : null,
      };
      if (editingConfig) {
        return paymentConfigsApi.updatePaymentConfig(editingConfig.id, payload);
      }
      return paymentConfigsApi.createPaymentConfig(payload);
    },
    onSuccess: () => {
      setModalOpen(false);
      setEditingConfig(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['payment-configs'] });
      appMessage.success('支付配置已保存');
    },
  });

  const activateMutation = useMutation({
    mutationFn: (configId: number) => paymentConfigsApi.activatePaymentConfig(configId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['payment-configs'] });
      appMessage.success('支付配置已激活');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (configId: number) => paymentConfigsApi.deletePaymentConfig(configId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['payment-configs'] });
      appMessage.success('支付配置已删除');
    },
  });

  const uploadCredentialMutation = useMutation({
    mutationFn: async (values: CredentialUploadFormValues) => {
      if (!selectedConfig) {
        throw new Error('请先选择支付配置');
      }
      const rawText = (values.raw_text || fileContent).trim();
      if (!rawText) {
        throw new Error('请输入证书内容或选择证书文件');
      }
      const reservation = await paymentConfigsApi.reserveCredentialUpload(selectedConfig.id, {
        field_name: values.field_name,
        file_name: values.file_name,
      });
      await paymentConfigsApi.uploadReservedCredential(reservation.upload_url, rawText);
      return paymentConfigsApi.bindUploadedCredential(selectedConfig.id, {
        field_name: values.field_name,
        upload_token: reservation.upload_token,
      });
    },
    onSuccess: () => {
      setCredentialModalOpen(false);
      credentialForm.resetFields();
      setFileContent('');
      setFileList([]);
      queryClient.invalidateQueries({ queryKey: ['payment-config-assets', selectedConfig?.id] });
      queryClient.invalidateQueries({ queryKey: ['payment-configs'] });
      appMessage.success('证书资产已上传并绑定');
    },
  });

  const unbindMutation = useMutation({
    mutationFn: async ({ fieldName, deleteFile }: { fieldName: string; deleteFile: boolean }) => {
      if (!selectedConfig) {
        throw new Error('请先选择支付配置');
      }
      return paymentConfigsApi.deleteCredentialAsset(selectedConfig.id, fieldName, deleteFile);
    },
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ['payment-config-assets', selectedConfig?.id] });
      appMessage.success(variables.deleteFile ? '证书资产已解绑并删除文件' : '证书资产已解绑');
    },
  });

  const uploadProps: UploadProps = {
    accept: '.pem,.crt,.cer,.key,.txt',
    maxCount: 1,
    fileList,
    beforeUpload: async (file) => {
      const content = await file.text();
      setFileContent(content);
      setFileList([
        {
          uid: file.uid,
          name: file.name,
          status: 'done',
        },
      ]);
      credentialForm.setFieldsValue({ file_name: file.name });
      return false;
    },
    onRemove: () => {
      setFileContent('');
      setFileList([]);
      return true;
    },
  };

  const assetCollapseItems = useMemo(
    () =>
      (assetsQuery.data?.assets || []).map((asset) => ({
        key: asset.field_name,
        label: `${labelFieldName(asset.field_name)}${asset.current_object_key ? '（已绑定）' : ''}`,
        children: (
          <Space direction="vertical" style={{ width: '100%' }}>
            <Typography.Text type="secondary">当前对象：{asset.current_object_key || '未绑定'}</Typography.Text>
            <Typography.Text type="secondary">文件名：{asset.file_name || '--'}</Typography.Text>
            <Table<PaymentCredentialAssetEntry['versions'][number]>
              rowKey={(record) => `${asset.field_name}-${record.version}`}
              size="small"
              pagination={false}
              dataSource={asset.versions}
              columns={[
                { title: '版本', dataIndex: 'version', width: 80 },
                { title: '对象存储标识', dataIndex: 'object_key', ellipsis: true },
                { title: '文件名', dataIndex: 'file_name', render: (value?: string | null) => value || '--' },
                { title: '状态', dataIndex: 'is_active', render: (value: boolean) => <Tag color={value ? 'green' : 'default'}>{value ? '当前版本' : '历史版本'}</Tag> },
              ]}
            />
            <Space wrap>
              <Popconfirm title="确认仅解绑当前证书资产吗？" onConfirm={() => unbindMutation.mutate({ fieldName: asset.field_name, deleteFile: false })}>
                <Button danger type="link" loading={unbindMutation.isPending}>
                  解绑
                </Button>
              </Popconfirm>
              <Popconfirm title="确认解绑并删除对象存储中的证书文件吗？" onConfirm={() => unbindMutation.mutate({ fieldName: asset.field_name, deleteFile: true })}>
                <Button danger type="link" loading={unbindMutation.isPending}>
                  解绑并删文件
                </Button>
              </Popconfirm>
            </Space>
          </Space>
        ),
      })),
    [assetsQuery.data?.assets, unbindMutation],
  );

  const openCreateModal = () => {
    setEditingConfig(null);
    form.setFieldsValue({
      channel: 'wechat_pay',
      merchant_name: '',
      merchant_id: '',
      app_id: '',
      api_key: '',
      private_key: '',
      public_key: '',
      callback_url: '',
      is_sandbox: true,
      is_active: false,
      extra_config_json: '{\n  "gateway_base_url": ""\n}',
    });
    setModalOpen(true);
  };

  const openEditModal = (config: PaymentConfig) => {
    setEditingConfig(config);
    form.setFieldsValue({
      channel: config.channel,
      merchant_name: config.merchant_name,
      merchant_id: config.merchant_id,
      app_id: config.app_id || '',
      api_key: '',
      private_key: '',
      public_key: '',
      callback_url: config.callback_url || '',
      is_sandbox: config.is_sandbox,
      is_active: config.is_active,
      extra_config_json: JSON.stringify(config.extra_config || {}, null, 2),
    });
    setModalOpen(true);
  };

  const openCredentialDrawer = (config: PaymentConfig) => {
    setSelectedConfig(config);
    setCredentialDrawerOpen(true);
  };

  const openCredentialModal = () => {
    credentialForm.setFieldsValue({
      field_name: objectCredentialOptions[0].value,
      file_name: '',
      raw_text: '',
      delete_file_on_unbind: false,
    });
    setFileContent('');
    setFileList([]);
    setCredentialModalOpen(true);
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>支付配置</Typography.Title>
          <Typography.Paragraph type="secondary">提供微信支付/支付宝商户号、密钥、回调域名和证书对象资产管理。</Typography.Paragraph>
        </div>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreateModal}>
          新建支付配置
        </Button>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Select allowClear style={{ width: 180 }} placeholder="支付通道筛选" onChange={setChannelFilter} options={channelOptions} />
        </Space>
        <Table<PaymentConfig>
          rowKey="id"
          loading={paymentConfigsQuery.isLoading}
          dataSource={paymentConfigsQuery.data?.items || []}
          pagination={{
            current: page,
            pageSize,
            total: paymentConfigsQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            { title: '渠道', dataIndex: 'channel', render: (value: string) => (value === 'alipay' ? '支付宝' : '微信支付') },
            { title: '商户名称', dataIndex: 'merchant_name' },
            { title: '商户号', dataIndex: 'merchant_id' },
            { title: '回调地址', dataIndex: 'callback_url', render: (value) => value || '--' },
            { title: '环境', dataIndex: 'is_sandbox', render: (value: boolean) => <Tag color={value ? 'orange' : 'green'}>{value ? '沙箱' : '生产'}</Tag> },
            { title: '状态', dataIndex: 'is_active', render: (value: boolean) => <Tag color={value ? 'green' : 'default'}>{value ? '已激活' : '未激活'}</Tag> },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space wrap>
                  <Button type="link" onClick={() => openEditModal(record)}>
                    编辑
                  </Button>
                  <Button type="link" onClick={() => openCredentialDrawer(record)}>
                    证书资产
                  </Button>
                  <Button type="link" disabled={record.is_active} onClick={() => activateMutation.mutate(record.id)}>
                    激活
                  </Button>
                  <Popconfirm title="确认删除该支付配置吗？" onConfirm={() => deleteMutation.mutate(record.id)}>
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

      <Modal destroyOnHidden forceRender title={editingConfig ? '编辑支付配置' : '新建支付配置'} open={modalOpen} onCancel={() => setModalOpen(false)} onOk={() => form.submit()} confirmLoading={saveMutation.isPending} width={760}>
        <Form<PaymentFormValues> form={form} layout="vertical" onFinish={(values) => saveMutation.mutate(values)}>
          <Form.Item label="支付通道" name="channel" rules={[{ required: true, message: '请选择支付通道' }]}>
            <Select options={channelOptions} disabled={Boolean(editingConfig)} />
          </Form.Item>
          <Form.Item label="商户名称" name="merchant_name" rules={[{ required: true, message: '请输入商户名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="商户号" name="merchant_id" rules={[{ required: true, message: '请输入商户号' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="应用编号" name="app_id">
            <Input />
          </Form.Item>
          <Form.Item label="接口密钥" name="api_key">
            <Input.Password />
          </Form.Item>
          <Form.Item label="私钥" name="private_key">
            <Input.TextArea rows={4} />
          </Form.Item>
          <Form.Item label="公钥" name="public_key">
            <Input.TextArea rows={4} />
          </Form.Item>
          <Form.Item label="回调地址" name="callback_url">
            <Input placeholder="https://商城示例.cn/支付回调" />
          </Form.Item>
          <Form.Item label="扩展配置(JSON)" name="extra_config_json">
            <Input.TextArea rows={8} />
          </Form.Item>
          <Space className="full-width" size="large">
            <Form.Item label="沙箱模式" name="is_sandbox" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item label="立即激活" name="is_active" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>
        </Form>
      </Modal>

      <Drawer
        width={860}
        title={selectedConfig ? `证书资产 - ${selectedConfig.merchant_name}` : '证书资产'}
        open={credentialDrawerOpen}
        onClose={() => setCredentialDrawerOpen(false)}
        extra={
          <Button type="primary" icon={<UploadOutlined />} onClick={openCredentialModal} disabled={!selectedConfig}>
            上传并绑定证书
          </Button>
        }
      >
        <Typography.Paragraph type="secondary">
          当前流程：先预留上传，再由浏览器直传原始内容，最后完成绑定。适用于私钥、公钥以及微信、支付宝证书文件资产。
        </Typography.Paragraph>
        <Collapse items={assetCollapseItems} />
      </Drawer>

      <Modal
        destroyOnHidden
        forceRender
        title="上传并绑定证书资产"
        open={credentialModalOpen}
        onCancel={() => setCredentialModalOpen(false)}
        onOk={() => credentialForm.submit()}
        confirmLoading={uploadCredentialMutation.isPending}
        width={720}
      >
        <Form<CredentialUploadFormValues> form={credentialForm} layout="vertical" onFinish={(values) => uploadCredentialMutation.mutate(values)}>
          <Form.Item label="凭证字段" name="field_name" rules={[{ required: true, message: '请选择凭证字段' }]}>
            <Select options={objectCredentialOptions} />
          </Form.Item>
          <Form.Item label="上传文件名" name="file_name" rules={[{ required: true, message: '请输入文件名或选择文件' }]}>
            <Input placeholder="例如：支付证书文件" />
          </Form.Item>
          <Form.Item label="选择证书文件">
            <Upload {...uploadProps}>
              <Button icon={<UploadOutlined />}>选择本地文件</Button>
            </Upload>
          </Form.Item>
          <Form.Item label="或直接粘贴证书内容" name="raw_text">
            <Input.TextArea rows={10} placeholder="请粘贴证书原始内容" onChange={(event) => setFileContent(event.target.value)} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
