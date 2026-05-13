<!--
美化点：
1) 草稿预览页统一使用 SchemaPage 渲染，继承全局主题、卡片规范与页面过渡。
2) 预览态提示与骨架屏在 SchemaPage 内统一美化。
-->
<template>
  <SchemaPage :preview-token="previewToken" :override-payload="overridePayload" :fallback-schema="emptySchema" page-title="草稿预览" />
</template>

<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import SchemaPage from '../../components/SchemaPage.vue';
import type { BackendPageNode, PageSchemaPayload } from '../../types';

const previewToken = ref('');
const overridePayload = ref<PageSchemaPayload | null>(null);
const isAdminPreview = ref(false);
const selectedNodeId = ref<string | null>(null);
const activeStructuredItem = ref<{ nodeId: string; key: string; index: number } | null>(null);
let flashNodeTimer: ReturnType<typeof setTimeout> | null = null;
let messageHandler: ((event: MessageEvent) => void) | null = null;
let clickHandler: ((event: MouseEvent) => void) | null = null;
let dragStartHandler: ((event: DragEvent) => void) | null = null;
let dragOverHandler: ((event: DragEvent) => void) | null = null;
let dropHandler: ((event: DragEvent) => void) | null = null;
let dragEndHandler: (() => void) | null = null;
const emptySchema: BackendPageNode = {
  id: 'page_preview_fallback',
  type: 'Page',
  props: {},
  style: {},
  layout: { x: 0, y: 0, w: 24, h: 2 },
  children: [],
};

onLoad((query) => {
  if (typeof query?.previewToken === 'string') {
    previewToken.value = query.previewToken;
  }
  if (query?.adminPreview === '1') {
    isAdminPreview.value = true;
  }
});

function isRuntimePayload(payload: unknown): payload is PageSchemaPayload {
  if (!payload || typeof payload !== 'object') {
    return false;
  }
  const candidate = payload as Partial<PageSchemaPayload>;
  return typeof candidate.slug === 'string'
    && typeof candidate.source === 'string'
    && typeof candidate.version === 'number'
    && !!candidate.schema
    && typeof candidate.schema === 'object';
}

function syncSelectedNodeHighlight() {
  if (typeof document === 'undefined') {
    return;
  }
  document.querySelectorAll('.admin-selected-node').forEach((element) => {
    element.classList.remove('admin-selected-node');
  });
  if (!selectedNodeId.value) {
    return;
  }
  const target = document.querySelector(`[data-node-id="${selectedNodeId.value}"]`);
  target?.classList.add('admin-selected-node');
}

function syncStructuredItemHighlight() {
  if (typeof document === 'undefined') {
    return;
  }
  document.querySelectorAll('.admin-active-structured-item').forEach((element) => {
    element.classList.remove('admin-active-structured-item');
  });
  if (!activeStructuredItem.value) {
    return;
  }
  const target = document.querySelector(
    `[data-structured-parent-id="${activeStructuredItem.value.nodeId}"][data-structured-key="${activeStructuredItem.value.key}"][data-structured-index="${String(activeStructuredItem.value.index)}"]`,
  );
  target?.classList.add('admin-active-structured-item');
}

function flashNodeHighlight(nodeId?: string | null) {
  if (typeof document === 'undefined' || !nodeId) {
    return;
  }
  const target = document.querySelector(`[data-node-id="${nodeId}"]`);
  if (!(target instanceof HTMLElement)) {
    return;
  }
  target.classList.remove('admin-flash-node');
  // Force reflow so repeated flashes also restart the animation.
  void target.offsetWidth;
  target.classList.add('admin-flash-node');
  if (flashNodeTimer) {
    clearTimeout(flashNodeTimer);
  }
  flashNodeTimer = setTimeout(() => {
    target.classList.remove('admin-flash-node');
  }, 1200);
}

