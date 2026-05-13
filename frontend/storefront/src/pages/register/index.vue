<!--
美化点：
1) 注册页：品牌渐变背景与卡片化表单，更干净有品质。
2) 输入框：浅灰底 + 聚焦红边；密码强度条更清晰。
3) 主按钮：胶囊圆角 + 点击缩放反馈，交互更顺滑。
-->
<template>
  <StorefrontPageShell title="注册" back-target="/user">
    <view class="yz-page yz-container register-page" data-testid="register-page">
      <view class="register-shell">
        <view class="register-hero">
          <view class="register-badge">新会员注册</view>
          <view class="register-title">创建你的商城账号</view>
          <view class="register-subtitle">填写用户名、邮箱与密码即可完成注册，注册成功后会自动登录。</view>
        </view>

        <view class="yz-card register-card">
        <view class="field-group">
          <view class="field-label">用户名</view>
          <input
            v-model.trim="form.username"
            class="field-input"
            maxlength="50"
            placeholder="3-50 位，支持字母、数字、下划线"
            data-testid="register-username-input"
          />
          <view v-if="errors.username" class="field-error">{{ errors.username }}</view>
        </view>

        <view class="field-group">
          <view class="field-label">邮箱</view>
          <input
            v-model.trim="form.email"
            class="field-input"
            placeholder="请输入常用邮箱"
            data-testid="register-email-input"
          />
          <view v-if="errors.email" class="field-error">{{ errors.email }}</view>
        </view>

        <view class="field-group">
          <view class="field-label">手机号</view>
          <input
            v-model.trim="form.phone"
            class="field-input"
            type="number"
            maxlength="11"
            placeholder="选填，便于后续收货与联系"
            data-testid="register-phone-input"
          />
          <view v-if="errors.phone" class="field-error">{{ errors.phone }}</view>
        </view>

        <view class="field-group">
          <view class="field-label">密码</view>
          <input
            v-model="form.password"
            class="field-input"
            password
            placeholder="至少 8 位，建议包含大小写字母、数字、符号"
            data-testid="register-password-input"
          />
          <view class="strength-row" data-testid="register-password-strength">
            <view class="strength-bar">
              <view class="strength-fill" :class="strengthTone" :style="{ width: `${strengthPercent}%` }"></view>
            </view>
            <text class="strength-text" :class="strengthTone">{{ strengthLabel }}</text>
          </view>
          <view class="strength-tips">
            <text v-for="tip in passwordChecklist" :key="tip.label" :class="['strength-tip', tip.ok ? 'ok' : '']">
              {{ tip.ok ? '已满足' : '待完善' }} · {{ tip.label }}
            </text>
          </view>
          <view v-if="errors.password" class="field-error">{{ errors.password }}</view>
        </view>

        <view class="field-group">
          <view class="field-label">确认密码</view>
          <input
            v-model="form.confirmPassword"
            class="field-input"
            password
            placeholder="请再次输入密码"
            data-testid="register-confirm-password-input"
          />
          <view v-if="errors.confirmPassword" class="field-error">{{ errors.confirmPassword }}</view>
        </view>

        <view v-if="submitError" class="submit-feedback is-error" data-testid="register-submit-error">{{ submitError }}</view>
        <view v-if="submitSuccess" class="submit-feedback is-success" data-testid="register-submit-success">{{ submitSuccess }}</view>

        <button class="yz-button-primary register-submit yz-tap" :loading="submitting" data-testid="register-submit" @click="submit">
          {{ submitting ? '注册中...' : '注册并登录' }}
        </button>

          <view class="register-footer">
            <text>已有账号？</text>
            <text class="register-link" data-testid="register-go-login" @tap="goLogin">返回登录</text>
          </view>
        </view>
      </view>
    </view>
  </StorefrontPageShell>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue';
