<!--
美化点：
1) 规格选择：未选灰边/选中红底白字，圆角 16px，强化可点性。
2) 评价区：星级/进度条更突出，评论图 2x2 网格并统一圆角。
3) 提交评价：金色星星 + 点击放大回弹动效；输入框聚焦红边；上传图片红色虚线。
-->
<template>
  <view class="schema-product-widget" :style="nodeStyle" data-testid="schema-product-widget" :data-node-type="node.type" :data-node-id="node.id">
    <view v-if="loading" class="yz-skeleton"></view>
    <view v-else-if="error" class="error-block compact">
      <view class="error-text">{{ error }}</view>
      <view class="error-actions">
        <view class="yz-button-secondary" @tap="loadProduct(true)">重试</view>
      </view>
    </view>
    <view v-else-if="!product" class="yz-empty">当前未绑定商品</view>

    <swiper v-else-if="node.type === 'ProductImages'" class="product-images-swiper" circular autoplay data-testid="product-images-widget">
      <swiper-item v-for="(image, index) in productImages" :key="`${product.id}-${index}`">
        <AppImage
          custom-class="product-image"
          :src="image"
          :preview-urls="productImages"
          :preview-current="image"
          :cdn-width="960"
          :cdn-height="960"
        />
      </swiper-item>
    </swiper>

    <view v-else-if="node.type === 'ProductPrice'" class="price-block yz-card" :style="cardStyle" data-testid="product-price-widget">
      <view class="price-row">
        <text class="yz-price">{{ money(selectedSku?.price || product.price) }}</text>
        <text v-if="selectedSku?.market_price || product.market_price" class="market-price">{{ money(selectedSku?.market_price || product.market_price) }}</text>
      </view>
      <view class="product-title">{{ product.name }}</view>
      <view class="product-subtitle">{{ product.subtitle || '精选商品' }}</view>
    </view>

    <view v-else-if="node.type === 'ProductSpecSelector'" class="spec-block yz-card" :style="cardStyle" data-testid="product-spec-widget">
      <view class="section-title">选择规格</view>
      <view v-for="spec in product.specs || []" :key="spec.id" class="spec-group">
        <view class="spec-title">{{ spec.name }}</view>
        <view class="spec-options">
          <view
            v-for="value in spec.values"
            :key="value.id"
            :class="['spec-option', specSelection[spec.name] === value.value ? 'is-active' : '']"
            @tap="selectSpec(spec.name, value.value)"
          >
            {{ value.value }}
          </view>
        </view>
      </view>
    </view>

    <view v-else-if="node.type === 'AddToCartButton'" class="button-block" :style="cardStyle" data-testid="add-to-cart-widget">
      <view class="yz-button-primary" :class="{ 'is-disabled': actionLoading }" @tap="handleCartAction">
        {{ actionLoading ? '处理中...' : String(node.props.buttonText || '加入购物车') }}
      </view>
    </view>

    <view v-else-if="node.type === 'ProductReviews'" class="reviews-block yz-card" :style="cardStyle" data-testid="product-reviews-widget">
      <view class="section-title-row">
        <text class="section-title">{{ String(node.props.title || '商品评价') }}</text>
        <view class="review-sort">
          <view :class="['sort-chip', reviewSortBy === 'newest' ? 'is-active' : '']" @tap="setSort('newest')">最新</view>
          <view :class="['sort-chip', reviewSortBy === 'hot' ? 'is-active' : '']" @tap="setSort('hot')">最热</view>
        </view>
      </view>
      <view v-if="showRatingSummary" class="review-summary-card">
        <view class="summary-score">
          <view class="score-value">{{ reviewAverage }}</view>
          <view class="score-count">{{ reviewSummary.total_reviews }} 条评价</view>
        </view>
        <view class="summary-breakdown">
          <view v-for="item in reviewSummary.breakdown" :key="item.star" class="breakdown-row">
            <text class="breakdown-label">{{ item.star }}星</text>
            <view class="breakdown-bar">
              <view class="breakdown-bar-inner" :style="{ width: `${Number(item.percentage || 0)}%` }"></view>
            </view>
            <text class="breakdown-value">{{ item.percentage }}%</text>
          </view>
        </view>
      </view>
      <view v-if="reviewsLoading" class="yz-skeleton"></view>
      <view v-else-if="reviewsError" class="error-block compact">
        <view class="error-text">{{ reviewsError }}</view>
        <view class="error-actions">
          <view class="yz-button-secondary" @tap="loadReviews(true, 1)">重试</view>
        </view>
      </view>
      <view v-else-if="!reviewItems.length" class="yz-empty">暂无评价</view>
      <view v-else class="review-list">
        <view v-for="review in reviewItems" :key="review.id" class="review-item">
          <view class="review-user">
            <image v-if="review.author.avatar_url && !review.is_anonymous" class="review-avatar" :src="review.author.avatar_url" mode="aspectFill"></image>
            <view v-else class="review-avatar avatar-fallback">{{ review.author.nickname.slice(0, 1) }}</view>
            <view class="review-user-meta">
              <view class="review-name">{{ review.author.nickname }}</view>
              <view class="review-meta">{{ review.rating }}星 · {{ formatTime(review.created_at) }}</view>
            </view>
            <LikeButton target-type="review" :target-id="review.id" :liked="review.liked" :count="review.like_count" icon="heart" :show-count="true" @change="updateLike(review.id, $event)" />
          </view>
          <view class="review-content">{{ review.content }}</view>
          <view v-if="review.images.length" class="review-images">
            <AppImage
              v-for="(image, index) in review.images"
              :key="`${review.id}-${index}`"
              custom-class="review-image"
              :src="image"
              :preview-urls="review.images"
              :preview-current="image"
              :cdn-width="240"
              :cdn-height="240"
            />
          </view>
        </view>
        <view v-if="showLoadMore && canLoadMoreReviews" class="load-more-wrap">
          <view class="yz-button-secondary" :class="{ 'is-disabled': reviewsLoadingMore }" @tap="loadReviews(false, reviewPage + 1)">
            {{ reviewsLoadingMore ? '加载中...' : '加载更多' }}
          </view>
        </view>
      </view>
    </view>

    <view v-else-if="node.type === 'ReviewSubmitForm' || node.type === 'ReviewSubmit'" class="review-form yz-card" :style="cardStyle" data-testid="review-submit-widget">
      <view class="section-title">{{ String(node.props.title || '发表评价') }}</view>
      <view v-if="!loggedIn" class="error-block compact">
        <view class="error-text">请先登录后再提交评价</view>
        <view class="error-actions">
          <view class="yz-button-primary" @tap="goLogin">前往登录</view>
        </view>
      </view>
      <template v-else-if="!permissionLoading && !permission.pending_items.length">
        <view class="yz-empty">当前商品暂无可评价订单</view>
      </template>
      <template v-else>
        <view v-if="permissionLoading" class="yz-skeleton"></view>
        <template v-else>
          <picker
            v-if="permission.pending_items.length > 1"
            :range="pendingLabels"
            :value="selectedPermissionIndex"
            data-testid="review-order-picker"
            @change="handlePermissionChange"
          >
            <view class="field-picker">{{ selectedPermission?.sku_label || '选择待评价商品' }}</view>
          </picker>
          <view class="star-row" data-testid="review-rating-row">
            <text
              v-for="star in 5"
              :key="star"
              :class="['star-item', reviewRating >= star ? 'is-active' : '', animatingStar === star ? 'is-pop' : '']"
              data-testid="review-rating-star"
              :data-star="star"
              @tap="setReviewRating(star)"
            >
              ★
            </text>
          </view>
          <textarea
            v-model="reviewContent"
            class="field-textarea"
            maxlength="1000"
            placeholder="请输入评价内容"
            data-testid="review-content-input"
          ></textarea>
          <ImageUploadGrid
            data-testid="review-upload-grid"
            :images="reviewImages"
            :max="maxReviewImages"
            :loading="reviewImagesUploading"
            @choose="chooseReviewImages"
            @remove="removeReviewImage"
            @preview="previewReviewImages(reviewImages, $event)"
          />
          <view v-if="showAnonymousOption" class="anonymous-row" data-testid="review-anonymous-toggle" @tap="reviewAnonymous = !reviewAnonymous">
            <text>匿名评价</text>
            <switch :checked="reviewAnonymous" color="#ee0a24" @change="handleReviewAnonymousChange"></switch>
          </view>
          <view
            class="yz-button-primary"
            :class="{ 'is-disabled': reviewSubmitting }"
            data-testid="review-submit-button"
            @tap="submitReview"
          >
            {{ reviewSubmitting ? '提交中...' : submitReviewText }}
          </view>
        </template>
      </template>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { StyleValue } from 'vue';
