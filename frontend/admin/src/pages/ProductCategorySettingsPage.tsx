import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { PlusOutlined } from '@ant-design/icons';
import { Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Table, Tag, Typography } from 'antd';
import { productsApi, type ProductCategory, type ProductCategoryPayload } from '../api';
import { appMessage } from '../feedback';
import { buildProductCategoryTree, flattenProductCategories } from '../productCategories';

export default function ProductCategorySettingsPage() {
  const queryClient = useQueryClient();
  const [keyword, setKeyword] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editingCategory, setEditingCategory] = useState<ProductCategory | null>(null);
  const [form] = Form.useForm<ProductCategoryPayload>();

  const categoriesQuery = useQuery({
    queryKey: ['product-categories'],
    queryFn: productsApi.listCategories,
  });

  const flatCategories = useMemo(
    () => flattenProductCategories(categoriesQuery.data || []),
    [categoriesQuery.data],
  );
  const filteredCategories = useMemo(() => {
    const normalizedKeyword = keyword.trim().toLowerCase();
    if (!normalizedKeyword) {
      return flatCategories;
    }
    return flatCategories.filter(
      (item) =>
        item.name.toLowerCase().includes(normalizedKeyword) ||
        item.code.toLowerCase().includes(normalizedKeyword) ||
        (item.description || '').toLowerCase().includes(normalizedKeyword),
    );
  }, [flatCategories, keyword]);
  const treeData = useMemo(() => buildProductCategoryTree(filteredCategories), [filteredCategories]);

  const parentOptions = useMemo(
    () =>
      flatCategories
        .filter((item) => item.id !== editingCategory?.id)
        .map((item) => ({
          label: item.pathLabel,
          value: item.id,
        })),
    [editingCategory?.id, flatCategories],
  );

  const saveMutation = useMutation({
    mutationFn: async (payload: ProductCategoryPayload) => {
      if (editingCategory) {
        return productsApi.updateCategory(editingCategory.id, payload);
      }
      return productsApi.createCategory(payload);
    },
    onSuccess: () => {
      appMessage.success(editingCategory ? '分类已更新' : '分类已创建');
      setModalOpen(false);
      setEditingCategory(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['product-categories'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '分类保存失败'),
  });

  const deleteMutation = useMutation({
    mutationFn: (categoryId: number) => productsApi.deleteCategory(categoryId),
    onSuccess: () => {
      appMessage.success('分类已删除');
      queryClient.invalidateQueries({ queryKey: ['product-categories'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '分类删除失败'),
  });

  const openCreateModal = (nextParentId?: number) => {
    setEditingCategory(null);
    setModalOpen(true);
    form.setFieldsValue({
      name: '',
      code: '',
      description: '',
      parent_id: nextParentId,
      sort_order: 0,
    });
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>商品分类管理</Typography.Title>
          <Typography.Paragraph type="secondary">
            支持维护至少两级分类树，删除前会校验子分类和商品引用，分类变更会同步给商品筛选与商品编辑页。
          </Typography.Paragraph>
        </div>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => openCreateModal()}>
          新增根分类
        </Button>
      </div>

      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search allowClear placeholder="搜索分类名称、编码或描述" onSearch={setKeyword} />
        </Space>
        <Table<ProductCategory>
          rowKey="id"
          loading={categoriesQuery.isLoading}
          dataSource={treeData}
          pagination={false}
          columns={[
            {
              title: '分类名称',
              dataIndex: 'name',
              render: (_, record) => (
                <Space>
                  <Typography.Text strong>{record.name}</Typography.Text>
                  {record.parent_id ? <Tag color="blue">二级</Tag> : <Tag>一级</Tag>}
                </Space>
              ),
            },
            { title: '编码', dataIndex: 'code' },
            { title: '排序', dataIndex: 'sort_order', width: 100 },
            { title: '描述', dataIndex: 'description', render: (value?: string | null) => value || '--' },
            {
              title: '操作',
              key: 'actions',
              width: 220,
              render: (_, record) => (
                <Space>
                  <Button type="link" onClick={() => openCreateModal(record.id)}>
                    新增子分类
                  </Button>
                  <Button
                    type="link"
                    onClick={() => {
                      setEditingCategory(record);
                      setModalOpen(true);
                      form.setFieldsValue({
                        name: record.name,
                        code: record.code,
                        description: record.description || '',
                        parent_id: record.parent_id || undefined,
                        sort_order: record.sort_order || 0,
                      });
                    }}
                  >
                    编辑
                  </Button>
                  <Popconfirm title="确认删除该分类吗？若存在子分类或商品引用将被阻止。" onConfirm={() => deleteMutation.mutate(record.id)}>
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
        title={editingCategory ? '编辑分类' : '新增分类'}
        open={modalOpen}
        onCancel={() => {
          setModalOpen(false);
          setEditingCategory(null);
          form.resetFields();
        }}
        onOk={() => form.submit()}
        confirmLoading={saveMutation.isPending}
      >
        <Form<ProductCategoryPayload>
          form={form}
          layout="vertical"
          onFinish={(values) =>
            saveMutation.mutate({
              ...values,
              description: values.description || '',
              parent_id: values.parent_id ?? null,
              sort_order: values.sort_order ?? 0,
            })
          }
        >
          <Form.Item label="父级分类" name="parent_id">
            <Select allowClear options={parentOptions} placeholder="不选择则为一级分类" />
          </Form.Item>
          <Form.Item label="分类名称" name="name" rules={[{ required: true, message: '请输入分类名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="分类编码" name="code" rules={[{ required: true, message: '请输入分类编码' }]}>
            <Input placeholder="例如 mobile-accessories" />
          </Form.Item>
          <Form.Item label="排序值" name="sort_order" rules={[{ required: true, message: '请输入排序值' }]}>
            <InputNumber min={0} precision={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="描述" name="description">
            <Input.TextArea rows={4} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
