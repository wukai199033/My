import { computed, onScopeDispose, ref, toValue, watch, type MaybeRefOrGetter } from 'vue';
import { storefrontApi } from '../api';
import type { NavigationLink, Product, ProductCategory } from '../types';
import { navigateByLink, openStorePath } from '../utils/navigation';
import { isAbortError, resolveCached } from './dynamicData';

export type ManualCategoryInput = {
  id?: number | string;
  name?: string;
  code?: string;
  description?: string | null;
  image?: string | null;
  icon?: string | null;
  sort_order?: number | string;
  product_count?: number;
  link?: NavigationLink;
  pagePath?: string;
};

export type CategoryViewItem = ProductCategory & {
  link?: NavigationLink;
  image?: string | null;
  icon?: string | null;
};

type CategoryNodeProps = {
  showMode?: 'tabs' | 'grid' | 'list' | string;
  limit?: number | string;
  manualCategories?: ManualCategoryInput[];
  items?: ManualCategoryInput[];
  clickAction?: 'jumpToPage' | 'openGoodsList' | string;
  jumpPagePath?: string;
  jumpLink?: NavigationLink;
  sourceMode?: 'manual' | 'auto' | string;
  showProductCount?: boolean;
  showProducts?: boolean;
};

type UseDynamicCategoryPageOptions = {
  enabled: MaybeRefOrGetter<boolean>;
  nodeProps: MaybeRefOrGetter<CategoryNodeProps>;
  currentPageVersion: MaybeRefOrGetter<number>;
  requestTimeoutMs?: number;
};

function flattenCategories(categories: ProductCategory[]) {
  const flattened: CategoryViewItem[] = [];
  categories.forEach((item) => {
    flattened.push(item as CategoryViewItem);
    (item.children || []).forEach((child) => flattened.push(child as CategoryViewItem));
  });
  return flattened;
}

