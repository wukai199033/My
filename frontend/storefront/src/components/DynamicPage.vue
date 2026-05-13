<!--
美化点：
1) 首页装修核心区块统一“有赞红”主题：搜索栏胶囊、Banner 圆角与点状指示器、倒计时红底白字。
2) 动态区块图片统一启用懒加载与渐现（复用 AppImage），提升整体品质感与一致性。
3) 统一间距与卡片观感：模块间距、字体层级、按钮点击缩放反馈。
-->
<template>
  <view
    v-if="currentNode.type === 'Page'"
    class="dynamic-page"
    :style="normalizeStyle(currentNode.style)"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
    data-slot-label="页面主画布"
    data-drop-container="true"
  >
    <DynamicPage
      v-for="child in currentNode.children"
      :key="`${activePageContext.slug || 'page'}-${activePageContext.pageId || 0}-${activePageContext.version || 0}-${child.id}`"
      :node="child"
      :page-context="activePageContext"
    />
  </view>

  <view
    v-else-if="currentNode.type === 'Text'"
    class="block-text"
    :style="normalizeStyle(currentNode.style)"
    data-testid="text-section"
    :data-node-id="currentNode.id"
    @tap="handleLink(textNodeLink)"
  >
    {{ currentNode.props.text || '' }}
  </view>

  <AppImage
    v-else-if="currentNode.type === 'Image'"
    custom-class="block-image"
    :style="normalizeStyle(currentNode.style)"
    data-testid="image-section"
    :data-node-id="currentNode.id"
    :src="nodeImageSrc"
    mode="widthFix"
    :lazy="true"
    @tap="handleLink(imageNodeLink)"
  />

  <view
    v-else-if="currentNode.type === 'Banner' || currentNode.type === 'Carousel'"
    class="block-carousel yz-card"
    :style="normalizeStyle(currentNode.style)"
    data-testid="banner-section"
    :data-node-id="currentNode.id"
  >
    <swiper
      class="carousel-swiper"
      :autoplay="Boolean(currentNode.props.autoplay ?? true)"
      :interval="Number(currentNode.props.interval || 3000)"
      circular
      indicator-dots
      indicator-color="rgba(255,255,255,0.55)"
      indicator-active-color="#ee0a24"
    >
      <swiper-item
        v-for="(slide, index) in slides"
        :key="`${currentNode.id}-${index}`"
        :data-structured-parent-id="currentNode.id"
        data-structured-key="slides"
        :data-structured-index="String(index)"
        :data-structured-number="String(index + 1)"
      >
        <AppImage
          custom-class="carousel-image"
          :src="slide.image || slide.src || fallbackImage"
          mode="aspectFill"
          :lazy="true"
          @tap="handleLink(asNavigationLink(slide.link))"
        />
      </swiper-item>
    </swiper>
  </view>

  <view
    v-else-if="currentNode.type === 'SearchBar'"
    class="block-search yz-card"
    :style="normalizeStyle(currentNode.style)"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
  >
    <text class="search-icon">⌕</text>
    <input v-model="searchKeyword" class="search-input" :placeholder="searchBarProps.placeholder" confirm-type="search" @confirm="goSearch" />
    <view class="search-button yz-tap" @tap="goSearch">{{ searchBarProps.searchButtonText }}</view>
  </view>

  <view
    v-else-if="currentNode.type === 'ScrollNotice'"
    class="block-notice yz-card"
    :style="normalizeStyle(currentNode.style)"
    data-testid="scroll-notice-section"
    :data-node-id="currentNode.id"
  >
    <view class="notice-icon">公告</view>
    <swiper v-if="noticeMessages.length" class="notice-swiper" vertical autoplay circular :interval="noticeInterval">
      <swiper-item v-for="(message, index) in noticeMessages" :key="`${currentNode.id}-notice-${index}`">
        <view class="notice-text" @tap="handleNoticeClick(message)">{{ message.text }}</view>
      </swiper-item>
    </swiper>
    <view v-else class="yz-empty">暂无公告</view>
  </view>

  <view
    v-else-if="currentNode.type === 'Tag'"
    class="block-tag"
    :style="normalizeStyle(currentNode.style)"
    data-testid="tag-section"
    :data-node-id="currentNode.id"
    @tap="handleLink(tagNodeProps.link)"
  >
    <text class="tag-chip">{{ tagNodeProps.text }}</text>
  </view>

  <view
    v-else-if="currentNode.type === 'CountdownTimer'"
    class="block-countdown yz-card"
    :style="normalizeStyle(currentNode.style)"
    data-testid="countdown-section"
    :data-node-id="currentNode.id"
  >
    <view class="countdown-title">{{ countdownTitle }}</view>
    <view class="countdown-value" data-testid="countdown-value">
      <view class="countdown-box">{{ countdownParts[0] }}</view>
      <text class="countdown-sep">:</text>
      <view class="countdown-box">{{ countdownParts[1] }}</view>
      <text class="countdown-sep">:</text>
      <view class="countdown-box">{{ countdownParts[2] }}</view>
    </view>
  </view>

  <view
    v-else-if="currentNode.type === 'CouponCard' || currentNode.type === 'CouponBanner'"
    class="block-coupon yz-card"
    :style="normalizeStyle(currentNode.style)"
    data-testid="coupon-section"
    :data-node-id="currentNode.id"
  >
    <view class="coupon-title">{{ couponTitle }}</view>
    <view v-if="couponLoading" class="coupon-skeleton-group">
      <view class="yz-skeleton-line short"></view>
      <view class="yz-skeleton-line"></view>
      <view class="yz-skeleton-line"></view>
    </view>
    <view v-else-if="couponError" class="error-block compact">
      <view class="error-text">{{ couponError }}</view>
      <view class="error-actions">
        <view class="yz-button-secondary" @tap="loadCoupon(true)">重新加载</view>
      </view>
    </view>
    <template v-else>
      <view class="coupon-subtitle">{{ couponSubtitle }}</view>
      <view v-if="couponTemplate" class="coupon-meta">
        <view>面额：{{ couponValueText }}</view>
        <view>使用条件：{{ couponConditionText }}</view>
        <view>有效期：{{ couponValidityText }}</view>
      </view>
      <view class="coupon-actions">
        <view class="yz-button-primary" :class="{ 'is-disabled': couponClaimLoading }" @tap="claimCoupon">
          {{ couponClaimLoading ? '领取中...' : couponButtonText }}
        </view>
      </view>
    </template>
  </view>

  <view
    v-else-if="currentNode.type === 'Button'"
    class="block-button"
    :style="normalizeStyle(currentNode.style)"
    data-testid="button-section"
    :data-node-id="currentNode.id"
  >
    <view class="yz-button-primary" @tap="handleLink(buttonNodeProps.link)">{{ buttonNodeProps.text }}</view>
  </view>

  <view
    v-else-if="currentNode.type === 'Spacer'"
    class="block-spacer"
    :style="normalizeStyle({ height: String(currentNode.props.height || currentNode.style.height || '16px') })"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
  ></view>

  <view
    v-else-if="currentNode.type === 'Grid'"
    class="block-grid"
    :style="gridStyle"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
    data-slot-label="网格投放区"
    data-drop-container="true"
  >
    <DynamicPage
      v-for="child in currentNode.children"
      :key="`${activePageContext.slug || 'page'}-${activePageContext.pageId || 0}-${activePageContext.version || 0}-${child.id}`"
      :node="child"
      :page-context="activePageContext"
    />
  </view>

  <view
    v-else-if="currentNode.type === 'QuickEntryGrid'"
    class="block-quick-entry yz-card"
    :class="`is-${quickEntryVariant}`"
    :style="normalizeStyle(currentNode.style)"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
  >
    <view v-if="quickEntryTitle" class="section-title">{{ quickEntryTitle }}</view>
    <view class="quick-entry-grid" :style="quickEntryGridStyle">
      <view
        v-for="(item, index) in quickEntryItems"
        :key="`${currentNode.id}-quick-entry-${index}`"
        class="quick-entry-item yz-tap"
        :data-structured-parent-id="currentNode.id"
        data-structured-key="items"
        :data-structured-index="String(index)"
        :data-structured-number="String(index + 1)"
        @tap="handleLink(item.link)"
      >
        <view v-if="item.badgeText" class="quick-entry-corner-badge" :class="`is-${item.badgeTone || 'red'}`">{{ item.badgeText }}</view>
        <view v-if="item.unreadCount" class="quick-entry-unread-badge">{{ formatBadgeCount(item.unreadCount) }}</view>
        <view class="quick-entry-icon">{{ resolvePresetIcon(item.icon) }}</view>
        <view class="quick-entry-label">{{ item.label }}</view>
        <view v-if="item.subtitle" class="quick-entry-subtitle">{{ item.subtitle }}</view>
      </view>
    </view>
  </view>

  <view
    v-else-if="currentNode.type === 'ServiceGuaranteeBar'"
    class="block-service-guarantee yz-card"
    :class="`is-${serviceGuaranteeVariant}`"
    :style="normalizeStyle(currentNode.style)"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
  >
    <view v-if="serviceGuaranteeTitle" class="section-title">{{ serviceGuaranteeTitle }}</view>
    <view class="service-guarantee-grid" :style="serviceGuaranteeGridStyle">
      <view
        v-for="(item, index) in serviceGuaranteeItems"
        :key="`${currentNode.id}-service-guarantee-${index}`"
        class="service-guarantee-item"
        :class="{ 'is-actionable': item.action !== 'none' }"
        :data-structured-parent-id="currentNode.id"
        data-structured-key="items"
        :data-structured-index="String(index)"
        :data-structured-number="String(index + 1)"
        @tap="handleServiceGuaranteeItem(item)"
      >
        <view class="service-guarantee-icon">{{ resolvePresetIcon(item.icon) }}</view>
        <view class="service-guarantee-label">{{ item.title }}</view>
        <view v-if="item.description" class="service-guarantee-desc">{{ item.description }}</view>
        <view v-if="item.action === 'modal'" class="service-guarantee-action-hint">点击查看说明</view>
        <view v-else-if="item.action === 'contactService'" class="service-guarantee-action-hint">点击联系专属客服</view>
        <view v-else-if="item.action === 'navigate'" class="service-guarantee-action-hint">点击查看详情</view>
      </view>
    </view>
  </view>

  <DynamicActivityFloorNav
    v-else-if="currentNode.type === 'ActivityFloorNav'"
    :node-id="currentNode.id"
    :node-type="currentNode.type"
    :style-map="normalizeStyle(currentNode.style)"
    :title="floorNavTitle"
    :items="floorNavItems"
  />

  <DynamicMarketingZoneSection
    v-else-if="currentNode.type === 'PromotionZone'"
    :node-id="currentNode.id"
    :node-type="currentNode.type"
    :style-map="normalizeStyle(currentNode.style)"
    :node-props="currentNode.props"
    :current-page-version="currentPageVersion"
    theme="promotion"
  />

  <DynamicMarketingZoneSection
    v-else-if="currentNode.type === 'SeckillZone'"
    :node-id="currentNode.id"
    :node-type="currentNode.type"
    :style-map="normalizeStyle(currentNode.style)"
    :node-props="currentNode.props"
    :current-page-version="currentPageVersion"
    theme="seckill"
  />

  <DynamicProductListSection
    v-else-if="currentNode.type === 'ProductList'"
    :node-id="currentNode.id"
    :style-map="normalizeStyle(currentNode.style)"
    :title="sectionTitle"
    :loading="loadingProducts"
    :loading-more="loadingMoreProducts"
    :error="productError"
    :items="productItems"
    :layout="productLayout"
    :display-style="productDisplayStyle"
    :badge-display="productBadgeDisplay"
    :price-display="productPriceDisplay"
    :can-load-more="canLoadMoreProducts"
    :skeleton-count="productSkeletonItems.length"
    :fallback-image="fallbackImage"
    @go-list="goList"
    @retry="retryProducts"
    @open-detail="openDetail"
    @quick-add="quickAdd"
    @load-more="loadMoreProducts"
  />

  <DynamicCategorySection
    v-else-if="currentNode.type === 'CategoryPage'"
    :node-id="currentNode.id"
    :style-map="normalizeStyle(currentNode.style)"
    :title="sectionTitle"
    :loading="loadingCategories"
    :error="categoryError"
    :mode="categoryMode"
    :display-categories="displayCategories"
    :category-tree="categoryTree"
    :active-category-id="activeCategoryId"
    :show-product-count="Boolean(currentNode.props.showProductCount)"
    :show-products="currentNode.props.showProducts !== false"
    :loading-products="loadingCategoryProducts"
    :products-error="categoryProductsError"
    :products="categoryProducts"
    :fallback-image="fallbackImage"
    :skeleton-count="categorySkeletonItems.length"
    @retry="retryCategories"
    @retry-products="retryCategoryProducts"
    @pick-category="pickCategory"
    @open-category-item="openCategoryItem"
    @open-product="openDetail"
  />

  <view
    v-else-if="currentNode.type === 'Form'"
    class="block-form yz-card"
    :style="normalizeStyle(currentNode.style)"
    data-testid="generic-form"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
    data-slot-label="表单字段区"
    data-drop-container="true"
  >
    <view v-if="sectionTitle" class="section-title">{{ sectionTitle }}</view>
    <DynamicPage
      v-for="child in currentNode.children"
      :key="`${activePageContext.slug || 'page'}-${activePageContext.pageId || 0}-${activePageContext.version || 0}-${child.id}`"
      :node="child"
      :page-context="activePageContext"
    />
    <view v-if="formSubmitError" class="error-block compact" data-testid="generic-form-error">
      <view class="error-text">{{ formSubmitError }}</view>
    </view>
    <view v-if="formSubmitSuccess" class="success-block" data-testid="generic-form-success">{{ formSubmitSuccess }}</view>
    <view
      v-if="currentNode.props.showSubmit !== false"
      class="yz-button-primary"
      :class="{ 'is-disabled': formSubmitting }"
      data-testid="generic-form-submit"
      @tap="submitForm"
    >
      {{ formSubmitting ? '提交中...' : submitButtonText }}
    </view>
  </view>

  <view v-else-if="['Input', 'FormInput'].includes(String(currentNode.type))" class="field-row" data-testid="generic-form-input-field" :data-node-id="currentNode.id">
    <view class="field-label">{{ fieldLabel }}</view>
    <input v-model="fieldTextValue" class="field-input" :placeholder="fieldPlaceholder" data-testid="generic-form-input" />
    <view v-if="fieldErrorText" class="field-error" data-testid="generic-form-field-error" :data-field-name="fieldName">{{ fieldErrorText }}</view>
  </view>

  <view v-else-if="['Textarea', 'FormTextarea'].includes(String(currentNode.type))" class="field-row">
    <view class="field-label">{{ fieldLabel }}</view>
    <textarea v-model="fieldTextValue" class="field-textarea" :placeholder="fieldPlaceholder"></textarea>
    <view v-if="fieldErrorText" class="field-error" data-testid="generic-form-field-error" :data-field-name="fieldName">{{ fieldErrorText }}</view>
  </view>

  <view v-else-if="['Radio', 'FormRadio'].includes(String(currentNode.type))" class="field-row">
    <view class="field-label">{{ fieldLabel }}</view>
    <radio-group :value="radioValue" @change="onRadioChange">
      <label v-for="(option, index) in fieldOptions" :key="`${currentNode.id}-radio-${index}`" class="field-choice">
        <radio :value="String(option.value || option.label)"></radio>
        <text>{{ option.label || option.value }}</text>
      </label>
    </radio-group>
    <view v-if="fieldErrorText" class="field-error" data-testid="generic-form-field-error" :data-field-name="fieldName">{{ fieldErrorText }}</view>
  </view>

  <view v-else-if="['Checkbox', 'FormCheckbox'].includes(String(currentNode.type))" class="field-row">
    <view class="field-label">{{ fieldLabel }}</view>
    <checkbox-group @change="onCheckboxChange">
      <label v-for="(option, index) in fieldOptions" :key="`${currentNode.id}-checkbox-${index}`" class="field-choice">
        <checkbox :value="String(option.value || option.label)" :checked="checkboxValues.includes(String(option.value || option.label))"></checkbox>
        <text>{{ option.label || option.value }}</text>
      </label>
    </checkbox-group>
    <view v-if="fieldErrorText" class="field-error" data-testid="generic-form-field-error" :data-field-name="fieldName">{{ fieldErrorText }}</view>
  </view>

  <view v-else-if="['Select', 'FormSelect'].includes(String(currentNode.type))" class="field-row">
    <view class="field-label">{{ fieldLabel }}</view>
    <picker :range="pickerLabels" @change="onSelectChange">
      <view class="field-picker">{{ fieldDisplayValue || fieldPlaceholder || '请选择' }}</view>
    </picker>
    <view v-if="fieldErrorText" class="field-error" data-testid="generic-form-field-error" :data-field-name="fieldName">{{ fieldErrorText }}</view>
  </view>

  <view v-else-if="currentNode.type === 'FormImageUpload'" class="field-row" data-testid="generic-form-image-field" :data-node-id="currentNode.id">
    <view class="field-label">{{ fieldLabel }}</view>
    <view class="upload-grid" data-testid="generic-form-upload-grid">
      <view
        v-for="(image, index) in uploadedFieldImages"
        :key="`${currentNode.id}-${index}`"
        class="upload-item"
        data-testid="generic-form-upload-item"
        :data-image-index="index"
      >
        <image
          class="upload-image"
          :src="image"
          mode="aspectFill"
          data-testid="generic-form-upload-image"
          :data-image-index="index"
          @tap="previewFieldImages(index)"
        ></image>
        <view
          class="upload-remove"
          data-testid="generic-form-upload-remove"
          :data-image-index="index"
          @tap.stop="removeUploadedFieldImage(index)"
        >
          ×
        </view>
      </view>
      <view
        v-if="uploadedFieldImages.length < fieldMaxImages"
        class="upload-item upload-trigger"
        data-testid="generic-form-upload-trigger"
        @tap="chooseFieldImages"
      >
        {{ fieldUploadLoading ? '上传中...' : '+ 上传' }}
      </view>
    </view>
    <view v-if="fieldErrorText" class="field-error" data-testid="generic-form-field-error" :data-field-name="fieldName">{{ fieldErrorText }}</view>
  </view>

  <view v-else-if="currentNode.type === 'ImageUpload'" class="field-row" :style="normalizeStyle(currentNode.style)">
    <view class="field-label">{{ standaloneUploadLabel }}</view>
    <view class="upload-grid">
      <view
        v-for="(image, index) in standaloneUploadImages"
        :key="`${currentNode.id}-standalone-${index}`"
        class="upload-item"
      >
        <image class="upload-image" :src="image" mode="aspectFill" @tap="previewStandaloneImages(index)"></image>
        <view class="upload-remove" @tap.stop="removeStandaloneImage(index)">×</view>
      </view>
      <view
        v-if="standaloneUploadImages.length < standaloneMaxCount"
        class="upload-item upload-trigger"
        @tap="chooseStandaloneImages"
      >
        {{ standaloneUploadLoading ? '上传中...' : '+ 上传' }}
      </view>
    </view>
  </view>

  <view v-else-if="currentNode.type === 'PaymentButton'" class="block-button" :style="normalizeStyle(currentNode.style)">
    <view class="yz-button-primary" @tap="processPayment">{{ paymentButtonText }}</view>
  </view>

  <view v-else-if="currentNode.type === 'FreightCalculator'" class="block-coupon yz-card" :style="normalizeStyle(currentNode.style)">
    <view class="coupon-title">{{ currentNode.props.displayLabel || '运费' }}</view>
    <view class="coupon-subtitle">模板 {{ currentNode.props.templateId || '-' }} 已就绪，待接入实时运费接口</view>
  </view>

  <SchemaProductWidget
    v-else-if="['ProductImages', 'ProductPrice', 'ProductSpecSelector', 'AddToCartButton', 'ProductReviews', 'ReviewSubmit', 'ReviewSubmitForm'].includes(String(currentNode.type))"
    :node="currentNode"
    :page-context="activePageContext"
  />

  <view
    v-else-if="currentNode.type === 'ProductDetailCore'"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
  >
    <SchemaProductDetailCore :node="currentNode" />
  </view>

  <SchemaCartIcon
    v-else-if="currentNode.type === 'CartIcon'"
    :node="currentNode"
  />

  <view
    v-else-if="currentNode.type === 'CartList'"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
  >
    <SchemaCartList :node="currentNode" />
  </view>

  <SchemaOrderDetailCore
    v-else-if="currentNode.type === 'OrderDetailCore'"
    :node="currentNode"
  />

  <SchemaCheckoutCore
    v-else-if="currentNode.type === 'CheckoutCore'"
    :node="currentNode"
  />

  <SchemaPointsMallCore
    v-else-if="currentNode.type === 'PointsMallCore'"
    :node="currentNode"
  />

  <SchemaPointsProductDetailCore
    v-else-if="currentNode.type === 'PointsProductDetailCore'"
    :node="currentNode"
  />

  <SchemaPointsCheckoutCore
    v-else-if="currentNode.type === 'PointsCheckoutCore'"
    :node="currentNode"
  />

  <SchemaPointsRecordsCore
    v-else-if="currentNode.type === 'PointsRecordsCore'"
    :node="currentNode"
  />

  <SchemaAfterSaleList
    v-else-if="currentNode.type === 'AfterSaleList'"
    :node="currentNode"
  />

  <SchemaAfterSaleDetailCore
    v-else-if="currentNode.type === 'AfterSaleDetailCore'"
    :node="currentNode"
  />

  <SchemaAfterSaleApplyForm
    v-else-if="currentNode.type === 'AfterSaleApplyForm'"
    :node="currentNode"
  />

  <SchemaReturnShipmentForm
    v-else-if="currentNode.type === 'ReturnShipmentForm'"
    :node="currentNode"
  />

  <SchemaCouponCenter
    v-else-if="currentNode.type === 'CouponCenter'"
    :node="currentNode"
  />

  <SchemaFavoritesList
    v-else-if="currentNode.type === 'FavoritesList'"
    :node="currentNode"
  />

  <SchemaAddressBook
    v-else-if="currentNode.type === 'AddressBook'"
    :node="currentNode"
  />

  <SchemaAddressEditor
    v-else-if="currentNode.type === 'AddressEditor'"
    :node="currentNode"
  />

  <view
    v-else-if="currentNode.type === 'UserMenu'"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
  >
    <SchemaUserMenu :node="currentNode" />
  </view>

  <SchemaOrderList
    v-else-if="currentNode.type === 'OrderList'"
    :node="currentNode"
  />

  <SchemaFeedbackForm
    v-else-if="currentNode.type === 'FeedbackForm'"
    :node="currentNode"
  />

  <view
    v-else-if="currentNode.type === 'LoginPanel'"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
  >
    <SchemaLoginPanel :node="currentNode" />
  </view>

  <SchemaReviewSubmitCore
    v-else-if="currentNode.type === 'ReviewSubmitCore'"
    :node="currentNode"
  />

  <SchemaProfileEditor
    v-else-if="currentNode.type === 'ProfileEditor'"
    :node="currentNode"
  />

  <view v-else-if="currentNode.type === 'LikeButton'" class="block-like-button" :style="normalizeStyle(currentNode.style)">
    <LikeButton
      :target-type="resolveLikeTargetType(currentNode.props.targetType)"
      :target-id="Number(currentNode.props.targetId || 0) || undefined"
      :icon="resolveLikeIcon(currentNode.props.icon)"
      :show-count="currentNode.props.showCount !== false"
      :initial-liked="Boolean(currentNode.props.initialLiked)"
      :count="Number(currentNode.props.count || 0)"
      @change="handleLikeButtonChange"
    />
  </view>

  <view
    v-else-if="currentNode.type === 'CustomerServiceButton'"
    class="bottom-nav-spacer"
    :data-node-id="currentNode.id"
  ></view>

  <view v-else-if="currentNode.type === 'AfterSaleEntry'" class="block-coupon yz-card" :style="normalizeStyle(currentNode.style)" @tap="openAfterSaleEntry">
    <view class="coupon-title">{{ afterSaleEntryProps.title }}</view>
    <view class="coupon-subtitle">{{ afterSaleEntryProps.icon }} · {{ afterSaleSupportedText }}</view>
  </view>

  <view v-else-if="currentNode.type === 'AfterSaleProgress'" class="block-coupon yz-card" :style="normalizeStyle(currentNode.style)">
    <view class="coupon-title">最近售后进度</view>
    <view v-if="afterSaleLoading" class="coupon-subtitle">加载中...</view>
    <view v-else-if="afterSaleError" class="coupon-subtitle">{{ afterSaleError }}</view>
    <template v-else-if="latestAfterSale">
      <view class="coupon-subtitle">售后单号：{{ latestAfterSale.after_sale_no }}</view>
      <view class="coupon-subtitle">当前状态：{{ latestAfterSale.status }}</view>
      <view v-if="currentNode.props.showRefundTimeline !== false" class="coupon-subtitle">
        日志：{{ latestAfterSale.logs?.[latestAfterSale.logs.length - 1]?.content || '暂无时间线' }}
      </view>
      <view v-if="currentNode.props.showLogisticsMap !== false" class="coupon-subtitle">
        物流：{{ latestAfterSale.return_tracks?.[0]?.content || latestAfterSale.return_tracking_no || '暂无物流轨迹' }}
      </view>
    </template>
    <view v-else class="coupon-subtitle">当前没有售后记录</view>
  </view>

  <view
    v-else-if="currentNode.type === 'BottomNavigation'"
    class="bottom-nav-spacer"
    :data-node-id="currentNode.id"
    :data-node-type="currentNode.type"
    data-slot-label="底部导航区"
    data-drop-container="true"
  ></view>

  <view v-else class="block-unsupported yz-card" :style="normalizeStyle(currentNode.style)">
    <view class="unsupported-title">暂不支持的组件</view>
    <view class="unsupported-name">{{ unsupportedComponentLabel }}</view>
    <view class="unsupported-tip">管理端或后端已输出新的装修组件，请同步扩展客户端运行时注册表。</view>
  </view>
