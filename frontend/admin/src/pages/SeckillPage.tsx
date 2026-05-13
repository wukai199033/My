import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import dayjs, { type Dayjs } from 'dayjs';
import { PlusOutlined } from '@ant-design/icons';
import { Button, Card, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Switch, Table, Tag, Typography } from 'antd';
import { formatCurrency, productsApi, seckillApi, type ProductSku, type Seckill, type SeckillPayload } from '../api';
import { appMessage } from '../feedback';

interface SeckillFormValues {
  product_id: number;
  sku_id: number;
  seckill_price: number;
  stock: number;
  limit_per_user: number;
  time_range: [Dayjs, Dayjs];
  enabled: boolean;
}

export default function SeckillPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [enabled, setEnabled] = useState<boolean | undefined>();
  const [editingSeckill, setEditingSeckill] = useState<Seckill | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm<SeckillFormValues>();
  const selectedProductId = Form.useWatch('product_id', form);

  const productsQuery = useQuery({ queryKey: ['seckill-products'], queryFn: () => productsApi.listProducts({ page: 1, page_size: 100, sort_by: 'id', sort_order: 'desc' }) });
  const productDetailQuery = useQuery({
    queryKey: ['seckill-product-detail', selectedProductId],
    queryFn: () => productsApi.getProduct(selectedProductId as number),
    enabled: Boolean(selectedProductId),
  });
  const seckillQuery = useQuery({ queryKey: ['seckill-admin', page, pageSize, keyword, enabled], queryFn: () => seckillApi.listSeckills({ page, page_size: pageSize, keyword, enabled }) });

  const productOptions = useMemo(
    () =>
      (productsQuery.data?.items || []).map((item) => ({
        label: `${item.name} (${formatCurrency(item.price)})`,
        value: item.id,
      })),
    [productsQuery.data?.items],
  );
  const skuById = useMemo(
    () =>
      new Map(
        (productDetailQuery.data?.skus || []).map((sku: ProductSku) => [
          sku.id,
          { price: Number(sku.price), stock: sku.stock },
        ]),
      ),
    [productDetailQuery.data?.skus],
  );
  const skuOptions = useMemo(
    () =>
      (productDetailQuery.data?.skus || []).map((sku: ProductSku) => ({
        label: `${sku.title || '默认规格'} / ${formatCurrency(sku.price)} / 库存 ${sku.stock}`,
        value: sku.id,
      })),
    [productDetailQuery.data?.skus],
  );

  const saveMutation = useMutation({
    mutationFn: async (values: SeckillFormValues) => {
      const selectedSku = skuById.get(values.sku_id);
      if (selectedSku && values.seckill_price > selectedSku.price) {
        throw new Error('秒杀价不能高于规格原价');
      }
      const payload: SeckillPayload = {
        product_id: values.product_id,
        sku_id: values.sku_id,
        seckill_price: values.seckill_price,
        stock: values.stock,
        limit_per_user: values.limit_per_user,
        start_time: values.time_range[0].toISOString(),
        end_time: values.time_range[1].toISOString(),
        enabled: values.enabled,
      };
      return editingSeckill ? seckillApi.updateSeckill(editingSeckill.id, payload) : seckillApi.createSeckill(payload);
    },
    onSuccess: () => {
      appMessage.success(editingSeckill ? '秒杀活动已更新' : '秒杀活动已创建');
      setModalOpen(false);
      setEditingSeckill(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['seckill-admin'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (seckillId: number) => seckillApi.deleteSeckill(seckillId),
    onSuccess: () => {
      appMessage.success('秒杀活动已删除');
      queryClient.invalidateQueries({ queryKey: ['seckill-admin'] });
    },
  });

  const finishMutation = useMutation({
    mutationFn: (seckillId: number) => seckillApi.finishSeckill(seckillId),
    onSuccess: () => {
      appMessage.success('秒杀活动已结束');
      queryClient.invalidateQueries({ queryKey: ['seckill-admin'] });
    },
  });

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>秒杀管理</Typography.Title>
          <Typography.Paragraph type="secondary">配置秒杀商品、库存、每人限购数量与时间范围，后端已接入原子库存扣减与秒杀独立下单接口。</Typography.Paragraph>
        </div>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            setEditingSeckill(null);
            form.setFieldsValue({
              product_id: undefined,
              sku_id: undefined,
              seckill_price: 0,
              stock: 0,
              limit_per_user: 1,
              time_range: [dayjs().add(1, 'hour'), dayjs().add(1, 'day')],
              enabled: true,
            });
            setModalOpen(true);
          }}
        >
          新建秒杀
        </Button>
      </div>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search placeholder="搜索商品名称" allowClear onSearch={setKeyword} />
          <Select allowClear style={{ width: 180 }} placeholder="状态筛选" onChange={setEnabled} options={[{ label: '启用中', value: true }, { label: '已停用', value: false }]} />
        </Space>
        <Table<Seckill>
          rowKey="id"
          loading={seckillQuery.isLoading}
          dataSource={seckillQuery.data?.items || []}
          pagination={{
            current: page,
            pageSize,
            total: seckillQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            { title: '商品名称', dataIndex: 'product_name' },
            { title: '规格编码', dataIndex: 'sku_code', render: (value: string, record) => `${value} / ${record.sku_specs?.map((item) => item.spec_value).join(' / ') || '默认规格'}` },
            { title: '秒杀价', dataIndex: 'seckill_price', render: (value: number | string) => formatCurrency(value) },
            { title: '库存', render: (_, record) => `${record.available_stock} / ${record.stock}` },
            { title: '已售', dataIndex: 'sold' },
            { title: '时间范围', render: (_, record) => `${dayjs(record.start_time).format('YYYY-MM-DD HH:mm')} - ${dayjs(record.end_time).format('YYYY-MM-DD HH:mm')}` },
            {
              title: '状态',
              dataIndex: 'status',
              render: (value: string) => (
                <Tag color={value === 'ongoing' ? 'red' : value === 'upcoming' ? 'blue' : 'default'}>
                  {value === 'ongoing' ? '进行中' : value === 'upcoming' ? '即将开始' : '已结束'}
                </Tag>
              ),
            },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space wrap>
                  <Button
                    type="link"
                    onClick={() => {
                      setEditingSeckill(record);
                      form.setFieldsValue({
                        product_id: record.product_id,
                        sku_id: record.sku_id,
                        seckill_price: Number(record.seckill_price),
                        stock: record.stock,
                        limit_per_user: record.limit_per_user,
                        time_range: [dayjs(record.start_time), dayjs(record.end_time)],
                        enabled: record.enabled,
                      });
                      setModalOpen(true);
                    }}
                  >
                    编辑
                  </Button>
                  <Button type="link" disabled={record.status === 'ended'} onClick={() => finishMutation.mutate(record.id)}>
                    手动结束
                  </Button>
                  <Popconfirm title="确认删除该秒杀活动吗？" onConfirm={() => deleteMutation.mutate(record.id)}>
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

      <Modal destroyOnHidden forceRender title={editingSeckill ? '编辑秒杀活动' : '新建秒杀活动'} open={modalOpen} onCancel={() => setModalOpen(false)} onOk={() => form.submit()} confirmLoading={saveMutation.isPending} width={720}>
        <Form<SeckillFormValues> form={form} layout="vertical" onFinish={(values) => saveMutation.mutate(values)}>
          <Form.Item label="秒杀商品" name="product_id" rules={[{ required: true, message: '请选择商品' }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={productOptions}
              placeholder="请选择商品"
              onChange={() => form.setFieldValue('sku_id', undefined)}
            />
          </Form.Item>
          <Form.Item label="秒杀规格" name="sku_id" rules={[{ required: true, message: '请选择规格' }]}>
            <Select showSearch optionFilterProp="label" options={skuOptions} placeholder="请先选择商品后再选择规格" />
          </Form.Item>
          <Space className="full-width" size="middle" align="start">
            <Form.Item
              label="秒杀价"
              name="seckill_price"
              rules={[
                { required: true, message: '请输入秒杀价' },
                {
                  validator: async (_, value) => {
                    const selectedSku = skuById.get(form.getFieldValue('sku_id'));
                    if (selectedSku && Number(value) > selectedSku.price) {
                        throw new Error('秒杀价不能高于规格原价');
                    }
                  },
                },
              ]}
            >
              <InputNumber min={0.01} precision={2} style={{ width: 180 }} />
            </Form.Item>
            <Form.Item
              label="秒杀库存"
              name="stock"
              rules={[
                { required: true, message: '请输入秒杀库存' },
                {
                  validator: async (_, value) => {
                    const selectedSku = skuById.get(form.getFieldValue('sku_id'));
                    if (selectedSku && Number(value) > selectedSku.stock) {
                      throw new Error('秒杀库存不能高于当前规格可用库存');
                    }
                  },
                },
              ]}
            >
              <InputNumber min={0} precision={0} style={{ width: 180 }} />
            </Form.Item>
            <Form.Item label="每人限购" name="limit_per_user" rules={[{ required: true, message: '请输入每人限购数量' }]}>
              <InputNumber min={1} precision={0} style={{ width: 180 }} />
            </Form.Item>
          </Space>
          <Form.Item label="时间范围" name="time_range" rules={[{ required: true, message: '请选择时间范围' }]}>
            <DatePicker.RangePicker showTime style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="启用状态" name="enabled" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
