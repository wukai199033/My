<template>
  <view>
    <CustomerServiceEntryButton variant="floating" :text="text" :position="position" :unread-count="unreadCount" @click="emit('toggle')" />
    <CustomerServiceChatPanel
      :open="open"
      :error="error"
      :notice="notice"
      :loading="loading"
      :messages="messages"
      :status-text="statusText"
      :input-value="inputValue"
      :last-sent-message-id="lastSentMessageId"
      @toggle="emit('toggle')"
      @send="emit('send')"
      @update:input-value="emit('update:inputValue', $event)"
    />
  </view>
</template>

<script setup lang="ts">
import CustomerServiceEntryButton from './CustomerServiceEntryButton.vue';
import CustomerServiceChatPanel from './CustomerServiceChatPanel.vue';
import type { CustomerServiceMessage } from '../types';

const props = withDefaults(
  defineProps<{
    open?: boolean;
    text?: string;
    position?: string;
    unreadCount?: number;
    error?: string;
    notice?: string;
    loading?: boolean;
    messages: CustomerServiceMessage[];
    statusText?: string;
    inputValue?: string;
    lastSentMessageId?: number | null;
  }>(),
  {
    open: false,
    text: '客服',
    position: 'right-bottom',
    unreadCount: 0,
    error: '',
    notice: '',
    loading: false,
    statusText: '离线',
    inputValue: '',
    lastSentMessageId: null,
  },
);

const emit = defineEmits<{
  toggle: [];
  send: [];
  'update:inputValue': [value: string];
}>();
</script>