</template>

<script setup lang="ts">
import { computed, inject, onMounted, onUnmounted, provide, reactive, ref, watch } from 'vue';
import AppImage from './AppImage.vue';
import DynamicActivityFloorNav from './DynamicActivityFloorNav.vue';
import DynamicCategorySection from './DynamicCategorySection.vue';
import DynamicMarketingZoneSection from './DynamicMarketingZoneSection.vue';
import DynamicProductListSection from './DynamicProductListSection.vue';
import LikeButton from './LikeButton.vue';
import SchemaAddressEditor from './SchemaAddressEditor.vue';
import SchemaAddressBook from './SchemaAddressBook.vue';
import SchemaAfterSaleApplyForm from './SchemaAfterSaleApplyForm.vue';
import SchemaAfterSaleDetailCore from './SchemaAfterSaleDetailCore.vue';
import SchemaAfterSaleList from './SchemaAfterSaleList.vue';
import SchemaCartIcon from './SchemaCartIcon.vue';
import SchemaCartList from './SchemaCartList.vue';
import SchemaCheckoutCore from './SchemaCheckoutCore.vue';
import SchemaCouponCenter from './SchemaCouponCenter.vue';
import SchemaFeedbackForm from './SchemaFeedbackForm.vue';
import SchemaFavoritesList from './SchemaFavoritesList.vue';
import SchemaLoginPanel from './SchemaLoginPanel.vue';
import SchemaOrderList from './SchemaOrderList.vue';
import SchemaOrderDetailCore from './SchemaOrderDetailCore.vue';
import SchemaPointsCheckoutCore from './SchemaPointsCheckoutCore.vue';
import SchemaPointsMallCore from './SchemaPointsMallCore.vue';
import SchemaPointsProductDetailCore from './SchemaPointsProductDetailCore.vue';
import SchemaPointsRecordsCore from './SchemaPointsRecordsCore.vue';
import SchemaProfileEditor from './SchemaProfileEditor.vue';
import SchemaProductDetailCore from './SchemaProductDetailCore.vue';
import SchemaProductWidget from './SchemaProductWidget.vue';
import SchemaReturnShipmentForm from './SchemaReturnShipmentForm.vue';
import SchemaReviewSubmitCore from './SchemaReviewSubmitCore.vue';
import SchemaUserMenu from './SchemaUserMenu.vue';
import { storefrontApi } from '../api';
import { useDynamicCategoryPage } from '../composables/useDynamicCategoryPage';
import { useCustomerServiceChat } from '../composables/useCustomerServiceChat';
import { useDynamicProductList } from '../composables/useDynamicProductList';
import { useImageUpload } from '../composables/useImageUpload';
import { useProductActions } from '../composables/useProductActions';
import { resolveCached, isAbortError } from '../composables/dynamicData';
import { getRuntimeComponentLabel, isSupportedRuntimeComponentType } from '../runtime/componentRegistry';
import { useAuthStore } from '../stores/auth';
import { useNavigationStore } from '../stores/navigation';
import type { AfterSaleDetail, BackendPageNode, CouponTemplate, NavigationConfig, NavigationLink } from '../types';
import { request, DEFAULT_IMAGE_PLACEHOLDER, formatCurrency, normalizeAssetUrl } from '../utils/http';
import { logWarn } from '../utils/logger';
import { navigateByLink, openProductDetail, openStorePath } from '../utils/navigation';
import { startRealtimeOrderPayment } from '../utils/payment';

