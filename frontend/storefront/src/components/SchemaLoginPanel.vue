<template>
  <view class="schema-login-panel" :style="nodeStyle" data-testid="schema-login-panel">
    <view class="login-panel__hero">
      <view v-if="badgeText" class="login-panel__badge">{{ badgeText }}</view>
      <view class="login-panel__title">{{ titleText }}</view>
      <view class="login-panel__subtitle">{{ subtitleText }}</view>
    </view>

    <view class="yz-card login-panel__card">
      <input
        v-model.trim="identifier"
        class="login-panel__input"
        :placeholder="identifierPlaceholder"
        placeholder-style="color:#b8bcc5;"
        type="text"
        confirm-type="next"
        data-testid="login-panel-identifier"
      />
      <input
        v-model="password"
        class="login-panel__input"
        :placeholder="passwordPlaceholder"
        placeholder-style="color:#b8bcc5;"
        password
        confirm-type="done"
        data-testid="login-panel-password"
      />
      <view class="login-panel__tip">{{ tipText }}</view>

      <view class="login-panel__agreement">
        <view class="login-panel__checkbox" :class="{ 'is-checked': agreementAccepted }" @tap="toggleAgreement">
          <text v-if="agreementAccepted" class="login-panel__checkbox-icon">✓</text>
        </view>
        <view class="login-panel__agreement-text">
          <text @tap="toggleAgreement">我已阅读并同意</text>
          <text class="login-panel__agreement-link" @tap.stop="openLegalDocument('userAgreement')">《{{ legalDocuments.userAgreement.title }}》</text>
          <text class="login-panel__agreement-link" @tap.stop="openLegalDocument('privacyPolicy')">《{{ legalDocuments.privacyPolicy.title }}》</text>
          <text>及</text>
          <text class="login-panel__agreement-link" @tap.stop="openLegalDocument('platformServiceTerms')">《{{ legalDocuments.platformServiceTerms.title }}》</text>
        </view>
      </view>

      <button class="yz-button-primary login-panel__submit yz-tap" :loading="submitting" data-testid="login-panel-submit" @click="submit">
        {{ submitting ? loadingText : submitText }}
      </button>

      <view class="login-panel__footer">
        <text>{{ footerPrefix }}</text>
        <text class="login-panel__link" data-testid="login-panel-register" @tap="goRegister">{{ footerActionText }}</text>
      </view>
    </view>

    </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { StyleValue } from 'vue';
import { useAuthStore } from '../stores/auth';
import { useSiteStore } from '../stores/site';
import { openStorePath, sanitizeStoreRedirectPath } from '../utils/navigation';
import type { BackendPageNode, SiteLegalDocuments } from '../types';

const props = defineProps<{ node: BackendPageNode }>();
const authStore = useAuthStore();
const siteStore = useSiteStore();
const identifier = ref('');
const password = ref('');
const submitting = ref(false);
const agreementAccepted = ref(false);
type LegalDocumentKey = keyof SiteLegalDocuments;

const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const titleText = computed(() => String(props.node.props.title || '欢迎登录商城'));
const subtitleText = computed(() => String(props.node.props.subtitle || '登录后即可同步订单、购物车、优惠券与会员资料。'));
const badgeText = computed(() => String(props.node.props.badgeText || '会员中心'));
const tipText = computed(() => String(props.node.props.tipText || '支持用户名或邮箱登录，认证成功后自动返回上一业务页。'));
const submitText = computed(() => String(props.node.props.submitText || '立即登录'));
const loadingText = computed(() => String(props.node.props.loadingText || '登录中...'));
const footerPrefix = computed(() => String(props.node.props.footerPrefix || '还没有账号？'));
const footerActionText = computed(() => String(props.node.props.footerActionText || '去注册'));
const identifierPlaceholder = computed(() => String(props.node.props.identifierPlaceholder || '请输入用户名或邮箱'));
const passwordPlaceholder = computed(() => String(props.node.props.passwordPlaceholder || '请输入密码'));
const legalDocuments = computed<SiteLegalDocuments>(() => siteStore.settings.legal_documents);
onMounted(() => {
  void siteStore.ensureLoaded(true);
});

function resolveRedirectPath() {
  const pages = getCurrentPages();
  const currentPage = pages[pages.length - 1] as { options?: Record<string, unknown> } | undefined;
  const routeRedirect = currentPage?.options?.redirect;
  if (typeof routeRedirect === 'string' && routeRedirect) {
    return sanitizeStoreRedirectPath(decodeURIComponent(routeRedirect));
  }
  return sanitizeStoreRedirectPath(String(props.node.props.redirectPath || '/pages/user/index'));
}

