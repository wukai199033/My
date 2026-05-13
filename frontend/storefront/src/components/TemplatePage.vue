<template>
  <SchemaPage :slug="pageDefinition.slug" :fallback-schema="pageDefinition.fallbackSchema" :page-title="pageDefinition.title" />
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import SchemaPage from './SchemaPage.vue';
import { resolveTemplatePage } from '../template/preset';

const props = defineProps<{ pageKey: string }>();

const slugOverride = ref('');
const variantOverride = ref('');
type PageQuery = Record<string, string | string[] | undefined>;

const pageDefinition = computed(() => {
  const definition = resolveTemplatePage(props.pageKey, variantOverride.value || undefined);
  if (!definition.allowSlugOverride || !slugOverride.value) {
    return definition;
  }
  return {
    ...definition,
    slug: slugOverride.value,
  };
});

onLoad((query) => {
  const pageQuery = (query || {}) as PageQuery;
  if (typeof pageQuery.slug === 'string' && pageQuery.slug) {
    slugOverride.value = pageQuery.slug;
  }
  if (typeof pageQuery.variant === 'string' && pageQuery.variant) {
    variantOverride.value = pageQuery.variant;
  }
});
</script>
