<template>
  <view>
    <view
      class="region-field"
      :class="{ 'is-placeholder': !displayValue, 'is-disabled': disabled, 'is-error': Boolean(errorMessage) }"
      data-testid="region-cascader-trigger"
      @tap="openPopup"
    >
      <text class="region-field__value">{{ displayValue || placeholder }}</text>
      <text class="region-field__arrow">></text>
    </view>
    <text v-if="errorMessage" class="region-field__error">{{ errorMessage }}</text>

    <AppPopup :show="popupVisible" position="bottom" round @update:show="popupVisible = $event">
      <view class="region-sheet">
        <view class="region-sheet__header">
          <view class="region-sheet__header-action" data-testid="region-cascader-cancel" @tap="closePopup">取消</view>
          <text class="region-sheet__title">{{ title }}</text>
          <view
            class="region-sheet__header-action region-sheet__header-action--primary"
            :class="{ 'is-disabled': loading }"
            data-testid="region-cascader-confirm"
            @tap="confirmSelection"
          >
            确认
          </view>
        </view>
        <view v-if="!loading && !loadError" class="region-search">
          <input
            v-model.trim="searchKeyword"
            class="region-search__input"
            maxlength="20"
            confirm-type="search"
            placeholder="搜索省/市/区"
          />
        </view>
        <view class="region-sheet__body">
          <view v-if="loading" class="region-sheet__status">地区数据加载中...</view>
          <view v-else-if="loadError" class="region-sheet__status">{{ loadError }}</view>
          <scroll-view v-else-if="searchKeyword" class="region-search-results" scroll-y>
            <view
              v-for="item in searchResults"
              :key="item.selection.district_code"
              class="region-search-results__item"
              @tap="selectSearchResult(item.selection)"
            >
              {{ item.label }}
            </view>
            <view v-if="!searchResults.length" class="region-sheet__status region-sheet__status--compact">未找到匹配地区</view>
          </scroll-view>
          <picker-view v-else class="region-picker" :value="pickerIndexes" indicator-style="height: 88rpx;" @change="handlePickerChange">
            <picker-view-column>
              <view v-for="item in provinceOptions" :key="item.code" class="region-picker__item">{{ item.name }}</view>
            </picker-view-column>
            <picker-view-column>
              <view v-for="item in cityOptions" :key="item.code" class="region-picker__item">{{ item.name }}</view>
            </picker-view-column>
            <picker-view-column>
              <view v-for="item in districtOptions" :key="item.code" class="region-picker__item">{{ item.name }}</view>
            </picker-view-column>
          </picker-view>
        </view>
      </view>
    </AppPopup>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { RegionNode, RegionSelection } from '../types';
import AppPopup from './vant/AppPopup.vue';
import { formatRegionDisplay, getRegionTree, resolveRegionSelection, searchRegionSelections } from '../utils/regions';

const props = withDefaults(
  defineProps<{
    modelValue?: Partial<RegionSelection> | null;
    placeholder?: string;
    title?: string;
    errorMessage?: string;
    disabled?: boolean;
  }>(),
  {
    modelValue: null,
    placeholder: '请选择省/市/区',
    title: '请选择所在地区',
    errorMessage: '',
    disabled: false,
  },
);

const emit = defineEmits<{
  (event: 'update:modelValue', value: RegionSelection | null): void;
}>();

const popupVisible = ref(false);
const loading = ref(false);
const loadError = ref('');
const regions = ref<RegionNode[]>([]);
const pickerIndexes = ref<[number, number, number]>([0, 0, 0]);
const searchKeyword = ref('');
const draftSelection = ref<RegionSelection | null>(null);

const displayValue = computed(() => formatRegionDisplay(props.modelValue));
const provinceOptions = computed(() => regions.value);
const cityOptions = computed(() => provinceOptions.value[pickerIndexes.value[0]]?.children || []);
const districtOptions = computed(() => cityOptions.value[pickerIndexes.value[1]]?.children || []);
const searchResults = computed(() => searchRegionSelections(regions.value, searchKeyword.value));

function normalizeIndexes(nextIndexes: number[]) {
  const provinceIndex = clampIndex(nextIndexes[0], provinceOptions.value.length);
  const cities = provinceOptions.value[provinceIndex]?.children || [];
  const cityIndex = clampIndex(nextIndexes[1], cities.length);
  const districts = cities[cityIndex]?.children || [];
  const districtIndex = clampIndex(nextIndexes[2], districts.length);
  return [provinceIndex, cityIndex, districtIndex] as [number, number, number];
}

function clampIndex(value: number | undefined, length: number) {
  if (!length) {
    return 0;
  }
  if (typeof value !== 'number' || Number.isNaN(value)) {
    return 0;
  }
  return Math.min(Math.max(value, 0), length - 1);
}

function getCurrentSelection() {
  const province = provinceOptions.value[pickerIndexes.value[0]];
  const city = cityOptions.value[pickerIndexes.value[1]];
  const district = districtOptions.value[pickerIndexes.value[2]];
  if (!province || !city || !district) {
    return null;
  }
  return {
    province_code: province.code,
    city_code: city.code,
    district_code: district.code,
    province: province.name,
    city: city.name,
    district: district.name,
  } satisfies RegionSelection;
}

function syncDraftSelection() {
  draftSelection.value = getCurrentSelection();
}

