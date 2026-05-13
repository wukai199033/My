import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import CustomerServicePage from './CustomerServicePage';

const {
  listConversationsMock,
  listMessagesMock,
  getSettingsMock,
  createMessageMock,
  assignConversationMock,
  closeConversationMock,
  updateSettingsMock,
  getStaffProfileMock,
  updateStaffProfileMock,
  uploadStaffAvatarMock,
  getAvailabilityMock,
  getUnreadSummaryMock,
  reportPresenceMock,
  getAccessTokenMock,
  buildWebSocketUrlMock,
} = vi.hoisted(() => ({
  listConversationsMock: vi.fn(),
  listMessagesMock: vi.fn(),
  getSettingsMock: vi.fn(),
  createMessageMock: vi.fn(),
  assignConversationMock: vi.fn(),
  closeConversationMock: vi.fn(),
  updateSettingsMock: vi.fn(),
  getStaffProfileMock: vi.fn(),
  updateStaffProfileMock: vi.fn(),
  uploadStaffAvatarMock: vi.fn(),
  getAvailabilityMock: vi.fn(),
  getUnreadSummaryMock: vi.fn(),
  reportPresenceMock: vi.fn(),
  getAccessTokenMock: vi.fn(),
  buildWebSocketUrlMock: vi.fn(),
}));

vi.mock('../api', () => ({
  authStorage: {
    getAccessToken: getAccessTokenMock,
  },
  buildWebSocketUrl: buildWebSocketUrlMock,
  customerServiceApi: {
    listConversations: listConversationsMock,
    listMessages: listMessagesMock,
    getSettings: getSettingsMock,
    createMessage: createMessageMock,
    assignConversation: assignConversationMock,
    closeConversation: closeConversationMock,
    updateSettings: updateSettingsMock,
    getStaffProfile: getStaffProfileMock,
    updateStaffProfile: updateStaffProfileMock,
    uploadStaffAvatar: uploadStaffAvatarMock,
    getAvailability: getAvailabilityMock,
    getUnreadSummary: getUnreadSummaryMock,
    reportPresence: reportPresenceMock,
    normalizeAssetUrl: (value?: string | null) => value || null,
  },
  useAuthStore: (selector: (state: { user: { id: number; username: string; avatar_url?: string | null }; setUser: ReturnType<typeof vi.fn> }) => unknown) =>
    selector({ user: { id: 1, username: 'admin', avatar_url: null }, setUser: vi.fn() }),
}));

class MockWebSocket {
  static OPEN = 1;
  static CLOSED = 3;
  static instances: MockWebSocket[] = [];

  url: string;
  readyState = 0;
  sent: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;

  constructor(url: string) {
    this.url = url;
    MockWebSocket.instances.push(this);
  }

  send(payload: string) {
    this.sent.push(payload);
  }

  close() {
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.();
  }

  triggerOpen() {
    this.readyState = MockWebSocket.OPEN;
    this.onopen?.();
  }

  triggerMessage(payload: unknown) {
    this.onmessage?.({ data: JSON.stringify(payload) });
  }
}

function renderPage(): ReturnType<typeof render> {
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
    <MemoryRouter>
      <QueryClientProvider client={queryClient}>
        <CustomerServicePage />
      </QueryClientProvider>
    </MemoryRouter>,
  );
}