defineOptions({ name: 'DynamicPage' });

type FormFieldValue = string | number | boolean | Array<string | number> | null;
type FormValues = Record<string, FormFieldValue>;
type FieldOption = { label?: string; value?: string | number };
type NoticeMessage = { text: string; link?: NavigationLink };
type NormalizedNoticeMessage = { text: string; link?: NavigationLink };
type ButtonNodeProps = { text: string; link?: NavigationLink };
type TextNodeProps = { text: string; link?: NavigationLink };
type TagNodeProps = { text: string; color?: string; icon?: string; link?: NavigationLink };
type SearchBarNodeProps = { placeholder: string; searchButtonText: string; action: string; pagePath?: string; link?: NavigationLink };
type ScrollNoticeNodeProps = { source: 'api' | 'manual'; messages: NoticeMessage[]; speed: number };
type AfterSaleEntryNodeProps = { title: string; icon: string; supportedTypes: string[]; action: string; pagePath?: string; link?: NavigationLink };
type QuickEntryGridItem = { label: string; subtitle?: string; icon: string; link?: NavigationLink; badgeText?: string; badgeTone?: string; unreadCount?: number };
type ServiceGuaranteeItem = { title: string; description?: string; icon: string; action: string; link?: NavigationLink; modalTitle?: string; modalContent?: string };
type FloorNavItem = { label: string; targetId: string; subtitle?: string };
type RadioChangeEvent = { detail: { value?: string | number | boolean } };
type CheckboxChangeEvent = { detail: { value?: string[] } };
type SelectChangeEvent = { detail: { value?: string | number } };
type StyleMap = Record<string, string | number>;
type RuntimePageContext = {
  slug?: string;
  pageId?: number;
  navigation?: NavigationConfig | null;
  version?: number;
};
type FormFieldMeta = {
  id: string;
  name: string;
  label: string;
  required: boolean;
  type: string;
};
type FormRuntime = {
  values: FormValues;
  errors: Record<string, string>;
  getError: (name: string) => string;
  registerField: (field: FormFieldMeta, initialValue?: FormFieldValue) => void;
  unregisterField: (fieldId: string) => void;
  setValue: (name: string, value: FormFieldValue) => void;
  getValue: (name: string) => FormFieldValue | undefined;
  setError: (name: string, message?: string) => void;
  clearErrors: () => void;
  validate: () => boolean;
  reset: () => void;
};
type FormContextCarrier = {
  runtime: FormRuntime | null;
};

const FORM_FIELD_TYPES = ['Input', 'Textarea', 'Radio', 'Checkbox', 'Select', 'FormInput', 'FormTextarea', 'FormRadio', 'FormCheckbox', 'FormSelect', 'FormImageUpload'];

const FORM_CONTEXT_KEY = Symbol('dynamic-form-context');
const props = defineProps<{ schema?: BackendPageNode; node?: BackendPageNode; pageContext?: RuntimePageContext }>();
const authStore = useAuthStore();
const navigationStore = useNavigationStore();
const { quickAddByProductId } = useProductActions();
const { toggleChat } = useCustomerServiceChat();
const currentNode = computed(() => props.node || props.schema!);
const fallbackImage = DEFAULT_IMAGE_PLACEHOLDER;
const currentPageContext = computed<RuntimePageContext>(() => props.pageContext || {});
const currentPageVersion = computed(() => currentPageContext.value.version || 0);
const parentFormCarrier = inject<FormContextCarrier | null>(FORM_CONTEXT_KEY, null);
const unsupportedComponentLabel = computed(() => getRuntimeComponentLabel(String(currentNode.value.type || 'Unknown')));

