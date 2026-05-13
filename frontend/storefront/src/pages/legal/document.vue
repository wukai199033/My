<template>
  <view class="legal-document-page">
    <view class="legal-content">
      <rich-text v-if="content" :nodes="content" class="rich-content" />
      <view v-else class="empty-state">
        <text class="empty-text">暂无内容</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import { useSiteStore } from '../../stores/site';

const siteStore = useSiteStore();
const docKey = ref<string>('userAgreement');

const TITLE_MAP: Record<string, string> = {
  userAgreement: '用户协议',
  privacyPolicy: '隐私政策',
  platformServiceTerms: '平台服务条款',
};

onLoad((options: Record<string, string> | undefined) => {
  if (options?.key) {
    docKey.value = options.key;
    uni.setNavigationBarTitle({ title: TITLE_MAP[options.key] || '法律文档' });
  }
});

const content = computed(() => {
  const documents = siteStore.settings.legal_documents;
  const doc = documents[docKey.value as keyof typeof documents];
  return doc?.content || '';
});

onMounted(async () => {
  await siteStore.ensureLoaded();
  if (docKey.value) {
    uni.setNavigationBarTitle({ title: TITLE_MAP[docKey.value] || '法律文档' });
  }
});
</script>

<style scoped>
.legal-document-page {
  min-height: 100vh;
  background-color: #fff;
  padding: 32rpx;
}

.legal-content {
  line-height: 1.8;
  font-size: 28rpx;
  color: #333;
}

.rich-content {
  width: 100%;
}

.empty-state {
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 120rpx 0;
}

.empty-text {
  color: #999;
  font-size: 28rpx;
}
</style>