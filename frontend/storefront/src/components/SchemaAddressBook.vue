<template>
  <view class="schema-address-book" :style="nodeStyle" data-testid="schema-address-book">
    <view v-if="!selectMode && addressStore.items.length" class="page-action">
      <view class="yz-button-primary page-action__btn" @tap="goEdit()">新增地址</view>
    </view>
    <view v-else-if="selectMode" class="select-hint">请选择本次下单使用的收货地址</view>

    <view v-if="addressStore.loading" class="yz-skeleton"></view>
    <view v-else-if="errorMessage" class="error-block compact">
      <view class="error-text">{{ errorMessage }}</view>
      <view class="error-actions">
        <view class="yz-button-secondary" @tap="loadAddresses">重试</view>
      </view>
    </view>
    <view v-else-if="!addressStore.items.length" class="yz-card empty-card">
      <view class="empty-card__title">暂无收货地址</view>
      <view class="empty-card__desc">添加常用地址后，结算会更快。</view>
      <view class="yz-button-primary" @tap="goEdit()">新增地址</view>
    </view>
    <view v-else class="address-list">
      <view
        v-for="address in addressStore.items"
        :key="address.id"
        :class="['yz-card address-card', highlightedId === address.id ? 'is-highlighted' : '']"
        @tap="handleCardTap(address.id)"
      >
        <view class="address-card__head">
          <view class="address-card__contact">{{ address.contact }} {{ address.phone }}</view>
          <view v-if="address.is_default" class="address-card__badge">默认</view>
        </view>
        <view class="address-card__detail">{{ address.province }}{{ address.city }}{{ address.district }}{{ address.detail }}</view>
        <view class="address-card__actions">
          <view class="action-link" @tap.stop="goEdit(address.id)">编辑</view>
          <view class="action-link" @tap.stop="setDefault(address.id)">设为默认</view>
          <view class="action-link action-link--danger" @tap.stop="removeAddress(address.id)">删除</view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import { useAddressStore } from '../stores/address';
import { persistSelectedAddressId } from '../utils/freight';
import { ensureAuthenticated } from '../utils/http';
import type { BackendPageNode } from '../types';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const addressStore = useAddressStore();
const errorMessage = ref('');
const actionLoadingId = ref(0);
const highlightedId = ref<number | null>(null);
const selectMode = ref(false);

function currentPageOptions() {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1] as { options?: Record<string, string | undefined> } | undefined;
  return current?.options || {};
}

async function loadAddresses() {
  if (!ensureAuthenticated()) {
    errorMessage.value = '';
    return;
  }
  errorMessage.value = '';
  try {
    await addressStore.fetchAddresses();
    const highlightId = Number(currentPageOptions().highlight_id || 0);
    highlightedId.value = Number.isFinite(highlightId) && highlightId > 0 ? highlightId : null;
    if (highlightedId.value) {
      await nextTick();
      setTimeout(() => {
        highlightedId.value = null;
      }, 2200);
    }
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '地址加载失败';
  }
}

function goEdit(id?: number) {
  uni.navigateTo({ url: id ? `/pages/user/address/edit?id=${id}` : '/pages/user/address/edit' });
}

function handleCardTap(id: number) {
  if (selectMode.value) {
    persistSelectedAddressId(id);
    uni.showToast({ title: '已切换收货地址', icon: 'none' });
    uni.navigateBack();
    return;
  }
  goEdit(id);
}

async function setDefault(id: number) {
  if (actionLoadingId.value) {
    return;
  }
  actionLoadingId.value = id;
  try {
    await addressStore.setDefault(id);
    uni.showToast({ title: '默认地址已更新', icon: 'none' });
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '设置失败', icon: 'none' });
  } finally {
    actionLoadingId.value = 0;
  }
}

async function removeAddress(id: number) {
  if (actionLoadingId.value) {
    return;
  }
  actionLoadingId.value = id;
  try {
    await addressStore.deleteAddress(id);
    uni.showToast({ title: '地址已删除', icon: 'none' });
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '删除失败', icon: 'none' });
  } finally {
    actionLoadingId.value = 0;
  }
}

onMounted(() => {
  selectMode.value = currentPageOptions().mode === 'select';
});

onShow(() => {
  selectMode.value = currentPageOptions().mode === 'select';
  void loadAddresses();
});
</script>

<style scoped lang="scss">
.schema-address-book { display: flex; flex-direction: column; gap: 20rpx; }
.page-action { display: flex; justify-content: flex-end; }
.page-action__btn { max-width: 280rpx; width: 100%; text-align: center; }
.select-hint { padding: 22rpx 24rpx; border-radius: 24rpx; background: rgba(238, 10, 36, 0.06); color: #ee0a24; font-size: 24rpx; }
.address-list { display: flex; flex-direction: column; gap: 16rpx; }
.address-card { padding: 24rpx; border: 2rpx solid transparent; transition: all 0.2s ease; }
.address-card.is-highlighted { border-color: rgba(238, 10, 36, 0.26); box-shadow: 0 12rpx 28rpx rgba(238, 10, 36, 0.16); }
.address-card__head { display: flex; align-items: center; justify-content: space-between; gap: 12rpx; }
.address-card__contact { font-size: 28rpx; font-weight: 800; color: #1f2329; }
.address-card__badge { padding: 6rpx 14rpx; border-radius: 999rpx; background: rgba(238, 10, 36, 0.12); color: #ee0a24; font-size: 22rpx; }
.address-card__detail { margin-top: 12rpx; font-size: 24rpx; color: #64748b; line-height: 1.6; }
.address-card__actions { margin-top: 18rpx; display: flex; flex-wrap: wrap; gap: 12rpx; }
.action-link { flex: 1 1 140rpx; min-width: 140rpx; padding: 14rpx 0; border-radius: 999rpx; background: rgba(15, 23, 42, 0.06); color: #1f2329; font-size: 24rpx; text-align: center; }
.action-link--danger { background: rgba(238, 10, 36, 0.12); color: #ee0a24; }
.empty-card { padding: 40rpx 28rpx; display: flex; flex-direction: column; align-items: center; gap: 16rpx; text-align: center; }
.empty-card__title { font-size: 32rpx; font-weight: 800; color: #1f2329; }
.empty-card__desc { font-size: 24rpx; color: #64748b; line-height: 1.6; }
</style>