watch(
  () => currentNode.value.type,
  (componentType) => {
    const rawType = String(componentType || '');
    if (!rawType || isSupportedRuntimeComponentType(rawType)) {
      return;
    }
    logWarn(`Unsupported schema component "${rawType}"`, { nodeId: currentNode.value.id });
  },
  { immediate: true },
);

function createFormRuntime(): FormRuntime {
  const values = reactive<FormValues>({});
  const errors = reactive<Record<string, string>>({});
  const fieldRegistry = reactive<Record<string, FormFieldMeta>>({});
  const fieldInitialValues = reactive<Record<string, FormFieldValue>>({});
  const errorVersion = ref(0);
  const bumpErrors = () => {
    errorVersion.value += 1;
  };
  return {
    values,
    errors,
    getError(name) {
      void errorVersion.value;
      return errors[name] || '';
    },
    registerField(field, initialValue) {
      fieldRegistry[field.id] = field;
      fieldInitialValues[field.name] = initialValue === undefined ? '' : initialValue;
      if (values[field.name] === undefined && initialValue !== undefined) {
        values[field.name] = initialValue;
      }
    },
    unregisterField(fieldId) {
      const field = fieldRegistry[fieldId];
      if (field) {
        delete fieldInitialValues[field.name];
      }
      delete fieldRegistry[fieldId];
    },
    setValue(name, value) {
      values[name] = value;
      if (errors[name]) {
        delete errors[name];
        bumpErrors();
      }
    },
    getValue(name) {
      return values[name];
    },
    setError(name, message) {
      if (message) {
        errors[name] = message;
        bumpErrors();
        return;
      }
      if (errors[name]) {
        delete errors[name];
        bumpErrors();
      }
    },
    clearErrors() {
      if (!Object.keys(errors).length) {
        return;
      }
      Object.keys(errors).forEach((key) => delete errors[key]);
      bumpErrors();
    },
    validate() {
      if (Object.keys(errors).length) {
        Object.keys(errors).forEach((key) => delete errors[key]);
        bumpErrors();
      }
      let valid = true;
      Object.values(fieldRegistry).forEach((field) => {
        if (!field.required) {
          return;
        }
        const value = values[field.name];
        const emptyArray = Array.isArray(value) && value.length === 0;
        const emptyValue = value === undefined || value === null || value === '' || emptyArray;
        if (emptyValue) {
          errors[field.name] = `${field.label || field.name}为必填项`;
          valid = false;
        }
      });
      if (!valid) {
        bumpErrors();
      }
      return valid;
    },
    reset() {
      const hadErrors = Object.keys(errors).length > 0;
      Object.keys(errors).forEach((key) => delete errors[key]);
      Object.keys(values).forEach((key) => delete values[key]);
      Object.values(fieldRegistry).forEach((field) => {
        const initialValue = fieldInitialValues[field.name];
        values[field.name] = Array.isArray(initialValue) ? [...initialValue] : initialValue;
      });
      if (hadErrors) {
        bumpErrors();
      }
    },
  };
}

const ownedFormRuntime = ref<FormRuntime | null>(null);
const formContextCarrier = reactive<FormContextCarrier>({
  runtime: parentFormCarrier?.runtime || null,
});
provide(FORM_CONTEXT_KEY, formContextCarrier);
watch(
  () => currentNode.value.type,
  (componentType) => {
    if (componentType === 'Form') {
      ownedFormRuntime.value = ownedFormRuntime.value || createFormRuntime();
      formContextCarrier.runtime = ownedFormRuntime.value;
      return;
    }
    ownedFormRuntime.value = null;
    formContextCarrier.runtime = parentFormCarrier?.runtime || null;
  },
  { immediate: true },
);
const localFormContext = computed(() => (currentNode.value.type === 'Form' ? ownedFormRuntime.value : null));
const activeFormContext = computed(() => formContextCarrier.runtime);

const slides = computed(() =>
  (Array.isArray(currentNode.value.props.slides) ? currentNode.value.props.slides : []).map((slide) => ({
    ...slide,
    image: normalizeAssetUrl(typeof slide?.image === 'string' ? slide.image : slide?.imageUrl) || fallbackImage,
    src: normalizeAssetUrl(typeof slide?.src === 'string' ? slide.src : slide?.imageUrl) || fallbackImage,
  })),
);
const nodeImageSrc = computed(() => normalizeAssetUrl(typeof currentNode.value.props.src === 'string' ? currentNode.value.props.src : null) || fallbackImage);
const noticeMessages = ref<NoticeMessage[]>([]);
const searchKeyword = ref('');
const countdownText = ref('00:00:00');
const countdownParts = computed(() => {
  const parts = String(countdownText.value || '00:00:00').split(':');
  const normalized = [parts[0] || '00', parts[1] || '00', parts[2] || '00'].map((value) => String(value).padStart(2, '0'));
  return normalized as [string, string, string];
});
const couponTemplate = ref<CouponTemplate | null>(null);
const couponLoading = ref(false);
const couponError = ref('');
const couponClaimLoading = ref(false);
const standaloneUploadImages = ref<string[]>([]);
const latestAfterSale = ref<AfterSaleDetail | null>(null);
const afterSaleLoading = ref(false);
const afterSaleError = ref('');
const navigationConfig = ref<NavigationConfig | null>(currentPageContext.value.navigation || null);
const navigationLoading = ref(false);
const navigationError = ref('');
const formSubmitting = ref(false);
const formSubmitError = ref('');
const formSubmitSuccess = ref('');
let countdownTimer: ReturnType<typeof setInterval> | null = null;
let noticeAbortController: AbortController | null = null;
let couponAbortController: AbortController | null = null;
let navigationAbortController: AbortController | null = null;

