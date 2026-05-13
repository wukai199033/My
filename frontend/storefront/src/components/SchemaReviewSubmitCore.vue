<template>
  <view class="schema-review-submit" :style="nodeStyle" data-testid="review-submit-core-widget">
    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="!product" class="yz-card empty-card">
      <view class="empty-card__title">商品不存在或当前暂无可评价订单</view>
      <view class="empty-card__desc">请返回订单列表重新选择可评价商品。</view>
    </view>
    <view v-else>
      <view class="yz-card submit-card">
        <view class="product-row">
          <AppImage custom-class="product-image" :src="product.cover_image || fallbackImage" :cdn-width="240" :cdn-height="240" />
          <view class="product-body">
            <view class="product-name">{{ product.name }}</view>
            <picker
              v-if="permission.pending_items.length > 1"
              class="item-picker"
              :range="pendingLabels"
              :value="selectedIndex"
              @change="handleOrderItemChange"
            >
              <view class="picker-value">{{ selectedPermission?.sku_label || '选择待评价商品' }}</view>
            </picker>
            <view v-else class="product-sku">{{ selectedPermission?.sku_label || '默认规格' }}</view>
          </view>
        </view>
      </view>

      <view class="yz-card submit-card">
        <view class="section-title">评分</view>
        <view class="star-row">
          <text
            v-for="star in 5"
            :key="star"
            :class="['star-item', rating >= star ? 'is-active' : '', animatingStar === star ? 'is-pop' : '']"
            @tap="setRating(star)"
          >
            ★
          </text>
        </view>
      </view>

      <view class="yz-card submit-card">
        <view class="section-title">评价内容</view>
        <textarea
          v-model="content"
          class="review-textarea"
          maxlength="1000"
          placeholder="请输入你的使用感受、商品质量、物流体验等"
          data-testid="review-content-input"
        ></textarea>
        <view class="input-counter">{{ content.length }}/1000</view>
      </view>

      <view class="yz-card submit-card">
        <view class="section-title">晒图</view>
        <ImageUploadGrid
          :images="images"
          :max="maxImages"
          :loading="uploadingImages"
          data-testid="review-upload-grid"
          @choose="chooseImages"
          @remove="removeImage"
          @preview="previewImage"
        />
      </view>

      <view v-if="showAnonymousOption" class="yz-card submit-card anonymous-card" @tap="anonymous = !anonymous">
        <view>
          <view class="section-title small">匿名评价</view>
          <view class="section-desc">开启后将隐藏头像和昵称</view>
        </view>
        <switch :checked="anonymous" color="#ee0a24" @change="handleAnonymousChange"></switch>
      </view>

      <view class="yz-button-primary submit-button" :class="{ 'is-disabled': submitting }" data-testid="review-submit-button" @tap="submitReview">
        {{ submitting ? '提交中...' : submitText }}
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import AppImage from './AppImage.vue';
import ImageUploadGrid from './ImageUploadGrid.vue';
import { storefrontApi } from '../api';
import { useImageUpload } from '../composables/useImageUpload';
import type { BackendPageNode, Product, ReviewPermissionResponse } from '../types';
import { DEFAULT_IMAGE_PLACEHOLDER, ensureAuthenticated } from '../utils/http';

type PageQuery = Record<string, string | string[] | undefined>;
type PickerChangeEvent = { detail?: { value?: string | number } };
type SwitchChangeEvent = { detail?: { value?: boolean } };

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const product = ref<Product | null>(null);
const permission = ref<ReviewPermissionResponse>({ can_review: false, pending_items: [] });
const selectedIndex = ref(0);
const loading = ref(true);
const submitting = ref(false);
const rating = ref(5);
const content = ref('');
const anonymous = ref(false);
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;
const animatingStar = ref<number | null>(null);
const presetOrderItemId = ref<number | null>(null);
const maxImages = computed(() => Math.max(1, Number(props.node.props.maxImages || 6)));
const showAnonymousOption = computed(() => props.node.props.showAnonymousOption !== false);
const submitText = computed(() => String(props.node.props.submitText || '提交评价'));
const {
  images,
  loading: uploadingImages,
  choose: chooseImages,
  remove: removeImage,
  preview: previewImage,
} = useImageUpload({ max: maxImages, upload: storefrontApi.uploadReviewImage });

const selectedPermission = computed(() => permission.value.pending_items[selectedIndex.value] || null);
const pendingLabels = computed(() => permission.value.pending_items.map((item) => item.sku_label || item.product_name));

function currentPageOptions() {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1] as { options?: PageQuery } | undefined;
  return current?.options || {};
}

function resolveProductId() {
  const query = currentPageOptions();
  const routeProductId = typeof query.product_id === 'string' && query.product_id ? Number(query.product_id) : 0;
  const fixedProductId = props.node.props.productSource === 'fixed' ? Number(props.node.props.productId || 0) : 0;
  return fixedProductId || routeProductId;
}

function resolvePresetOrderItemId() {
  const query = currentPageOptions();
  return typeof query.order_item_id === 'string' && query.order_item_id ? Number(query.order_item_id) : null;
}

