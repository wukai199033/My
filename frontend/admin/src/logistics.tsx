import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert,
  Button,
  Card,
  Cascader,
  Form,
  Input,
  InputNumber,
  Modal,
  Popconfirm,
  Radio,
  Select,
  Space,
  Switch,
  Table,
  Tag,
  Typography,
} from 'antd';
import type {
  FreightRule,
  FreightTemplate,
  FreightTemplatePayload,
  LogisticsApiConfig,
  LogisticsCompany,
  LogisticsCompanyPayload,
  RegionNode,
  ShipAddress,
  ShipAddressPayload,
} from './api';
import { logisticsApi } from './api';
import { buildRegionCodeOptions, findRegionCodesByNames, findRegionNamesByCodes, REGION_OPTIONS, type BackendRegionNode, type RegionPath } from './regions';

interface AddressFormValues extends ShipAddressPayload {
  region_path: RegionPath;
}

interface FreightRuleFormValue {
  regions: RegionPath[];
  first_piece?: number;
  first_price?: number;
  extra_piece?: number;
  extra_price?: number;
}

interface FreightTemplateFormValues {
  name: string;
  billing_type: 'by_piece' | 'by_weight';
  is_default: boolean;
  free_shipping_enabled: boolean;
  free_shipping_regions?: RegionPath[];
  free_shipping_condition?: string;
  regional_rules: FreightRuleFormValue[];
}

interface PreviewRow {
  key: string;
  regions: string;
  first: number | string;
  first_price: number | string;
  extra: number | string;
  extra_price: number | string;
  free_shipping: boolean;
  condition: string;
}

interface LogisticsApiConfigFormValues {
  provider: 'kdniao' | 'cainiao' | 'mock';
  merchant_id?: string;
  api_key?: string;
  api_secret?: string;
  callback_url?: string;
  enabled: boolean;
  shipment_endpoint?: string;
  sandbox_mode?: boolean;
}

function normalizeProvinceRegions(regions?: RegionPath[]) {
  if (!regions?.length) {
    return [];
  }
  return Array.from(new Set(regions.map((item) => item[0]).filter(Boolean)));
}

function toRegionPaths(regions?: string[] | null) {
  return (regions || []).map((item) => [item]);
}

export function formatShipAddressLabel(address?: { contact: string; phone: string; province?: string | null; city?: string | null; district?: string | null; detail: string } | null) {
  if (!address) {
    return '';
  }
  return `${address.contact} ${address.phone} / ${address.province || ''}${address.city || ''}${address.district || ''}${address.detail}`;
}

function buildAddressFormValues(address?: ShipAddress | null, regions: BackendRegionNode[] = []): AddressFormValues {
  const regionPath =
    address?.province_code && address.city_code && address.district_code
      ? [address.province_code, address.city_code, address.district_code]
      : findRegionCodesByNames(regions, [address?.province || '', address?.city || '', address?.district || '']);
  return {
    contact: address?.contact || '',
    phone: address?.phone || '',
    province_code: address?.province_code || regionPath[0] || '',
    city_code: address?.city_code || regionPath[1] || '',
    district_code: address?.district_code || regionPath[2] || '',
    province: address?.province || '',
    city: address?.city || '',
    district: address?.district || '',
    detail: address?.detail || '',
    is_default: address?.is_default ?? false,
    region_path: regionPath,
  };
}

function buildTemplateFormValues(template?: FreightTemplate | null): FreightTemplateFormValues {
  const freeRule = template?.rules.find((item) => item.free_shipping);
  const regionalRules = (template?.rules || []).filter((item) => !item.free_shipping);
  return {
    name: template?.name || '',
    billing_type: template?.billing_type || 'by_piece',
    is_default: template?.is_default ?? false,
    free_shipping_enabled: Boolean(freeRule),
    free_shipping_regions: toRegionPaths(freeRule?.regions),
    free_shipping_condition: freeRule?.condition || '',
    regional_rules: regionalRules.length
      ? regionalRules.map((item) => ({
          regions: toRegionPaths(item.regions),
          first_piece: item.first_piece ? Number(item.first_piece) : 1,
          first_price: item.first_price ? Number(item.first_price) : 0,
          extra_piece: item.extra_piece ? Number(item.extra_piece) : 1,
          extra_price: item.extra_price ? Number(item.extra_price) : 0,
        }))
      : [{ regions: [], first_piece: 1, first_price: 8, extra_piece: 1, extra_price: 2 }],
  };
}