describe('CustomerServicePage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    MockWebSocket.instances = [];
    vi.stubGlobal('WebSocket', MockWebSocket as unknown as typeof WebSocket);

    getAccessTokenMock.mockReturnValue('token-123');
    buildWebSocketUrlMock.mockImplementation((path: string) => `ws://localhost${path}`);
    listConversationsMock.mockResolvedValue({
      items: [
        {
          id: 1,
          visitor_identifier: 'visitor-001',
          customer_id: 101,
          customer_name: '小明',
          customer_avatar_url: null,
          status: 'active',
          unread_count: 2,
          last_message_preview: '第一条消息',
          last_message_at: '2026-05-09T10:00:00Z',
          created_at: '2026-05-09T09:00:00Z',
          updated_at: '2026-05-09T10:00:00Z',
          assigned_to: null,
          assigned_to_name: null,
          assigned_to_avatar_url: null,
        },
        {
          id: 2,
          visitor_identifier: 'visitor-002',
          customer_id: 102,
          customer_name: '小红',
          customer_avatar_url: null,
          status: 'closed',
          unread_count: 0,
          last_message_preview: '第二条消息',
          last_message_at: '2026-05-09T11:00:00Z',
          created_at: '2026-05-09T09:30:00Z',
          updated_at: '2026-05-09T11:00:00Z',
          assigned_to: 1,
          assigned_to_name: 'admin',
          assigned_to_avatar_url: null,
        },
      ],
      total: 2,
      page: 1,
      page_size: 50,
    });
    listMessagesMock.mockImplementation(async (conversationId: number) =>
      conversationId === 2
        ? [
            {
              id: 201,
              conversation_id: 2,
              sender_type: 'customer',
              sender_name: '小红',
              sender_avatar_url: null,
              content: '第二个会话消息',
              message_type: 'text',
              created_at: '2026-05-09T11:00:00Z',
              is_read: false,
            },
          ]
        : [
            {
              id: 101,
              conversation_id: 1,
              sender_type: 'customer',
              sender_name: '小明',
              sender_avatar_url: null,
              content: '第一个会话消息',
              message_type: 'text',
              created_at: '2026-05-09T10:00:00Z',
              is_read: false,
            },
          ],
    );
    getSettingsMock.mockResolvedValue({
      id: 1,
      working_hours: '09:00-18:00',
      welcome_message: '欢迎咨询',
      offline_message: '非工作时间请留言',
      updated_at: '2026-05-09T10:00:00Z',
      updated_by: 1,
    });
    createMessageMock.mockResolvedValue({
      id: 999,
      conversation_id: 1,
      sender_type: 'staff',
      content: 'REST 发送消息',
      message_type: 'text',
      created_at: '2026-05-09T12:00:00Z',
      is_read: false,
    });
    assignConversationMock.mockResolvedValue({});
    closeConversationMock.mockResolvedValue({});
    updateSettingsMock.mockResolvedValue({});
    getStaffProfileMock.mockResolvedValue({
      user_id: 1,
      username: 'admin',
      avatar_url: null,
    });
    updateStaffProfileMock.mockResolvedValue({
      user_id: 1,
      username: 'admin-updated',
      avatar_url: null,
    });
    uploadStaffAvatarMock.mockResolvedValue({
      user_id: 1,
      username: 'admin',
      avatar_url: '/uploads/avatar.png',
    });
    getAvailabilityMock.mockResolvedValue({
      online: true,
      active_staff_count: 1,
      working_hours: '09:00-18:00',
      message: '客服在线',
    });
    getUnreadSummaryMock.mockResolvedValue({
      total_unread: 2,
      unread_conversation_count: 1,
      by_conversation: {
        '1': 2,
      },
      updated_at: '2026-05-09T12:00:00Z',
    });
    reportPresenceMock.mockResolvedValue({
      online: true,
      active_staff_count: 1,
      working_hours: '09:00-18:00',
      message: '客服在线',
    });
  });

  it('默认选中首个会话并支持切换会话', async () => {
    renderPage();

    expect(await screen.findByText('客服工作台')).toBeInTheDocument();
    expect(await screen.findByText('第一个会话消息')).toBeInTheDocument();
    expect(screen.getByText('访客标识：visitor-001')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: /会话 #2/i }));

    await waitFor(() => {
      expect(listMessagesMock).toHaveBeenCalledWith(2);
    });
    expect(await screen.findByText('第二个会话消息')).toBeInTheDocument();
    expect(screen.getByText('访客标识：visitor-002')).toBeInTheDocument();
  });

  it('WebSocket 已连接时通过实时通道发送并接收消息', async () => {
    renderPage();

    await screen.findByText('第一个会话消息');
    expect(MockWebSocket.instances).toHaveLength(1);
    const socket = MockWebSocket.instances[0];
    await act(async () => {
      socket.triggerOpen();
    });

    await userEvent.type(screen.getByPlaceholderText('输入回复内容'), '客服实时回复');
    await userEvent.click(screen.getByRole('button', { name: /发\s*送/ }));

    expect(socket.sent.length).toBeGreaterThanOrEqual(2);
    const realtimeMessagePayload = JSON.parse(socket.sent[socket.sent.length - 1]);
    expect(realtimeMessagePayload).toMatchObject({
      type: 'message',
      content: '客服实时回复',
      message_type: 'text',
      sender_type: 'staff',
    });

    await act(async () => {
      socket.triggerMessage({
        type: 'message',
        message: {
          id: 1001,
          conversation_id: 1,
          sender_type: 'staff',
            sender_id: 1,
            sender_name: 'admin',
            sender_avatar_url: null,
          content: '客服实时回复',
          message_type: 'text',
          created_at: '2026-05-09T12:00:30Z',
          is_read: false,
        },
        client_message_id: realtimeMessagePayload.client_message_id,
        conversation: {
          id: 1,
        },
      });
    });

    await act(async () => {
      socket.triggerMessage({
        type: 'message',
        message: {
          id: 102,
          conversation_id: 1,
          sender_type: 'customer',
            sender_name: '小明',
            sender_avatar_url: null,
          content: '访客新消息',
          message_type: 'text',
          created_at: '2026-05-09T12:01:00Z',
          is_read: false,
        },
        conversation: {
          id: 1,
        },
      });
    });

    expect(await screen.findByText('访客新消息')).toBeInTheDocument();
  });

  it('收到新消息后自动滚动到底部', async () => {
    renderPage();

    const messageList = (await screen.findByText('第一个会话消息')).closest('.customer-service-messages') as HTMLDivElement;
    expect(messageList).toBeTruthy();

    let scrollTopValue = 0;
    Object.defineProperty(messageList, 'scrollHeight', {
      configurable: true,
      get: () => 960,
    });
    Object.defineProperty(messageList, 'scrollTop', {
      configurable: true,
      get: () => scrollTopValue,
      set: (value) => {
        scrollTopValue = Number(value);
      },
    });

    expect(MockWebSocket.instances).toHaveLength(1);
    const socket = MockWebSocket.instances[0];
    await act(async () => {
      socket.triggerOpen();
    });

    scrollTopValue = 0;
    await act(async () => {
      socket.triggerMessage({
        type: 'message',
        message: {
          id: 103,
          conversation_id: 1,
          sender_type: 'customer',
          sender_name: '小明',
          sender_avatar_url: null,
          content: '滚动到底部的新消息',
          message_type: 'text',
          created_at: '2026-05-09T12:02:00Z',
          is_read: false,
        },
        conversation: {
          id: 1,
        },
      });
    });

    expect(await screen.findByText('滚动到底部的新消息')).toBeInTheDocument();
    await waitFor(() => {
      expect(scrollTopValue).toBe(960);
    });
  });

  it('网络恢复后会自动同步未读状态', async () => {
    renderPage();

    await screen.findByText('第一个会话消息');
    expect(getUnreadSummaryMock).toHaveBeenCalled();
    getUnreadSummaryMock.mockClear();

    await act(async () => {
      window.dispatchEvent(new Event('online'));
    });

    await waitFor(() => {
      expect(getUnreadSummaryMock).toHaveBeenCalled();
    });
  });

  it('可以打开客服设置并提交更新', async () => {
    renderPage();

    await screen.findByText('第一个会话消息');
    await userEvent.click(screen.getByRole('button', { name: /客服设置/ }));

    const workingHoursInput = await screen.findByDisplayValue('09:00-18:00');
    await userEvent.clear(workingHoursInput);
    await userEvent.type(workingHoursInput, '10:00-20:00');
    await userEvent.clear(screen.getByDisplayValue('欢迎咨询'));
    await userEvent.type(screen.getByRole('textbox', { name: '欢迎语' }), '您好，请问有什么可以帮您？');
    await userEvent.click(screen.getByRole('button', { name: '保存设置' }));

    await waitFor(() => {
      expect(updateSettingsMock).toHaveBeenCalledWith(
        {
          working_hours: '10:00-20:00',
          welcome_message: '您好，请问有什么可以帮您？',
          offline_message: '非工作时间请留言',
        },
        expect.anything(),
      );
    });
  });
});