const fieldOptions = computed<FieldOption[]>(() => (Array.isArray(currentNode.value.props.options) ? fieldOptionsFromNode(currentNode.value.props.options) : []));
const buttonNodeProps = computed<ButtonNodeProps>(() => ({
  text: toStringValue(currentNode.value.props.text, '按钮'),
  link: asNavigationLink(currentNode.value.props.link)
    || (typeof currentNode.value.props.pagePath === 'string' && currentNode.value.props.pagePath
      ? { type: 'page', value: currentNode.value.props.pagePath }
      : undefined),
}));
const textNodeProps = computed<TextNodeProps>(() => ({
  text: toStringValue(currentNode.value.props.text, ''),
  link: asNavigationLink(currentNode.value.props.link)
    || (typeof currentNode.value.props.pagePath === 'string' && currentNode.value.props.pagePath
      ? { type: 'page', value: currentNode.value.props.pagePath }
      : undefined),
}));
const textNodeLink = computed(() => textNodeProps.value.link);
const tagNodeProps = computed<TagNodeProps>(() => ({
  text: toStringValue(currentNode.value.props.text, '标签'),
  color: typeof currentNode.value.props.color === 'string' ? currentNode.value.props.color : undefined,
  icon: typeof currentNode.value.props.icon === 'string' ? currentNode.value.props.icon : undefined,
  link: asNavigationLink(currentNode.value.props.link)
    || (typeof currentNode.value.props.pagePath === 'string' && currentNode.value.props.pagePath
      ? { type: 'page', value: currentNode.value.props.pagePath }
      : undefined),
}));
const searchBarProps = computed<SearchBarNodeProps>(() => ({
  placeholder: toStringValue(currentNode.value.props.placeholder, '搜索商品'),
  searchButtonText: toStringValue(currentNode.value.props.searchButtonText, '搜索'),
  action: toStringValue(currentNode.value.props.action, 'search'),
  pagePath: typeof currentNode.value.props.pagePath === 'string' ? currentNode.value.props.pagePath : undefined,
  link: asNavigationLink(currentNode.value.props.link),
}));
const noticeNodeProps = computed<ScrollNoticeNodeProps>(() => ({
  source: currentNode.value.props.source === 'api' ? 'api' : 'manual',
  messages: normalizeNoticeMessages(currentNode.value.props.messages),
  speed: Math.max(1500, Number(currentNode.value.props.speed || 2500) || 2500),
}));
const countdownTitle = computed(() => String(currentNode.value.props.title || '倒计时'));
const sectionTitle = computed(() => String(currentNode.value.props.title || (currentNode.value.type === 'CategoryPage' ? '商品分类' : '商品推荐')));
const submitButtonText = computed(() => String(currentNode.value.props.submitText || '提交'));
const standaloneUploadLabel = computed(() => String(currentNode.value.props.label || '图片上传'));
const paymentButtonText = computed(() => String(currentNode.value.props.text || currentNode.value.props.buttonText || '立即支付'));
const afterSaleEntryProps = computed<AfterSaleEntryNodeProps>(() => ({
  title: toStringValue(currentNode.value.props.title, '申请售后'),
  icon: toStringValue(currentNode.value.props.icon, 'service'),
  supportedTypes: toStringArray(currentNode.value.props.supportedTypes),
  action: toStringValue(currentNode.value.props.action, 'default'),
  pagePath: typeof currentNode.value.props.pagePath === 'string' ? currentNode.value.props.pagePath : undefined,
  link: asNavigationLink(currentNode.value.props.link),
}));
const couponAction = computed(() => String(currentNode.value.props.action || 'claim'));
const couponLink = computed<NavigationLink | undefined>(() => {
  const directLink = asNavigationLink(currentNode.value.props.link);
  if (directLink) {
    return directLink;
  }
  return typeof currentNode.value.props.pagePath === 'string' && currentNode.value.props.pagePath
    ? { type: 'page', value: currentNode.value.props.pagePath }
    : undefined;
});
const noticeDefaultLink = computed<NavigationLink | undefined>(() => {
  const directLink = asNavigationLink(currentNode.value.props.link);
  if (directLink) {
    return directLink;
  }
  return typeof currentNode.value.props.pagePath === 'string' && currentNode.value.props.pagePath
    ? { type: 'page', value: currentNode.value.props.pagePath }
    : undefined;
});
const imageNodeLink = computed<NavigationLink | undefined>(() => {
  const directLink = asNavigationLink(currentNode.value.props.link);
  if (directLink) {
    return directLink;
  }
  return typeof currentNode.value.props.pagePath === 'string' && currentNode.value.props.pagePath
    ? { type: 'page', value: currentNode.value.props.pagePath }
    : undefined;
});
const likeButtonAction = computed(() => String(currentNode.value.props.action || 'likeOnly'));
const likeButtonLink = computed<NavigationLink | undefined>(() => {
  const directLink = asNavigationLink(currentNode.value.props.link);
  if (directLink) {
    return directLink;
  }
  return typeof currentNode.value.props.pagePath === 'string' && currentNode.value.props.pagePath
    ? { type: 'page', value: currentNode.value.props.pagePath }
    : undefined;
});
const noticeInterval = computed(() => noticeNodeProps.value.speed);
const pickerLabels = computed(() => fieldOptions.value.map((option) => option.label || option.value || '未命名选项'));
const fieldName = computed(() => String(currentNode.value.props.name || ''));
const fieldLabel = computed(() => String(currentNode.value.props.label || fieldName.value || '未命名字段'));
const fieldPlaceholder = computed(() => String(currentNode.value.props.placeholder || ''));
const fieldErrorText = computed(() => (fieldName.value && activeFormContext.value ? activeFormContext.value.getError(fieldName.value) : ''));
const fieldDisplayValue = computed(() => {
  if (!fieldName.value || !activeFormContext.value) return '';
  const value = activeFormContext.value.getValue(fieldName.value);
  return Array.isArray(value) ? value.join(', ') : value || '';
});
const radioValue = computed(() => String((fieldName.value && activeFormContext.value?.getValue(fieldName.value)) || ''));
const fieldMaxImages = computed(() => Math.max(1, Number(currentNode.value.props.maxImages || 6)));
const uploadedFieldImages = computed<string[]>(() => {
  const value = fieldName.value && activeFormContext.value ? activeFormContext.value.getValue(fieldName.value) : [];
  return Array.isArray(value) ? value.map((item) => String(item)) : [];
});
const checkboxValues = computed<string[]>(() => {
  const value = fieldName.value && activeFormContext.value ? activeFormContext.value.getValue(fieldName.value) : [];
  return Array.isArray(value) ? value.map((item) => String(item)) : [];
});
const fieldTextValue = computed<string>({
  get: () => {
    if (!fieldName.value || !activeFormContext.value) {
      return '';
    }
    const value = activeFormContext.value.getValue(fieldName.value);
    return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
  },
  set: (value: string) => {
    if (fieldName.value && activeFormContext.value) {
      activeFormContext.value.setValue(fieldName.value, value);
    }
  },
});
const standaloneMaxCount = computed(() => Math.max(1, Number(currentNode.value.props.maxCount || 3)));
const {
  loading: fieldUploadLoading,
  choose: chooseFieldImages,
  remove: removeUploadedFieldImage,
  preview: previewFieldImages,
} = useImageUpload({
  max: fieldMaxImages,
  upload: storefrontApi.uploadFeedbackImage,
  store: {
    getImages: () => uploadedFieldImages.value,
    setImages: (images) => {
      if (fieldName.value && activeFormContext.value) {
        activeFormContext.value.setValue(fieldName.value, images);
      }
    },
  },
});
const {
  loading: standaloneUploadLoading,
  choose: chooseStandaloneImages,
  remove: removeStandaloneImage,
  preview: previewStandaloneImages,
} = useImageUpload({
  max: standaloneMaxCount,
  upload: storefrontApi.uploadFeedbackImage,
  store: {
    getImages: () => standaloneUploadImages.value,
    setImages: (images) => {
      standaloneUploadImages.value = images;
    },
  },
});
const {
  productItems,
  loadingProducts,
  loadingMoreProducts,
  productError,
  productLayout,
  productDisplayStyle,
  productBadgeDisplay,
  productPriceDisplay,
  productSkeletonItems,
  canLoadMoreProducts,
  goList,
  loadMoreProducts,
  retryProducts,
} = useDynamicProductList({
  enabled: computed(() => currentNode.value.type === 'ProductList'),
  nodeProps: computed(() => currentNode.value.props as Record<string, unknown>),
  currentPageVersion,
});
const {
  categoryTree,
  categoryProducts,
  loadingCategories,
  loadingCategoryProducts,
  categoryError,
  categoryProductsError,
  activeCategoryId,
  categoryMode,
  categorySkeletonItems,
  displayCategories,
  openCategoryItem,
  pickCategory,
  retryCategories,
  retryCategoryProducts,
} = useDynamicCategoryPage({
  enabled: computed(() => currentNode.value.type === 'CategoryPage'),
  nodeProps: computed(() => currentNode.value.props as Record<string, unknown>),
  currentPageVersion,
});
const couponTitle = computed(() => couponTemplate.value?.name || currentNode.value.props.title || currentNode.value.props.couponCode || '优惠券');
const couponSubtitle = computed(() => couponTemplate.value?.description || currentNode.value.props.subtitle || '领取优惠券，购物更划算');
const couponButtonText = computed(() => String(currentNode.value.props.buttonText || '立即领取'));
const couponValueText = computed(() => {
  if (!couponTemplate.value) return currentNode.value.props.subtitle || '以页面说明为准';
  if (couponTemplate.value.type === 'rate') {
    return `${couponTemplate.value.value} 折`;
  }
  return money(couponTemplate.value.value);
});
const couponConditionText = computed(() => {
  if (!couponTemplate.value) return '以页面规则为准';
  const threshold = Number(couponTemplate.value.min_order_amount || 0);
  return threshold > 0 ? `满 ${money(threshold)} 可用` : '无门槛使用';
});
const couponValidityText = computed(() => {
  if (!couponTemplate.value) return '以领取后展示为准';
  return `领取后 ${couponTemplate.value.valid_days} 天内有效`;
});
const gridStyle = computed(() => ({
  ...normalizeStyle(currentNode.value.style),
  display: 'grid',
  gap: '12px',
  gridTemplateColumns: `repeat(${Number(currentNode.value.props.columns || 2)}, minmax(0, 1fr))`,
}));
const quickEntryTitle = computed(() => String(currentNode.value.props.title || '快捷入口'));
const quickEntryVariant = computed(() => toPresetVariant(currentNode.value.props.variant, 'card'));
const quickEntryItems = computed<QuickEntryGridItem[]>(() => {
  if (!Array.isArray(currentNode.value.props.items)) {
    return [];
  }
  return currentNode.value.props.items.reduce<QuickEntryGridItem[]>((items, item) => {
      if (!item || typeof item !== 'object') {
        return items;
      }
      const record = item as Record<string, unknown>;
      const label = toStringValue(record.label, '');
      if (!label) {
        return items;
      }
      items.push({
        label,
        subtitle: typeof record.subtitle === 'string' ? record.subtitle : undefined,
        icon: toStringValue(record.icon, '入口'),
        badgeText: typeof record.badgeText === 'string' ? record.badgeText : undefined,
        badgeTone: typeof record.badgeTone === 'string' ? record.badgeTone : undefined,
        unreadCount: toPositiveInteger(record.unreadCount),
        link: asNavigationLink(record.link) || (typeof record.pagePath === 'string' && record.pagePath ? { type: 'page', value: record.pagePath } : undefined),
      });
      return items;
    }, []);
});
const quickEntryGridStyle = computed(() => ({
  display: 'grid',
  gap: '12px',
  gridTemplateColumns: `repeat(${Math.max(2, Math.min(Number(currentNode.value.props.columns || 4), 4))}, minmax(0, 1fr))`,
}));
const serviceGuaranteeTitle = computed(() => String(currentNode.value.props.title || '服务保障'));
const serviceGuaranteeVariant = computed(() => toPresetVariant(currentNode.value.props.variant, 'card'));
const serviceGuaranteeItems = computed<ServiceGuaranteeItem[]>(() => {
  if (!Array.isArray(currentNode.value.props.items)) {
    return [];
  }
  return currentNode.value.props.items.reduce<ServiceGuaranteeItem[]>((items, item) => {
      if (!item || typeof item !== 'object') {
        return items;
      }
      const record = item as Record<string, unknown>;
      const title = toStringValue(record.title, '');
      if (!title) {
        return items;
      }
      items.push({
        title,
        description: typeof record.description === 'string' ? record.description : undefined,
        icon: toStringValue(record.icon, '保障'),
        action: toStringValue(record.action, 'none'),
        link: asNavigationLink(record.link) || (typeof record.pagePath === 'string' && record.pagePath ? { type: 'page', value: record.pagePath } : undefined),
        modalTitle: typeof record.modalTitle === 'string' ? record.modalTitle : undefined,
        modalContent: typeof record.modalContent === 'string' ? record.modalContent : undefined,
      });
      return items;
    }, []);
});
const serviceGuaranteeGridStyle = computed(() => ({
  display: 'grid',
  gap: '12px',
  gridTemplateColumns: `repeat(${Math.max(2, Math.min(Number(currentNode.value.props.columns || 4), 4))}, minmax(0, 1fr))`,
}));
const floorNavTitle = computed(() => String(currentNode.value.props.title || '活动楼层'));
const floorNavItems = computed<FloorNavItem[]>(() => {
  if (!Array.isArray(currentNode.value.props.items)) {
    return [];
  }
  return currentNode.value.props.items.reduce<FloorNavItem[]>((items, item) => {
      if (!item || typeof item !== 'object') {
        return items;
      }
      const record = item as Record<string, unknown>;
      const label = toStringValue(record.label, '');
      const targetId = toStringValue(record.targetId, '');
      if (!label || !targetId) {
        return items;
      }
      items.push({
        label,
        targetId,
        subtitle: typeof record.subtitle === 'string' ? record.subtitle : undefined,
      });
      return items;
    }, []);
});
const activePageContext = computed<RuntimePageContext>(() => {
  if (currentNode.value.type !== 'Page') {
    return currentPageContext.value;
  }
  return {
    slug: currentPageContext.value.slug || (currentNode.value.props.route ? String(currentNode.value.props.route) : undefined),
    pageId: currentPageContext.value.pageId,
    navigation: currentPageContext.value.navigation,
    version: currentPageContext.value.version,
  };
});

function fieldOptionsFromNode(options: unknown[]): FieldOption[] {
  return options.map((option) => ((option && typeof option === 'object') ? (option as FieldOption) : { label: String(option), value: String(option) }));
}

function toStringValue(value: unknown, fallback: string) {
  return typeof value === 'string' && value ? value : fallback;
}

function toPositiveInteger(value: unknown) {
  const numericValue = Number(value);
  return Number.isFinite(numericValue) && numericValue > 0 ? Math.max(0, Math.floor(numericValue)) : 0;
}

function toPresetVariant(value: unknown, fallback: 'simple' | 'card' | 'outline' | 'brand') {
  return ['simple', 'card', 'outline', 'brand'].includes(String(value || '')) ? String(value) : fallback;
}

function resolvePresetIcon(icon: unknown) {
  switch (String(icon || '')) {
    case 'order':
      return '单';
    case 'coupon':
      return '券';
    case 'favorite':
      return '藏';
    case 'address':
      return '址';
    case 'shield':
      return '保';
    case 'truck':
      return '发';
    case 'refresh':
      return '退';
    case 'service':
      return '客';
    case 'gift':
      return '礼';
    case 'cart':
      return '车';
    case 'home':
      return '首';
    case 'grid':
      return '格';
    case 'user':
      return '我';
    default:
      return toStringValue(icon, '图').slice(0, 1);
  }
}

function formatBadgeCount(value?: number) {
  const count = Number(value || 0);
  if (!Number.isFinite(count) || count <= 0) {
    return '';
  }
  return count > 99 ? '99+' : String(count);
}

async function handleServiceGuaranteeItem(item: ServiceGuaranteeItem) {
  if (item.action === 'modal') {
    await uni.showModal({
      title: item.modalTitle || item.title,
      content: item.modalContent || item.description || '暂无更多说明',
      showCancel: false,
      confirmText: '知道了',
    });
    return;
  }
  if (item.action === 'contactService') {
    await toggleChat();
    return;
  }
  if (item.action === 'navigate' && item.link) {
    handleLink(item.link);
  }
}

