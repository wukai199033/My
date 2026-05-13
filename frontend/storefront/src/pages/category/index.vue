<!--
美化点：
1) 分类页采用动态装修渲染（TemplatePage），统一复用全局主题与卡片规范。
2) 分类运行时组件（侧栏/商品卡片）在动态组件中统一美化。
-->
<template>
  <GenericPage slug="category" title="分类" />
</template>

<script setup lang="ts">
import GenericPage from '../../components/GenericPage.vue';
</script>
