import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, Card, Form, Input, Modal, Popconfirm, Select, Space, Tag, Typography } from 'antd';
import { useNavigate } from 'react-router-dom';
import { pagesApi, slugify, templatesApi, type TerminalType } from '../api';
import { appMessage } from '../feedback';
import {
  buildTemplateDefaultSchema,
  buildVariantPageSeed,
  DEFAULT_TEMPLATE_NAVIGATION,
  getTemplateDisplayName,
  getTemplateOptionLabel,
  TEMPLATE_CATEGORY_OPTIONS,
  TEMPLATE_VARIANT_OPTIONS,
  type TemplateCategory,
  type TemplateVariant,
} from '../pageTemplateDefaults';

type InstantiateFormValues = {
  template_id: number;
  name: string;
  slug: string;
  terminal_type: TerminalType;
};

type BlankTemplateFormValues = {
  name: string;
  description?: string;
  category: TemplateCategory;
  variant: TemplateVariant;
};

const TEMPLATE_CATEGORY_FILTER_OPTIONS = [{ label: '全部类型', value: 'all' }, ...TEMPLATE_CATEGORY_OPTIONS];
const TEMPLATE_VARIANT_FILTER_OPTIONS = [{ label: '全部变体', value: 'all' }, ...TEMPLATE_VARIANT_OPTIONS];

