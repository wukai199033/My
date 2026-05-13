<!--
美化点：
1) 全局背景色与文字色改为主题变量（有赞红体系），保证 H5/小程序一致。
2) 统一页面动画与基础元素 box-sizing 由全局 theme.scss 承接。
-->
<script lang="ts">
export default {};
</script>

<style lang="scss">
page {
  background: var(--yz-bg);
  color: var(--yz-text);
}
</style>
