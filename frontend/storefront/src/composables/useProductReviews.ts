import { computed, ref, unref } from 'vue';
import type { MaybeRef } from 'vue';
import { storefrontApi } from '../api';
import { resolveCached } from './dynamicData';
import type { ProductReview, ProductReviewListResponse, ReviewSummary } from '../types';

const emptySummary = (): ReviewSummary => ({
  average_rating: 0,
  total_reviews: 0,
  latest_count: 0,
  breakdown: [5, 4, 3, 2, 1].map((star) => ({ star, count: 0, percentage: 0 })),
});

export function useProductReviews(
  productId: MaybeRef<number | null>,
  options?: { pageSize?: number; sortBy?: 'newest' | 'hot' },
) {
  const items = ref<ProductReview[]>([]);
  const summary = ref<ReviewSummary>(emptySummary());
  const loading = ref(false);
  const loadingMore = ref(false);
  const error = ref('');
  const page = ref(1);
  const total = ref(0);
  const sortBy = ref<'newest' | 'hot'>(options?.sortBy || 'newest');
  const pageSize = ref(Number(options?.pageSize || 10));
  const canLoadMore = computed(() => items.value.length < total.value);

  async function load(force = false, nextPage = 1) {
    const resolvedProductId = unref(productId);
    if (!resolvedProductId) {
      items.value = [];
      summary.value = emptySummary();
      total.value = 0;
      return;
    }
    if (nextPage === 1) {
      loading.value = true;
      error.value = '';
    } else {
      loadingMore.value = true;
    }
    try {
      const requestSort = sortBy.value === 'hot' ? 'likes' : 'latest';
      const cacheKey = `product-reviews:${resolvedProductId}:${requestSort}:${pageSize.value}:${nextPage}`;
      const payload = await resolveCached<ProductReviewListResponse>(
        cacheKey,
        () => storefrontApi.listProductReviews(resolvedProductId, { page: nextPage, page_size: pageSize.value, sort_by: requestSort }),
        { force },
      );
      page.value = nextPage;
      total.value = payload.total;
      summary.value = payload.summary;
      items.value = nextPage === 1 ? payload.items : [...items.value, ...payload.items];
    } catch (err) {
      if (nextPage === 1) {
        error.value = err instanceof Error ? err.message : '评价加载失败';
        items.value = [];
      }
    } finally {
      loading.value = false;
      loadingMore.value = false;
    }
  }

  function setSort(nextSort: 'newest' | 'hot') {
    if (sortBy.value === nextSort) {
      return;
    }
    sortBy.value = nextSort;
    void load(true, 1);
  }

  function updateLike(reviewId: number, payload: { liked: boolean; like_count: number }) {
    items.value = items.value.map((item) => (item.id === reviewId ? { ...item, liked: payload.liked, like_count: payload.like_count } : item));
  }

  return {
    items,
    summary,
    loading,
    loadingMore,
    error,
    page,
    total,
    sortBy,
    pageSize,
    canLoadMore,
    load,
    setSort,
    updateLike,
  };
}
