import { useEffect } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, Card, Form, Input, InputNumber, Space, Typography } from 'antd';
import { pagePreviewSettingsApi, type PagePreviewSettings } from '../api';
import { appMessage } from '../feedback';

export default function PagePreviewSettingsPage() {
  const queryClient = useQueryClient();
  const [form] = Form.useForm<PagePreviewSettings>();

  const settingsQuery = useQuery({
    queryKey: ['page-preview-settings'],
    queryFn: pagePreviewSettingsApi.getSettings,
  });

  useEffect(() => {
    if (settingsQuery.data) {
      form.setFieldsValue({
        h5_base_url: settingsQuery.data.h5_base_url || '',
        preview_token_ttl_seconds: settingsQuery.data.preview_token_ttl_seconds,
      });
    }
  }, [form, settingsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: (payload: PagePreviewSettings) => pagePreviewSettingsApi.updateSettings(payload),
    onSuccess: (data) => {
      appMessage.success('手机预览配置已保存');
      form.setFieldsValue({
        h5_base_url: data.h5_base_url || '',
        preview_token_ttl_seconds: data.preview_token_ttl_seconds,
      });
      queryClient.invalidateQueries({ queryKey: ['page-preview-settings'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '保存失败'),
  });

  return (
    <div className="page-shell">
      <Card>
        <Typography.Title level={3}>手机预览配置</Typography.Title>
        <Typography.Paragraph type="secondary">
          配置已部署的移动端地址后，页面装修保存即可生成草稿手机预览链接和二维码。
        </Typography.Paragraph>
        <Form<PagePreviewSettings>
          form={form}
          layout="vertical"
          initialValues={{ h5_base_url: '', preview_token_ttl_seconds: 1800 }}
          onFinish={(values) =>
            saveMutation.mutate({
              h5_base_url: values.h5_base_url?.trim() || null,
              preview_token_ttl_seconds: values.preview_token_ttl_seconds,
            })
          }
        >
          <Form.Item
            label="移动端地址"
            name="h5_base_url"
            rules={[
              {
                validator: async (_, value) => {
                  if (!value) {
                    return;
                  }
                  try {
                    const parsed = new URL(value);
                    if (!['http:', 'https:'].includes(parsed.protocol)) {
                      throw new Error('协议必须是 http 或 https');
                    }
                  } catch {
                    throw new Error('请输入完整的移动端地址，例如 https://商城示例.cn/storefront');
                  }
                },
              },
            ]}
            extra="示例：https://商城示例.cn/storefront"
          >
            <Input placeholder="https://商城示例.cn/storefront" />
          </Form.Item>
          <Form.Item label="预览链接有效期（秒）" name="preview_token_ttl_seconds" rules={[{ required: true, message: '请输入有效期' }]}>
            <InputNumber min={300} max={86400} precision={0} style={{ width: 220 }} />
          </Form.Item>
          <Space>
            <Button type="primary" htmlType="submit" loading={saveMutation.isPending || settingsQuery.isLoading}>
              保存配置
            </Button>
            <Button
              onClick={() =>
                form.setFieldsValue({
                  h5_base_url: settingsQuery.data?.h5_base_url || '',
                  preview_token_ttl_seconds: settingsQuery.data?.preview_token_ttl_seconds || 1800,
                })
              }
            >
              还原当前值
            </Button>
          </Space>
        </Form>
      </Card>
    </div>
  );
}
