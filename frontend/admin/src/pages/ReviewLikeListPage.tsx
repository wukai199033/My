import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Card, Descriptions, Drawer, Input, Space, Table, Tag, Typography } from 'antd';
import dayjs from 'dayjs';
import { reviewLikesAdminApi, type AdminReviewLike } from '../api';
import MultiSortBuilder, { serializeSortRules, type SortRule } from '../components/MultiSortBuilder';

const reviewLikeSortOptions = [
  { label: '点赞时间', value: 'created_at' },
  { label: '点赞数', value: 'like_count' },
  { label: '评论 ID', value: 'review_id' },
  { label: '用户 ID', value: 'customer_id' },
  { label: '商品', value: 'product' },
  { label: '规格编码', value: 'sku' },
  { label: '规格', value: 'spec' },
];

export default function ReviewLikeListPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [keyword, setKeyword] = useState('');
  const [selectedItem, setSelectedItem] = useState<AdminReviewLike | null>(null);
  const [sortRules, setSortRules] = useState<SortRule[]>([{ field: 'created_at', order: 'desc' }]);
  const sort = useMemo(() => serializeSortRules(sortRules), [sortRules]);

  const reviewLikesQuery = useQuery({
    queryKey: ['admin-review-likes', page, pageSize, keyword, sort],
    queryFn: () =>
      reviewLikesAdminApi.listReviewLikes({
        page,
        page_size: pageSize,
        keyword: keyword || undefined,
        sort,
      }),
  });

  const selectedItemDetail = useMemo(
    () => reviewLikesQuery.data?.items.find((item) => item.id === selectedItem?.id) || selectedItem,
    [reviewLikesQuery.data?.items, selectedItem],
  );

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>评论点赞列表</Typography.Title>
          <Typography.Paragraph type="secondary">查看每一条点赞记录，支持按时间、点赞数、评论、用户、商品、规格编码和规格信息多字段组合排序。</Typography.Paragraph>
        </div>
      </div>

      <Space direction="vertical" size="middle" style={{ width: '100%' }}>
        <Card>
          <Space wrap className="toolbar-row">
            <Input.Search allowClear placeholder="搜索评论内容、商品、规格编码、用户账号" onSearch={setKeyword} />
          </Space>
        </Card>

        <MultiSortBuilder
          title="列表排序"
          options={reviewLikeSortOptions}
          value={sortRules}
          onChange={(nextRules) => {
            setPage(1);
            setSortRules(nextRules);
          }}
          testIdPrefix="review-like-sort"
        />

        <Card>
          <Table<AdminReviewLike>
            rowKey="id"
            loading={reviewLikesQuery.isLoading}
            dataSource={reviewLikesQuery.data?.items || []}
            pagination={{
              current: page,
              pageSize,
              total: reviewLikesQuery.data?.total || 0,
              onChange: (nextPage, nextPageSize) => {
                setPage(nextPage);
                setPageSize(nextPageSize);
              },
            }}
            columns={[
              { title: '点赞时间', dataIndex: 'created_at', width: 180, render: (value: string) => dayjs(value).format('YYYY-MM-DD HH:mm') },
              { title: '点赞数', dataIndex: 'like_count', width: 100 },
              { title: '评论 ID', dataIndex: 'review_id', width: 100 },
              { title: '用户 ID', dataIndex: 'customer_id', width: 100 },
              {
                title: '用户',
                dataIndex: 'customer_name',
                width: 180,
                render: (_, record) => `${record.customer_name}${record.customer_account ? ` / ${record.customer_account}` : ''}`,
              },
              { title: '商品', dataIndex: 'product_name', width: 180 },
              { title: '规格编码', dataIndex: 'sku_code', width: 140, render: (value?: string | null) => value || '-' },
              {
                title: '规格',
                dataIndex: 'spec_summary',
                render: (value?: string | null) => (value ? <Tag>{value}</Tag> : <Typography.Text type="secondary">默认规格</Typography.Text>),
              },
              {
                title: '操作',
                key: 'actions',
                width: 120,
                render: (_, record) => (
                  <Typography.Link onClick={() => setSelectedItem(record)}>
                    查看详情
                  </Typography.Link>
                ),
              },
            ]}
          />
        </Card>
      </Space>

      <Drawer
        title={selectedItemDetail ? `点赞记录 #${selectedItemDetail.id}` : '点赞记录'}
        width={720}
        open={Boolean(selectedItemDetail)}
        onClose={() => setSelectedItem(null)}
      >
        {selectedItemDetail ? (
          <Space direction="vertical" size="large" style={{ width: '100%' }}>
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="点赞时间">{dayjs(selectedItemDetail.created_at).format('YYYY-MM-DD HH:mm:ss')}</Descriptions.Item>
              <Descriptions.Item label="点赞数">{selectedItemDetail.like_count}</Descriptions.Item>
              <Descriptions.Item label="评论 ID">{selectedItemDetail.review_id}</Descriptions.Item>
              <Descriptions.Item label="用户 ID">{selectedItemDetail.customer_id}</Descriptions.Item>
              <Descriptions.Item label="用户">{selectedItemDetail.customer_name}</Descriptions.Item>
              <Descriptions.Item label="账号">{selectedItemDetail.customer_account || '-'}</Descriptions.Item>
              <Descriptions.Item label="商品">{selectedItemDetail.product_name}</Descriptions.Item>
              <Descriptions.Item label="规格编码">{selectedItemDetail.sku_code || '-'}</Descriptions.Item>
              <Descriptions.Item label="规格" span={2}>{selectedItemDetail.spec_summary || '默认规格'}</Descriptions.Item>
            </Descriptions>
            <Card size="small" title="评论内容">
              <Typography.Paragraph style={{ whiteSpace: 'pre-wrap', marginBottom: 0 }}>{selectedItemDetail.review_content}</Typography.Paragraph>
            </Card>
          </Space>
        ) : null}
      </Drawer>
    </div>
  );
}
