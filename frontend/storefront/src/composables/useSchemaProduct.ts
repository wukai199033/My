import { computed, reactive, ref } from 'vue';
import { storefrontApi } from '../api';
import { resolveCached } from './dynamicData';
import { resolveCurrentProductId } from './schemaRuntime';
import { useProductActions } from './useProductActions';
import type { Product, ProductSku } from '../types';

type ProductContextState = {
  product: Product | null;
  loading: boolean;
  error: string;
  specSelection: Record<string, string>;
};

const contextStore = new Map<string, ProductContextState>();

function createState(): ProductContextState {
  return reactive({
    product: null,
    loading: false,
    error: '',
    specSelection: {},
  }) as ProductContextState;
}

export function useSchemaProduct(nodeProps: Record<string, unknown>) {
  const { loading: actionLoading, addSelectedToCart, buyNow: proceedToCart } = useProductActions();
  const resolvedProductId = computed(() => {
    const explicitProductId = Number(nodeProps.productId || 0) || null;
    return nodeProps.productSource === 'fixed' ? explicitProductId : resolveCurrentProductId(explicitProductId);
  });
  const state = computed(() => {
    const contextKey = `${nodeProps.productSource || 'current'}:${resolvedProductId.value || 'unknown'}`;
    const existing = contextStore.get(contextKey) || createState();
    contextStore.set(contextKey, existing);
    return existing;
  });

  const selectedSku = computed<ProductSku | undefined>(() => {
    if (!state.value.product?.skus?.length) {
      return undefined;
    }
    return (
      state.value.product.skus.find((sku) => sku.specs.every((item) => state.value.specSelection[item.spec_name] === item.spec_value)) ||
      state.value.product.skus.find((sku) => sku.is_default) ||
      state.value.product.skus[0]
    );
  });

  async function loadProduct(force = false) {
    if (!resolvedProductId.value) {
      state.value.product = null;
      state.value.error = '未找到当前商品上下文';
      state.value.loading = false;
      return;
    }
    state.value.loading = true;
    state.value.error = '';
    try {
      state.value.product = await resolveCached(`schema-product:${resolvedProductId.value}`, () => storefrontApi.getProduct(resolvedProductId.value as number), { force });
      state.value.product.specs?.forEach((spec) => {
        if (!state.value.specSelection[spec.name] && spec.values[0]) {
          state.value.specSelection[spec.name] = spec.values[0].value;
        }
      });
    } catch (error) {
      state.value.error = error instanceof Error ? error.message : '商品加载失败';
      state.value.product = null;
    } finally {
      state.value.loading = false;
    }
  }

  function selectSpec(specName: string, value: string) {
    state.value.specSelection[specName] = value;
  }

  async function addToCart(quantity = 1) {
    return addSelectedToCart({
      product: state.value.product,
      sku: selectedSku.value,
      quantity,
      missingSkuMessage: '请选择可用规格',
    });
  }

  async function buyNow(quantity = 1) {
    return proceedToCart({
      product: state.value.product,
      sku: selectedSku.value,
      quantity,
      missingSkuMessage: '请选择可用规格',
    });
  }

  return {
    resolvedProductId,
    product: computed(() => state.value.product),
    loading: computed(() => state.value.loading),
    error: computed(() => state.value.error),
    specSelection: computed(() => state.value.specSelection),
    selectedSku,
    actionLoading,
    loadProduct,
    selectSpec,
    addToCart,
    buyNow,
  };
}
