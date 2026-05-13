<!--
美化点：
1) 活动页采用动态装修渲染（TemplatePage），统一复用全局主题/卡片/动效。
2) 秒杀/倒计时等活动区块由动态运行时统一美化（浅红渐变背景+红底白字倒计时块）。
-->
<template>
  <GenericPage slug="activity" title="活动页" />
</template>

<script setup lang="ts">
import GenericPage from '../../components/GenericPage.vue';
</script>
