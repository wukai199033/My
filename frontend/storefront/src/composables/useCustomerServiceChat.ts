import { computed, ref, toValue, type MaybeRefOrGetter } from 'vue';
import { storefrontApi } from '../api';
import { useAuthStore } from '../stores/auth';
import type { CustomerServiceAvailability, CustomerServiceConversation, CustomerServiceMessage } from '../types';
import { buildCustomerServiceWsUrl, getVisitorId, normalizeAssetUrl } from '../utils/http';
import { isAbortError } from './dynamicData';

type UseCustomerServiceChatOptions = {
  enabled?: MaybeRefOrGetter<boolean>;
  requireLogin?: MaybeRefOrGetter<boolean>;
  onRequireLogin?: () => void;
};

type PendingMessageResolver = {
  resolve: (message: CustomerServiceMessage) => void;
  reject: (error: Error) => void;
  timer: ReturnType<typeof setTimeout>;
};

type RealtimeSocket = {
  send: (payload: string) => Promise<void>;
  close: () => void;
  onOpen: (handler: () => void) => void;
  onMessage: (handler: (data: string) => void) => void;
  onClose: (handler: () => void) => void;
  onError: (handler: () => void) => void;
};

const SOCKET_STALE_TIMEOUT_MS = 45000;

const chatOpen = ref(false);
const chatMessages = ref<CustomerServiceMessage[]>([]);
const chatInput = ref('');
const chatLoading = ref(false);
const chatError = ref('');
const chatUnreadCount = ref(0);
const lastSentMessageId = ref<number | null>(null);
const conversation = ref<CustomerServiceConversation | null>(null);
const sendingChat = ref(false);
const chatAvailability = ref<CustomerServiceAvailability | null>(null);
const socketState = ref<'idle' | 'connecting' | 'connected' | 'reconnecting'>('idle');

let socketClient: RealtimeSocket | null = null;
let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
let heartbeatTimer: ReturnType<typeof setInterval> | null = null;
let availabilityTimer: ReturnType<typeof setInterval> | null = null;
let chatAbortController: AbortController | null = null;
let reconnectAttempt = 0;
let expectedClosingSocket: RealtimeSocket | null = null;
let lastSocketActivityAt = 0;
const pendingMessages = new Map<string, PendingMessageResolver>();

