import { computed, onScopeDispose, ref, toValue, watch, type MaybeRefOrGetter } from 'vue';
import { storefrontApi } from '../api';
import type { Product } from '../types';
import { openStorePath } from '../utils/navigation';
import { isAbortError, resolveCached } from './dynamicData';

type ProductListNodeProps = {
  layout?: 'grid' | 'list' | string;
  limit?: number | string;
  dataSource?: string;
  source?: string;
  categoryId?: number | string;
  categoryIds?: Array<number | string>;
  productIds?: string | Array<number | string>;
  keyword?: string;
  sort?: string;
  listPagePath?: string;
  displayStyle?: 'card' | 'minimal' | string;
  badgeDisplay?: 'auto' | 'none' | 'promotion' | 'seckill' | 'all' | string;
  priceDisplay?: 'default' | 'promotion' | 'seckill' | 'best' | string;
};
type ProductQueryParams = Record<string, string | number | boolean | number[] | undefined>;

type UseDynamicProductListOptions = {
  enabled: MaybeRefOrGetter<boolean>;
  nodeProps: MaybeRefOrGetter<ProductListNodeProps>;
  currentPageVersion: MaybeRefOrGetter<number>;
};

export function useDynamicProductList(options: UseDynamicProductListOptions) {
  const productItems = ref<Product[]>([]);
  const loadingProducts = ref(false);
  const loadingMoreProducts = ref(false);
  const productError = ref('');
  const productTotal = ref(0);
  const productPage = ref(1);
  const productAbortController = ref<AbortController | null>(null);

  const nodeProps = computed(() => toValue(options.nodeProps));
  const enabled = computed(() => Boolean(toValue(options.enabled)));
  const currentPageVersion = computed(() => toValue(options.currentPageVersion));
  const productLayout = computed(() => String(nodeProps.value.layout || 'grid'));
  const productDisplayStyle = computed(() => String(nodeProps.value.displayStyle || 'card'));
  const productBadgeDisplay = computed(() => String(nodeProps.value.badgeDisplay || 'auto'));
  const productPriceDisplay = computed(() => String(nodeProps.value.priceDisplay || 'best'));
  const productSkeletonItems = computed(() => Array.from({ length: Math.max(2, Number(nodeProps.value.limit || 6)) }, (_, index) => index));
  const canLoadMoreProducts = computed(() => productItems.value.length < productTotal.value);

  function normalizeIdArray(value: ProductListNodeProps['categoryIds'] | ProductListNodeProps['productIds']): number[] {
    if (Array.isArray(value)) {
      return value.map((item) => Number(item)).filter((item) => item > 0);
    }
    if (typeof value === 'string') {
      return value
        .split(',')
        .map((item) => Number(item.trim()))
        .filter((item) => item > 0);
    }
    return [];
  }

  function resolveProductQuery(page: number): ProductQueryParams {
    const dataSource = String(nodeProps.value.dataSource || nodeProps.value.source || 'newest');
    const categoryIds = normalizeIdArray(nodeProps.value.categoryIds);
    const productIds = normalizeIdArray(nodeProps.value.productIds);
    const categoryId = Number(nodeProps.value.categoryId || categoryIds[0] || 0) || undefined;
    const params: ProductQueryParams = {
      status: 'active',
      page,
      page_size: Number(nodeProps.value.limit || 6),
      keyword: typeof nodeProps.value.keyword === 'string' ? nodeProps.value.keyword : undefined,
    };
    if (productIds.length) {
      params.ids = productIds;
    }
    if (categoryIds.length && !params.ids) {
      params.category_id = categoryId;
    }
    if (dataSource === 'category' && categoryId) {
      params.category_id = categoryId;
    }
    if (dataSource === 'recommend' || dataSource === 'recommended') {
      params.recommend = true;
      params.sort = 'sales';
    } else if (dataSource === 'promotion') {
      params.marketing_source = 'promotion';
      params.sort = 'newest';
    } else if (dataSource === 'seckill') {
      params.marketing_source = 'seckill';
      params.sort = 'newest';
    } else if (dataSource === 'newest' || dataSource === 'latest') {
      params.sort = 'newest';
    }
    if (nodeProps.value.sort) {
      params.sort = String(nodeProps.value.sort);
    }
    return params;
  }

  function goList() {
    const query = new URLSearchParams();
    const params = resolveProductQuery(1);
    if (params.keyword) query.set('keyword', String(params.keyword));
    if (params.category_id) query.set('category_id', String(params.category_id));
    if (params.ids) query.set('ids', Array.isArray(params.ids) ? params.ids.join(',') : String(params.ids));
    const targetPath = typeof nodeProps.value.listPagePath === 'string' && nodeProps.value.listPagePath
      ? nodeProps.value.listPagePath
      : '/goods/list';
    openStorePath(`${targetPath}${query.toString() ? `?${query.toString()}` : ''}`);
  }

  async function loadProducts(force = false, nextPage = 1) {
    if (!enabled.value) {
      return;
    }
    productAbortController.value?.abort();
    productAbortController.value = new AbortController();
    if (nextPage === 1) {
      loadingProducts.value = true;
      productError.value = '';
    } else {
      loadingMoreProducts.value = true;
    }
    try {
      const params = resolveProductQuery(nextPage);
      const cacheKey = `products:${currentPageVersion.value}:${JSON.stringify(params)}`;
      const response = await resolveCached(
        cacheKey,
        () => storefrontApi.listProducts(params, productAbortController.value?.signal),
        { force },
      );
      productTotal.value = response.total || 0;
      productPage.value = nextPage;
      productItems.value = nextPage === 1 ? response.items || [] : [...productItems.value, ...(response.items || [])];
    } catch (error) {
      if (!isAbortError(error)) {
        productError.value = error instanceof Error ? error.message : '商品加载失败';
        if (nextPage === 1) {
          productItems.value = [];
        }
      }
    } finally {
      loadingProducts.value = false;
      loadingMoreProducts.value = false;
    }
  }

  function retryProducts() {
    void loadProducts(true, 1);
  }

  function loadMoreProducts() {
    if (loadingMoreProducts.value || !canLoadMoreProducts.value) {
      return;
    }
    void loadProducts(false, productPage.value + 1);
  }

  watch(
    enabled,
    (value) => {
      if (value) {
        void loadProducts();
      }
    },
    { immediate: true },
  );

  watch(
    nodeProps,
    () => {
      if (enabled.value) {
        void loadProducts(true, 1);
      }
    },
    { deep: true },
  );

  watch(currentPageVersion, () => {
    if (enabled.value && currentPageVersion.value) {
      void loadProducts(true, 1);
    }
  });

  onScopeDispose(() => {
    productAbortController.value?.abort();
  });

  return {
    productItems,
    loadingProducts,
    loadingMoreProducts,
    productError,
    productLayout,
    productSkeletonItems,
    productDisplayStyle,
    productBadgeDisplay,
    productPriceDisplay,
    canLoadMoreProducts,
    goList,
    loadMoreProducts,
    retryProducts,
  };
}
