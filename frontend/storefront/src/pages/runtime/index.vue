<!--
美化点：
1) 动态页面统一使用 SchemaPage + DynamicPage 渲染，继承全局主题色/圆角/阴影与页面过渡。
2) 具体区块视觉（搜索栏/Banner/商品卡片/表单等）由动态运行时组件统一美化。
-->
<template>
  <GenericPage :slug="resolvedSlug" :title="resolvedTitle" />
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import GenericPage from '../../components/GenericPage.vue';

const slug = ref('home');
const title = ref('动态页面');

type PageQuery = Record<string, string | string[] | undefined>;

const resolvedSlug = computed(() => slug.value || 'home');
const resolvedTitle = computed(() => title.value || '动态页面');

onLoad((query) => {
  const pageQuery = (query || {}) as PageQuery;
  if (typeof pageQuery.slug === 'string' && pageQuery.slug) {
    slug.value = pageQuery.slug;
  }
  if (typeof pageQuery.title === 'string' && pageQuery.title) {
    title.value = pageQuery.title;
  }
});
</script>
