import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeftOutlined,
  DeleteOutlined,
  PlusOutlined,
  ReloadOutlined,
  UploadOutlined,
} from '@ant-design/icons';
import type { UploadFile, UploadProps } from 'antd';
import {
  Button,
  Card,
  Col,
  Divider,
  Form,
  Input,
  InputNumber,
  Row,
  Select,
  Space,
  Switch,
  Table,
  Tabs,
  Tag,
  Typography,
  Upload,
} from 'antd';
import { useNavigate, useParams } from 'react-router-dom';
import { appMessage } from '../feedback';
import { flattenProductCategories } from '../productCategories';
import {
  formatCurrency,
  logisticsApi,
  productsApi,
  slugify,
  type ProductPayload,
  type ProductSkuPayload,
  type ProductSkuSpecSelectionPayload,
  type ProductSpecPayload,
} from '../api';

interface SpecValueDraft {
  id?: number;
  value: string;
}

interface SpecDraft {
  id?: number;
  key: string;
  name: string;
  values: SpecValueDraft[];
}

interface SkuDraft {
  id?: number;
  key: string;
  sku_code: string;
  price: number;
  market_price?: number | null;
  stock: number;
  image?: string | null;
  specs: ProductSkuSpecSelectionPayload[];
}

const buildSkuKey = (specs: ProductSkuSpecSelectionPayload[]) =>
  specs.length ? specs.map((item) => `${item.spec_name}:${item.spec_value}`).join('|') : '__default__';

const normalizeSpecs = (specs: SpecDraft[]) =>
  specs
    .map((spec) => ({
      ...spec,
      name: spec.name.trim(),
      values: spec.values.map((value) => ({ ...value, value: value.value.trim() })).filter((value) => value.value),
    }))
    .filter((spec) => spec.name);

const createEmptySpec = (): SpecDraft => ({
  key: `${Date.now()}-${Math.random()}`,
  name: '',
  values: [],
});

const createEmptySku = (): SkuDraft => ({
  key: `${Date.now()}-${Math.random()}`,
  sku_code: '',
  price: 0,
  market_price: null,
  stock: 0,
  image: '',
  specs: [],
});

const buildSkuTitle = (specs: ProductSkuSpecSelectionPayload[]) =>
  specs.length ? specs.map((item) => item.spec_value).join(' / ') : '默认规格';

const DEFAULT_PRODUCT_FORM_VALUES: ProductPayload = {
  price: 0,
  stock: 0,
  name: '',
  slug: '',
  subtitle: '',
  description: '',
  category_id: undefined,
  status: 'draft',
  freight_template_id: null,
  weight: 0,
  images: [],
  cover_image: '',
  is_points_exchange_enabled: false,
  points_exchange_price_type: 'money',
  points_exchange_points: 0,
  points_exchange_cash_amount: 0,
  points_exchange_stock: 0,
  points_exchange_user_limit: null,
  points_exchange_daily_limit: null,
  points_exchange_weekly_limit: null,
  points_exchange_sort_order: 0,
  points_exchange_description: '',
  points_exchange_recommend: false,
  points_exchange_start_at: null,
  points_exchange_end_at: null,
  specs: [],
  skus: [],
};

function generateCombinations(specs: SpecDraft[]): ProductSkuSpecSelectionPayload[][] {
  const normalizedSpecs = normalizeSpecs(specs);
  if (!normalizedSpecs.length) {
    return [[]];
  }
  return normalizedSpecs.reduce<ProductSkuSpecSelectionPayload[][]>(
    (acc, spec) => {
      const next: ProductSkuSpecSelectionPayload[][] = [];
      spec.values.forEach((value) => {
        acc.forEach((prefix) => {
          next.push([...prefix, { spec_name: spec.name, spec_value: value.value }]);
        });
      });
      return next;
    },
    [[]],
  );
}