const redirectPath = computed(() => resolveRedirectPath());
const registerPath = computed(() => String(props.node.props.registerPath || '/pages/register/index'));

function finishLogin() {
  uni.showToast({ title: '登录成功', icon: 'none' });
  openStorePath(redirectPath.value, { replace: true });
}

function goRegister() {
  const redirect = encodeURIComponent(redirectPath.value);
  uni.navigateTo({ url: `${registerPath.value}${registerPath.value.includes('?') ? '&' : '?'}redirect=${redirect}` });
}

function toggleAgreement() {
  agreementAccepted.value = !agreementAccepted.value;
}

function openLegalDocument(key: LegalDocumentKey) {
  uni.navigateTo({ url: `/pages/legal/document?key=${key}` });
}

async function submit() {
  if (submitting.value) {
    return;
  }
  try {
    submitting.value = true;
    if (!identifier.value.trim()) {
      uni.showToast({ title: '请输入用户名或邮箱', icon: 'none' });
      return;
    }
    if (!password.value) {
      uni.showToast({ title: '请输入密码', icon: 'none' });
      return;
    }
    if (!agreementAccepted.value) {
      uni.showToast({ title: '请先勾选并阅读协议', icon: 'none' });
      return;
    }
    await authStore.loginWithCredentials(identifier.value.trim(), password.value);
    finishLogin();
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '登录失败', icon: 'none' });
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped lang="scss">
.schema-login-panel {
  min-height: 100vh;
  padding: 40rpx 24rpx calc(48rpx + env(safe-area-inset-bottom));
  background:
    radial-gradient(circle at top right, rgba(255, 122, 122, 0.18), transparent 38%),
    linear-gradient(180deg, #fff7f5 0%, #f7f8fa 46%, #f7f8fa 100%);
}

.login-panel__hero {
  width: min(100%, 720rpx);
  margin: 0 auto;
  padding: 24rpx 8rpx 28rpx;
}

.login-panel__badge {
  display: inline-flex;
  align-items: center;
  padding: 10rpx 18rpx;
  border-radius: 999rpx;
  background: rgba(238, 10, 36, 0.1);
  color: #c51f1a;
  font-size: 22rpx;
  font-weight: 600;
}

.login-panel__title {
  margin-top: 24rpx;
  font-size: 48rpx;
  line-height: 1.2;
  font-weight: 700;
  color: #1f2329;
}

.login-panel__subtitle {
  margin-top: 14rpx;
  color: #666;
  font-size: 26rpx;
  line-height: 1.6;
}

.login-panel__card {
  width: min(100%, 720rpx);
  margin: 0 auto;
  padding: 32rpx 28rpx;
  border-radius: 32rpx;
}

.login-panel__input {
  display: block;
  width: 100%;
  box-sizing: border-box;
  height: 92rpx;
  margin-top: 18rpx;
  padding: 0 24rpx;
  border-radius: 22rpx;
  background: #f7f8fa;
  color: #1f2329;
  font-size: 28rpx;
  line-height: 92rpx;
  border: 2rpx solid #e5e7eb;
}

.login-panel__input:focus {
  border-color: rgba(238, 10, 36, 0.6);
  background: #ffffff;
}

.login-panel__tip {
  margin-top: 16rpx;
  color: #8c8c8c;
  font-size: 22rpx;
  line-height: 1.6;
}

.login-panel__agreement {
  display: flex;
  align-items: flex-start;
  gap: 16rpx;
  margin-top: 20rpx;
}

.login-panel__checkbox {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32rpx;
  height: 32rpx;
  margin-top: 4rpx;
  border: 2rpx solid #c9ced6;
  border-radius: 8rpx;
  background: #ffffff;
  flex-shrink: 0;
}

.login-panel__checkbox.is-checked {
  border-color: #ee0a24;
  background: #ee0a24;
}

.login-panel__checkbox-icon {
  color: #ffffff;
  font-size: 20rpx;
  line-height: 1;
  font-weight: 700;
}

.login-panel__agreement-text {
  color: #8c8c8c;
  font-size: 22rpx;
  line-height: 1.7;
  flex: 1;
  flex-wrap: wrap;
}

.login-panel__agreement-link {
  color: #ee0a24;
}

.login-panel__submit {
  margin-top: 28rpx;
  border: 0;
}

.login-panel__footer {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8rpx;
  margin-top: 24rpx;
  color: #666;
  font-size: 24rpx;
}

.login-panel__link {
  color: #ee0a24;
  font-weight: 700;
}

@media screen and (min-width: 768px) {
  .schema-login-panel {
    display: flex;
    flex-direction: column;
    justify-content: center;
  }
}
</style>
