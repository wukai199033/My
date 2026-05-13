declare module '@/config/api.js' {
  const BASE_URL: string;
  export { BASE_URL };
  export default BASE_URL;
}

declare module '@/config/schemas.js' {
  import type { BackendPageNode } from '../types';

  const localSchemas: Record<string, BackendPageNode>;
  export default localSchemas;
}

declare module '@/config/pagePayloads.js' {
  import type { PageSchemaPayload } from '../types';

  const pagePayloads: Record<string, PageSchemaPayload>;
  export default pagePayloads;
}

declare module '@/config/site.js' {
  import type { SiteSettings } from '../types';

  const localSiteConfig: Partial<SiteSettings>;
  export default localSiteConfig;
}
