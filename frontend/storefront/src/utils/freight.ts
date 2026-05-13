import { storefrontApi } from '../api';
import type { FreightTemplate, UserAddress } from '../types';

export const SELECTED_ADDRESS_STORAGE_KEY = 'storefront-selected-address-id';

export type FreightCalculableItem = {
  product_id: number;
  quantity: number;
  freight_template_id?: number | null;
  weight?: string | number | null;
};

export type FreightCalculationSummary = {
  amount: number;
  freeShipping: boolean;
  templateIds: number[];
  missingTemplateIds: number[];
};

let freightTemplateCache: FreightTemplate[] = [];
let freightTemplatePromise: Promise<FreightTemplate[]> | null = null;

function normalizeAmount(value?: string | number | null) {
  return Number(Number(value || 0).toFixed(2));
}

export async function ensureFreightTemplatesLoaded(force = false) {
  if (!force && freightTemplateCache.length) {
    return freightTemplateCache;
  }
  if (!freightTemplatePromise) {
    freightTemplatePromise = storefrontApi
      .listFreightTemplates({ page: 1, page_size: 200, sort_by: 'id', sort_order: 'desc' })
      .then((response) => {
        freightTemplateCache = response.items || [];
        return freightTemplateCache;
      })
      .finally(() => {
        freightTemplatePromise = null;
      });
  }
  return freightTemplatePromise;
}

export function consumeSelectedAddressId() {
  const rawValue = uni.getStorageSync(SELECTED_ADDRESS_STORAGE_KEY);
  if (!rawValue) {
    return null;
  }
  uni.removeStorageSync(SELECTED_ADDRESS_STORAGE_KEY);
  const addressId = Number(rawValue);
  return Number.isFinite(addressId) ? addressId : null;
}

export function persistSelectedAddressId(addressId: number) {
  uni.setStorageSync(SELECTED_ADDRESS_STORAGE_KEY, String(addressId));
}

export function pickAddress(addresses: UserAddress[], selectedAddressId?: number | null) {
  if (selectedAddressId) {
    const selectedAddress = addresses.find((item) => item.id === selectedAddressId);
    if (selectedAddress) {
      return selectedAddress;
    }
  }
  return addresses.find((item) => item.is_default) || addresses[0] || null;
}

export function formatAddressSummary(address?: UserAddress | null) {
  if (!address) {
    return '请选择收货地址';
  }
  return `${address.contact} ${address.phone} ${address.province}${address.city}${address.district}${address.detail}`;
}

export async function calculateGroupedFreight(items: FreightCalculableItem[], address?: UserAddress | null): Promise<FreightCalculationSummary> {
  if (!address) {
    return {
      amount: 0,
      freeShipping: false,
      templateIds: [],
      missingTemplateIds: [],
    };
  }
  const templates = await ensureFreightTemplatesLoaded();
  const templateMap = new Map(templates.map((item) => [item.id, item]));
  const missingTemplateIds = new Set<number>();
  const groups = new Map<number, Array<{ product_id: number; quantity: number; weight?: number }>>();

  items.forEach((item) => {
    const templateId = Number(item.freight_template_id || 0);
    if (!templateId) {
      return;
    }
    if (!templateMap.has(templateId)) {
      missingTemplateIds.add(templateId);
      return;
    }
    const group = groups.get(templateId) || [];
    group.push({
      product_id: item.product_id,
      quantity: item.quantity,
      weight: item.weight === undefined || item.weight === null ? undefined : Number(item.weight),
    });
    groups.set(templateId, group);
  });

  if (!groups.size) {
    return {
      amount: 0,
      freeShipping: true,
      templateIds: [],
      missingTemplateIds: Array.from(missingTemplateIds),
    };
  }

  const results = await Promise.all(
    Array.from(groups.entries()).map(async ([templateId, templateItems]) =>
      storefrontApi.calculateFreight({
        template_id: templateId,
        region: {
          province: address.province || '',
          city: address.city || undefined,
          district: address.district || undefined,
        },
        items: templateItems,
      }),
    ),
  );

  const totalAmount = results.reduce((sum, item) => sum + normalizeAmount(item.freight), 0);
  return {
    amount: normalizeAmount(totalAmount),
    freeShipping: totalAmount <= 0,
    templateIds: Array.from(groups.keys()),
    missingTemplateIds: Array.from(missingTemplateIds),
  };
}
