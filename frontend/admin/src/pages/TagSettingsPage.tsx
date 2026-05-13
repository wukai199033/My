import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { PlusOutlined } from '@ant-design/icons';
import { Button, Card, Form, Input, Modal, Popconfirm, Space, Table, Tag, Typography } from 'antd';
import { tagsApi, type TagLibrary, type TagLibraryPayload } from '../api';
import { appMessage } from '../feedback';

const PRESET_COLORS = ['blue', 'green', 'gold', 'red', 'purple', 'magenta', '#1677ff', '#13c2c2', '#fa541c'];

export default function TagSettingsPage() {
  const queryClient = useQueryClient();
  const [keyword, setKeyword] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editingTag, setEditingTag] = useState<TagLibrary | null>(null);
  const [selectedColor, setSelectedColor] = useState('blue');
  const [form] = Form.useForm<TagLibraryPayload>();

  const tagsQuery = useQuery({
    queryKey: ['settings-tags', keyword],
    queryFn: () => tagsApi.listTags({ keyword, page: 1, page_size: 100, sort_by: 'id', sort_order: 'desc' }),
  });

  const saveMutation = useMutation({
    mutationFn: async (payload: TagLibraryPayload) => {
      if (editingTag) {
        return tagsApi.updateTag(editingTag.id, payload);
      }
      return tagsApi.createTag(payload);
    },
    onSuccess: () => {
      setModalOpen(false);
      setEditingTag(null);
      setSelectedColor('blue');
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['settings-tags'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '标签保存失败'),
  });

  const deleteMutation = useMutation({
    mutationFn: (tagId: number) => tagsApi.deleteTag(tagId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['settings-tags'] }),
  });

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>标签管理</Typography.Title>
          <Typography.Paragraph type="secondary">统一维护标签库，供装修组件与其他业务场景复用。</Typography.Paragraph>
        </div>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            setEditingTag(null);
            setModalOpen(true);
            setSelectedColor('blue');
            form.setFieldsValue({ name: '', description: '' });
          }}
        >
          新增标签
        </Button>
      </div>

      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search allowClear placeholder="搜索标签名称或描述" onSearch={setKeyword} />
        </Space>
        <Table<TagLibrary>
          rowKey="id"
          loading={tagsQuery.isLoading}
          dataSource={tagsQuery.data?.items || []}
          pagination={false}
          columns={[
            { title: '名称', dataIndex: 'name' },
            {
              title: '颜色',
              dataIndex: 'color',
              render: (value: string) => (
                <Space>
                  <Tag color={value}>{value}</Tag>
                  <span
                    style={{
                      width: 18,
                      height: 18,
                      borderRadius: 999,
                      display: 'inline-block',
                      background: value.startsWith('#') ? value : undefined,
                      border: '1px solid #f0f0f0',
                    }}
                  />
                </Space>
              ),
            },
            { title: '描述', dataIndex: 'description', render: (value?: string | null) => value || '--' },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space>
                  <Button
                    type="link"
                    onClick={() => {
                      setEditingTag(record);
                      setModalOpen(true);
                      setSelectedColor(record.color);
                      form.setFieldsValue({
                        name: record.name,
                        description: record.description || '',
                      });
                    }}
                  >
                    编辑
                  </Button>
                  <Popconfirm title="确认删除该标签吗？" onConfirm={() => deleteMutation.mutate(record.id)}>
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
        title={editingTag ? '编辑标签' : '新增标签'}
        open={modalOpen}
        onCancel={() => {
          setModalOpen(false);
          setEditingTag(null);
          setSelectedColor('blue');
          form.resetFields();
        }}
        onOk={() => form.submit()}
        confirmLoading={saveMutation.isPending}
      >
        <Form<TagLibraryPayload>
          form={form}
          layout="vertical"
          onFinish={(values) => {
            if (!selectedColor.trim()) {
              appMessage.error('请输入颜色');
              return;
            }
            saveMutation.mutate({ ...values, color: selectedColor.trim() });
          }}
        >
          <Form.Item label="标签名称" name="name" rules={[{ required: true, message: '请输入标签名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="颜色" required>
            <Input value={selectedColor} onChange={(event) => setSelectedColor(event.target.value)} placeholder="预设色名或 #1677ff" />
          </Form.Item>
          <Space wrap style={{ marginBottom: 12 }}>
            {PRESET_COLORS.map((color) => (
              <button
                key={color}
                type="button"
                onClick={() => setSelectedColor(color)}
                style={{
                  cursor: 'pointer',
                  border: selectedColor === color ? '1px solid #1677ff' : '1px solid #d9d9d9',
                  borderRadius: 16,
                  padding: '2px 10px',
                  background: selectedColor === color ? '#e6f4ff' : '#fff',
                  color: '#000000d9',
                }}
              >
                <span
                  style={{
                    display: 'inline-block',
                    width: 10,
                    height: 10,
                    borderRadius: '50%',
                    background: color.startsWith('#') ? color : undefined,
                    marginRight: 6,
                    border: color.startsWith('#') ? '1px solid #f0f0f0' : undefined,
                  }}
                />
                {color}
              </button>
            ))}
          </Space>
          <Form.Item label="描述" name="description">
            <Input.TextArea rows={4} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