import AppImage from './AppImage.vue';
import ImageUploadGrid from './ImageUploadGrid.vue';
import LikeButton from './LikeButton.vue';
import { storefrontApi } from '../api';
import { useImageUpload } from '../composables/useImageUpload';
import { useProductReviews } from '../composables/useProductReviews';
import { useSchemaProduct } from '../composables/useSchemaProduct';
import { navigateByLink } from '../utils/navigation';
import { DEFAULT_IMAGE_PLACEHOLDER, formatCurrency } from '../utils/http';
import type { BackendPageNode, NavigationLink, ReviewPermissionResponse } from '../types';

const props = defineProps<{ node: BackendPageNode; pageContext?: Record<string, unknown> }>();
type PickerChangeEvent = { detail?: { value?: string | number } };
type SwitchChangeEvent = { detail?: { value?: boolean } };
type RedirectLink = NavigationLink & { value: string };
const {
  product,
  loading,
  error,
  specSelection,
  selectedSku,
  actionLoading,
  loadProduct,
  selectSpec,
  addToCart,
  buyNow,
  resolvedProductId,
} = useSchemaProduct(props.node.props);

const permission = ref<ReviewPermissionResponse>({ can_review: false, pending_items: [] });
const permissionLoading = ref(false);
const selectedPermissionIndex = ref(0);
const reviewRating = ref(5);
const reviewContent = ref('');
const reviewAnonymous = ref(false);
const reviewSubmitting = ref(false);
const animatingStar = ref<number | null>(null);

