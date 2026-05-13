import { useEffect } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Alert, Button, Card, Form, InputNumber, Typography } from 'antd';
import { orderFulfillmentSettingsApi } from '../api';
import { appMessage } from '../feedback';

interface FormValues {
  auto_confirm_days?: number;
}

export default function OrderFulfillmentSettingsPage() {
  const queryClient = useQueryClient();
  const [form] = Form.useForm<FormValues>();
  const settingsQuery = useQuery({ queryKey: ['order-fulfillment-settings'], queryFn: orderFulfillmentSettingsApi.getSettings });

  useEffect(() => {
    const rule = settingsQuery.data?.items.find((item) => item.rule_key === 'order_auto_confirm_days');
    if (!rule) {
      return;
    }
    form.setFieldsValue({ auto_confirm_days: Number(rule.rule_value || 7) });
  }, [form, settingsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: (values: FormValues) => orderFulfillmentSettingsApi.updateSettings({ auto_confirm_days: Number(values.auto_confirm_days || 7) }),
    onSuccess: () => {
      appMessage.success('订单履约设置已保存');
      queryClient.invalidateQueries({ queryKey: ['order-fulfillment-settings'] });
    },
  });

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>订单履约设置</Typography.Title>
          <Typography.Paragraph type="secondary">配置待收货订单的自动确认收货期限。系统会每 5 分钟扫描一次已发货订单，到期后自动确认收货并写入审计日志。</Typography.Paragraph>
        </div>
      </div>
      <Card loading={settingsQuery.isLoading}>
        <Alert type="info" showIcon message="自动确认范围为 1-30 天，默认 7 天。若订单存在进行中的售后单，系统会跳过自动确认。" style={{ marginBottom: 16 }} />
        <Form<FormValues> form={form} layout="vertical" onFinish={(values) => saveMutation.mutate(values)}>
          <Form.Item label="自动确认收货期限（天）" name="auto_confirm_days" rules={[{ required: true, message: '请输入自动确认收货天数' }]}>
            <InputNumber min={1} max={30} precision={0} style={{ width: '100%' }} />
          </Form.Item>
          <Button type="primary" loading={saveMutation.isPending} onClick={() => form.submit()}>
            保存设置
          </Button>
        </Form>
      </Card>
    </div>
  );
}
