import { DeleteOutlined, PlusOutlined } from '@ant-design/icons';
import { Button, Card, Segmented, Select, Space, Typography } from 'antd';
import type { SortOrder } from '../api';

export interface SortRule {
  field: string;
  order: SortOrder;
}

export interface SortOption {
  label: string;
  value: string;
}

interface MultiSortBuilderProps {
  title: string;
  options: SortOption[];
  value: SortRule[];
  onChange: (value: SortRule[]) => void;
  testIdPrefix?: string;
}

export function serializeSortRules(rules: SortRule[]) {
  return rules.map((item) => `${item.field}:${item.order}`).join(',');
}

export default function MultiSortBuilder({ title, options, value, onChange, testIdPrefix = 'multi-sort' }: MultiSortBuilderProps) {
  const updateRule = (index: number, patch: Partial<SortRule>) => {
    onChange(
      value.map((item, itemIndex) => {
        if (itemIndex !== index) {
          return item;
        }
        return { ...item, ...patch };
      }),
    );
  };

  const removeRule = (index: number) => {
    if (value.length === 1) {
      return;
    }
    onChange(value.filter((_, itemIndex) => itemIndex !== index));
  };

  const addRule = () => {
    const nextField = options.find((option) => !value.some((rule) => rule.field === option.value));
    if (!nextField) {
      return;
    }
    onChange([...value, { field: nextField.value, order: 'desc' }]);
  };

  return (
    <Card size="small" title={title}>
      <Space direction="vertical" style={{ width: '100%' }} size="middle">
        {value.map((rule, index) => (
          <Space key={`${rule.field}-${index}`} wrap align="center">
            <Typography.Text type="secondary">优先级 {index + 1}</Typography.Text>
            <Select
              data-testid={`${testIdPrefix}-field-${index}`}
              style={{ width: 180 }}
              value={rule.field}
              options={options.map((option) => ({
                ...option,
                disabled: option.value !== rule.field && value.some((item) => item.field === option.value),
              }))}
              onChange={(nextField) => updateRule(index, { field: nextField })}
            />
            <Segmented
              options={[
                { label: '降序', value: 'desc' },
                { label: '升序', value: 'asc' },
              ]}
              value={rule.order}
              onChange={(nextOrder) => updateRule(index, { order: nextOrder as SortOrder })}
            />
            <Button
              danger
              icon={<DeleteOutlined />}
              disabled={value.length === 1}
              onClick={() => removeRule(index)}
            >
              删除
            </Button>
          </Space>
        ))}
        <Space wrap>
          <Button icon={<PlusOutlined />} onClick={addRule} disabled={value.length >= options.length}>
            添加排序字段
          </Button>
          <Typography.Text type="secondary">排序优先级按上到下依次生效，支持单字段和多字段组合排序。</Typography.Text>
        </Space>
      </Space>
    </Card>
  );
}
