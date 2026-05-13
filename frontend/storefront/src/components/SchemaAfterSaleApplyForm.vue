<template>
  <view class="schema-after-sale-apply" :style="nodeStyle" data-testid="schema-after-sale-apply">
    <view class="yz-card page-card">
      <view class="section-title">售后类型</view>
      <view v-if="eligibility && !eligibility.can_apply" class="disabled-tip">当前商品已超过售后时效，入口已自动关闭。</view>
      <view class="type-grid">
        <view
          v-for="item in typeOptions"
          :key="item.value"
          :class="['type-chip', form.type === item.value ? 'is-active' : '']"
          :data-testid="`after-sale-apply-type-${item.value}`"
          @tap="form.type = item.value"
        >
          {{ item.label }}
        </view>
      </view>
    </view>

    <view class="yz-card page-card">
      <view class="section-title">售后原因</view>
      <picker :range="reasonOptions" @change="onReasonChange">
        <view class="picker-value" data-testid="after-sale-apply-reason-picker">{{ form.reason || '请选择申请原因' }}</view>
      </picker>
    </view>

    <view class="yz-card page-card">
      <view class="section-title">问题描述</view>
      <textarea
        v-model="form.description"
        class="yz-textarea"
        maxlength="1000"
        placeholder="请补充问题现象、诉求和收货情况"
        data-testid="after-sale-apply-description"
      ></textarea>
      <view class="text-count">{{ form.description.length }}/1000</view>
    </view>

    <view class="yz-card page-card">
      <view class="section-title">上传凭证</view>
      <ImageUploadGrid
        :images="form.images"
        :max="maxImages"
        :loading="uploadingImages"
        data-testid="after-sale-apply-upload-grid"
        @choose="chooseImages"
        @remove="removeImage"
        @preview="previewImage"
      />
    </view>

    <view v-if="showRefundAmount" class="yz-card page-card">
      <view class="section-title">退款金额</view>
      <input
        v-model="form.refund_amount"
        class="yz-input"
        data-testid="after-sale-apply-refund-input"
        type="digit"
        placeholder="可选，默认按商品实付金额"
      />
    </view>

    <view
      class="yz-button-primary submit-button"
      :class="{ 'is-disabled': submitting || (eligibility && !eligibility.can_apply) }"
      data-testid="after-sale-apply-submit"
      @tap="submitForm"
    >
      {{ submitting ? '提交中...' : submitText }}
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import ImageUploadGrid from './ImageUploadGrid.vue';
import { storefrontApi } from '../api';
import { useImageUpload } from '../composables/useImageUpload';
import type { AfterSaleEligibility, AfterSaleType, BackendPageNode } from '../types';
import { ensureAuthenticated } from '../utils/http';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const reasonOptions = ref<string[]>([]);
const submitting = ref(false);
const eligibility = ref<AfterSaleEligibility | null>(null);
const maxImages = computed(() => Math.max(1, Number(props.node.props.maxImages || 6)));
const showRefundAmount = computed(() => props.node.props.showRefundAmount !== false);
const submitText = computed(() => String(props.node.props.submitText || '提交申请'));
const form = reactive({
  order_id: 0,
  order_item_id: 0,
  type: 'refund_only' as AfterSaleType,
  reason: '',
  description: '',
  images: [] as string[],
  refund_amount: '',
});

const { loading: uploadingImages, choose: chooseImages, remove: removeImage, preview: previewImage } = useImageUpload({
  max: maxImages,
  upload: storefrontApi.uploadAfterSaleImage,
  store: {
    getImages: () => form.images,
    setImages: (images) => {
      form.images = images;
    },
  },
});

const typeOptions = computed<Array<{ label: string; value: AfterSaleType }>>(() =>
  (eligibility.value?.available_types || []).map((item) => ({
    label: item.name,
    value: item.code as AfterSaleType,
  })),
);

function currentPageOptions() {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1] as { options?: Record<string, string | undefined> } | undefined;
  return current?.options || {};
}

