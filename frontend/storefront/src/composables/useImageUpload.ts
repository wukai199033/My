import { computed, type MaybeRefOrGetter, ref, toValue } from 'vue';

type UploadResponse = { image_url: string };

type ImageStoreAdapter = {
  getImages: () => string[];
  setImages: (images: string[]) => void;
};

type ImageUploadOptions = {
  max: MaybeRefOrGetter<number>;
  upload: (filePath: string) => Promise<UploadResponse>;
  store?: ImageStoreAdapter;
};

export function useImageUpload(options: ImageUploadOptions) {
  const localImages = ref<string[]>([]);
  const loading = ref(false);

  const images = computed<string[]>(() => options.store?.getImages() || localImages.value);

  function setImages(nextImages: string[]) {
    if (options.store) {
      options.store.setImages(nextImages);
      return;
    }
    localImages.value = nextImages;
  }

  function reset(nextImages: string[] = []) {
    setImages(nextImages);
  }

  async function choose() {
    if (loading.value) {
      return;
    }
    const remaining = Math.max(0, toValue(options.max) - images.value.length);
    if (remaining <= 0) {
      return;
    }
    loading.value = true;
    try {
      const result = await uni.chooseImage({
        count: remaining,
        sizeType: ['compressed'],
        sourceType: ['album', 'camera'],
      });
      const nextImages = [...images.value];
      for (const filePath of result.tempFilePaths) {
        if (nextImages.length >= toValue(options.max)) {
          break;
        }
        const uploaded = await options.upload(filePath);
        nextImages.push(uploaded.image_url);
      }
      setImages(nextImages);
    } finally {
      loading.value = false;
    }
  }

  function remove(index: number) {
    setImages(images.value.filter((_, currentIndex) => currentIndex !== index));
  }

  function preview(index: number) {
    if (!images.value[index]) {
      return;
    }
    uni.previewImage({
      urls: images.value,
      current: images.value[index],
    });
  }

  return {
    images,
    loading,
    choose,
    remove,
    preview,
    reset,
    setImages,
  };
}
