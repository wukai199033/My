import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Card, Col, Empty, Row, Skeleton, Statistic, Typography } from 'antd';
import { customersApi, formatCurrency, ordersApi, productsApi, promotionsApi } from '../api';
import { ChartSuspense, LazyColumnChart, LazyPieChart } from '../components/LazyAntdCharts';

export default function DashboardPage() {
  const ordersQuery = useQuery({
    queryKey: ['dashboard', 'orders'],
    queryFn: () => ordersApi.listOrders({ page: 1, page_size: 100, sort_by: 'created_at', sort_order: 'desc' }),
  });
  const productsQuery = useQuery({ queryKey: ['dashboard', 'products'], queryFn: () => productsApi.listProducts({ page: 1, page_size: 1 }) });
  const customersQuery = useQuery({ queryKey: ['dashboard', 'customers'], queryFn: () => customersApi.listCustomers({ page: 1, page_size: 1 }) });
  const promotionsQuery = useQuery({ queryKey: ['dashboard', 'promotions'], queryFn: () => promotionsApi.listPromotions({ page: 1, page_size: 1 }) });

  const metrics = useMemo(() => {
    const orders = ordersQuery.data?.items || [];
    const totalGmv = orders.reduce((sum, item) => sum + Number(item.payable_amount || 0), 0);
    const paidOrders = orders.filter((item) => item.payment_status === 'success').length;
    const conversionRate = orders.length ? ((paidOrders / orders.length) * 100).toFixed(2) : '0.00';

    return {
      totalGmv,
      orderCount: orders.length,
      paidOrders,
      conversionRate,
      productCount: productsQuery.data?.total || 0,
      customerCount: customersQuery.data?.total || 0,
      promotionCount: promotionsQuery.data?.total || 0,
    };
  }, [customersQuery.data?.total, ordersQuery.data?.items, productsQuery.data?.total, promotionsQuery.data?.total]);

  const statusChartData = useMemo(() => {
    const counter = new Map<string, number>();
    (ordersQuery.data?.items || []).forEach((order) => counter.set(order.status, (counter.get(order.status) || 0) + 1));
    return Array.from(counter.entries()).map(([status, value]) => ({ status, value }));
  }, [ordersQuery.data?.items]);

  const paymentChartData = useMemo(() => {
    const counter = new Map<string, number>();
    (ordersQuery.data?.items || []).forEach((order) => counter.set(order.payment_status, (counter.get(order.payment_status) || 0) + 1));
    return Array.from(counter.entries()).map(([type, value]) => ({ type, value }));
  }, [ordersQuery.data?.items]);

  const isLoading = ordersQuery.isLoading || productsQuery.isLoading || customersQuery.isLoading || promotionsQuery.isLoading;

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>数据看板</Typography.Title>
          <Typography.Paragraph type="secondary">通过订单、商品、客户、营销活动接口聚合 GMV、订单量与转化情况。</Typography.Paragraph>
        </div>
      </div>
      {isLoading ? (
        <Skeleton active paragraph={{ rows: 8 }} />
      ) : (
        <>
          <Row gutter={[16, 16]}>
            <Col xs={24} md={12} xl={6}>
              <Card>
                <Statistic title="GMV" value={formatCurrency(metrics.totalGmv)} />
              </Card>
            </Col>
            <Col xs={24} md={12} xl={6}>
              <Card>
                <Statistic title="订单量" value={metrics.orderCount} />
              </Card>
            </Col>
            <Col xs={24} md={12} xl={6}>
              <Card>
                <Statistic title="转化率" value={`${metrics.conversionRate}%`} />
              </Card>
            </Col>
            <Col xs={24} md={12} xl={6}>
              <Card>
                <Statistic title="促销活动" value={metrics.promotionCount} />
              </Card>
            </Col>
          </Row>
          <Row gutter={[16, 16]} className="metrics-grid-top">
            <Col xs={24} xl={12}>
              <Card title="订单状态分布">
                {statusChartData.length ? (
                  <ChartSuspense>
                    <LazyColumnChart data={statusChartData} xField="status" yField="value" colorField="status" />
                  </ChartSuspense>
                ) : (
                  <Empty description="暂无订单数据" />
                )}
              </Card>
            </Col>
            <Col xs={24} xl={12}>
              <Card title="支付状态分布">
                {paymentChartData.length ? (
                  <ChartSuspense>
                    <LazyPieChart data={paymentChartData} angleField="value" colorField="type" label={{ text: 'value' }} />
                  </ChartSuspense>
                ) : (
                  <Empty description="暂无支付数据" />
                )}
              </Card>
            </Col>
            <Col xs={24} md={12} xl={8}>
              <Card>
                <Statistic title="商品总数" value={metrics.productCount} />
              </Card>
            </Col>
            <Col xs={24} md={12} xl={8}>
              <Card>
                <Statistic title="客户总数" value={metrics.customerCount} />
              </Card>
            </Col>
            <Col xs={24} md={12} xl={8}>
              <Card>
                <Statistic title="已支付订单" value={metrics.paidOrders} />
              </Card>
            </Col>
          </Row>
        </>
      )}
    </div>
  );
}