function hydrateRouteContext() {
  const options = currentPageOptions();
  form.order_id = Number(options.order_id || props.node.props.orderId || 0);
  form.order_item_id = Number(options.order_item_id || props.node.props.orderItemId || 0);
}

function onReasonChange(event: { detail: { value: number } }) {
  form.reason = reasonOptions.value[event.detail.value] || '';
}

async function loadMeta() {
  hydrateRouteContext();
  if (!ensureAuthenticated()) {
    return;
  }
  if (!form.order_id || !form.order_item_id) {
    reasonOptions.value = [];
    eligibility.value = null;
    return;
  }
  const meta = await storefrontApi.getAfterSaleMeta({ order_id: form.order_id, order_item_id: form.order_item_id });
  reasonOptions.value = meta.reason_options || [];
  eligibility.value = meta.eligibility || null;
  if (!form.reason && reasonOptions.value.length) {
    form.reason = reasonOptions.value[0];
  }
  if (typeOptions.value.length) {
    form.type = typeOptions.value[0].value;
  }
}

async function submitForm() {
  if (!ensureAuthenticated()) {
    return;
  }
  if (!form.order_id || !form.order_item_id) {
    uni.showToast({ title: '缺少售后商品信息', icon: 'none' });
    return;
  }
  if (eligibility.value && !eligibility.value.can_apply) {
    uni.showToast({ title: '已超过售后时效', icon: 'none' });
    return;
  }
  if (!form.reason) {
    uni.showToast({ title: '请选择售后原因', icon: 'none' });
    return;
  }
  if (!form.type) {
    uni.showToast({ title: '请选择售后类型', icon: 'none' });
    return;
  }
  if (submitting.value) {
    return;
  }
  submitting.value = true;
  try {
    const result = await storefrontApi.createAfterSale({
      order_id: form.order_id,
      order_item_id: form.order_item_id,
      type: form.type,
      reason: form.reason,
      description: form.description || undefined,
      images: form.images,
      refund_amount: showRefundAmount.value ? form.refund_amount || undefined : undefined,
    });
    uni.showToast({ title: '申请已提交', icon: 'none' });
    setTimeout(() => {
      uni.redirectTo({ url: `/pages/after-sale/detail?id=${result.id}` });
    }, 300);
  } finally {
    submitting.value = false;
  }
}

onMounted(() => {
  void loadMeta();
});

onShow(() => {
  void loadMeta();
});
</script>

<style scoped lang="scss">
.schema-after-sale-apply {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}
.page-card {
  padding: 24rpx;
}
.section-title {
  font-size: 28rpx;
  font-weight: 700;
  color: #1f2329;
}
.disabled-tip {
  margin-top: 16rpx;
  padding: 18rpx 20rpx;
  border-radius: 16rpx;
  background: #fff7e6;
  color: #ad6800;
  font-size: 24rpx;
}
.type-grid {
  margin-top: 16rpx;
  display: flex;
  flex-wrap: wrap;
  gap: 12rpx;
}
.type-chip {
  padding: 14rpx 22rpx;
  border-radius: 999rpx;
  background: #fff;
  border: 2rpx solid rgba(0, 0, 0, 0.08);
  font-size: 24rpx;
  color: #333;
}
.type-chip.is-active {
  background: var(--yz-primary);
  border-color: var(--yz-primary);
  color: #fff;
  font-weight: 700;
}
.picker-value,
.yz-input {
  margin-top: 16rpx;
  min-height: 84rpx;
  padding: 20rpx;
  border-radius: 16rpx;
  background: #f7f8fa;
  box-sizing: border-box;
}
.yz-textarea {
  width: 100%;
  min-height: 240rpx;
  margin-top: 16rpx;
  padding: 20rpx;
  border-radius: 16rpx;
  background: #f7f8fa;
  box-sizing: border-box;
}
.text-count {
  margin-top: 8rpx;
  text-align: right;
  font-size: 22rpx;
  color: #999;
}
.submit-button {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 72rpx;
  border-radius: 999rpx;
  background: #ee0a24;
  color: #fff;
}
.submit-button.is-disabled {
  opacity: 0.65;
}
</style>