import { onLoad } from '@dcloudio/uni-app';
import { useAuthStore } from '../../stores/auth';
import { openStorePath, sanitizeStoreRedirectPath } from '../../utils/navigation';

const authStore = useAuthStore();
const redirectUrl = ref('/pages/user/index');
const submitting = ref(false);
const submitError = ref('');
const submitSuccess = ref('');
const form = reactive({
  username: '',
  email: '',
  phone: '',
  password: '',
  confirmPassword: '',
});
const errors = reactive<Record<string, string>>({
  username: '',
  email: '',
  phone: '',
  password: '',
  confirmPassword: '',
});

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const usernamePattern = /^[A-Za-z0-9_]{3,50}$/;
const phonePattern = /^$|^1\d{10}$/;

onLoad((query) => {
  if (typeof query?.redirect === 'string' && query.redirect) {
    redirectUrl.value = sanitizeStoreRedirectPath(decodeURIComponent(query.redirect));
  }
});

const passwordChecklist = computed(() => {
  const value = form.password;
  return [
    { label: '至少 8 位', ok: value.length >= 8 },
    { label: '包含大写字母', ok: /[A-Z]/.test(value) },
    { label: '包含小写字母', ok: /[a-z]/.test(value) },
    { label: '包含数字', ok: /\d/.test(value) },
    { label: '包含符号', ok: /[^A-Za-z0-9]/.test(value) },
  ];
});

const strengthScore = computed(() => passwordChecklist.value.filter((item) => item.ok).length);
const strengthPercent = computed(() => (strengthScore.value / passwordChecklist.value.length) * 100);
const strengthLabel = computed(() => {
  if (!form.password) return '未设置';
  if (strengthScore.value <= 2) return '弱';
  if (strengthScore.value <= 4) return '中';
  return '强';
});
const strengthTone = computed(() => {
  if (!form.password || strengthScore.value <= 2) return 'weak';
  if (strengthScore.value <= 4) return 'medium';
  return 'strong';
});

function clearErrors() {
  Object.keys(errors).forEach((key) => {
    errors[key] = '';
  });
  submitError.value = '';
}

function validateForm() {
  clearErrors();
  let valid = true;
  if (!usernamePattern.test(form.username)) {
    errors.username = '用户名需为 3-50 位字母、数字或下划线';
    valid = false;
  }
  if (!emailPattern.test(form.email)) {
    errors.email = '请输入正确的邮箱格式';
    valid = false;
  }
  if (!phonePattern.test(form.phone)) {
    errors.phone = '手机号需为 11 位中国大陆手机号';
    valid = false;
  }
  if (form.password.length < 8) {
    errors.password = '密码至少需要 8 位';
    valid = false;
  } else if (strengthScore.value <= 2) {
    errors.password = '密码强度偏弱，请补充大小写字母、数字或符号';
    valid = false;
  }
  if (!form.confirmPassword) {
    errors.confirmPassword = '请再次输入密码';
    valid = false;
  } else if (form.password !== form.confirmPassword) {
    errors.confirmPassword = '两次输入的密码不一致';
    valid = false;
  }
  return valid;
}

function completeRegister() {
  submitSuccess.value = '注册成功，正在进入商城...';
  uni.showToast({ title: '注册成功', icon: 'none' });
  openStorePath(redirectUrl.value, { replace: true });
}

function goLogin() {
  const redirect = encodeURIComponent(redirectUrl.value);
  uni.redirectTo({ url: `/pages/login/index?redirect=${redirect}` });
}

