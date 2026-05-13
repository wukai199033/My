<template>
  <view class="schema-return-shipment" :style="nodeStyle" data-testid="schema-return-shipment-form">
    <view v-if="returnAddressText" class="yz-card page-card">
      <view class="section-title">退货地址</view>
      <view class="address-line">{{ returnAddressText }}</view>
      <view class="address-tip">地址已锁定并加密存储，用户不可编辑。</view>
    </view>
    <view class="yz-card page-card">
      <view class="section-title">退货物流信息</view>
      <input
        v-model="form.return_logistics_company"
        class="yz-input"
        placeholder="请输入快递公司，如顺丰、圆通"
        data-testid="return-ship-company-input"
      />
      <input
        v-model="form.return_tracking_no"
        class="yz-input"
        placeholder="请输入快递单号"
        data-testid="return-ship-waybill-input"
      />
      <view v-if="validationMessage" :class="['validation-tip', validationValid ? 'is-success' : 'is-error']">
        {{ validationMessage }}
      </view>
      <view class="tips-box">
        <view>电子面单：当前为模拟能力，可对接菜鸟/快递鸟接口。</view>
        <view>网点自寄：请按仓库地址寄回，并保留寄件底单。</view>
      </view>
    </view>
    <view class="yz-button-primary submit-button" :class="{ 'is-disabled': submitting }" data-testid="return-ship-submit" @tap="submitForm">
      {{ submitting ? '提交中...' : submitText }}
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { storefrontApi } from '../api';
import type { BackendPageNode } from '../types';
import { readEncryptedReturnAddress, storeEncryptedReturnAddress } from '../utils/afterSaleSecure';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const afterSaleId = ref(0);
const submitting = ref(false);
const validationMessage = ref('');
const validationValid = ref(false);
const securePayload = ref<{ token: string; snapshot?: Record<string, unknown> | null } | null>(null);
const submitText = computed(() => String(props.node.props.submitText || '确认提交'));
let validationTimer: ReturnType<typeof setTimeout> | null = null;
let lastSubmitAt = 0;
const form = reactive({
  return_logistics_company: '',
  return_tracking_no: '',
});

const returnAddressText = computed(() => {
  const snapshot = securePayload.value?.snapshot;
  if (!snapshot) {
    return '';
  }
  return `${String(snapshot.contact || '')} ${String(snapshot.phone || '')} ${String(snapshot.address || '')}`.trim();
});

function currentPageOptions() {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1] as { options?: Record<string, string | undefined> } | undefined;
  return current?.options || {};
}

function hydrateRouteContext() {
  afterSaleId.value = Number(currentPageOptions().id || props.node.props.afterSaleId || 0);
}

watch(
  () => [form.return_logistics_company, form.return_tracking_no],
  ([company, trackingNo]) => {
    if (validationTimer) {
      clearTimeout(validationTimer);
    }
    validationMessage.value = '';
    validationValid.value = false;
    if (!company || !trackingNo) {
      return;
    }
    validationTimer = setTimeout(async () => {
      try {
        const result = await storefrontApi.validateAfterSaleWaybill(company, trackingNo);
        validationValid.value = result.valid;
        validationMessage.value = result.message;
        if (result.valid) {
          form.return_tracking_no = result.tracking_no;
        }
      } catch (error) {
        validationValid.value = false;
        validationMessage.value = error instanceof Error ? error.message : '运单号校验失败';
      }
    }, 400);
  },
);

async function loadSecurePayload() {
  hydrateRouteContext();
  securePayload.value = readEncryptedReturnAddress(afterSaleId.value);
  if (!securePayload.value && afterSaleId.value) {
    const detail = await storefrontApi.getAfterSale(afterSaleId.value);
    if (detail.return_address_token) {
      securePayload.value = { token: detail.return_address_token, snapshot: detail.return_address_snapshot };
      storeEncryptedReturnAddress(afterSaleId.value, securePayload.value);
    }
  }
}

async function submitForm() {
  if (!afterSaleId.value) {
    return;
  }
  if (!securePayload.value?.token) {
    uni.showToast({ title: '退货地址签名缺失，请返回详情页重试', icon: 'none' });
    return;
  }
  if (!form.return_logistics_company || !form.return_tracking_no) {
    uni.showToast({ title: '请填写完整物流信息', icon: 'none' });
    return;
  }
  const now = Date.now();
  if (now - lastSubmitAt < 1000) {
    return;
  }
  if (validationMessage.value && !validationValid.value) {
    uni.showToast({ title: validationMessage.value, icon: 'none' });
    return;
  }
  lastSubmitAt = now;
  submitting.value = true;
  try {
    await storefrontApi.submitAfterSaleReturnShip(afterSaleId.value, {
      ...form,
      return_address_token: securePayload.value.token,
    });
    uni.showToast({ title: '提交成功', icon: 'none' });
    setTimeout(() => {
      uni.redirectTo({ url: `/pages/after-sale/detail?id=${afterSaleId.value}` });
    }, 300);
  } finally {
    submitting.value = false;
  }
}

onMounted(() => {
  void loadSecurePayload();
});

onShow(() => {
  void loadSecurePayload();
});

onUnmounted(() => {
  if (validationTimer) {
    clearTimeout(validationTimer);
  }
});
</script>

<style scoped lang="scss">
.schema-return-shipment {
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
.yz-input {
  width: 100%;
  height: 84rpx;
  margin-top: 16rpx;
  padding: 0 20rpx;
  border-radius: 16rpx;
  background: #f7f8fa;
  box-sizing: border-box;
}
.address-line {
  margin-top: 16rpx;
  font-size: 24rpx;
  color: #333;
  line-height: 1.7;
}
.address-tip {
  margin-top: 10rpx;
  font-size: 22rpx;
  color: #999;
}
.validation-tip {
  margin-top: 16rpx;
  font-size: 24rpx;
}
.validation-tip.is-success {
  color: #167734;
}
.validation-tip.is-error {
  color: #cf1322;
}
.tips-box {
  margin-top: 16rpx;
  padding: 20rpx;
  border-radius: 16rpx;
  background: #fff7e6;
  color: #8c5c00;
  font-size: 24rpx;
  line-height: 1.7;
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