function validateFormChildren() {
  if (!localFormContext.value || currentNode.value.type !== 'Form') {
    return false;
  }
  localFormContext.value.clearErrors();
  let valid = true;
  const walk = (nodes: BackendPageNode[]) => {
    nodes.forEach((node) => {
      if (FORM_FIELD_TYPES.includes(String(node.type || ''))) {
        const name = String(node.props?.name || '');
        if (name) {
          const required = Boolean(node.props?.required);
          const label = String(node.props?.label || name);
          const value = localFormContext.value?.getValue(name);
          const emptyArray = Array.isArray(value) && value.length === 0;
          const emptyValue = value === undefined || value === null || value === '' || emptyArray;
          if (required && emptyValue) {
            localFormContext.value?.setError(name, `${label}为必填项`);
            valid = false;
          }
        }
      }
      if (Array.isArray(node.children) && node.children.length) {
        walk(node.children);
      }
    });
  };
  walk(Array.isArray(currentNode.value.children) ? currentNode.value.children : []);
  return valid;
}

function toStringArray(value: unknown) {
  if (!Array.isArray(value)) {
    return [] as string[];
  }
  return value.map((item) => String(item)).filter(Boolean);
}

function normalizeNoticeMessages(value: unknown): NoticeMessage[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value
    .map<NormalizedNoticeMessage | null>((item) => {
      if (!item || typeof item !== 'object') {
        return null;
      }
      const record = item as Record<string, unknown>;
      const text = toStringValue(record.text ?? record.content, '');
      if (!text) {
        return null;
      }
      return {
        text,
        link: asNavigationLink(record.link) || (typeof record.pagePath === 'string' && record.pagePath ? { type: 'page', value: record.pagePath } : undefined),
      };
    })
    .filter((item): item is NormalizedNoticeMessage => item !== null);
}

function normalizeStyle(style?: StyleMap) {
  return style || {};
}

function money(value?: string | number | null) {
  return formatCurrency(value);
}

function handleLink(link?: NavigationLink) {
  navigateByLink(link);
}

function asNavigationLink(value: unknown): NavigationLink | undefined {
  if (!value || typeof value !== 'object') {
    return undefined;
  }
  const candidate = value as Partial<NavigationLink>;
  if (typeof candidate.type !== 'string' || typeof candidate.value !== 'string') {
    return undefined;
  }
  return { type: candidate.type as NavigationLink['type'], value: candidate.value };
}

function resolveLikeTargetType(value: unknown): 'product' | 'review' | 'post' {
  return value === 'product' || value === 'post' ? value : 'review';
}

function resolveLikeIcon(value: unknown): 'heart' | 'thumb' {
  return value === 'thumb' ? 'thumb' : 'heart';
}

function handleNoticeClick(message: NoticeMessage) {
  if (message.link) {
    handleLink(message.link);
    return;
  }
  handleLink(noticeDefaultLink.value);
}

const afterSaleSupportedText = computed(() => {
  return afterSaleEntryProps.value.supportedTypes.length ? afterSaleEntryProps.value.supportedTypes.join(' / ') : 'refund / return_refund / exchange';
});

function openDetail(productId: number) {
  openProductDetail(productId);
}

function goSearch() {
  if (!searchKeyword.value) return;
  const targetLink = searchBarProps.value.link || (searchBarProps.value.pagePath ? { type: 'page', value: searchBarProps.value.pagePath } : undefined);
  if (searchBarProps.value.action === 'navigate' && targetLink) {
    if (targetLink.type === 'page' || targetLink.type === 'url') {
      const separator = targetLink.value.includes('?') ? '&' : '?';
      navigateByLink({
        ...targetLink,
        value: `${targetLink.value}${separator}keyword=${encodeURIComponent(searchKeyword.value)}`,
      });
      return;
    }
    navigateByLink(targetLink);
    return;
  }
  openStorePath(`/goods/list?keyword=${encodeURIComponent(searchKeyword.value)}`);
}

async function quickAdd(productId: number) {
  await quickAddByProductId(productId);
}

function handleLikeButtonChange() {
  if (likeButtonAction.value === 'likeThenNavigate' && likeButtonLink.value) {
    handleLink(likeButtonLink.value);
  }
}

function openAfterSaleEntry() {
  const targetLink = afterSaleEntryProps.value.link || (afterSaleEntryProps.value.pagePath ? { type: 'page', value: afterSaleEntryProps.value.pagePath } : undefined);
  if (afterSaleEntryProps.value.action === 'navigate' && targetLink) {
    handleLink(targetLink);
    return;
  }
  if (afterSaleEntryProps.value.link) {
    handleLink(afterSaleEntryProps.value.link);
    return;
  }
  if (!authStore.loggedIn) {
    uni.navigateTo({ url: '/pages/login/index' });
    return;
  }
  uni.navigateTo({ url: '/pages/after-sale/list' });
}

async function loadNotices() {
  if (currentNode.value.type !== 'ScrollNotice') return;
  noticeAbortController?.abort();
  noticeAbortController = new AbortController();
  if (noticeNodeProps.value.source === 'api') {
    try {
      const announcements = await resolveCached('announcements:enabled', () => storefrontApi.listAnnouncements(noticeAbortController?.signal));
      noticeMessages.value = announcements.map((item) => ({ text: item.content, link: item.link || undefined }));
      return;
    } catch (error) {
      if (!isAbortError(error)) {
        noticeMessages.value = [];
      }
      return;
    }
  }
  noticeMessages.value = noticeNodeProps.value.messages;
}

async function loadLatestAfterSale(force = false) {
  if (currentNode.value.type !== 'AfterSaleProgress') {
    return;
  }
  if (!authStore.loggedIn) {
    latestAfterSale.value = null;
    afterSaleError.value = '登录后可查看售后进度';
    return;
  }
  try {
    afterSaleLoading.value = true;
    afterSaleError.value = '';
    const list = await resolveCached(
      `after-sale:latest:${authStore.profile?.user_id || 'guest'}:${currentPageVersion.value}`,
      () => storefrontApi.listAfterSales({ page: 1, page_size: 1 }),
      { force },
    );
    const latest = list?.items?.[0];
    if (!latest) {
      latestAfterSale.value = null;
      return;
    }
    latestAfterSale.value = await storefrontApi.getAfterSale(latest.id);
  } catch (error) {
    if (!isAbortError(error)) {
      afterSaleError.value = error instanceof Error ? error.message : '售后进度加载失败';
      latestAfterSale.value = null;
    }
  } finally {
    afterSaleLoading.value = false;
  }
}

function resetFormFeedback() {
  formSubmitting.value = false;
  formSubmitError.value = '';
  formSubmitSuccess.value = '';
}

function resolveCountdownTimestamp(value: unknown) {
  if (typeof value === 'number') return value;
  if (typeof value === 'string' && value) return new Date(value).getTime();
  return new Date(Date.now() + 24 * 60 * 60 * 1000).getTime();
}

function startCountdown() {
  const update = () => {
    const diff = resolveCountdownTimestamp(currentNode.value.props.endTime) - Date.now();
    if (diff <= 0) {
      countdownText.value = '00:00:00';
      return;
    }
    const totalSeconds = Math.floor(diff / 1000);
    const hours = String(Math.floor(totalSeconds / 3600)).padStart(2, '0');
    const minutes = String(Math.floor((totalSeconds % 3600) / 60)).padStart(2, '0');
    const seconds = String(totalSeconds % 60).padStart(2, '0');
    countdownText.value = `${hours}:${minutes}:${seconds}`;
  };
  update();
  countdownTimer = setInterval(update, 1000);
}

async function loadCoupon(force = false) {
  if (!['CouponCard', 'CouponBanner'].includes(currentNode.value.type)) return;
  const templateId = Number(currentNode.value.props.couponTemplateId || 0);
  if (!templateId) {
    couponTemplate.value = null;
    couponError.value = '';
    return;
  }
  couponAbortController?.abort();
  couponAbortController = new AbortController();
  couponLoading.value = true;
  couponError.value = '';
  try {
    couponTemplate.value = await resolveCached(
      `coupon-template:${templateId}`,
      () => storefrontApi.getCouponTemplate(templateId, couponAbortController?.signal),
      { force },
    );
  } catch (error) {
    if (!isAbortError(error)) {
      couponTemplate.value = null;
      couponError.value = error instanceof Error ? error.message : '优惠券加载失败';
    }
  } finally {
    couponLoading.value = false;
  }
}

async function claimCoupon() {
  if (couponAction.value === 'navigate' && couponLink.value) {
    handleLink(couponLink.value);
    return;
  }
  const templateId = Number(currentNode.value.props.couponTemplateId || 0);
  if (!templateId) {
    if (couponLink.value) {
      handleLink(couponLink.value);
      return;
    }
    uni.showToast({ title: '请先配置优惠券模板', icon: 'none' });
    return;
  }
  if (!authStore.loggedIn) {
    uni.navigateTo({ url: '/pages/login/index' });
    return;
  }
  if (couponClaimLoading.value) {
    return;
  }
  try {
    couponClaimLoading.value = true;
    await storefrontApi.claimCouponTemplate(templateId);
    uni.showToast({ title: '领取成功', icon: 'none' });
  } catch (error) {
    uni.showToast({ title: error instanceof Error ? error.message : '领取失败', icon: 'none' });
  } finally {
    couponClaimLoading.value = false;
  }
}

function resolveFieldInitialValue() {
  if (['Checkbox', 'FormCheckbox', 'FormImageUpload'].includes(currentNode.value.type)) return [];
  const defaultValue = currentNode.value.props.defaultValue;
  if (typeof defaultValue === 'string' || typeof defaultValue === 'number' || typeof defaultValue === 'boolean' || defaultValue === null) {
    return defaultValue;
  }
  if (Array.isArray(defaultValue)) {
    if (defaultValue.every((item) => typeof item === 'number')) {
      return defaultValue as number[];
    }
    return defaultValue.filter((item): item is string => typeof item === 'string');
  }
  return '';
}

function registerCurrentField() {
  if (!activeFormContext.value || !fieldName.value) {
    return;
  }
  if (!FORM_FIELD_TYPES.includes(currentNode.value.type)) {
    return;
  }
  activeFormContext.value.registerField(
    {
      id: currentNode.value.id,
      name: fieldName.value,
      label: fieldLabel.value,
      required: Boolean(currentNode.value.props.required),
      type: currentNode.value.type,
    },
    resolveFieldInitialValue(),
  );
}

function onRadioChange(event: RadioChangeEvent) {
  if (fieldName.value && activeFormContext.value) {
    activeFormContext.value.setValue(fieldName.value, (event.detail.value as string | number | boolean) ?? '');
  }
}

function onCheckboxChange(event: CheckboxChangeEvent) {
  if (fieldName.value && activeFormContext.value) {
    activeFormContext.value.setValue(fieldName.value, event.detail.value || []);
  }
}

function onSelectChange(event: SelectChangeEvent) {
  if (!fieldName.value || !activeFormContext.value) return;
  const index = Number(event.detail.value || 0);
  const option = fieldOptions.value[index];
  if (currentNode.value.props.mode === 'multiple') {
    const value = option ? [String(option.value || option.label || '')] : [];
    activeFormContext.value.setValue(fieldName.value, value);
    return;
  }
  activeFormContext.value.setValue(fieldName.value, String(option?.value || option?.label || ''));
}

