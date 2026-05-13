<template>
  <view
    class="block-category yz-card"
    :style="styleMap"
    data-testid="category-page-section"
    :data-node-id="nodeId"
  >
    <view class="section-title-row">
      <text class="section-title">{{ title || '商品分类' }}</text>
    </view>
    <view v-if="loading" class="skeleton-list">
      <view v-for="item in skeletonItems" :key="`category-skeleton-${item}`" class="yz-skeleton-line"></view>
    </view>
    <view v-else-if="error" class="error-block">
      <view class="error-text">{{ error }}</view>
      <view class="error-actions">
        <view class="yz-button-secondary" @tap="emit('retry')">重新加载</view>
      </view>
    </view>
    <view v-else-if="!displayCategories.length && !categoryTree.length" class="yz-empty">暂无分类</view>
    <template v-else>
      <view v-if="mode === 'grid'" class="category-grid">
        <button
          v-for="(item, index) in displayCategories"
          :key="item.id"
          class="category-chip category-chip-button category-grid-card"
          data-testid="category-chip"
          :data-category-id="item.id"
          :data-structured-parent-id="nodeId"
          data-structured-key="manualCategories"
          :data-structured-index="String(index)"
          :data-structured-number="String(index + 1)"
          @click="emit('open-category-item', item)"
        >
          <AppImage
            v-if="item.image"
            custom-class="category-grid-card__image"
            :src="item.image"
            mode="aspectFill"
            :cdn-width="160"
            :cdn-height="160"
          />
          <view v-else class="category-grid-card__icon" :style="categoryIconStyle(index)">
            {{ categoryGlyph(item.icon || item.name) }}
          </view>
          <view class="category-grid-card__body">
            <text class="category-grid-card__title">{{ categoryLabel(item) }}</text>
            <text class="category-grid-card__subtitle">{{ item.description || categorySubtitle(item.name, index) }}</text>
          </view>
          <text class="category-grid-card__arrow">></text>
        </button>
      </view>
      <view v-else-if="mode === 'list'" class="category-list">
        <button
          v-for="(item, index) in displayCategories"
          :key="item.id"
          class="category-list-item category-chip-button"
          data-testid="category-chip"
          :data-category-id="item.id"
          :data-structured-parent-id="nodeId"
          data-structured-key="manualCategories"
          :data-structured-index="String(index)"
          :data-structured-number="String(index + 1)"
          @click="emit('open-category-item', item)"
        >
          {{ categoryLabel(item) }}
        </button>
      </view>
      <view v-else class="category-tabs-shell">
        <scroll-view class="category-sidebar" scroll-y>
          <view
            v-for="(item, index) in categoryTree"
            :key="item.id"
            :class="['category-side-item', activeCategoryId === item.id ? 'is-active' : '']"
            data-testid="category-chip"
            :data-category-id="item.id"
            :data-structured-parent-id="nodeId"
            data-structured-key="manualCategories"
            :data-structured-index="String(index)"
            :data-structured-number="String(index + 1)"
            @tap="emit('pick-category', item.id)"
          >
            <text class="category-side-item__name">{{ item.name }}</text>
            <text
              v-if="showProductCount && typeof item.product_count === 'number'"
              class="category-side-item__meta"
            >
              {{ item.product_count }} 件商品
            </text>
          </view>
        </scroll-view>
        <scroll-view class="category-content" scroll-y>
          <view v-if="activeCategory" class="category-content__hero yz-card">
            <view class="category-content__eyebrow">当前分类</view>
            <view class="category-content__title-row">
              <text class="category-content__title">{{ activeCategory.name }}</text>
              <text
                v-if="showProductCount && typeof activeCategory.product_count === 'number'"
                class="category-content__count"
              >
                {{ activeCategory.product_count }} 件
              </text>
            </view>
            <text class="category-content__hint">精选该分类下的热门商品，支持继续下滑浏览更多。</text>
          </view>
          <view v-if="loadingProducts" class="skeleton-list compact">
            <view v-for="item in 3" :key="`category-product-skeleton-${item}`" class="product-card yz-card skeleton-card">
              <view class="yz-skeleton-image small"></view>
              <view class="product-body">
                <view class="yz-skeleton-line"></view>
                <view class="yz-skeleton-line short"></view>
              </view>
            </view>
          </view>
          <view v-else-if="productsError" class="error-block compact">
            <view class="error-text">{{ productsError }}</view>
            <view class="error-actions">
              <view class="yz-button-secondary" @tap="emit('retry-products')">重新加载</view>
            </view>
          </view>
          <view v-else-if="showProducts && products.length">
            <view v-for="product in products" :key="product.id" class="category-product yz-card" @tap="emit('open-product', product.id)">
              <AppImage
                custom-class="category-product-image"
                :src="product.cover_image || (product.images && product.images[0]) || fallbackImage"
                :cdn-width="280"
                :cdn-height="280"
              />
              <view class="category-product-info">
                <view class="product-name">{{ product.name }}</view>
                <view class="yz-price">{{ money(product.price) }}</view>
              </view>
            </view>
          </view>
          <view v-else class="yz-empty">{{ showProducts ? '请选择分类' : '已隐藏商品' }}</view>
        </scroll-view>
      </view>
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { NavigationLink, Product, ProductCategory } from '../types';
import { DEFAULT_IMAGE_PLACEHOLDER, formatCurrency } from '../utils/http';
import AppImage from './AppImage.vue';

