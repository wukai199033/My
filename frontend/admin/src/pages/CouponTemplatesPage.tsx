import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { PlusOutlined } from '@ant-design/icons';
import { Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Radio, Select, Space, Switch, Table, Tag, Typography } from 'antd';
import { couponTemplatesApi, formatCurrency, productsApi, type CouponTemplate, type CouponTemplatePayload, type CouponTemplateType } from '../api';
import { appMessage } from '../feedback';
import { flattenProductCategories } from '../productCategories';

interface CouponTemplateFormValues extends Omit<CouponTemplatePayload, 'scope_detail'> {
  scope_ids?: number[];
}

function renderCouponValue(type: CouponTemplateType, value: number | string) {
  const numericValue = Number(value);
  return type === 'rate' ? `${numericValue} 折` : formatCurrency(numericValue);
}

export default function CouponTemplatesPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [enabled, setEnabled] = useState<boolean | undefined>();
  const [editingTemplate, setEditingTemplate] = useState<CouponTemplate | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm<CouponTemplateFormValues>();

  const templatesQuery = useQuery({
    queryKey: ['coupon-templates', page, pageSize, keyword, enabled],
    queryFn: () => couponTemplatesApi.listCouponTemplates({ page, page_size: pageSize, keyword, enabled }),
  });
  const categoriesQuery = useQuery({ queryKey: ['product-categories'], queryFn: productsApi.listCategories });
  const productsQuery = useQuery({ queryKey: ['coupon-template-products'], queryFn: () => productsApi.listProducts({ page: 1, page_size: 100, sort_by: 'id', sort_order: 'desc' }) });

  const saveMutation = useMutation({
    mutationFn: async (values: CouponTemplateFormValues) => {
      const payload: CouponTemplatePayload = { ...values, scope_detail: values.goods_scope === 'all' ? null : { ids: values.scope_ids || [] } };
      return editingTemplate ? couponTemplatesApi.updateCouponTemplate(editingTemplate.id, payload) : couponTemplatesApi.createCouponTemplate(payload);
    },
    onSuccess: () => {
      appMessage.success(editingTemplate ? '优惠券模板已更新' : '优惠券模板已创建');
      setModalOpen(false);
      setEditingTemplate(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['coupon-templates'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (templateId: number) => couponTemplatesApi.deleteCouponTemplate(templateId),
    onSuccess: () => {
      appMessage.success('优惠券模板已删除');
      queryClient.invalidateQueries({ queryKey: ['coupon-templates'] });
    },
  });

  const goodsScope = Form.useWatch('goods_scope', form) || 'all';
  const categoryOptions = useMemo(
    () =>
      flattenProductCategories(categoriesQuery.data || []).map((item) => ({
        label: item.pathLabel,
        value: item.id,
      })),
    [categoriesQuery.data],
  );
  const productOptions = useMemo(
    () => (productsQuery.data?.items || []).map((item) => ({ label: item.name, value: item.id })),
    [productsQuery.data?.items],
  );

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>优惠券模板</Typography.Title>
          <Typography.Paragraph type="secondary">支持满减、折扣、直减模板配置，含商品适用范围、有效期、发行量和每人限领数量。</Typography.Paragraph>
        </div>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            setEditingTemplate(null);
            form.setFieldsValue({
              name: '',
              type: 'discount',
              value: 10,
              min_order_amount: 0,
              valid_days: 7,
              total_quantity: 0,
              per_user_limit: 1,
              goods_scope: 'all',
              scope_ids: [],
              description: '',
              enabled: true,
            });
            setModalOpen(true);
          }}
        >
          新建模板
        </Button>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search placeholder="搜索模板名称" allowClear onSearch={setKeyword} />
          <Select allowClear style={{ width: 180 }} placeholder="状态筛选" onChange={setEnabled} options={[{ label: '启用中', value: true }, { label: '已停用', value: false }]} />
        </Space>
        <Table<CouponTemplate>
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
            { title: '名称', dataIndex: 'name' },
            { title: '类型', dataIndex: 'type', render: (value: CouponTemplateType) => (value === 'discount' ? '满减券' : value === 'rate' ? '折扣券' : '直减券') },
            { title: '面额/折扣', render: (_, record) => renderCouponValue(record.type, record.value) },
            { title: '门槛', dataIndex: 'min_order_amount', render: (value: number | string) => (Number(value) > 0 ? formatCurrency(value) : '无门槛') },
            { title: '有效期', dataIndex: 'valid_days', render: (value: number) => `${value} 天` },
            { title: '发行量', render: (_, record) => (record.total_quantity === 0 ? `${record.issued_quantity} / 不限量` : `${record.issued_quantity} / ${record.total_quantity}`) },
            { title: '状态', dataIndex: 'enabled', render: (value: boolean) => <Tag color={value ? 'green' : 'default'}>{value ? '启用中' : '已停用'}</Tag> },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space wrap>
                  <Button
                    type="link"
                    onClick={() => {
                      setEditingTemplate(record);
                      form.setFieldsValue({
                        name: record.name,
                        type: record.type,
                        value: Number(record.value),
                        min_order_amount: Number(record.min_order_amount),
                        valid_days: record.valid_days,
                        total_quantity: record.total_quantity,
                        per_user_limit: record.per_user_limit,
                        goods_scope: record.goods_scope,
                        scope_ids: record.scope_detail?.ids || [],
                        description: record.description || '',
                        enabled: record.enabled,
                      });
                      setModalOpen(true);
                    }}
                  >
                    编辑
                  </Button>
                  <Popconfirm title="确认删除该模板吗？" onConfirm={() => deleteMutation.mutate(record.id)}>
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

      <Modal destroyOnHidden forceRender title={editingTemplate ? '编辑优惠券模板' : '新建优惠券模板'} open={modalOpen} onCancel={() => setModalOpen(false)} onOk={() => form.submit()} confirmLoading={saveMutation.isPending} width={760}>
        <Form<CouponTemplateFormValues> form={form} layout="vertical" onFinish={(values) => saveMutation.mutate(values)}>
          <Form.Item label="券名称" name="name" rules={[{ required: true, message: '请输入券名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="券类型" name="type" rules={[{ required: true, message: '请选择券类型' }]}>
            <Radio.Group options={[{ label: '满减', value: 'discount' }, { label: '折扣', value: 'rate' }, { label: '直减', value: 'fixed' }]} />
          </Form.Item>
          <Space className="full-width" size="middle" align="start">
            <Form.Item
              label="面额"
              name="value"
              rules={[
                { required: true, message: '请输入面额或折扣值' },
                {
                  validator: async (_, value) => {
                    const couponType = form.getFieldValue('type') as CouponTemplateType;
                    const numericValue = Number(value);
                    if (Number.isNaN(numericValue)) {
                      throw new Error('请输入有效数值');
                    }
                    if (couponType === 'rate' && (numericValue < 1 || numericValue > 99)) {
                      throw new Error('折扣券需在 1-99 之间');
                    }
                    if (couponType !== 'rate' && numericValue <= 0) {
                      throw new Error('满减和直减金额必须大于 0');
                    }
                  },
                },
              ]}
            >
              <InputNumber precision={form.getFieldValue('type') === 'rate' ? 1 : 2} style={{ width: 180 }} />
            </Form.Item>
            <Form.Item label="使用门槛" name="min_order_amount">
              <InputNumber min={0} precision={2} style={{ width: 180 }} />
            </Form.Item>
            <Form.Item label="有效期" name="valid_days" rules={[{ required: true, message: '请输入有效期' }]}>
              <InputNumber min={1} precision={0} style={{ width: 180 }} />
            </Form.Item>
          </Space>
          <Space className="full-width" size="middle" align="start">
            <Form.Item label="发行总量" name="total_quantity" rules={[{ required: true, message: '请输入发行总量' }]}>
              <InputNumber min={0} precision={0} style={{ width: 180 }} />
            </Form.Item>
            <Form.Item label="每人限领" name="per_user_limit" rules={[{ required: true, message: '请输入每人限领数量' }]}>
              <InputNumber min={1} precision={0} style={{ width: 180 }} />
            </Form.Item>
            <Form.Item label="启用状态" name="enabled" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>
          <Form.Item label="适用商品" name="goods_scope" rules={[{ required: true, message: '请选择适用商品范围' }]}>
            <Radio.Group
              options={[{ label: '全部商品', value: 'all' }, { label: '指定分类', value: 'category' }, { label: '指定商品', value: 'products' }]}
              onChange={() => form.setFieldValue('scope_ids', [])}
            />
          </Form.Item>
          {goodsScope === 'category' ? (
            <Form.Item label="指定分类" name="scope_ids" preserve={false} rules={[{ required: true, message: '请选择分类' }]}>
              <Select mode="multiple" showSearch optionFilterProp="label" options={categoryOptions} placeholder="请选择分类" />
            </Form.Item>
          ) : null}
          {goodsScope === 'products' ? (
            <Form.Item label="指定商品" name="scope_ids" preserve={false} rules={[{ required: true, message: '请选择商品' }]}>
              <Select mode="multiple" showSearch optionFilterProp="label" options={productOptions} placeholder="请选择商品" />
            </Form.Item>
          ) : null}
          <Form.Item label="使用说明" name="description">
            <Input.TextArea rows={4} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