function buildClientMessageId() {
  return `cs-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function getLatestMessageId() {
  return chatMessages.value.reduce((latest, item) => Math.max(latest, Number(item.id || 0)), 0);
}

function syncUnreadCount(history: CustomerServiceMessage[], fallbackUnread = 0) {
  if (chatOpen.value) {
    chatUnreadCount.value = 0;
    return;
  }
  const unreadFromHistory = history.filter((item) => item.sender_type !== 'customer' && !item.is_read).length;
  chatUnreadCount.value = Math.max(unreadFromHistory, Number(fallbackUnread || 0));
}

function mergeMessages(nextMessages: CustomerServiceMessage[]) {
  if (!nextMessages.length) {
    return;
  }
  const merged = new Map<number, CustomerServiceMessage>();
  [...chatMessages.value, ...nextMessages].forEach((message) => {
    merged.set(message.id, message);
  });
  chatMessages.value = [...merged.values()].sort(
    (left, right) => new Date(left.created_at).getTime() - new Date(right.created_at).getTime() || left.id - right.id,
  );
  syncUnreadCount(chatMessages.value, conversation.value?.unread_count || 0);
}

function applyProfileUpdate(payload: {
  participant_type?: string;
  participant_id?: number;
  profile?: { name?: string; avatar_url?: string | null };
}) {
  if (payload.participant_type === 'customer') {
    const currentConversation = conversation.value;
    if (currentConversation && currentConversation.customer_id === payload.participant_id) {
      conversation.value = {
        ...currentConversation,
        customer_name: payload.profile?.name || currentConversation.customer_name,
        customer_avatar_url: normalizeAssetUrl(payload.profile?.avatar_url || currentConversation.customer_avatar_url || null),
      };
    }
    chatMessages.value = chatMessages.value.map((message) =>
      message.sender_type === 'customer'
        ? {
            ...message,
            sender_name: payload.profile?.name || message.sender_name,
            sender_avatar_url: normalizeAssetUrl(payload.profile?.avatar_url || message.sender_avatar_url || null),
          }
        : message,
    );
    return;
  }

  if (payload.participant_type === 'staff') {
    chatMessages.value = chatMessages.value.map((message) =>
      message.sender_type === 'staff' && message.sender_id === payload.participant_id
        ? {
            ...message,
            sender_name: payload.profile?.name || message.sender_name,
            sender_avatar_url: normalizeAssetUrl(payload.profile?.avatar_url || message.sender_avatar_url || null),
          }
        : message,
    );
  }
}

function clearReconnectTimer() {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
}

function clearHeartbeat() {
  if (heartbeatTimer) {
    clearInterval(heartbeatTimer);
    heartbeatTimer = null;
  }
}

function clearAvailabilityPolling() {
  if (availabilityTimer) {
    clearInterval(availabilityTimer);
    availabilityTimer = null;
  }
}

function markSocketActivity() {
  lastSocketActivityAt = Date.now();
}

function hasStaleSocketActivity() {
  return socketState.value === 'connected' && Date.now() - lastSocketActivityAt > SOCKET_STALE_TIMEOUT_MS;
}

function createBrowserSocket(url: string): RealtimeSocket {
  const socket = new WebSocket(url);
  return {
    send(payload) {
      return new Promise<void>((resolve, reject) => {
        if (socket.readyState !== WebSocket.OPEN) {
          reject(new Error('实时消息通道不可用'));
          return;
        }
        try {
          socket.send(payload);
          resolve();
        } catch (error) {
          reject(error instanceof Error ? error : new Error('实时消息发送失败'));
        }
      });
    },
    close() {
      try {
        socket.close();
      } catch {
        // Ignore close failures during reconnect/cleanup.
      }
    },
    onOpen(handler) {
      socket.addEventListener('open', handler);
    },
    onMessage(handler) {
      socket.addEventListener('message', (event) => {
        handler(typeof event.data === 'string' ? event.data : '');
      });
    },
    onClose(handler) {
      socket.addEventListener('close', handler);
    },
    onError(handler) {
      socket.addEventListener('error', handler);
    },
  };
}

async function createUniSocket(url: string): Promise<RealtimeSocket> {
  const socket = await uni.connectSocket({ url });
  return {
    send(payload) {
      return new Promise<void>((resolve, reject) => {
        socket.send({
          data: payload,
          success: () => resolve(),
          fail: (error: { errMsg?: string }) => reject(new Error(error?.errMsg || '实时消息发送失败')),
        });
      });
    },
    close() {
      try {
        socket.close({});
      } catch {
        // Ignore close failures during reconnect/cleanup.
      }
    },
    onOpen(handler) {
      socket.onOpen(handler);
    },
    onMessage(handler) {
      socket.onMessage((result: { data?: string | ArrayBuffer }) => {
        handler(typeof result.data === 'string' ? result.data : '');
      });
    },
    onClose(handler) {
      socket.onClose(handler);
    },
    onError(handler) {
      socket.onError(handler);
    },
  };
}

async function createRealtimeSocket(url: string) {
  if (typeof window !== 'undefined' && typeof window.WebSocket !== 'undefined') {
    return createBrowserSocket(url);
  }
  return createUniSocket(url);
}

function rejectPendingMessages(reason: string) {
  pendingMessages.forEach(({ reject, timer }) => {
    clearTimeout(timer);
    reject(new Error(reason));
  });
  pendingMessages.clear();
}

export function useCustomerServiceChat(options?: UseCustomerServiceChatOptions) {
  const authStore = useAuthStore();
  const enabled = computed(() => (options?.enabled === undefined ? true : Boolean(toValue(options.enabled))));
  const requireLogin = computed(() => Boolean(toValue(options?.requireLogin)));

  const sortedChatMessages = computed(() =>
    [...chatMessages.value].sort((left, right) => new Date(left.created_at).getTime() - new Date(right.created_at).getTime() || left.id - right.id),
  );

  const socketStatusText = computed(() => {
    if (chatAvailability.value?.online) {
      if (socketState.value === 'connected') return '客服在线';
      if (socketState.value === 'connecting' || socketState.value === 'reconnecting') return '客服在线，连接中';
      return '客服在线';
    }
    if (chatAvailability.value) {
      return '当前离线，可留言';
    }
    return socketState.value === 'connecting' || socketState.value === 'reconnecting' ? '正在检测' : '连接中';
  });

  const chatNotice = computed(() => {
    if (!chatAvailability.value) {
      return '';
    }
    if (chatAvailability.value.online) {
      return `当前 ${chatAvailability.value.active_staff_count} 名客服在线，服务时间 ${chatAvailability.value.working_hours}`;
    }
    return chatAvailability.value.message;
  });

  async function fetchAvailability() {
    try {
      chatAvailability.value = await storefrontApi.getCustomerServiceAvailability(chatAbortController?.signal);
    } catch (error) {
      if (!isAbortError(error)) {
        chatError.value = error instanceof Error ? error.message : '客服状态获取失败';
      }
    }
  }

  function startAvailabilityPolling() {
    if (availabilityTimer) {
      return;
    }
    availabilityTimer = setInterval(() => {
      void fetchAvailability();
    }, 15000);
  }

  function cleanupSocket() {
    chatAbortController?.abort();
    chatAbortController = null;
    clearReconnectTimer();
    clearHeartbeat();
    clearAvailabilityPolling();
    lastSocketActivityAt = 0;
    if (socketClient) {
      const currentSocket = socketClient;
      socketClient = null;
      currentSocket.close();
    }
    socketState.value = 'idle';
    reconnectAttempt = 0;
    rejectPendingMessages('消息连接已关闭');
  }

  function scheduleReconnect() {
    if (!enabled.value || !conversation.value) {
      return;
    }
    clearReconnectTimer();
    socketState.value = 'reconnecting';
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      reconnectAttempt += 1;
      void connectSocket(conversation.value!.id);
    }, Math.min(800 * 2 ** reconnectAttempt, 4000));
  }

  function forceReconnect(reason = '实时消息通道异常，正在重连') {
    chatError.value = reason;
    clearHeartbeat();
    const currentSocket = socketClient;
    socketClient = null;
    lastSocketActivityAt = 0;
    if (currentSocket) {
      expectedClosingSocket = currentSocket;
      currentSocket.close();
    }
    scheduleReconnect();
  }

  function sendSocketPayload(payload: Record<string, unknown>) {
    return new Promise<void>((resolve, reject) => {
      const currentSocket = socketClient;
      if (!currentSocket) {
        reject(new Error('实时消息通道不可用'));
        return;
      }
      currentSocket.send(JSON.stringify(payload)).then(resolve).catch(reject);
    });
  }

  function startHeartbeat() {
    clearHeartbeat();
    heartbeatTimer = setInterval(() => {
      if (!socketClient || socketState.value !== 'connected') {
        return;
      }
      if (hasStaleSocketActivity()) {
        forceReconnect('实时消息连接已过期，正在重连');
        return;
      }
      void sendSocketPayload({
        type: 'ping',
        sender_type: 'customer',
      }).catch(() => {
        forceReconnect();
      });
    }, 20000);
  }

  async function requestSocketSync(lastMessageId = getLatestMessageId()) {
    if (!socketClient || socketState.value !== 'connected') {
      return;
    }
    try {
      await sendSocketPayload({
        type: 'sync',
        sender_type: 'customer',
        last_message_id: lastMessageId,
      });
    } catch (error) {
      forceReconnect(error instanceof Error ? error.message : '实时消息通道异常，正在重连');
      throw error;
    }
  }

  async function syncMessagesAfterReconnect() {
    if (!conversation.value) {
      return;
    }
    try {
      const incrementalMessages = await storefrontApi.listMessages(
        conversation.value.id,
        getVisitorId(),
        getLatestMessageId(),
        chatAbortController?.signal,
      );
      mergeMessages(incrementalMessages);
    } catch (error) {
      if (!isAbortError(error)) {
        chatError.value = error instanceof Error ? error.message : '消息补同步失败';
      }
    }
  }

  async function ensureConversation(forceRefresh = false) {
    if (!enabled.value) {
      throw new Error('客服能力当前不可用');
    }
    if (conversation.value && !forceRefresh) return conversation.value;
    if (authStore.loggedIn && !authStore.profile) {
      await authStore.fetchProfile();
    }
    chatAbortController?.abort();
    chatAbortController = new AbortController();
    const created = await storefrontApi.createConversation(
      {
        visitor_identifier: getVisitorId(),
        customer_id: authStore.profile?.customer_id || null,
      },
      chatAbortController.signal,
    );
    conversation.value = created;
    syncUnreadCount(chatMessages.value, created.unread_count);
    return created;
  }

  async function connectSocket(conversationId: number) {
    if (!enabled.value || socketClient) return;
    socketState.value = reconnectAttempt > 0 ? 'reconnecting' : 'connecting';
    const currentSocket = await createRealtimeSocket(buildCustomerServiceWsUrl(conversationId, getVisitorId()));
    if (!currentSocket) return;
    socketClient = currentSocket;
    currentSocket.onOpen(() => {
      reconnectAttempt = 0;
      clearReconnectTimer();
      socketState.value = 'connected';
      chatError.value = '';
      markSocketActivity();
      startHeartbeat();
      void requestSocketSync();
    });
    currentSocket.onMessage((rawPayload) => {
      try {
        markSocketActivity();
        const payload = JSON.parse(rawPayload) as {
          type?: string;
          detail?: string;
          client_message_id?: string;
          messages?: CustomerServiceMessage[];
          message?: CustomerServiceMessage;
          participant_type?: string;
          participant_id?: number;
          profile?: { name?: string; avatar_url?: string | null };
        };
        if (payload.type === 'error') {
          chatError.value = payload.detail || '客服消息异常';
          return;
        }
        if (payload.type === 'pong') {
          return;
        }
        if (payload.type === 'sync' && Array.isArray(payload.messages)) {
          mergeMessages(payload.messages);
          return;
        }
        if (payload.type === 'message' && payload.message) {
          mergeMessages([payload.message]);
          const clientMessageId = payload.client_message_id || '';
          const pending = clientMessageId ? pendingMessages.get(clientMessageId) : undefined;
          if (pending) {
            clearTimeout(pending.timer);
            pending.resolve(payload.message);
            pendingMessages.delete(clientMessageId);
          }
          return;
        }
        if (payload.type === 'profile_updated') {
          applyProfileUpdate(payload);
        }
      } catch {
        chatError.value = '消息解析失败';
      }
    });
    currentSocket.onClose(() => {
      if (expectedClosingSocket === currentSocket) {
        expectedClosingSocket = null;
        if (socketClient === currentSocket) {
          socketClient = null;
        }
        return;
      }
      if (socketClient === currentSocket) {
        socketClient = null;
      }
      lastSocketActivityAt = 0;
      clearHeartbeat();
      scheduleReconnect();
    });
    currentSocket.onError(() => {
      forceReconnect();
    });
  }

  async function restartSocket(conversationId: number) {
    clearReconnectTimer();
    clearHeartbeat();
    reconnectAttempt = 0;
    const currentSocket = socketClient;
    socketClient = null;
    lastSocketActivityAt = 0;
    if (currentSocket) {
      expectedClosingSocket = currentSocket;
      currentSocket.close();
    }
    await connectSocket(conversationId);
  }

  async function ensureRealtimeConnection(conversationId: number) {
    if (!socketClient) {
      await connectSocket(conversationId);
      return;
    }
    if (socketState.value !== 'connected' || hasStaleSocketActivity()) {
      await restartSocket(conversationId);
    }
  }

  async function loadChatHistory(forceRefresh = false) {
    if (!enabled.value) {
      return;
    }
    try {
      chatLoading.value = true;
      chatError.value = '';
      await fetchAvailability();
      const currentConversation = await ensureConversation(forceRefresh);
      const history = await storefrontApi.listMessages(currentConversation.id, getVisitorId(), null, chatAbortController?.signal);
      chatMessages.value = history;
      syncUnreadCount(history, currentConversation.unread_count);
      await ensureRealtimeConnection(currentConversation.id);
      startAvailabilityPolling();
    } catch (error) {
      if (!isAbortError(error)) {
        chatError.value = error instanceof Error ? error.message : '客服消息加载失败';
      }
    } finally {
      chatLoading.value = false;
    }
  }

  async function initializeChat(forceRefresh = false) {
    if (!enabled.value) {
      return;
    }
    try {
      chatError.value = '';
      await fetchAvailability();
      const currentConversation = await ensureConversation(forceRefresh);
      if (forceRefresh || !chatMessages.value.length) {
        const history = await storefrontApi.listMessages(currentConversation.id, getVisitorId(), null, chatAbortController?.signal);
        chatMessages.value = history;
        syncUnreadCount(history, currentConversation.unread_count);
      } else {
        syncUnreadCount(chatMessages.value, currentConversation.unread_count);
      }
      await ensureRealtimeConnection(currentConversation.id);
      await syncMessagesAfterReconnect();
      await requestSocketSync();
      startAvailabilityPolling();
    } catch (error) {
      if (!isAbortError(error)) {
        chatError.value = error instanceof Error ? error.message : '客服初始化失败';
      }
    }
  }

  async function recoverRealtimeSession(forceRefresh = false) {
    if (!enabled.value) {
      return;
    }
    try {
      chatError.value = '';
      await fetchAvailability();
      const currentConversation = await ensureConversation(forceRefresh);
      // Foreground resume may leave the browser WebSocket in a stale "connected"
      // state. Force a fresh socket so new staff messages arrive immediately.
      await restartSocket(currentConversation.id);
      await syncMessagesAfterReconnect();
      await requestSocketSync();
      startAvailabilityPolling();
    } catch (error) {
      if (!isAbortError(error)) {
        chatError.value = error instanceof Error ? error.message : '客服连接恢复失败';
      }
    }
  }

  async function toggleChat() {
    if (!enabled.value) {
      return;
    }
    if (!chatOpen.value && requireLogin.value && !authStore.loggedIn) {
      options?.onRequireLogin?.();
      return;
    }
    chatOpen.value = !chatOpen.value;
    if (chatOpen.value) {
      chatUnreadCount.value = 0;
      await loadChatHistory();
    }
  }

  function closeChat() {
    chatOpen.value = false;
  }

  async function sendMessageViaSocket(content: string, currentConversation: CustomerServiceConversation, clientMessageId: string) {
    return new Promise<CustomerServiceMessage>((resolve, reject) => {
      const timer = setTimeout(async () => {
        pendingMessages.delete(clientMessageId);
        try {
          const fallbackMessage = await storefrontApi.createMessage(
            currentConversation.id,
            getVisitorId(),
            content,
            clientMessageId,
            chatAbortController?.signal,
          );
          resolve(fallbackMessage);
        } catch (error) {
          reject(error instanceof Error ? error : new Error('发送失败'));
        }
      }, 800);

      pendingMessages.set(clientMessageId, { resolve, reject, timer });
      void sendSocketPayload({
        type: 'message',
        sender_type: 'customer',
        content,
        message_type: 'text',
        client_message_id: clientMessageId,
      }).catch(async (error) => {
        clearTimeout(timer);
        pendingMessages.delete(clientMessageId);
        try {
          const fallbackMessage = await storefrontApi.createMessage(
            currentConversation.id,
            getVisitorId(),
            content,
            clientMessageId,
            chatAbortController?.signal,
          );
          resolve(fallbackMessage);
        } catch (fallbackError) {
          reject(fallbackError instanceof Error ? fallbackError : (error instanceof Error ? error : new Error('发送失败')));
        }
      });
    });
  }

  async function sendChat() {
    if (!enabled.value || !chatInput.value.trim() || sendingChat.value) return;
    if (requireLogin.value && !authStore.loggedIn) {
      options?.onRequireLogin?.();
      return;
    }
    try {
      sendingChat.value = true;
      const content = chatInput.value.trim();
      const currentConversation = await ensureConversation();
      await ensureRealtimeConnection(currentConversation.id);
      const clientMessageId = buildClientMessageId();
      const message =
        socketClient && socketState.value === 'connected'
          ? await sendMessageViaSocket(content, currentConversation, clientMessageId)
          : await storefrontApi.createMessage(currentConversation.id, getVisitorId(), content, clientMessageId, chatAbortController?.signal);
      mergeMessages([message]);
      lastSentMessageId.value = message.id;
      chatInput.value = '';
      setTimeout(() => {
        if (lastSentMessageId.value === message.id) {
          lastSentMessageId.value = null;
        }
      }, 500);
    } catch (error) {
      chatError.value = error instanceof Error ? error.message : '发送失败';
    } finally {
      sendingChat.value = false;
    }
  }

  return {
    chatOpen,
    chatMessages,
    chatInput,
    chatLoading,
    chatError,
    chatNotice,
    chatUnreadCount,
    conversation,
    chatAvailability,
    sendingChat,
    lastSentMessageId,
    sortedChatMessages,
    socketStatusText,
    initializeChat,
    recoverRealtimeSession,
    toggleChat,
    closeChat,
    sendChat,
    cleanupSocket,
  };
}
