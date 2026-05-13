import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, Card, Descriptions, Drawer, Image, Input, Select, Space, Table, Tag, Typography } from 'antd';
import dayjs from 'dayjs';
import { customerServiceApi, feedbacksAdminApi, type AdminFeedback, type FeedbackStatus } from '../api';
import MultiSortBuilder, { serializeSortRules, type SortRule } from '../components/MultiSortBuilder';
import { appMessage } from '../feedback';

const feedbackStatusOptions: Array<{ label: string; value: FeedbackStatus }> = [
  { label: '待处理', value: 'submitted' },
  { label: '处理中', value: 'processing' },
  { label: '已解决', value: 'resolved' },
];

const feedbackTypeOptions = [
  { label: '建议', value: 'suggestion' },
  { label: '问题反馈', value: 'bug' },
  { label: '其他', value: 'other' },
] as const;

const feedbackSortOptions = [
  { label: '反馈时间', value: 'created_at' },
  { label: '处理状态', value: 'status' },
  { label: '用户 ID', value: 'customer_id' },
  { label: '反馈类型', value: 'type' },
  { label: '反馈 ID', value: 'id' },
];

export default function FeedbackHandlePage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [status, setStatus] = useState<FeedbackStatus | undefined>();
  const [feedbackType, setFeedbackType] = useState<AdminFeedback['type'] | undefined>();
  const [selectedFeedback, setSelectedFeedback] = useState<AdminFeedback | null>(null);
  const [replyContent, setReplyContent] = useState('');
  const [sortRules, setSortRules] = useState<SortRule[]>([{ field: 'created_at', order: 'desc' }]);
  const sort = useMemo(() => serializeSortRules(sortRules), [sortRules]);

  const feedbacksQuery = useQuery({
    queryKey: ['admin-feedbacks', page, pageSize, keyword, status, feedbackType, sort],
    queryFn: () =>
      feedbacksAdminApi.listFeedbacks({
        page,
        page_size: pageSize,
        keyword: keyword || undefined,
        status,
        feedback_type: feedbackType,
        sort,
      }),
    refetchInterval: 3000,
  });

  const updateStatusMutation = useMutation({
    mutationFn: ({ feedbackId, nextStatus }: { feedbackId: number; nextStatus: FeedbackStatus }) => feedbacksAdminApi.updateFeedbackStatus(feedbackId, nextStatus),
    onSuccess: () => {
      appMessage.success('反馈状态已更新');
      queryClient.invalidateQueries({ queryKey: ['admin-feedbacks'] });
    },
  });
  const replyMutation = useMutation({
    mutationFn: async ({ feedback, nextStatus }: { feedback: AdminFeedback; nextStatus: FeedbackStatus }) => {
      const content = replyContent.trim();
      if (!content) {
        throw new Error('请输入回复内容');
      }
      const conversation = await customerServiceApi.createConversation({
        customer_id: feedback.customer_id,
        visitor_identifier: `customer_${feedback.customer_id}`,
      });
      await customerServiceApi.createMessage(conversation.id, {
        content: `【反馈处理】${content}`,
        message_type: 'text',
        client_message_id: `feedback-reply-${feedback.id}-${Date.now()}`,
      });
      return feedbacksAdminApi.updateFeedbackStatus(feedback.id, nextStatus);
    },
    onSuccess: () => {
      appMessage.success('反馈回复已发送，并同步更新状态');
      setReplyContent('');
      queryClient.invalidateQueries({ queryKey: ['admin-feedbacks'] });
    },
  });

  const selectedFeedbackDetail = useMemo(
    () => feedbacksQuery.data?.items.find((item) => item.id === selectedFeedback?.id) || selectedFeedback,
    [feedbacksQuery.data?.items, selectedFeedback],
  );

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>意见反馈管理</Typography.Title>
          <Typography.Paragraph type="secondary">集中处理用户意见反馈，支持按状态、类型和多字段排序查看处理优先级。</Typography.Paragraph>
        </div>
      </div>

      <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search allowClear placeholder="搜索反馈内容、用户姓名、账号" onSearch={setKeyword} />
          <Select allowClear style={{ width: 160 }} placeholder="处理状态" value={status} onChange={setStatus} options={feedbackStatusOptions} />
          <Select allowClear style={{ width: 160 }} placeholder="反馈类型" value={feedbackType} onChange={setFeedbackType} options={feedbackTypeOptions as unknown as Array<{ label: string; value: string }>} />
        </Space>
      </Card>
      <MultiSortBuilder
        title="列表排序"
        options={feedbackSortOptions}
        value={sortRules}
        onChange={(nextRules) => {
          setPage(1);
          setSortRules(nextRules);
        }}
        testIdPrefix="feedback-sort"
      />
      <Card>
      <Table<AdminFeedback>
          rowKey="id"
          loading={feedbacksQuery.isLoading}
          dataSource={feedbacksQuery.data?.items || []}
          pagination={{
            current: page,
            pageSize,
            total: feedbacksQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            { title: '用户', dataIndex: 'customer_name', render: (_, record) => `${record.customer_name}${record.customer_account ? ` / ${record.customer_account}` : ''}` },
            { title: '类型', dataIndex: 'type', width: 100, render: (value: AdminFeedback['type']) => feedbackTypeOptions.find((item) => item.value === value)?.label || value },
            { title: '联系方式', dataIndex: 'contact', width: 180, render: (value?: string | null) => value || '-' },
            { title: '状态', dataIndex: 'status', width: 120, render: (value: FeedbackStatus) => <Tag color={value === 'resolved' ? 'green' : value === 'processing' ? 'blue' : 'gold'}>{feedbackStatusOptions.find((item) => item.value === value)?.label || value}</Tag> },
            { title: '提交时间', dataIndex: 'created_at', width: 180, render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm') },
            {
              title: '操作',
              key: 'actions',
              width: 240,
              render: (_, record) => (
                <Space>
                  <Button type="link" onClick={() => {
                    setSelectedFeedback(record);
                    setReplyContent('');
                  }}>
                    查看详情
                  </Button>
                  {record.status !== 'processing' ? (
                    <Button type="link" onClick={() => updateStatusMutation.mutate({ feedbackId: record.id, nextStatus: 'processing' })} loading={updateStatusMutation.isPending}>
                      标记处理中
                    </Button>
                  ) : null}
                  {record.status !== 'resolved' ? (
                    <Button type="link" onClick={() => updateStatusMutation.mutate({ feedbackId: record.id, nextStatus: 'resolved' })} loading={updateStatusMutation.isPending}>
                      标记已解决
                    </Button>
                  ) : null}
                </Space>
              ),
            },
          ]}
        />
      </Card>
      </Space>

      <Drawer
        title={selectedFeedbackDetail ? `反馈详情 #${selectedFeedbackDetail.id}` : '反馈详情'}
        width={720}
        open={Boolean(selectedFeedbackDetail)}
        onClose={() => setSelectedFeedback(null)}
      >
        {selectedFeedbackDetail ? (
          <Space direction="vertical" size="large" style={{ width: '100%' }}>
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="用户">{selectedFeedbackDetail.customer_name}</Descriptions.Item>
              <Descriptions.Item label="账号">{selectedFeedbackDetail.customer_account || '-'}</Descriptions.Item>
              <Descriptions.Item label="类型">{feedbackTypeOptions.find((item) => item.value === selectedFeedbackDetail.type)?.label || selectedFeedbackDetail.type}</Descriptions.Item>
              <Descriptions.Item label="联系方式">{selectedFeedbackDetail.contact || '-'}</Descriptions.Item>
              <Descriptions.Item label="状态">{feedbackStatusOptions.find((item) => item.value === selectedFeedbackDetail.status)?.label || selectedFeedbackDetail.status}</Descriptions.Item>
              <Descriptions.Item label="提交时间">{dayjs(selectedFeedbackDetail.created_at).format('YYYY-MM-DD HH:mm:ss')}</Descriptions.Item>
            </Descriptions>
            <Card size="small" title="反馈内容">
              <Typography.Paragraph style={{ whiteSpace: 'pre-wrap', marginBottom: 0 }}>{selectedFeedbackDetail.content}</Typography.Paragraph>
            </Card>
            <Card size="small" title="反馈图片">
              {selectedFeedbackDetail.images.length ? (
                <Space wrap>
                  {selectedFeedbackDetail.images.map((image) => (
                    <Image key={image} width={120} height={120} src={image} style={{ objectFit: 'cover' }} />
                  ))}
                </Space>
              ) : (
                <Typography.Text type="secondary">暂无图片</Typography.Text>
              )}
            </Card>
            <Card size="small" title="处理回复">
              <Space direction="vertical" size="middle" style={{ width: '100%' }}>
                <Input.TextArea rows={4} value={replyContent} onChange={(event) => setReplyContent(event.target.value)} placeholder="输入处理结果、补偿说明或后续跟进信息，发送后会实时推送到该用户客户端客服会话。" />
                <Space wrap>
                  <Button
                    type="primary"
                    loading={replyMutation.isPending}
                    onClick={() => replyMutation.mutate({ feedback: selectedFeedbackDetail, nextStatus: 'processing' })}
                  >
                    回复并标记处理中
                  </Button>
                  <Button
                    loading={replyMutation.isPending}
                    onClick={() => replyMutation.mutate({ feedback: selectedFeedbackDetail, nextStatus: 'resolved' })}
                  >
                    回复并标记已解决
                  </Button>
                </Space>
              </Space>
            </Card>
          </Space>
        ) : null}
      </Drawer>
    </div>
  );
}
