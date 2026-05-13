import { useEffect } from 'react';
import { App as AntdApp } from 'antd';
import type { MessageInstance } from 'antd/es/message/interface';

let messageApi: MessageInstance | null = null;
const pendingMessages: MessageArgs[] = [];

type MessageArgs = Parameters<MessageInstance['open']>[0];

function openMessage(config: MessageArgs) {
  if (messageApi) {
    return messageApi.open(config);
  }
  pendingMessages.push(config);
}

function flushPendingMessages() {
  if (!messageApi || !pendingMessages.length) {
    return;
  }
  pendingMessages.splice(0).forEach((config) => {
    messageApi?.open(config);
  });
}

export function FeedbackRegistrar() {
  const { message } = AntdApp.useApp();

  useEffect(() => {
    messageApi = message;
    flushPendingMessages();
    return () => {
      if (messageApi === message) {
        messageApi = null;
      }
    };
  }, [message]);

  return null;
}

export const appMessage = {
  success(content: string) {
    return openMessage({ type: 'success', content });
  },
  error(content: string) {
    return openMessage({ type: 'error', content });
  },
  warning(content: string) {
    return openMessage({ type: 'warning', content });
  },
};
