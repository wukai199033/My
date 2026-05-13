import { computed, ref } from 'vue';
import { defineStore } from 'pinia';
import type { NavigationConfig } from '../types';
import { STORE_TAB_ITEMS } from '../utils/navigation';

function getDefaultNavigationConfig(): NavigationConfig {
  return {
    tabs: STORE_TAB_ITEMS.map((item) => ({
      label: item.label,
      icon: item.icon,
      link: item.link,
    })),
    activeColor: '#ee0a24',
    inactiveColor: '#8c8c8c',
    defaultActive: 0,
    backgroundColor: '#ffffff',
  };
}

export const useNavigationStore = defineStore('storefront-navigation', () => {
  const visible = ref(true);
  const config = ref<NavigationConfig>(getDefaultNavigationConfig());
  const source = ref<'default' | 'schema'>('default');
  const ownerNodeId = ref<string | null>(null);

  const resolvedConfig = computed(() => config.value);

  function setVisible(nextVisible: boolean) {
    visible.value = nextVisible;
  }

  function applyNavigation(nextConfig?: NavigationConfig | null, nextSource: 'default' | 'schema' = 'schema', nextOwnerNodeId?: string | null) {
    config.value = nextConfig && nextConfig.tabs?.length ? nextConfig : getDefaultNavigationConfig();
    source.value = nextSource;
    ownerNodeId.value = nextOwnerNodeId || null;
  }

  function resetNavigation() {
    config.value = getDefaultNavigationConfig();
    source.value = 'default';
    ownerNodeId.value = null;
  }

  return {
    visible,
    config,
    source,
    ownerNodeId,
    resolvedConfig,
    setVisible,
    applyNavigation,
    resetNavigation,
  };
});