export default function TemplateManagerPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [instantiateOpen, setInstantiateOpen] = useState(false);
  const [blankTemplateOpen, setBlankTemplateOpen] = useState(false);
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [variantFilter, setVariantFilter] = useState('all');
  const [instantiateForm] = Form.useForm<InstantiateFormValues>();
  const [blankTemplateForm] = Form.useForm<BlankTemplateFormValues>();

  const templatesQuery = useQuery({
    queryKey: ['page-templates'],
    queryFn: () => templatesApi.listTemplates({ page: 1, page_size: 100 }),
  });
  const pagesQuery = useQuery({
    queryKey: ['pages', 'templates-source'],
    queryFn: () => pagesApi.listPages({ page: 1, page_size: 100 }),
  });

  const instantiateMutation = useMutation({
    mutationFn: async (values: InstantiateFormValues) =>
      pagesApi.createPageFromTemplate({
        template_id: values.template_id,
        page_name: values.name,
        slug: values.slug,
        terminal_type: values.terminal_type,
      }),
    onSuccess: (page) => {
      appMessage.success('模板已应用为新页面');
      setInstantiateOpen(false);
      queryClient.invalidateQueries({ queryKey: ['pages'] });
      navigate(`/editor?mode=page&id=${page.id}`);
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '模板应用失败'),
  });

  const deleteMutation = useMutation({
    mutationFn: (templateId: number) => templatesApi.deleteTemplate(templateId),
    onSuccess: () => {
      appMessage.success('模板已删除');
      queryClient.invalidateQueries({ queryKey: ['page-templates'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '模板删除失败'),
  });

  const createBlankTemplateMutation = useMutation({
    mutationFn: async (values: BlankTemplateFormValues) =>
      templatesApi.saveTemplate({
        name: values.name,
        description: values.description,
        category: values.category,
        variant: values.variant,
        page_schema: buildTemplateDefaultSchema(values.category, values.variant, values.name),
        template_navigation: DEFAULT_TEMPLATE_NAVIGATION,
      }),
    onSuccess: (template, values) => {
      appMessage.success('空白模板已创建');
      setBlankTemplateOpen(false);
      queryClient.invalidateQueries({ queryKey: ['page-templates'] });
      navigate(`/editor?mode=template&id=${template.id}&category=${encodeURIComponent(template.category || values.category)}&variant=${encodeURIComponent(template.variant || values.variant)}`);
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '空白模板创建失败'),
  });

  const templateOptions = (templatesQuery.data?.items || []).map((item) => ({ label: getTemplateOptionLabel(item), value: item.id }));
  const pageById = new Map((pagesQuery.data?.items || []).map((item) => [item.id, item]));
  const templateItems = (templatesQuery.data?.items || []).filter((item) => {
    const categoryMatched = categoryFilter === 'all' || item.category === categoryFilter;
    const variantMatched = variantFilter === 'all' || (item.variant || 'default') === variantFilter;
    return categoryMatched && variantMatched;
  });

  return (
    <div className="page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>模板管理</Typography.Title>
          <Typography.Paragraph type="secondary">保存并复用首页、分类页、活动页等装修模板，支持一键实例化为新页面。</Typography.Paragraph>
        </div>
        <Space>
          <Select value={categoryFilter} style={{ minWidth: 140 }} options={TEMPLATE_CATEGORY_FILTER_OPTIONS} onChange={setCategoryFilter} />
          <Select value={variantFilter} style={{ minWidth: 140 }} options={TEMPLATE_VARIANT_FILTER_OPTIONS} onChange={setVariantFilter} />
          <Button
            onClick={() => {
              blankTemplateForm.resetFields();
              const defaultName = getTemplateDisplayName('home', 'default');
              blankTemplateForm.setFieldsValue({
                category: 'home',
                variant: 'default',
                name: defaultName,
                description: `${defaultName} 的空白运营模板`,
              });
              setBlankTemplateOpen(true);
            }}
          >
            新建空白模板
          </Button>
          <Button
            type="primary"
            onClick={() => {
              instantiateForm.resetFields();
              instantiateForm.setFieldsValue({ terminal_type: 'mobile' });
              setInstantiateOpen(true);
            }}
          >
            从模板新建页面
          </Button>
        </Space>
      </div>

      <Card title="系统与业务模板">
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))',
            gap: 16,
          }}
        >
          {templateItems.map((record) => {
            const page = record.source_page_id ? pageById.get(record.source_page_id) : undefined;
            const schema = record.page_schema || record.template_schema;
            return (
              <Card
                key={record.id}
                cover={record.preview_image ? <img src={record.preview_image} alt={record.name} style={{ height: 180, objectFit: 'cover' }} /> : undefined}
                actions={[
                  <Button key="edit" type="link" onClick={() => navigate(`/editor?mode=template&id=${record.id}`)}>
                    编辑模板
                  </Button>,
                  <Button
                    key="create"
                    type="link"
                    onClick={() => {
                      instantiateForm.setFieldsValue({
                        template_id: record.id,
                        ...buildVariantPageSeed(record.category, record.variant, record.name),
                        terminal_type: 'mobile',
                      });
                      setInstantiateOpen(true);
                    }}
                  >
                    创建页面
                  </Button>,
                ]}
              >
                <Space direction="vertical" size={8} style={{ width: '100%' }}>
                  <Typography.Title level={5} style={{ margin: 0 }}>
                    {record.name}
                  </Typography.Title>
                  <Space wrap>
                    <Tag color="blue">{record.category || (record.is_system ? '系统模板' : '业务模板')}</Tag>
                    <Tag color="magenta">{record.variant || 'default'}</Tag>
                    <Tag>{schema.children?.length || 0} 个顶层组件</Tag>
                  </Space>
                  <Typography.Text type="secondary">{record.description || '暂无模板说明'}</Typography.Text>
                  <Typography.Text type="secondary">
                    来源页面：{page ? `${page.name} (${page.slug})` : '系统模板'}
                  </Typography.Text>
                  <Space wrap>
                    <Popconfirm title="确认删除该模板吗？" onConfirm={() => deleteMutation.mutate(record.id)}>
                      <Button danger loading={deleteMutation.isPending}>
                        删除
                      </Button>
                    </Popconfirm>
                  </Space>
                </Space>
              </Card>
            );
          })}
        </div>
      </Card>

      <Modal
        title="从模板新建页面"
        open={instantiateOpen}
        forceRender
        onCancel={() => setInstantiateOpen(false)}
        onOk={() => instantiateForm.submit()}
        confirmLoading={instantiateMutation.isPending}
      >
        <Form<InstantiateFormValues>
          form={instantiateForm}
          layout="vertical"
          onFinish={(values) => instantiateMutation.mutate(values)}
          onValuesChange={(changedValues, allValues) => {
            if (typeof changedValues.name === 'string' && !changedValues.slug && !allValues.slug) {
              instantiateForm.setFieldValue('slug', slugify(changedValues.name));
            }
            if (typeof changedValues.template_id === 'number') {
              const template = (templatesQuery.data?.items || []).find((item) => item.id === changedValues.template_id);
              if (template) {
                instantiateForm.setFieldsValue(buildVariantPageSeed(template.category, template.variant, template.name));
              }
            }
          }}
        >
          <Form.Item label="模板" name="template_id" rules={[{ required: true, message: '请选择模板' }]}>
            <Select options={templateOptions} />
          </Form.Item>
          <Form.Item label="页面名称" name="name" rules={[{ required: true, message: '请输入页面名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="页面标识" name="slug" rules={[{ required: true, message: '请输入页面标识' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="终端" name="terminal_type" initialValue="mobile" rules={[{ required: true, message: '请选择终端类型' }]}>
            <Select options={[{ label: '移动网页端', value: 'mobile' }, { label: '小程序', value: 'miniapp' }, { label: '电脑端', value: 'web' }]} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新建空白模板"
        open={blankTemplateOpen}
        forceRender
        onCancel={() => setBlankTemplateOpen(false)}
        onOk={() => blankTemplateForm.submit()}
        confirmLoading={createBlankTemplateMutation.isPending}
      >
        <Form<BlankTemplateFormValues>
          form={blankTemplateForm}
          layout="vertical"
          onFinish={(values) => createBlankTemplateMutation.mutate(values)}
          onValuesChange={(changedValues, allValues) => {
            if (changedValues.category || changedValues.variant) {
              const category = changedValues.category || allValues.category;
              const variant = changedValues.variant || allValues.variant;
              const name = getTemplateDisplayName(category, variant);
              blankTemplateForm.setFieldsValue({
                name,
                description: `${name} 的空白运营模板`,
              });
            }
          }}
        >
          <Form.Item label="页面类型" name="category" initialValue="home" rules={[{ required: true, message: '请选择页面类型' }]}>
            <Select options={TEMPLATE_CATEGORY_OPTIONS} />
          </Form.Item>
          <Form.Item label="模板变体" name="variant" initialValue="default" rules={[{ required: true, message: '请选择模板变体' }]}>
            <Select options={TEMPLATE_VARIANT_OPTIONS} />
          </Form.Item>
          <Form.Item label="模板名称" name="name" rules={[{ required: true, message: '请输入模板名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item label="模板说明" name="description">
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
