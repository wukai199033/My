import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { PlusOutlined } from '@ant-design/icons';
import { Alert, Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Switch, Table, Tag, Typography } from 'antd';
import { announcementsApi, type Announcement, type AnnouncementPayload, type AnnouncementReferencePage } from '../api';
import { appMessage } from '../feedback';

interface AnnouncementFormValues {
  content: string;
  link_type?: 'page' | 'url' | 'phone' | 'miniProgram';
  link_value?: string;
  sort_order: number;
  enabled: boolean;
}

export default function AnnouncementsPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [editingAnnouncement, setEditingAnnouncement] = useState<Announcement | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [referenceModalOpen, setReferenceModalOpen] = useState(false);
  const [selectedAnnouncement, setSelectedAnnouncement] = useState<Announcement | null>(null);
  const [form] = Form.useForm<AnnouncementFormValues>();

  const announcementsQuery = useQuery({
    queryKey: ['announcements-admin', page, pageSize],
    queryFn: () => announcementsApi.listAnnouncements({ page, page_size: pageSize, sort_by: 'sort_order', sort_order: 'asc' }),
  });
  const announcementReferencesQuery = useQuery({
    queryKey: ['announcement-references', selectedAnnouncement?.id],
    queryFn: () => announcementsApi.getAnnouncementReferences(selectedAnnouncement?.id as number),
    enabled: Boolean(selectedAnnouncement?.id && referenceModalOpen),
  });

  const saveMutation = useMutation({
    mutationFn: async (values: AnnouncementFormValues) => {
      const payload: AnnouncementPayload = {
        content: values.content,
        link: values.link_type && values.link_value ? { type: values.link_type, value: values.link_value } : null,
        sort_order: values.sort_order,
        enabled: values.enabled,
      };
      return editingAnnouncement
        ? announcementsApi.updateAnnouncement(editingAnnouncement.id, payload)
        : announcementsApi.createAnnouncement(payload);
    },
    onSuccess: () => {
      appMessage.success(editingAnnouncement ? '公告已更新' : '公告已创建');
      setModalOpen(false);
      setEditingAnnouncement(null);
      form.resetFields();
      queryClient.invalidateQueries({ queryKey: ['announcements-admin'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (announcement: Announcement) => announcementsApi.deleteAnnouncement(announcement.id),
    onSuccess: () => {
      appMessage.success('公告已删除');
      queryClient.invalidateQueries({ queryKey: ['announcements-admin'] });
    },
    onError: (error: unknown, announcement) => {
      const detail = (error as { response?: { data?: { detail?: { message?: string; references?: Array<{ page_name?: string; slug?: string }> } | string } } })
        .response?.data?.detail;
      if (detail && typeof detail === 'object' && Array.isArray(detail.references)) {
        const referenceText = detail.references
          .map((item) => `${item.page_name || '未命名页面'}(${item.slug || '-'})`)
          .join('、');
        appMessage.error(`${detail.message || '公告仍被页面引用'}：${referenceText}`);
        setSelectedAnnouncement(announcement);
        setReferenceModalOpen(true);
        return;
      }
      appMessage.error(typeof detail === 'string' ? detail : '公告删除失败');
    },
  });

  const moveMutation = useMutation({
    mutationFn: async ({ current, target }: { current: Announcement; target: Announcement }) => {
      await announcementsApi.updateAnnouncement(current.id, { sort_order: target.sort_order });
      return announcementsApi.updateAnnouncement(target.id, { sort_order: current.sort_order });
    },
    onSuccess: () => {
      appMessage.success('排序已更新');
      queryClient.invalidateQueries({ queryKey: ['announcements-admin'] });
    },
  });

  const items = announcementsQuery.data?.items || [];

  const openAnnouncementReferences = (announcement: Announcement) => {
    setSelectedAnnouncement(announcement);
    setReferenceModalOpen(true);
  };

  const previewAnnouncementLink = (announcement: Announcement) => {
    if (!announcement.link?.value) {
      appMessage.warning('该公告未配置跳转链接');
      return;
    }
    const href = announcement.link.type === 'phone' ? `tel:${announcement.link.value}` : announcement.link.value;
    window.open(href, '_blank', 'noopener,noreferrer');
  };

  const openEditorPage = (pageId: number) => {
    window.open(`/editor?pageId=${pageId}`, '_blank', 'noopener,noreferrer');
  };

  const openPublishedPreview = (reference: AnnouncementReferencePage) => {
    window.open(`/preview/${reference.page_id}`, '_blank', 'noopener,noreferrer');
  };

  const openPublicPage = (reference: AnnouncementReferencePage) => {
    window.open(`/pages/${reference.slug}`, '_blank', 'noopener,noreferrer');
  };

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>公告管理</Typography.Title>
          <Typography.Paragraph type="secondary">维护滚动通知公告，支持链接、启用状态、排序和删除确认。</Typography.Paragraph>
        </div>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => {
            setEditingAnnouncement(null);
            form.setFieldsValue({ content: '', link_type: 'page', link_value: '', sort_order: items.length, enabled: true });
            setModalOpen(true);
          }}
        >
          新增公告
        </Button>
      </div>

      <Card>
        <Table<Announcement>
          rowKey="id"
          loading={announcementsQuery.isLoading}
          dataSource={items}
          pagination={{
            current: page,
            pageSize,
            total: announcementsQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            { title: '内容', dataIndex: 'content' },
            {
              title: '链接',
              dataIndex: 'link',
              render: (value?: Announcement['link']) => (value?.type && value.value ? `${value.type} / ${value.value}` : '--'),
            },
            { title: '排序', dataIndex: 'sort_order' },
            { title: '启用', dataIndex: 'enabled', render: (value: boolean) => <Tag color={value ? 'green' : 'default'}>{value ? '启用' : '停用'}</Tag> },
            {
              title: '操作',
              key: 'actions',
              render: (_, record, index) => (
                <Space wrap>
                  <Button type="link" disabled={!record.link?.value} onClick={() => previewAnnouncementLink(record)}>
                    预览链接
                  </Button>
                  <Button type="link" onClick={() => openAnnouncementReferences(record)}>
                    查看引用
                  </Button>
                  <Button
                    type="link"
                    onClick={() => {
                      setEditingAnnouncement(record);
                      form.setFieldsValue({
                        content: record.content,
                        link_type: record.link?.type,
                        link_value: record.link?.value,
                        sort_order: record.sort_order,
                        enabled: record.enabled,
                      });
                      setModalOpen(true);
                    }}
                  >
                    编辑
                  </Button>
                  <Button
                    type="link"
                    disabled={index === 0}
                    loading={moveMutation.isPending}
                    onClick={() => {
                      const target = items[index - 1];
                      if (target) {
                        moveMutation.mutate({ current: record, target });
                      }
                    }}
                  >
                    上移
                  </Button>
                  <Button
                    type="link"
                    disabled={index === items.length - 1}
                    loading={moveMutation.isPending}
                    onClick={() => {
                      const target = items[index + 1];
                      if (target) {
                        moveMutation.mutate({ current: record, target });
                      }
                    }}
                  >
                    下移
                  </Button>
                  <Popconfirm title="确认删除该公告吗？" onConfirm={() => deleteMutation.mutate(record)}>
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
        width={720}
        title={editingAnnouncement ? '编辑公告' : '新增公告'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={saveMutation.isPending}
      >
        <Form<AnnouncementFormValues> form={form} layout="vertical" onFinish={(values) => saveMutation.mutate(values)}>
          <Form.Item label="公告内容" name="content" rules={[{ required: true, message: '请输入公告内容' }]}>
            <Input.TextArea rows={4} />
          </Form.Item>
          <Space size="middle" className="full-width" align="start">
            <Form.Item label="链接类型" name="link_type" style={{ flex: 1 }}>
              <Select allowClear options={[{ label: '页面', value: 'page' }, { label: '外链', value: 'url' }, { label: '拨号', value: 'phone' }, { label: '小程序', value: 'miniProgram' }]} />
            </Form.Item>
            <Form.Item label="链接值" name="link_value" style={{ flex: 2 }}>
              <Input placeholder="/pages/home 或 https://..." />
            </Form.Item>
          </Space>
          <Space size="middle" className="full-width" align="start">
            <Form.Item label="排序" name="sort_order" rules={[{ required: true, message: '请输入排序' }]}>
              <InputNumber min={0} precision={0} style={{ width: 180 }} />
            </Form.Item>
            <Form.Item label="启用状态" name="enabled" valuePropName="checked">
              <Switch />
            </Form.Item>
          </Space>
        </Form>
      </Modal>

      <Modal
        destroyOnHidden
        forceRender
        width={860}
        title={`公告引用详情${selectedAnnouncement ? ` - ${selectedAnnouncement.content.slice(0, 16)}` : ''}`}
        open={referenceModalOpen}
        footer={null}
        onCancel={() => {
          setReferenceModalOpen(false);
          setSelectedAnnouncement(null);
        }}
      >
        <Space direction="vertical" className="full-width" size="middle">
          <Alert
            type={announcementReferencesQuery.data?.can_delete === false ? 'warning' : 'info'}
            showIcon
            message={
              announcementReferencesQuery.data?.can_delete === false
                ? '当前公告启用中，且会被动态装修页面引用，暂不允许删除。'
                : '当前公告当前可删除。若后续启用，以下页面会引用该公告。'
            }
          />
          <Table<AnnouncementReferencePage>
            rowKey="page_id"
            loading={announcementReferencesQuery.isLoading}
            dataSource={announcementReferencesQuery.data?.references || []}
            pagination={false}
            locale={{ emptyText: '暂无动态装修引用页面' }}
            columns={[
              { title: '页面名称', dataIndex: 'page_name' },
              { title: '页面标识', dataIndex: 'slug' },
              { title: '状态', dataIndex: 'status', render: (value: string) => <Tag color={value === 'published' ? 'green' : value === 'draft' ? 'gold' : 'default'}>{value}</Tag> },
              { title: '引用来源', dataIndex: 'sources', render: (value: string[]) => value.join(' / ') },
              {
                title: '操作',
                key: 'actions',
                render: (_, record) => (
                  <Space wrap>
                    <Button type="link" onClick={() => openEditorPage(record.page_id)}>
                      打开编辑页
                    </Button>
                    <Button type="link" disabled={record.status !== 'published'} onClick={() => openPublishedPreview(record)}>
                      已发布预览
                    </Button>
                    <Button type="link" disabled={record.status !== 'published'} onClick={() => openPublicPage(record)}>
                      公开页面
                    </Button>
                  </Space>
                ),
              },
            ]}
          />
        </Space>
      </Modal>
    </div>
  );
}
