import { Suspense, lazy, useEffect, useMemo, useRef, useState, type DragEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import axios from 'axios';
import { ArrowLeftOutlined, HolderOutlined, PlusOutlined } from '@ant-design/icons';
import { Alert, Button, Card, Drawer, Form, Input, InputNumber, Modal, Select, Space, Spin, Switch, Table, Tag, Typography } from 'antd';
import { QRCodeSVG } from 'qrcode.react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  pagePreviewSettingsApi,
  pagesApi,
  siteSettingsApi,
  slugify,
  templatesApi,
  type BackendPageNode,
  type NavigationTab,
  type PageEntity,
  type PageNavigationConfig,
  type PagePreviewSession,
  type SiteSettings,
  type PageTemplateEntity,
  type PuckPageData,
  type TerminalType,
} from '../api';
import { appMessage } from '../feedback';
import {
  backendSchemaToPuckData,
  extractNavigationFromPuckData,
  initialPuckData,
  puckDataToBackendSchema,
} from '../editorSchema';
import {
  buildTemplateDefaultSchema,
  buildVariantPageSeed,
  DEFAULT_TEMPLATE_NAVIGATION as DEFAULT_NAVIGATION,
  getTemplateDisplayName,
  TEMPLATE_CATEGORY_OPTIONS,
  TEMPLATE_VARIANT_OPTIONS,
} from '../pageTemplateDefaults';
import { getEnabledRouteBindings, getManagedEditablePages } from '../sitePages';
const BLANK_TEMPLATE_KEY = 'blank';
const LINK_TYPE_OPTIONS = [
  { label: '页面', value: 'page' },
  { label: '外链', value: 'url' },
  { label: '拨号', value: 'phone' },
  { label: '小程序', value: 'miniProgram' },
];
const SPECIAL_ICON_OPTIONS = [
  { label: '单 订单', value: 'order' },
  { label: '券 优惠券', value: 'coupon' },
  { label: '藏 收藏', value: 'favorite' },
  { label: '址 地址', value: 'address' },
  { label: '保 保障', value: 'shield' },
  { label: '发 发货', value: 'truck' },
  { label: '退 售后', value: 'refresh' },
  { label: '客 客服', value: 'service' },
  { label: '礼 礼包', value: 'gift' },
  { label: '车 购物车', value: 'cart' },
  { label: '首 首页', value: 'home' },
  { label: '格 宫格', value: 'grid' },
  { label: '我 用户', value: 'user' },
] as const;
const SPECIAL_VARIANT_OPTIONS = [
  { label: '简洁', value: 'simple' },
  { label: '卡片', value: 'card' },
  { label: '线框', value: 'outline' },
  { label: '品牌色', value: 'brand' },
] as const;
const BADGE_TONE_OPTIONS = [
  { label: '红色提醒', value: 'red' },
  { label: '金色权益', value: 'gold' },
  { label: '蓝色通知', value: 'blue' },
  { label: '绿色状态', value: 'green' },
  { label: '深色徽标', value: 'dark' },
] as const;
const SERVICE_ITEM_ACTION_OPTIONS = [
  { label: '无动作', value: 'none' },
  { label: '说明弹层', value: 'modal' },
  { label: '打开客服', value: 'contactService' },
  { label: '自定义跳转', value: 'navigate' },
] as const;
const SPECIAL_ICON_GLYPHS: Record<string, string> = {
  order: '单',
  coupon: '券',
  favorite: '藏',
  address: '址',
  shield: '保',
  truck: '发',
  refresh: '退',
  service: '客',
  gift: '礼',
  cart: '车',
  home: '首',
  grid: '格',
  user: '我',
};
const SPECIAL_ICON_GROUPS = [
  { label: '订单', values: ['order', 'cart', 'truck', 'refresh'] },
  { label: '会员', values: ['user', 'favorite', 'address', 'home'] },
  { label: '营销', values: ['coupon', 'gift', 'grid'] },
  { label: '服务', values: ['shield', 'service'] },
] as const;
const SPECIAL_VARIANT_PREVIEW_CLASS: Record<string, string> = {
  simple: 'is-simple',
  card: 'is-card',
  outline: 'is-outline',
  brand: 'is-brand',
};
const SPECIAL_ICON_GROUP_STORAGE_KEY = 'editor_special_icon_groups_v1';
const previewDeviceWidths = {
  mobile375: 375,
  mobile750: 750,
} as const;
const PuckEditor = lazy(async () => ({ default: (await import('../editor')).PuckEditor }));
const PreviewPage = lazy(async () => ({ default: (await import('../editor')).PreviewPage }));

type CreatePageFormValues = {
  name: string;
  slug: string;
  terminal_type: TerminalType;
  template_source: string;
};

function canRemovePage(page: Pick<PageEntity, 'status'>) {
  return page.status !== 'published';
}

