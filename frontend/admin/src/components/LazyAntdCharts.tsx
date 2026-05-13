import { Suspense, lazy, type ComponentType, type ReactNode } from 'react';
import { Skeleton } from 'antd';

const ColumnChart = lazy(async () => ({
  default: (await import('@ant-design/charts')).Column as ComponentType<Record<string, unknown>>,
}));

const PieChart = lazy(async () => ({
  default: (await import('@ant-design/charts')).Pie as ComponentType<Record<string, unknown>>,
}));

export function LazyColumnChart(props: Record<string, unknown>) {
  return <ColumnChart {...props} />;
}

export function LazyPieChart(props: Record<string, unknown>) {
  return <PieChart {...props} />;
}

export function ChartSuspense({ children }: { children: ReactNode }) {
  return <Suspense fallback={<Skeleton active paragraph={{ rows: 6 }} />}>{children}</Suspense>;
}
