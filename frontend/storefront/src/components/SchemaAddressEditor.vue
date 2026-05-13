<template>
  <view class="schema-address-editor" :style="nodeStyle" data-testid="schema-address-editor">
    <view class="yz-card form-card">
      <view class="field-group">
        <view class="field-label">收货人</view>
        <input
          v-model.trim="form.contact"
          class="field-input"
          data-testid="address-contact-input"
          maxlength="100"
          placeholder="请输入收货人姓名"
        />
      </view>

      <view class="field-group">
        <view class="field-label">手机号</view>
        <input
          v-model.trim="form.phone"
          class="field-input"
          data-testid="address-phone-input"
          maxlength="11"
          type="number"
          placeholder="请输入 11 位手机号"
        />
      </view>

      <view class="field-group">
        <view class="field-label">所在地区</view>
        <RegionCascader v-model="regionSelection" :error-message="regionError" />
      </view>

      <view class="field-group">
        <view class="field-label">详细地址</view>
        <textarea
          v-model.trim="form.detail"
          class="field-area"
          data-testid="address-detail-input"
          maxlength="255"
          placeholder="不少于 5 个字"
        ></textarea>
      </view>

      <label class="default-row">
        <AppCheckbox
          :model-value="form.is_default"
          data-testid="address-default-toggle"
          @update:model-value="form.is_default = $event"
        ></AppCheckbox>
        <text>设为默认地址</text>
      </label>

      <view class="yz-button-primary submit-button" data-testid="address-save-button" @tap="submit">
        {{ saving ? '保存中...' : submitText }}
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import type { StyleValue } from 'vue';
import { onShow } from '@dcloudio/uni-app';
import AppCheckbox from './vant/AppCheckbox.vue';
import RegionCascader from './RegionCascader.vue';
import type { BackendPageNode, RegionSelection, UserAddressPayload } from '../types';
import { useAddressStore } from '../stores/address';
import { consumeAddressReturnPath } from '../utils/addressReturn';
import { persistSelectedAddressId } from '../utils/freight';
import { ensureAuthenticated } from '../utils/http';
import { getRegionTree, resolveRegionSelection } from '../utils/regions';

const props = defineProps<{ node: BackendPageNode }>();
const nodeStyle = computed<StyleValue>(() => props.node.style as StyleValue);
const addressStore = useAddressStore();
const addressId = ref<number | undefined>();
const saving = ref(false);
const regionError = ref('');
const submitText = computed(() => String(props.node.props.submitText || (isEditMode.value ? '保存修改' : '新增地址')));
const form = reactive<UserAddressPayload>({
  contact: '',
  phone: '',
  province_code: '',
  city_code: '',
  district_code: '',
  province: '',
  city: '',
  district: '',
  detail: '',
  is_default: false,
});

const regionSelection = computed<RegionSelection | null>({
  get() {
    if (!form.province && !form.city && !form.district && !form.district_code) {
      return null;
    }
    return {
      province_code: form.province_code,
      city_code: form.city_code,
      district_code: form.district_code,
      province: form.province,
      city: form.city,
      district: form.district,
    };
  },
  set(value) {
    form.province_code = value?.province_code || '';
    form.city_code = value?.city_code || '';
    form.district_code = value?.district_code || '';
    form.province = value?.province || '';
    form.city = value?.city || '';
    form.district = value?.district || '';
    regionError.value = value ? '' : regionError.value;
  },
});
const isEditMode = computed(() => Boolean(addressId.value));

function currentPageOptions() {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1] as { options?: Record<string, string | undefined> } | undefined;
  return current?.options || {};
}

function fillForm() {
  const current = addressStore.items.find((item) => item.id === addressId.value);
  if (!current) return;
  form.contact = current.contact;
  form.phone = current.phone;
  form.province_code = current.province_code || '';
  form.city_code = current.city_code || '';
  form.district_code = current.district_code || '';
  form.province = current.province || '';
  form.city = current.city || '';
  form.district = current.district || '';
  form.detail = current.detail;
  form.is_default = current.is_default;
}

async function hydrateLegacyRegionCodes() {
  if (form.province_code && form.city_code && form.district_code) return;
  if (!form.province || !form.city || !form.district) return;
  const regions = await getRegionTree();
  const resolved = resolveRegionSelection(regions, { province: form.province, city: form.city, district: form.district });
  if (!resolved) return;
  regionSelection.value = resolved;
}

function validateForm() {
  if (form.contact.trim().length < 2) {
    throw new Error('收货人至少 2 个字符');
  }
  if (!/^\d{11}$/.test(form.phone)) {
    throw new Error('手机号需为 11 位数字');
  }
  if (!form.province_code || !form.city_code || !form.district_code || !form.province.trim() || !form.city.trim() || !form.district.trim()) {
    regionError.value = '请选择完整地区';
    throw new Error('请选择完整地区');
  }
  regionError.value = '';
  if (form.detail.trim().length < 5) {
    throw new Error('详细地址不少于 5 个字');
  }
}

async function submit() {
  if (!ensureAuthenticated()) return;
  if (saving.value) return;
  try {
    validateForm();
    saving.value = true;
    const savedAddress = await addressStore.saveAddress({ ...form }, addressId.value);
    uni.showToast({ title: '地址已保存', icon: 'none' });
    setTimeout(() => {
      const returnPath = consumeAddressReturnPath();
      if (returnPath) {
        persistSelectedAddressId(savedAddress.id);
        uni.redirectTo({ url: returnPath });
        return;
      }
      if (getCurrentPages().length > 1) {
        uni.navigateBack({ delta: 1 });
        return;
      }
      uni.redirectTo({ url: '/pages/user/address/index' });
    }, 150);
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '地址保存失败', icon: 'none' });
  } finally {
    saving.value = false;
  }
}

async function bootstrap() {
  if (!ensureAuthenticated()) return;
  addressId.value = currentPageOptions().id ? Number(currentPageOptions().id) : undefined;
  if (!addressStore.items.length) {
    await addressStore.fetchAddresses();
  }
  fillForm();
  await hydrateLegacyRegionCodes();
}

onMounted(() => {
  void bootstrap();
});

onShow(() => {
  void bootstrap();
});
</script>

<style scoped lang="scss">
.schema-address-editor { display: flex; flex-direction: column; gap: 20rpx; }
.form-card { padding: 28rpx; }
.field-group + .field-group { margin-top: 24rpx; }
.field-label { margin-bottom: 12rpx; font-size: 26rpx; font-weight: 900; color: #1f2329; }
.field-input { display: block; width: 100%; height: 88rpx; padding: 0 24rpx; border-radius: 16rpx; background: #f7f8fa; font-size: 28rpx; color: #1f2329; box-sizing: border-box; border: 2rpx solid transparent; }
.field-input:focus { border-color: rgba(238, 10, 36, 0.6); background: #ffffff; }
.field-area { display: block; width: 100%; min-height: 180rpx; padding: 24rpx; border-radius: 16rpx; background: #f7f8fa; font-size: 28rpx; color: #1f2329; box-sizing: border-box; border: 2rpx solid transparent; }
.field-area:focus { border-color: rgba(238, 10, 36, 0.6); background: #ffffff; }
.default-row { display: flex; align-items: center; gap: 12rpx; margin-top: 24rpx; font-size: 26rpx; color: #1f2329; }
.submit-button { margin-top: 32rpx; }
</style>