type CategoryViewItem = ProductCategory & {
  link?: NavigationLink;
  image?: string | null;
  icon?: string | null;
};

const props = withDefaults(
  defineProps<{
    title?: string;
    nodeId?: string;
    styleMap?: Record<string, string | number>;
    loading?: boolean;
    error?: string;
    mode?: 'grid' | 'list' | 'tabs' | string;
    displayCategories: CategoryViewItem[];
    categoryTree: ProductCategory[];
    activeCategoryId?: number | null;
    showProductCount?: boolean;
    showProducts?: boolean;
    loadingProducts?: boolean;
    productsError?: string;
    products: Product[];
    fallbackImage?: string;
    skeletonCount?: number;
  }>(),
  {
    title: '商品分类',
    nodeId: undefined,
    styleMap: undefined,
    loading: false,
    error: '',
    mode: 'tabs',
    activeCategoryId: null,
    showProductCount: false,
    showProducts: true,
    loadingProducts: false,
    productsError: '',
    fallbackImage: DEFAULT_IMAGE_PLACEHOLDER,
    skeletonCount: 4,
  },
);

const emit = defineEmits<{
  retry: [];
  'retry-products': [];
  'pick-category': [categoryId: number];
  'open-category-item': [item: CategoryViewItem];
  'open-product': [productId: number];
}>();

const skeletonItems = computed(() => Array.from({ length: Math.max(3, props.skeletonCount) }, (_, index) => index));
const activeCategory = computed(() => props.categoryTree.find((item) => item.id === props.activeCategoryId) || null);

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function categoryLabel(item: CategoryViewItem | ProductCategory) {
  if (props.showProductCount && typeof item.product_count === 'number') {
    return `${item.name} (${item.product_count})`;
  }
  return item.name;
}

function categoryGlyph(name?: string | null) {
  const normalized = String(name || '').trim();
  return normalized ? normalized.slice(0, 1) : '分';
}

function categorySubtitle(name?: string | null, index = 0) {
  const normalized = String(name || '').trim();
  if (!normalized) {
    return `人气专题 ${index + 1}`;
  }
  return `探索${normalized}好物`;
}

function categoryIconStyle(index: number) {
  const tones = [
    'linear-gradient(135deg, #ffe4e6, #fff1f2)',
    'linear-gradient(135deg, #ffedd5, #fff7ed)',
    'linear-gradient(135deg, #fef3c7, #fffbeb)',
    'linear-gradient(135deg, #dcfce7, #f0fdf4)',
    'linear-gradient(135deg, #dbeafe, #eff6ff)',
    'linear-gradient(135deg, #ede9fe, #f5f3ff)',
  ];
  const colors = ['#e11d48', '#ea580c', '#d97706', '#16a34a', '#2563eb', '#7c3aed'];
  return {
    background: tones[index % tones.length],
    color: colors[index % colors.length],
  };
}
</script>