function formatDateTime(value?: string | null) {
  if (!value) {
    return '-';
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return parsed.toLocaleString('zh-CN', { hour12: false });
}

function buildBlankSchema(title: string) {
  return buildTemplateDefaultSchema('home', 'default', title);
}

function isSchemaEffectivelyBlank(schema?: PageEntity['page_schema'] | PageTemplateEntity['page_schema'] | null) {
  if (!schema || !Array.isArray(schema.children)) {
    return true;
  }
  return schema.children.length === 0 || schema.children.every((child) => child.type === 'BottomNavigation');
}

function normalizeBaseUrl(value?: string | null) {
  return value ? value.replace(/\/+$/, '') : '';
}

function buildPublishedStorefrontUrl(baseUrl: string | null | undefined, page?: Pick<PageEntity, 'slug' | 'status' | 'published_slug'> | null) {
  const normalizedBaseUrl = normalizeBaseUrl(baseUrl);
  const publishedSlug = page?.published_slug || (page?.status === 'published' ? page.slug : '');
  if (!normalizedBaseUrl || !publishedSlug) {
    return null;
  }
  if (publishedSlug === 'home') {
    return `${normalizedBaseUrl}/#/pages/index/index`;
  }
  if (publishedSlug === 'category') {
    return `${normalizedBaseUrl}/#/pages/category/index`;
  }
  if (publishedSlug === 'activity') {
    return `${normalizedBaseUrl}/#/pages/activity/index`;
  }
  return `${normalizedBaseUrl}/#/pages/runtime/index?slug=${encodeURIComponent(publishedSlug)}`;
}

function createEditorNodeId(prefix: string) {
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
}

function createQuickInsertNode(type: string): BackendPageNode {
  const idPrefix = type.toLowerCase();
  if (type === 'Text') {
    return {
      id: createEditorNodeId(idPrefix),
      type: 'Text',
      props: { text: '请编辑这里的文案' },
      style: { fontSize: 16, color: '#1f1f1f', marginTop: 12 },
      layout: {},
      children: [],
    };
  }
  if (type === 'Image') {
    return {
      id: createEditorNodeId(idPrefix),
      type: 'Image',
      props: { src: 'https://dummyimage.com/750x320/e6f4ff/1677ff&text=Banner', link: '' },
      style: { borderRadius: 16, marginTop: 12 },
      layout: {},
      children: [],
    };
  }
  if (type === 'Button') {
    return {
      id: createEditorNodeId(idPrefix),
      type: 'Button',
      props: { text: '立即查看', link: '' },
      style: { marginTop: 12 },
      layout: {},
      children: [],
    };
  }
  if (type === 'SearchBar') {
    return {
      id: createEditorNodeId(idPrefix),
      type: 'SearchBar',
      props: { placeholder: '搜索商品', searchButtonText: '搜索' },
      style: { marginTop: 12 },
      layout: {},
      children: [],
    };
  }
  if (type === 'ProductList') {
    return {
      id: createEditorNodeId(idPrefix),
      type: 'ProductList',
      props: { dataSource: 'newest', categoryId: '', productIds: '', limit: 6, columns: 2, title: '推荐商品' },
      style: { marginTop: 12 },
      layout: {},
      children: [],
    };
  }
  if (type === 'Banner') {
    return {
      id: createEditorNodeId(idPrefix),
      type: 'Banner',
      props: { autoplay: true, interval: 3000, slides: [{ image: 'https://dummyimage.com/750x320/fff1f0/ee0a24&text=Slide+1', link: '' }] },
      style: { marginTop: 12, borderRadius: 16 },
      layout: {},
      children: [],
    };
  }
  if (type === 'Grid') {
    return {
      id: createEditorNodeId(idPrefix),
      type: 'Grid',
      props: { columns: 2, gap: 12 },
      style: { marginTop: 12 },
      layout: {},
      children: [],
    };
  }
  return {
    id: createEditorNodeId(idPrefix),
    type: 'Spacer' as BackendPageNode['type'],
    props: { height: 16 },
    style: {},
    layout: {},
    children: [],
  };
}

function findNodeById(node: BackendPageNode, nodeId?: string | null): BackendPageNode | null {
  if (!nodeId) {
    return null;
  }
  if (node.id === nodeId) {
    return node;
  }
  for (const child of node.children) {
    const matched = findNodeById(child, nodeId);
    if (matched) {
      return matched;
    }
  }
  return null;
}

function mutateNodeById(node: BackendPageNode, nodeId: string, updater: (target: BackendPageNode) => void): boolean {
  if (node.id === nodeId) {
    updater(node);
    return true;
  }
  return node.children.some((child) => mutateNodeById(child, nodeId, updater));
}

function removeNodeById(node: BackendPageNode, nodeId: string): BackendPageNode | null {
  const childIndex = node.children.findIndex((child) => child.id === nodeId);
  if (childIndex >= 0) {
    const [removed] = node.children.splice(childIndex, 1);
    return removed || null;
  }
  for (const child of node.children) {
    const removed = removeNodeById(child, nodeId);
    if (removed) {
      return removed;
    }
  }
  return null;
}

function insertNodeByTarget(node: BackendPageNode, targetNodeId: string, insertNode: BackendPageNode, position: 'before' | 'after' | 'inside'): boolean {
  if (position === 'inside' && node.id === targetNodeId) {
    node.children = [...node.children, insertNode];
    return true;
  }
  const childIndex = node.children.findIndex((child) => child.id === targetNodeId);
  if (childIndex >= 0) {
    const insertIndex = position === 'after' ? childIndex + 1 : childIndex;
    node.children.splice(insertIndex, 0, insertNode);
    return true;
  }
  return node.children.some((child) => insertNodeByTarget(child, targetNodeId, insertNode, position));
}

export default function PageEditorPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const params = useParams();
  const [searchParams] = useSearchParams();
  const currentPageId = params.pageId ? Number(params.pageId) : undefined;
  const currentEntityId = Number(searchParams.get('id') || currentPageId || 0) || undefined;
  const editorMode = (searchParams.get('mode') as 'page' | 'template' | 'new-from-template' | null) || 'page';
  const isTemplateMode = editorMode === 'template';
  const isNewFromTemplateMode = editorMode === 'new-from-template';
  const isEditorMode = Number.isFinite(currentEntityId);
  const templateCategoryHint = searchParams.get('category');
  const templateVariantHint = searchParams.get('variant');
  const [editorData, setEditorData] = useState<PuckPageData>(initialPuckData);
  const [previewMode, setPreviewMode] = useState<keyof typeof previewDeviceWidths>('mobile375');
  const [keyword, setKeyword] = useState('');
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [navigationModalOpen, setNavigationModalOpen] = useState(false);
  const [saveTemplateModalOpen, setSaveTemplateModalOpen] = useState(false);
  const [previewModalOpen, setPreviewModalOpen] = useState(false);
  const [siteSettingsOpen, setSiteSettingsOpen] = useState(false);
  const [previewSession, setPreviewSession] = useState<PagePreviewSession | null>(null);
  const [navigationPageId, setNavigationPageId] = useState<number | null>(null);
  const [currentNavigation, setCurrentNavigation] = useState<PageNavigationConfig>(DEFAULT_NAVIGATION);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [structureDrawerOpen, setStructureDrawerOpen] = useState(false);
  const [propsJsonText, setPropsJsonText] = useState('{}');
  const [styleJsonText, setStyleJsonText] = useState('{}');
  const [dragSortState, setDragSortState] = useState<{ key: string; index: number } | null>(null);
  const [dragSortHover, setDragSortHover] = useState<{ key: string; index: number } | null>(null);
  const [dragHandleActive, setDragHandleActive] = useState<{ key: string; index: number } | null>(null);
  const [specialIconSearch, setSpecialIconSearch] = useState<Record<'quick-entry' | 'service-guarantee', string>>({
    'quick-entry': '',
    'service-guarantee': '',
  });
  const [collapsedSpecialIconGroups, setCollapsedSpecialIconGroups] = useState<Record<string, boolean>>({});
  const [activeStructuredPreviewItem, setActiveStructuredPreviewItem] = useState<{ nodeId: string; key: string; index: number } | null>(null);
  const [createForm] = Form.useForm<CreatePageFormValues>();
  const [templateForm] = Form.useForm<{ name: string; description?: string; category?: string; variant?: string }>();
  const [navigationForm] = Form.useForm<PageNavigationConfig>();
  const [siteSettingsForm] = Form.useForm<SiteSettings>();
  const storageKey = 'puck_preview_schema';
  const previewFrameRef = useRef<HTMLIFrameElement | null>(null);
  const currentBackendSchema = useMemo(() => puckDataToBackendSchema(editorData), [editorData]);
  const selectedNode = useMemo(() => findNodeById(currentBackendSchema, selectedNodeId), [currentBackendSchema, selectedNodeId]);

  useEffect(() => {
    setActiveStructuredPreviewItem(null);
  }, [selectedNodeId]);

  useEffect(() => {
    try {
      const rawValue = localStorage.getItem(SPECIAL_ICON_GROUP_STORAGE_KEY);
      if (!rawValue) {
        return;
      }
      const parsedValue = JSON.parse(rawValue) as Record<string, boolean>;
      if (parsedValue && typeof parsedValue === 'object') {
        setCollapsedSpecialIconGroups(parsedValue);
      }
    } catch {
      // Ignore invalid cached state.
    }
  }, []);

  useEffect(() => {
    localStorage.setItem(SPECIAL_ICON_GROUP_STORAGE_KEY, JSON.stringify(collapsedSpecialIconGroups));
  }, [collapsedSpecialIconGroups]);

  const applySchemaUpdate = (updater: (schema: BackendPageNode) => void) => {
    setEditorData((previous) => {
      const nextSchema = JSON.parse(JSON.stringify(puckDataToBackendSchema(previous))) as BackendPageNode;
      updater(nextSchema);
      return backendSchemaToPuckData(nextSchema);
    });
  };

  const pagesQuery = useQuery({
    queryKey: ['pages', keyword, 'manager'],
    queryFn: () => pagesApi.listPages({ keyword, page: 1, page_size: 100, sort_by: 'updated_at', sort_order: 'desc' }),
  });
  const templatesQuery = useQuery({
    queryKey: ['page-templates', 'manager'],
    queryFn: () => templatesApi.listTemplates({ page: 1, page_size: 100, sort_by: 'updated_at', sort_order: 'desc' }),
  });
  const currentPageQuery = useQuery({
    queryKey: ['page-detail', currentEntityId],
    queryFn: () => pagesApi.getPage(currentEntityId as number),
    enabled: isEditorMode && !isTemplateMode && !isNewFromTemplateMode,
  });
  const currentTemplateQuery = useQuery({
    queryKey: ['template-detail', currentEntityId],
    queryFn: () => templatesApi.getTemplate(currentEntityId as number),
    enabled: isEditorMode && (isTemplateMode || isNewFromTemplateMode),
  });
  const previewSettingsQuery = useQuery({
    queryKey: ['page-preview-settings'],
    queryFn: pagePreviewSettingsApi.getSettings,
  });
  const siteSettingsQuery = useQuery({
    queryKey: ['site-editor-settings'],
    queryFn: siteSettingsApi.getSettings,
  });

  useEffect(() => {
    if (siteSettingsQuery.data) {
      siteSettingsForm.setFieldsValue(siteSettingsQuery.data);
    }
  }, [siteSettingsForm, siteSettingsQuery.data]);

  useEffect(() => {
    if (!isEditorMode) {
      setEditorData(initialPuckData);
      setCurrentNavigation(DEFAULT_NAVIGATION);
      setSelectedNodeId(null);
      return;
    }
    const sourceEntity = (isTemplateMode || isNewFromTemplateMode) ? currentTemplateQuery.data : currentPageQuery.data;
    if (!sourceEntity) {
      return;
    }
    if (isTemplateMode || isNewFromTemplateMode) {
      const resolvedCategory = templateCategoryHint || currentTemplateQuery.data?.category || 'home';
      const resolvedVariant = templateVariantHint || currentTemplateQuery.data?.variant || 'default';
      const resolvedTitle = currentTemplateQuery.data?.name || getTemplateDisplayName(resolvedCategory, resolvedVariant);
      const resolvedSchema = isSchemaEffectivelyBlank(currentTemplateQuery.data?.page_schema)
        ? buildTemplateDefaultSchema(resolvedCategory, resolvedVariant, resolvedTitle)
        : currentTemplateQuery.data?.page_schema;
      setEditorData(backendSchemaToPuckData(resolvedSchema));
      setCurrentNavigation(currentTemplateQuery.data?.template_navigation || DEFAULT_NAVIGATION);
      return;
    }
    setEditorData(backendSchemaToPuckData(sourceEntity.page_schema));
    setCurrentNavigation(currentPageQuery.data?.navigation || DEFAULT_NAVIGATION);
    setSelectedNodeId(null);
  }, [currentPageQuery.data, currentTemplateQuery.data, isEditorMode, isNewFromTemplateMode, isTemplateMode, templateCategoryHint, templateVariantHint]);

  useEffect(() => {
    if (selectedNodeId && !selectedNode) {
      setSelectedNodeId(null);
    }
  }, [selectedNode, selectedNodeId]);

  useEffect(() => {
    setPropsJsonText(JSON.stringify(selectedNode?.props || {}, null, 2));
    setStyleJsonText(JSON.stringify(selectedNode?.style || {}, null, 2));
  }, [selectedNode]);

  useEffect(() => {
    if (!isEditorMode || isTemplateMode || isNewFromTemplateMode) {
      return;
    }
    localStorage.setItem(storageKey, JSON.stringify(currentBackendSchema));
  }, [currentBackendSchema, isEditorMode, isNewFromTemplateMode, isTemplateMode]);

  const createMutation = useMutation({
    mutationFn: async (values: CreatePageFormValues) => {
      if (values.template_source === BLANK_TEMPLATE_KEY) {
        return pagesApi.createPage({
          name: values.name,
          slug: values.slug,
          terminal_type: values.terminal_type,
          page_schema: buildBlankSchema(values.name),
          navigation: DEFAULT_NAVIGATION,
        });
      }
      const templateId = Number(values.template_source.replace('template:', ''));
      return templatesApi.instantiateTemplate(templateId, {
        name: values.name,
        slug: values.slug,
        terminal_type: values.terminal_type,
      });
    },
    onSuccess: (page) => {
      appMessage.success('页面创建成功');
      setCreateModalOpen(false);
      createForm.resetFields();
      void queryClient.invalidateQueries({ queryKey: ['pages'] });
      void queryClient.invalidateQueries({ queryKey: ['page-templates'] });
      navigate(`/editor?mode=page&id=${page.id}`);
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '页面创建失败'),
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!isEditorMode || !currentEntityId) {
        throw new Error('请先创建或选择页面');
      }
      const pageSchema = puckDataToBackendSchema(editorData);
      const navigation = extractNavigationFromPuckData(editorData) ?? currentNavigation;
      if (isTemplateMode) {
        if (!currentTemplateQuery.data) {
          throw new Error('请先选择模板');
        }
        return templatesApi.updateTemplate(currentEntityId, {
          name: currentTemplateQuery.data.name,
          description: currentTemplateQuery.data.description || undefined,
          preview_image: currentTemplateQuery.data.preview_image || undefined,
          page_schema: pageSchema,
          template_navigation: navigation,
          category: currentTemplateQuery.data.category || undefined,
          variant: currentTemplateQuery.data.variant || undefined,
          is_system: currentTemplateQuery.data.is_system,
        });
      }
      if (isNewFromTemplateMode) {
        if (!currentTemplateQuery.data) {
          throw new Error('请先选择模板');
        }
        const seed = buildVariantPageSeed(currentTemplateQuery.data.category, currentTemplateQuery.data.variant, currentTemplateQuery.data.name);
        const createdPage = await pagesApi.createPageFromTemplate({
          template_id: currentEntityId,
          page_name: seed.name,
          slug: slugify(`${seed.slug}-${Date.now()}`),
          terminal_type: 'mobile',
        });
        await pagesApi.updatePage(createdPage.id, {
          name: createdPage.name,
          slug: createdPage.slug,
          terminal_type: createdPage.terminal_type,
          page_schema: pageSchema,
          navigation,
        });
        navigate(`/editor?mode=page&id=${createdPage.id}`, { replace: true });
        return createdPage;
      }
      if (!currentPageQuery.data) {
        throw new Error('请先选择页面');
      }
      return pagesApi.updatePage(currentEntityId, {
        name: currentPageQuery.data.name,
        slug: currentPageQuery.data.slug,
        terminal_type: currentPageQuery.data.terminal_type,
        page_schema: pageSchema,
        navigation,
      });
    },
    onSuccess: () => {
      appMessage.success(isTemplateMode ? '模板已保存' : '页面已保存');
      if (isTemplateMode || isNewFromTemplateMode) {
        void queryClient.invalidateQueries({ queryKey: ['template-detail', currentEntityId] });
        void queryClient.invalidateQueries({ queryKey: ['page-templates'] });
      } else {
        void queryClient.invalidateQueries({ queryKey: ['page-detail', currentEntityId] });
      }
      void queryClient.invalidateQueries({ queryKey: ['pages'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '保存失败'),
  });

  const publishMutation = useMutation({
    mutationFn: async () => {
      if (!currentEntityId || isTemplateMode || isNewFromTemplateMode) {
        throw new Error('请先创建或选择页面');
      }
      await saveMutation.mutateAsync();
      return pagesApi.publishPage(currentEntityId);
    },
    onSuccess: () => {
      appMessage.success('页面已发布并刷新运行时缓存');
      void queryClient.invalidateQueries({ queryKey: ['page-detail', currentEntityId] });
      void queryClient.invalidateQueries({ queryKey: ['pages'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '发布失败'),
  });

  const publishPageFromListMutation = useMutation({
    mutationFn: async (pageId: number) => {
      const page = await pagesApi.getPage(pageId);
      await pagesApi.updatePage(pageId, {
        name: page.name,
        slug: page.slug,
        terminal_type: page.terminal_type,
        page_schema: page.page_schema,
        navigation: page.navigation || DEFAULT_NAVIGATION,
      });
      return pagesApi.publishPage(pageId);
    },
    onSuccess: () => {
      appMessage.success('页面已发布并刷新运行时缓存');
      void queryClient.invalidateQueries({ queryKey: ['pages'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '发布失败'),
  });

  const removePageMutation = useMutation({
    mutationFn: (pageId: number) => pagesApi.deletePage(pageId),
    onSuccess: (_, pageId) => {
      appMessage.success('移除成功');
      void queryClient.removeQueries({ queryKey: ['page-detail', pageId] });
      void queryClient.invalidateQueries({ queryKey: ['pages'] });
      if (isEditorMode && currentEntityId === pageId) {
        navigate('/editor?mode=page');
      }
    },
    onError: (error) => {
      if (axios.isAxiosError(error)) {
        if (error.response?.status === 403) {
          appMessage.error('无权限');
          return;
        }
        if (error.response?.status === 409) {
          appMessage.error('页面已被使用，无法移除');
          return;
        }
      }
      appMessage.error('移除失败，请重试');
    },
  });

  const saveNavigationMutation = useMutation({
    mutationFn: async (payload: PageNavigationConfig) => {
      if (!navigationPageId) {
        throw new Error('请选择页面');
      }
      return pagesApi.updatePageNavigation(navigationPageId, payload);
    },
    onSuccess: (navigation) => {
      appMessage.success('底部导航已保存');
      setNavigationModalOpen(false);
      if (navigationPageId === currentEntityId) {
        setCurrentNavigation(navigation);
      }
      void queryClient.invalidateQueries({ queryKey: ['pages'] });
      void queryClient.invalidateQueries({ queryKey: ['page-detail', navigationPageId] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '底部导航保存失败'),
  });

  const saveSiteSettingsMutation = useMutation({
    mutationFn: (payload: SiteSettings) => siteSettingsApi.updateSettings(payload),
    onSuccess: (settings) => {
      appMessage.success('站点设置已保存');
      setSiteSettingsOpen(false);
      siteSettingsForm.setFieldsValue(settings);
      void queryClient.invalidateQueries({ queryKey: ['site-editor-settings'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '站点设置保存失败'),
  });

  const saveTemplateMutation = useMutation({
    mutationFn: async (values: { name: string; description?: string; category?: string; variant?: string }) => {
      if (!currentEntityId || isTemplateMode || isNewFromTemplateMode) {
        throw new Error('请先创建并保存页面');
      }
      await saveMutation.mutateAsync();
      return templatesApi.saveTemplate({
        name: values.name,
        description: values.description,
        source_page_id: currentEntityId,
        category: values.category,
        variant: values.variant,
      });
    },
    onSuccess: () => {
      appMessage.success('模板已保存');
      setSaveTemplateModalOpen(false);
      void queryClient.invalidateQueries({ queryKey: ['page-templates'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '模板保存失败'),
  });

  const createDraftPreviewMutation = useMutation({
    mutationFn: async () => {
      if (!currentEntityId || isTemplateMode || isNewFromTemplateMode) {
        throw new Error('请先创建或选择页面');
      }
      await saveMutation.mutateAsync();
      return pagesApi.createPreviewSession(currentEntityId);
    },
    onSuccess: (session) => {
      setPreviewSession(session);
      setPreviewModalOpen(true);
      appMessage.success('草稿手机预览链接已生成');
      void queryClient.invalidateQueries({ queryKey: ['page-preview-settings'] });
    },
    onError: (error) => appMessage.error(error instanceof Error ? error.message : '生成草稿预览失败'),
  });

  const pages = useMemo(
    () => getManagedEditablePages(pagesQuery.data?.items || [], siteSettingsQuery.data?.route_bindings),
    [pagesQuery.data?.items, siteSettingsQuery.data?.route_bindings],
  );
  const templates = templatesQuery.data?.items || [];
  const selectedPage = currentPageQuery.data;
  const selectedTemplate = currentTemplateQuery.data;
  const previewWidth = previewDeviceWidths[previewMode];
  const currentSourceEntity = (isTemplateMode || isNewFromTemplateMode) ? selectedTemplate : selectedPage;
  const currentSourceLoading = isEditorMode && ((isTemplateMode || isNewFromTemplateMode) ? currentTemplateQuery.isLoading : currentPageQuery.isLoading);
  const editingPages = pages;
  const enabledRouteCount = useMemo(() => getEnabledRouteBindings(siteSettingsQuery.data?.route_bindings).length, [siteSettingsQuery.data?.route_bindings]);
  const selectedPageLabel = useMemo(() => {
    if (isTemplateMode || isNewFromTemplateMode) {
      if (!selectedTemplate) {
        return '未选择模板';
      }
      return `${selectedTemplate.name} / ${selectedTemplate.category || '未分类'} / ${selectedTemplate.variant || 'default'} / ${selectedTemplate.is_system ? '系统模板' : '业务模板'}`;
    }
    if (!selectedPage) {
      return '未选择页面';
    }
    return `${selectedPage.name} / v${selectedPage.version} / ${selectedPage.status}`;
  }, [isNewFromTemplateMode, isTemplateMode, selectedPage, selectedTemplate]);
  const editorInstanceKey = useMemo(
    () => `${editorMode}-${currentEntityId || 'new'}-${currentSourceEntity?.updated_at || 'loading'}`,
    [currentEntityId, currentSourceEntity?.updated_at, editorMode],
  );
  const storefrontPreviewBaseUrl = useMemo(
    () => normalizeBaseUrl(previewSettingsQuery.data?.h5_base_url) || 'http://localhost:3001',
    [previewSettingsQuery.data?.h5_base_url],
  );
  const storefrontPreviewOrigin = useMemo(() => {
    try {
      return new URL(storefrontPreviewBaseUrl).origin;
    } catch {
      return 'http://localhost:3001';
    }
  }, [storefrontPreviewBaseUrl]);
  const storefrontEditorPreviewUrl = useMemo(
    () => `${storefrontPreviewBaseUrl}/#/pages/preview/index?adminPreview=1`,
    [storefrontPreviewBaseUrl],
  );
  const runtimePreviewPayload = useMemo(() => {
    const navigation = extractNavigationFromPuckData(editorData) ?? currentNavigation;
    return {
      source: 'editor',
      id: currentEntityId || 0,
      slug: (!isTemplateMode && !isNewFromTemplateMode && selectedPage?.slug) || 'page-preview',
      terminal_type: (!isTemplateMode && !isNewFromTemplateMode && selectedPage?.terminal_type) || 'mobile',
      schema: currentBackendSchema,
      navigation,
      version: (!isTemplateMode && !isNewFromTemplateMode && selectedPage?.version) || 0,
    };
  }, [currentBackendSchema, currentEntityId, currentNavigation, isNewFromTemplateMode, isTemplateMode, selectedPage]);
  const previewFrameKey = useMemo(
    () => `${editorInstanceKey}-${runtimePreviewPayload.slug}-${runtimePreviewPayload.version}`,
    [editorInstanceKey, runtimePreviewPayload.slug, runtimePreviewPayload.version],
  );
  const postRuntimePreviewPayload = () => {
    previewFrameRef.current?.contentWindow?.postMessage(
      { type: 'admin-runtime-preview', payload: runtimePreviewPayload },
      storefrontPreviewOrigin,
    );
  };
  const postSelectedNodeId = () => {
    previewFrameRef.current?.contentWindow?.postMessage(
      { type: 'admin-selected-node', nodeId: selectedNodeId },
      storefrontPreviewOrigin,
    );
  };
  const postFocusNode = (nodeId?: string | null, options?: { flash?: boolean; scroll?: boolean }) => {
    previewFrameRef.current?.contentWindow?.postMessage(
      {
        type: 'admin-focus-node',
        nodeId: nodeId || null,
        flash: options?.flash !== false,
        scroll: options?.scroll !== false,
      },
      storefrontPreviewOrigin,
    );
  };
  const postFlashNodeId = (nodeId?: string | null) => {
    previewFrameRef.current?.contentWindow?.postMessage(
      { type: 'admin-flash-node', nodeId: nodeId || null },
      storefrontPreviewOrigin,
    );
  };
  const postStructuredPreviewItem = (payload?: { nodeId: string; key: string; index: number } | null) => {
    previewFrameRef.current?.contentWindow?.postMessage(
      {
        type: 'admin-structured-item',
        nodeId: payload?.nodeId || null,
        key: payload?.key || null,
        index: typeof payload?.index === 'number' ? payload.index : null,
      },
      storefrontPreviewOrigin,
    );
  };
  useEffect(() => {
    if (!isEditorMode) {
      return;
    }
    setSelectedNodeId(null);
  }, [currentEntityId, editorMode, isEditorMode]);

  useEffect(() => {
    if (!isEditorMode) {
      return;
    }
    const timeoutId = window.setTimeout(() => {
      postRuntimePreviewPayload();
    }, 120);
    return () => window.clearTimeout(timeoutId);
  }, [isEditorMode, runtimePreviewPayload, storefrontPreviewOrigin]);

  useEffect(() => {
    if (!isEditorMode) {
      return;
    }
    const timeoutId = window.setTimeout(() => {
      postSelectedNodeId();
      if (selectedNodeId) {
        postFocusNode(selectedNodeId, { flash: false, scroll: true });
      }
    }, 80);
    return () => window.clearTimeout(timeoutId);
  }, [isEditorMode, selectedNodeId, storefrontPreviewOrigin]);

  useEffect(() => {
    if (!isEditorMode) {
      return;
    }
    const payload = activeStructuredPreviewItem?.nodeId ? activeStructuredPreviewItem : null;
    if (!payload) {
      const timeoutId = window.setTimeout(() => {
        postStructuredPreviewItem(null);
      }, 40);
      return () => window.clearTimeout(timeoutId);
    }
    const timeoutId = window.setTimeout(() => {
      postStructuredPreviewItem(payload);
      postFocusNode(payload.nodeId, { flash: true, scroll: true });
      postFlashNodeId(payload.nodeId);
    }, 40);
    return () => window.clearTimeout(timeoutId);
  }, [activeStructuredPreviewItem, isEditorMode, storefrontPreviewOrigin]);
  useEffect(() => {
    if (!selectedNodeId) {
      return;
    }
    setActiveStructuredPreviewItem((current) => (current?.nodeId === selectedNodeId ? current : null));
  }, [selectedNodeId]);

  useEffect(() => {
    const handleMessage = (event: MessageEvent) => {
      if (event.origin !== storefrontPreviewOrigin) {
        return;
      }
      if (event.data?.type === 'storefront-preview-ready') {
        postRuntimePreviewPayload();
        postSelectedNodeId();
        return;
      }
      if (event.data?.type === 'storefront-preview-applied') {
        postSelectedNodeId();
        return;
      }
      if (event.data?.type === 'storefront-node-selected') {
        setSelectedNodeId(typeof event.data?.nodeId === 'string' ? event.data.nodeId : null);
        return;
      }
      if (event.data?.type === 'storefront-insert-component' && typeof event.data?.componentType === 'string' && typeof event.data?.targetNodeId === 'string') {
        appendQuickComponent(event.data.componentType, event.data.targetNodeId, event.data.position === 'before' || event.data.position === 'after' ? event.data.position : 'inside');
        return;
      }
      if (event.data?.type === 'storefront-reorder-node' && typeof event.data?.sourceNodeId === 'string' && typeof event.data?.targetNodeId === 'string') {
        const position = event.data.position === 'before' || event.data.position === 'after' || event.data.position === 'inside' ? event.data.position : 'after';
        applySchemaUpdate((schema) => {
          if (event.data.sourceNodeId === event.data.targetNodeId) {
            return;
          }
          const sourceNode = findNodeById(schema, event.data.sourceNodeId);
          if (!sourceNode || findNodeById(sourceNode, event.data.targetNodeId)) {
            return;
          }
          const movedNode = removeNodeById(schema, event.data.sourceNodeId);
          if (!movedNode) {
            return;
          }
          const inserted = insertNodeByTarget(schema, event.data.targetNodeId, movedNode, position);
          if (!inserted) {
            schema.children = [...schema.children, movedNode];
          }
        });
        setSelectedNodeId(event.data.sourceNodeId);
      }
    };
    window.addEventListener('message', handleMessage);
    return () => window.removeEventListener('message', handleMessage);
  }, [storefrontPreviewOrigin, runtimePreviewPayload, selectedNodeId]);
  const updateSelectedNodeField = (section: 'props' | 'style', key: string, value: unknown) => {
    if (!selectedNodeId) {
      return;
    }
    applySchemaUpdate((schema) => {
      mutateNodeById(schema, selectedNodeId, (node) => {
        if (section === 'style') {
          node.style = {
            ...node.style,
            [key]: value as string | number,
          };
          return;
        }
        node.props = {
          ...node.props,
          [key]: value,
        };
      });
    });
  };
  const updateSelectedNodeObjectField = (section: 'props' | 'style', key: string, childKey: string, value: unknown) => {
    if (!selectedNodeId) {
      return;
    }
    applySchemaUpdate((schema) => {
      mutateNodeById(schema, selectedNodeId, (node) => {
        if (section === 'style') {
          node.style = {
            ...node.style,
            [key]: value as string | number,
          };
          return;
        }
        const currentValue = (node.props[key] && typeof node.props[key] === 'object' && !Array.isArray(node.props[key]))
          ? (node.props[key] as Record<string, unknown>)
          : {};
        node.props = {
          ...node.props,
          [key]: {
            ...currentValue,
            [childKey]: value,
          },
        };
      });
    });
  };
  const updateSelectedNodeArrayItemField = (key: string, index: number, childKey: string, value: unknown) => {
    if (!selectedNodeId) {
      return;
    }
    applySchemaUpdate((schema) => {
      mutateNodeById(schema, selectedNodeId, (node) => {
        const currentItems = Array.isArray(node.props[key])
          ? [...(node.props[key] as Array<Record<string, unknown>>)]
          : typeof node.props[key] === 'string'
            ? String(node.props[key]).split(',').map((item) => item.trim()).filter(Boolean).map((item) => ({ value: item }))
            : [];
        currentItems[index] = {
          ...(currentItems[index] || {}),
          [childKey]: value,
        };
        node.props = {
          ...node.props,
          [key]: currentItems,
        };
      });
    });
  };
  const updateSelectedNodeArrayItemObjectField = (key: string, index: number, parentKey: string, childKey: string, value: unknown) => {
    if (!selectedNodeId) {
      return;
    }
    applySchemaUpdate((schema) => {
      mutateNodeById(schema, selectedNodeId, (node) => {
        const currentItems = Array.isArray(node.props[key]) ? [...(node.props[key] as Array<Record<string, unknown>>)] : [];
        const currentItem = (currentItems[index] && typeof currentItems[index] === 'object') ? currentItems[index] : {};
        const currentObject = (currentItem[parentKey] && typeof currentItem[parentKey] === 'object' && !Array.isArray(currentItem[parentKey]))
          ? currentItem[parentKey] as Record<string, unknown>
          : {};
        currentItems[index] = {
          ...currentItem,
          [parentKey]: {
            ...currentObject,
            [childKey]: value,
          },
        };
        node.props = {
          ...node.props,
          [key]: currentItems,
        };
      });
    });
  };
  const appendSelectedNodeArrayItem = (key: string, item: Record<string, unknown>) => {
    if (!selectedNodeId) {
      return;
    }
    applySchemaUpdate((schema) => {
      mutateNodeById(schema, selectedNodeId, (node) => {
        const currentItems = Array.isArray(node.props[key])
          ? [...(node.props[key] as Array<Record<string, unknown>>)]
          : [];
        node.props = {
          ...node.props,
          [key]: [...currentItems, item],
        };
      });
    });
  };
  const removeSelectedNodeArrayItem = (key: string, index: number) => {
    if (!selectedNodeId) {
      return;
    }
    applySchemaUpdate((schema) => {
      mutateNodeById(schema, selectedNodeId, (node) => {
        const currentItems = Array.isArray(node.props[key])
          ? [...(node.props[key] as Array<Record<string, unknown>>)]
          : typeof node.props[key] === 'string'
            ? String(node.props[key]).split(',').map((item) => item.trim()).filter(Boolean)
            : [];
        currentItems.splice(index, 1);
        node.props = {
          ...node.props,
          [key]: currentItems,
        };
      });
    });
  };
  const moveSelectedNodeArrayItem = (key: string, index: number, direction: 'up' | 'down') => {
    if (!selectedNodeId) {
      return;
    }
    applySchemaUpdate((schema) => {
      mutateNodeById(schema, selectedNodeId, (node) => {
        const currentItems = Array.isArray(node.props[key])
          ? [...(node.props[key] as Array<unknown>)]
          : typeof node.props[key] === 'string'
            ? String(node.props[key]).split(',').map((item) => item.trim()).filter(Boolean)
            : [];
        const nextIndex = direction === 'up' ? index - 1 : index + 1;
        if (index < 0 || nextIndex < 0 || index >= currentItems.length || nextIndex >= currentItems.length) {
          return;
        }
        const [moved] = currentItems.splice(index, 1);
        currentItems.splice(nextIndex, 0, moved);
        node.props = {
          ...node.props,
          [key]: currentItems,
        };
      });
    });
  };
  const updateSelectedNodeScalarArrayItem = (key: string, index: number, value: string | number) => {
    if (!selectedNodeId) {
      return;
    }
    applySchemaUpdate((schema) => {
      mutateNodeById(schema, selectedNodeId, (node) => {
        const currentItems = Array.isArray(node.props[key])
          ? [...(node.props[key] as Array<string | number>)]
          : typeof node.props[key] === 'string'
            ? String(node.props[key]).split(',').map((item) => item.trim()).filter(Boolean)
            : [];
        currentItems[index] = value;
        node.props = {
          ...node.props,
          [key]: currentItems,
        };
      });
    });
  };
  const appendSelectedNodeScalarArrayItem = (key: string, value: string | number) => {
    if (!selectedNodeId) {
      return;
    }
    applySchemaUpdate((schema) => {
      mutateNodeById(schema, selectedNodeId, (node) => {
        const currentItems = Array.isArray(node.props[key])
          ? [...(node.props[key] as Array<string | number>)]
          : typeof node.props[key] === 'string'
            ? String(node.props[key]).split(',').map((item) => item.trim()).filter(Boolean)
            : [];
        node.props = {
          ...node.props,
          [key]: [...currentItems, value],
        };
      });
    });
  };
  const reorderSelectedNodeArrayItem = (key: string, fromIndex: number, toIndex: number) => {
    if (!selectedNodeId || fromIndex === toIndex) {
      return;
    }
    applySchemaUpdate((schema) => {
      mutateNodeById(schema, selectedNodeId, (node) => {
        const currentItems = Array.isArray(node.props[key])
          ? [...(node.props[key] as Array<unknown>)]
          : typeof node.props[key] === 'string'
            ? String(node.props[key]).split(',').map((item) => item.trim()).filter(Boolean)
            : [];
        if (fromIndex < 0 || toIndex < 0 || fromIndex >= currentItems.length || toIndex >= currentItems.length) {
          return;
        }
        const [moved] = currentItems.splice(fromIndex, 1);
        currentItems.splice(toIndex, 0, moved);
        node.props = {
          ...node.props,
          [key]: currentItems,
        };
      });
    });
  };
  const isHandleDragEnabled = (key: string, index: number) => dragHandleActive?.key === key && dragHandleActive?.index === index;
  const activateDragHandle = (key: string, index: number) => setDragHandleActive({ key, index });
  const clearDragState = () => {
    setDragSortState(null);
    setDragSortHover(null);
    setDragHandleActive(null);
  };
  const startSortDrag = (event: DragEvent<HTMLElement>, key: string, index: number) => {
    event.dataTransfer.effectAllowed = 'move';
    activateDragHandle(key, index);
    setDragSortState({ key, index });
  };
  const handleSortDragOver = (event: DragEvent<HTMLElement>, key: string, index: number) => {
    if (!dragSortState || dragSortState.key !== key) {
      return;
    }
    event.preventDefault();
    setDragSortHover({ key, index });
  };
  const handleSortDrop = (event: DragEvent<HTMLElement>, key: string, index: number) => {
    if (!dragSortState || dragSortState.key !== key) {
      return;
    }
    event.preventDefault();
    reorderSelectedNodeArrayItem(key, dragSortState.index, index);
    clearDragState();
  };
  const handleSortDragLeave = (key: string, index: number) => {
    setDragSortHover((current) => (current?.key === key && current.index === index ? null : current));
  };
  const renderSortHandle = (key: string, index: number, label: string) => (
    <button
      type="button"
      draggable
      className={`editor-sort-handle${isHandleDragEnabled(key, index) ? ' is-active' : ''}`}
      onMouseDown={() => activateDragHandle(key, index)}
      onDragStart={(event) => startSortDrag(event, key, index)}
      onDragEnd={clearDragState}
      onMouseUp={() => setDragHandleActive((current) => (current?.key === key && current.index === index ? null : current))}
    >
      <HolderOutlined />
      <span>{label}</span>
    </button>
  );
  const renderLinkEditor = (config: {
    pagePathValue?: string;
    linkTypeValue?: string;
    linkValue?: string;
    pagePathPlaceholder?: string;
    pagePathLabel?: string;
    linkTypeLabel?: string;
    linkValueLabel?: string;
    onPagePathChange: (value: string) => void;
    onLinkTypeChange: (value: string) => void;
    onLinkValueChange: (value: string) => void;
  }) => (
    <>
      <div className="editor-field-block">
        <Typography.Text type="secondary">{config.pagePathLabel || '页面路径'}</Typography.Text>
        <Input value={String(config.pagePathValue || '')} placeholder={config.pagePathPlaceholder || '/pages/runtime/index?slug=home'} onChange={(event) => config.onPagePathChange(event.target.value)} />
      </div>
      <div className="editor-field-block">
        <Typography.Text type="secondary">{config.linkTypeLabel || '链接类型'}</Typography.Text>
        <Select value={String(config.linkTypeValue || 'page')} style={{ width: '100%' }} options={LINK_TYPE_OPTIONS} onChange={config.onLinkTypeChange} />
      </div>
      <div className="editor-field-block">
        <Typography.Text type="secondary">{config.linkValueLabel || '链接值'}</Typography.Text>
        <Input value={String(config.linkValue || '')} placeholder="页面路径或 URL" onChange={(event) => config.onLinkValueChange(event.target.value)} />
      </div>
    </>
  );
  const getSpecialIconMeta = (iconValue: string) => {
    const option = SPECIAL_ICON_OPTIONS.find((item) => item.value === iconValue);
    return {
      glyph: SPECIAL_ICON_GLYPHS[iconValue] || iconValue.slice(0, 1),
      label: option ? String(option.label).replace(/^[^\s]+\s/, '') : iconValue,
    };
  };
  const renderHighlightedKeyword = (text: string, keyword: string) => {
    if (!keyword) {
      return text;
    }
    const normalizedText = text.toLowerCase();
    const normalizedKeyword = keyword.toLowerCase();
    const matchedIndex = normalizedText.indexOf(normalizedKeyword);
    if (matchedIndex < 0) {
      return text;
    }
    return (
      <>
        {text.slice(0, matchedIndex)}
        <span className="editor-icon-card-keyword">{text.slice(matchedIndex, matchedIndex + keyword.length)}</span>
        {text.slice(matchedIndex + keyword.length)}
      </>
    );
  };
  const getSearchPriority = (text: string, keyword: string) => {
    if (!keyword) {
      return Number.MAX_SAFE_INTEGER;
    }
    const normalizedText = text.toLowerCase();
    const normalizedKeyword = keyword.toLowerCase();
    if (normalizedText === normalizedKeyword) {
      return 0;
    }
    if (normalizedText.startsWith(normalizedKeyword)) {
      return 1;
    }
    const matchIndex = normalizedText.indexOf(normalizedKeyword);
    if (matchIndex >= 0) {
      return 10 + matchIndex;
    }
    return Number.MAX_SAFE_INTEGER;
  };
  const toggleSpecialIconGroup = (panelKey: 'quick-entry' | 'service-guarantee', groupLabel: string) => {
    const stateKey = `${panelKey}:${groupLabel}`;
    setCollapsedSpecialIconGroups((current) => ({
      ...current,
      [stateKey]: !current[stateKey],
    }));
  };
  const renderIconCardSelector = (
    panelKey: 'quick-entry' | 'service-guarantee',
    value: unknown,
    onChange: (nextValue: string) => void,
    helperText?: string,
  ) => {
    const keyword = specialIconSearch[panelKey].trim().toLowerCase();
    const filteredGroups = SPECIAL_ICON_GROUPS.map((group) => {
      const matchedValues = group.values
        .map((iconValue) => {
          const meta = getSpecialIconMeta(iconValue);
          const bestPriority = Math.min(
            getSearchPriority(meta.label, keyword),
            getSearchPriority(iconValue, keyword),
            getSearchPriority(group.label, keyword),
          );
          return {
            iconValue,
            meta,
            priority: bestPriority,
          };
        })
        .filter((item) => !keyword || Number.isFinite(item.priority))
        .sort((left, right) => left.priority - right.priority || left.meta.label.localeCompare(right.meta.label, 'zh-CN'));
      const groupPriority = matchedValues[0]?.priority ?? getSearchPriority(group.label, keyword);
      return {
        ...group,
        matchedValues,
        priority: groupPriority,
      };
    })
      .filter((group) => group.matchedValues.length > 0)
      .sort((left, right) => left.priority - right.priority || left.label.localeCompare(right.label, 'zh-CN'));
    return (
      <div className="editor-visual-picker">
        {helperText ? <Typography.Text type="secondary">{helperText}</Typography.Text> : null}
        <Input
          value={specialIconSearch[panelKey]}
          placeholder="搜索图标，如 订单 / 客服 / 优惠券"
          onChange={(event) => setSpecialIconSearch((current) => ({ ...current, [panelKey]: event.target.value }))}
        />
        {filteredGroups.map((group) => {
          const collapsed = Boolean(collapsedSpecialIconGroups[`${panelKey}:${group.label}`]);
          return (
            <div key={group.label} className="editor-icon-group">
              <button
                type="button"
                className="editor-icon-group-trigger"
                onClick={() => toggleSpecialIconGroup(panelKey, group.label)}
              >
                <span className="editor-icon-group-title">{group.label}</span>
                <span className="editor-icon-group-meta">{collapsed ? '展开' : '收起'}</span>
              </button>
              {!collapsed ? (
                <div className="editor-icon-card-grid">
                  {group.matchedValues.map(({ iconValue, meta }) => {
                    const active = String(value || '') === iconValue;
                    return (
                      <button
                        key={iconValue}
                        type="button"
                        className={`editor-icon-card${active ? ' is-active' : ''}`}
                        onClick={() => onChange(iconValue)}
                      >
                        <span className="editor-icon-card-glyph">{meta.glyph}</span>
                        <span className="editor-icon-card-label">{renderHighlightedKeyword(meta.label, specialIconSearch[panelKey].trim())}</span>
                      </button>
                    );
                  })}
                </div>
              ) : null}
            </div>
          );
        })}
        {filteredGroups.length === 0 ? (
          <Typography.Text type="secondary">没有匹配的图标，换个关键词试试。</Typography.Text>
        ) : null}
      </div>
    );
  };
  const renderVariantPreviewBadge = (badgeText?: string, badgeTone?: string, unreadCount?: number) => (
    <>
      {badgeText ? <span className={`editor-variant-preview-badge is-${String(badgeTone || 'red')}`}>{badgeText}</span> : null}
      {Number(unreadCount || 0) > 0 ? <span className="editor-variant-preview-unread">{Number(unreadCount || 0) > 99 ? '99+' : String(unreadCount)}</span> : null}
    </>
  );
  const renderVariantPresetSelector = (
    value: unknown,
    onChange: (nextValue: string) => void,
    componentKind: 'quick-entry' | 'service-guarantee',
    preview: {
      title: string;
      subtitle?: string;
      items: Array<{ icon?: string; label: string; meta?: string; badgeText?: string; badgeTone?: string; unreadCount?: number }>;
    },
    highlightedIndex?: number | null,
  ) => (
    <div className="editor-visual-picker">
      <div className="editor-variant-preset-grid">
        {SPECIAL_VARIANT_OPTIONS.map((item) => {
          const active = String(value || 'card') === item.value;
          const variantClass = SPECIAL_VARIANT_PREVIEW_CLASS[item.value] || 'is-card';
          return (
            <button
              key={item.value}
              type="button"
              className={`editor-variant-card${active ? ' is-active' : ''}`}
              onClick={() => onChange(String(item.value))}
            >
              <span className="editor-variant-card-title">{item.label}</span>
              <span className="editor-variant-card-desc">
                {item.value === 'simple' ? '轻量留白' : item.value === 'card' ? '卡片承接' : item.value === 'outline' ? '边框线框' : '品牌渐变'}
              </span>
              <div className={`editor-variant-preview ${variantClass}`}>
                <div className="editor-variant-preview-header">
                  <span className="editor-variant-preview-heading">{preview.title || '未命名组件'}</span>
                  {preview.subtitle ? <span className="editor-variant-preview-subheading">{preview.subtitle}</span> : null}
                </div>
                <div className="editor-variant-preview-grid">
                  {preview.items.slice(0, componentKind === 'quick-entry' ? 4 : 3).map((previewItem, index) => {
                    const iconValue = String(previewItem.icon || 'grid');
                    const meta = getSpecialIconMeta(iconValue);
                    return (
                      <div
                        key={`${item.value}-${componentKind}-${index}-${previewItem.label}`}
                        className={`editor-variant-preview-chip${componentKind === 'service-guarantee' ? ' is-service' : ''}${highlightedIndex === index ? ' is-highlighted' : ''}`}
                      >
                        <div className="editor-variant-preview-chip-main">
                          <span className="editor-variant-preview-icon">{meta.glyph}</span>
                          <span className="editor-variant-preview-content">
                            <span className="editor-variant-preview-line">{previewItem.label || `条目${index + 1}`}</span>
                            <span className="editor-variant-preview-line is-subtle">{previewItem.meta || ''}</span>
                          </span>
                        </div>
                        {componentKind === 'quick-entry'
                          ? renderVariantPreviewBadge(previewItem.badgeText, previewItem.badgeTone, previewItem.unreadCount)
                          : null}
                      </div>
                    );
                  })}
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
  const renderSelectedNodeLinkEditor = (config?: {
    pagePathPlaceholder?: string;
    pagePathLabel?: string;
    linkTypeLabel?: string;
    linkValueLabel?: string;
    onPagePathChange?: (value: string) => void;
    onLinkTypeChange?: (value: string) => void;
    onLinkValueChange?: (value: string) => void;
  }) => {
    const currentLink = (selectedNode?.props.link && typeof selectedNode.props.link === 'object')
      ? (selectedNode.props.link as Record<string, unknown>)
      : {};
    const currentPagePath = typeof selectedNode?.props.pagePath === 'string' ? selectedNode.props.pagePath : '';
    return renderLinkEditor({
      pagePathValue: currentPagePath || (currentLink.type === 'page' ? String(currentLink.value || '') : ''),
      linkTypeValue: String(currentLink.type || 'page'),
      linkValue: String(currentLink.value || ''),
      pagePathPlaceholder: config?.pagePathPlaceholder,
      pagePathLabel: config?.pagePathLabel,
      linkTypeLabel: config?.linkTypeLabel,
      linkValueLabel: config?.linkValueLabel,
      onPagePathChange: (value) => {
        updateSelectedNodeField('props', 'pagePath', value);
        updateSelectedNodeObjectField('props', 'link', 'type', 'page');
        updateSelectedNodeObjectField('props', 'link', 'value', value);
        config?.onPagePathChange?.(value);
      },
      onLinkTypeChange: (value) => {
        updateSelectedNodeObjectField('props', 'link', 'type', value);
        config?.onLinkTypeChange?.(value);
      },
      onLinkValueChange: (value) => {
        updateSelectedNodeObjectField('props', 'link', 'value', value);
        config?.onLinkValueChange?.(value);
      },
    });
  };
  const renderSelectedNodeScopedLinkEditor = (config: {
    pagePathKey: string;
    linkKey: string;
    pagePathPlaceholder?: string;
    pagePathLabel?: string;
    linkTypeLabel?: string;
    linkValueLabel?: string;
  }) => {
    const currentLink = (selectedNode?.props[config.linkKey] && typeof selectedNode.props[config.linkKey] === 'object')
      ? (selectedNode.props[config.linkKey] as Record<string, unknown>)
      : {};
    const currentPagePath = typeof selectedNode?.props[config.pagePathKey] === 'string' ? String(selectedNode.props[config.pagePathKey]) : '';
    return renderLinkEditor({
      pagePathValue: currentPagePath || (currentLink.type === 'page' ? String(currentLink.value || '') : ''),
      linkTypeValue: String(currentLink.type || 'page'),
      linkValue: String(currentLink.value || ''),
      pagePathPlaceholder: config.pagePathPlaceholder,
      pagePathLabel: config.pagePathLabel,
      linkTypeLabel: config.linkTypeLabel,
      linkValueLabel: config.linkValueLabel,
      onPagePathChange: (value) => {
        updateSelectedNodeField('props', config.pagePathKey, value);
        updateSelectedNodeObjectField('props', config.linkKey, 'type', 'page');
        updateSelectedNodeObjectField('props', config.linkKey, 'value', value);
      },
      onLinkTypeChange: (value) => updateSelectedNodeObjectField('props', config.linkKey, 'type', value),
      onLinkValueChange: (value) => updateSelectedNodeObjectField('props', config.linkKey, 'value', value),
    });
  };
  const renderArrayItemScopedLinkEditor = (config: {
    arrayKey: string;
    index: number;
    item: Record<string, unknown>;
    pagePathField?: string;
    linkField?: string;
    pagePathPlaceholder?: string;
    pagePathLabel?: string;
    linkTypeLabel?: string;
    linkValueLabel?: string;
  }) => {
    const pagePathField = config.pagePathField || 'pagePath';
    const linkField = config.linkField || 'link';
    const currentLink = (config.item[linkField] && typeof config.item[linkField] === 'object')
      ? (config.item[linkField] as Record<string, unknown>)
      : {};
    const currentPagePath = typeof config.item[pagePathField] === 'string' ? String(config.item[pagePathField]) : '';
    return renderLinkEditor({
      pagePathValue: currentPagePath || (currentLink.type === 'page' ? String(currentLink.value || '') : ''),
      linkTypeValue: String(currentLink.type || 'page'),
      linkValue: String(currentLink.value || ''),
      pagePathPlaceholder: config.pagePathPlaceholder,
      pagePathLabel: config.pagePathLabel,
      linkTypeLabel: config.linkTypeLabel,
      linkValueLabel: config.linkValueLabel,
      onPagePathChange: (value) => {
        updateSelectedNodeArrayItemField(config.arrayKey, config.index, pagePathField, value);
        updateSelectedNodeArrayItemObjectField(config.arrayKey, config.index, linkField, 'type', 'page');
        updateSelectedNodeArrayItemObjectField(config.arrayKey, config.index, linkField, 'value', value);
      },
      onLinkTypeChange: (value) => updateSelectedNodeArrayItemObjectField(config.arrayKey, config.index, linkField, 'type', value),
      onLinkValueChange: (value) => updateSelectedNodeArrayItemObjectField(config.arrayKey, config.index, linkField, 'value', value),
    });
  };
  const appendQuickComponent = (type: string, targetNodeId?: string, position: 'before' | 'after' | 'inside' = 'inside') => {
    const insertNode = createQuickInsertNode(type);
    const fallbackTargetId = selectedNode?.type === 'Grid' || selectedNode?.type === 'Form' ? selectedNode.id : 'page_root';
    const effectiveTargetId = targetNodeId || fallbackTargetId;
    applySchemaUpdate((schema) => {
      const appended = insertNodeByTarget(schema, effectiveTargetId, insertNode, position);
      if (!appended && effectiveTargetId !== 'page_root') {
        const appendedToRoot = insertNodeByTarget(schema, 'page_root', insertNode, 'inside');
        if (appendedToRoot) {
          return;
        }
      }
      if (!appended) {
        schema.children = [...schema.children, insertNode];
      }
    });
    setSelectedNodeId(insertNode.id);
  };
  const removableSelectedNode = Boolean(selectedNodeId);
  const removeSelectedNode = () => {
    if (!selectedNodeId) {
      return;
    }
    applySchemaUpdate((schema) => {
      const removeChild = (parent: BackendPageNode): boolean => {
        const nextChildren = parent.children.filter((child) => child.id !== selectedNodeId);
        if (nextChildren.length !== parent.children.length) {
          parent.children = nextChildren;
          return true;
        }
        return parent.children.some((child) => removeChild(child));
      };
      removeChild(schema);
    });
    setSelectedNodeId(null);
  };
  const applySelectedNodeJson = (section: 'props' | 'style', rawValue: string) => {
    if (!selectedNodeId) {
      return;
    }
    try {
      const parsed = JSON.parse(rawValue) as Record<string, unknown>;
      applySchemaUpdate((schema) => {
        mutateNodeById(schema, selectedNodeId, (node) => {
          if (section === 'style') {
            node.style = parsed as Record<string, string | number>;
            return;
          }
          node.props = parsed;
        });
      });
      appMessage.success(`${section === 'props' ? 'Props' : '样式'} 配置已应用`);
    } catch {
      appMessage.error('JSON 格式不正确，请检查后重试');
    }
  };
  const primitivePropEntries = Object.entries(selectedNode?.props || {}).filter(([, value]) => ['string', 'number', 'boolean'].includes(typeof value));
  const primitiveStyleEntries = Object.entries(selectedNode?.style || {}).filter(([, value]) => ['string', 'number', 'boolean'].includes(typeof value));
  const pageById = useMemo(() => new Map(pages.map((page) => [page.id, page])), [pages]);
  const templateOptions = useMemo(() => {
    const categoryLabelMap = new Map(TEMPLATE_CATEGORY_OPTIONS.map((item) => [item.value, item.label]));
    const categoryOrderMap = new Map(TEMPLATE_CATEGORY_OPTIONS.map((item, index) => [item.value, index]));
    const groups = new Map<string, { label: string; order: number; options: Array<{ label: string; value: string }> }>();

    templates.forEach((template) => {
      const sourceSlug = pageById.get(template.source_page_id || 0)?.slug;
      const categoryKey = String(template.category || sourceSlug || 'uncategorized');
      const groupLabel = categoryLabelMap.get(categoryKey) || `${template.category || sourceSlug || '未分类'}模板`;
      const currentGroup = groups.get(categoryKey) || {
        label: groupLabel,
        order: categoryOrderMap.get(categoryKey) ?? Number.MAX_SAFE_INTEGER,
        options: [],
      };
      currentGroup.options.push({
        label: template.name,
        value: `template:${template.id}`,
      });
      groups.set(categoryKey, currentGroup);
    });

    const groupedOptions = Array.from(groups.values())
      .sort((left, right) => left.order - right.order || left.label.localeCompare(right.label, 'zh-CN'))
      .map((group) => ({
        label: group.label,
        options: group.options.sort((left, right) => left.label.localeCompare(right.label, 'zh-CN')),
      }));

    return [
      {
        label: '预置模板',
        options: [{ label: '空白模板', value: BLANK_TEMPLATE_KEY }],
      },
      ...groupedOptions,
    ];
  }, [pageById, templates]);

  const openCreateModal = () => {
    createForm.resetFields();
    const seed = buildVariantPageSeed('home', 'default', getTemplateDisplayName('home', 'default'));
    createForm.setFieldsValue({
      name: seed.name,
      slug: seed.slug,
      terminal_type: 'mobile',
      template_source: BLANK_TEMPLATE_KEY,
    });
    setCreateModalOpen(true);
  };

  const openPublishedPreview = (page?: PageEntity) => {
    const targetPage = page || selectedPage;
    const publishedUrl = buildPublishedStorefrontUrl(previewSettingsQuery.data?.h5_base_url, targetPage);
    if (!publishedUrl) {
      appMessage.warning('请先配置移动端地址并发布页面');
      return;
    }
    window.open(publishedUrl, '_blank', 'noopener,noreferrer');
  };

  const copyPreviewUrl = async () => {
    if (!previewSession?.preview_url) {
      appMessage.warning('请先配置移动端地址');
      return;
    }
    await navigator.clipboard.writeText(previewSession.preview_url);
    appMessage.success('预览链接已复制');
  };

  const copyPublishedUrl = async () => {
    const publishedUrl = buildPublishedStorefrontUrl(previewSettingsQuery.data?.h5_base_url, selectedPage);
    if (!publishedUrl) {
      appMessage.warning('请先配置移动端地址并发布页面');
      return;
    }
    await navigator.clipboard.writeText(publishedUrl);
    appMessage.success('已发布链接已复制');
  };

  const openNavigationEditor = async (page: PageEntity) => {
    const navigation = page.navigation || (await pagesApi.getPageNavigation(page.id).catch(() => DEFAULT_NAVIGATION));
    setNavigationPageId(page.id);
    navigationForm.setFieldsValue(navigation);
    setNavigationModalOpen(true);
  };

  const confirmRemovePage = (page: PageEntity) => {
    Modal.confirm({
      title: `确定移除页面【${page.name}】？移除后不可恢复`,
      okText: '确定',
      cancelText: '取消',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          await removePageMutation.mutateAsync(page.id);
        } catch {
          return;
        }
      },
    });
  };

  const navigationModal = (
    <Modal
      width={760}
      title="底部导航配置"
      open={navigationModalOpen}
      forceRender
      onCancel={() => setNavigationModalOpen(false)}
      onOk={() => navigationForm.submit()}
      confirmLoading={saveNavigationMutation.isPending}
    >
      <Form<PageNavigationConfig>
        form={navigationForm}
        layout="vertical"
        initialValues={DEFAULT_NAVIGATION}
        onFinish={(values) => saveNavigationMutation.mutate(values)}
      >
        <Space size="middle" className="full-width" align="start">
          <Form.Item label="选中颜色" name="activeColor" style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="未选中颜色" name="inactiveColor" style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="背景色" name="backgroundColor" style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="默认选中索引" name="defaultActive" style={{ width: 160 }}>
            <InputNumber min={0} precision={0} style={{ width: '100%' }} />
          </Form.Item>
        </Space>
        <Form.List name="tabs">
          {(fields, { add, remove }) => (
            <Space direction="vertical" className="full-width" size="middle">
              {fields.map((field) => (
                <Card
                  key={field.key}
                  size="small"
                  extra={
                    <Button type="link" danger onClick={() => remove(field.name)}>
                      删除
                    </Button>
                  }
                >
                  <Space direction="vertical" className="full-width">
                    <Space size="middle" className="full-width" align="start">
                      <Form.Item label="名称" name={[field.name, 'label']} style={{ flex: 1 }} rules={[{ required: true, message: '请输入名称' }]}>
                        <Input />
                      </Form.Item>
                      <Form.Item label="图标" name={[field.name, 'icon']} style={{ flex: 1 }} rules={[{ required: true, message: '请输入图标' }]}>
                        <Input placeholder="请输入内置图标标识" />
                      </Form.Item>
                    </Space>
                    <Space size="middle" className="full-width" align="start">
                      <Form.Item label="跳转类型" name={[field.name, 'link', 'type']} style={{ flex: 1 }} rules={[{ required: true, message: '请选择跳转类型' }]}>
                        <Select options={[{ label: '页面', value: 'page' }, { label: '外链', value: 'url' }, { label: '拨号', value: 'phone' }, { label: '小程序', value: 'miniProgram' }]} />
                      </Form.Item>
                      <Form.Item label="跳转值" name={[field.name, 'link', 'value']} style={{ flex: 2 }} rules={[{ required: true, message: '请输入跳转值' }]}>
                        <Input />
                      </Form.Item>
                    </Space>
                  </Space>
                </Card>
              ))}
              <Button
                icon={<PlusOutlined />}
                onClick={() =>
                  add({
                    label: '新标签',
                    icon: 'home',
                    link: { type: 'page', value: '/' },
                  } satisfies NavigationTab)
                }
              >
                添加导航项
              </Button>
            </Space>
          )}
        </Form.List>
      </Form>
    </Modal>
  );

  const createModal = (
    <Modal title="新建页面" open={createModalOpen} forceRender onCancel={() => setCreateModalOpen(false)} onOk={() => createForm.submit()} confirmLoading={createMutation.isPending}>
      <Form<CreatePageFormValues>
        form={createForm}
        layout="vertical"
        onFinish={(values) => createMutation.mutate(values)}
        onValuesChange={(changedValues, allValues) => {
          if (typeof changedValues.name === 'string' && !allValues.slug) {
            createForm.setFieldValue('slug', slugify(changedValues.name));
          }
          if (typeof changedValues.template_source === 'string') {
            if (changedValues.template_source === BLANK_TEMPLATE_KEY) {
              const seed = buildVariantPageSeed('home', 'default', getTemplateDisplayName('home', 'default'));
              createForm.setFieldsValue({ name: seed.name, slug: seed.slug });
              return;
            }
            const templateId = Number(changedValues.template_source.replace('template:', ''));
            const template = templates.find((item) => item.id === templateId);
            if (template) {
              const seed = buildVariantPageSeed(template.category, template.variant, template.name);
              createForm.setFieldsValue({ name: seed.name, slug: seed.slug });
            }
          }
        }}
      >
        <Form.Item label="页面模板" name="template_source" initialValue={BLANK_TEMPLATE_KEY} rules={[{ required: true, message: '请选择页面模板' }]}>
          <Select options={templateOptions} />
        </Form.Item>
        <Form.Item label="页面标题" name="name" rules={[{ required: true, message: '请输入页面标题' }]}>
          <Input />
        </Form.Item>
        <Form.Item label="页面标识" name="slug" rules={[{ required: true, message: '请输入页面标识' }]}>
          <Input />
        </Form.Item>
        <Form.Item label="终端类型" name="terminal_type" initialValue="mobile" rules={[{ required: true, message: '请选择终端类型' }]}>
          <Select options={[{ label: '移动网页端', value: 'mobile' }, { label: '小程序', value: 'miniapp' }, { label: '电脑端', value: 'web' }]} />
        </Form.Item>
      </Form>
    </Modal>
  );

  const saveTemplateModal = (
    <Modal title="保存为全局模板" open={saveTemplateModalOpen} forceRender onCancel={() => setSaveTemplateModalOpen(false)} onOk={() => templateForm.submit()} confirmLoading={saveTemplateMutation.isPending}>
      <Form<{ name: string; description?: string; category?: string; variant?: string }>
        form={templateForm}
        layout="vertical"
        onFinish={(values) => saveTemplateMutation.mutate(values)}
        onValuesChange={(changedValues, allValues) => {
          if (typeof changedValues.name === 'string' && !allValues.description) {
            templateForm.setFieldValue('description', `${changedValues.name} 的运营模板`);
          }
        }}
      >
        <Form.Item label="模板名称" name="name" rules={[{ required: true, message: '请输入模板名称' }]}>
          <Input />
        </Form.Item>
        <Form.Item label="模板说明" name="description">
          <Input.TextArea rows={3} />
        </Form.Item>
        <Form.Item label="页面类型" name="category" initialValue="home">
          <Select options={TEMPLATE_CATEGORY_OPTIONS} />
        </Form.Item>
        <Form.Item label="模板变体" name="variant" initialValue="default">
          <Select options={TEMPLATE_VARIANT_OPTIONS} />
        </Form.Item>
      </Form>
    </Modal>
  );

  const previewModal = (
    <Modal
      width={560}
      title="手机草稿预览"
      open={previewModalOpen}
      onCancel={() => setPreviewModalOpen(false)}
      footer={[
        <Button key="settings" onClick={() => navigate('/settings/page-preview')}>
          配置移动端地址
        </Button>,
        <Button key="published" onClick={() => openPublishedPreview()}>
          打开已发布预览
        </Button>,
        <Button key="copy-published" disabled={!buildPublishedStorefrontUrl(previewSettingsQuery.data?.h5_base_url, selectedPage)} onClick={() => void copyPublishedUrl()}>
          复制已发布链接
        </Button>,
        <Button key="copy" type="primary" disabled={!previewSession?.preview_url} onClick={() => void copyPreviewUrl()}>
          复制预览链接
        </Button>,
      ]}
    >
      {!previewSettingsQuery.data?.h5_base_url ? (
        <Alert
          type="warning"
          showIcon
          message="尚未配置移动端地址"
          description="请先到“系统设置 / 手机预览配置”填写已部署的移动端地址，之后保存页面即可生成可扫码预览的完整链接。"
        />
      ) : null}
      <Space direction="vertical" size="middle" className="full-width" style={{ marginTop: previewSettingsQuery.data?.h5_base_url ? 0 : 16 }}>
        <Alert
          type="info"
          showIcon
          message="草稿态与发布态说明"
          description="草稿手机预览展示最新保存但未必已发布的内容，仅预览链接持有者可见；已发布预览展示线上用户当前可见版本。"
        />
        {buildPublishedStorefrontUrl(previewSettingsQuery.data?.h5_base_url, selectedPage) ? (
          <Typography.Paragraph
            copyable={{ text: buildPublishedStorefrontUrl(previewSettingsQuery.data?.h5_base_url, selectedPage) || '' }}
            style={{ marginBottom: 0 }}
          >
            {buildPublishedStorefrontUrl(previewSettingsQuery.data?.h5_base_url, selectedPage)}
          </Typography.Paragraph>
        ) : (
          <Alert
            type="warning"
            showIcon
            message="暂无已发布移动端链接"
            description="当前页面尚未发布，或尚未配置移动端地址，因此无法生成对外可访问的已发布链接。"
          />
        )}
        {previewSession?.preview_url ? (
          <div style={{ display: 'flex', justifyContent: 'center', paddingTop: 8 }}>
            <QRCodeSVG value={previewSession.preview_url} size={220} />
          </div>
        ) : null}
        {previewSession ? (
          <>
            <Typography.Paragraph copyable={previewSession.preview_url ? { text: previewSession.preview_url } : false} style={{ marginBottom: 0 }}>
              {previewSession.preview_url || `仅生成了预览路径：${previewSession.preview_path}`}
            </Typography.Paragraph>
            <Typography.Text type="secondary">
              预览页面：{previewSession.slug}，有效至：{formatDateTime(previewSession.expires_at)}
            </Typography.Text>
          </>
        ) : null}
      </Space>
    </Modal>
  );

  const siteSettingsDrawer = (
    <Drawer
      width={760}
      title="站点全局设置"
      open={siteSettingsOpen}
      onClose={() => setSiteSettingsOpen(false)}
      extra={<Button type="primary" loading={saveSiteSettingsMutation.isPending} onClick={() => siteSettingsForm.submit()}>保存设置</Button>}
    >
      <Form<SiteSettings>
        form={siteSettingsForm}
        layout="vertical"
        onFinish={(values) => saveSiteSettingsMutation.mutate(values)}
      >
        <Typography.Title level={5}>主题 Token</Typography.Title>
        <Space size="middle" className="full-width" align="start" wrap>
          <Form.Item label="主色" name={['theme', 'primaryColor']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="强调色" name={['theme', 'accentColor']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="页面背景" name={['theme', 'pageBackground']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
        </Space>
        <Space size="middle" className="full-width" align="start" wrap>
          <Form.Item label="卡片背景" name={['theme', 'cardBackground']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="正文颜色" name={['theme', 'textColor']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="弱化文字" name={['theme', 'mutedTextColor']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
        </Space>

        <Typography.Title level={5}>App Shell</Typography.Title>
        <Space size="middle" className="full-width" align="start" wrap>
          <Form.Item label="显示全局 Header" name={['app_shell', 'showHeader']} valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item label="显示全局客服浮窗" name={['app_shell', 'showGlobalCustomerService']} valuePropName="checked">
            <Switch />
          </Form.Item>
        </Space>
        <Space size="middle" className="full-width" align="start" wrap>
          <Form.Item label="Header 标题" name={['app_shell', 'headerTitle']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="Header 背景" name={['app_shell', 'headerBackground']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="Header 文字" name={['app_shell', 'headerTextColor']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
        </Space>

        <Typography.Title level={5}>登录协议文档</Typography.Title>
        <Typography.Paragraph type="secondary">
          客户端登录页会展示协议勾选项，点击协议名称即可查看这里配置的完整内容。
        </Typography.Paragraph>
        <Space direction="vertical" className="full-width" size="middle">
          <Card size="small" title="用户协议">
            <Space direction="vertical" className="full-width" size="middle">
              <Form.Item label="标题" name={['legal_documents', 'userAgreement', 'title']}>
                <Input />
              </Form.Item>
              <Form.Item label="内容" name={['legal_documents', 'userAgreement', 'content']}>
                <Input.TextArea rows={6} showCount maxLength={5000} />
              </Form.Item>
            </Space>
          </Card>
          <Card size="small" title="隐私政策">
            <Space direction="vertical" className="full-width" size="middle">
              <Form.Item label="标题" name={['legal_documents', 'privacyPolicy', 'title']}>
                <Input />
              </Form.Item>
              <Form.Item label="内容" name={['legal_documents', 'privacyPolicy', 'content']}>
                <Input.TextArea rows={6} showCount maxLength={5000} />
              </Form.Item>
            </Space>
          </Card>
          <Card size="small" title="平台服务条款">
            <Space direction="vertical" className="full-width" size="middle">
              <Form.Item label="标题" name={['legal_documents', 'platformServiceTerms', 'title']}>
                <Input />
              </Form.Item>
              <Form.Item label="内容" name={['legal_documents', 'platformServiceTerms', 'content']}>
                <Input.TextArea rows={6} showCount maxLength={5000} />
              </Form.Item>
            </Space>
          </Card>
        </Space>

        <Typography.Title level={5}>全局底部导航默认值</Typography.Title>
        <Space size="middle" className="full-width" align="start">
          <Form.Item label="选中颜色" name={['default_navigation', 'activeColor']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="未选中颜色" name={['default_navigation', 'inactiveColor']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="背景色" name={['default_navigation', 'backgroundColor']} style={{ flex: 1 }}>
            <Input />
          </Form.Item>
          <Form.Item label="默认选中" name={['default_navigation', 'defaultActive']} style={{ width: 160 }}>
            <InputNumber min={0} precision={0} style={{ width: '100%' }} />
          </Form.Item>
        </Space>

        <Typography.Title level={5}>路由与页面绑定</Typography.Title>
        <Form.List name="route_bindings">
          {(fields, { add, remove }) => (
            <Space direction="vertical" className="full-width" size="middle">
              {fields.map((field) => (
                <Card
                  key={field.key}
                  size="small"
                  extra={<Button type="link" danger onClick={() => remove(field.name)}>删除</Button>}
                >
                  <Space size="middle" className="full-width" wrap align="start">
                    <Form.Item label="Key" name={[field.name, 'key']} style={{ width: 120 }}>
                      <Input />
                    </Form.Item>
                    <Form.Item label="路由路径" name={[field.name, 'path']} style={{ flex: 1 }} rules={[{ required: true, message: '请输入路由路径' }]}>
                      <Input placeholder="/pages/index/index" />
                    </Form.Item>
                    <Form.Item label="页面 slug" name={[field.name, 'slug']} style={{ flex: 1 }} rules={[{ required: true, message: '请输入页面 slug' }]}>
                      <Input placeholder="home" />
                    </Form.Item>
                    <Form.Item label="页面标题" name={[field.name, 'title']} style={{ width: 160 }} rules={[{ required: true, message: '请输入标题' }]}>
                      <Input />
                    </Form.Item>
                    <Form.Item label="启用" name={[field.name, 'enabled']} valuePropName="checked">
                      <Switch />
                    </Form.Item>
                  </Space>
                </Card>
              ))}
              <Button icon={<PlusOutlined />} onClick={() => add({ key: `page-${Date.now()}`, path: '/pages/runtime/index', slug: '', title: '新页面', enabled: true })}>
                添加路由绑定
              </Button>
            </Space>
          )}
        </Form.List>
      </Form>
    </Drawer>
  );

  if (!isEditorMode) {
    return (
      <div className="page-shell">
        <div className="page-title-row">
          <div>
            <Typography.Title level={3}>站点页面管理</Typography.Title>
            <Typography.Paragraph type="secondary">在同一站点内维护当前生效的页面 schema，并通过全局设置统一底部导航、主题 Token、Header 与路由 slug 绑定；旧的已发布页面不会再出现在列表中。</Typography.Paragraph>
          </div>
          <Space wrap>
            <Button onClick={() => setSiteSettingsOpen(true)}>站点设置</Button>
            <Button onClick={() => navigate('/templates')}>模板管理</Button>
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreateModal}>
              新建页面
            </Button>
          </Space>
        </div>

        <Card>
          <Typography.Paragraph type="secondary">
            当前按站点设置中的启用路由同步展示{enabledRouteCount ? `，共 ${enabledRouteCount} 个有效页面入口` : ''}；未发布草稿页仍会保留，便于继续编辑和补齐路由绑定。
          </Typography.Paragraph>
          <Space wrap className="toolbar-row">
            <Input.Search allowClear placeholder="搜索页面名称或页面标识" style={{ width: 320 }} onSearch={(value) => setKeyword(value.trim())} />
          </Space>
          <Table<PageEntity>
            rowKey="id"
            loading={pagesQuery.isLoading}
            dataSource={pages}
            pagination={false}
            columns={[
              { title: '页面名称', dataIndex: 'name' },
              { title: '页面标识', dataIndex: 'slug' },
              {
                title: '状态',
                dataIndex: 'status',
                render: (value: string) => <Tag color={value === 'published' ? 'green' : 'gold'}>{value === 'published' ? '已发布' : '草稿'}</Tag>,
              },
              {
                title: '更新时间',
                dataIndex: 'updated_at',
                render: (value?: string | null) => formatDateTime(value),
              },
              {
                title: '操作',
                key: 'actions',
                render: (_, record) => (
                  <Space wrap>
                    <Button type="link" onClick={() => navigate(`/editor?mode=page&id=${record.id}`)}>
                      编辑装修
                    </Button>
                    <Button type="link" onClick={() => void openNavigationEditor(record)}>
                      底部导航
                    </Button>
                    <Button type="link" loading={publishPageFromListMutation.isPending} onClick={() => publishPageFromListMutation.mutate(record.id)}>
                      发布
                    </Button>
                    <Button type="link" onClick={() => openPublishedPreview(record)} disabled={record.status !== 'published' && !record.published_slug}>
                      线上预览
                    </Button>
                    {canRemovePage(record) ? (
                      <Button type="link" className="page-remove-button" loading={removePageMutation.isPending} onClick={() => confirmRemovePage(record)}>
                        移除
                      </Button>
                    ) : null}
                  </Space>
                ),
              },
            ]}
          />
        </Card>

        {createModal}
        {navigationModal}
        {siteSettingsDrawer}
      </div>
    );
  }

  return (
    <div className="page-shell editor-page-shell">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>{isTemplateMode ? '模板装修' : isNewFromTemplateMode ? '模板转页面' : '站点编辑器'}</Typography.Title>
          <Typography.Paragraph type="secondary">
            {isTemplateMode ? '当前为模板编辑模式，保存后模板库与编辑器实时同步。' : '左侧页面栏用于集中切换 C 端页面，中间主画布直接显示真实用户端界面，右侧面板用于模块选中与样式编辑。'}
          </Typography.Paragraph>
        </div>
      </div>

      <Card>
        <Space wrap className="toolbar-row">
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/editor')}>
            返回列表
          </Button>
          <Button disabled={!selectedPage || isTemplateMode || isNewFromTemplateMode} onClick={() => selectedPage && void openNavigationEditor(selectedPage)}>
            配置底部导航
          </Button>
          <Button onClick={() => currentEntityId && queryClient.invalidateQueries({ queryKey: [isTemplateMode || isNewFromTemplateMode ? 'template-detail' : 'page-detail', currentEntityId] })}>
            重新加载
          </Button>
          <Button type="primary" loading={saveMutation.isPending} onClick={() => saveMutation.mutate()}>
            保存
          </Button>
          <Button disabled={isTemplateMode || isNewFromTemplateMode} loading={publishMutation.isPending} onClick={() => publishMutation.mutate()}>
            保存并发布
          </Button>
          <Button disabled={!currentEntityId || isTemplateMode || isNewFromTemplateMode} onClick={() => setSaveTemplateModalOpen(true)}>
            保存为全局模板
          </Button>
          <Button disabled={!currentEntityId || isTemplateMode || isNewFromTemplateMode} loading={createDraftPreviewMutation.isPending} onClick={() => createDraftPreviewMutation.mutate()}>
            手机草稿预览
          </Button>
          <Button disabled={!currentEntityId || isTemplateMode || isNewFromTemplateMode} onClick={() => openPublishedPreview()}>
            线上预览
          </Button>
          <Button onClick={() => navigate('/settings/page-preview')}>
            预览地址配置
          </Button>
          <Button onClick={() => setSiteSettingsOpen(true)}>
            站点设置
          </Button>
          <Button onClick={() => setStructureDrawerOpen(true)}>
            高级结构编辑器
          </Button>
          <Select
            value={previewMode}
            style={{ width: 180 }}
            options={[
              { label: '设备宽 375px', value: 'mobile375' },
              { label: '设计宽 750px', value: 'mobile750' },
            ]}
            onChange={(value: keyof typeof previewDeviceWidths) => setPreviewMode(value)}
          />
          {(selectedPage || selectedTemplate) ? <Tag color="blue">{selectedPageLabel}</Tag> : <Tag>未选择对象</Tag>}
        </Space>
      </Card>

      <div className="editor-grid">
        <Card title="站点页面" className="editor-sidebar-card">
          <Space direction="vertical" className="full-width" size="middle">
            <Input.Search allowClear placeholder="搜索页面" onSearch={(value) => setKeyword(value.trim())} />
            <Table<PageEntity>
              size="small"
              rowKey="id"
              loading={pagesQuery.isLoading}
              dataSource={editingPages}
              pagination={false}
              rowClassName={(record) => (record.id === currentEntityId ? 'ant-table-row-selected' : '')}
              columns={[
                {
                  title: '页面',
                  dataIndex: 'name',
                  render: (_, record) => (
                    <Button type="link" className="editor-page-link" onClick={() => navigate(`/editor?mode=page&id=${record.id}`)}>
                      {record.name}
                    </Button>
                  ),
                },
                {
                  title: '状态',
                  dataIndex: 'status',
                  width: 86,
                  render: (value: string) => <Tag color={value === 'published' ? 'green' : 'gold'}>{value === 'published' ? '已发布' : '草稿'}</Tag>,
                },
              ]}
            />
            <Button icon={<PlusOutlined />} onClick={openCreateModal}>新增页面</Button>
          </Space>
        </Card>
        <Card className="editor-main-card">
          <Space direction="vertical" className="full-width" size="middle">
            <Alert
              type="info"
              showIcon
              message="当前主画布为真实用户端界面"
              description="点击中间页面中的模块即可选中，右侧可直接调整文案和常用样式；更复杂的结构编排可打开“高级结构编辑器”。"
            />
            <div className="editor-canvas-shell">
              <div className="preview-device-shell editor-canvas-device" style={{ maxWidth: previewWidth }}>
                <div className="preview-device-notch" />
                <iframe
                  key={previewFrameKey}
                  ref={previewFrameRef}
                  title="page-preview"
                  src={storefrontEditorPreviewUrl}
                  className="preview-frame"
                  onLoad={() => {
                    postRuntimePreviewPayload();
                    window.setTimeout(() => postSelectedNodeId(), 30);
                  }}
                />
                {currentSourceLoading ? (
                  <div
                    style={{
                      position: 'absolute',
                      inset: 0,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      background: 'rgba(255, 255, 255, 0.62)',
                      backdropFilter: 'blur(2px)',
                      zIndex: 3,
                    }}
                  >
                    <Spin tip="页面同步中..." />
                  </div>
                ) : null}
              </div>
            </div>
          </Space>
        </Card>
        <Card title="模块样式编辑" className="editor-preview-card">
          <Space direction="vertical" className="full-width" size="middle">
            <Alert
              type={selectedNode ? 'success' : 'warning'}
              showIcon
              message={selectedNode ? `已选中：${selectedNode.type}` : '请先点击中间画布中的模块'}
              description={selectedNode ? `节点 ID：${selectedNode.id}` : '中间画布点击模块后，这里会显示可编辑字段。'}
            />
            <div className="editor-quick-insert">
              <Typography.Text strong>快速添加模块</Typography.Text>
              <Space wrap style={{ marginTop: 8 }}>
                {['Text', 'Image', 'Banner', 'SearchBar', 'ProductList', 'Button', 'Grid', 'Spacer'].map((componentType) => (
                  <Button
                    key={componentType}
                    size="small"
                    draggable
                    onDragStart={(event) => {
                      event.dataTransfer.setData('application/x-admin-component-type', componentType);
                      event.dataTransfer.effectAllowed = 'copy';
                    }}
                    onClick={() => appendQuickComponent(componentType)}
                  >
                    {componentType}
                  </Button>
                ))}
              </Space>
            </div>
            {selectedNode ? (
              <Space direction="vertical" className="full-width" size="small">
                {selectedNode.type === 'Banner' || selectedNode.type === 'Carousel' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>轮播配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">自动轮播</Typography.Text>
                      <div style={{ marginTop: 6 }}>
                        <Switch checked={Boolean(selectedNode.props.autoplay ?? true)} onChange={(checked) => updateSelectedNodeField('props', 'autoplay', checked)} />
                      </div>
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">切换间隔(ms)</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.interval || 3000)} min={1000} step={500} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'interval', Number(value || 3000))} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">指示器样式</Typography.Text>
                      <Select
                        value={String(selectedNode.props.indicatorStyle || 'dots')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '圆点', value: 'dots' },
                          { label: '无', value: 'none' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'indicatorStyle', value)}
                      />
                    </div>
                    <Typography.Text strong>轮播项</Typography.Text>
                    {(Array.isArray(selectedNode.props.slides) ? selectedNode.props.slides : []).map((slide, index) => {
                      const currentSlide = (slide && typeof slide === 'object') ? (slide as Record<string, unknown>) : {};
                      const currentLink = (currentSlide.link && typeof currentSlide.link === 'object')
                        ? (currentSlide.link as Record<string, unknown>)
                        : typeof currentSlide.link === 'string' && currentSlide.link
                          ? { type: 'page', value: String(currentSlide.link) }
                          : {};
                      return (
                        <Card
                          key={`slide-${index}`}
                          size="small"
                          className={`editor-sort-card${dragSortHover?.key === 'slides' && dragSortHover.index === index ? ' is-drop-target' : ''}${dragSortState?.key === 'slides' && dragSortState.index === index ? ' is-dragging' : ''}${activeStructuredPreviewItem?.nodeId === selectedNode.id && activeStructuredPreviewItem.key === 'slides' && activeStructuredPreviewItem.index === index ? ' is-active-item' : ''}`}
                          onClick={() => setActiveStructuredPreviewItem({ nodeId: selectedNode.id, key: 'slides', index })}
                          onFocusCapture={() => setActiveStructuredPreviewItem({ nodeId: selectedNode.id, key: 'slides', index })}
                          onDragOver={(event) => handleSortDragOver(event, 'slides', index)}
                          onDrop={(event) => handleSortDrop(event, 'slides', index)}
                          onDragLeave={() => handleSortDragLeave('slides', index)}
                        >
                          <Space direction="vertical" className="full-width" size="small">
                            <div className="editor-structured-index-badge">轮播 #{index + 1}</div>
                            {renderSortHandle('slides', index, '拖拽手柄 · 轮播项')}
                            <Input value={String(currentSlide.imageUrl || currentSlide.image || '')} placeholder="图片地址" onChange={(event) => updateSelectedNodeArrayItemField('slides', index, 'imageUrl', event.target.value)} />
                            <Input value={String(currentSlide.alt || '')} placeholder="图片描述" onChange={(event) => updateSelectedNodeArrayItemField('slides', index, 'alt', event.target.value)} />
                            {renderLinkEditor({
                              pagePathValue: String((currentLink.type === 'page' ? currentLink.value : '') || ''),
                              linkTypeValue: String(currentLink.type || 'page'),
                              linkValue: String(currentLink.value || ''),
                              onPagePathChange: (value) => {
                                updateSelectedNodeArrayItemObjectField('slides', index, 'link', 'type', 'page');
                                updateSelectedNodeArrayItemObjectField('slides', index, 'link', 'value', value);
                              },
                              onLinkTypeChange: (value) => updateSelectedNodeArrayItemObjectField('slides', index, 'link', 'type', value),
                              onLinkValueChange: (value) => updateSelectedNodeArrayItemObjectField('slides', index, 'link', 'value', value),
                            })}
                            <Space wrap>
                              <Button size="small" disabled={index === 0} onClick={() => moveSelectedNodeArrayItem('slides', index, 'up')}>
                                上移
                              </Button>
                              <Button size="small" disabled={index === (Array.isArray(selectedNode.props.slides) ? selectedNode.props.slides.length : 0) - 1} onClick={() => moveSelectedNodeArrayItem('slides', index, 'down')}>
                                下移
                              </Button>
                              <Button danger size="small" onClick={() => removeSelectedNodeArrayItem('slides', index)}>
                                删除轮播项
                              </Button>
                            </Space>
                          </Space>
                        </Card>
                      );
                    })}
                    <Button onClick={() => appendSelectedNodeArrayItem('slides', { imageUrl: '', alt: '', link: '' })}>
                      添加轮播项
                    </Button>
                  </div>
                ) : null}
                {selectedNode.type === 'ProductList' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>商品列表配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">标题</Typography.Text>
                      <Input value={String(selectedNode.props.title || '')} onChange={(event) => updateSelectedNodeField('props', 'title', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">数据来源</Typography.Text>
                      <Select
                        value={String(selectedNode.props.dataSource || 'newest')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '最新商品', value: 'newest' },
                          { label: '按分类', value: 'category' },
                          { label: '推荐商品', value: 'recommend' },
                          { label: '指定商品', value: 'manual' },
                          { label: '优惠商品', value: 'promotion' },
                          { label: '秒杀商品', value: 'seckill' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'dataSource', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">分类 ID</Typography.Text>
                      <Input value={String(selectedNode.props.categoryId || '')} onChange={(event) => updateSelectedNodeField('props', 'categoryId', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">商品 ID 列表</Typography.Text>
                      <Input.TextArea rows={3} value={String(selectedNode.props.productIds || '')} placeholder="多个 ID 用逗号分隔" onChange={(event) => updateSelectedNodeField('props', 'productIds', event.target.value)} />
                    </div>
                    <Typography.Text strong>指定商品排序</Typography.Text>
                    {(Array.isArray(selectedNode.props.productIds)
                      ? selectedNode.props.productIds
                      : typeof selectedNode.props.productIds === 'string'
                        ? String(selectedNode.props.productIds).split(',').map((item) => item.trim()).filter(Boolean)
                        : []
                    ).map((productId, index, list) => (
                      <Card
                        key={`product-id-${index}`}
                        size="small"
                        className={`editor-sort-card${dragSortHover?.key === 'productIds' && dragSortHover.index === index ? ' is-drop-target' : ''}${dragSortState?.key === 'productIds' && dragSortState.index === index ? ' is-dragging' : ''}`}
                        onDragOver={(event) => handleSortDragOver(event, 'productIds', index)}
                        onDrop={(event) => handleSortDrop(event, 'productIds', index)}
                        onDragLeave={() => handleSortDragLeave('productIds', index)}
                      >
                        <Space direction="vertical" className="full-width" size="small">
                          {renderSortHandle('productIds', index, '拖拽手柄 · 商品项')}
                          <Input
                            value={String(productId || '')}
                            placeholder="商品 ID"
                            onChange={(event) => updateSelectedNodeScalarArrayItem('productIds', index, event.target.value)}
                          />
                          <Space wrap>
                            <Button size="small" disabled={index === 0} onClick={() => moveSelectedNodeArrayItem('productIds', index, 'up')}>
                              上移
                            </Button>
                            <Button size="small" disabled={index === list.length - 1} onClick={() => moveSelectedNodeArrayItem('productIds', index, 'down')}>
                              下移
                            </Button>
                            <Button danger size="small" onClick={() => removeSelectedNodeArrayItem('productIds', index)}>
                              删除
                            </Button>
                          </Space>
                        </Space>
                      </Card>
                    ))}
                    <Button onClick={() => appendSelectedNodeScalarArrayItem('productIds', '')}>
                      添加指定商品
                    </Button>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">展示数量</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.limit || 6)} min={1} max={50} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'limit', Number(value || 6))} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">布局方式</Typography.Text>
                      <Select
                        value={String(selectedNode.props.layout || 'grid')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '网格', value: 'grid' },
                          { label: '列表', value: 'list' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'layout', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">关键字</Typography.Text>
                      <Input value={String(selectedNode.props.keyword || '')} onChange={(event) => updateSelectedNodeField('props', 'keyword', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">排序规则</Typography.Text>
                      <Select
                        value={String(selectedNode.props.sort || 'newest')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '最新', value: 'newest' },
                          { label: '销量', value: 'sales' },
                          { label: '价格升序', value: 'price_asc' },
                          { label: '价格降序', value: 'price_desc' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'sort', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">列表页路径</Typography.Text>
                      <Input value={String(selectedNode.props.listPagePath || '')} placeholder="/pages/goods/list" onChange={(event) => updateSelectedNodeField('props', 'listPagePath', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">每行列数</Typography.Text>
                      <Select
                        value={Number(selectedNode.props.columns || 2)}
                        style={{ width: '100%' }}
                        options={[
                          { label: '2 列', value: 2 },
                          { label: '3 列', value: 3 },
                          { label: '4 列', value: 4 },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'columns', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">展示样式</Typography.Text>
                      <Select
                        value={String(selectedNode.props.displayStyle || 'card')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '卡片', value: 'card' },
                          { label: '极简', value: 'minimal' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'displayStyle', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">优惠标签策略</Typography.Text>
                      <Select
                        value={String(selectedNode.props.badgeDisplay || 'auto')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '自动识别', value: 'auto' },
                          { label: '全部标签', value: 'all' },
                          { label: '仅优惠标签', value: 'promotion' },
                          { label: '仅秒杀标签', value: 'seckill' },
                          { label: '关闭标签', value: 'none' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'badgeDisplay', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">价格展示策略</Typography.Text>
                      <Select
                        value={String(selectedNode.props.priceDisplay || 'best')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '最低价优先', value: 'best' },
                          { label: '默认售价', value: 'default' },
                          { label: '优惠价优先', value: 'promotion' },
                          { label: '秒杀价优先', value: 'seckill' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'priceDisplay', value)}
                      />
                    </div>
                    <Typography.Text type="secondary">
                      选择“优惠商品”或“秒杀商品”数据来源后，真实画布会自动展示对应营销标签与价格形态。
                    </Typography.Text>
                  </div>
                ) : null}
                {selectedNode.type === 'ActivityFloorNav' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>活动楼层导航配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">标题</Typography.Text>
                      <Input value={String(selectedNode.props.title || '')} onChange={(event) => updateSelectedNodeField('props', 'title', event.target.value)} />
                    </div>
                    <Typography.Text strong>楼层项</Typography.Text>
                    {(Array.isArray(selectedNode.props.items) ? selectedNode.props.items : []).map((item, index) => {
                      const currentItem = (item && typeof item === 'object') ? (item as Record<string, unknown>) : {};
                      return (
                        <Card
                          key={`activity-floor-item-${index}`}
                          size="small"
                          className={`editor-sort-card${dragSortHover?.key === 'items' && dragSortHover.index === index ? ' is-drop-target' : ''}${dragSortState?.key === 'items' && dragSortState.index === index ? ' is-dragging' : ''}`}
                          onDragOver={(event) => handleSortDragOver(event, 'items', index)}
                          onDrop={(event) => handleSortDrop(event, 'items', index)}
                          onDragLeave={() => handleSortDragLeave('items', index)}
                        >
                          <Space direction="vertical" className="full-width" size="small">
                            <div className="editor-structured-index-badge">楼层 #{index + 1}</div>
                            {renderSortHandle('items', index, '拖拽手柄 · 楼层项')}
                            <Input value={String(currentItem.label || '')} placeholder="楼层名称" onChange={(event) => updateSelectedNodeArrayItemField('items', index, 'label', event.target.value)} />
                            <Input value={String(currentItem.subtitle || '')} placeholder="楼层副标题" onChange={(event) => updateSelectedNodeArrayItemField('items', index, 'subtitle', event.target.value)} />
                            <Input value={String(currentItem.targetId || '')} placeholder="目标节点 ID，如 activity_promotion_zone" onChange={(event) => updateSelectedNodeArrayItemField('items', index, 'targetId', event.target.value)} />
                            <Space wrap>
                              <Button size="small" disabled={index === 0} onClick={() => moveSelectedNodeArrayItem('items', index, 'up')}>
                                上移
                              </Button>
                              <Button size="small" disabled={index === (Array.isArray(selectedNode.props.items) ? selectedNode.props.items.length : 0) - 1} onClick={() => moveSelectedNodeArrayItem('items', index, 'down')}>
                                下移
                              </Button>
                              <Button danger size="small" onClick={() => removeSelectedNodeArrayItem('items', index)}>
                                删除楼层
                              </Button>
                            </Space>
                          </Space>
                        </Card>
                      );
                    })}
                    <Button onClick={() => appendSelectedNodeArrayItem('items', { label: '新楼层', subtitle: '楼层说明', targetId: 'activity_promotion_zone' })}>
                      添加楼层项
                    </Button>
                  </div>
                ) : null}
                {selectedNode.type === 'PromotionZone' || selectedNode.type === 'SeckillZone' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>{selectedNode.type === 'PromotionZone' ? '优惠专区配置' : '秒杀专区配置'}</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">专区标题</Typography.Text>
                      <Input value={String(selectedNode.props.title || '')} onChange={(event) => updateSelectedNodeField('props', 'title', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">专区副标题</Typography.Text>
                      <Input.TextArea rows={3} value={String(selectedNode.props.subtitle || '')} onChange={(event) => updateSelectedNodeField('props', 'subtitle', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">专区头图</Typography.Text>
                      <Input value={String(selectedNode.props.coverImage || '')} placeholder="https://..." onChange={(event) => updateSelectedNodeField('props', 'coverImage', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">头图说明</Typography.Text>
                      <Input value={String(selectedNode.props.coverAlt || '')} placeholder="头图描述" onChange={(event) => updateSelectedNodeField('props', 'coverAlt', event.target.value)} />
                    </div>
                    {renderSelectedNodeScopedLinkEditor({
                      pagePathKey: 'coverPagePath',
                      linkKey: 'coverLink',
                      pagePathPlaceholder: '/pages/runtime/index?slug=activity',
                      pagePathLabel: '头图跳转页面',
                      linkTypeLabel: '头图跳转类型',
                      linkValueLabel: '头图跳转值',
                    })}
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">查看更多文案</Typography.Text>
                      <Input value={String(selectedNode.props.moreText || '')} placeholder="查看更多" onChange={(event) => updateSelectedNodeField('props', 'moreText', event.target.value)} />
                    </div>
                    {renderSelectedNodeScopedLinkEditor({
                      pagePathKey: 'morePagePath',
                      linkKey: 'moreLink',
                      pagePathPlaceholder: selectedNode.type === 'PromotionZone' ? '/goods/list?marketing=promotion' : '/goods/list?marketing=seckill',
                      pagePathLabel: '查看更多页面',
                      linkTypeLabel: '查看更多类型',
                      linkValueLabel: '查看更多值',
                    })}
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">展示数量</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.limit || 6)} min={1} max={50} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'limit', Number(value || 6))} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">每行列数</Typography.Text>
                      <Select
                        value={Number(selectedNode.props.columns || 2)}
                        style={{ width: '100%' }}
                        options={[
                          { label: '2 列', value: 2 },
                          { label: '3 列', value: 3 },
                          { label: '4 列', value: 4 },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'columns', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">展示样式</Typography.Text>
                      <Select
                        value={String(selectedNode.props.displayStyle || 'card')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '卡片', value: 'card' },
                          { label: '极简', value: 'minimal' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'displayStyle', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">排序规则</Typography.Text>
                      <Select
                        value={String(selectedNode.props.sort || 'newest')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '最新', value: 'newest' },
                          { label: '销量', value: 'sales' },
                          { label: '价格升序', value: 'price_asc' },
                          { label: '价格降序', value: 'price_desc' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'sort', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">标签策略</Typography.Text>
                      <Select
                        value={String(selectedNode.props.badgeDisplay || (selectedNode.type === 'PromotionZone' ? 'promotion' : 'seckill'))}
                        style={{ width: '100%' }}
                        options={[
                          { label: '自动识别', value: 'auto' },
                          { label: '全部标签', value: 'all' },
                          { label: '仅优惠标签', value: 'promotion' },
                          { label: '仅秒杀标签', value: 'seckill' },
                          { label: '关闭标签', value: 'none' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'badgeDisplay', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">价格策略</Typography.Text>
                      <Select
                        value={String(selectedNode.props.priceDisplay || (selectedNode.type === 'PromotionZone' ? 'promotion' : 'seckill'))}
                        style={{ width: '100%' }}
                        options={[
                          { label: '最低价优先', value: 'best' },
                          { label: '默认售价', value: 'default' },
                          { label: '优惠价优先', value: 'promotion' },
                          { label: '秒杀价优先', value: 'seckill' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'priceDisplay', value)}
                      />
                    </div>
                  </div>
                ) : null}
                {selectedNode.type === 'BottomNavigation' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>底部导航配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">来源</Typography.Text>
                      <Select
                        value={String(selectedNode.props.source || 'manual')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '手动配置', value: 'manual' },
                          { label: '引用页面', value: 'page' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'source', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">导航页面 ID</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.pageId || 0)} min={0} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'pageId', Number(value || 0))} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">选中颜色</Typography.Text>
                      <Input value={String(selectedNode.props.activeColor || '')} onChange={(event) => updateSelectedNodeField('props', 'activeColor', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">未选中颜色</Typography.Text>
                      <Input value={String(selectedNode.props.inactiveColor || '')} onChange={(event) => updateSelectedNodeField('props', 'inactiveColor', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">背景色</Typography.Text>
                      <Input value={String(selectedNode.props.backgroundColor || '')} onChange={(event) => updateSelectedNodeField('props', 'backgroundColor', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">默认选中</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.defaultActive || 0)} min={0} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'defaultActive', Number(value || 0))} />
                    </div>
                    <Typography.Text strong>导航项</Typography.Text>
                    {(Array.isArray(selectedNode.props.tabs) ? selectedNode.props.tabs : []).map((tab, index) => {
                      const currentTab = (tab && typeof tab === 'object') ? (tab as Record<string, unknown>) : {};
                      const currentLink = (currentTab.link && typeof currentTab.link === 'object') ? (currentTab.link as Record<string, unknown>) : {};
                      return (
                        <Card
                          key={`tab-${index}`}
                          size="small"
                          className={`editor-sort-card${dragSortHover?.key === 'tabs' && dragSortHover.index === index ? ' is-drop-target' : ''}${dragSortState?.key === 'tabs' && dragSortState.index === index ? ' is-dragging' : ''}${activeStructuredPreviewItem?.nodeId === selectedNode.id && activeStructuredPreviewItem.key === 'tabs' && activeStructuredPreviewItem.index === index ? ' is-active-item' : ''}`}
                          onClick={() => setActiveStructuredPreviewItem({ nodeId: selectedNode.id, key: 'tabs', index })}
                          onFocusCapture={() => setActiveStructuredPreviewItem({ nodeId: selectedNode.id, key: 'tabs', index })}
                          onDragOver={(event) => handleSortDragOver(event, 'tabs', index)}
                          onDrop={(event) => handleSortDrop(event, 'tabs', index)}
                          onDragLeave={() => handleSortDragLeave('tabs', index)}
                        >
                          <Space direction="vertical" className="full-width" size="small">
                            <div className="editor-structured-index-badge">导航 #{index + 1}</div>
                            {renderSortHandle('tabs', index, '拖拽手柄 · 导航项')}
                            <Input value={String(currentTab.label || '')} placeholder="导航名称" onChange={(event) => updateSelectedNodeArrayItemField('tabs', index, 'label', event.target.value)} />
                            <Input value={String(currentTab.icon || '')} placeholder="图标" onChange={(event) => updateSelectedNodeArrayItemField('tabs', index, 'icon', event.target.value)} />
                            {renderLinkEditor({
                              pagePathValue: String((currentLink.type === 'page' ? currentLink.value : '') || ''),
                              linkTypeValue: String(currentLink.type || 'page'),
                              linkValue: String(currentLink.value || ''),
                              onPagePathChange: (value) => {
                                updateSelectedNodeArrayItemObjectField('tabs', index, 'link', 'type', 'page');
                                updateSelectedNodeArrayItemObjectField('tabs', index, 'link', 'value', value);
                              },
                              onLinkTypeChange: (value) => updateSelectedNodeArrayItemObjectField('tabs', index, 'link', 'type', value),
                              onLinkValueChange: (value) => updateSelectedNodeArrayItemObjectField('tabs', index, 'link', 'value', value),
                            })}
                            <Space wrap>
                              <Button size="small" disabled={index === 0} onClick={() => moveSelectedNodeArrayItem('tabs', index, 'up')}>
                                上移
                              </Button>
                              <Button size="small" disabled={index === (Array.isArray(selectedNode.props.tabs) ? selectedNode.props.tabs.length : 0) - 1} onClick={() => moveSelectedNodeArrayItem('tabs', index, 'down')}>
                                下移
                              </Button>
                              <Button danger size="small" onClick={() => removeSelectedNodeArrayItem('tabs', index)}>
                                删除导航项
                              </Button>
                            </Space>
                          </Space>
                        </Card>
                      );
                    })}
                    <Button onClick={() => appendSelectedNodeArrayItem('tabs', { label: '新导航', icon: 'home', link: { type: 'page', value: '/' } })}>
                      添加导航项
                    </Button>
                  </div>
                ) : null}
                {selectedNode.type === 'Form' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>表单配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">标题</Typography.Text>
                      <Input value={String(selectedNode.props.title || '')} onChange={(event) => updateSelectedNodeField('props', 'title', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">提交按钮文案</Typography.Text>
                      <Input value={String(selectedNode.props.submitText || '')} onChange={(event) => updateSelectedNodeField('props', 'submitText', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">显示提交按钮</Typography.Text>
                      <div style={{ marginTop: 6 }}>
                        <Switch checked={Boolean(selectedNode.props.showSubmit !== false)} onChange={(checked) => updateSelectedNodeField('props', 'showSubmit', checked)} />
                      </div>
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">提交动作类型</Typography.Text>
                      <Input value={String((selectedNode.props.action as Record<string, unknown> | undefined)?.type || 'submit')} onChange={(event) => updateSelectedNodeObjectField('props', 'action', 'type', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">提交动作值</Typography.Text>
                      <Input value={String((selectedNode.props.action as Record<string, unknown> | undefined)?.value || '')} onChange={(event) => updateSelectedNodeObjectField('props', 'action', 'value', event.target.value)} />
                    </div>
                  </div>
                ) : null}
                {selectedNode.type === 'Button' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>按钮配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">按钮文案</Typography.Text>
                      <Input value={String(selectedNode.props.text || '')} onChange={(event) => updateSelectedNodeField('props', 'text', event.target.value)} />
                    </div>
                    {renderSelectedNodeLinkEditor({ pagePathPlaceholder: '/pages/runtime/index?slug=activity' })}
                  </div>
                ) : null}
                {selectedNode.type === 'Image' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>图片配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">图片地址</Typography.Text>
                      <Input value={String(selectedNode.props.src || '')} onChange={(event) => updateSelectedNodeField('props', 'src', event.target.value)} />
                    </div>
                    {renderSelectedNodeLinkEditor({ pagePathPlaceholder: '/pages/runtime/index?slug=home' })}
                  </div>
                ) : null}
                {selectedNode.type === 'Text' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>文本配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">文本内容</Typography.Text>
                      <Input.TextArea rows={3} value={String(selectedNode.props.text || '')} onChange={(event) => updateSelectedNodeField('props', 'text', event.target.value)} />
                    </div>
                    {renderSelectedNodeLinkEditor({ pagePathPlaceholder: '/pages/runtime/index?slug=home' })}
                  </div>
                ) : null}
                {selectedNode.type === 'Tag' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>标签配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">标签文案</Typography.Text>
                      <Input value={String(selectedNode.props.text || '')} onChange={(event) => updateSelectedNodeField('props', 'text', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">图标</Typography.Text>
                      <Input value={String(selectedNode.props.icon || '')} onChange={(event) => updateSelectedNodeField('props', 'icon', event.target.value)} />
                    </div>
                    {renderSelectedNodeLinkEditor({ pagePathPlaceholder: '/pages/runtime/index?slug=home' })}
                  </div>
                ) : null}
                {selectedNode.type === 'SearchBar' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>搜索框配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">占位文案</Typography.Text>
                      <Input value={String(selectedNode.props.placeholder || '')} onChange={(event) => updateSelectedNodeField('props', 'placeholder', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">按钮文案</Typography.Text>
                      <Input value={String(selectedNode.props.searchButtonText || '')} onChange={(event) => updateSelectedNodeField('props', 'searchButtonText', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">动作类型</Typography.Text>
                      <Select
                        value={String(selectedNode.props.action || 'search')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '执行搜索', value: 'search' },
                          { label: '跳转页面', value: 'navigate' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'action', value)}
                      />
                    </div>
                    {renderSelectedNodeLinkEditor({ pagePathPlaceholder: '/pages/goods/list' })}
                  </div>
                ) : null}
                {selectedNode.type === 'ScrollNotice' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>公告配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">数据来源</Typography.Text>
                      <Select
                        value={String(selectedNode.props.source || 'manual')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '手动配置', value: 'manual' },
                          { label: '接口公告', value: 'api' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'source', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">滚动速度(ms)</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.speed || 2500)} min={1500} step={500} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'speed', Number(value || 2500))} />
                    </div>
                    {renderSelectedNodeLinkEditor({
                      pagePathPlaceholder: '/pages/runtime/index?slug=notice',
                      pagePathLabel: '默认页面路径',
                      linkTypeLabel: '默认链接类型',
                      linkValueLabel: '默认链接值',
                    })}
                    <Typography.Text strong>手动公告项</Typography.Text>
                    {(Array.isArray(selectedNode.props.messages) ? selectedNode.props.messages : []).map((message, index) => {
                      const currentMessage = (message && typeof message === 'object') ? (message as Record<string, unknown>) : {};
                      const currentLink = (currentMessage.link && typeof currentMessage.link === 'object') ? (currentMessage.link as Record<string, unknown>) : {};
                      return (
                        <Card
                          key={`notice-${index}`}
                          size="small"
                          className={`editor-sort-card${dragSortHover?.key === 'messages' && dragSortHover.index === index ? ' is-drop-target' : ''}${dragSortState?.key === 'messages' && dragSortState.index === index ? ' is-dragging' : ''}`}
                          onDragOver={(event) => handleSortDragOver(event, 'messages', index)}
                          onDrop={(event) => handleSortDrop(event, 'messages', index)}
                          onDragLeave={() => handleSortDragLeave('messages', index)}
                        >
                          <Space direction="vertical" className="full-width" size="small">
                            {renderSortHandle('messages', index, '拖拽手柄 · 公告项')}
                            <Input value={String(currentMessage.text || '')} placeholder="公告文案" onChange={(event) => updateSelectedNodeArrayItemField('messages', index, 'text', event.target.value)} />
                            {renderLinkEditor({
                              pagePathValue: String(currentMessage.pagePath || ((currentLink.type === 'page' ? currentLink.value : '') || '')),
                              linkTypeValue: String(currentLink.type || 'page'),
                              linkValue: String(currentLink.value || ''),
                              onPagePathChange: (value) => {
                                updateSelectedNodeArrayItemField('messages', index, 'pagePath', value);
                                updateSelectedNodeArrayItemObjectField('messages', index, 'link', 'type', 'page');
                                updateSelectedNodeArrayItemObjectField('messages', index, 'link', 'value', value);
                              },
                              onLinkTypeChange: (value) => updateSelectedNodeArrayItemObjectField('messages', index, 'link', 'type', value),
                              onLinkValueChange: (value) => updateSelectedNodeArrayItemObjectField('messages', index, 'link', 'value', value),
                            })}
                            <Space wrap>
                              <Button size="small" disabled={index === 0} onClick={() => moveSelectedNodeArrayItem('messages', index, 'up')}>上移</Button>
                              <Button size="small" disabled={index === (Array.isArray(selectedNode.props.messages) ? selectedNode.props.messages.length : 0) - 1} onClick={() => moveSelectedNodeArrayItem('messages', index, 'down')}>下移</Button>
                              <Button danger size="small" onClick={() => removeSelectedNodeArrayItem('messages', index)}>删除公告项</Button>
                            </Space>
                          </Space>
                        </Card>
                      );
                    })}
                    <Button onClick={() => appendSelectedNodeArrayItem('messages', { text: '新公告', link: { type: 'page', value: '/' } })}>
                      添加公告项
                    </Button>
                  </div>
                ) : null}
                {selectedNode.type === 'LikeButton' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>点赞组件配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">目标类型</Typography.Text>
                      <Select
                        value={String(selectedNode.props.targetType || 'review')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '评价', value: 'review' },
                          { label: '商品', value: 'product' },
                          { label: '帖子', value: 'post' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'targetType', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">图标样式</Typography.Text>
                      <Select
                        value={String(selectedNode.props.icon || 'heart')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '爱心', value: 'heart' },
                          { label: '点赞', value: 'thumb' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'icon', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">显示计数</Typography.Text>
                      <div style={{ marginTop: 6 }}>
                        <Switch checked={Boolean(selectedNode.props.showCount !== false)} onChange={(checked) => updateSelectedNodeField('props', 'showCount', checked)} />
                      </div>
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">交互后动作</Typography.Text>
                      <Select
                        value={String(selectedNode.props.action || 'likeOnly')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '仅点赞', value: 'likeOnly' },
                          { label: '点赞后跳转', value: 'likeThenNavigate' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'action', value)}
                      />
                    </div>
                    {renderSelectedNodeLinkEditor({ pagePathPlaceholder: '/pages/review/detail?id=1' })}
                  </div>
                ) : null}
                {selectedNode.type === 'CouponBanner' || selectedNode.type === 'CouponCard' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>优惠券横幅配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">优惠券模板 ID</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.couponTemplateId || 0)} min={0} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'couponTemplateId', Number(value || 0))} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">优惠码</Typography.Text>
                      <Input value={String(selectedNode.props.couponCode || '')} onChange={(event) => updateSelectedNodeField('props', 'couponCode', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">标题</Typography.Text>
                      <Input value={String(selectedNode.props.title || '')} onChange={(event) => updateSelectedNodeField('props', 'title', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">副标题</Typography.Text>
                      <Input.TextArea rows={2} value={String(selectedNode.props.subtitle || '')} onChange={(event) => updateSelectedNodeField('props', 'subtitle', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">按钮文案</Typography.Text>
                      <Input value={String(selectedNode.props.buttonText || '')} onChange={(event) => updateSelectedNodeField('props', 'buttonText', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">动作类型</Typography.Text>
                      <Select
                        value={String(selectedNode.props.action || 'claim')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '领取优惠券', value: 'claim' },
                          { label: '跳转页面', value: 'navigate' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'action', value)}
                      />
                    </div>
                    {renderSelectedNodeLinkEditor({ pagePathPlaceholder: '/pages/coupon/index' })}
                  </div>
                ) : null}
                {selectedNode.type === 'CategoryPage' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>分类页配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">标题</Typography.Text>
                      <Input value={String(selectedNode.props.title || '')} onChange={(event) => updateSelectedNodeField('props', 'title', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">分类来源</Typography.Text>
                      <Select
                        value={String(selectedNode.props.sourceMode || 'auto')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '自动获取', value: 'auto' },
                          { label: '手动配置', value: 'manual' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'sourceMode', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">展示方式</Typography.Text>
                      <Select
                        value={String(selectedNode.props.showMode || 'tabs')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '标签页', value: 'tabs' },
                          { label: '网格', value: 'grid' },
                          { label: '列表', value: 'list' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'showMode', value)}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">点击行为</Typography.Text>
                      <Select
                        value={String(selectedNode.props.clickAction || 'openGoodsList')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '打开商品列表', value: 'openGoodsList' },
                          { label: '跳转页面', value: 'jumpToPage' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'clickAction', value)}
                      />
                    </div>
                    {renderSelectedNodeScopedLinkEditor({
                      pagePathKey: 'jumpPagePath',
                      linkKey: 'jumpLink',
                      pagePathPlaceholder: '/pages/goods/list',
                      pagePathLabel: '默认跳转页面',
                      linkTypeLabel: '默认跳转类型',
                      linkValueLabel: '默认跳转值',
                    })}
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">展示数量</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.limit || 6)} min={1} max={50} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'limit', Number(value || 6))} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">显示商品数量</Typography.Text>
                      <div style={{ marginTop: 6 }}>
                        <Switch checked={Boolean(selectedNode.props.showProductCount !== false)} onChange={(checked) => updateSelectedNodeField('props', 'showProductCount', checked)} />
                      </div>
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">显示商品列表</Typography.Text>
                      <div style={{ marginTop: 6 }}>
                        <Switch checked={Boolean(selectedNode.props.showProducts !== false)} onChange={(checked) => updateSelectedNodeField('props', 'showProducts', checked)} />
                      </div>
                    </div>
                    <Typography.Text strong>手动分类</Typography.Text>
                    {(Array.isArray(selectedNode.props.manualCategories) ? selectedNode.props.manualCategories : []).map((item, index) => {
                      const currentItem = (item && typeof item === 'object') ? (item as Record<string, unknown>) : {};
                      return (
                        <Card
                          key={`manual-category-${index}`}
                          size="small"
                          className={`editor-sort-card${dragSortHover?.key === 'manualCategories' && dragSortHover.index === index ? ' is-drop-target' : ''}${dragSortState?.key === 'manualCategories' && dragSortState.index === index ? ' is-dragging' : ''}${activeStructuredPreviewItem?.nodeId === selectedNode.id && activeStructuredPreviewItem.key === 'manualCategories' && activeStructuredPreviewItem.index === index ? ' is-active-item' : ''}`}
                          onClick={() => setActiveStructuredPreviewItem({ nodeId: selectedNode.id, key: 'manualCategories', index })}
                          onFocusCapture={() => setActiveStructuredPreviewItem({ nodeId: selectedNode.id, key: 'manualCategories', index })}
                          onDragOver={(event) => handleSortDragOver(event, 'manualCategories', index)}
                          onDrop={(event) => handleSortDrop(event, 'manualCategories', index)}
                          onDragLeave={() => handleSortDragLeave('manualCategories', index)}
                        >
                          <Space direction="vertical" className="full-width" size="small">
                            <div className="editor-structured-index-badge">分类 #{index + 1}</div>
                            {renderSortHandle('manualCategories', index, '拖拽手柄 · 分类项')}
                            <InputNumber value={Number(currentItem.id || 0)} min={0} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeArrayItemField('manualCategories', index, 'id', Number(value || 0))} />
                            <Input value={String(currentItem.name || '')} placeholder="分类名称" onChange={(event) => updateSelectedNodeArrayItemField('manualCategories', index, 'name', event.target.value)} />
                            {renderArrayItemScopedLinkEditor({
                              arrayKey: 'manualCategories',
                              index,
                              item: currentItem,
                              pagePathPlaceholder: '/pages/goods/list',
                              pagePathLabel: '分类跳转页面',
                              linkTypeLabel: '分类跳转类型',
                              linkValueLabel: '分类跳转值',
                            })}
                            <Input value={String(currentItem.image || '')} placeholder="分类图片" onChange={(event) => updateSelectedNodeArrayItemField('manualCategories', index, 'image', event.target.value)} />
                            <Space wrap>
                              <Button size="small" disabled={index === 0} onClick={() => moveSelectedNodeArrayItem('manualCategories', index, 'up')}>
                                上移
                              </Button>
                              <Button size="small" disabled={index === (Array.isArray(selectedNode.props.manualCategories) ? selectedNode.props.manualCategories.length : 0) - 1} onClick={() => moveSelectedNodeArrayItem('manualCategories', index, 'down')}>
                                下移
                              </Button>
                              <Button danger size="small" onClick={() => removeSelectedNodeArrayItem('manualCategories', index)}>
                                删除分类项
                              </Button>
                            </Space>
                          </Space>
                        </Card>
                      );
                    })}
                    <Button onClick={() => appendSelectedNodeArrayItem('manualCategories', { id: 0, name: '新分类', pagePath: '/category' })}>
                      添加手动分类
                    </Button>
                  </div>
                ) : null}
                {selectedNode.type === 'QuickEntryGrid' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>快捷入口宫格配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">标题</Typography.Text>
                      <Input value={String(selectedNode.props.title || '')} onChange={(event) => updateSelectedNodeField('props', 'title', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">样式方案</Typography.Text>
                      {renderVariantPresetSelector(selectedNode.props.variant, (value) => updateSelectedNodeField('props', 'variant', value), 'quick-entry', {
                        title: String(selectedNode.props.title || '快捷入口'),
                        subtitle: `${Number(selectedNode.props.columns || 4)} 列布局`,
                        items: (Array.isArray(selectedNode.props.items) ? selectedNode.props.items : [])
                          .map((item, index) => {
                            const currentItem = (item && typeof item === 'object') ? (item as Record<string, unknown>) : {};
                            return {
                              icon: String(currentItem.icon || 'grid'),
                              label: String(currentItem.label || `入口${index + 1}`),
                              meta: String(currentItem.subtitle || ''),
                              badgeText: String(currentItem.badgeText || ''),
                              badgeTone: String(currentItem.badgeTone || 'red'),
                              unreadCount: Number(currentItem.unreadCount || 0),
                            };
                          }),
                      }, activeStructuredPreviewItem?.nodeId === selectedNode.id && activeStructuredPreviewItem.key === 'items' ? activeStructuredPreviewItem.index : null)}
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">列数</Typography.Text>
                      <Select
                        value={Number(selectedNode.props.columns || 4)}
                        style={{ width: '100%' }}
                        options={[
                          { label: '2 列', value: 2 },
                          { label: '3 列', value: 3 },
                          { label: '4 列', value: 4 },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'columns', value)}
                      />
                    </div>
                    <Typography.Text strong>入口项</Typography.Text>
                    {(Array.isArray(selectedNode.props.items) ? selectedNode.props.items : []).map((item, index) => {
                      const currentItem = (item && typeof item === 'object') ? (item as Record<string, unknown>) : {};
                      return (
                        <Card
                          key={`quick-entry-${index}`}
                          size="small"
                          className={`editor-sort-card${dragSortHover?.key === 'items' && dragSortHover.index === index ? ' is-drop-target' : ''}${dragSortState?.key === 'items' && dragSortState.index === index ? ' is-dragging' : ''}${activeStructuredPreviewItem?.nodeId === selectedNode.id && activeStructuredPreviewItem.key === 'items' && activeStructuredPreviewItem.index === index ? ' is-active-item' : ''}`}
                          onClick={() => setActiveStructuredPreviewItem({ nodeId: selectedNode.id, key: 'items', index })}
                          onFocusCapture={() => setActiveStructuredPreviewItem({ nodeId: selectedNode.id, key: 'items', index })}
                          onDragOver={(event) => handleSortDragOver(event, 'items', index)}
                          onDrop={(event) => handleSortDrop(event, 'items', index)}
                          onDragLeave={() => handleSortDragLeave('items', index)}
                        >
                          <Space direction="vertical" className="full-width" size="small">
                            <div className="editor-structured-index-badge">入口 #{index + 1}</div>
                            {renderSortHandle('items', index, '拖拽手柄 · 快捷入口')}
                            <Input value={String(currentItem.label || '')} placeholder="入口名称" onChange={(event) => updateSelectedNodeArrayItemField('items', index, 'label', event.target.value)} />
                            <Input value={String(currentItem.subtitle || '')} placeholder="入口副标题" onChange={(event) => updateSelectedNodeArrayItemField('items', index, 'subtitle', event.target.value)} />
                            <div className="editor-field-block">
                              <Typography.Text type="secondary">图标</Typography.Text>
                              {renderIconCardSelector('quick-entry', currentItem.icon, (value) => updateSelectedNodeArrayItemField('items', index, 'icon', value), '点击图标卡片直接切换')}
                            </div>
                            <div className="editor-field-block">
                              <Typography.Text type="secondary">角标文案</Typography.Text>
                              <Input value={String(currentItem.badgeText || '')} placeholder="如 HOT / 新人礼" onChange={(event) => updateSelectedNodeArrayItemField('items', index, 'badgeText', event.target.value)} />
                            </div>
                            <div className="editor-field-block">
                              <Typography.Text type="secondary">徽标色调</Typography.Text>
                              <Select
                                value={String(currentItem.badgeTone || 'red')}
                                style={{ width: '100%' }}
                                options={BADGE_TONE_OPTIONS.map((item) => ({ label: item.label, value: item.value }))}
                                onChange={(value) => updateSelectedNodeArrayItemField('items', index, 'badgeTone', value)}
                              />
                            </div>
                            <div className="editor-field-block">
                              <Typography.Text type="secondary">未读数</Typography.Text>
                              <InputNumber value={Number(currentItem.unreadCount || 0)} min={0} max={999} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeArrayItemField('items', index, 'unreadCount', Number(value || 0))} />
                            </div>
                            {renderArrayItemScopedLinkEditor({
                              arrayKey: 'items',
                              index,
                              item: currentItem,
                              pagePathPlaceholder: '/pages/order/list',
                              pagePathLabel: '入口跳转页面',
                              linkTypeLabel: '入口跳转类型',
                              linkValueLabel: '入口跳转值',
                            })}
                            <Space wrap>
                              <Button size="small" disabled={index === 0} onClick={() => moveSelectedNodeArrayItem('items', index, 'up')}>
                                上移
                              </Button>
                              <Button size="small" disabled={index === (Array.isArray(selectedNode.props.items) ? selectedNode.props.items.length : 0) - 1} onClick={() => moveSelectedNodeArrayItem('items', index, 'down')}>
                                下移
                              </Button>
                              <Button danger size="small" onClick={() => removeSelectedNodeArrayItem('items', index)}>
                                删除入口
                              </Button>
                            </Space>
                          </Space>
                        </Card>
                      );
                    })}
                    <Button onClick={() => appendSelectedNodeArrayItem('items', { label: '新入口', subtitle: '入口说明', icon: 'grid', badgeText: '', badgeTone: 'red', unreadCount: 0, link: { type: 'page', value: '/' } })}>
                      添加入口项
                    </Button>
                  </div>
                ) : null}
                {selectedNode.type === 'ServiceGuaranteeBar' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>服务保障条配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">标题</Typography.Text>
                      <Input value={String(selectedNode.props.title || '')} onChange={(event) => updateSelectedNodeField('props', 'title', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">样式方案</Typography.Text>
                      {renderVariantPresetSelector(selectedNode.props.variant, (value) => updateSelectedNodeField('props', 'variant', value), 'service-guarantee', {
                        title: String(selectedNode.props.title || '服务保障'),
                        subtitle: `${Number(selectedNode.props.columns || 4)} 列承接`,
                        items: (Array.isArray(selectedNode.props.items) ? selectedNode.props.items : [])
                          .map((item, index) => {
                            const currentItem = (item && typeof item === 'object') ? (item as Record<string, unknown>) : {};
                            return {
                              icon: String(currentItem.icon || 'shield'),
                              label: String(currentItem.title || `保障${index + 1}`),
                              meta: String(currentItem.description || currentItem.action || ''),
                            };
                          }),
                      }, activeStructuredPreviewItem?.nodeId === selectedNode.id && activeStructuredPreviewItem.key === 'items' ? activeStructuredPreviewItem.index : null)}
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">列数</Typography.Text>
                      <Select
                        value={Number(selectedNode.props.columns || 4)}
                        style={{ width: '100%' }}
                        options={[
                          { label: '2 列', value: 2 },
                          { label: '3 列', value: 3 },
                          { label: '4 列', value: 4 },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'columns', value)}
                      />
                    </div>
                    <Typography.Text strong>保障项</Typography.Text>
                    {(Array.isArray(selectedNode.props.items) ? selectedNode.props.items : []).map((item, index) => {
                      const currentItem = (item && typeof item === 'object') ? (item as Record<string, unknown>) : {};
                      return (
                        <Card
                          key={`service-item-${index}`}
                          size="small"
                          className={`editor-sort-card${dragSortHover?.key === 'items' && dragSortHover.index === index ? ' is-drop-target' : ''}${dragSortState?.key === 'items' && dragSortState.index === index ? ' is-dragging' : ''}${activeStructuredPreviewItem?.nodeId === selectedNode.id && activeStructuredPreviewItem.key === 'items' && activeStructuredPreviewItem.index === index ? ' is-active-item' : ''}`}
                          onClick={() => setActiveStructuredPreviewItem({ nodeId: selectedNode.id, key: 'items', index })}
                          onFocusCapture={() => setActiveStructuredPreviewItem({ nodeId: selectedNode.id, key: 'items', index })}
                          onDragOver={(event) => handleSortDragOver(event, 'items', index)}
                          onDrop={(event) => handleSortDrop(event, 'items', index)}
                          onDragLeave={() => handleSortDragLeave('items', index)}
                        >
                          <Space direction="vertical" className="full-width" size="small">
                            <div className="editor-structured-index-badge">保障 #{index + 1}</div>
                            {renderSortHandle('items', index, '拖拽手柄 · 保障项')}
                            <Input value={String(currentItem.title || '')} placeholder="保障标题" onChange={(event) => updateSelectedNodeArrayItemField('items', index, 'title', event.target.value)} />
                            <Input value={String(currentItem.description || '')} placeholder="保障说明" onChange={(event) => updateSelectedNodeArrayItemField('items', index, 'description', event.target.value)} />
                            <div className="editor-field-block">
                              <Typography.Text type="secondary">图标</Typography.Text>
                              {renderIconCardSelector('service-guarantee', currentItem.icon, (value) => updateSelectedNodeArrayItemField('items', index, 'icon', value), '选择更贴近业务语义的图标')}
                            </div>
                            <div className="editor-field-block">
                              <Typography.Text type="secondary">点击动作</Typography.Text>
                              <Select
                                value={String(currentItem.action || 'none')}
                                style={{ width: '100%' }}
                                options={SERVICE_ITEM_ACTION_OPTIONS.map((item) => ({ label: item.label, value: item.value }))}
                                onChange={(value) => updateSelectedNodeArrayItemField('items', index, 'action', value)}
                              />
                            </div>
                            {String(currentItem.action || 'none') === 'modal' ? (
                              <>
                                <Input value={String(currentItem.modalTitle || '')} placeholder="弹层标题" onChange={(event) => updateSelectedNodeArrayItemField('items', index, 'modalTitle', event.target.value)} />
                                <Input.TextArea rows={3} value={String(currentItem.modalContent || '')} placeholder="弹层说明内容" onChange={(event) => updateSelectedNodeArrayItemField('items', index, 'modalContent', event.target.value)} />
                              </>
                            ) : null}
                            {String(currentItem.action || 'none') === 'navigate' ? (
                              renderArrayItemScopedLinkEditor({
                                arrayKey: 'items',
                                index,
                                item: currentItem,
                                pagePathPlaceholder: '/pages/user/feedback',
                                pagePathLabel: '保障跳转页面',
                                linkTypeLabel: '保障跳转类型',
                                linkValueLabel: '保障跳转值',
                              })
                            ) : null}
                            <Space wrap>
                              <Button size="small" disabled={index === 0} onClick={() => moveSelectedNodeArrayItem('items', index, 'up')}>
                                上移
                              </Button>
                              <Button size="small" disabled={index === (Array.isArray(selectedNode.props.items) ? selectedNode.props.items.length : 0) - 1} onClick={() => moveSelectedNodeArrayItem('items', index, 'down')}>
                                下移
                              </Button>
                              <Button danger size="small" onClick={() => removeSelectedNodeArrayItem('items', index)}>
                                删除保障项
                              </Button>
                            </Space>
                          </Space>
                        </Card>
                      );
                    })}
                    <Button onClick={() => appendSelectedNodeArrayItem('items', { title: '新保障', description: '服务说明', icon: 'shield', action: 'none' })}>
                      添加保障项
                    </Button>
                  </div>
                ) : null}
                {selectedNode.type === 'AfterSaleEntry' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>售后入口配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">标题</Typography.Text>
                      <Input value={String(selectedNode.props.title || '')} onChange={(event) => updateSelectedNodeField('props', 'title', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">图标</Typography.Text>
                      <Input value={String(selectedNode.props.icon || '')} onChange={(event) => updateSelectedNodeField('props', 'icon', event.target.value)} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">支持类型</Typography.Text>
                      <Input.TextArea
                        rows={2}
                        value={(Array.isArray(selectedNode.props.supportedTypes) ? selectedNode.props.supportedTypes : []).join(', ')}
                        placeholder="如 refund_only, return_refund, exchange"
                        onChange={(event) => updateSelectedNodeField('props', 'supportedTypes', event.target.value.split(',').map((item) => item.trim()).filter(Boolean))}
                      />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">动作类型</Typography.Text>
                      <Select
                        value={String(selectedNode.props.action || 'default')}
                        style={{ width: '100%' }}
                        options={[
                          { label: '默认打开售后页', value: 'default' },
                          { label: '跳转页面', value: 'navigate' },
                        ]}
                        onChange={(value) => updateSelectedNodeField('props', 'action', value)}
                      />
                    </div>
                    {renderSelectedNodeLinkEditor({ pagePathPlaceholder: '/pages/after-sale/list' })}
                  </div>
                ) : null}
                {selectedNode.type === 'AfterSaleProgress' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>售后进度配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">显示退款时间线</Typography.Text>
                      <div style={{ marginTop: 6 }}>
                        <Switch checked={Boolean(selectedNode.props.showRefundTimeline !== false)} onChange={(checked) => updateSelectedNodeField('props', 'showRefundTimeline', checked)} />
                      </div>
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">显示物流轨迹</Typography.Text>
                      <div style={{ marginTop: 6 }}>
                        <Switch checked={Boolean(selectedNode.props.showLogisticsMap !== false)} onChange={(checked) => updateSelectedNodeField('props', 'showLogisticsMap', checked)} />
                      </div>
                    </div>
                  </div>
                ) : null}
                {selectedNode.type === 'AfterSaleList' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>售后列表说明</Typography.Text>
                    <Typography.Text type="secondary">
                      当前售后列表主要读取会员真实售后数据，暂无专属业务字段；可继续使用下方通用样式区调整间距、背景和颜色。
                    </Typography.Text>
                  </div>
                ) : null}
                {selectedNode.type === 'AfterSaleDetailCore' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>售后详情配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">固定售后单 ID</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.afterSaleId || 0)} min={0} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'afterSaleId', Number(value || 0))} />
                    </div>
                    {[
                      ['showRefundTimeline', '显示时间线'],
                      ['showLogisticsMap', '显示物流轨迹'],
                      ['showRefundSection', '显示退款信息'],
                      ['showAddress', '显示收货地址'],
                      ['showReturnAddress', '显示退货地址'],
                      ['showActionBar', '显示操作栏'],
                    ].map(([field, label]) => (
                      <div key={field} className="editor-field-block">
                        <Typography.Text type="secondary">{label}</Typography.Text>
                        <div style={{ marginTop: 6 }}>
                          <Switch checked={Boolean(selectedNode.props[field] !== false)} onChange={(checked) => updateSelectedNodeField('props', field, checked)} />
                        </div>
                      </div>
                    ))}
                  </div>
                ) : null}
                {selectedNode.type === 'AfterSaleApplyForm' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>售后申请表单配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">固定订单 ID</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.orderId || 0)} min={0} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'orderId', Number(value || 0))} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">固定订单项 ID</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.orderItemId || 0)} min={0} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'orderItemId', Number(value || 0))} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">最大凭证数</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.maxImages || 6)} min={1} max={12} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'maxImages', Number(value || 6))} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">显示退款金额</Typography.Text>
                      <div style={{ marginTop: 6 }}>
                        <Switch checked={Boolean(selectedNode.props.showRefundAmount !== false)} onChange={(checked) => updateSelectedNodeField('props', 'showRefundAmount', checked)} />
                      </div>
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">提交文案</Typography.Text>
                      <Input value={String(selectedNode.props.submitText || '')} onChange={(event) => updateSelectedNodeField('props', 'submitText', event.target.value)} />
                    </div>
                  </div>
                ) : null}
                {selectedNode.type === 'ReturnShipmentForm' ? (
                  <div className="editor-structured-section">
                    <Typography.Text strong>退货寄件配置</Typography.Text>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">固定售后单 ID</Typography.Text>
                      <InputNumber value={Number(selectedNode.props.afterSaleId || 0)} min={0} style={{ width: '100%' }} onChange={(value) => updateSelectedNodeField('props', 'afterSaleId', Number(value || 0))} />
                    </div>
                    <div className="editor-field-block">
                      <Typography.Text type="secondary">提交文案</Typography.Text>
                      <Input value={String(selectedNode.props.submitText || '')} onChange={(event) => updateSelectedNodeField('props', 'submitText', event.target.value)} />
                    </div>
                  </div>
                ) : null}
                <Typography.Text strong>Props 配置</Typography.Text>
                {primitivePropEntries.map(([key, value]) => (
                  <div key={`prop-${key}`}>
                    <Typography.Text type="secondary">{key}</Typography.Text>
                    {typeof value === 'boolean' ? (
                      <div style={{ marginTop: 6 }}>
                        <Switch checked={value} onChange={(checked) => updateSelectedNodeField('props', key, checked)} />
                      </div>
                    ) : typeof value === 'number' ? (
                      <InputNumber value={value} style={{ width: '100%' }} onChange={(nextValue) => updateSelectedNodeField('props', key, Number(nextValue || 0))} />
                    ) : (
                      <Input value={String(value || '')} onChange={(event) => updateSelectedNodeField('props', key, event.target.value)} />
                    )}
                  </div>
                ))}
                <div>
                  <Typography.Text type="secondary">Props JSON</Typography.Text>
                  <Input.TextArea rows={6} value={propsJsonText} onChange={(event) => setPropsJsonText(event.target.value)} />
                  <Button style={{ marginTop: 8 }} onClick={() => applySelectedNodeJson('props', propsJsonText)}>
                    应用 Props JSON
                  </Button>
                </div>
                <Typography.Text strong>Style 配置</Typography.Text>
                {primitiveStyleEntries.map(([key, value]) => (
                  <div key={`style-${key}`}>
                    <Typography.Text type="secondary">{key}</Typography.Text>
                    {typeof value === 'boolean' ? (
                      <div style={{ marginTop: 6 }}>
                        <Switch checked={value} onChange={(checked) => updateSelectedNodeField('style', key, checked)} />
                      </div>
                    ) : typeof value === 'number' ? (
                      <InputNumber value={value} style={{ width: '100%' }} onChange={(nextValue) => updateSelectedNodeField('style', key, Number(nextValue || 0))} />
                    ) : (
                      <Input value={String(value || '')} onChange={(event) => updateSelectedNodeField('style', key, event.target.value)} />
                    )}
                  </div>
                ))}
                <div>
                  <Typography.Text type="secondary">Style JSON</Typography.Text>
                  <Input.TextArea rows={6} value={styleJsonText} onChange={(event) => setStyleJsonText(event.target.value)} />
                  <Button style={{ marginTop: 8 }} onClick={() => applySelectedNodeJson('style', styleJsonText)}>
                    应用 Style JSON
                  </Button>
                </div>
                <Button danger disabled={!removableSelectedNode} onClick={removeSelectedNode}>
                  删除当前模块
                </Button>
              </Space>
            ) : null}
          </Space>
        </Card>
      </div>

      {createModal}
      {saveTemplateModal}
      {navigationModal}
      {previewModal}
      {siteSettingsDrawer}
      <Drawer title="高级结构编辑器" open={structureDrawerOpen} width="88vw" onClose={() => setStructureDrawerOpen(false)} destroyOnHidden>
        <Suspense fallback={<div style={{ padding: 48, display: 'flex', justifyContent: 'center' }}><Spin size="large" /></div>}>
          <PuckEditor key={editorInstanceKey} data={editorData} onChange={setEditorData} />
        </Suspense>
      </Drawer>
    </div>
  );
}

export function PreviewRoutePage() {
  const [searchParams] = useSearchParams();
  const params = useParams();
  const storageKey = searchParams.get('storageKey') || undefined;
  const pageId = params.pageId ? Number(params.pageId) : undefined;
  return (
    <Suspense fallback={<div className="fullscreen-loading"><Spin size="large" /></div>}>
      <PreviewPage storageKey={storageKey} pageId={pageId} />
    </Suspense>
  );
}

export function PublishedPageRoutePage() {
  const params = useParams();
  return (
    <Suspense fallback={<div className="fullscreen-loading"><Spin size="large" /></div>}>
      <PreviewPage slug={params.slug} />
    </Suspense>
  );
}
