import type { BackendPageNode } from '../types';

export interface StoreThemeTokens {
  primary: string;
  primarySoft: string;
  text: string;
  subtext: string;
  border: string;
  background: string;
  card: string;
  radius: string;
  shadow: string;
}

export interface StoreTemplatePageDefinition {
  key: string;
  slug: string;
  title: string;
  path: string;
  fallbackSchema: BackendPageNode;
  fallbackVariants?: Record<string, BackendPageNode>;
  defaultVariant?: string;
  allowSlugOverride?: boolean;
}

export interface StorefrontTemplatePreset {
  key: string;
  name: string;
  description: string;
  platforms: Array<'h5' | 'mp-weixin'>;
  theme: StoreThemeTokens;
  pages: Record<string, StoreTemplatePageDefinition>;
}
