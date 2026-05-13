# Storefront Operations Guide

## Overview

- Admin decorates multiple pages in the existing page editor.
- Storefront reads published schemas by `slug`.
- Recommended default slugs:
  - `home`
  - `category`
  - `activity`

## Edit Home Page

1. Open admin and enter the page editor.
2. Click `装修首页`.
3. Drag blocks, edit props, then click `保存`.
4. Click `发布`.
5. Click `已发布预览` to open the published page route.

## Edit Category Page

1. Open the page editor.
2. Click `装修分类页`.
3. Adjust `CategoryPage`, `ProductList`, and `BottomNavigation`.
4. Save and publish.
5. Open storefront `pages/category/index` to verify the latest layout.

## Create Campaign Page

1. Open the page editor.
2. Click `新建活动页`.
3. Update page name and `slug`.
4. Save and publish.
5. Preview with `pages/activity/index?slug=<your-slug>`.

## Save As Template

1. Open any page in the editor.
2. Click `存为模板`.
3. Fill in template name and description.
4. Open template management.
5. Instantiate the template into a new page with a fresh `slug`.

## Mobile Preview

- Draft mobile preview:
  - open `系统设置 / 手机预览配置`
  - fill the deployed H5 base URL and save
  - return to page editor and click `手机草稿预览`
  - scan the QR code or copy the generated link on a real phone
  - Windows same-LAN debugging can use `scripts/start_storefront_device_preview.ps1` to expose the H5 dev server and optionally write back the preview base URL automatically
- Real-time behavior:
  - page editor saves the latest draft schema first
  - backend creates a temporary preview session and returns `previewToken`
  - storefront requests `/api/pages/preview/{previewToken}` on first open and again when the app returns to foreground
  - the same preview token always resolves the latest saved draft of the bound page until the token expires
  - published storefront pages still use `/api/pages/by-slug`

## Notes

- If a page `slug` is missing, storefront falls back to built-in templates.
- Cart, profile, and order pages are native storefront pages and not fully decorated.
- Login uses mock phone login for demo environments.
