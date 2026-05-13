import { useEffect } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Button, Card, Form, Input, Skeleton, Switch, Typography } from 'antd';
import { pointsExchangeAdminApi, type PointsExchangeSettings } from '../api';
import { appMessage } from '../feedback';

export default function PointsExchangeSettingsPage() {
  const [form] = Form.useForm<PointsExchangeSettings>();
  const settingsQuery = useQuery({
    queryKey: ['points-exchange-settings'],
    queryFn: pointsExchangeAdminApi.getSettings,
  });
  const saveMutation = useMutation({
    mutationFn: (payload: PointsExchangeSettings) => pointsExchangeAdminApi.updateSettings(payload),
    onSuccess: (data) => {
      form.setFieldsValue(data);
      appMessage.success('积分兑换配置已更新');
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '保存失败'),
  });

  useEffect(() => {
    if (settingsQuery.data) {
      form.setFieldsValue(settingsQuery.data);
    }
  }, [form, settingsQuery.data]);

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>积分兑换配置</Typography.Title>
          <Typography.Paragraph type="secondary">
            控制积分商城开关与客户端展示的兑换规则说明文案。
          </Typography.Paragraph>
        </div>
      </div>
      <Card>
        {settingsQuery.isLoading ? (
          <Skeleton active paragraph={{ rows: 6 }} />
        ) : (
          <Form<PointsExchangeSettings> form={form} layout="vertical" onFinish={(values) => saveMutation.mutate(values)}>
            <Form.Item label="积分商城开关" name="enabled" valuePropName="checked">
              <Switch checkedChildren="开启" unCheckedChildren="关闭" />
            </Form.Item>
            <Form.Item label="兑换规则说明" name="rules_text">
              <Input.TextArea rows={8} placeholder="展示在客户端积分商城和商品详情的规则说明文案" />
            </Form.Item>
            <Button type="primary" htmlType="submit" loading={saveMutation.isPending}>
              保存配置
            </Button>
          </Form>
        )}
      </Card>
    </div>
  );
}
