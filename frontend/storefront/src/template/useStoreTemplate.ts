import { computed } from 'vue';
import { defaultStorefrontTemplate } from './preset';

export function useStoreTemplate() {
  const template = defaultStorefrontTemplate;
  const templateStyle = computed<Record<string, string>>(() => ({
    '--yz-primary': template.theme.primary,
    '--yz-primary-soft': template.theme.primarySoft,
    '--yz-text': template.theme.text,
    '--yz-subtext': template.theme.subtext,
    '--yz-border': template.theme.border,
    '--yz-bg': template.theme.background,
    '--yz-card': template.theme.card,
    '--yz-radius': template.theme.radius,
    '--yz-shadow': template.theme.shadow,
  }));

  return {
    template,
    templateStyle,
  };
}
