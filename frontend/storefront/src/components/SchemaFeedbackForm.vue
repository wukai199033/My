<template>
  <view class="feedback-form yz-card" :style="node.style" data-testid="feedback-form-widget" :data-node-id="node.id">
    <view class="section-title">{{ formTitle }}</view>
    <view class="type-row" data-testid="feedback-type-row">
      <view
        v-for="item in normalizedTypes"
        :key="item.value"
        :class="['type-chip', form.type === item.value ? 'is-active' : '']"
        data-testid="feedback-type-chip"
        :data-type-value="item.value"
        @tap="form.type = item.value"
      >
        {{ item.label }}
      </view>
    </view>
    <textarea
      v-model="form.content"
      class="field-textarea"
      maxlength="1000"
      placeholder="请输入反馈内容"
      data-testid="feedback-content-input"
    ></textarea>
    <ImageUploadGrid
      v-if="showImageUpload"
      data-testid="feedback-upload-grid"
      :images="form.images"
      :max="maxImages"
      :loading="uploadingImages"
      @choose="chooseImages"
      @remove="removeImage"
      @preview="previewImage"
    />
    <input
      v-if="showContactField"
      v-model="form.contact"
      class="field-input"
      maxlength="255"
      placeholder="选填，手机号或邮箱"
      data-testid="feedback-contact-input"
    />
    <view class="yz-button-primary" :class="{ 'is-disabled': submitting }" data-testid="feedback-submit-button" @tap="submit">
      {{ submitting ? '提交中...' : submitText }}
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue';
import ImageUploadGrid from './ImageUploadGrid.vue';
import { storefrontApi } from '../api';
import { useImageUpload } from '../composables/useImageUpload';
import type { BackendPageNode } from '../types';

const props = defineProps<{ node: BackendPageNode }>();
type FeedbackTypeOption = { label?: string; value?: string };

const normalizedTypes = computed(() => {
  const configured = Array.isArray(props.node.props.feedbackTypes) ? props.node.props.feedbackTypes : [];
  if (configured.length) {
    return configured.map((item) => {
      const option = item as FeedbackTypeOption;
      return { label: String(option.label || option.value || '未命名'), value: String(option.value || 'other') };
    });
  }
  return [
    { label: '建议', value: 'suggestion' },
    { label: '问题反馈', value: 'bug' },
    { label: '其他', value: 'other' },
  ];
});
const formTitle = computed(() => String(props.node.props.title || '意见反馈'));
const showContactField = computed(() => props.node.props.showContactField !== false);
const showImageUpload = computed(() => props.node.props.showImageUpload !== false);
const maxImages = computed(() => Math.max(1, Number(props.node.props.maxImages || 6)));
const submitText = computed(() => String(props.node.props.submitText || '提交反馈'));
const submitting = ref(false);

const form = reactive({
  type: normalizedTypes.value[0]?.value || 'suggestion',
  content: '',
  images: [] as string[],
  contact: '',
});
const {
  loading: uploadingImages,
  choose: chooseImages,
  remove: removeImage,
  preview: previewImage,
} = useImageUpload({
  max: maxImages,
  upload: storefrontApi.uploadFeedbackImage,
  store: {
    getImages: () => form.images,
    setImages: (images) => {
      form.images = images;
    },
  },
});

async function submit() {
  if (!form.content.trim()) {
    uni.showToast({ title: '请填写反馈内容', icon: 'none' });
    return;
  }
  if (submitting.value) {
    return;
  }
  submitting.value = true;
  try {
    await storefrontApi.submitFeedback({
      type: form.type as 'suggestion' | 'bug' | 'other',
      content: form.content,
      images: form.images,
      contact: showContactField.value ? form.contact || undefined : undefined,
    });
    uni.showToast({ title: '反馈已提交', icon: 'none' });
    form.content = '';
    form.images = [];
    form.contact = '';
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped lang="scss">
.feedback-form {
  padding: 24rpx;
}
.section-title {
  font-size: 30rpx;
  font-weight: 700;
  color: #111827;
}
.type-row {
  margin-top: 16rpx;
  display: flex;
  flex-wrap: wrap;
  gap: 12rpx;
}
.type-chip {
  padding: 12rpx 24rpx;
  border-radius: 999rpx;
  background: #f7f8fa;
  color: #6b7280;
  font-size: 24rpx;
}
.type-chip.is-active {
  background: #fff1f0;
  color: #ee0a24;
  font-weight: 700;
}
.field-textarea,
.field-input {
  width: 100%;
  box-sizing: border-box;
  margin-top: 16rpx;
  padding: 20rpx 24rpx;
  border-radius: 20rpx;
  background: #f7f8fa;
}
.field-textarea {
  min-height: 240rpx;
}
.upload-grid {
  margin-top: 16rpx;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12rpx;
}
.upload-item {
  position: relative;
  height: 200rpx;
  border-radius: 20rpx;
  overflow: hidden;
  background: #f7f8fa;
}
.upload-image {
  width: 100%;
  height: 100%;
}
.upload-trigger {
  display: flex;
  align-items: center;
  justify-content: center;
  border: 2rpx dashed rgba(238, 10, 36, 0.2);
  color: #ee0a24;
}
.upload-remove {
  position: absolute;
  top: 8rpx;
  right: 8rpx;
  width: 40rpx;
  height: 40rpx;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.45);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
}
.yz-button-primary {
  margin-top: 20rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 72rpx;
  border-radius: 999rpx;
  background: #ee0a24;
  color: #fff;
}
.yz-button-primary.is-disabled {
  opacity: 0.65;
}
</style>
