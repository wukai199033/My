import type { ProductCategory } from './api';

export interface ProductCategoryTreeNode extends ProductCategory {
  children: ProductCategoryTreeNode[];
}

export interface FlatProductCategoryNode extends ProductCategory {
  level: number;
  displayName: string;
  pathLabel: string;
}

export function buildProductCategoryTree(categories: ProductCategory[]): ProductCategoryTreeNode[] {
  const nodes = new Map<number, ProductCategoryTreeNode>();
  categories.forEach((category) => {
    nodes.set(category.id, {
      ...category,
      children: [],
    });
  });

  const roots: ProductCategoryTreeNode[] = [];
  nodes.forEach((node) => {
    if (node.parent_id && nodes.has(node.parent_id)) {
      nodes.get(node.parent_id)?.children.push(node);
      return;
    }
    roots.push(node);
  });

  const sortNodes = (items: ProductCategoryTreeNode[]) => {
    items.sort((left, right) => (left.sort_order || 0) - (right.sort_order || 0) || left.id - right.id);
    items.forEach((item) => sortNodes(item.children));
  };

  sortNodes(roots);
  return roots;
}

export function flattenProductCategories(categories: ProductCategory[]): FlatProductCategoryNode[] {
  const result: FlatProductCategoryNode[] = [];
  const walk = (items: ProductCategoryTreeNode[], level: number, parentPath: string[]) => {
    items.forEach((item) => {
      const path = [...parentPath, item.name];
      result.push({
        ...item,
        level,
        pathLabel: path.join(' / '),
        displayName: `${'  '.repeat(level)}${level ? '└ ' : ''}${item.name}`,
      });
      walk(item.children, level + 1, path);
    });
  };

  walk(buildProductCategoryTree(categories), 0, []);
  return result;
}
