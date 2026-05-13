<template>
  <StorefrontPageShell :title="pageTitle || slug || '页面预览'">
    <view
      class="yz-page yz-container store-template-page"
      :style="templateStyle"
      data-testid="schema-page"
      :data-page-slug="slug || 'page-preview'"
      :data-runtime-mode="runtimeMode"
      :data-template-key="template.key"
    >
      <view class="store-template-runtime-head">
        <view class="store-template-runtime-badge" data-testid="schema-runtime-badge">{{ runtimeModeLabel }}</view>
      </view>
      <view v-if="isPreviewMode" class="store-template-runtime-tip" data-testid="schema-runtime-tip">
        <text class="store-template-runtime-tip__title">草稿预览仅对持有链接的人可见，不影响线上用户。</text>
        <text class="store-template-runtime-tip__body">已发布预览展示的是当前对外生效版本；如需校验未发布改动，请继续使用当前草稿预览链接。</text>
      </view>
      <view v-if="loading" class="store-template-loading" data-testid="schema-loading">
        <AppSkeleton loading :row="3" />
      </view>
      <AppEmpty
        v-else-if="isPreviewMode && loadError"
        variant="error"
        title="草稿预览加载失败"
        :description="loadError"
        action-text="重新加载"
        @action="reloadSchema"
      />
      <view v-else-if="isPreviewMode" class="store-template-notice">
        当前为草稿预览模式，页面首次打开和切回前台时都会重新拉取后台最新保存结果。
      </view>
      <view v-else-if="usingLocalConfig" class="store-template-notice store-template-notice--local">
        当前显示导出包内置装修配置，客户端可脱离管理端独立构建部署。
      </view>
      <view v-else-if="usingFallback" class="store-template-notice">
        当前显示本地模板兜底内容，发布页面后会自动切换到后端最新装修结果。
      </view>
      <DynamicPage v-if="!loading" :schema="schemaToRender" :page-context="pageContext" />
    </view>
  </StorefrontPageShell>
</template>

<script setup lang="ts">
import { computed, onScopeDispose, ref, watch } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import AppEmpty from './AppEmpty.vue';
import AppSkeleton from './vant/AppSkeleton.vue';
import DynamicPage from './DynamicPage.vue';
import localPagePayloads from '@/config/pagePayloads.js';
import localSchemas from '@/config/schemas.js';
import type { BackendPageNode, NavigationConfig, PageSchemaPayload } from '../types';
import { storefrontApi } from '../api';
import { isAbortError } from '../composables/dynamicData';
import { useStoreTemplate } from '../template/useStoreTemplate';

const props = defineProps<{ slug?: string; previewToken?: string; fallbackSchema: BackendPageNode; pageTitle?: string; overridePayload?: PageSchemaPayload | null }>();
const loading = ref(true);
const loadError = ref('');
const remoteSchema = ref<BackendPageNode | null>(null);
const remoteNavigation = ref<NavigationConfig | null>(null);
const remotePageId = ref<number | null>(null);
const remoteVersion = ref<number | null>(null);
const SCHEMA_TIMEOUT_MS = 4000;
const { template, templateStyle } = useStoreTemplate();
let schemaAbortController: AbortController | null = null;
let activeLoadKey = '';

function isValidSchemaNode(schema: unknown): schema is BackendPageNode {
  if (!schema || typeof schema !== 'object') {
    return false;
  }
  const node = schema as Partial<BackendPageNode>;
  return typeof node.id === 'string'
    && typeof node.type === 'string'
    && !!node.props
    && typeof node.props === 'object'
    && !!node.style
    && typeof node.style === 'object'
    && Array.isArray(node.children);
}

function getLoadKey() {
  if (props.previewToken) {
    return `preview:${props.previewToken}`;
  }
  return `slug:${props.slug || ''}`;
}

const localPagePayload = computed<PageSchemaPayload | null>(() => {
  if (props.previewToken || !props.slug) {
    return null;
  }
  const exportedPayload = localPagePayloads[props.slug];
  if (exportedPayload && isValidSchemaNode(exportedPayload.schema)) {
    return {
      ...exportedPayload,
      source: exportedPayload.source || 'local',
    };
  }
  const localSchema = localSchemas[props.slug];
  if (!isValidSchemaNode(localSchema)) {
    return null;
  }
  return {
    source: 'local',
    id: 0,
    slug: props.slug,
    terminal_type: 'miniapp',
    schema: localSchema,
    navigation: null,
    version: 0,
  };
});

function loadSchemaWithTimeout(signal?: AbortSignal) {
  let timeoutId: ReturnType<typeof setTimeout> | null = null;
  const requestPromise = props.previewToken
    ? storefrontApi.getPreviewPage(props.previewToken, signal)
    : storefrontApi.getPageBySlug(props.slug || '', signal);
  const timeoutPromise = new Promise<never>((_, reject) => {
    timeoutId = setTimeout(() => reject(new Error('页面结构加载超时')), SCHEMA_TIMEOUT_MS);
  });
  return Promise.race([
    requestPromise,
    timeoutPromise,
  ]).finally(() => {
    if (timeoutId) {
      clearTimeout(timeoutId);
    }
  });
}