export function useDynamicCategoryPage(options: UseDynamicCategoryPageOptions) {
  const categoryTree = ref<ProductCategory[]>([]);
  const categoryProducts = ref<Product[]>([]);
  const loadingCategories = ref(false);
  const loadingCategoryProducts = ref(false);
  const categoryError = ref('');
  const categoryProductsError = ref('');
  const activeCategoryId = ref<number | null>(null);
  const categoryAbortController = ref<AbortController | null>(null);
  const categoryProductsAbortController = ref<AbortController | null>(null);

  const enabled = computed(() => Boolean(toValue(options.enabled)));
  const nodeProps = computed(() => toValue(options.nodeProps));
  const currentPageVersion = computed(() => toValue(options.currentPageVersion));
  const requestTimeoutMs = computed(() => options.requestTimeoutMs || 4000);
  const categoryMode = computed(() => String(nodeProps.value.showMode || 'tabs'));
  const categorySkeletonItems = computed(() => Array.from({ length: Math.max(3, Number(nodeProps.value.limit || 4)) }, (_, index) => index));

  const manualCategoryItems = computed<CategoryViewItem[]>(() => {
    const manualCategories = Array.isArray(nodeProps.value.manualCategories)
      ? nodeProps.value.manualCategories
      : Array.isArray(nodeProps.value.items)
        ? nodeProps.value.items
        : [];
    return manualCategories
      .map((item, index: number) => {
        const category = item as ManualCategoryInput | null;
        if (!item || typeof item !== 'object') return null;
        return {
          id: Number(category?.id || 0) || -(index + 1),
          name: String(category?.name || `分类 ${index + 1}`),
          code: String(category?.code || `manual-${index + 1}`),
          description: category?.description ? String(category.description) : null,
          image: category?.image ? String(category.image) : null,
          icon: category?.icon ? String(category.icon) : null,
          parent_id: null,
          sort_order: Number(category?.sort_order || index),
          product_count: typeof category?.product_count === 'number' ? category.product_count : undefined,
          children: [],
          link: category?.link || (category?.pagePath ? { type: 'page', value: String(category.pagePath) } : undefined),
        } as CategoryViewItem;
      })
      .filter((item): item is CategoryViewItem => Boolean(item));
  });

  const displayCategories = computed<CategoryViewItem[]>(() => {
    const flattened = flattenCategories(categoryTree.value);
    const source = flattened.length ? flattened : manualCategoryItems.value;
    const limit = Number(nodeProps.value.limit || source.length || 8);
    return source.slice(0, limit);
  });

  function goListByCategory(categoryId: number) {
    openStorePath(`/goods/list?category_id=${categoryId}`);
  }

  function openCategoryItem(item: CategoryViewItem) {
    if (nodeProps.value.clickAction === 'jumpToPage') {
      const target = item.link
        || nodeProps.value.jumpLink
        || (nodeProps.value.jumpPagePath ? { type: 'page', value: String(nodeProps.value.jumpPagePath) } : null);
      if (target) {
        if (target.type === 'page' && typeof target.value === 'string') {
          const separator = target.value.includes('?') ? '&' : '?';
          navigateByLink({ ...target, value: `${target.value}${separator}category_id=${item.id}` });
          return;
        }
        navigateByLink(target);
        return;
      }
    }
    if (typeof item.id === 'number' && item.id > 0) {
      goListByCategory(item.id);
    }
  }

  async function loadCategoryProducts(categoryId: number, force = false) {
    categoryProductsAbortController.value?.abort();
    categoryProductsAbortController.value = new AbortController();
    loadingCategoryProducts.value = true;
    categoryProductsError.value = '';
    try {
      const params = {
        status: 'active',
        category_id: categoryId,
        page: 1,
        page_size: Number(nodeProps.value.limit || 12),
        sort: 'newest',
      };
      const response = await resolveCached(
        `category-products:${currentPageVersion.value}:${JSON.stringify(params)}`,
        () => storefrontApi.listProducts(params, categoryProductsAbortController.value?.signal),
        { force },
      );
      categoryProducts.value = response.items || [];
    } catch (error) {
      if (!isAbortError(error)) {
        categoryProductsError.value = error instanceof Error ? error.message : '分类商品加载失败';
        categoryProducts.value = [];
      }
    } finally {
      loadingCategoryProducts.value = false;
    }
  }

  async function loadCategories(force = false) {
    if (!enabled.value) {
      return;
    }
    categoryAbortController.value?.abort();
    categoryAbortController.value = new AbortController();
    loadingCategories.value = true;
    categoryError.value = '';
    try {
      const sourceMode = nodeProps.value.sourceMode === 'manual' ? 'manual' : 'auto';
      if (sourceMode === 'manual') {
        const manualIds = manualCategoryItems.value.map((item) => item.id).filter((item) => item > 0);
        if (manualIds.length) {
          const manualFetched = await storefrontApi.listCategories(
            { ids: manualIds, include_product_count: Boolean(nodeProps.value.showProductCount) },
            categoryAbortController.value.signal,
          );
          categoryTree.value = manualFetched;
        } else {
          categoryTree.value = manualCategoryItems.value;
        }
      } else {
        const cacheKey = `categories:${currentPageVersion.value}:${JSON.stringify({ include_product_count: Boolean(nodeProps.value.showProductCount) })}`;
        categoryTree.value = await Promise.race([
          resolveCached(
            cacheKey,
            () => storefrontApi.listCategoryTree({ include_product_count: Boolean(nodeProps.value.showProductCount) }, categoryAbortController.value?.signal),
            { force },
          ),
          new Promise<ProductCategory[]>((_, reject) => {
            setTimeout(() => reject(new Error('分类加载超时')), requestTimeoutMs.value);
          }),
        ]);
      }
      activeCategoryId.value = categoryTree.value[0]?.id || displayCategories.value[0]?.id || null;
      if (nodeProps.value.showProducts !== false && activeCategoryId.value) {
        await loadCategoryProducts(activeCategoryId.value, force);
      }
    } catch (error) {
      if (!isAbortError(error)) {
        categoryError.value = error instanceof Error ? error.message : '分类加载失败';
        categoryTree.value = [];
        categoryProducts.value = [];
      }
    } finally {
      loadingCategories.value = false;
    }
  }

  function retryCategories() {
    void loadCategories(true);
  }

  function retryCategoryProducts() {
    if (activeCategoryId.value) {
      void loadCategoryProducts(activeCategoryId.value, true);
    }
  }

  async function pickCategory(categoryId: number) {
    activeCategoryId.value = categoryId;
    if (nodeProps.value.showProducts !== false) {
      await loadCategoryProducts(categoryId);
    }
  }

  watch(
    enabled,
    (value) => {
      if (value) {
        void loadCategories();
      }
    },
    { immediate: true },
  );

  watch(
    nodeProps,
    () => {
      if (enabled.value) {
        void loadCategories(true);
      }
    },
    { deep: true },
  );

  watch(currentPageVersion, () => {
    if (enabled.value && currentPageVersion.value) {
      void loadCategories(true);
    }
  });

  onScopeDispose(() => {
    categoryAbortController.value?.abort();
    categoryProductsAbortController.value?.abort();
  });

  return {
    categoryTree,
    categoryProducts,
    loadingCategories,
    loadingCategoryProducts,
    categoryError,
    categoryProductsError,
    activeCategoryId,
    categoryMode,
    categorySkeletonItems,
    displayCategories,
    openCategoryItem,
    pickCategory,
    retryCategories,
    retryCategoryProducts,
  };
}
