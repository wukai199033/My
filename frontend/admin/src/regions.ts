import pcaData from 'china-division/dist/pca.json';

export type RegionPath = string[];

export interface CascaderOption {
  value: string;
  label: string;
  children?: CascaderOption[];
}

export interface BackendRegionNode {
  code: string;
  name: string;
  children?: BackendRegionNode[];
}

type DivisionTree = Record<string, Record<string, string[]>>;

const regionTree = pcaData as DivisionTree;

export const REGION_OPTIONS: CascaderOption[] = Object.entries(regionTree).map(([provinceName, cities]) => ({
  value: provinceName,
  label: provinceName,
  children: Object.entries(cities).map(([cityName, districts]) => ({
    value: cityName,
    label: cityName,
    children: districts.map((districtName) => ({
      value: districtName,
      label: districtName,
    })),
  })),
}));

export const PROVINCE_OPTIONS = REGION_OPTIONS.map((item) => ({
  label: item.label,
  value: item.value,
}));

export function buildRegionCodeOptions(regions: BackendRegionNode[]): CascaderOption[] {
  return regions.map((item) => ({
    value: item.code,
    label: item.name,
    children: buildRegionCodeOptions(item.children || []),
  }));
}

export function findRegionCodesByNames(regions: BackendRegionNode[], names?: [string?, string?, string?] | string[]) {
  if (!names?.[0] || !names[1] || !names[2]) {
    return [];
  }
  const province = regions.find((item) => item.name === names[0]);
  const city = province?.children?.find((item) => item.name === names[1]);
  const district = city?.children?.find((item) => item.name === names[2]);
  return province && city && district ? [province.code, city.code, district.code] : [];
}

export function findRegionNamesByCodes(regions: BackendRegionNode[], codes?: [string?, string?, string?] | string[]) {
  if (!codes?.[0] || !codes[1] || !codes[2]) {
    return [];
  }
  const province = regions.find((item) => item.code === codes[0]);
  const city = province?.children?.find((item) => item.code === codes[1]);
  const district = city?.children?.find((item) => item.code === codes[2]);
  return province && city && district ? [province.name, city.name, district.name] : [];
}
