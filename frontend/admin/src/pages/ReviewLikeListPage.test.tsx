import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ReviewLikeListPage from './ReviewLikeListPage';

const { listReviewLikesMock } = vi.hoisted(() => ({
  listReviewLikesMock: vi.fn(),
}));

vi.mock('../api', () => ({
  reviewLikesAdminApi: {
    listReviewLikes: listReviewLikesMock,
  },
}));

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
    },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <ReviewLikeListPage />
    </QueryClientProvider>,
  );
}

describe('ReviewLikeListPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    listReviewLikesMock.mockResolvedValue({
      items: [
        {
          id: 1,
          review_id: 101,
          review_content: 'Alpha review',
          like_count: 3,
          customer_id: 8,
          customer_name: '李四',
          customer_account: 'lisi@example.com',
          product_id: 6,
          product_name: 'Alpha Phone',
          sku_id: 12,
          sku_code: 'SKU-ALPHA',
          spec_summary: 'Color:Black',
          created_at: '2026-05-11T09:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
    });
  });

  it('默认按点赞时间倒序加载列表', async () => {
    renderPage();

    expect(await screen.findByText('评论点赞列表')).toBeInTheDocument();
    await waitFor(() => {
      expect(listReviewLikesMock).toHaveBeenCalledWith(expect.objectContaining({ sort: 'created_at:desc' }));
    });
  });

  it('支持多字段组合排序', async () => {
    renderPage();
    await screen.findByText('评论点赞列表');

    await userEvent.click(screen.getByRole('button', { name: /添加排序字段/ }));

    await waitFor(() => {
      expect(listReviewLikesMock).toHaveBeenLastCalledWith(expect.objectContaining({ sort: 'created_at:desc,like_count:desc' }));
    });
  });
});
