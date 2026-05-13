<!--
美化点：
1) 首页采用动态装修渲染（TemplatePage + SchemaPage），视觉规范由全局 theme.scss 统一输出。
2) 首页区块（搜索栏/Banner/商品卡片/倒计时等）在动态运行时组件中统一美化。
-->
<template>
  <GenericPage slug="home" title="首页" />
</template>

<script setup lang="ts">
import GenericPage from '../../components/GenericPage.vue';
</script>