function focusStructuredItem(options: { scroll?: boolean; flash?: boolean } = {}) {
  if (typeof document === 'undefined' || !activeStructuredItem.value) {
    return;
  }
  const target = document.querySelector(
    `[data-structured-parent-id="${activeStructuredItem.value.nodeId}"][data-structured-key="${activeStructuredItem.value.key}"][data-structured-index="${String(activeStructuredItem.value.index)}"]`,
  );
  if (!(target instanceof HTMLElement)) {
    return;
  }
  if (options.scroll !== false) {
    target.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
  if (options.flash !== false) {
    target.classList.remove('admin-flash-node');
    void target.offsetWidth;
    target.classList.add('admin-flash-node');
    if (flashNodeTimer) {
      clearTimeout(flashNodeTimer);
    }
    flashNodeTimer = setTimeout(() => {
      target.classList.remove('admin-flash-node');
    }, 1200);
  }
}

function notifyParent(type: string, payload?: Record<string, unknown>) {
  if (window.parent && window.parent !== window) {
    window.parent.postMessage({ type, ...(payload || {}) }, '*');
  }
}

function clearDropIndicators() {
  if (typeof document === 'undefined') {
    return;
  }
  document.querySelectorAll('.admin-drop-target, .admin-drop-before, .admin-drop-after, .admin-drop-inside').forEach((element) => {
    element.classList.remove('admin-drop-target', 'admin-drop-before', 'admin-drop-after', 'admin-drop-inside');
    if (element instanceof HTMLElement) {
      element.removeAttribute('data-drop-hint');
    }
  });
}

function resolveDropPosition(event: DragEvent, target: Element) {
  const dropContainer = target.getAttribute('data-drop-container') === 'true';
  const rect = target.getBoundingClientRect();
  const offsetY = event.clientY - rect.top;
  if (dropContainer) {
    if (offsetY < rect.height * 0.25) {
      return 'before';
    }
    if (offsetY > rect.height * 0.75) {
      return 'after';
    }
    return 'inside';
  }
  return offsetY > rect.height / 2 ? 'after' : 'before';
}

onMounted(() => {
  messageHandler = (event: MessageEvent) => {
    if (event.data?.type === 'admin-runtime-preview' && isRuntimePayload(event.data?.payload)) {
      const incomingPayload = event.data.payload;
      const payloadChanged = overridePayload.value?.id !== incomingPayload.id
        || overridePayload.value?.slug !== incomingPayload.slug
        || overridePayload.value?.version !== incomingPayload.version;
      overridePayload.value = event.data.payload;
      if (payloadChanged) {
        selectedNodeId.value = null;
      }
      void nextTick(() => {
        syncSelectedNodeHighlight();
        notifyParent('storefront-preview-applied', {
          pageId: incomingPayload.id,
          slug: incomingPayload.slug,
          version: incomingPayload.version,
        });
      });
      return;
    }
    if (event.data?.type === 'admin-selected-node') {
      selectedNodeId.value = typeof event.data?.nodeId === 'string' ? event.data.nodeId : null;
      void nextTick(() => syncSelectedNodeHighlight());
      return;
    }
    if (event.data?.type === 'admin-focus-node') {
      const nodeId = typeof event.data?.nodeId === 'string' ? event.data.nodeId : null;
      if (nodeId) {
        selectedNodeId.value = nodeId;
      }
      void nextTick(() => {
        syncSelectedNodeHighlight();
        const target = nodeId ? document.querySelector(`[data-node-id="${nodeId}"]`) : null;
        if (target instanceof HTMLElement && event.data?.scroll !== false) {
          target.scrollIntoView({ block: 'center', behavior: 'smooth' });
        }
        if (nodeId && event.data?.flash !== false) {
          flashNodeHighlight(nodeId);
        }
      });
      return;
    }
    if (event.data?.type === 'admin-structured-item') {
      const nodeId = typeof event.data?.nodeId === 'string' ? event.data.nodeId : null;
      const key = typeof event.data?.key === 'string' ? event.data.key : null;
      const index = typeof event.data?.index === 'number' ? event.data.index : null;
      activeStructuredItem.value = nodeId && key && index !== null ? { nodeId, key, index } : null;
      void nextTick(() => {
        syncStructuredItemHighlight();
        focusStructuredItem({ scroll: true, flash: true });
      });
      return;
    }
    if (event.data?.type === 'admin-flash-node') {
      const targetNodeId = typeof event.data?.nodeId === 'string' ? event.data.nodeId : null;
      void nextTick(() => flashNodeHighlight(targetNodeId));
    }
  };
  window.addEventListener('message', messageHandler);
  clickHandler = (event: MouseEvent) => {
    if (!isAdminPreview.value) {
      return;
    }
    const target = event.target instanceof Element ? event.target.closest('[data-node-id]') : null;
    if (!target) {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    selectedNodeId.value = target.getAttribute('data-node-id');
    void nextTick(() => syncSelectedNodeHighlight());
    notifyParent('storefront-node-selected', { nodeId: selectedNodeId.value });
  };
  window.addEventListener('click', clickHandler, true);
  dragStartHandler = (event: DragEvent) => {
    if (!isAdminPreview.value) {
      return;
    }
    const target = event.target instanceof Element ? event.target.closest('[data-node-id]') : null;
    const nodeId = target?.getAttribute('data-node-id');
    if (!target || !nodeId || !event.dataTransfer) {
      return;
    }
    event.dataTransfer.setData('application/x-storefront-node-id', nodeId);
    event.dataTransfer.effectAllowed = 'move';
    target.classList.add('admin-dragging-node');
  };
  dragOverHandler = (event: DragEvent) => {
    if (!isAdminPreview.value) {
      return;
    }
    const target = event.target instanceof Element ? event.target.closest('[data-node-id]') : null;
    if (!target) {
      clearDropIndicators();
      return;
    }
    event.preventDefault();
    clearDropIndicators();
    const position = resolveDropPosition(event, target);
    target.classList.add('admin-drop-target');
    target.classList.add(position === 'inside' ? 'admin-drop-inside' : position === 'before' ? 'admin-drop-before' : 'admin-drop-after');
    if (target instanceof HTMLElement) {
      target.dataset.dropHint = position === 'inside' ? '放入容器内部' : position === 'before' ? '插入到该模块前' : '插入到该模块后';
    }
  };
  dropHandler = (event: DragEvent) => {
    if (!isAdminPreview.value) {
      return;
    }
    const target = event.target instanceof Element ? event.target.closest('[data-node-id]') : null;
    if (!target || !event.dataTransfer) {
      clearDropIndicators();
      return;
    }
    event.preventDefault();
    const targetNodeId = target.getAttribute('data-node-id');
    const position = resolveDropPosition(event, target);
    const componentType = event.dataTransfer.getData('application/x-admin-component-type');
    const sourceNodeId = event.dataTransfer.getData('application/x-storefront-node-id');
    if (componentType && targetNodeId) {
      notifyParent('storefront-insert-component', { componentType, targetNodeId, position });
    } else if (sourceNodeId && targetNodeId) {
      notifyParent('storefront-reorder-node', { sourceNodeId, targetNodeId, position });
    }
    clearDropIndicators();
  };
  dragEndHandler = () => {
    clearDropIndicators();
    document.querySelectorAll('.admin-dragging-node').forEach((element) => {
      element.classList.remove('admin-dragging-node');
    });
  };
  window.addEventListener('dragstart', dragStartHandler, true);
  window.addEventListener('dragover', dragOverHandler, true);
  window.addEventListener('drop', dropHandler, true);
  window.addEventListener('dragend', dragEndHandler, true);
  if (isAdminPreview.value) {
    notifyParent('storefront-preview-ready');
  }
});

onUnmounted(() => {
  if (messageHandler) {
    window.removeEventListener('message', messageHandler);
  }
  if (clickHandler) {
    window.removeEventListener('click', clickHandler, true);
  }
  if (dragStartHandler) {
    window.removeEventListener('dragstart', dragStartHandler, true);
  }
  if (dragOverHandler) {
    window.removeEventListener('dragover', dragOverHandler, true);
  }
  if (dropHandler) {
    window.removeEventListener('drop', dropHandler, true);
  }
  if (dragEndHandler) {
    window.removeEventListener('dragend', dragEndHandler, true);
  }
  if (flashNodeTimer) {
    clearTimeout(flashNodeTimer);
  }
});
</script>

<style>
.admin-selected-node {
  outline: 2px solid #1677ff !important;
  outline-offset: 3px;
  box-shadow: 0 0 0 4px rgba(22, 119, 255, 0.16);
}

.admin-flash-node {
  animation: admin-node-flash 1.1s ease;
}

[data-structured-number] {
  position: relative;
}

[data-structured-number]::after {
  content: attr(data-structured-number);
  position: absolute;
  top: 8px;
  left: 8px;
  z-index: 25;
  min-width: 22px;
  height: 22px;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(22, 119, 255, 0.92);
  color: #ffffff;
  font-size: 12px;
  font-weight: 700;
  line-height: 22px;
  text-align: center;
  box-shadow: 0 6px 14px rgba(22, 119, 255, 0.22);
  pointer-events: none;
}

.admin-active-structured-item {
  outline: 2px solid #faad14 !important;
  outline-offset: 3px;
  box-shadow: 0 0 0 4px rgba(250, 173, 20, 0.18);
}

@keyframes admin-node-flash {
  0% {
    transform: scale(1);
    box-shadow: 0 0 0 0 rgba(250, 173, 20, 0.36);
  }
  30% {
    transform: scale(1.015);
    box-shadow: 0 0 0 6px rgba(250, 173, 20, 0.22);
  }
  100% {
    transform: scale(1);
    box-shadow: 0 0 0 0 rgba(250, 173, 20, 0);
  }
}

[data-drop-container='true'] {
  position: relative;
}

[data-drop-container='true']::before {
  content: attr(data-slot-label);
  position: absolute;
  top: -10px;
  left: 12px;
  z-index: 20;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(22, 119, 255, 0.12);
  color: #1677ff;
  font-size: 12px;
  line-height: 20px;
  pointer-events: none;
}

.admin-drop-target {
  box-shadow: 0 0 0 4px rgba(82, 196, 26, 0.16);
}

.admin-drop-target::before {
  background: rgba(82, 196, 26, 0.16);
  color: #389e0d;
  content: attr(data-drop-hint);
}

.admin-drop-before,
.admin-drop-after,
.admin-drop-inside {
  position: relative;
}

.admin-drop-before::after,
.admin-drop-after::after {
  content: '';
  position: absolute;
  left: 8px;
  right: 8px;
  height: 3px;
  border-radius: 999px;
  background: #52c41a;
  pointer-events: none;
  z-index: 21;
}

.admin-drop-before::after {
  top: -6px;
}

.admin-drop-after::after {
  bottom: -6px;
}

.admin-drop-inside {
  outline: 2px dashed #52c41a !important;
  outline-offset: 4px;
}

.admin-dragging-node {
  opacity: 0.72;
}
</style>
