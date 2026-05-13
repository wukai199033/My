import { storefrontApi } from '../api';
import type { RegionNode, RegionSelection } from '../types';

let regionsPromise: Promise<RegionNode[]> | null = null;

interface RegionIndex {
  byDistrictCode: Map<string, RegionSelection>;
  byNames: Map<string, RegionSelection>;
}

export interface RegionSearchResult {
  label: string;
  selection: RegionSelection;
}

function createSelection(province: RegionNode, city: RegionNode, district: RegionNode): RegionSelection {
  return {
    province_code: province.code,
    city_code: city.code,
    district_code: district.code,
    province: province.name,
    city: city.name,
    district: district.name,
  };
}

function getSelectionKey(selection: Pick<RegionSelection, 'province' | 'city' | 'district'>) {
  return [selection.province, selection.city, selection.district].join('/');
}

function buildRegionIndex(regions: RegionNode[]): RegionIndex {
  const byDistrictCode = new Map<string, RegionSelection>();
  const byNames = new Map<string, RegionSelection>();

  regions.forEach((province) => {
    (province.children || []).forEach((city) => {
      (city.children || []).forEach((district) => {
        const selection = createSelection(province, city, district);
        byDistrictCode.set(selection.district_code, selection);
        byNames.set(getSelectionKey(selection), selection);
      });
    });
  });

  return { byDistrictCode, byNames };
}

const regionIndexCache = new WeakMap<RegionNode[], RegionIndex>();

function getRegionIndex(regions: RegionNode[]) {
  const cached = regionIndexCache.get(regions);
  if (cached) {
    return cached;
  }
  const index = buildRegionIndex(regions);
  regionIndexCache.set(regions, index);
  return index;
}

export function formatRegionDisplay(selection?: Partial<RegionSelection> | null) {
  if (!selection?.province || !selection.city || !selection.district) {
    return '';
  }
  return `${selection.province} ${selection.city} ${selection.district}`;
}

export async function getRegionTree() {
  if (!regionsPromise) {
    regionsPromise = storefrontApi.listRegions();
  }
  return regionsPromise;
}

export function resolveRegionSelection(regions: RegionNode[], value?: Partial<RegionSelection> | null): RegionSelection | null {
  if (!value) {
    return null;
  }

  const index = getRegionIndex(regions);
  if (value.district_code) {
    return index.byDistrictCode.get(value.district_code) || null;
  }
  if (value.province && value.city && value.district) {
    return index.byNames.get(getSelectionKey(value as RegionSelection)) || null;
  }
  return null;
}

export function searchRegionSelections(regions: RegionNode[], keyword: string, limit = 20): RegionSearchResult[] {
  const normalizedKeyword = keyword.trim().toLowerCase();
  if (!normalizedKeyword) {
    return [];
  }

  const results: RegionSearchResult[] = [];
  regions.forEach((province) => {
    (province.children || []).forEach((city) => {
      (city.children || []).forEach((district) => {
        if (results.length >= limit) {
          return;
        }
        const selection = createSelection(province, city, district);
        const label = formatRegionDisplay(selection);
        const haystack = `${selection.province}${selection.city}${selection.district}${label}`.toLowerCase();
        if (haystack.includes(normalizedKeyword)) {
          results.push({ label, selection });
        }
      });
    });
  });
  return results;
}