<style scoped lang="scss">
.block-category {
  display: flex;
  flex-direction: column;
  gap: 20rpx;
  background: linear-gradient(180deg, #ffffff 0%, #fff7f8 100%);
}
.section-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.section-title {
  font-size: 32rpx;
  font-weight: 600;
  color: #111827;
}
.category-list {
  display: flex;
  flex-wrap: wrap;
  gap: 16rpx;
}
.category-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18rpx;
}
.category-chip-button {
  border: none;
  background: transparent;
  padding: 0;
}
.category-chip,
.category-list-item,
.category-side-item {
  padding: 18rpx 24rpx;
  border-radius: 999rpx;
  background: #f3f4f6;
  color: #374151;
  font-size: 24rpx;
}
.category-list-item {
  width: 100%;
  border-radius: 20rpx;
  text-align: left;
}
.category-grid-card {
  display: flex;
  align-items: center;
  gap: 16rpx;
  min-width: 0;
  padding: 22rpx 20rpx;
  border-radius: 26rpx;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98), rgba(255, 248, 248, 0.98));
  border: 2rpx solid rgba(255, 255, 255, 0.95);
  box-shadow: 0 12rpx 28rpx rgba(15, 23, 42, 0.05);
  text-align: left;
}
.category-grid-card__icon {
  flex-shrink: 0;
  width: 72rpx;
  height: 72rpx;
  border-radius: 22rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 30rpx;
  font-weight: 800;
  box-shadow: inset 0 0 0 2rpx rgba(255, 255, 255, 0.65);
}
.category-grid-card__image {
  flex-shrink: 0;
  width: 92rpx;
  height: 92rpx;
  border-radius: 24rpx;
  box-shadow: 0 10rpx 24rpx rgba(15, 23, 42, 0.08);
}
.category-grid-card__body {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 6rpx;
}
.category-grid-card__title {
  font-size: 26rpx;
  font-weight: 700;
  line-height: 1.35;
  color: #0f172a;
}
.category-grid-card__subtitle {
  font-size: 20rpx;
  line-height: 1.3;
  color: #94a3b8;
}
.category-grid-card__arrow {
  flex-shrink: 0;
  color: #cbd5e1;
  font-size: 26rpx;
  font-weight: 700;
}
.category-tabs-shell {
  display: flex;
  gap: 20rpx;
  min-height: 520rpx;
  align-items: stretch;
}
.category-sidebar {
  width: 212rpx;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 12rpx;
  padding: 8rpx 6rpx 8rpx 0;
}
.category-content {
  flex: 1;
  min-width: 0;
}
.category-side-item {
  display: flex;
  flex-direction: column;
  gap: 6rpx;
  padding: 22rpx 20rpx;
  border-radius: 24rpx;
  background: rgba(255, 255, 255, 0.88);
  border: 2rpx solid rgba(255, 255, 255, 0.9);
  box-shadow: 0 10rpx 24rpx rgba(15, 23, 42, 0.04);
}
.category-side-item__name {
  font-size: 26rpx;
  font-weight: 600;
  line-height: 1.35;
}
.category-side-item__meta {
  font-size: 20rpx;
  color: #94a3b8;
  line-height: 1.2;
}
.category-side-item.is-active {
  background: linear-gradient(180deg, #fff1f2 0%, #ffffff 100%);
  border-color: rgba(238, 10, 36, 0.12);
  color: #ee0a24;
  font-weight: 600;
  box-shadow: 0 14rpx 28rpx rgba(238, 10, 36, 0.12);
}
.category-side-item.is-active .category-side-item__meta {
  color: rgba(238, 10, 36, 0.68);
}
.category-content__hero {
  margin-bottom: 16rpx;
  padding: 24rpx;
  border-radius: 28rpx;
  background:
    linear-gradient(135deg, rgba(255, 241, 242, 0.98), rgba(255, 255, 255, 0.96)),
    #ffffff;
  box-shadow: 0 14rpx 36rpx rgba(15, 23, 42, 0.06);
}
.category-content__eyebrow {
  font-size: 20rpx;
  font-weight: 700;
  color: #ee0a24;
  letter-spacing: 2rpx;
}
.category-content__title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12rpx;
  margin-top: 10rpx;
}
.category-content__title {
  min-width: 0;
  font-size: 32rpx;
  font-weight: 700;
  color: #0f172a;
}
.category-content__count {
  flex-shrink: 0;
  padding: 8rpx 16rpx;
  border-radius: 999rpx;
  background: rgba(238, 10, 36, 0.08);
  color: #ee0a24;
  font-size: 20rpx;
  font-weight: 700;
}
.category-content__hint {
  display: block;
  margin-top: 10rpx;
  font-size: 22rpx;
  line-height: 1.5;
  color: #64748b;
}
.category-product {
  display: flex;
  gap: 16rpx;
  padding: 18rpx;
  margin-bottom: 16rpx;
  border-radius: 28rpx;
  box-shadow: 0 14rpx 30rpx rgba(15, 23, 42, 0.05);
}
.category-product-image {
  width: 160rpx;
  height: 160rpx;
  flex-shrink: 0;
  border-radius: 24rpx;
}
.category-product-info,
.product-body {
  display: flex;
  flex: 1;
  flex-direction: column;
  justify-content: center;
  gap: 10rpx;
}
.product-name {
  font-size: 28rpx;
  line-height: 1.45;
  color: #111827;
}
.yz-price {
  font-size: 28rpx;
  font-weight: 700;
  color: #ee0a24;
}
.yz-button-secondary {
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 999rpx;
  padding: 0 24rpx;
  min-height: 72rpx;
  border: 2rpx solid #d9d9d9;
  color: #4b5563;
  background: #ffffff;
}
.skeleton-list {
  display: flex;
  flex-direction: column;
  gap: 16rpx;
}
.skeleton-list.compact {
  gap: 20rpx;
}
.skeleton-card {
  display: flex;
  gap: 16rpx;
  padding: 16rpx;
}
.yz-skeleton-image {
  width: 100%;
  height: 32rpx;
  border-radius: 999rpx;
  background: linear-gradient(90deg, #f3f4f6 25%, #e5e7eb 37%, #f3f4f6 63%);
  background-size: 400% 100%;
  animation: skeleton 1.4s ease infinite;
}
.yz-skeleton-image.small {
  width: 160rpx;
  height: 160rpx;
  border-radius: 20rpx;
  flex-shrink: 0;
}
.yz-skeleton-line {
  height: 24rpx;
  border-radius: 999rpx;
  background: linear-gradient(90deg, #f3f4f6 25%, #e5e7eb 37%, #f3f4f6 63%);
  background-size: 400% 100%;
  animation: skeleton 1.4s ease infinite;
}
.yz-skeleton-line.short {
  width: 70%;
}
.yz-empty,
.error-text {
  text-align: center;
  color: #6b7280;
}
.error-actions {
  display: flex;
  justify-content: center;
}
@keyframes skeleton {
  0% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0 50%;
  }
}
</style>
