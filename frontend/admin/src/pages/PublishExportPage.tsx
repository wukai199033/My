import { useMemo, useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import dayjs from 'dayjs';
import { Alert, App, Button, Card, Input, Space, Table, Tag, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { clientExportApi, pagesApi, siteSettingsApi, type PageEntity } from '../api';
import { getEnabledRouteBindings, getManagedPublishedPages } from '../sitePages';

function downloadBlob(blob: Blob, fileName: string) {
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export default function PublishExportPage() {
  const { message } = App.useApp();
  const [selectedSlugs, setSelectedSlugs] = useState<string[]>([]);

  const pagesQuery = useQuery({
    queryKey: ['publish-pages'],
    queryFn: () =>
      pagesApi.listPages({
        status: 'published',
        page: 1,
        page_size: 100,
        sort_by: 'updated_at',
        sort_order: 'desc',
      }),
  });
  const exportConfigQuery = useQuery({
    queryKey: ['client-export-config'],
    queryFn: clientExportApi.getConfigQuietly,
  });
  const siteSettingsQuery = useQuery({
    queryKey: ['site-settings', 'publish-export'],
    queryFn: siteSettingsApi.getSettingsQuietly,
  });

  const publishedPages = useMemo(
    () => getManagedPublishedPages(pagesQuery.data?.items || [], siteSettingsQuery.data?.route_bindings),
    [pagesQuery.data?.items, siteSettingsQuery.data?.route_bindings],
  );
  const allSlugs = useMemo(() => publishedPages.map((item) => item.published_slug || item.slug), [publishedPages]);
  const managedRouteCount = useMemo(() => getEnabledRouteBindings(siteSettingsQuery.data?.route_bindings).length, [siteSettingsQuery.data?.route_bindings]);
  const exportConfigErrorMessage = exportConfigQuery.error instanceof Error ? exportConfigQuery.error.message : '导出配置读取失败，请稍后重试';
  const siteSettingsErrorMessage = siteSettingsQuery.error instanceof Error ? siteSettingsQuery.error.message : '站点设置读取失败，已回退为全部已发布页面';

  const exportMutation = useMutation({
    mutationFn: () => clientExportApi.exportClient({ slugs: selectedSlugs.length ? selectedSlugs.map(String) : [] }),
    onSuccess: ({ blob, fileName }) => {
      downloadBlob(blob, fileName);
      message.success(`客户端导出成功，已下载 ${fileName}`);
    },
    onError: (error) => {
      message.error(error instanceof Error ? error.message : '客户端导出失败');
    },
  });

  const columns: ColumnsType<PageEntity> = [
    {
      title: '页面名称',
      dataIndex: 'name',
      render: (_, record) => (
        <Space direction="vertical" size={0}>
          <Typography.Text strong>{record.name}</Typography.Text>
          <Typography.Text type="secondary">ID: {record.id}</Typography.Text>
        </Space>
      ),
    },
    {
      title: 'Slug',
      key: 'slug',
      render: (_, record) => <Typography.Text code>{record.published_slug || record.slug}</Typography.Text>,
    },
    {
      title: '终端',
      dataIndex: 'terminal_type',
      render: (value: string) => <Tag color="blue">{value}</Tag>,
    },
    {
      title: '最后发布时间',
      dataIndex: 'published_at',
      render: (value?: string | null) => (value ? dayjs(value).format('YYYY-MM-DD HH:mm:ss') : '--'),
    },
    {
      title: '最近更新时间',
      dataIndex: 'updated_at',
      render: (value?: string | null) => (value ? dayjs(value).format('YYYY-MM-DD HH:mm:ss') : '--'),
    },
  ];

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>发布导出</Typography.Title>
          <Typography.Paragraph type="secondary">
            从当前站点启用中的页面生成完整 UniApp 客户端压缩包。未勾选页面时默认导出全部可导出页面。
          </Typography.Paragraph>
        </div>
        <Space>
          <Button onClick={() => setSelectedSlugs(allSlugs)}>全选</Button>
          <Button onClick={() => setSelectedSlugs([])}>清空选择</Button>
          <Button type="primary" loading={exportMutation.isPending} onClick={() => exportMutation.mutate()}>
            导出客户端
          </Button>
        </Space>
      </div>

      {exportConfigQuery.isError ? (
        <Alert
          type="warning"
          showIcon
          message="导出配置未完整"
          description={`${exportConfigErrorMessage}。当前已优先按访问地址自动推导 API 基址；如需固定导出地址，请补充后端环境变量 EXPORT_CLIENT_API_BASE_URL。`}
          style={{ marginBottom: 16 }}
        />
      ) : null}

      {siteSettingsQuery.isError ? (
        <Alert
          type="warning"
          showIcon
          message="站点设置读取失败"
          description={`${siteSettingsErrorMessage}。当前导出列表已自动回退为全部已发布页面。`}
          style={{ marginBottom: 16 }}
        />
      ) : null}

      <Card title="当前导出配置">
        <Space direction="vertical" size={12} style={{ width: '100%' }}>
          <div>
            <Typography.Text type="secondary">后端 API 地址</Typography.Text>
            <Input readOnly value={exportConfigQuery.data?.api_base_url || ''} placeholder={exportConfigQuery.isLoading ? '加载中...' : exportConfigQuery.isError ? '按当前访问地址自动推导' : ''} />
          </div>
          <div>
            <Typography.Text type="secondary">客户端模板目录</Typography.Text>
            <Input readOnly value={exportConfigQuery.data?.template_dir || ''} placeholder={exportConfigQuery.isLoading ? '加载中...' : ''} />
          </div>
        </Space>
      </Card>

      <Card
        title="已发布页面"
        extra={
          <Typography.Text type="secondary">
            已选择 {selectedSlugs.length} / {publishedPages.length} 个页面
          </Typography.Text>
        }
      >
        <Typography.Paragraph type="secondary">
          当前按站点设置中的启用路由同步展示{managedRouteCount ? `，共 ${managedRouteCount} 个有效页面入口` : ''}；旧的已发布页面不会再出现在导出列表中。
        </Typography.Paragraph>
        <Table<PageEntity>
          rowKey={(record) => record.published_slug || record.slug}
          loading={pagesQuery.isLoading || siteSettingsQuery.isLoading}
          dataSource={publishedPages}
          pagination={false}
          rowSelection={{
            selectedRowKeys: selectedSlugs,
            onChange: (keys) => setSelectedSlugs(keys.map(String)),
          }}
          columns={columns}
          locale={{ emptyText: '暂无可导出的已发布页面' }}
        />
      </Card>
    </div>
  );
}