async function submitForm() {
  if (!localFormContext.value || formSubmitting.value) {
    return;
  }
  formSubmitError.value = '';
  formSubmitSuccess.value = '';
  if (!validateFormChildren()) {
    formSubmitError.value = '请完善必填项';
    return;
  }
  const payload = {
    page_slug: activePageContext.value.slug || null,
    page_id: activePageContext.value.pageId || null,
    form_id: currentNode.value.id,
    form_title: currentNode.value.props.title ? String(currentNode.value.props.title) : null,
    data: { ...localFormContext.value.values },
  };
  const action = (currentNode.value.props.action && typeof currentNode.value.props.action === 'object'
    ? currentNode.value.props.action
    : {}) as { type?: string; url?: string; value?: string; method?: string };
  const actionUrl = action.url || action.value;
  const method = String(action.method || 'POST').toUpperCase() as 'POST' | 'PUT' | 'PATCH';
  try {
    formSubmitting.value = true;
    if (action.type === 'navigate' && actionUrl) {
      uni.showModal({ title: '提交预览', content: JSON.stringify(payload.data, null, 2), showCancel: false });
      handleLink({ type: 'page', value: String(actionUrl) });
      formSubmitSuccess.value = '提交成功';
      return;
    }
    if (actionUrl && action.type === 'api') {
      await request({ url: String(actionUrl), method, data: payload.data });
    } else {
      await storefrontApi.submitForm(payload);
    }
    formSubmitSuccess.value = '提交成功';
    uni.showToast({ title: '已提交', icon: 'none' });
  } catch (error) {
    formSubmitError.value = error instanceof Error ? error.message : '提交失败';
  } finally {
    formSubmitting.value = false;
  }
}

async function processPayment() {
  if (!authStore.loggedIn) {
    uni.navigateTo({ url: '/pages/login/index' });
    return;
  }
  const orderId = Number(uni.getStorageSync('last_order_id') || 0);
  if (!orderId) {
    uni.showToast({ title: '暂无可支付订单', icon: 'none' });
    return;
  }
  const payment = await startRealtimeOrderPayment(orderId);
  if (!payment) {
    return;
  }
  uni.showToast({ title: '支付成功', icon: 'none' });
  uni.navigateTo({ url: `/pages/order/detail?id=${orderId}` });
}

async function loadNavigation(force = false) {
  if (currentNode.value.type !== 'BottomNavigation') return;
  const source = currentNode.value.props.source === 'page' ? 'page' : 'manual';
  if (source === 'manual') {
    navigationConfig.value = {
      tabs: Array.isArray(currentNode.value.props.tabs) ? currentNode.value.props.tabs : [],
      activeColor: String(currentNode.value.props.activeColor || '#ee0a24'),
      inactiveColor: String(currentNode.value.props.inactiveColor || '#999999'),
      defaultActive: Number(currentNode.value.props.defaultActive || 0),
      backgroundColor: String(currentNode.value.props.backgroundColor || '#ffffff'),
    };
      navigationStore.applyNavigation(navigationConfig.value, 'schema', currentNode.value.id);
    return;
  }
  const pageId = Number(currentNode.value.props.pageId || activePageContext.value.pageId || 0);
  if (!pageId && currentPageContext.value.navigation) {
    navigationConfig.value = currentPageContext.value.navigation;
      navigationStore.applyNavigation(navigationConfig.value, 'schema', currentNode.value.id);
    return;
  }
  if (!pageId) {
    navigationError.value = '页面导航缺少页面编号';
    navigationStore.resetNavigation();
    return;
  }
  navigationAbortController?.abort();
  navigationAbortController = new AbortController();
  navigationLoading.value = true;
  navigationError.value = '';
  try {
    const resolvedNavigation = await resolveCached(
      `navigation:${pageId}:${currentPageVersion.value}`,
      () => storefrontApi.getPublishedPageNavigation(pageId, navigationAbortController?.signal),
      { force },
    );
    navigationConfig.value = resolvedNavigation ?? null;
    navigationStore.applyNavigation(navigationConfig.value, 'schema', currentNode.value.id);
  } catch (error) {
    if (!isAbortError(error)) {
      navigationError.value = error instanceof Error ? error.message : '页面导航加载失败';
      navigationConfig.value = currentPageContext.value.navigation || null;
      navigationStore.applyNavigation(navigationConfig.value, 'schema', currentNode.value.id);
    }
  } finally {
    navigationLoading.value = false;
  }
}

watch(
  () => currentNode.value.type,
  () => {
    if (countdownTimer) {
      clearInterval(countdownTimer);
      countdownTimer = null;
    }
    if (currentNode.value.type === 'ScrollNotice') void loadNotices();
    if (currentNode.value.type === 'CountdownTimer') startCountdown();
    if (currentNode.value.type === 'BottomNavigation') void loadNavigation();
    if (['CouponCard', 'CouponBanner'].includes(currentNode.value.type)) void loadCoupon();
    if (currentNode.value.type === 'AfterSaleProgress') void loadLatestAfterSale();
  },
  { immediate: true },
);

watch(
  () => currentNode.value.props,
  () => {
    if (['CouponCard', 'CouponBanner'].includes(currentNode.value.type)) void loadCoupon(true);
    if (currentNode.value.type === 'BottomNavigation') void loadNavigation(true);
    if (currentNode.value.type === 'AfterSaleProgress') void loadLatestAfterSale(true);
  },
  { deep: true },
);

watch(
  () => currentPageVersion.value,
  () => {
    if (!currentPageVersion.value) {
      return;
    }
    if (currentNode.value.type === 'Form') {
      resetFormFeedback();
      localFormContext.value?.reset();
    }
    if (currentNode.value.type === 'BottomNavigation') void loadNavigation(true);
    if (currentNode.value.type === 'AfterSaleProgress') void loadLatestAfterSale(true);
  },
);

watch(
  () => [currentNode.value.id, currentNode.value.type],
  () => {
    if (currentNode.value.type === 'Form') {
      resetFormFeedback();
      localFormContext.value?.reset();
    }
  },
  { immediate: true },
);

onMounted(() => {
  registerCurrentField();
  if (currentNode.value.type === 'BottomNavigation') {
    navigationStore.setVisible(true);
  }
});

watch(
  () => [currentNode.value.id, currentNode.value.type, fieldName.value],
  () => {
    registerCurrentField();
  },
  { immediate: true },
);

onUnmounted(() => {
  if (countdownTimer) clearInterval(countdownTimer);
  noticeAbortController?.abort();
  couponAbortController?.abort();
  navigationAbortController?.abort();
  if (activeFormContext.value && FORM_FIELD_TYPES.includes(currentNode.value.type)) {
    activeFormContext.value.unregisterField(currentNode.value.id);
  }
  if (currentNode.value.type === 'BottomNavigation') {
    navigationStore.resetNavigation();
  }
});
</script>