const maxReviewImages = computed(() => Math.max(1, Number(props.node.props.maxImages || 6)));
const submitReviewText = computed(() => String(props.node.props.submitText || '发表评价'));
const showAnonymousOption = computed(() => props.node.props.showAnonymousOption !== false);
const productImages = computed(() => product.value?.images?.length ? product.value.images : [product.value?.cover_image || DEFAULT_IMAGE_PLACEHOLDER]);
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const cardStyle = computed<StyleValue>(() => (props.node.props.cardStyle as StyleValue) || {});
const reviewSortDefault = computed<'newest' | 'hot'>(() => (props.node.props.sortBy === 'hot' ? 'hot' : 'newest'));
const {
  items: reviewItems,
  summary: reviewSummary,
  loading: reviewsLoading,
  loadingMore: reviewsLoadingMore,
  error: reviewsError,
  page: reviewPage,
  canLoadMore: canLoadMoreReviews,
  sortBy: reviewSortBy,
  load: loadReviews,
  setSort,
  updateLike,
} = useProductReviews(resolvedProductId, { pageSize: Number(props.node.props.pageSize || 10), sortBy: reviewSortDefault.value });

const reviewAverage = computed(() => Number(reviewSummary.value.average_rating || 0).toFixed(1));
const showRatingSummary = computed(() => props.node.props.showRatingSummary !== false);
const showLoadMore = computed(() => props.node.props.showLoadMore !== false);
const pendingLabels = computed(() => permission.value.pending_items.map((item) => item.sku_label || item.product_name));
const selectedPermission = computed(() => permission.value.pending_items[selectedPermissionIndex.value] || null);
const loggedIn = computed(() => Boolean(storefrontApi && uni.getStorageSync('storefront_access_token')));
const {
  images: reviewImages,
  loading: reviewImagesUploading,
  choose: chooseReviewImages,
  remove: removeReviewImage,
  preview: previewReviewImageAt,
  reset: resetReviewImages,
} = useImageUpload({ max: maxReviewImages, upload: storefrontApi.uploadReviewImage });

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function formatTime(value: string) {
  return value.replace('T', ' ').slice(0, 16);
}

