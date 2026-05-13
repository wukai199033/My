import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Modal } from 'antd';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import PageEditorPage from './PageEditorPage';

const {
  listPagesMock,
  listTemplatesMock,
  getPreviewSettingsMock,
  getPageMock,
  updatePageMock,
  publishPageMock,
  deletePageMock,
  getPageNavigationMock,
  createPageMock,
  saveTemplateMock,
  successMock,
  errorMock,
} = vi.hoisted(() => ({
  listPagesMock: vi.fn(),
  listTemplatesMock: vi.fn(),
  getPreviewSettingsMock: vi.fn(),
  getPageMock: vi.fn(),
  updatePageMock: vi.fn(),
  publishPageMock: vi.fn(),
  deletePageMock: vi.fn(),
  getPageNavigationMock: vi.fn(),
  createPageMock: vi.fn(),
  saveTemplateMock: vi.fn(),
  successMock: vi.fn(),
  errorMock: vi.fn(),
}));

vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual<typeof import('react-router-dom')>('react-router-dom');
  return {
    ...actual,
    useNavigate: () => vi.fn(),
    useParams: () => ({}),
    useSearchParams: () => [new URLSearchParams(), vi.fn()],
  };
});

vi.mock('../api', () => ({
  slugify: (value: string) => value,
  pagePreviewSettingsApi: {
    getSettings: getPreviewSettingsMock,
  },
  pagesApi: {
    listPages: listPagesMock,
    getPage: getPageMock,
    updatePage: updatePageMock,
    publishPage: publishPageMock,
    deletePage: deletePageMock,
    getPageNavigation: getPageNavigationMock,
    createPage: createPageMock,
  },
  templatesApi: {
    listTemplates: listTemplatesMock,
    saveTemplate: saveTemplateMock,
  },
}));

vi.mock('../feedback', () => ({
  appMessage: {
    success: successMock,
    error: errorMock,
    warning: vi.fn(),
  },
}));

vi.mock('../editor', () => ({
  PreviewPage: () => <div>preview-page</div>,
  PuckEditor: () => <div data-testid="puck-editor">mock-editor</div>,
  backendSchemaToPuckData: vi.fn(() => ({ root: { props: {} }, content: [] })),
  extractNavigationFromPuckData: vi.fn(() => null),
  initialPuckData: { root: { props: {} }, content: [] },
  previewWidths: { mobile: 375, miniapp: 430, web: 960 },
  puckDataToBackendSchema: vi.fn(() => ({ id: 'root', type: 'Page', props: {}, style: {}, layout: {}, children: [] })),
}));

function createPage(overrides: Partial<Record<string, unknown>> = {}) {
  return {
    id: 1,
    name: '草稿页',
    slug: 'draft-page',
    terminal_type: 'mobile',
    status: 'draft',
    version: 1,
    page_schema: { id: 'root', type: 'Page', props: {}, style: {}, layout: {}, children: [] },
    navigation: null,
    published_schema: null,
    published_at: null,
    created_by: 1,
    ...overrides,
  };
}

function mockAxiosError(status: number) {
  return {
    isAxiosError: true,
    response: {
      status,
    },
  };
}

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: 0,
      },
      mutations: {
        retry: false,
      },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <PageEditorPage />
    </QueryClientProvider>,
  );
}

async function confirmRemove() {
  const confirmButtons = await screen.findAllByRole('button', { name: /确\s*定/i });
  await userEvent.click(confirmButtons.at(-1)!);
}