<style scoped lang="scss">
.dynamic-page {
  display: flex;
  flex-direction: column;
  gap: var(--yz-module-gap);
  padding-bottom: 140rpx;
}
.block-text {
  font-size: 28rpx;
  color: var(--yz-text);
  line-height: 1.6;
}
.block-image,
.carousel-image,
.category-product-image,
.product-image {
  width: 100%;
  border-radius: 24rpx;
}
.block-carousel {
  overflow: hidden;
}
.carousel-swiper {
  width: 100%;
  height: 320rpx;
}
.block-search {
  display: flex;
  align-items: center;
  padding: 14rpx 16rpx;
  gap: 12rpx;
  border-radius: 999rpx;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: var(--yz-shadow-card);
  backdrop-filter: blur(14rpx);
}
.search-icon {
  flex-shrink: 0;
  width: 56rpx;
  height: 56rpx;
  border-radius: 50%;
  background: rgba(238, 10, 36, 0.08);
  color: var(--yz-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28rpx;
  font-weight: 700;
}
.search-input {
  flex: 1;
  height: 72rpx;
  background: rgba(245, 245, 245, 0.9);
  border-radius: 999rpx;
  padding: 0 24rpx;
}
.search-button,
.yz-button-primary,
.yz-button-secondary,
.add-cart,
.chat-send {
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 999rpx;
}
.search-button,
.yz-button-primary,
.chat-send {
  padding: 0 24rpx;
  min-height: 72rpx;
  background: #ee0a24;
  color: #ffffff;
}
.yz-button-secondary {
  padding: 0 24rpx;
  min-height: 72rpx;
  border: 2rpx solid #d9d9d9;
  color: #4b5563;
  background: #ffffff;
}
.yz-button-primary.is-disabled,
.yz-button-secondary.is-disabled {
  opacity: 0.65;
}
.block-notice {
  display: flex;
  align-items: center;
  gap: 16rpx;
  padding: 20rpx 24rpx;
}
.notice-icon {
  padding: 8rpx 14rpx;
  border-radius: 999rpx;
  background: rgba(238, 10, 36, 0.12);
  color: #ee0a24;
  font-size: 22rpx;
  font-weight: 700;
}
.notice-swiper {
  flex: 1;
  height: 44rpx;
}
.notice-text {
  line-height: 44rpx;
  color: #1f2329;
}
.block-tag {
  display: inline-flex;
}
.tag-chip {
  display: inline-flex;
  padding: 10rpx 18rpx;
  border-radius: 999rpx;
  background: #111827;
  color: #ffffff;
  font-size: 24rpx;
}
.block-countdown,
.block-coupon,
.block-form,
.block-carousel,
.block-category,
.block-quick-entry,
.block-service-guarantee {
  padding: 24rpx;
}
.quick-entry-grid,
.service-guarantee-grid {
  margin-top: 16rpx;
}
.quick-entry-item,
.service-guarantee-item {
  position: relative;
  min-width: 0;
  padding: 20rpx 16rpx;
  border-radius: 20rpx;
  background: #ffffff;
  box-shadow: var(--yz-shadow-card);
}
.block-quick-entry.is-simple .quick-entry-item,
.block-service-guarantee.is-simple .service-guarantee-item {
  background: #f8fafc;
  box-shadow: none;
}
.block-quick-entry.is-outline .quick-entry-item,
.block-service-guarantee.is-outline .service-guarantee-item {
  background: #ffffff;
  border: 2rpx solid rgba(148, 163, 184, 0.32);
  box-shadow: none;
}
.block-quick-entry.is-brand .quick-entry-item,
.block-service-guarantee.is-brand .service-guarantee-item {
  background: linear-gradient(135deg, rgba(238, 10, 36, 0.08), rgba(255, 241, 240, 0.96));
  box-shadow: 0 20rpx 40rpx rgba(238, 10, 36, 0.08);
}
.quick-entry-item {
  text-align: center;
}
.quick-entry-corner-badge {
  position: absolute;
  top: 12rpx;
  right: 12rpx;
  padding: 4rpx 10rpx;
  border-radius: 999rpx;
  color: #ffffff;
  font-size: 18rpx;
  line-height: 1.4;
}
.quick-entry-corner-badge.is-red {
  background: #ee0a24;
}
.quick-entry-corner-badge.is-gold {
  background: #d97706;
}
.quick-entry-corner-badge.is-blue {
  background: #2563eb;
}
.quick-entry-corner-badge.is-green {
  background: #16a34a;
}
.quick-entry-corner-badge.is-dark {
  background: #334155;
}
.quick-entry-unread-badge {
  position: absolute;
  top: 12rpx;
  left: 12rpx;
  min-width: 34rpx;
  height: 34rpx;
  padding: 0 8rpx;
  border-radius: 999rpx;
  background: #ffffff;
  color: var(--yz-primary);
  font-size: 18rpx;
  font-weight: 700;
  box-shadow: 0 10rpx 24rpx rgba(238, 10, 36, 0.14);
  display: flex;
  align-items: center;
  justify-content: center;
}
.quick-entry-icon,
.service-guarantee-icon {
  width: 52rpx;
  height: 52rpx;
  border-radius: 18rpx;
  background: rgba(238, 10, 36, 0.08);
  font-size: 24rpx;
  color: var(--yz-primary);
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.block-quick-entry.is-brand .quick-entry-icon,
.block-service-guarantee.is-brand .service-guarantee-icon {
  background: rgba(238, 10, 36, 0.14);
}
.quick-entry-label,
.service-guarantee-label {
  margin-top: 10rpx;
  font-size: 26rpx;
  font-weight: 700;
  color: #111827;
}
.quick-entry-subtitle,
.service-guarantee-desc {
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #6b7280;
  line-height: 1.5;
}
.service-guarantee-item.is-actionable {
  border: 2rpx solid rgba(238, 10, 36, 0.08);
}
.service-guarantee-action-hint {
  margin-top: 10rpx;
  font-size: 20rpx;
  color: var(--yz-primary);
}
.block-countdown {
  background: linear-gradient(135deg, #fff1f0, #ffffff);
}
.countdown-title,
.coupon-title,
.section-title {
  font-size: 30rpx;
  font-weight: 700;
  color: #111827;
}
.countdown-value {
  margin-top: 16rpx;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 10rpx;
}
.countdown-box {
  min-width: 70rpx;
  height: 56rpx;
  padding: 0 14rpx;
  border-radius: 12rpx;
  background: var(--yz-primary);
  color: #ffffff;
  font-size: 30rpx;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
  letter-spacing: 1rpx;
}
.countdown-sep {
  color: var(--yz-primary);
  font-size: 30rpx;
  font-weight: 800;
}
.coupon-subtitle {
  margin-top: 12rpx;
  color: #6b7280;
  line-height: 1.5;
}
.coupon-meta {
  margin-top: 16rpx;
  display: flex;
  flex-direction: column;
  gap: 8rpx;
  color: #374151;
  font-size: 24rpx;
}
.coupon-actions,
.load-more-wrap,
.error-actions {
  margin-top: 20rpx;
}
.section-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20rpx;
}
.section-link {
  font-size: 24rpx;
  color: #ee0a24;
}
.product-list {
  display: grid;
  gap: 20rpx;
}
.product-list-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.product-list-list {
  grid-template-columns: repeat(1, minmax(0, 1fr));
}
.product-card {
  overflow: hidden;
}
.product-body,
.category-product-info {
  padding: 20rpx;
}
.product-name {
  font-size: 26rpx;
  font-weight: 600;
  color: #111827;
}
.product-subtitle,
.product-market,
.block-loading-text {
  margin-top: 8rpx;
  font-size: 22rpx;
  color: #6b7280;
}
.product-price-row {
  display: flex;
  align-items: center;
  gap: 12rpx;
  margin-top: 12rpx;
}
.yz-price {
  font-size: 28rpx;
  font-weight: 700;
  color: #ee0a24;
}
.product-actions {
  margin-top: 16rpx;
}
.add-cart {
  width: 120rpx;
  min-height: 56rpx;
  background: rgba(238, 10, 36, 0.12);
  color: #ee0a24;
}
.category-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16rpx;
}
.category-list {
  display: flex;
  flex-direction: column;
  gap: 12rpx;
}
.category-chip-button,
.category-list-item,
.bottom-tab-button {
  border: 0;
  background: transparent;
}
.category-chip,
.category-list-item,
.category-side-item {
  padding: 18rpx 20rpx;
  border-radius: 18rpx;
  background: #f5f7fa;
  color: #111827;
  font-size: 24rpx;
}
.category-tabs-shell {
  display: flex;
  gap: 18rpx;
}
.category-sidebar {
  width: 220rpx;
  max-height: 640rpx;
}
.category-content {
  flex: 1;
  max-height: 640rpx;
}
.category-side-item.is-active {
  background: rgba(238, 10, 36, 0.1);
  color: #ee0a24;
  font-weight: 700;
}
.category-product {
  display: flex;
  gap: 16rpx;
  margin-bottom: 16rpx;
  overflow: hidden;
}
.category-product-image {
  width: 180rpx;
  height: 180rpx;
  flex-shrink: 0;
}
.field-row {
  display: flex;
  flex-direction: column;
  gap: 12rpx;
  margin-bottom: 24rpx;
}
.field-label {
  font-size: 26rpx;
  font-weight: 600;
  color: #111827;
}
.field-input,
.field-textarea,
.field-picker,
.chat-input {
  width: 100%;
  background: #f7f8fa;
  border-radius: 20rpx;
  padding: 20rpx 24rpx;
  box-sizing: border-box;
}
.field-textarea {
  min-height: 180rpx;
}
.field-choice {
  display: flex;
  align-items: center;
  gap: 12rpx;
  margin-bottom: 12rpx;
}
.upload-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12rpx;
}
.upload-item {
  position: relative;
  height: 200rpx;
  border-radius: 20rpx;
  overflow: hidden;
  background: #f7f8fa;
}
.upload-image {
  width: 100%;
  height: 100%;
}
.upload-trigger {
  display: flex;
  align-items: center;
  justify-content: center;
  border: 2rpx dashed rgba(238, 10, 36, 0.2);
  color: #ee0a24;
}
.upload-remove {
  position: absolute;
  top: 8rpx;
  right: 8rpx;
  width: 40rpx;
  height: 40rpx;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.45);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
}
.field-error,
.error-text {
  color: #dc2626;
  font-size: 22rpx;
  line-height: 1.5;
}
.success-block {
  margin-bottom: 16rpx;
  padding: 16rpx 20rpx;
  border-radius: 16rpx;
  background: #ecfdf5;
  color: #047857;
  font-size: 24rpx;
}
.error-block {
  padding: 20rpx;
  border-radius: 16rpx;
  background: #fef2f2;
}
.error-block.compact {
  margin-bottom: 16rpx;
}
.skeleton-list {
  display: grid;
  gap: 16rpx;
}
.skeleton-list.compact {
  gap: 12rpx;
}
.skeleton-card {
  overflow: hidden;
}
.yz-skeleton,
.yz-skeleton-image,
.yz-skeleton-line {
  position: relative;
  overflow: hidden;
  background: linear-gradient(90deg, #f3f4f6 25%, #e5e7eb 50%, #f3f4f6 75%);
  background-size: 400% 100%;
  animation: skeleton-loading 1.4s ease infinite;
}
.yz-skeleton-image {
  width: 100%;
  height: 260rpx;
}
.yz-skeleton-image.small {
  height: 180rpx;
}
.yz-skeleton-line {
  height: 26rpx;
  border-radius: 999rpx;
}
.yz-skeleton-line.short {
  width: 60%;
}
.coupon-skeleton-group {
  display: flex;
  flex-direction: column;
  gap: 14rpx;
  margin-top: 16rpx;
}
.bottom-nav-spacer {
  display: none;
}
.block-unsupported {
  padding: 24rpx;
  border: 2rpx dashed rgba(238, 10, 36, 0.22);
  background: #fff8f6;
}
.unsupported-title {
  font-size: 28rpx;
  font-weight: 700;
  color: #b42318;
}
.unsupported-name {
  margin-top: 12rpx;
  font-size: 24rpx;
  color: #111827;
}
.unsupported-tip {
  margin-top: 8rpx;
  font-size: 22rpx;
  line-height: 1.6;
  color: #6b7280;
}
.customer-service-float {
  position: fixed;
  z-index: 40;
  width: 104rpx;
  height: 104rpx;
  border-radius: 50%;
  background: #1677ff;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 12rpx 36rpx rgba(22, 119, 255, 0.25);
}
.left-bottom {
  left: 24rpx;
  bottom: 160rpx;
}
.right-bottom {
  right: 24rpx;
  bottom: 160rpx;
}
.chat-mask {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.25);
  z-index: 39;
}
.chat-panel {
  position: fixed;
  right: 24rpx;
  left: 24rpx;
  bottom: 24rpx;
  z-index: 40;
  min-height: 52vh;
  padding: 24rpx;
  display: flex;
  flex-direction: column;
  gap: 16rpx;
  border-radius: 32rpx 32rpx 0 0;
}
.chat-header,
.chat-input-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12rpx;
}
.chat-title {
  font-size: 30rpx;
  font-weight: 700;
  color: #1f2329;
}
.chat-status {
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #8c8c8c;
}
.chat-close {
  padding: 10rpx 18rpx;
  border-radius: 999rpx;
  background: #fff1f0;
  color: #ee0a24;
  font-size: 22rpx;
}
.chat-messages {
  flex: 1;
  min-height: 420rpx;
}
.chat-bubble {
  max-width: 80%;
  margin-bottom: 12rpx;
  padding: 16rpx 20rpx;
  border-radius: 18rpx;
  background: #f3f4f6;
  color: #111827;
}
.chat-bubble.is-self {
  margin-left: auto;
  background: linear-gradient(135deg, #ff7a7a, #ee0a24);
  color: #ffffff;
}
.chat-bubble.is-bounce {
  animation: chat-bubble-bounce 0.4s ease;
}
.chat-input {
  flex: 1;
}
.chat-send {
  width: 120rpx;
  flex-shrink: 0;
}
.chat-unread-dot {
  position: absolute;
  top: -10rpx;
  right: -10rpx;
  min-width: 34rpx;
  height: 34rpx;
  padding: 0 8rpx;
  border-radius: 999rpx;
  background: #ff4d4f;
  color: #fff;
  font-size: 20rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}
.customer-service-float {
  position: relative;
}
.nav-error,
.chat-error {
  margin-top: 8rpx;
}
.block-spacer {
  width: 100%;
}
.block-grid {
  width: 100%;
}
.yz-card {
  background: var(--yz-card);
  border-radius: var(--yz-radius-card-lg);
  box-shadow: var(--yz-shadow-card);
}
.yz-empty {
  padding: 80rpx 0;
  text-align: center;
  color: var(--yz-subtext);
}
@keyframes chat-bubble-bounce {
  0% { transform: scale(0.92); }
  60% { transform: scale(1.04); }
  100% { transform: scale(1); }
}
@keyframes skeleton-loading {
  0% { background-position: 100% 0; }
  100% { background-position: 0 0; }
}
</style>
