import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { PlusOutlined } from '@ant-design/icons';
import { Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Space, Switch, Table, Tag, Typography } from 'antd';
import { memberLevelsApi, type MemberLevel, type MemberLevelPayload } from '../api';
import { appMessage } from '../feedback';

export default function MemberLevelsPage() {
  const queryClient = useQueryClient();
  const [modalOpen, setModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState<MemberLevel | null>(null);
  const [form] = Form.useForm<MemberLevelPayload>();

  const levelsQuery = useQuery({
    queryKey: ['member-levels'],
    queryFn: memberLevelsApi.listMemberLevels,
  });

  const saveMutation = useMutation({
    mutationFn: async (payload: MemberLevelPayload) => {
      if (editingItem) {
        return memberLevelsApi.updateMemberLevel(editingItem.id, payload);
      }
      return memberLevelsApi.createMemberLevel(payload);
    },
    onSuccess: () => {
      setModalOpen(false);
      setEditingItem(null);
      form.resetFields();
      appMessage.success('会员等级已保存');
      queryClient.invalidateQueries({ queryKey: ['member-levels'] });
      queryClient.invalidateQueries({ queryKey: ['customers'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (memberLevelId: number) => memberLevelsApi.deleteMemberLevel(memberLevelId),
    onSuccess: () => {
      appMessage.success('会员等级已删除');
      queryClient.invalidateQueries({ queryKey: ['member-levels'] });
      queryClient.invalidateQueries({ queryKey: ['customers'] });
    },
  });

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>会员等级配置</Typography.Title>
          <Typography.Paragraph type="secondary">统一维护 C 端会员等级、图标与积分门槛，保存后会同步影响客户端与客户列表展示。</Typography.Paragraph>
        </div>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            setEditingItem(null);
            form.setFieldsValue({ name: '', code: '', icon: 'user', min_points: 0, sort_order: 0, is_default: false, enabled: true });
            setModalOpen(true);
          }}
        >
          新增等级
        </Button>
      </div>
      <Card>
        <Table<MemberLevel>
          rowKey="id"
          loading={levelsQuery.isLoading}
          dataSource={levelsQuery.data || []}
          pagination={false}
          columns={[
            { title: '等级名称', dataIndex: 'name' },
            { title: '编码', dataIndex: 'code' },
            { title: '图标', dataIndex: 'icon', render: (value?: string | null) => value || '--' },
            { title: '升级门槛', dataIndex: 'min_points', render: (value: number) => `${value} 积分` },
            { title: '排序', dataIndex: 'sort_order' },
            { title: '默认', dataIndex: 'is_default', render: (value: boolean) => (value ? <Tag color="green">默认</Tag> : '--') },
            { title: '状态', dataIndex: 'enabled', render: (value: boolean) => <Tag color={value ? 'blue' : 'default'}>{value ? '启用' : '停用'}</Tag> },
            {
              title: '操作',
              key: 'actions',
              render: (_, record) => (
                <Space>
                  <Button
                    type="link"
                    onClick={() => {
                      setEditingItem(record);
                      form.setFieldsValue({
                        name: record.name,
                        code: record.code,
                        icon: record.icon || '',
                        min_points: record.min_points,
                        sort_order: record.sort_order,
                        is_default: record.is_default,
                        enabled: record.enabled,
                      });
                      setModalOpen(true);
                    }}
                  >
                    编辑
                  </Button>
                  <Popconfirm title="确认删除该等级吗？" onConfirm={() => deleteMutation.mutate(record.id)}>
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
        title={editingItem ? '编辑会员等级' : '新增会员等级'}
        open={modalOpen}
        onCancel={() => {
          setModalOpen(false);
          setEditingItem(null);
          form.resetFields();
        }}
        onOk={() => form.submit()}
        confirmLoading={saveMutation.isPending}
      >
        <Form<MemberLevelPayload> form={form} layout="vertical" onFinish={(values) => saveMutation.mutate(values)}>
          <Form.Item label="等级名称" name="name" rules={[{ required: true, message: '请输入等级名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="等级编码" name="code" rules={[{ required: true, message: '请输入等级编码' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="图标标识" name="icon">
            <Input placeholder="例如 user / star / crown" />
          </Form.Item>
          <Form.Item label="升级积分门槛" name="min_points" rules={[{ required: true, message: '请输入升级积分门槛' }]}>
            <InputNumber min={0} precision={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="排序" name="sort_order" rules={[{ required: true, message: '请输入排序值' }]}>
            <InputNumber min={0} precision={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="默认等级" name="is_default" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item label="启用状态" name="enabled" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
