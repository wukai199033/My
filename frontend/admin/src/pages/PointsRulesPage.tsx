import { useEffect } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Alert, Button, Card, Form, InputNumber, Typography } from 'antd';
import { pointsRulesApi, type PointsRule, type PointsRuleUpdateItem } from '../api';
import { appMessage } from '../feedback';

interface PointsRulesFormValues {
  order_per_yuan?: number;
  sign_in_points?: number;
  [key: string]: number | undefined;
}

export default function PointsRulesPage() {
  const queryClient = useQueryClient();
  const [form] = Form.useForm<PointsRulesFormValues>();
  const pointsRulesQuery = useQuery({ queryKey: ['points-rules'], queryFn: pointsRulesApi.getRules });

  useEffect(() => {
    if (!pointsRulesQuery.data?.items) {
      return;
    }
    const values: PointsRulesFormValues = {};
    pointsRulesQuery.data.items.forEach((rule) => {
      const numericValue = Number(rule.rule_value);
      values[rule.rule_key] = Number.isNaN(numericValue) ? 0 : numericValue;
    });
    form.setFieldsValue(values);
  }, [form, pointsRulesQuery.data]);

  const saveMutation = useMutation({
    mutationFn: async (values: PointsRulesFormValues) => {
      const existingRules = pointsRulesQuery.data?.items || [];
      const payload: PointsRuleUpdateItem[] = existingRules.map((rule) => ({
        rule_key: rule.rule_key,
        rule_value: String(values[rule.rule_key] ?? 0),
        description: rule.description || undefined,
        enabled: rule.enabled,
      }));
      return pointsRulesApi.updateRules(payload);
    },
    onSuccess: () => {
      appMessage.success('积分规则已保存');
      queryClient.invalidateQueries({ queryKey: ['points-rules'] });
    },
  });

  const dynamicRules = (pointsRulesQuery.data?.items || []).filter((rule) => !['order_per_yuan', 'sign_in_points'].includes(rule.rule_key));

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>积分规则</Typography.Title>
          <Typography.Paragraph type="secondary">对接 `/api/settings/points-rules`，默认展示消费积分比例与签到积分，并兼容后端后续新增的动态规则。</Typography.Paragraph>
        </div>
      </div>
      <Card loading={pointsRulesQuery.isLoading}>
        <Form<PointsRulesFormValues> form={form} layout="vertical" onFinish={(values) => saveMutation.mutate(values)}>
          <Form.Item label="消费积分比例" name="order_per_yuan" rules={[{ required: true, message: '请输入消费积分比例' }]}>
            <InputNumber min={0} precision={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item label="签到积分" name="sign_in_points" rules={[{ required: true, message: '请输入签到积分' }]}>
            <InputNumber min={0} precision={0} style={{ width: '100%' }} />
          </Form.Item>
          {dynamicRules.length ? <Alert type="info" showIcon message="更多规则已按后端返回动态渲染，可直接编辑保存。" style={{ marginBottom: 16 }} /> : null}
          {dynamicRules.map((rule: PointsRule) => (
            <Form.Item key={rule.rule_key} label={rule.description || rule.rule_key} name={rule.rule_key} rules={[{ required: true, message: `请输入 ${rule.description || rule.rule_key}` }]}>
              <InputNumber min={0} precision={0} style={{ width: '100%' }} />
            </Form.Item>
          ))}
          <Button type="primary" onClick={() => form.submit()} loading={saveMutation.isPending}>
            保存规则
          </Button>
        </Form>
      </Card>
    </div>
  );
}