async function submit() {
  if (submitting.value) {
    return;
  }
  if (!validateForm()) {
    submitError.value = '请先修正表单中的错误后再提交';
    return;
  }
  try {
    submitting.value = true;
    submitError.value = '';
    submitSuccess.value = '';
    await authStore.registerAccount({
      username: form.username,
      email: form.email,
      phone: form.phone || undefined,
      password: form.password,
    });
    completeRegister();
  } catch (error) {
    submitError.value = error instanceof Error ? error.message : '注册失败，请稍后重试';
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped lang="scss">
.register-page {
  min-height: 100vh;
  padding: 40rpx 24rpx calc(48rpx + env(safe-area-inset-bottom));
  background:
    radial-gradient(circle at top left, rgba(238, 10, 36, 0.16), transparent 36%),
    linear-gradient(180deg, #fff6f5 0%, #f7f8fa 48%, #f7f8fa 100%);
}
.register-shell {
  width: min(100%, 760rpx);
  margin: 0 auto;
}
.register-hero {
  padding: 20rpx 8rpx 24rpx;
}
.register-badge {
  display: inline-flex;
  align-items: center;
  padding: 10rpx 18rpx;
  border-radius: 999rpx;
  background: rgba(238, 10, 36, 0.08);
  color: #c51f1a;
  font-size: 22rpx;
  font-weight: 600;
}
.register-title {
  margin-top: 24rpx;
  font-size: 48rpx;
  line-height: 1.2;
  font-weight: 700;
  color: #1f2329;
}
.register-subtitle {
  margin-top: 14rpx;
  color: #666;
  font-size: 26rpx;
  line-height: 1.6;
}
.register-card {
  padding: 30rpx 28rpx;
  border-radius: 32rpx;
}
.field-group + .field-group {
  margin-top: 24rpx;
}
.field-label {
  margin-bottom: 12rpx;
  color: #1f2329;
  font-size: 26rpx;
  font-weight: 600;
}
.field-input {
  height: 92rpx;
  padding: 0 24rpx;
  border-radius: 22rpx;
  background: #f7f8fa;
  color: #1f2329;
  font-size: 28rpx;
  border: 2rpx solid transparent;
}
.field-input:focus {
  border-color: rgba(238, 10, 36, 0.6);
  background: #ffffff;
}
.field-error {
  margin-top: 10rpx;
  color: #d4380d;
  font-size: 22rpx;
  line-height: 1.5;
}
.strength-row {
  display: flex;
  align-items: center;
  gap: 18rpx;
  margin-top: 14rpx;
}
.strength-bar {
  flex: 1;
  height: 12rpx;
  border-radius: 999rpx;
  overflow: hidden;
  background: #f0f0f0;
}
.strength-fill {
  height: 100%;
  border-radius: inherit;
  transition: width 0.2s ease;
}
.strength-fill.weak,
.strength-text.weak {
  color: #fa541c;
  background-color: #fa541c;
}
.strength-fill.medium,
.strength-text.medium {
  color: #faad14;
  background-color: #faad14;
}
.strength-fill.strong,
.strength-text.strong {
  color: #52c41a;
  background-color: #52c41a;
}
.strength-text {
  min-width: 64rpx;
  font-size: 22rpx;
  font-weight: 700;
  text-align: right;
  background: transparent;
}
.strength-tips {
  display: grid;
  gap: 8rpx;
  margin-top: 14rpx;
}
.strength-tip {
  color: #8c8c8c;
  font-size: 22rpx;
}
.strength-tip.ok {
  color: #389e0d;
}
.submit-feedback {
  margin-top: 22rpx;
  padding: 18rpx 20rpx;
  border-radius: 20rpx;
  font-size: 24rpx;
  line-height: 1.6;
}
.submit-feedback.is-error {
  background: #fff2f0;
  color: #cf1322;
}
.submit-feedback.is-success {
  background: #f6ffed;
  color: #389e0d;
}
.register-submit {
  margin-top: 28rpx;
  border: 0;
}
.register-footer {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8rpx;
  margin-top: 24rpx;
  color: #666;
  font-size: 24rpx;
}
.register-link {
  color: #ee0a24;
  font-weight: 700;
}
@media screen and (min-width: 768px) {
  .register-page {
    display: flex;
    align-items: center;
    justify-content: center;
  }
}
</style>