describe('PageEditorPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    Modal.destroyAll();
    getPageMock.mockResolvedValue(createPage());
    updatePageMock.mockResolvedValue(createPage());
    publishPageMock.mockResolvedValue(createPage({ status: 'published' }));
    deletePageMock.mockResolvedValue({ detail: 'Page removed' });
    getPageNavigationMock.mockResolvedValue({
      tabs: [],
      activeColor: '#1677ff',
      inactiveColor: '#8c8c8c',
      defaultActive: 0,
      backgroundColor: '#ffffff',
    });
    createPageMock.mockResolvedValue(createPage());
    listTemplatesMock.mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
    });
    getPreviewSettingsMock.mockResolvedValue({
      h5_base_url: null,
      preview_token_ttl_seconds: 1800,
    });
    saveTemplateMock.mockResolvedValue({});
  });

  afterEach(() => {
    Modal.destroyAll();
  });

  it('仅对可移除页面显示移除按钮', async () => {
    listPagesMock.mockResolvedValue({
      items: [createPage(), createPage({ id: 2, name: '已上线页', slug: 'published-page', status: 'published' })],
      total: 2,
      page: 1,
      page_size: 100,
    });

    renderPage();

    expect(await screen.findByText('页面管理')).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: '移除' })).toBeInTheDocument();
    expect(screen.queryByText('已上线页')).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: '发布' })).toHaveLength(2);
    expect(screen.getAllByRole('button', { name: '编辑装修' })).toHaveLength(2);
    expect(screen.getAllByRole('button', { name: '底部导航' })).toHaveLength(2);
    expect(screen.getAllByRole('button', { name: '移除' })).toHaveLength(1);
  });

  it('点击移除后会弹出二次确认弹窗', async () => {
    listPagesMock.mockResolvedValue({
      items: [createPage()],
      total: 1,
      page: 1,
      page_size: 100,
    });

    renderPage();

    await userEvent.click(await screen.findByRole('button', { name: '移除' }));

    expect((await screen.findAllByText('确定移除页面【草稿页】？移除后不可恢复')).length).toBeGreaterThan(0);
    expect(deletePageMock).not.toHaveBeenCalled();
  });

  it('确认移除后调用接口、刷新列表并提示成功', async () => {
    listPagesMock
      .mockResolvedValueOnce({
        items: [createPage()],
        total: 1,
        page: 1,
        page_size: 100,
      })
      .mockResolvedValueOnce({
        items: [],
        total: 0,
        page: 1,
        page_size: 100,
      });

    renderPage();

    await userEvent.click(await screen.findByRole('button', { name: '移除' }));
    await confirmRemove();

    await waitFor(() => {
      expect(deletePageMock).toHaveBeenCalledWith(1);
    });
    await waitFor(() => {
      expect(listPagesMock).toHaveBeenCalledTimes(2);
    });
    expect(successMock).toHaveBeenCalledWith('移除成功');
  });

  it('403 时提示无权限', async () => {
    listPagesMock.mockResolvedValue({
      items: [createPage()],
      total: 1,
      page: 1,
      page_size: 100,
    });
    deletePageMock.mockRejectedValue(mockAxiosError(403));

    renderPage();

    await userEvent.click(await screen.findByRole('button', { name: '移除' }));
    await confirmRemove();

    await waitFor(() => {
      expect(errorMock).toHaveBeenCalledWith('无权限');
    });
  });

  it('409 时提示页面已被使用，无法移除', async () => {
    listPagesMock.mockResolvedValue({
      items: [createPage()],
      total: 1,
      page: 1,
      page_size: 100,
    });
    deletePageMock.mockRejectedValue(mockAxiosError(409));

    renderPage();

    await userEvent.click(await screen.findByRole('button', { name: '移除' }));
    await confirmRemove();

    await waitFor(() => {
      expect(errorMock).toHaveBeenCalledWith('页面已被使用，无法移除');
    });
  });

  it('其他错误时提示移除失败，请重试', async () => {
    listPagesMock.mockResolvedValue({
      items: [createPage()],
      total: 1,
      page: 1,
      page_size: 100,
    });
    deletePageMock.mockRejectedValue(mockAxiosError(500));

    renderPage();

    await userEvent.click(await screen.findByRole('button', { name: '移除' }));
    await confirmRemove();

    await waitFor(() => {
      expect(errorMock).toHaveBeenCalledWith('移除失败，请重试');
    });
  });
});
