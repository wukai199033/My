import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, Card, Descriptions, Drawer, Image, Input, Select, Space, Table, Tag, Typography } from 'antd';
import dayjs from 'dayjs';
import { reviewsAdminApi, type AdminReview, type ReviewStatus } from '../api';
import { appMessage } from '../feedback';

const reviewStatusOptions: Array<{ label: string; value: ReviewStatus }> = [
  { label: '已展示', value: 'published' },
  { label: '已隐藏', value: 'hidden' },
];

export default function ReviewAuditPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [status, setStatus] = useState<ReviewStatus | undefined>();
  const [selectedReview, setSelectedReview] = useState<AdminReview | null>(null);

  const reviewsQuery = useQuery({
    queryKey: ['admin-reviews', page, pageSize, keyword, status],
    queryFn: () => reviewsAdminApi.listReviews({ page, page_size: pageSize, keyword: keyword || undefined, status }),
  });

  const updateStatusMutation = useMutation({
    mutationFn: ({ reviewId, nextStatus }: { reviewId: number; nextStatus: ReviewStatus }) => reviewsAdminApi.updateReviewStatus(reviewId, nextStatus),
    onSuccess: () => {
      appMessage.success('评价状态已更新');
      queryClient.invalidateQueries({ queryKey: ['admin-reviews'] });
    },
  });

  const selectedReviewDetail = useMemo(
    () => reviewsQuery.data?.items.find((item) => item.id === selectedReview?.id) || selectedReview,
    [reviewsQuery.data?.items, selectedReview],
  );

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>评价审核</Typography.Title>
          <Typography.Paragraph type="secondary">查看用户商品评价，支持按关键字检索、查看详情并手动切换展示状态。</Typography.Paragraph>
        </div>
      </div>

      <Card>
        <Space wrap className="toolbar-row">
          <Input.Search allowClear placeholder="搜索商品名、评价内容、订单号、用户账号" onSearch={setKeyword} />
          <Select allowClear style={{ width: 160 }} placeholder="审核状态" value={status} onChange={setStatus} options={reviewStatusOptions} />
        </Space>
        <Table<AdminReview>
          rowKey="id"
          loading={reviewsQuery.isLoading}
          dataSource={reviewsQuery.data?.items || []}
          pagination={{
            current: page,
            pageSize,
            total: reviewsQuery.data?.total || 0,
            onChange: (nextPage, nextPageSize) => {
              setPage(nextPage);
              setPageSize(nextPageSize);
            },
          }}
          columns={[
            { title: '商品', dataIndex: 'product_name', width: 220 },
            { title: '用户', dataIndex: 'customer_name', render: (_, record) => `${record.customer_name}${record.customer_account ? ` / ${record.customer_account}` : ''}` },
            { title: '评分', dataIndex: 'rating', width: 90, render: (value: number) => `${value} 星` },
            { title: '点赞', dataIndex: 'like_count', width: 90 },
            { title: '状态', dataIndex: 'status', width: 110, render: (value: ReviewStatus) => <Tag color={value === 'published' ? 'green' : 'default'}>{value === 'published' ? '已展示' : '已隐藏'}</Tag> },
            { title: '创建时间', dataIndex: 'created_at', width: 180, render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm') },
            {
              title: '操作',
              key: 'actions',
              width: 220,
              render: (_, record) => (
                <Space>
                  <Button type="link" onClick={() => setSelectedReview(record)}>
                    查看详情
                  </Button>
                  <Button
                    type="link"
                    onClick={() => updateStatusMutation.mutate({ reviewId: record.id, nextStatus: record.status === 'published' ? 'hidden' : 'published' })}
                    loading={updateStatusMutation.isPending}
                  >
                    {record.status === 'published' ? '隐藏评价' : '恢复展示'}
                  </Button>
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Drawer
        title={selectedReviewDetail ? `评价详情 #${selectedReviewDetail.id}` : '评价详情'}
        width={720}
        open={Boolean(selectedReviewDetail)}
        onClose={() => setSelectedReview(null)}
      >
        {selectedReviewDetail ? (
          <Space direction="vertical" size="large" style={{ width: '100%' }}>
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="商品">{selectedReviewDetail.product_name}</Descriptions.Item>
              <Descriptions.Item label="订单号">{selectedReviewDetail.order_no}</Descriptions.Item>
              <Descriptions.Item label="用户">{selectedReviewDetail.customer_name}</Descriptions.Item>
              <Descriptions.Item label="账号">{selectedReviewDetail.customer_account || '-'}</Descriptions.Item>
              <Descriptions.Item label="评分">{selectedReviewDetail.rating} 星</Descriptions.Item>
              <Descriptions.Item label="点赞数">{selectedReviewDetail.like_count}</Descriptions.Item>
              <Descriptions.Item label="匿名">{selectedReviewDetail.is_anonymous ? '是' : '否'}</Descriptions.Item>
              <Descriptions.Item label="创建时间">{dayjs(selectedReviewDetail.created_at).format('YYYY-MM-DD HH:mm:ss')}</Descriptions.Item>
            </Descriptions>
            <Card size="small" title="评价内容">
              <Typography.Paragraph style={{ whiteSpace: 'pre-wrap', marginBottom: 0 }}>{selectedReviewDetail.content}</Typography.Paragraph>
            </Card>
            <Card size="small" title="评价图片">
              {selectedReviewDetail.images.length ? (
                <Space wrap>
                  {selectedReviewDetail.images.map((image) => (
                    <Image key={image} width={120} height={120} src={image} style={{ objectFit: 'cover' }} />
                  ))}
                </Space>
              ) : (
                <Typography.Text type="secondary">暂无图片</Typography.Text>
              )}
            </Card>
          </Space>
        ) : null}
      </Drawer>
    </div>
  );
}
