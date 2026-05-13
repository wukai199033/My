import { useQuery } from '@tanstack/react-query';
import { Card, Col, Progress, Row, Skeleton, Statistic, Table, Typography } from 'antd';
import { formatCurrency, pointsExchangeAdminApi, type PointsExchangeProductStatistic, type PointsExchangeUserDistributionBucket } from '../api';

export default function PointsExchangeDashboardPage() {
  const dashboardQuery = useQuery({
    queryKey: ['points-exchange-dashboard'],
    queryFn: pointsExchangeAdminApi.getDashboard,
  });

  const data = dashboardQuery.data;

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>积分兑换看板</Typography.Title>
          <Typography.Paragraph type="secondary">
            汇总积分发放、积分兑换、兑换转化率和用户积分分布，帮助运营团队跟踪兑换业务表现。
          </Typography.Paragraph>
        </div>
      </div>
      {dashboardQuery.isLoading || !data ? (
        <Skeleton active paragraph={{ rows: 10 }} />
      ) : (
        <>
          <Row gutter={[16, 16]}>
            <Col xs={24} md={12} xl={6}>
              <Card>
                <Statistic title="积分发放总量" value={data.issued_points_total} />
              </Card>
            </Col>
            <Col xs={24} md={12} xl={6}>
              <Card>
                <Statistic title="积分兑换总量" value={data.exchanged_points_total} />
              </Card>
            </Col>
            <Col xs={24} md={12} xl={6}>
              <Card>
                <Statistic title="兑换订单数" value={data.exchange_order_count} />
              </Card>
            </Col>
            <Col xs={24} md={12} xl={6}>
              <Card>
                <Statistic title="兑换转化率" value={`${data.exchange_conversion_rate}%`} />
              </Card>
            </Col>
          </Row>
          <Row gutter={[16, 16]} className="metrics-grid-top">
            <Col xs={24} xl={10}>
              <Card title="用户积分分布">
                <Table<PointsExchangeUserDistributionBucket>
                  rowKey="label"
                  pagination={false}
                  dataSource={data.user_distribution}
                  columns={[
                    { title: '积分区间', dataIndex: 'label' },
                    { title: '用户数', dataIndex: 'user_count' },
                    {
                      title: '占比',
                      dataIndex: 'percentage',
                      render: (value: number) => <Progress percent={value} size="small" />,
                    },
                  ]}
                />
              </Card>
            </Col>
            <Col xs={24} xl={14}>
              <Card title="兑换商品排行">
                <Table<PointsExchangeProductStatistic>
                  rowKey="product_id"
                  pagination={false}
                  dataSource={data.top_products}
                  columns={[
                    { title: '商品', dataIndex: 'product_name' },
                    { title: '兑换积分', dataIndex: 'exchange_points_total' },
                    { title: '订单数', dataIndex: 'order_count' },
                    { title: '兑换件数', dataIndex: 'quantity' },
                    {
                      title: '现金补差',
                      dataIndex: 'payable_amount',
                      render: (value) => formatCurrency(value),
                    },
                  ]}
                />
              </Card>
            </Col>
          </Row>
        </>
      )}
    </div>
  );
}