async function loadSchema() {
  if (props.overridePayload && isValidSchemaNode(props.overridePayload.schema)) {
    loading.value = false;
    loadError.value = '';
    remoteSchema.value = props.overridePayload.schema;
    remoteNavigation.value = props.overridePayload.navigation || null;
    remotePageId.value = props.overridePayload.id || null;
    remoteVersion.value = props.overridePayload.version || null;
    return;
  }
  if (!props.previewToken && !props.slug) {
    loading.value = false;
    remoteSchema.value = null;
    remoteNavigation.value = null;
    remotePageId.value = null;
    remoteVersion.value = null;
    loadError.value = '';
    return;
  }
  if (localPagePayload.value) {
    loading.value = false;
    loadError.value = '';
    remoteSchema.value = localPagePayload.value.schema;
    remoteNavigation.value = localPagePayload.value.navigation || null;
    remotePageId.value = localPagePayload.value.id || null;
    remoteVersion.value = localPagePayload.value.version || null;
    return;
  }
  const loadKey = getLoadKey();
  if (loading.value && activeLoadKey === loadKey) {
    return;
  }
  schemaAbortController?.abort();
  schemaAbortController = new AbortController();
  const signal = schemaAbortController.signal;
  activeLoadKey = loadKey;
  loading.value = true;
  loadError.value = '';
  try {
    const payload = await loadSchemaWithTimeout(signal);
    if (signal.aborted) {
      return;
    }
    if (!isValidSchemaNode(payload?.schema)) {
      remoteSchema.value = null;
      remoteNavigation.value = null;
      remotePageId.value = null;
      remoteVersion.value = null;
      return;
    }
    remoteSchema.value = payload.schema;
    remoteNavigation.value = payload.navigation || null;
    remotePageId.value = payload.id || null;
    remoteVersion.value = (payload as { version?: number }).version || null;
  } catch (error) {
    if (!isAbortError(error)) {
      loadError.value = error instanceof Error ? error.message : '页面结构加载失败';
      remoteSchema.value = null;
      remoteNavigation.value = null;
      remotePageId.value = null;
      remoteVersion.value = null;
    }
  } finally {
    if (!signal.aborted) {
      loading.value = false;
      activeLoadKey = '';
    }
  }
}

function reloadSchema() {
  void loadSchema();
}

watch(() => [props.slug, props.previewToken, props.overridePayload], () => {
  void loadSchema();
}, { immediate: true });

onShow(() => {
  if (props.previewToken && !loading.value) {
    void loadSchema();
  }
});

onScopeDispose(() => {
  schemaAbortController?.abort();
});

const schemaToRender = computed(() => remoteSchema.value || props.fallbackSchema);
const usingLocalConfig = computed(() => !props.previewToken && Boolean(localPagePayload.value));
const usingFallback = computed(() => !remoteSchema.value && !props.previewToken && !usingLocalConfig.value);
const isPreviewMode = computed(() => Boolean(props.previewToken));
const runtimeMode = computed(() => {
  if (props.overridePayload?.source === 'editor') {
    return 'editor';
  }
  if (isPreviewMode.value) {
    return 'preview';
  }
  if (usingLocalConfig.value) {
    return 'local';
  }
  if (usingFallback.value) {
    return 'fallback';
  }
  return 'published';
});
const runtimeModeLabel = computed(() => {
  if (runtimeMode.value === 'preview') {
    return '草稿预览';
  }
  if (runtimeMode.value === 'editor') {
    return '编辑器实时预览';
  }
  if (runtimeMode.value === 'local') {
    return '本地导出';
  }
  if (runtimeMode.value === 'fallback') {
    return '本地兜底';
  }
  return '已发布';
});
const pageContext = computed(() => ({
  slug: props.overridePayload?.slug || props.slug || 'page-preview',
  pageId: remotePageId.value || undefined,
  navigation: remoteNavigation.value,
  version: remoteVersion.value || undefined,
}));
</script>

<style scoped lang="scss">
.store-template-page {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}

.store-template-loading {
  padding: 12rpx 0;
}

.store-template-runtime-head {
  display: flex;
  justify-content: flex-start;
}

.store-template-runtime-badge {
  padding: 10rpx 18rpx;
  border-radius: 999rpx;
  background: rgba(238, 10, 36, 0.1);
  color: #ee0a24;
  font-size: 22rpx;
  font-weight: 700;
  line-height: 1;
}

.store-template-runtime-tip {
  display: flex;
  flex-direction: column;
  gap: 8rpx;
  padding: 20rpx;
  border-radius: 18rpx;
  background: #fff7e6;
  color: #ad6800;
}

.store-template-runtime-tip__title {
  font-size: 26rpx;
  font-weight: 600;
  line-height: 1.6;
}

.store-template-runtime-tip__body {
  font-size: 23rpx;
  line-height: 1.6;
}

.store-template-notice {
  padding: 18rpx 20rpx;
  border-radius: 18rpx;
  background: var(--yz-primary-soft);
  color: var(--yz-primary);
  font-size: 24rpx;
  line-height: 1.6;
}

.store-template-notice--local {
  background: #f0f5ff;
  color: #1d39c4;
}
</style>
