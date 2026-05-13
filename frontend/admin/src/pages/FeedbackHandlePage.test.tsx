import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import FeedbackHandlePage from './FeedbackHandlePage';

const { listFeedbacksMock, updateFeedbackStatusMock } = vi.hoisted(() => ({
  listFeedbacksMock: vi.fn(),
  updateFeedbackStatusMock: vi.fn(),
}));

vi.mock('../api', () => ({
  feedbacksAdminApi: {
    listFeedbacks: listFeedbacksMock,
    updateFeedbackStatus: updateFeedbackStatusMock,
  },
}));

vi.mock('../feedback', () => ({
  appMessage: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
      mutations: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <FeedbackHandlePage />
    </QueryClientProvider>,
  );
}

describe('FeedbackHandlePage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    listFeedbacksMock.mockResolvedValue({
      items: [
        {
          id: 1,
          customer_id: 10,
          customer_name: '张三',
          customer_account: 'zhangsan@example.com',
          type: 'suggestion',
          content: '建议优化筛选',
          images: [],
          contact: 'zhangsan@example.com',
          status: 'submitted',
          created_at: '2026-05-11T08:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
    });
  });

  it('默认按反馈时间倒序加载列表', async () => {
    renderPage();

    expect(await screen.findByText('意见反馈管理')).toBeInTheDocument();
    await waitFor(() => {
      expect(listFeedbacksMock).toHaveBeenCalledWith(expect.objectContaining({ sort: 'created_at:desc' }));
    });
  });

  it('支持追加第二排序字段', async () => {
    renderPage();
    await screen.findByText('意见反馈管理');

    await userEvent.click(screen.getByRole('button', { name: /添加排序字段/ }));

    await waitFor(() => {
      expect(listFeedbacksMock).toHaveBeenLastCalledWith(expect.objectContaining({ sort: 'created_at:desc,status:desc' }));
    });
  });
});
