import type { QueryClient } from '@tanstack/react-query';
import { Badge } from 'antd';
import type { ReactNode } from 'react';
import type { CustomerServiceConversation } from './api';

export interface CustomerServiceUnreadSummary {
  total_unread: number;
  unread_conversation_count: number;
  by_conversation: Record<string, number>;
  updated_at: string;
}

export interface CustomerServiceConversationListCache {
  items: CustomerServiceConversation[];
  total: number;
  page: number;
  page_size: number;
}

export const CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY = ['customer-service-conversations'] as const;
export const CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY = ['customer-service-unread-summary'] as const;
export const CUSTOMER_SERVICE_UNREAD_SYNC_INTERVAL = 3_000;

function normalizeUnreadCount(value: unknown) {
  const count = Number(value);
  return Number.isFinite(count) && count > 0 ? count : 0;
}

function sortConversations(conversations: CustomerServiceConversation[]) {
  return [...conversations].sort((left, right) => {
    const leftTime = left.last_message_at ? new Date(left.last_message_at).getTime() : 0;
    const rightTime = right.last_message_at ? new Date(right.last_message_at).getTime() : 0;
    if (leftTime !== rightTime) {
      return rightTime - leftTime;
    }
    return right.id - left.id;
  });
}

function withUpdatedSummary(
  current: CustomerServiceUnreadSummary | undefined,
  updater: (summary: CustomerServiceUnreadSummary) => CustomerServiceUnreadSummary,
): CustomerServiceUnreadSummary | undefined {
  if (!current) {
    return current;
  }
  const next = updater(current);
  return {
    ...next,
    total_unread: Math.max(0, next.total_unread),
    unread_conversation_count: Math.max(0, next.unread_conversation_count),
    updated_at: new Date().toISOString(),
  };
}

export function replaceUnreadSummaryCache(queryClient: QueryClient, summary: CustomerServiceUnreadSummary) {
  queryClient.setQueryData(CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY, summary);
}

export function patchConversationListCache(
  queryClient: QueryClient,
  updater: (conversation: CustomerServiceConversation) => CustomerServiceConversation,
) {
  queryClient.setQueriesData(
    { queryKey: CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY },
    (current: CustomerServiceConversationListCache | undefined) =>
      current
        ? {
            ...current,
            items: sortConversations(current.items.map((conversation) => updater(conversation))),
          }
        : current,
  );
}

export function patchConversationRealtimeState(queryClient: QueryClient, conversation: CustomerServiceConversation) {
  patchConversationListCache(queryClient, (current) => (current.id === conversation.id ? { ...current, ...conversation } : current));
  queryClient.setQueriesData(
    { queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY },
    (current: CustomerServiceUnreadSummary | undefined) =>
      withUpdatedSummary(current, (summary) => {
        const previous = normalizeUnreadCount(summary.by_conversation[String(conversation.id)]);
        const nextUnread = normalizeUnreadCount(conversation.unread_count);
        const nextByConversation = { ...summary.by_conversation };

        if (nextUnread > 0) {
          nextByConversation[String(conversation.id)] = nextUnread;
        } else {
          delete nextByConversation[String(conversation.id)];
        }

        return {
          ...summary,
          total_unread: summary.total_unread - previous + nextUnread,
          unread_conversation_count: Object.keys(nextByConversation).length,
          by_conversation: nextByConversation,
        };
      }),
  );
}

export function markConversationAsReadInCache(queryClient: QueryClient, conversationId: number) {
  patchConversationListCache(queryClient, (conversation) =>
    conversation.id === conversationId ? { ...conversation, unread_count: 0 } : conversation,
  );
  queryClient.setQueriesData(
    { queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY },
    (current: CustomerServiceUnreadSummary | undefined) =>
      withUpdatedSummary(current, (summary) => {
        const currentUnread = normalizeUnreadCount(summary.by_conversation[String(conversationId)]);
        if (currentUnread <= 0) {
          return summary;
        }
        const nextByConversation = { ...summary.by_conversation };
        delete nextByConversation[String(conversationId)];
        return {
          ...summary,
          total_unread: summary.total_unread - currentUnread,
          unread_conversation_count: Object.keys(nextByConversation).length,
          by_conversation: nextByConversation,
        };
      }),
  );
}

export function getUnreadSummaryCount(summary?: CustomerServiceUnreadSummary | null) {
  return Math.max(0, summary?.total_unread || 0);
}

export function CustomerServiceMenuBadge(props: {
  count: number;
  collapsed: boolean;
  icon: ReactNode;
  label: string;
}) {
  const { count, collapsed, icon, label } = props;
  const normalizedCount = Math.max(0, count);
  if (normalizedCount <= 0) {
    return {
      icon,
      label,
    };
  }
  if (collapsed) {
    return {
      icon: (
        <Badge count={normalizedCount} overflowCount={99} size="small" offset={[-2, 6]}>
          <span>{icon}</span>
        </Badge>
      ),
      label,
    };
  }
  return {
    icon,
    label: (
      <Badge count={normalizedCount} overflowCount={99} size="small">
        <span>{label}</span>
      </Badge>
    ),
  };
}
