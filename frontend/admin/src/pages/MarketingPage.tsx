import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { PlusOutlined } from '@ant-design/icons';
import { Button, Card, Col, Drawer, Form, Input, InputNumber, Modal, Popconfirm, Row, Select, Space, Statistic, Switch, Table, Tag, Typography } from 'antd';
import { useNavigate } from 'react-router-dom';
import { appMessage } from '../feedback';
import {
  couponTemplatesApi,
  formatCurrency,
  promotionsApi,
  seckillApi,
  type CouponTemplate,
  type CouponTemplateClaimRecord,
  type Promotion,
  type PromotionPayload,
  type Seckill,
} from '../api';

type MarketingActivityRow = {
  id: string;
  sourceType: 'promotion' | 'coupon' | 'seckill';
  name: string;
  code: string;
  benefitText: string;
  enabled: boolean;
  statusText: string;
  issuedQuantity?: number;
  usedQuantity?: number;
  updatedAt: string;
  raw: Promotion | CouponTemplate | Seckill;
};

export default function MarketingPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [isActive, setIsActive] = useState<boolean | undefined>(undefined);
  const [editingPromotion, setEditingPromotion] = useState<Promotion | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [claimsDrawerState, setClaimsDrawerState] = useState<{ template: CouponTemplate; status: CouponTemplateClaimRecord['status'] } | null>(null);
  const [claimKeyword, setClaimKeyword] = useState('');
  const [form] = Form.useForm<PromotionPayload>();

  const promotionsQuery = useQuery({
    queryKey: ['promotions', 'marketing-page', keyword, isActive],
    queryFn: () => promotionsApi.listPromotions({ page: 1, page_size: 100, keyword, is_active: isActive }),
  });
  const couponTemplatesQuery = useQuery({
    queryKey: ['coupon-templates', 'marketing-page', keyword, isActive],
    queryFn: () => couponTemplatesApi.listCouponTemplates({ page: 1, page_size: 100, keyword, enabled: isActive }),
  });
  const seckillsQuery = useQuery({
    queryKey: ['seckill-admin', 'marketing-page', keyword, isActive],
    queryFn: () => seckillApi.listSeckills({ page: 1, page_size: 100, keyword, enabled: isActive }),
  });
  const claimsQuery = useQuery({
    queryKey: ['coupon-template-claims', claimsDrawerState?.template.id, claimsDrawerState?.status, claimKeyword],
    queryFn: () =>
      couponTemplatesApi.listCouponTemplateClaims(claimsDrawerState!.template.id, {
        page: 1,
        page_size: 100,
        keyword: claimKeyword || undefined,
        status: claimsDrawerState!.status,
      }),
    enabled: Boolean(claimsDrawerState?.template.id),
  });

  const saveMutation = useMutation({
    mutationFn: async (payload: PromotionPayload) => {
      if (editingPromotion) {
        const updatePayload: Partial<PromotionPayload> = { ...payload };
        delete updatePayload.code;
        return promotionsApi.updatePromotion(editingPromotion.id, updatePayload);
      }
      return promotionsApi.createPromotion(payload);
    },
    onSuccess: () => {
      setModalOpen(false);
      setEditingPromotion(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['promotions'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (promotionId: number) => promotionsApi.deletePromotion(promotionId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['promotions'] }),
  });
  const reissueMutation = useMutation({
    mutationFn: ({ templateId, customerId }: { templateId: number; customerId: number }) =>
      couponTemplatesApi.issueCouponTemplate(templateId, { customer_ids: [customerId], quantity_per_user: 1 }),
    onSuccess: () => {
      appMessage.success('已为该用户补发 1 张优惠券');
      queryClient.invalidateQueries({ queryKey: ['coupon-templates'] });
      queryClient.invalidateQueries({ queryKey: ['coupon-template-claims'] });
    },
  });

  const activityRows = useMemo<MarketingActivityRow[]>(() => {
    const promotionRows = (promotionsQuery.data?.items || []).map((item) => ({
      id: `promotion-${item.id}`,
      sourceType: 'promotion' as const,
      name: item.name,
      code: item.code,
      benefitText: item.discount_type === 'percentage' ? `${item.discount_value}%` : formatCurrency(item.discount_value),
      enabled: item.is_active,
      statusText: item.is_active ? '启用中' : '已停用',
      updatedAt: '',
      raw: item,
    }));
    const couponRows = (couponTemplatesQuery.data?.items || []).map((item) => ({
      id: `coupon-${item.id}`,
      sourceType: 'coupon' as const,
      name: item.name,
      code: `券模板 #${item.id}`,
      benefitText: item.type === 'rate' ? `${item.value} 折` : formatCurrency(item.value),
      enabled: item.enabled,
      statusText: item.enabled ? '启用中' : '已停用',
      issuedQuantity: item.issued_quantity,
      usedQuantity: item.used_quantity,
      updatedAt: item.updated_at,
      raw: item,
    }));
    const seckillRows = (seckillsQuery.data?.items || []).map((item) => ({
      id: `seckill-${item.id}`,
      sourceType: 'seckill' as const,
      name: item.product_name,
      code: `秒杀 #${item.id}`,
      benefitText: `${formatCurrency(item.product_price)} -> ${formatCurrency(item.seckill_price)}`,
      enabled: item.enabled,
      statusText: item.status === 'ongoing' ? '进行中' : item.status === 'upcoming' ? '即将开始' : '已结束',
      updatedAt: item.updated_at,
      raw: item,
    }));
    return [...couponRows, ...seckillRows, ...promotionRows].sort((left, right) => {
      const rightTime = new Date(right.updatedAt || 0).getTime();
      const leftTime = new Date(left.updatedAt || 0).getTime();
      return rightTime - leftTime;
    });
  }, [couponTemplatesQuery.data?.items, promotionsQuery.data?.items, seckillsQuery.data?.items]);
  const pagedActivityRows = useMemo(
    () => activityRows.slice((page - 1) * pageSize, (page - 1) * pageSize + pageSize),
    [activityRows, page, pageSize],
  );
  const couponCount = couponTemplatesQuery.data?.total || 0;
  const seckillCount = seckillsQuery.data?.total || 0;
  const totalIssuedCount = (couponTemplatesQuery.data?.items || []).reduce((sum, item) => sum + item.issued_quantity, 0);
  const totalUsedCount = (couponTemplatesQuery.data?.items || []).reduce((sum, item) => sum + item.used_quantity, 0);

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>营销活动</Typography.Title>
          <Typography.Paragraph type="secondary">当前提供通用促销活动、优惠券模板与秒杀活动三类配置入口，支持后端营销能力逐步细化扩展。</Typography.Paragraph>
        </div>
        <Space>
          <Button onClick={() => navigate('/marketing/announcements')}>公告管理</Button>
          <Button onClick={() => navigate('/marketing/coupon-templates')}>优惠券模板</Button>
          <Button onClick={() => navigate('/marketing/seckill')}>秒杀管理</Button>
          <Button onClick={() => navigate('/marketing/reviews')}>评价审核</Button>
          <Button onClick={() => navigate('/marketing/review-likes')}>评论点赞</Button>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => {
              setEditingPromotion(null);
              form.setFieldsValue({ name: '', code: '', description: '', discount_type: 'fixed', discount_value: 0, is_active: true });
              setModalOpen(true);
            }}
          >
            新建活动
          </Button>
        </Space>
      </div>
      <Row gutter={[16, 16]} className="metrics-grid-top">
        <Col xs={24} md={8}>
          <Card>
            <Statistic title="营销活动总数" value={activityRows.length} suffix="项" />
            <Typography.Paragraph type="secondary">活动列表已聚合通用促销、优惠券模板和秒杀活动。</Typography.Paragraph>
          </Card>
        </Col>
        <Col xs={24} md={8}>
          <Card>
            <Statistic title="优惠券模板" value={couponCount} suffix="个" />
            <Typography.Paragraph type="secondary">累计领取 {totalIssuedCount} 次，已使用 {totalUsedCount} 次。</Typography.Paragraph>
            <Button type="link" onClick={() => navigate('/marketing/coupon-templates')}>
              前往管理
            </Button>
          </Card>
        </Col>
        <Col xs={24} md={8}>
          <Card>
            <Statistic title="秒杀活动" value={seckillCount} suffix="场" />
            <Typography.Paragraph type="secondary">支持库存、限购、时间窗与手动结束活动。</Typography.Paragraph>
            <Button type="link" onClick={() => navigate('/marketing/seckill')}>
              前往管理
            </Button>
          </Card>
        </Col>
        <Col xs={24} md={8}>
          <Card>
            <Typography.Title level={5}>评论点赞</Typography.Title>
            <Typography.Paragraph type="secondary">查看评论点赞记录，支持按时间、用户、商品、规格编码和规格信息多字段排序。</Typography.Paragraph>
            <Button type="link" onClick={() => navigate('/marketing/review-likes')}>
              前往管理
            </Button>
          </Card>
        </Col>
      </Row>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search placeholder="搜索活动名称 / 编码" allowClear onSearch={setKeyword} />
          <Select
            allowClear
            style={{ width: 160 }}
            placeholder="状态筛选"
            onChange={(value) => {
              setPage(1);
              setIsActive(value);
            }}
            options={[{ label: '已启用', value: true }, { label: '已停用', value: false }]}
          />
        </Space>
        <Table<MarketingActivityRow>
          rowKey="id"
          loading={promotionsQuery.isLoading || couponTemplatesQuery.isLoading || seckillsQuery.isLoading}
          dataSource={pagedActivityRows}
          pagination={{
            current: page,
            pageSize,
            total: activityRows.length,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            {
              title: '活动类型',
              dataIndex: 'sourceType',
              width: 120,
              render: (value: MarketingActivityRow['sourceType']) => (
                <Tag color={value === 'coupon' ? 'gold' : value === 'seckill' ? 'red' : 'blue'}>
                  {value === 'coupon' ? '优惠券模板' : value === 'seckill' ? '秒杀活动' : '通用促销'}
                </Tag>
              ),
            },
            { title: '活动名称', dataIndex: 'name' },
            { title: '活动标识', dataIndex: 'code', width: 140 },
            { title: '优惠说明', dataIndex: 'benefitText', width: 200 },
            {
              title: '领取数量',
              width: 120,
              render: (_, record) =>
                record.sourceType === 'coupon' ? (
                  <Button
                    type="link"
                    onClick={() => {
                      setClaimKeyword('');
                      setClaimsDrawerState({ template: record.raw as CouponTemplate, status: 'available' });
                    }}
                  >
                    {record.issuedQuantity || 0}
                  </Button>
                ) : (
                  '-'
                ),
            },
            {
              title: '已使用数量',
              width: 120,
              render: (_, record) =>
                record.sourceType === 'coupon' ? (
                  <Button
                    type="link"
                    onClick={() => {
                      setClaimKeyword('');
                      setClaimsDrawerState({ template: record.raw as CouponTemplate, status: 'used' });
                    }}
                  >
                    {record.usedQuantity || 0}
                  </Button>
                ) : (
                  '-'
                ),
            },
            {
              title: '状态',
              dataIndex: 'statusText',
              width: 120,
              render: (_, record) => <Tag color={record.enabled ? 'green' : 'default'}>{record.statusText}</Tag>,
            },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space>
                  {record.sourceType === 'promotion' ? (
                    <>
                      <Button
                        type="link"
                        onClick={() => {
                          const promotion = record.raw as Promotion;
                          setEditingPromotion(promotion);
                          form.setFieldsValue({
                            name: promotion.name,
                            code: promotion.code,
                            description: promotion.description || '',
                            discount_type: promotion.discount_type,
                            discount_value: Number(promotion.discount_value),
                            is_active: promotion.is_active,
                          });
                          setModalOpen(true);
                        }}
                      >
                        编辑
                      </Button>
                      <Popconfirm title="确认删除该活动吗？" onConfirm={() => deleteMutation.mutate((record.raw as Promotion).id)}>
                        <Button type="link" danger>
                          删除
                        </Button>
                      </Popconfirm>
                    </>
                  ) : null}
                  {record.sourceType === 'coupon' ? (
                    <Button type="link" onClick={() => navigate('/marketing/coupon-templates')}>
                      前往模板
                    </Button>
                  ) : null}
                  {record.sourceType === 'seckill' ? (
                    <Button type="link" onClick={() => navigate('/marketing/seckill')}>
                      前往秒杀
                    </Button>
                  ) : null}
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Modal destroyOnHidden forceRender title={editingPromotion ? '编辑活动' : '新建活动'} open={modalOpen} onCancel={() => setModalOpen(false)} onOk={() => form.submit()} confirmLoading={saveMutation.isPending}>
        <Form<PromotionPayload> form={form} layout="vertical" onFinish={(values) => saveMutation.mutate(values)}>
          <Form.Item label="活动名称" name="name" rules={[{ required: true, message: '请输入活动名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="活动编码" name="code" rules={[{ required: true, message: '请输入活动编码' }]}>
            <Input disabled={Boolean(editingPromotion)} />
          </Form.Item>
          <Form.Item label="活动描述" name="description">
            <Input.TextArea rows={4} />
          </Form.Item>
          <Form.Item label="优惠方式" name="discount_type" rules={[{ required: true, message: '请选择优惠方式' }]}>
            <Select options={[{ label: '固定减免', value: 'fixed' }, { label: '折扣百分比', value: 'percentage' }]} />
          </Form.Item>
          <Form.Item label="优惠值" name="discount_value" rules={[{ required: true, message: '请输入优惠值' }]}>
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="启用状态" name="is_active" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={claimsDrawerState ? `${claimsDrawerState.template.name} · ${claimsDrawerState.status === 'used' ? '已使用用户' : '已领取用户'}` : '优惠券明细'}
        width={860}
        open={Boolean(claimsDrawerState)}
        onClose={() => setClaimsDrawerState(null)}
      >
        <Space direction="vertical" size="middle" style={{ width: '100%' }}>
          <Input.Search placeholder="搜索用户名/账号" allowClear onSearch={setClaimKeyword} />
          <Table<CouponTemplateClaimRecord>
            rowKey="id"
            loading={claimsQuery.isLoading}
            dataSource={claimsQuery.data?.items || []}
            pagination={false}
            columns={[
              { title: '用户', render: (_, record) => `${record.customer_name}${record.customer_account ? ` / ${record.customer_account}` : ''}` },
              { title: '状态', dataIndex: 'status', width: 120, render: (value: CouponTemplateClaimRecord['status']) => <Tag color={value === 'used' ? 'green' : value === 'expired' ? 'default' : 'blue'}>{value === 'used' ? '已使用' : value === 'expired' ? '已过期' : '可使用'}</Tag> },
              { title: '领取时间', dataIndex: 'created_at', width: 180, render: (value: string) => new Date(value).toLocaleString() },
              { title: '使用时间', dataIndex: 'used_at', width: 180, render: (value?: string | null) => (value ? new Date(value).toLocaleString() : '-') },
              { title: '关联订单', dataIndex: 'order_no', width: 160, render: (value?: string | null) => value || '-' },
              {
                title: '操作',
                width: 140,
                render: (_, record) => (
                  <Button
                    type="link"
                    loading={reissueMutation.isPending && reissueMutation.variables?.customerId === record.customer_id}
                    onClick={() => claimsDrawerState && reissueMutation.mutate({ templateId: claimsDrawerState.template.id, customerId: record.customer_id })}
                  >
                    再发一张
                  </Button>
                ),
              },
            ]}
          />
        </Space>
      </Drawer>
    </div>
  );
}