function buildTemplatePayload(values: FreightTemplateFormValues): FreightTemplatePayload {
  const rules: FreightRule[] = values.regional_rules
    .filter((item) => item.regions?.length)
    .map((item) => ({
      regions: normalizeProvinceRegions(item.regions),
      first_piece: item.first_piece ?? 1,
      first_price: item.first_price ?? 0,
      extra_piece: item.extra_piece ?? 1,
      extra_price: item.extra_price ?? 0,
      free_shipping: false,
    }));
  if (values.free_shipping_enabled) {
    rules.push({
      regions: normalizeProvinceRegions(values.free_shipping_regions).length ? normalizeProvinceRegions(values.free_shipping_regions) : ['默认'],
      free_shipping: true,
      condition: values.free_shipping_condition || '包邮',
    });
  }
  return {
    name: values.name,
    billing_type: values.billing_type,
    is_default: values.is_default,
    rules,
  };
}

function buildLogisticsApiConfigFormValues(config?: LogisticsApiConfig | null): LogisticsApiConfigFormValues {
  return {
    provider: config?.provider || 'kdniao',
    merchant_id: config?.merchant_id || '',
    api_key: config?.api_key || '',
    api_secret: config?.api_secret || '',
    callback_url: config?.callback_url || '',
    enabled: config?.enabled ?? false,
    shipment_endpoint: typeof config?.extra_config?.shipment_endpoint === 'string' ? config.extra_config.shipment_endpoint : '',
    sandbox_mode: Boolean(config?.extra_config?.sandbox_mode),
  };
}

export function LogisticsApiSettingsPage() {
  const queryClient = useQueryClient();
  const [provider, setProvider] = useState<'kdniao' | 'cainiao' | 'mock'>('kdniao');
  const [form] = Form.useForm<LogisticsApiConfigFormValues>();

  const configQuery = useQuery({
    queryKey: ['logistics-api-config', provider],
    queryFn: () => logisticsApi.getApiConfig(provider),
  });

  const saveMutation = useMutation({
    mutationFn: async (values: LogisticsApiConfigFormValues) =>
      logisticsApi.updateApiConfig({
        provider: values.provider,
        merchant_id: values.merchant_id || null,
        api_key: values.api_key || null,
        api_secret: values.api_secret || null,
        callback_url: values.callback_url || null,
        enabled: values.enabled,
        extra_config: {
          shipment_endpoint: values.shipment_endpoint || null,
          sandbox_mode: Boolean(values.sandbox_mode),
        },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['logistics-api-config'] });
    },
  });

  useEffect(() => {
    form.setFieldsValue(buildLogisticsApiConfigFormValues(configQuery.data));
  }, [configQuery.data, form]);

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>物流 API 配置</Typography.Title>
          <Typography.Paragraph type="secondary">管理自动获取运单号、电子面单打印与物流轨迹推送所需的第三方服务商凭证。</Typography.Paragraph>
        </div>
      </div>
      <Card>
        <Alert
          showIcon
          type="info"
          className="form-tip"
          message="当前已提供快递鸟 / 菜鸟 / 模拟模式的统一配置入口；若未填写真实接口地址，系统会自动回退模拟运单号与本地面单模板。"
        />
        <Form<LogisticsApiConfigFormValues>
          layout="vertical"
          form={form}
          initialValues={buildLogisticsApiConfigFormValues()}
          onFinish={(values) => saveMutation.mutate(values)}
        >
          <Space className="full-width" size="middle" align="start">
            <Form.Item className="flex-1" label="物流服务商" name="provider" rules={[{ required: true, message: '请选择物流服务商' }]}>
              <Select
                options={[
                  { label: '快递鸟', value: 'kdniao' },
                  { label: '菜鸟', value: 'cainiao' },
                  { label: '模拟模式', value: 'mock' },
                ]}
                onChange={(value) => setProvider(value)}
              />
            </Form.Item>
            <Form.Item label="启用该配置" name="enabled" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>
          <Space className="full-width" size="middle" align="start">
            <Form.Item className="flex-1" label="商户号" name="merchant_id">
              <Input placeholder="请输入 merchant_id" />
            </Form.Item>
            <Form.Item className="flex-1" label="API Key" name="api_key">
              <Input placeholder="请输入 API Key" />
            </Form.Item>
          </Space>
          <Form.Item label="API Secret" name="api_secret">
            <Input.TextArea rows={3} placeholder="请输入 API Secret / App Secret" />
          </Form.Item>
          <Form.Item label="物流轨迹回调地址" name="callback_url">
            <Input placeholder="如：https://example.com/api/logistics/callbacks/tracking" />
          </Form.Item>
          <Form.Item label="运单获取接口地址" name="shipment_endpoint">
            <Input placeholder="留空则回退模拟运单号，例如：https://sandbox.example.com/shipments" />
          </Form.Item>
          <Form.Item label="沙箱模式" name="sandbox_mode" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Space>
            <Button type="primary" loading={saveMutation.isPending} onClick={() => form.submit()}>
              保存配置
            </Button>
            <Button onClick={() => form.setFieldsValue(buildLogisticsApiConfigFormValues(configQuery.data))}>
              重置
            </Button>
          </Space>
        </Form>
      </Card>
    </div>
  );
}

