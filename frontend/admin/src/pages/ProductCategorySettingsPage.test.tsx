import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ProductCategorySettingsPage from './ProductCategorySettingsPage';

const {
  listCategoriesMock,
  createCategoryMock,
  updateCategoryMock,
  deleteCategoryMock,
  successMock,
  errorMock,
} = vi.hoisted(() => ({
  listCategoriesMock: vi.fn(),
  createCategoryMock: vi.fn(),
  updateCategoryMock: vi.fn(),
  deleteCategoryMock: vi.fn(),
  successMock: vi.fn(),
  errorMock: vi.fn(),
}));

vi.mock('../api', () => ({
  productsApi: {
    listCategories: listCategoriesMock,
    createCategory: createCategoryMock,
    updateCategory: updateCategoryMock,
    deleteCategory: deleteCategoryMock,
  },
}));

vi.mock('../feedback', () => ({
  appMessage: {
    success: successMock,
    error: errorMock,
  },
}));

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
      <ProductCategorySettingsPage />
    </QueryClientProvider>,
  );
}

describe('ProductCategorySettingsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    listCategoriesMock.mockResolvedValue([
      { id: 1, name: '手机数码', code: 'electronics', parent_id: null, sort_order: 1, description: '一级分类' },
      { id: 2, name: '手机配件', code: 'mobile-accessories', parent_id: 1, sort_order: 2, description: '二级分类' },
    ]);
    createCategoryMock.mockResolvedValue({ id: 3, name: '家居', code: 'home', parent_id: null, sort_order: 0, description: '' });
    updateCategoryMock.mockResolvedValue({});
    deleteCategoryMock.mockResolvedValue(undefined);
  });

  it('展示两级分类树', async () => {
    renderPage();

    expect(await screen.findByText('商品分类管理')).toBeInTheDocument();
    expect(await screen.findByText('手机数码')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /expand row/i }));
    expect(await screen.findByText('手机配件')).toBeInTheDocument();
    expect(screen.getAllByText(/一级|二级/).length).toBeGreaterThan(0);
  });

  it('可以新增根分类', async () => {
    renderPage();
    await screen.findByText('手机数码');

    await userEvent.click(screen.getByRole('button', { name: /新增根分类/ }));
    await userEvent.type(screen.getByRole('textbox', { name: '分类名称' }), '家居');
    await userEvent.type(screen.getByRole('textbox', { name: '分类编码' }), 'home');
    await userEvent.click(screen.getByRole('button', { name: /OK|确\s*定/i }));

    await waitFor(() => {
      expect(createCategoryMock).toHaveBeenCalledWith({
        name: '家居',
        code: 'home',
        description: '',
        parent_id: null,
        sort_order: 0,
      });
    });
    expect(successMock).toHaveBeenCalled();
  });
});