function buildProductPayload(
  values: Omit<ProductPayload, 'specs' | 'skus' | 'price' | 'market_price' | 'stock'>,
  specs: SpecDraft[],
  skus: SkuDraft[],
): ProductPayload {
  const normalizedSpecs = normalizeSpecs(specs);
  const validSkus = skus.length ? skus : [createEmptySku()];
  const priceCandidates = validSkus.map((item) => item.price || 0);
  const marketPriceCandidates = validSkus.map((item) => item.market_price).filter((item): item is number => item !== null && item !== undefined);
  const coverImage = values.cover_image || values.images[0] || validSkus.find((item) => item.image)?.image || '';
  return {
    ...values,
    price: priceCandidates.length ? Math.min(...priceCandidates) : 0,
    market_price: marketPriceCandidates.length ? Math.max(...marketPriceCandidates) : null,
    stock: validSkus.reduce((sum, item) => sum + (item.stock || 0), 0),
    cover_image: coverImage,
    specs: normalizedSpecs.map<ProductSpecPayload>((spec, index) => ({
      id: spec.id,
      name: spec.name,
      sort_order: index,
      values: spec.values.map((value, valueIndex) => ({
        id: value.id,
        value: value.value,
        sort_order: valueIndex,
      })),
    })),
    skus: validSkus.map<ProductSkuPayload>((sku) => ({
      id: sku.id,
      sku_code: sku.sku_code || undefined,
      title: buildSkuTitle(sku.specs),
      price: sku.price || 0,
      market_price: sku.market_price ?? null,
      stock: sku.stock || 0,
      image: sku.image || null,
      specs: sku.specs,
      spec_value_ids: [],
    })),
  };
}

