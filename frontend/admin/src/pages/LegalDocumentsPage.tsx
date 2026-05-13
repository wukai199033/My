import { useEffect } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, Card, Form, Input, Space, Tabs, Typography } from 'antd';
import { EyeOutlined } from '@ant-design/icons';
import { siteSettingsApi, type SiteLegalDocumentItem } from '../api';
import { appMessage } from '../feedback';

const STOREFRONT_BASE = (import.meta as any).env?.VITE_STOREFRONT_BASE_URL || 'http://localhost:3001';

function openLegalPreview(docKey: string) {
  const url = `${STOREFRONT_BASE}/#/pages/legal/document?key=${docKey}`;
  window.open(url, '_blank', 'noopener,noreferrer');
}

function LegalDocForm({ docKey, label }: { docKey: string; label: string }) {
  const titleName = [docKey, 'title'];
  const contentName = [docKey, 'content'];

  return (
    <>
      <Form.Item name={titleName} label="协议标题" rules={[{ required: true, message: '请输入协议标题' }]}>
        <Input placeholder={`请输入${label}标题`} maxLength={100} showCount />
      </Form.Item>
      <Form.Item
        name={contentName}
        label={
          <Space>
            <span>协议内容</span>
            <Button
              type="link"
              size="small"
              icon={<EyeOutlined />}
              onClick={() => openLegalPreview(docKey)}
              style={{ padding: 0 }}
            >
              预览效果
            </Button>
          </Space>
        }
        rules={[{ required: true, message: '请输入协议内容' }]}
      >
        <Input.TextArea rows={16} placeholder={`请输入${label}内容，支持纯文本`} showCount maxLength={10000} />
      </Form.Item>
    </>
  );
}

const TAB_ITEMS = [
  { key: 'userAgreement', label: '用户协议' },
  { key: 'privacyPolicy', label: '隐私政策' },
  { key: 'platformServiceTerms', label: '平台服务条款' },
];

export default function LegalDocumentsPage() {
  const queryClient = useQueryClient();
  const [form] = Form.useForm();

  const settingsQuery = useQuery({
    queryKey: ['site-settings'],
    queryFn: siteSettingsApi.getSettingsQuietly,
  });

  useEffect(() => {
    if (settingsQuery.data?.legal_documents) {
      form.setFieldsValue({
        userAgreement: settingsQuery.data.legal_documents.userAgreement,
        privacyPolicy: settingsQuery.data.legal_documents.privacyPolicy,
        platformServiceTerms: settingsQuery.data.legal_documents.platformServiceTerms,
      });
    }
  }, [form, settingsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: async (legalDocs: {
      userAgreement: SiteLegalDocumentItem;
      privacyPolicy: SiteLegalDocumentItem;
      platformServiceTerms: SiteLegalDocumentItem;
    }) => {
      const current = await siteSettingsApi.getSettingsQuietly();
      const payload = {
        ...current,
        legal_documents: legalDocs,
      };
      return siteSettingsApi.updateSettings(payload);
    },
    onSuccess: () => {
      appMessage.success('协议内容已保存');
      queryClient.invalidateQueries({ queryKey: ['site-settings'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '保存失败'),
  });

  return (
    <div className="page-shell">
      <Card>
        <Typography.Title level={3}>用户协议管理</Typography.Title>
        <Typography.Paragraph type="secondary">
          编辑用户协议、隐私政策和平台服务条款的内容。保存后将在客户端登录页面展示。
        </Typography.Paragraph>

        <Form
          form={form}
          layout="vertical"
          onFinish={(values) => {
            saveMutation.mutate({
              userAgreement: values.userAgreement as SiteLegalDocumentItem,
              privacyPolicy: values.privacyPolicy as SiteLegalDocumentItem,
              platformServiceTerms: values.platformServiceTerms as SiteLegalDocumentItem,
            });
          }}
        >
          <Tabs
            items={TAB_ITEMS.map((tab) => ({
              key: tab.key,
              label: tab.label,
              children: <LegalDocForm docKey={tab.key} label={tab.label} />,
            }))}
          />

          <Space style={{ marginTop: 16 }}>
            <Button type="primary" htmlType="submit" loading={saveMutation.isPending || settingsQuery.isLoading}>
              保存全部协议
            </Button>
            <Button
              onClick={() => {
                if (settingsQuery.data?.legal_documents) {
                  form.setFieldsValue({
                    userAgreement: settingsQuery.data.legal_documents.userAgreement,
                    privacyPolicy: settingsQuery.data.legal_documents.privacyPolicy,
                    platformServiceTerms: settingsQuery.data.legal_documents.platformServiceTerms,
                  });
                }
              }}
            >
              还原当前值
            </Button>
          </Space>
        </Form>
      </Card>
    </div>
  );
}