function previewReviewImages(images: string[], index: number) {
  if (images === reviewImages.value) {
    previewReviewImageAt(index);
    return;
  }
  uni.previewImage({ urls: images, current: images[index] });
}

function handleCartAction() {
  if (props.node.props.action === 'buy_now') {
    void buyNow();
    return;
  }
  void addToCart();
}

async function loadPermission(force = false) {
  if (!resolvedProductId.value || !loggedIn.value || !['ReviewSubmitForm', 'ReviewSubmit'].includes(props.node.type)) {
    permission.value = { can_review: false, pending_items: [] };
    return;
  }
  permissionLoading.value = true;
  try {
    permission.value = await storefrontApi.getReviewPermission(resolvedProductId.value);
  } catch {
    permission.value = { can_review: false, pending_items: [] };
  } finally {
    permissionLoading.value = false;
  }
}

function handlePermissionChange(event: PickerChangeEvent) {
  selectedPermissionIndex.value = Number(event?.detail?.value || 0);
}

function handleReviewAnonymousChange(event: Event | SwitchChangeEvent) {
  reviewAnonymous.value = Boolean((event as SwitchChangeEvent)?.detail?.value);
}

function setReviewRating(value: number) {
  reviewRating.value = value;
  animatingStar.value = value;
  setTimeout(() => {
    if (animatingStar.value === value) {
      animatingStar.value = null;
    }
  }, 220);
}

function goLogin() {
  uni.navigateTo({ url: '/pages/login/index' });
}

async function submitReview() {
  if (!product.value || !selectedPermission.value) {
    uni.showToast({ title: '暂无可评价订单', icon: 'none' });
    return;
  }
  if (!reviewContent.value.trim()) {
    uni.showToast({ title: '请填写评价内容', icon: 'none' });
    return;
  }
  if (reviewSubmitting.value) {
    return;
  }
  reviewSubmitting.value = true;
  try {
    await storefrontApi.createProductReview({
      product_id: product.value.id,
      order_id: selectedPermission.value.order_id,
      order_item_id: selectedPermission.value.order_item_id,
      rating: reviewRating.value,
      content: reviewContent.value,
      images: reviewImages.value,
      is_anonymous: reviewAnonymous.value,
    });
    uni.showToast({ title: '评价提交成功', icon: 'none' });
    const redirect = props.node.props.successRedirect as RedirectLink | undefined;
    if (redirect?.value) {
      navigateByLink({ type: redirect.type || 'page', value: redirect.value });
    }
    reviewContent.value = '';
    resetReviewImages();
    await loadPermission(true);
    await loadReviews(true, 1);
  } finally {
    reviewSubmitting.value = false;
  }
}

watch(
  () => props.node.props,
  () => {
    void loadProduct(true);
    if (props.node.type === 'ProductReviews') {
      void loadReviews(true, 1);
    }
    if (props.node.type === 'ReviewSubmitForm') {
      void loadPermission(true);
    }
  },
  { immediate: true, deep: true },
);
</script>