function syncPickerWithSelection(selection: RegionSelection) {
  const provinceIndex = provinceOptions.value.findIndex((item) => item.code === selection.province_code);
  const cities = provinceOptions.value[provinceIndex]?.children || [];
  const cityIndex = cities.findIndex((item) => item.code === selection.city_code);
  const districts = cities[cityIndex]?.children || [];
  const districtIndex = districts.findIndex((item) => item.code === selection.district_code);
  pickerIndexes.value = normalizeIndexes([provinceIndex, cityIndex, districtIndex]);
  draftSelection.value = selection;
}

function syncPickerWithModel() {
  if (!regions.value.length) {
    draftSelection.value = null;
    return;
  }
  const resolved = resolveRegionSelection(regions.value, props.modelValue);
  if (!resolved) {
    pickerIndexes.value = normalizeIndexes(pickerIndexes.value);
    syncDraftSelection();
    return;
  }
  syncPickerWithSelection(resolved);

  if (
    props.modelValue?.province_code !== resolved.province_code ||
    props.modelValue?.city_code !== resolved.city_code ||
    props.modelValue?.district_code !== resolved.district_code ||
    props.modelValue?.province !== resolved.province ||
    props.modelValue?.city !== resolved.city ||
    props.modelValue?.district !== resolved.district
  ) {
    emit('update:modelValue', resolved);
  }
}

async function ensureRegionsLoaded() {
  if (regions.value.length || loading.value) {
    return;
  }
  loading.value = true;
  loadError.value = '';
  try {
    regions.value = await getRegionTree();
    syncPickerWithModel();
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '地区数据加载失败';
  } finally {
    loading.value = false;
  }
}

function openPopup() {
  if (props.disabled) {
    return;
  }
  popupVisible.value = true;
  if (regions.value.length) {
    syncPickerWithModel();
  }
  void ensureRegionsLoaded();
}

function closePopup() {
  popupVisible.value = false;
  searchKeyword.value = '';
}

function handlePickerChange(event: { detail?: { value?: number[] } }) {
  pickerIndexes.value = normalizeIndexes(event.detail?.value || [0, 0, 0]);
  syncDraftSelection();
}

function confirmSelection() {
  if (loading.value) {
    return;
  }
  const selection = draftSelection.value || getCurrentSelection();
  if (!selection) {
    uni.showToast({ title: '请选择完整地区', icon: 'none' });
    return;
  }
  emit('update:modelValue', selection);
  closePopup();
}

function selectSearchResult(selection: RegionSelection) {
  syncPickerWithSelection(selection);
  searchKeyword.value = '';
}

watch(
  () => props.modelValue,
  () => {
    syncPickerWithModel();
  },
  { immediate: true, deep: true },
);
</script>

<style scoped lang="scss">
.region-field {
  min-height: 88rpx;
  padding: 0 24rpx;
  border-radius: 16rpx;
  background: #f7f8fa;
  border: 2rpx solid transparent;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16rpx;
  box-sizing: border-box;
}

.region-field.is-placeholder .region-field__value {
  color: #86909c;
}

.region-field.is-disabled {
  opacity: 0.7;
}

.region-field.is-error {
  border-color: rgba(238, 10, 36, 0.45);
}

.region-field__value {
  flex: 1;
  font-size: 28rpx;
  color: var(--yz-text);
  line-height: 1.5;
  padding: 24rpx 0;
}

.region-field__arrow {
  font-size: 26rpx;
  color: #86909c;
}

.region-field__error {
  display: block;
  margin-top: 10rpx;
  font-size: 22rpx;
  color: #ee0a24;
}

.region-sheet {
  background: #ffffff;
  padding: 20rpx 24rpx calc(24rpx + env(safe-area-inset-bottom));
  box-sizing: border-box;
  min-height: 60vh;
  max-height: 86vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.region-sheet__header {
  padding: 8rpx 0 20rpx;
  display: grid;
  grid-template-columns: 120rpx 1fr 120rpx;
  align-items: center;
  gap: 12rpx;
}

.region-sheet__title {
  text-align: center;
  font-size: 30rpx;
  font-weight: 700;
  color: #1f2329;
}

.region-sheet__header-action {
  min-height: 44rpx;
  font-size: 26rpx;
  color: #4e5969;
  display: flex;
  align-items: center;
}

.region-sheet__header-action--primary {
  justify-content: flex-end;
  color: #ee0a24;
  font-weight: 700;
}

.region-sheet__header-action--primary.is-disabled {
  opacity: 0.45;
}

.region-sheet__status {
  padding: 60rpx 0;
  text-align: center;
  font-size: 26rpx;
  color: #86909c;
}

.region-sheet__status--compact {
  padding: 40rpx 0;
}

.region-search {
  margin-bottom: 20rpx;
  flex-shrink: 0;
}

.region-sheet__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

.region-search__input {
  width: 100%;
  height: 80rpx;
  padding: 0 24rpx;
  border-radius: 999rpx;
  background: #f7f8fa;
  box-sizing: border-box;
  font-size: 26rpx;
  color: #1f2329;
}

.region-search-results {
  height: 38vh;
  min-height: 360rpx;
  max-height: 520rpx;
}

.region-search-results__item {
  padding: 22rpx 8rpx;
  border-bottom: 1rpx solid #f2f3f5;
  font-size: 26rpx;
  color: #1f2329;
  line-height: 1.6;
}

.region-picker {
  display: block;
  width: 100%;
  height: 42vh;
  min-height: 420rpx;
  max-height: 560rpx;
}

.region-picker__item {
  height: 88rpx;
  line-height: 88rpx;
  text-align: center;
  font-size: 28rpx;
  color: #1f2329;
}

</style>