export function LogisticsCompaniesPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [enabledFilter, setEnabledFilter] = useState<boolean | undefined>();
  const [editingCompany, setEditingCompany] = useState<LogisticsCompany | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm<LogisticsCompanyPayload>();

  const companiesQuery = useQuery({
    queryKey: ['logistics-companies', page, pageSize, keyword, enabledFilter],
    queryFn: () => logisticsApi.listCompanies({ page, page_size: pageSize, keyword, enabled: enabledFilter }),
  });

  const saveMutation = useMutation({
    mutationFn: async (payload: LogisticsCompanyPayload) =>
      editingCompany ? logisticsApi.updateCompany(editingCompany.id, payload) : logisticsApi.createCompany(payload),
    onSuccess: () => {
      setModalOpen(false);
      setEditingCompany(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['logistics-companies'] });
      queryClient.invalidateQueries({ queryKey: ['enabled-logistics-companies'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (companyId: number) => logisticsApi.deleteCompany(companyId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['logistics-companies'] });
      queryClient.invalidateQueries({ queryKey: ['enabled-logistics-companies'] });
    },
  });

  const openCreateModal = () => {
    setEditingCompany(null);
    form.setFieldsValue({ name: '', code: '', phone: '', enabled: true });
    setModalOpen(true);
  };

  const openEditModal = (company: LogisticsCompany) => {
    setEditingCompany(company);
    form.setFieldsValue({
      name: company.name,
      code: company.code,
      phone: company.phone || '',
      enabled: company.enabled,
    });
    setModalOpen(true);
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>物流公司管理</Typography.Title>
          <Typography.Paragraph type="secondary">维护可用于订单发货的物流公司，支持搜索、分页和启停控制。</Typography.Paragraph>
        </div>
        <Button type="primary" onClick={openCreateModal}>
          新增物流公司
        </Button>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search placeholder="搜索快递名称 / 编码 / 电话" allowClear onSearch={(value) => setKeyword(value)} />
          <Select
            allowClear
            placeholder="启用状态"
            style={{ width: 180 }}
            onChange={setEnabledFilter}
            options={[
              { label: '已启用', value: true },
              { label: '已停用', value: false },
            ]}
          />
        </Space>
        <Table<LogisticsCompany>
          rowKey="id"
          loading={companiesQuery.isLoading}
          dataSource={companiesQuery.data?.items || []}
          pagination={{
            current: page,
            pageSize,
            total: companiesQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            { title: '快递名称', dataIndex: 'name' },
            { title: '快递编码', dataIndex: 'code' },
            { title: '客服电话', dataIndex: 'phone', render: (value) => value || '--' },
            { title: '状态', dataIndex: 'enabled', render: (value: boolean) => <Tag color={value ? 'green' : 'default'}>{value ? '启用中' : '已停用'}</Tag> },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space>
                  <Button type="link" onClick={() => openEditModal(record)}>
                    编辑
                  </Button>
                  <Popconfirm title="确认删除该物流公司吗？" onConfirm={() => deleteMutation.mutate(record.id)}>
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
      <Modal
        destroyOnHidden
        forceRender
        title={editingCompany ? '编辑物流公司' : '新增物流公司'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={saveMutation.isPending}
      >
        <Form<LogisticsCompanyPayload> layout="vertical" form={form} onFinish={(values) => saveMutation.mutate(values)}>
          <Form.Item label="快递名称" name="name" rules={[{ required: true, message: '请输入快递名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="快递编码" name="code" rules={[{ required: true, message: '请输入快递编码' }]}>
            <Input disabled={Boolean(editingCompany)} />
          </Form.Item>
          <Form.Item label="客服电话" name="phone">
            <Input />
          </Form.Item>
          <Form.Item label="是否启用" name="enabled" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}

export function ShipAddressesPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [editingAddress, setEditingAddress] = useState<ShipAddress | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm<AddressFormValues>();

  const addressesQuery = useQuery({
    queryKey: ['ship-addresses', page, pageSize, keyword],
    queryFn: () => logisticsApi.listShipAddresses({ page, page_size: pageSize, keyword }),
  });

  const regionTreeQuery = useQuery({
    queryKey: ['region-tree'],
    queryFn: () => logisticsApi.listRegions(),
    staleTime: 24 * 60 * 60 * 1000,
  });

  const shipRegionOptions = useMemo(() => buildRegionCodeOptions((regionTreeQuery.data as RegionNode[] | undefined) || []), [regionTreeQuery.data]);

  const saveMutation = useMutation({
    mutationFn: async (values: AddressFormValues) => {
      const regionNames = findRegionNamesByCodes((regionTreeQuery.data as RegionNode[] | undefined) || [], values.region_path);
      const payload: ShipAddressPayload = {
        contact: values.contact,
        phone: values.phone,
        province_code: values.region_path?.[0] || '',
        city_code: values.region_path?.[1] || '',
        district_code: values.region_path?.[2] || '',
        province: regionNames[0] || '',
        city: regionNames[1] || '',
        district: regionNames[2] || '',
        detail: values.detail,
        is_default: values.is_default,
      };
      return editingAddress ? logisticsApi.updateShipAddress(editingAddress.id, payload) : logisticsApi.createShipAddress(payload);
    },
    onSuccess: () => {
      setModalOpen(false);
      setEditingAddress(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['ship-addresses'] });
      queryClient.invalidateQueries({ queryKey: ['ship-address-options'] });
    },
  });

  const defaultMutation = useMutation({
    mutationFn: (addressId: number) => logisticsApi.setDefaultShipAddress(addressId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['ship-addresses'] });
      queryClient.invalidateQueries({ queryKey: ['ship-address-options'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (addressId: number) => logisticsApi.deleteShipAddress(addressId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['ship-addresses'] });
      queryClient.invalidateQueries({ queryKey: ['ship-address-options'] });
    },
  });

  useEffect(() => {
    if (!modalOpen || !regionTreeQuery.data) {
      return;
    }
    form.setFieldsValue(buildAddressFormValues(editingAddress, regionTreeQuery.data));
  }, [editingAddress, form, modalOpen, regionTreeQuery.data]);

  const openCreateModal = () => {
    setEditingAddress(null);
    form.setFieldsValue(buildAddressFormValues(undefined, (regionTreeQuery.data as RegionNode[] | undefined) || []));
    setModalOpen(true);
  };

  const openEditModal = (address: ShipAddress) => {
    setEditingAddress(address);
    form.setFieldsValue(buildAddressFormValues(address, (regionTreeQuery.data as RegionNode[] | undefined) || []));
    setModalOpen(true);
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>发货地址管理</Typography.Title>
          <Typography.Paragraph type="secondary">统一维护仓库或门店发货地址，支持默认地址切换与订单发货联动。</Typography.Paragraph>
        </div>
        <Button type="primary" onClick={openCreateModal}>
          新增发货地址
        </Button>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search placeholder="搜索联系人 / 电话 / 地址" allowClear onSearch={setKeyword} />
        </Space>
        <Table<ShipAddress>
          rowKey="id"
          loading={addressesQuery.isLoading}
          dataSource={addressesQuery.data?.items || []}
          pagination={{
            current: page,
            pageSize,
            total: addressesQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            { title: '联系人', dataIndex: 'contact' },
            { title: '联系电话', dataIndex: 'phone' },
            { title: '发货地址', render: (_, record) => `${record.province}${record.city}${record.district}${record.detail}` },
            { title: '默认地址', dataIndex: 'is_default', render: (value: boolean) => (value ? <Tag color="green">默认</Tag> : '--') },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space wrap>
                  <Button type="link" disabled={record.is_default} onClick={() => defaultMutation.mutate(record.id)}>
                    设为默认
                  </Button>
                  <Button type="link" onClick={() => openEditModal(record)}>
                    编辑
                  </Button>
                  <Popconfirm title="确认删除该发货地址吗？" onConfirm={() => deleteMutation.mutate(record.id)}>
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
      <Modal
        destroyOnHidden
        width={640}
        forceRender
        title={editingAddress ? '编辑发货地址' : '新增发货地址'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={saveMutation.isPending}
      >
        <Form<AddressFormValues> layout="vertical" form={form} onFinish={(values) => saveMutation.mutate(values)}>
          <Space className="full-width" size="middle" align="start">
            <Form.Item className="flex-1" label="联系人" name="contact" rules={[{ required: true, message: '请输入联系人' }]}>
              <Input />
            </Form.Item>
            <Form.Item className="flex-1" label="联系电话" name="phone" rules={[{ required: true, message: '请输入联系电话' }]}>
              <Input />
            </Form.Item>
          </Space>
          <Form.Item label="省市区" name="region_path" rules={[{ required: true, message: '请选择省市区' }]}>
            <Cascader options={shipRegionOptions} placeholder="请选择省市区" showSearch loading={regionTreeQuery.isLoading} />
          </Form.Item>
          <Form.Item label="详细地址" name="detail" rules={[{ required: true, message: '请输入详细地址' }]}>
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item label="设为默认地址" name="is_default" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}

export function FreightTemplatesPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [editingTemplate, setEditingTemplate] = useState<FreightTemplate | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm<FreightTemplateFormValues>();
  const watchedRegionalRules = Form.useWatch('regional_rules', form);
  const watchedBillingType = Form.useWatch('billing_type', form) || 'by_piece';
  const watchedFreeShippingEnabled = Form.useWatch('free_shipping_enabled', form);
  const watchedFreeShippingRegions = Form.useWatch('free_shipping_regions', form);
  const watchedFreeShippingCondition = Form.useWatch('free_shipping_condition', form);

  const templatesQuery = useQuery({
    queryKey: ['freight-templates', page, pageSize, keyword],
    queryFn: () => logisticsApi.listFreightTemplates({ page, page_size: pageSize, keyword }),
  });

  const saveMutation = useMutation({
    mutationFn: async (values: FreightTemplateFormValues) => {
      const payload = buildTemplatePayload(values);
      return editingTemplate ? logisticsApi.updateFreightTemplate(editingTemplate.id, payload) : logisticsApi.createFreightTemplate(payload);
    },
    onSuccess: () => {
      setModalOpen(false);
      setEditingTemplate(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['freight-templates'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (templateId: number) => logisticsApi.deleteFreightTemplate(templateId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['freight-templates'] }),
  });

  const previewRows = useMemo(() => {
    const regionalRules = watchedRegionalRules || [];
    const freeShippingRegions = watchedFreeShippingRegions || [];
    const rows: PreviewRow[] = regionalRules
      .filter((item) => item?.regions?.length)
      .map((item, index) => ({
        key: `rule-${index}`,
        regions: normalizeProvinceRegions(item.regions).join('、'),
        first: item.first_piece || 1,
        first_price: item.first_price || 0,
        extra: item.extra_piece || 1,
        extra_price: item.extra_price || 0,
        free_shipping: false,
        condition: '',
      }));
    if (watchedFreeShippingEnabled) {
      rows.push({
        key: 'free-rule',
        regions: normalizeProvinceRegions(freeShippingRegions).join('、') || '默认',
        first: '--',
        first_price: '--',
        extra: '--',
        extra_price: '--',
        free_shipping: true,
        condition: watchedFreeShippingCondition || '包邮',
      });
    }
    return rows;
  }, [watchedFreeShippingCondition, watchedFreeShippingEnabled, watchedFreeShippingRegions, watchedRegionalRules]);

  const openCreateModal = () => {
    setEditingTemplate(null);
    form.setFieldsValue(buildTemplateFormValues());
    setModalOpen(true);
  };

  const openEditModal = (template: FreightTemplate) => {
    setEditingTemplate(template);
    form.setFieldsValue(buildTemplateFormValues(template));
    setModalOpen(true);
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>运费模板管理</Typography.Title>
          <Typography.Paragraph type="secondary">支持包邮规则、分区域计费规则和规则预览，保存时会整理为后端所需的 `rules` JSON。</Typography.Paragraph>
        </div>
        <Button type="primary" onClick={openCreateModal}>
          新增运费模板
        </Button>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search placeholder="搜索模板名称" allowClear onSearch={setKeyword} />
        </Space>
        <Table<FreightTemplate>
          rowKey="id"
          loading={templatesQuery.isLoading}
          dataSource={templatesQuery.data?.items || []}
          pagination={{
            current: page,
            pageSize,
            total: templatesQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            { title: '模板名称', dataIndex: 'name' },
            { title: '计费方式', dataIndex: 'billing_type', render: (value: string) => (value === 'by_weight' ? '按重量' : '按件') },
            { title: '规则数', render: (_, record) => record.rules.length },
            { title: '默认模板', dataIndex: 'is_default', render: (value: boolean) => (value ? <Tag color="green">默认</Tag> : '--') },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space>
                  <Button type="link" onClick={() => openEditModal(record)}>
                    编辑
                  </Button>
                  <Popconfirm title="确认删除该运费模板吗？" onConfirm={() => deleteMutation.mutate(record.id)}>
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
      <Modal
        destroyOnHidden
        width={980}
        forceRender
        title={editingTemplate ? '编辑运费模板' : '新增运费模板'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={saveMutation.isPending}
      >
        <Alert
          showIcon
          type="info"
          className="form-tip"
          message="当前版本的运费规则以省级名称入库；省市区多选会自动折叠为所选省份，兼顾交互体验与后端计算稳定性。"
        />
        <Form<FreightTemplateFormValues> layout="vertical" form={form} onFinish={(values) => saveMutation.mutate(values)}>
          <Space className="full-width" size="middle" align="start">
            <Form.Item className="flex-1" label="模板名称" name="name" rules={[{ required: true, message: '请输入模板名称' }]}>
              <Input />
            </Form.Item>
            <Form.Item label="默认模板" name="is_default" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>
          <Form.Item label="计费方式" name="billing_type" rules={[{ required: true, message: '请选择计费方式' }]}>
            <Radio.Group
              options={[
                { label: '按件', value: 'by_piece' },
                { label: '按重量', value: 'by_weight' },
              ]}
            />
          </Form.Item>
          <Card size="small" title="包邮规则">
            <Space direction="vertical" className="full-width">
              <Form.Item label="启用包邮规则" name="free_shipping_enabled" valuePropName="checked">
                <Switch />
              </Form.Item>
              {watchedFreeShippingEnabled ? (
                <>
                  <Form.Item label="包邮区域" name="free_shipping_regions">
                    <Cascader multiple maxTagCount="responsive" options={REGION_OPTIONS} placeholder="选择包邮区域" showSearch />
                  </Form.Item>
                  <Form.Item label="包邮条件" name="free_shipping_condition">
                    <Input placeholder="如：满99元包邮" />
                  </Form.Item>
                </>
              ) : null}
            </Space>
          </Card>
          <Card size="small" title="区域运费规则" className="freight-rule-card">
            <Form.List name="regional_rules">
              {(fields, { add, remove }) => (
                <Space direction="vertical" className="full-width">
                  {fields.map((field, index) => (
                    <Card
                      size="small"
                      key={field.key}
                      title={`规则 ${index + 1}`}
                      extra={
                        fields.length > 1 ? (
                          <Button type="link" danger onClick={() => remove(field.name)}>
                            删除规则
                          </Button>
                        ) : null
                      }
                    >
                      <Form.Item
                        label="区域范围"
                        name={[field.name, 'regions']}
                        rules={[{ required: true, message: '请选择区域' }]}
                      >
                        <Cascader multiple maxTagCount="responsive" options={REGION_OPTIONS} placeholder="选择省市区" showSearch />
                      </Form.Item>
                      <Space className="full-width freight-number-grid" size="middle" align="start">
                        <Form.Item className="flex-1" label={watchedBillingType === 'by_weight' ? '首重' : '首件'} name={[field.name, 'first_piece']} rules={[{ required: true, message: '请输入首件/首重' }]}>
                          <InputNumber min={0.01} precision={2} style={{ width: '100%' }} />
                        </Form.Item>
                        <Form.Item className="flex-1" label="首费" name={[field.name, 'first_price']} rules={[{ required: true, message: '请输入首费' }]}>
                          <InputNumber min={0} precision={2} style={{ width: '100%' }} />
                        </Form.Item>
                        <Form.Item className="flex-1" label={watchedBillingType === 'by_weight' ? '续重' : '续件'} name={[field.name, 'extra_piece']} rules={[{ required: true, message: '请输入续件/续重' }]}>
                          <InputNumber min={0.01} precision={2} style={{ width: '100%' }} />
                        </Form.Item>
                        <Form.Item className="flex-1" label="续费" name={[field.name, 'extra_price']} rules={[{ required: true, message: '请输入续费' }]}>
                          <InputNumber min={0} precision={2} style={{ width: '100%' }} />
                        </Form.Item>
                      </Space>
                    </Card>
                  ))}
                  <Button onClick={() => add({ regions: [], first_piece: 1, first_price: 8, extra_piece: 1, extra_price: 2 })}>新增一条区域规则</Button>
                </Space>
              )}
            </Form.List>
          </Card>
          <Card size="small" title="规则预览">
            <Table
              rowKey="key"
              pagination={false}
              size="small"
              dataSource={previewRows}
              columns={[
                { title: '区域', dataIndex: 'regions' },
                { title: watchedBillingType === 'by_weight' ? '首重' : '首件', dataIndex: 'first' },
                { title: '首费', dataIndex: 'first_price' },
                { title: watchedBillingType === 'by_weight' ? '续重' : '续件', dataIndex: 'extra' },
                { title: '续费', dataIndex: 'extra_price' },
                { title: '包邮', dataIndex: 'free_shipping', render: (value: boolean) => (value ? '是' : '否') },
                { title: '条件', dataIndex: 'condition', render: (value) => value || '--' },
              ]}
              locale={{ emptyText: '请先配置区域规则' }}
            />
          </Card>
        </Form>
      </Modal>
    </div>
  );
}
