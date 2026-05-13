import { SettingOutlined } from '@ant-design/icons';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Alert, Avatar, Badge, Button, Card, Drawer, Empty, Form, Input, Select, Space, Spin, Tag, Typography, Upload } from 'antd';
import dayjs from 'dayjs';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  authStorage,
  buildWebSocketUrl,
  customerServiceApi,
  normalizeAssetUrl,
  type CustomerServiceAvailability,
  type CustomerServiceConversation,
  type CustomerServiceMessage,
  type CustomerServiceSettingsPayload,
  useAuthStore,
} from '../api';
import {
  CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY,
  CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY,
  CUSTOMER_SERVICE_UNREAD_SYNC_INTERVAL,
  markConversationAsReadInCache,
  patchConversationListCache,
  patchConversationRealtimeState,
} from '../customerServiceUnread';

function buildClientMessageId() {
  return `admin-cs-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function getAvatarFallback(name?: string | null) {
  return (name || '?').slice(0, 1).toUpperCase();
}

function patchConversationProfile(
  conversation: CustomerServiceConversation,
  profileEvent: { participant_type?: string; participant_id?: number; profile?: { name?: string; avatar_url?: string | null } },
) {
  const next = { ...conversation };
  if (profileEvent.participant_type === 'customer' && conversation.customer_id === profileEvent.participant_id) {
    next.customer_name = profileEvent.profile?.name || conversation.customer_name;
    next.customer_avatar_url = normalizeAssetUrl(profileEvent.profile?.avatar_url ?? conversation.customer_avatar_url);
  }
  if (profileEvent.participant_type === 'staff' && conversation.assigned_to === profileEvent.participant_id) {
    next.assigned_to_name = profileEvent.profile?.name || conversation.assigned_to_name;
    next.assigned_to_avatar_url = normalizeAssetUrl(profileEvent.profile?.avatar_url ?? conversation.assigned_to_avatar_url);
  }
  return next;
}

function patchMessageProfile(
  message: CustomerServiceMessage,
  profileEvent: { participant_type?: string; participant_id?: number; profile?: { name?: string; avatar_url?: string | null } },
) {
  if (profileEvent.participant_type === 'customer' && message.sender_type === 'customer') {
    return {
      ...message,
      sender_name: profileEvent.profile?.name || message.sender_name,
      sender_avatar_url: normalizeAssetUrl(profileEvent.profile?.avatar_url ?? message.sender_avatar_url),
    };
  }
  if (profileEvent.participant_type === 'staff' && message.sender_type === 'staff' && message.sender_id === profileEvent.participant_id) {
    return {
      ...message,
      sender_name: profileEvent.profile?.name || message.sender_name,
      sender_avatar_url: normalizeAssetUrl(profileEvent.profile?.avatar_url ?? message.sender_avatar_url),
    };
  }
  return message;
}

function CustomerServicePage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const currentUser = useAuthStore((state) => state.user);
  const setAuthUser = useAuthStore((state) => state.setUser);
  const [keyword, setKeyword] = useState('');
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [selectedConversationId, setSelectedConversationId] = useState<number | null>(null);
  const [draft, setDraft] = useState('');
  const [liveMessages, setLiveMessages] = useState<CustomerServiceMessage[]>([]);
  const [socketStatus, setSocketStatus] = useState<'connecting' | 'connected' | 'disconnected'>('disconnected');
  const [socketError, setSocketError] = useState<string | null>(null);
  const [availability, setAvailability] = useState<CustomerServiceAvailability | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsForm] = Form.useForm<CustomerServiceSettingsPayload>();
  const [staffNicknameDraft, setStaffNicknameDraft] = useState('');
  const socketRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const heartbeatTimerRef = useRef<number | null>(null);
  const liveMessagesRef = useRef<CustomerServiceMessage[]>([]);
  const messagesContainerRef = useRef<HTMLDivElement | null>(null);
  const messagesBottomRef = useRef<HTMLDivElement | null>(null);
  const pendingMessageRef = useRef<Map<string, { resolve: (message: CustomerServiceMessage) => void; reject: (error: Error) => void; timer: number }>>(new Map());
  const selectedConversationIdRef = useRef<number | null>(null);

  const conversationsQuery = useQuery({
    queryKey: [...CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY, keyword, statusFilter],
    queryFn: () =>
      customerServiceApi.listConversations({
        keyword,
        status: statusFilter,
        page: 1,
        page_size: 50,
        sort_by: 'last_message_at',
        sort_order: 'desc',
      }),
    refetchInterval: CUSTOMER_SERVICE_UNREAD_SYNC_INTERVAL,
    refetchIntervalInBackground: true,
  });

  useQuery({
    queryKey: [...CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY, currentUser?.id || 'anonymous'],
    queryFn: customerServiceApi.getUnreadSummary,
    staleTime: 0,
    refetchInterval: CUSTOMER_SERVICE_UNREAD_SYNC_INTERVAL,
    refetchIntervalInBackground: true,
  });

  const settingsQuery = useQuery({
    queryKey: ['customer-service-settings'],
    queryFn: customerServiceApi.getSettings,
  });

  const staffProfileQuery = useQuery({
    queryKey: ['customer-service-staff-profile'],
    queryFn: customerServiceApi.getStaffProfile,
  });

  useEffect(() => {
    if (settingsOpen && settingsQuery.data) {
      settingsForm.setFieldsValue({
        working_hours: settingsQuery.data.working_hours,
        welcome_message: settingsQuery.data.welcome_message,
        offline_message: settingsQuery.data.offline_message || '',
      });
    }
  }, [settingsForm, settingsOpen, settingsQuery.data]);

  useEffect(() => {
    if (settingsOpen && staffProfileQuery.data) {
      setStaffNicknameDraft(staffProfileQuery.data.username);
    }
  }, [settingsOpen, staffProfileQuery.data]);

  const selectedConversation = useMemo(
    () => conversationsQuery.data?.items.find((item) => item.id === selectedConversationId) || null,
    [conversationsQuery.data?.items, selectedConversationId],
  );

  useEffect(() => {
    if (!selectedConversationId && conversationsQuery.data?.items.length) {
      setSelectedConversationId(conversationsQuery.data.items[0].id);
    }
  }, [conversationsQuery.data?.items, selectedConversationId]);

  const messagesQuery = useQuery({
    queryKey: ['customer-service-messages', selectedConversationId],
    queryFn: () => customerServiceApi.listMessages(selectedConversationId as number),
    enabled: Boolean(selectedConversationId),
  });

  const reportPresence = async () => {
    try {
      const nextAvailability = await customerServiceApi.reportPresence();
      setAvailability(nextAvailability);
    } catch (error) {
      setSocketError(error instanceof Error ? error.message : '客服在线状态上报失败');
    }
  };

  const clearHeartbeat = () => {
    if (heartbeatTimerRef.current) {
      window.clearInterval(heartbeatTimerRef.current);
      heartbeatTimerRef.current = null;
    }
  };

  const rejectPendingMessages = (reason: string) => {
    pendingMessageRef.current.forEach(({ reject, timer }) => {
      window.clearTimeout(timer);
      reject(new Error(reason));
    });
    pendingMessageRef.current.clear();
  };

  useEffect(() => {
    liveMessagesRef.current = liveMessages;
  }, [liveMessages]);

  useEffect(() => {
    selectedConversationIdRef.current = selectedConversationId;
  }, [selectedConversationId]);

  useEffect(() => {
    if (!selectedConversationId || messagesQuery.isLoading) {
      return;
    }
    const animationFrame = window.requestAnimationFrame(() => {
      const container = messagesContainerRef.current;
      if (container) {
        container.scrollTop = container.scrollHeight;
      } else {
        messagesBottomRef.current?.scrollIntoView({ block: 'end' });
      }
    });
    return () => {
      window.cancelAnimationFrame(animationFrame);
    };
  }, [liveMessages, messagesQuery.isLoading, selectedConversationId]);

  useEffect(() => {
    if (messagesQuery.data) {
      setLiveMessages(messagesQuery.data);
      markConversationAsReadInCache(queryClient, selectedConversationId as number);
      void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY });
      void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY });
    }
  }, [messagesQuery.data, queryClient, selectedConversationId]);

  useEffect(() => {
    if (!selectedConversationId) {
      return;
    }
    markConversationAsReadInCache(queryClient, selectedConversationId);
  }, [queryClient, selectedConversationId]);

  useEffect(() => {
    void customerServiceApi.getAvailability().then(setAvailability).catch(() => undefined);
    void reportPresence();
    const timer = window.setInterval(() => {
      if (document.visibilityState !== 'hidden') {
        void reportPresence();
      }
    }, 15000);
    return () => {
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    const syncUnreadState = () => {
      if (document.visibilityState === 'hidden' || !window.navigator.onLine) {
        return;
      }
      void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY });
      void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY });
      if (selectedConversationIdRef.current) {
        void queryClient.invalidateQueries({ queryKey: ['customer-service-messages', selectedConversationIdRef.current] });
      }
    };
    const handleVisibilityChange = () => syncUnreadState();
    window.addEventListener('online', syncUnreadState);
    window.addEventListener('pageshow', syncUnreadState);
    document.addEventListener('visibilitychange', handleVisibilityChange);
    return () => {
      window.removeEventListener('online', syncUnreadState);
      window.removeEventListener('pageshow', syncUnreadState);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [queryClient]);

  useEffect(() => {
    const token = authStorage.getAccessToken();
    if (!selectedConversationId || !token) {
      return;
    }

    let disposed = false;
    let reconnectAttempt = 0;

    const connect = () => {
      if (disposed) {
        return;
      }
      setSocketStatus('connecting');
      const socket = new WebSocket(
        buildWebSocketUrl(`/ws/cs/${selectedConversationId}`, {
          token,
        }),
      );
      socketRef.current = socket;

      socket.onopen = () => {
        reconnectAttempt = 0;
        setSocketStatus('connected');
        setSocketError(null);
        void reportPresence();
        clearHeartbeat();
        heartbeatTimerRef.current = window.setInterval(() => {
          if (socket.readyState !== WebSocket.OPEN) {
            return;
          }
          socket.send(
            JSON.stringify({
              type: 'ping',
              sender_type: 'staff',
            }),
          );
        }, 20000);
        socket.send(
          JSON.stringify({
            type: 'sync',
            sender_type: 'staff',
            last_message_id: liveMessagesRef.current[liveMessagesRef.current.length - 1]?.id || 0,
          }),
        );
      };

      socket.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data) as {
            type?: string;
            detail?: string;
            client_message_id?: string;
            messages?: CustomerServiceMessage[];
            message?: CustomerServiceMessage;
            conversation?: CustomerServiceConversation;
            participant_type?: string;
            participant_id?: number;
            profile?: { name?: string; avatar_url?: string | null };
          };

          if (payload.type === 'error') {
            setSocketError(payload.detail || '客服连接异常');
            return;
          }

          if (payload.type === 'pong') {
            return;
          }

          if (payload.type === 'sync' && Array.isArray(payload.messages)) {
            const syncMessages = payload.messages;
            setLiveMessages((current) => {
              const merged = new Map<number, CustomerServiceMessage>();
              [...current, ...syncMessages].forEach((message) => {
                merged.set(message.id, message);
              });
              return [...merged.values()].sort(
                (left, right) => new Date(left.created_at).getTime() - new Date(right.created_at).getTime() || left.id - right.id,
              );
            });
            if (selectedConversationIdRef.current) {
              markConversationAsReadInCache(queryClient, selectedConversationIdRef.current);
            }
            void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY });
            return;
          }

          if (payload.type === 'message' && payload.message) {
            const nextMessage = payload.message;
            setLiveMessages((current) => {
              const merged = new Map<number, CustomerServiceMessage>();
              [...current, nextMessage].forEach((message) => {
                merged.set(message.id, message);
              });
              return [...merged.values()].sort(
                (left, right) => new Date(left.created_at).getTime() - new Date(right.created_at).getTime() || left.id - right.id,
              );
            });
            if (payload.conversation) {
              patchConversationRealtimeState(queryClient, payload.conversation);
            }
            if (payload.client_message_id) {
              const pending = pendingMessageRef.current.get(payload.client_message_id);
              if (pending) {
                window.clearTimeout(pending.timer);
                pending.resolve(nextMessage);
                pendingMessageRef.current.delete(payload.client_message_id);
              }
            }
            if (payload.conversation?.id === selectedConversationIdRef.current) {
              markConversationAsReadInCache(queryClient, payload.conversation.id);
              void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY });
            } else {
              void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY });
              void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY });
            }
            void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY });
            if (payload.conversation && payload.conversation.id !== selectedConversationId) {
              void queryClient.invalidateQueries({ queryKey: ['customer-service-messages', payload.conversation.id] });
            }
            return;
          }

          if (payload.type === 'profile_updated') {
            setLiveMessages((current) => current.map((message) => patchMessageProfile(message, payload)));
            patchConversationListCache(queryClient, (conversation) => patchConversationProfile(conversation, payload));
          }
        } catch {
          setSocketError('客服消息解析失败');
        }
      };

      socket.onclose = () => {
        setSocketStatus('disconnected');
        clearHeartbeat();
        if (!disposed) {
          const wait = Math.min(1000 * 2 ** reconnectAttempt, 5000);
          reconnectAttempt += 1;
          reconnectTimerRef.current = window.setTimeout(connect, wait);
        }
      };
    };

    connect();

    return () => {
      disposed = true;
      clearHeartbeat();
      if (reconnectTimerRef.current) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      socketRef.current?.close();
      socketRef.current = null;
      rejectPendingMessages('客服消息连接已关闭');
    };
  }, [queryClient, selectedConversationId]);

  const sendMutation = useMutation({
    mutationFn: async ({ content, clientMessageId }: { content: string; clientMessageId?: string }) => {
      if (!selectedConversationId) {
        throw new Error('请先选择会话');
      }
      return customerServiceApi.createMessage(selectedConversationId, { content, message_type: 'text', client_message_id: clientMessageId });
    },
    onSuccess: (message) => {
      setLiveMessages((current) => {
        const merged = new Map<number, CustomerServiceMessage>();
        [...current, message].forEach((item) => {
          merged.set(item.id, item);
        });
        return [...merged.values()].sort(
          (left, right) => new Date(left.created_at).getTime() - new Date(right.created_at).getTime() || left.id - right.id,
        );
      });
    },
  });

  const assignSelfMutation = useMutation({
    mutationFn: async () => {
      if (!selectedConversationId || !currentUser) {
        throw new Error('当前无法指派');
      }
      return customerServiceApi.assignConversation(selectedConversationId, { assigned_to: currentUser.id });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY });
      void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY });
    },
  });

  const unassignMutation = useMutation({
    mutationFn: async () => {
      if (!selectedConversationId) {
        throw new Error('当前无法取消指派');
      }
      return customerServiceApi.assignConversation(selectedConversationId, { assigned_to: null });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY });
      void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY });
    },
  });

  const closeMutation = useMutation({
    mutationFn: async () => {
      if (!selectedConversationId) {
        throw new Error('当前无法关闭会话');
      }
      return customerServiceApi.closeConversation(selectedConversationId);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_CONVERSATIONS_QUERY_KEY });
      void queryClient.invalidateQueries({ queryKey: ['customer-service-messages', selectedConversationId] });
      void queryClient.invalidateQueries({ queryKey: CUSTOMER_SERVICE_UNREAD_SUMMARY_QUERY_KEY });
    },
  });

  const updateSettingsMutation = useMutation({
    mutationFn: customerServiceApi.updateSettings,
    onSuccess: () => {
      setSettingsOpen(false);
      queryClient.invalidateQueries({ queryKey: ['customer-service-settings'] });
    },
  });

  const updateStaffProfileMutation = useMutation({
    mutationFn: customerServiceApi.updateStaffProfile,
    onSuccess: (profile) => {
      queryClient.setQueryData(['customer-service-staff-profile'], profile);
      if (currentUser) {
        setAuthUser({
          ...currentUser,
          username: profile.username,
          avatar_url: profile.avatar_url,
        });
      }
    },
  });

  const uploadStaffAvatarMutation = useMutation({
    mutationFn: customerServiceApi.uploadStaffAvatar,
    onSuccess: (profile) => {
      queryClient.setQueryData(['customer-service-staff-profile'], profile);
      if (currentUser) {
        setAuthUser({
          ...currentUser,
          username: profile.username,
          avatar_url: profile.avatar_url,
        });
      }
    },
  });

  const sendMessage = async () => {
    const content = draft.trim();
    if (!content) {
      return;
    }
    setDraft('');
    const clientMessageId = buildClientMessageId();

    if (socketRef.current?.readyState === WebSocket.OPEN) {
      await new Promise<CustomerServiceMessage>((resolve, reject) => {
        const timer = window.setTimeout(async () => {
          pendingMessageRef.current.delete(clientMessageId);
          try {
            const fallbackMessage = await sendMutation.mutateAsync({ content, clientMessageId });
            resolve(fallbackMessage);
          } catch (error) {
            reject(error instanceof Error ? error : new Error('发送失败'));
          }
        }, 800);

        pendingMessageRef.current.set(clientMessageId, { resolve, reject, timer });
        try {
          socketRef.current?.send(
            JSON.stringify({
              type: 'message',
              content,
              message_type: 'text',
              sender_type: 'staff',
              client_message_id: clientMessageId,
            }),
          );
        } catch (error) {
          window.clearTimeout(timer);
          pendingMessageRef.current.delete(clientMessageId);
          void sendMutation
            .mutateAsync({ content, clientMessageId })
            .then(resolve)
            .catch((fallbackError) => reject(fallbackError instanceof Error ? fallbackError : (error instanceof Error ? error : new Error('发送失败'))));
        }
      });
      return;
    }

    await sendMutation.mutateAsync({ content, clientMessageId });
  };

  return (
    <div className="page-shell customer-service-page">
      <div className="page-title-row">
        <div>
          <Typography.Title level={3}>客服工作台</Typography.Title>
          <Typography.Paragraph type="secondary">
            管理会话列表、实时消息与客服配置，支持 WebSocket 在线收发和未读提示。
          </Typography.Paragraph>
        </div>
        <Space>
          <Button onClick={() => navigate('/customer-service/feedbacks')}>反馈处理</Button>
          <Button icon={<SettingOutlined />} onClick={() => setSettingsOpen(true)}>
            客服设置
          </Button>
        </Space>
      </div>

      <div className="customer-service-layout">
        <Card title="会话列表" className="customer-service-sidebar">
          <Space direction="vertical" style={{ width: '100%' }} size="middle">
            <Input.Search allowClear placeholder="搜索访客标识或客户信息" onSearch={setKeyword} />
            <Select
              allowClear
              placeholder="会话状态"
              value={statusFilter}
              onChange={setStatusFilter}
              options={[
                { label: '进行中', value: 'active' },
                { label: '已关闭', value: 'closed' },
              ]}
            />
            {conversationsQuery.isLoading ? (
              <div className="block-loading">
                <Spin />
              </div>
            ) : conversationsQuery.data?.items.length ? (
              <div className="customer-service-conversation-list">
                {conversationsQuery.data.items.map((conversation) => (
                  <button
                    key={conversation.id}
                    type="button"
                    className={selectedConversationId === conversation.id ? 'conversation-item conversation-item-active' : 'conversation-item'}
                    onClick={() => setSelectedConversationId(conversation.id)}
                  >
                    <div className="conversation-item-header">
                      <Space size={12}>
                        <Avatar src={conversation.customer_avatar_url || undefined}>{getAvatarFallback(conversation.customer_name)}</Avatar>
                        <div>
                          <div className="content-strong">{conversation.customer_name}</div>
                          <div className="content-muted">会话 #{conversation.id}</div>
                        </div>
                      </Space>
                      <Space size={8}>
                        <Tag color={conversation.status === 'active' ? 'green' : 'default'}>
                          {conversation.status === 'active' ? '进行中' : '已关闭'}
                        </Tag>
                        <Badge count={conversation.unread_count} size="small" />
                      </Space>
                    </div>
                    <p className="conversation-preview">
                      {conversation.last_message_preview || conversation.visitor_identifier}
                    </p>
                    <div className="content-muted">
                      {conversation.assigned_to_name ? `已指派：${conversation.assigned_to_name}` : '未指派'}
                    </div>
                  </button>
                ))}
              </div>
            ) : (
              <Empty description="暂无会话" image={Empty.PRESENTED_IMAGE_SIMPLE} />
            )}
          </Space>
        </Card>

        <Card
          title={selectedConversation ? `会话 #${selectedConversation.id}` : '聊天窗口'}
          className="customer-service-chat"
          extra={
            selectedConversation ? (
              <Space>
                <Tag color={socketStatus === 'connected' ? 'green' : socketStatus === 'connecting' ? 'gold' : 'default'}>{socketStatus}</Tag>
                <Tag color={availability?.online ? 'green' : 'default'}>{availability?.online ? `在线客服 ${availability.active_staff_count}` : '客服离线'}</Tag>
                <Button size="small" onClick={() => assignSelfMutation.mutate()} loading={assignSelfMutation.isPending}>
                  指派给我
                </Button>
                <Button size="small" onClick={() => unassignMutation.mutate()} loading={unassignMutation.isPending}>
                  取消指派
                </Button>
                <Button size="small" danger onClick={() => closeMutation.mutate()} loading={closeMutation.isPending}>
                  关闭会话
                </Button>
              </Space>
            ) : null
          }
        >
          {availability ? <Alert type={availability.online ? 'success' : 'info'} showIcon message={availability.message} /> : null}
          {socketError ? <Alert type="warning" showIcon message={socketError} /> : null}
          {selectedConversation ? (
            <Space direction="vertical" style={{ width: '100%' }} size="middle">
              <div className="customer-service-meta">
                <Space size={10}>
                  <Avatar src={selectedConversation.customer_avatar_url || undefined}>{getAvatarFallback(selectedConversation.customer_name)}</Avatar>
                  <Tag>{selectedConversation.customer_name}</Tag>
                </Space>
                <Tag>访客标识：{selectedConversation.visitor_identifier}</Tag>
                <Tag color="blue">
                  最近消息：{selectedConversation.last_message_at ? dayjs(selectedConversation.last_message_at).format('YYYY-MM-DD HH:mm:ss') : '暂无'}
                </Tag>
              </div>
              <div ref={messagesContainerRef} className="customer-service-messages admin-messages">
                {messagesQuery.isLoading ? (
                  <div className="block-loading">
                    <Spin />
                  </div>
                ) : liveMessages.length ? (
                  liveMessages.map((message) => (
                    <div
                      key={message.id}
                      className={message.sender_type === 'staff' ? 'customer-service-bubble customer-service-bubble-self' : 'customer-service-bubble'}
                    >
                      <Space size={10} align="start">
                        <Avatar src={message.sender_avatar_url || undefined}>{getAvatarFallback(message.sender_name)}</Avatar>
                        <div style={{ flex: 1 }}>
                          <div className="content-strong">{message.sender_name}</div>
                          <div className="content-muted">{dayjs(message.created_at).format('HH:mm:ss')}</div>
                        </div>
                      </Space>
                      <div>{message.content}</div>
                    </div>
                  ))
                ) : (
                  <Empty description="暂无消息" image={Empty.PRESENTED_IMAGE_SIMPLE} />
                )}
                <div ref={messagesBottomRef} />
              </div>
              <Space.Compact style={{ width: '100%' }}>
                <Input
                  value={draft}
                  placeholder="输入回复内容"
                  onChange={(event) => setDraft(event.target.value)}
                  onPressEnter={(event) => {
                    event.preventDefault();
                    void sendMessage();
                  }}
                />
                <Button type="primary" onClick={() => void sendMessage()} loading={sendMutation.isPending}>
                  发送
                </Button>
              </Space.Compact>
            </Space>
          ) : (
            <Empty description="请选择左侧会话" />
          )}
        </Card>
      </div>

      <Drawer
        title="客服设置"
        open={settingsOpen}
        forceRender
        onClose={() => setSettingsOpen(false)}
      >
        <Form<CustomerServiceSettingsPayload>
          layout="vertical"
          form={settingsForm}
          onFinish={(values) => updateSettingsMutation.mutate(values)}
        >
          <Typography.Title level={5}>客服资料</Typography.Title>
          <Space direction="vertical" style={{ width: '100%', marginBottom: 24 }}>
            <Space size={16}>
              <Avatar size={64} src={staffProfileQuery.data?.avatar_url || currentUser?.avatar_url || undefined}>
                {getAvatarFallback(staffProfileQuery.data?.username || currentUser?.username)}
              </Avatar>
              <Upload
                accept="image/png,image/jpeg"
                showUploadList={false}
                beforeUpload={(file) => {
                  uploadStaffAvatarMutation.mutate(file);
                  return false;
                }}
              >
                <Button loading={uploadStaffAvatarMutation.isPending}>上传头像</Button>
              </Upload>
            </Space>
            <div>
              <Typography.Text>客服昵称</Typography.Text>
              <Input
                style={{ marginTop: 8 }}
                value={staffNicknameDraft}
                placeholder="请输入客服昵称"
                onChange={(event) => setStaffNicknameDraft(event.target.value)}
              />
              <Button
                style={{ marginTop: 12 }}
                type="primary"
                loading={updateStaffProfileMutation.isPending}
                onClick={() => updateStaffProfileMutation.mutate({ username: staffNicknameDraft.trim() })}
              >
                保存资料
              </Button>
            </div>
          </Space>
          <Typography.Title level={5}>会话配置</Typography.Title>
          <Form.Item label="工作时间" name="working_hours" rules={[{ required: true, message: '请输入工作时间' }]}>
            <Input placeholder="09:00-18:00" />
          </Form.Item>
          <Form.Item label="欢迎语" name="welcome_message" rules={[{ required: true, message: '请输入欢迎语' }]}>
            <Input.TextArea rows={4} />
          </Form.Item>
          <Form.Item label="离线提示" name="offline_message">
            <Input.TextArea rows={4} />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={updateSettingsMutation.isPending}>
            保存设置
          </Button>
        </Form>
      </Drawer>
    </div>
  );
}

export default CustomerServicePage;