async function loadPage() {
  const productId = resolveProductId();
  presetOrderItemId.value = resolvePresetOrderItemId();
  if (!ensureAuthenticated()) {
    loading.value = false;
    product.value = null;
    permission.value = { can_review: false, pending_items: [] };
    return;
  }
  if (!productId) {
    loading.value = false;
    product.value = null;
    permission.value = { can_review: false, pending_items: [] };
    return;
  }
  loading.value = true;
  try {
    const [productPayload, permissionPayload] = await Promise.all([
      storefrontApi.getProduct(productId),
      storefrontApi.getReviewPermission(productId),
    ]);
    product.value = productPayload;
    permission.value = permissionPayload;
    if (presetOrderItemId.value) {
      const targetIndex = permissionPayload.pending_items.findIndex((item) => item.order_item_id === presetOrderItemId.value);
      if (targetIndex >= 0) {
        selectedIndex.value = targetIndex;
      }
    }
    if (!permissionPayload.pending_items.length) {
      uni.showToast({ title: '暂无可评价订单', icon: 'none' });
    }
  } finally {
    loading.value = false;
  }
}

function handleOrderItemChange(event: PickerChangeEvent) {
  selectedIndex.value = Number(event?.detail?.value || 0);
}

function handleAnonymousChange(event: Event | SwitchChangeEvent) {
  anonymous.value = Boolean((event as SwitchChangeEvent)?.detail?.value);
}

function setRating(value: number) {
  rating.value = value;
  animatingStar.value = value;
  setTimeout(() => {
    if (animatingStar.value === value) {
      animatingStar.value = null;
    }
  }, 220);
}

async function submitReview() {
  if (!ensureAuthenticated()) {
    return;
  }
  if (!product.value || !selectedPermission.value) {
    uni.showToast({ title: '暂无可评价商品', icon: 'none' });
    return;
  }
  if (!content.value.trim()) {
    uni.showToast({ title: '请填写评价内容', icon: 'none' });
    return;
  }
  if (submitting.value) {
    return;
  }
  submitting.value = true;
  try {
    await storefrontApi.createProductReview({
      product_id: product.value.id,
      order_id: selectedPermission.value.order_id,
      order_item_id: selectedPermission.value.order_item_id,
      rating: rating.value,
      content: content.value,
      images: images.value,
      is_anonymous: showAnonymousOption.value ? anonymous.value : false,
    });
    uni.showToast({ title: '评价提交成功', icon: 'none' });
    setTimeout(() => {
      if (getCurrentPages().length > 1) {
        uni.navigateBack();
        return;
      }
      uni.redirectTo({ url: '/pages/order/list' });
    }, 500);
  } finally {
    submitting.value = false;
  }
}

onMounted(() => {
  void loadPage();
});

onShow(() => {
  void loadPage();
});
</script>

<style scoped lang="scss">
.schema-review-submit {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
  padding-bottom: 40rpx;
}
.submit-card {
  padding: 24rpx;
}
.product-row {
  display: flex;
  gap: 16rpx;
}
.product-image {
  width: 144rpx;
  height: 144rpx;
  border-radius: 16rpx;
  background: #f5f5f5;
}
.product-body {
  flex: 1;
  min-width: 0;
}
.product-name {
  font-size: 28rpx;
  font-weight: 700;
  color: #1f2329;
  line-height: 1.5;
}
.product-sku,
.picker-value,
.section-desc,
.input-counter {
  margin-top: 12rpx;
  font-size: 22rpx;
  color: #666;
}
.item-picker {
  display: block;
}
.section-title {
  font-size: 28rpx;
  font-weight: 700;
  color: #1f2329;
}
.section-title.small {
  font-size: 26rpx;
}
.star-row {
  margin-top: 20rpx;
  display: flex;
  gap: 12rpx;
}
.star-item {
  font-size: 56rpx;
  color: rgba(0, 0, 0, 0.16);
  transition: transform 0.16s ease;
}
.star-item.is-active {
  color: #f5c542;
}
.star-item.is-pop {
  animation: star-pop 0.22s ease both;
}
.review-textarea {
  width: 100%;
  min-height: 240rpx;
  margin-top: 16rpx;
  padding: 20rpx;
  border-radius: 16rpx;
  background: #f7f8fa;
  box-sizing: border-box;
  border: 2rpx solid transparent;
}
.review-textarea:focus {
  border-color: rgba(238, 10, 36, 0.6);
  background: #ffffff;
}
.input-counter {
  text-align: right;
}
.anonymous-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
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
.empty-card {
  padding: 40rpx 28rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16rpx;
  text-align: center;
}
.empty-card__title {
  font-size: 32rpx;
  font-weight: 800;
  color: #1f2329;
}
.empty-card__desc {
  font-size: 24rpx;
  color: #64748b;
  line-height: 1.6;
}
@keyframes star-pop {
  0% { transform: scale(1); }
  55% { transform: scale(1.2); }
  100% { transform: scale(1); }
}
</style>
