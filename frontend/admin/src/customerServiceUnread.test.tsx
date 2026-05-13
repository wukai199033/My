import { QueryClient } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import {
  CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY,
  CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY,
  CustomerServiceMenuBadge,
  markConversationAsReadInCache,
  patchConversationRealtimeState,
  replaceUnreadSummaryCache,
} from './customerServiceUnread';

function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: 0,
      },
    },
  });
}

const conversationList = {
  items: [
    {
      id: 1,
      visitor_identifier: 'visitor-001',
      customer_id: 101,
      customer_name: '小明',
      customer_avatar_url: null,
      status: 'active' as const,
      unread_count: 2,
      last_message_preview: '未读消息',
      last_message_at: '2026-05-12T10:00:00Z',
      created_at: '2026-05-12T09:00:00Z',
      updated_at: '2026-05-12T10:00:00Z',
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
      status: 'active' as const,
      unread_count: 1,
      last_message_preview: '另外一条消息',
      last_message_at: '2026-05-12T09:30:00Z',
      created_at: '2026-05-12T08:30:00Z',
      updated_at: '2026-05-12T09:30:00Z',
      assigned_to: null,
      assigned_to_name: null,
      assigned_to_avatar_url: null,
    },
  ],
  total: 2,
  page: 1,
  page_size: 50,
};

const unreadSummary = {
  total_unread: 3,
  unread_conversation_count: 2,
  by_conversation: {
    '1': 2,
    '2': 1,
  },
  updated_at: '2026-05-12T10:00:00Z',
};

describe('customerServiceUnread', () => {
  it('可以用实时会话数据同步更新未读缓存', () => {
    const queryClient = createQueryClient();
    queryClient.setQueryData([...CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY, '', undefined], conversationList);
    replaceUnreadSummaryCache(queryClient, unreadSummary);

    patchConversationRealtimeState(queryClient, {
      ...conversationList.items[1],
      unread_count: 4,
      last_message_preview: '新消息',
      last_message_at: '2026-05-12T10:30:00Z',
      updated_at: '2026-05-12T10:30:00Z',
    });

    const nextSummary = queryClient.getQueryData(CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY) as typeof unreadSummary;
    const nextList = queryClient.getQueryData([...CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY, '', undefined]) as typeof conversationList;

    expect(nextSummary.total_unread).toBe(6);
    expect(nextSummary.by_conversation['2']).toBe(4);
    expect(nextList.items[0].id).toBe(2);
    expect(nextList.items[0].unread_count).toBe(4);
  });

  it('查看会话后会立刻清除对应未读缓存', () => {
    const queryClient = createQueryClient();
    queryClient.setQueryData([...CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY, '', undefined], conversationList);
    replaceUnreadSummaryCache(queryClient, unreadSummary);

    markConversationAsReadInCache(queryClient, 1);

    const nextSummary = queryClient.getQueryData(CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY) as typeof unreadSummary;
    const nextList = queryClient.getQueryData([...CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY, '', undefined]) as typeof conversationList;

    expect(nextSummary.total_unread).toBe(1);
    expect(nextSummary.unread_conversation_count).toBe(1);
    expect(nextSummary.by_conversation['1']).toBeUndefined();
    expect(nextList.items.find((item) => item.id === 1)?.unread_count).toBe(0);
  });

  it('菜单角标在展开和收起状态都能显示总未读数', () => {
    const expanded = CustomerServiceMenuBadge({
      count: 12,
      collapsed: false,
      icon: <span>ICON</span>,
      label: '客服中心',
    });
    const collapsed = CustomerServiceMenuBadge({
      count: 12,
      collapsed: true,
      icon: <span>ICON</span>,
      label: '客服中心',
    });

    render(
      <div>
        <div>{expanded.label}</div>
        <div>{collapsed.icon}</div>
      </div>,
    );

    expect(screen.getAllByTitle('12')).toHaveLength(2);
    expect(screen.getByText('客服中心')).toBeInTheDocument();
  });
});