export default function ProductEditorPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const params = useParams();
  const productId = params.productId ? Number(params.productId) : undefined;
  const isEditing = Boolean(productId);
  const [form] = Form.useForm<ProductPayload>();
  const [specs, setSpecs] = useState<SpecDraft[]>([]);
  const [skus, setSkus] = useState<SkuDraft[]>([]);
  const [imageFileList, setImageFileList] = useState<UploadFile[]>([]);

  const categoriesQuery = useQuery({ queryKey: ['product-categories'], queryFn: productsApi.listCategories });
  const freightTemplatesQuery = useQuery({
    queryKey: ['freight-template-options'],
    queryFn: () => logisticsApi.listFreightTemplates({ page: 1, page_size: 100, sort_by: 'id', sort_order: 'desc' }),
  });
  const productQuery = useQuery({
    queryKey: ['product-detail', productId],
    queryFn: () => productsApi.getProduct(productId as number),
    enabled: isEditing,
  });

  useEffect(() => {
    if (!isEditing) {
      form.setFieldsValue(DEFAULT_PRODUCT_FORM_VALUES);
      setSpecs([]);
      setSkus([createEmptySku()]);
      setImageFileList([]);
      return;
    }
    if (!productQuery.data) {
      return;
    }
    const product = productQuery.data;
    const images = product.images?.length ? product.images : product.cover_image ? [product.cover_image] : [];
    form.setFieldsValue({
      price: Number(product.price),
      stock: product.stock,
      category_id: product.category_id || undefined,
      name: product.name,
      slug: product.slug,
      subtitle: product.subtitle || '',
      description: product.description || '',
      status: product.status,
      freight_template_id: product.freight_template_id ?? null,
      weight: Number(product.weight || 0),
      images,
      cover_image: product.cover_image || images[0] || '',
      is_points_exchange_enabled: product.is_points_exchange_enabled,
      points_exchange_price_type: product.points_exchange_price_type,
      points_exchange_points: Number(product.points_exchange_points || 0),
      points_exchange_cash_amount: Number(product.points_exchange_cash_amount || 0),
      points_exchange_stock: product.points_exchange_stock || 0,
      points_exchange_user_limit: product.points_exchange_user_limit ?? null,
      points_exchange_daily_limit: product.points_exchange_daily_limit ?? null,
      points_exchange_weekly_limit: product.points_exchange_weekly_limit ?? null,
      points_exchange_sort_order: product.points_exchange_sort_order || 0,
      points_exchange_description: product.points_exchange_description || '',
      points_exchange_recommend: product.points_exchange_recommend,
      points_exchange_start_at: product.points_exchange_start_at || null,
      points_exchange_end_at: product.points_exchange_end_at || null,
      specs: [],
      skus: [],
    });
    setImageFileList(
      images.map((url, index) => ({
        uid: `${product.id}-${index}`,
        name: `image-${index + 1}`,
        status: 'done',
        url,
      })),
    );
    setSpecs(
      product.specs.map((spec) => ({
        id: spec.id,
        key: `spec-${spec.id}`,
        name: spec.name,
        values: spec.values.map((value) => ({ id: value.id, value: value.value })),
      })),
    );
    setSkus(
      product.skus.length
        ? product.skus.map((sku) => ({
            id: sku.id,
            key: `sku-${sku.id}`,
            sku_code: sku.sku_code,
            price: Number(sku.price),
            market_price: sku.market_price !== null && sku.market_price !== undefined ? Number(sku.market_price) : null,
            stock: sku.stock,
            image: sku.image || '',
            specs: sku.specs.map((item) => ({
              spec_name: item.spec_name,
              spec_value: item.spec_value,
            })),
          }))
        : [createEmptySku()],
    );
  }, [form, isEditing, productQuery.data]);

  const saveMutation = useMutation({
    mutationFn: async (payload: ProductPayload) => {
      if (isEditing) {
        return productsApi.updateProduct(productId as number, payload);
      }
      return productsApi.createProduct(payload);
    },
    onSuccess: async (product) => {
      appMessage.success(isEditing ? '商品已更新' : '商品已创建');
      queryClient.invalidateQueries({ queryKey: ['products'] });
      queryClient.invalidateQueries({ queryKey: ['product-detail', product.id] });
      navigate('/products');
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '保存失败'),
  });

  const categoryOptions = useMemo(
    () =>
      flattenProductCategories(categoriesQuery.data || []).map((item) => ({
        label: item.pathLabel,
        value: item.id,
      })),
    [categoriesQuery.data],
  );
  const freightTemplateOptions = useMemo(
    () =>
      (freightTemplatesQuery.data?.items || []).map((item: { id: number; name: string }) => ({
        label: item.name,
        value: item.id,
      })),
    [freightTemplatesQuery.data],
  );
  const skuSummary = useMemo(() => {
    const totalStock = skus.reduce((sum, item) => sum + (item.stock || 0), 0);
    const minPrice = skus.length ? Math.min(...skus.map((item) => item.price || 0)) : 0;
    return { totalStock, minPrice };
  }, [skus]);

  const uploadProps: UploadProps = {
    listType: 'picture-card',
    fileList: imageFileList,
    multiple: true,
    customRequest: async ({ file, onError, onSuccess }) => {
      try {
        const uploadFile = file as File;
        const reserved = await productsApi.reserveImageUpload();
        await productsApi.uploadToObjectStorage(reserved.upload_url, uploadFile);
        onSuccess?.({ public_url: reserved.public_url }, file);
      } catch (error) {
        onError?.(error as Error);
      }
    },
    onChange: ({ fileList }) => {
      const normalizedList = fileList.map((item) => {
        const uploadedUrl = (item.response as { public_url?: string } | undefined)?.public_url;
        return uploadedUrl ? { ...item, url: uploadedUrl } : item;
      });
      setImageFileList(normalizedList);
      const images = normalizedList.map((item) => item.url).filter(Boolean) as string[];
      form.setFieldsValue({ images, cover_image: images[0] });
    },
    onRemove: (file) => {
      const nextList = imageFileList.filter((item) => item.uid !== file.uid);
      setImageFileList(nextList);
      const images = nextList.map((item) => item.url).filter(Boolean) as string[];
      form.setFieldsValue({ images, cover_image: images[0] });
    },
  };

  const uploadSkuImage = async (record: SkuDraft, file: File) => {
    const reserved = await productsApi.reserveImageUpload();
    await productsApi.uploadToObjectStorage(reserved.upload_url, file);
    setSkus((prev) => prev.map((item) => (item.key === record.key ? { ...item, image: reserved.public_url } : item)));
  };

  const handleGenerateSkus = () => {
    const combinations = generateCombinations(specs);
    const existingMap = new Map(skus.map((item) => [buildSkuKey(item.specs), item]));
    const generated = combinations.map((combo, index) => {
      const comboKey = buildSkuKey(combo);
      const existing = existingMap.get(comboKey);
      if (existing) {
        return { ...existing, specs: combo };
      }
      const defaultPrice = skus[0]?.price || 0;
      const defaultMarketPrice = skus[0]?.market_price ?? null;
      return {
        key: `generated-${index}-${comboKey}`,
        sku_code: '',
        price: defaultPrice,
        market_price: defaultMarketPrice,
        stock: 0,
        image: '',
        specs: combo,
      } satisfies SkuDraft;
    });
    setSkus(generated.length ? generated : [createEmptySku()]);
    appMessage.success(`已生成 ${generated.length || 1} 个 SKU 组合`);
  };

  const submit = async () => {
    const values = await form.validateFields();
    const payload = buildProductPayload(values, specs, skus);
    saveMutation.mutate(payload);
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>{isEditing ? '编辑商品' : '新增商品'}</Typography.Title>
          <Typography.Paragraph type="secondary">
            独立维护商品基础信息、多规格配置与 SKU 组合，可按组合单独设置价格、库存和图片。
          </Typography.Paragraph>
        </div>
        <Space>
          <Button onClick={() => navigate('/settings/categories')}>分类管理</Button>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/products')}>
            返回列表
          </Button>
          <Button icon={<ReloadOutlined />} onClick={() => productId && queryClient.invalidateQueries({ queryKey: ['product-detail', productId] })} disabled={!isEditing}>
            重新加载
          </Button>
          <Button type="primary" loading={saveMutation.isPending} onClick={() => void submit()}>
            保存商品
          </Button>
        </Space>
      </div>

      <Form<ProductPayload>
        form={form}
        layout="vertical"
        onValuesChange={(changedValues, allValues) => {
          if (!isEditing && typeof changedValues.name === 'string' && !allValues.slug) {
            form.setFieldValue('slug', slugify(changedValues.name));
          }
        }}
      >
        <Tabs
          items={[
            {
              key: 'basic',
              label: '基础信息',
              children: (
                <Card>
                  <Row gutter={16}>
                    <Col span={12}>
                      <Form.Item label="商品名称" name="name" rules={[{ required: true, message: '请输入商品名称' }]}>
                        <Input />
                      </Form.Item>
                    </Col>
                    <Col span={12}>
                      <Form.Item label="商品标识 slug" name="slug" rules={[{ required: true, message: '请输入 slug' }]}>
                        <Input />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Row gutter={16}>
                    <Col span={12}>
                      <Form.Item label="副标题" name="subtitle">
                        <Input />
                      </Form.Item>
                    </Col>
                    <Col span={12}>
                      <Form.Item label="商品分类" name="category_id">
                        <Select allowClear options={categoryOptions} />
                      </Form.Item>
                      <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
                        如需新增或维护二级分类，可前往分类管理页面。
                      </Typography.Paragraph>
                    </Col>
                  </Row>
                  <Row gutter={16}>
                    <Col span={12}>
                      <Form.Item label="运费模板" name="freight_template_id">
                        <Select
                          allowClear
                          options={freightTemplateOptions}
                          placeholder={freightTemplatesQuery.isLoading ? '加载运费模板中...' : '未选时回退默认模板'}
                        />
                      </Form.Item>
                    </Col>
                    <Col span={12}>
                      <Form.Item label="商品重量（kg）" name="weight" rules={[{ required: true, message: '请输入商品重量' }]}>
                        <InputNumber min={0} precision={2} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Form.Item label="商品描述" name="description">
                    <Input.TextArea rows={4} />
                  </Form.Item>
                  <Form.Item label="状态" name="status" rules={[{ required: true, message: '请选择状态' }]}>
                    <Select options={[{ label: '草稿', value: 'draft' }, { label: '已上架', value: 'active' }]} />
                  </Form.Item>
                  <Form.Item label="商品图片">
                    <Upload {...uploadProps}>
                      <button type="button" className="upload-trigger">
                        <UploadOutlined /> 上传图片
                      </button>
                    </Upload>
                  </Form.Item>
                  <Form.Item name="images" hidden>
                    <Input />
                  </Form.Item>
                  <Form.Item name="cover_image" hidden>
                    <Input />
                  </Form.Item>
                </Card>
              ),
            },
            {
              key: 'sku',
              label: '多规格',
              children: (
                <Space direction="vertical" size="large" className="full-width">
                  <Card
                    title="规格配置"
                    extra={
                      <Space>
                        <Button icon={<PlusOutlined />} onClick={() => setSpecs((prev) => [...prev, createEmptySpec()])}>
                          添加规格
                        </Button>
                        <Button type="primary" onClick={handleGenerateSkus}>
                          生成 SKU
                        </Button>
                      </Space>
                    }
                  >
                    {specs.length ? (
                      <Space direction="vertical" size="middle" className="full-width">
                        {specs.map((spec) => (
                          <Card
                            key={spec.key}
                            size="small"
                            extra={
                              <Button
                                type="text"
                                danger
                                icon={<DeleteOutlined />}
                                onClick={() => setSpecs((prev) => prev.filter((item) => item.key !== spec.key))}
                              />
                            }
                          >
                            <Row gutter={16}>
                              <Col span={8}>
                                <Input
                                  placeholder="规格名，如颜色"
                                  value={spec.name}
                                  onChange={(event) =>
                                    setSpecs((prev) =>
                                      prev.map((item) =>
                                        item.key === spec.key ? { ...item, name: event.target.value } : item,
                                      ),
                                    )
                                  }
                                />
                              </Col>
                              <Col span={16}>
                                <Select
                                  mode="tags"
                                  style={{ width: '100%' }}
                                  placeholder="规格值，如红, 蓝"
                                  value={spec.values.map((item) => item.value)}
                                  tokenSeparators={[',']}
                                  onChange={(values) =>
                                    setSpecs((prev) =>
                                      prev.map((item) =>
                                        item.key === spec.key
                                          ? {
                                              ...item,
                                              values: values.map((value) => {
                                                const existing = item.values.find((candidate) => candidate.value === value);
                                                return existing || { value };
                                              }),
                                            }
                                          : item,
                                      ),
                                    )
                                  }
                                />
                              </Col>
                            </Row>
                          </Card>
                        ))}
                      </Space>
                    ) : (
                      <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
                        暂未配置规格，点击“添加规格”后可录入如颜色、尺码等属性。
                      </Typography.Paragraph>
                    )}
                  </Card>

                  <Card
                    title="SKU 列表"
                    extra={
                      <Space>
                        <Tag color="blue">{`SKU 数：${skus.length}`}</Tag>
                        <Tag>{`总库存：${skuSummary.totalStock}`}</Tag>
                        <Tag>{`起售价：${formatCurrency(skuSummary.minPrice)}`}</Tag>
                        <Button icon={<PlusOutlined />} onClick={() => setSkus((prev) => [...prev, createEmptySku()])}>
                          手动添加 SKU
                        </Button>
                      </Space>
                    }
                  >
                    <Table<SkuDraft>
                      rowKey="key"
                      pagination={false}
                      dataSource={skus}
                      columns={[
                        {
                          title: '规格组合',
                          dataIndex: 'specs',
                          render: (value: ProductSkuSpecSelectionPayload[]) =>
                            value.length ? value.map((item) => <Tag key={`${item.spec_name}-${item.spec_value}`}>{`${item.spec_name}: ${item.spec_value}`}</Tag>) : <Tag>默认规格</Tag>,
                        },
                        {
                          title: 'SKU 编码',
                          dataIndex: 'sku_code',
                          render: (_, record) => (
                            <Input
                              placeholder="可留空自动生成"
                              value={record.sku_code}
                              onChange={(event) =>
                                setSkus((prev) =>
                                  prev.map((item) => (item.key === record.key ? { ...item, sku_code: event.target.value } : item)),
                                )
                              }
                            />
                          ),
                        },
                        {
                          title: '售价',
                          dataIndex: 'price',
                          width: 140,
                          render: (_, record) => (
                            <InputNumber
                              min={0}
                              precision={2}
                              style={{ width: '100%' }}
                              value={record.price}
                              onChange={(value) =>
                                setSkus((prev) =>
                                  prev.map((item) => (item.key === record.key ? { ...item, price: Number(value || 0) } : item)),
                                )
                              }
                            />
                          ),
                        },
                        {
                          title: '划线价',
                          dataIndex: 'market_price',
                          width: 140,
                          render: (_, record) => (
                            <InputNumber
                              min={0}
                              precision={2}
                              style={{ width: '100%' }}
                              value={record.market_price ?? undefined}
                              onChange={(value) =>
                                setSkus((prev) =>
                                  prev.map((item) => (item.key === record.key ? { ...item, market_price: value === null ? null : Number(value || 0) } : item)),
                                )
                              }
                            />
                          ),
                        },
                        {
                          title: '库存',
                          dataIndex: 'stock',
                          width: 120,
                          render: (_, record) => (
                            <InputNumber
                              min={0}
                              precision={0}
                              style={{ width: '100%' }}
                              value={record.stock}
                              onChange={(value) =>
                                setSkus((prev) =>
                                  prev.map((item) => (item.key === record.key ? { ...item, stock: Number(value || 0) } : item)),
                                )
                              }
                            />
                          ),
                        },
                        {
                          title: '图片',
                          dataIndex: 'image',
                          render: (_, record) => (
                            <Space>
                              {record.image ? <img className="table-thumb" src={record.image} alt={record.sku_code || buildSkuTitle(record.specs)} /> : null}
                              <Upload
                                showUploadList={false}
                                customRequest={async ({ file, onError, onSuccess }) => {
                                  try {
                                    await uploadSkuImage(record, file as File);
                                    onSuccess?.({}, file);
                                  } catch (error) {
                                    onError?.(error as Error);
                                  }
                                }}
                              >
                                <Button icon={<UploadOutlined />}>上传</Button>
                              </Upload>
                            </Space>
                          ),
                        },
                        {
                          title: '操作',
                          key: 'actions',
                          width: 90,
                          render: (_, record) => (
                            <Button
                              type="text"
                              danger
                              icon={<DeleteOutlined />}
                              onClick={() => setSkus((prev) => prev.filter((item) => item.key !== record.key))}
                            />
                          ),
                        },
                      ]}
                    />
                    <Divider />
                    <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
                      先配置规格名和值，再点击“生成 SKU”自动生成全部组合；生成后可逐行调整价格、库存和图片。
                    </Typography.Paragraph>
                  </Card>
                </Space>
              ),
            },
            {
              key: 'points-exchange',
              label: '积分兑换',
              children: (
                <Card>
                  <Row gutter={16}>
                    <Col span={8}>
                      <Form.Item label="启用积分兑换" name="is_points_exchange_enabled" valuePropName="checked">
                        <Switch checkedChildren="启用" unCheckedChildren="关闭" />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label="兑换推荐" name="points_exchange_recommend" valuePropName="checked">
                        <Switch checkedChildren="推荐" unCheckedChildren="普通" />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label="前台排序" name="points_exchange_sort_order">
                        <InputNumber min={0} precision={0} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Row gutter={16}>
                    <Col span={8}>
                      <Form.Item label="价格类型" name="points_exchange_price_type">
                        <Select
                          options={[
                            { label: '金额', value: 'money' },
                            { label: '积分', value: 'points' },
                            { label: '金额 + 积分', value: 'money_points' },
                          ]}
                        />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label="积分价格" name="points_exchange_points">
                        <InputNumber min={0} precision={0} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label="现金补差" name="points_exchange_cash_amount">
                        <InputNumber min={0} precision={2} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Row gutter={16}>
                    <Col span={8}>
                      <Form.Item label="兑换库存上限" name="points_exchange_stock">
                        <InputNumber min={0} precision={0} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label="单用户累计限兑" name="points_exchange_user_limit">
                        <InputNumber min={1} precision={0} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label="单用户每日限兑" name="points_exchange_daily_limit">
                        <InputNumber min={1} precision={0} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Row gutter={16}>
                    <Col span={8}>
                      <Form.Item label="单用户每周限兑" name="points_exchange_weekly_limit">
                        <InputNumber min={1} precision={0} style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                  </Row>
                  <Form.Item label="兑换说明" name="points_exchange_description">
                    <Input.TextArea rows={5} placeholder="可填写积分规则、发货说明、兑换须知等" />
                  </Form.Item>
                  <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
                    积分兑换库存与普通库存同时生效，后端会同时校验积分余额、兑换库存、商品库存和单用户兑换次数限制。
                  </Typography.Paragraph>
                </Card>
              ),
            },
          ]}
        />
      </Form>
    </div>
  );
}
