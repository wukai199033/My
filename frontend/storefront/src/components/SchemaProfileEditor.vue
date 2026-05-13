<template>
  <view class="schema-profile-editor" :style="nodeStyle" data-testid="schema-profile-editor">
    <view class="yz-card profile-card">
      <view class="section-title">头像</view>
      <view class="avatar-row">
        <image v-if="previewAvatar" class="avatar" :src="previewAvatar" mode="aspectFill"></image>
        <view v-else class="avatar avatar-fallback">{{ initials }}</view>
        <view class="yz-button-secondary avatar-button" data-testid="profile-avatar-upload" @tap="chooseAvatar">{{ avatarLoading ? '上传中...' : '更换头像' }}</view>
      </view>

      <view class="section-title">昵称</view>
      <input v-model.trim="nickname" class="field-input" data-testid="profile-nickname-input" maxlength="20" placeholder="请输入 2-20 个字符昵称" />

      <view class="section-title">手机号</view>
      <input v-model.trim="phone" class="field-input" data-testid="profile-phone-input" maxlength="11" type="number" placeholder="请输入 11 位手机号" />

      <view class="yz-button-primary save-button" data-testid="profile-save-button" @tap="saveProfile">{{ saving ? '保存中...' : saveText }}</view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import type { BackendPageNode } from '../types';
import { useAuthStore } from '../stores/auth';
import { normalizeAssetUrl } from '../utils/http';
import { storefrontApi } from '../api';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const authStore = useAuthStore();
const nickname = ref('');
const phone = ref('');
const previewAvatar = ref('');
const avatarLoading = ref(false);
const saving = ref(false);
const blockedWords = ['admin', '客服', '官方', 'test'];
const saveText = computed(() => String(props.node.props.saveText || '保存资料'));
const initials = computed(() => (authStore.profile?.username || 'G').slice(0, 1).toUpperCase());

function resetForm() {
  nickname.value = authStore.profile?.username || '';
  phone.value = authStore.profile?.phone || '';
  previewAvatar.value = normalizeAssetUrl(authStore.profile?.avatar_url || null) || '';
}

function validateNickname(value: string) {
  if (value.length < 2 || value.length > 20) {
    throw new Error('昵称需为 2-20 个字符');
  }
  if (blockedWords.some((word) => value.includes(word))) {
    throw new Error('昵称包含敏感词，请重新输入');
  }
}

function validatePhone(value: string) {
  if (!/^\d{11}$/.test(value)) {
    throw new Error('手机号需为 11 位数字');
  }
}

async function chooseAvatar() {
  if (avatarLoading.value) return;
  const previousAvatar = previewAvatar.value;
  try {
    const result = await uni.chooseImage({ count: 1, sizeType: ['compressed'], sourceType: ['album', 'camera'] });
    const tempFiles = Array.isArray(result.tempFiles) ? result.tempFiles : [];
    const file = tempFiles[0];
    const filePath = result.tempFilePaths?.[0];
    if (!file || !filePath) return;
    const mimeType = 'type' in file && typeof file.type === 'string' ? file.type : (filePath.toLowerCase().endsWith('.png') ? 'image/png' : 'image/jpeg');
    if (!['image/jpeg', 'image/png'].includes(mimeType)) {
      throw new Error('仅支持 JPEG/PNG 图片');
    }
    if ((file.size || 0) > 2 * 1024 * 1024) {
      throw new Error('头像大小不能超过 2 MB');
    }
    avatarLoading.value = true;
    previewAvatar.value = filePath;
    const payload = await storefrontApi.uploadAvatar(filePath);
    if (!payload.avatar_url) {
      throw new Error('头像上传失败');
    }
    await authStore.fetchProfile();
    previewAvatar.value = normalizeAssetUrl(authStore.profile?.avatar_url || null) || '';
    uni.showToast({ title: '头像已更新', icon: 'none' });
  } catch (error) {
    previewAvatar.value = previousAvatar;
    uni.showToast({ title: error instanceof Error ? error.message : '头像上传失败', icon: 'none' });
  } finally {
    avatarLoading.value = false;
  }
}

async function saveProfile() {
  if (saving.value) return;
  try {
    validateNickname(nickname.value);
    validatePhone(phone.value);
    saving.value = true;
    await authStore.updateProfile({ username: nickname.value, phone: phone.value });
    uni.showToast({ title: '资料已保存', icon: 'none' });
  } catch (error) {
    resetForm();
    uni.showToast({ title: error instanceof Error ? error.message : '资料保存失败', icon: 'none' });
  } finally {
    saving.value = false;
  }
}

onMounted(() => {
  resetForm();
});

onShow(() => {
  resetForm();
});
</script>

<style scoped lang="scss">
.schema-profile-editor { display: flex; flex-direction: column; gap: 20rpx; }
.profile-card { padding: 28rpx; }
.section-title { margin-top: 24rpx; margin-bottom: 12rpx; font-size: 26rpx; font-weight: 900; color: #1f2329; }
.section-title:first-child { margin-top: 0; }
.avatar-row { display: flex; align-items: center; gap: 20rpx; }
.avatar { width: 120rpx; height: 120rpx; border-radius: 50%; background: #f5f5f5; box-shadow: 0 10rpx 26rpx rgba(0, 0, 0, 0.12); }
.avatar-fallback { display: flex; align-items: center; justify-content: center; background: #ee0a24; color: #fff; font-size: 42rpx; font-weight: 700; }
.avatar-button { min-width: 180rpx; text-align: center; }
.field-input { height: 88rpx; border-radius: 16rpx; background: #f7f8fa; padding: 0 24rpx; font-size: 28rpx; color: #1f2329; border: 2rpx solid transparent; }
.field-input:focus { border-color: rgba(238, 10, 36, 0.6); background: #ffffff; }
.save-button { margin-top: 32rpx; }
</style>