<style scoped lang="scss">
.schema-product-widget {
  width: 100%;
}
.product-images-swiper {
  width: 100%;
  height: 720rpx;
}
.product-image {
  width: 100%;
  height: 720rpx;
  border-radius: 24rpx;
}
.price-block,
.spec-block,
.reviews-block,
.review-form {
  padding: 24rpx;
}
.price-row {
  display: flex;
  align-items: baseline;
  gap: 12rpx;
}
.market-price {
  color: #9ca3af;
  font-size: 24rpx;
  text-decoration: line-through;
}
.product-title {
  margin-top: 12rpx;
  font-size: 30rpx;
  font-weight: 700;
  color: #111827;
}
.product-subtitle {
  margin-top: 8rpx;
  font-size: 24rpx;
  color: #6b7280;
}
.section-title {
  font-size: 30rpx;
  font-weight: 700;
  color: #111827;
}
.spec-group + .spec-group {
  margin-top: 20rpx;
}
.spec-title {
  font-size: 24rpx;
  color: #4b5563;
}
.spec-options {
  display: flex;
  flex-wrap: wrap;
  gap: 12rpx;
  margin-top: 12rpx;
}
.spec-option {
  padding: 14rpx 22rpx;
  border-radius: 32rpx;
  background: #ffffff;
  border: 2rpx solid rgba(0, 0, 0, 0.08);
  font-size: 24rpx;
  color: var(--yz-text);
}
.spec-option.is-active {
  background: var(--yz-primary);
  border-color: var(--yz-primary);
  color: #ffffff;
  font-weight: 900;
}
.button-block {
  width: 100%;
}
.review-sort {
  display: flex;
  gap: 12rpx;
}
.sort-chip {
  padding: 8rpx 16rpx;
  border-radius: 999rpx;
  background: #f7f8fa;
  color: #6b7280;
  font-size: 22rpx;
}
.sort-chip.is-active {
  background: #fff1f0;
  color: #ee0a24;
  font-weight: 700;
}
.review-summary-card {
  display: flex;
  gap: 20rpx;
  margin-top: 20rpx;
  padding: 20rpx;
  border-radius: 20rpx;
  background: #fff8f6;
}
.summary-score {
  width: 180rpx;
  text-align: center;
}
.score-value {
  font-size: 52rpx;
  font-weight: 700;
  color: #ee0a24;
}
.score-count {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #6b7280;
}
.summary-breakdown {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 10rpx;
}
.breakdown-row {
  display: flex;
  align-items: center;
  gap: 12rpx;
}
.breakdown-label,
.breakdown-value {
  font-size: 22rpx;
  color: #6b7280;
}
.breakdown-bar {
  flex: 1;
  height: 12rpx;
  border-radius: 999rpx;
  background: #f3f4f6;
  overflow: hidden;
}
.breakdown-bar-inner {
  height: 100%;
  background: linear-gradient(135deg, #ff8a65, #ee0a24);
}
.review-list {
  margin-top: 20rpx;
  display: flex;
  flex-direction: column;
  gap: 20rpx;
}
.review-item {
  padding-bottom: 20rpx;
  border-bottom: 1rpx solid #f3f4f6;
}
.review-item:last-child {
  border-bottom: 0;
  padding-bottom: 0;
}
.review-user {
  display: flex;
  align-items: center;
  gap: 16rpx;
}
.review-avatar {
  width: 72rpx;
  height: 72rpx;
  border-radius: 50%;
  background: #f3f4f6;
}
.avatar-fallback {
  display: flex;
  align-items: center;
  justify-content: center;
  background: #ee0a24;
  color: #fff;
  font-size: 30rpx;
}
.review-user-meta {
  flex: 1;
  min-width: 0;
}
.review-name {
  font-size: 26rpx;
  font-weight: 700;
  color: #111827;
}
.review-meta {
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #6b7280;
}
.review-content {
  margin-top: 16rpx;
  font-size: 26rpx;
  line-height: 1.7;
  color: #374151;
}
.review-images,
.upload-grid {
  margin-top: 16rpx;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12rpx;
}
.review-image,
.upload-item {
  width: 100%;
  height: 240rpx;
  border-radius: 16rpx;
  background: #f7f8fa;
}
.upload-item {
  position: relative;
  overflow: hidden;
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
.star-row {
  display: flex;
  gap: 12rpx;
  margin-top: 20rpx;
}
.star-item {
  font-size: 56rpx;
  color: rgba(0, 0, 0, 0.16);
}
.star-item.is-active {
  color: #f5c542;
}
.star-item.is-pop {
  animation: star-pop 0.22s ease both;
}
.anonymous-row {
  margin-top: 16rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

@keyframes star-pop {
  0% { transform: scale(1); }
  55% { transform: scale(1.2); }
  100% { transform: scale(1); }
}
</style>
