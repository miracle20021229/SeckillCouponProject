/*
 * 苍穹外卖网页用户端第一版
 * 页面默认使用演示数据；配置用户 JWT 后，请求由 Nginx /api/user/** 转发到现有后端 /user/**。
 */

"use strict";

const API_BASE_CANDIDATES = ["/api/user", "/user"];
const TOKEN_KEY = "sky_user_token";
const DEMO_CART_KEY = "sky_user_demo_cart";
const PLACEHOLDER_IMAGE = "assets/dish-placeholder.png";

const DEMO_CATEGORIES = [
  { id: 13, name: "人气套餐", type: 2, kind: "setmeal", sort: 12 },
  { id: 20, name: "水煮鱼", type: 1, kind: "dish", sort: 8 },
  { id: 17, name: "蜀味牛蛙", type: 1, kind: "dish", sort: 5 },
  { id: 16, name: "蜀味烤鱼", type: 1, kind: "dish", sort: 4 },
  { id: 18, name: "特色蒸菜", type: 1, kind: "dish", sort: 6 },
  { id: 19, name: "新鲜时蔬", type: 1, kind: "dish", sort: 7 },
  { id: 11, name: "酒水饮料", type: 1, kind: "dish", sort: 10 },
  { id: 12, name: "传统主食", type: 1, kind: "dish", sort: 9 },
  { id: 21, name: "暖心汤类", type: 1, kind: "dish", sort: 11 }
];

const DEMO_PRODUCTS = {
  "setmeal:13": [
    {
      id: 1301,
      name: "双人川味欢聚餐",
      price: 128,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/7694a5d8-7938-4e9d-8b9e-2075983a2e38.png",
      description: "金汤牛蛙、清炒时蔬、米饭两份与饮品，适合双人分享。",
      tag: "人气套餐",
      kind: "setmeal"
    },
    {
      id: 1302,
      name: "酸菜鱼暖心套餐",
      price: 72,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/4a9cefba-6a74-467e-9fde-6e687ea725d7.png",
      description: "老坛酸菜鱼、米饭与清爽饮品，一人食也能吃得满足。",
      tag: "超值组合",
      kind: "setmeal"
    },
    {
      id: 1303,
      name: "四人招牌分享餐",
      price: 238,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/a80a4b8c-c93e-4f43-ac8a-856b0d5cc451.png",
      description: "招牌硬菜搭配时蔬、汤品与四份主食，聚餐省心之选。",
      tag: "多人推荐",
      kind: "setmeal"
    }
  ],
  "dish:20": [
    {
      id: 51,
      name: "老坛酸菜鱼",
      price: 56,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/4a9cefba-6a74-467e-9fde-6e687ea725d7.png",
      description: "草鱼配老坛酸菜，酸香开胃，鱼肉细嫩。",
      tag: "店内热销",
      kind: "dish",
      flavors: [{ name: "辣度", value: "[\"微辣\",\"中辣\",\"重辣\"]" }]
    },
    {
      id: 52,
      name: "经典酸菜鮰鱼",
      price: 66,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/5260ff39-986c-4a97-8850-2ec8c7583efc.png",
      description: "精选鮰鱼与酸菜慢煮，肉质鲜嫩少刺。",
      tag: "招牌",
      kind: "dish",
      flavors: [{ name: "辣度", value: "[\"不辣\",\"微辣\",\"中辣\"]" }]
    },
    {
      id: 53,
      name: "蜀味水煮草鱼",
      price: 38,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/a6953d5a-4c18-4b30-9319-4926ee77261f.png",
      description: "现切草鱼入麻辣鲜汤，香气浓郁，口感爽滑。",
      tag: "川味",
      kind: "dish",
      flavors: [
        { name: "辣度", value: "[\"微辣\",\"中辣\",\"重辣\"]" },
        { name: "忌口", value: "[\"正常\",\"不要香菜\",\"不要葱\"]" }
      ]
    }
  ],
  "dish:17": [
    {
      id: 62,
      name: "金汤酸菜牛蛙",
      price: 88,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/7694a5d8-7938-4e9d-8b9e-2075983a2e38.png",
      description: "鲜活牛蛙搭配金汤酸菜，酸辣鲜香。",
      tag: "必点",
      kind: "dish",
      flavors: [{ name: "辣度", value: "[\"微辣\",\"中辣\",\"重辣\"]" }]
    },
    {
      id: 63,
      name: "香锅牛蛙",
      price: 88,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/f5ac8455-4793-450c-97ba-173795c34626.png",
      description: "鲜活牛蛙、莲藕与青笋干香入味。",
      tag: "下饭",
      kind: "dish",
      flavors: [{ name: "辣度", value: "[\"微辣\",\"中辣\",\"重辣\"]" }]
    },
    {
      id: 64,
      name: "馋嘴牛蛙",
      price: 88,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/7a55b845-1f2b-41fa-9486-76d187ee9ee1.png",
      description: "牛蛙搭配丝瓜与黄豆芽，麻香鲜嫩。",
      kind: "dish",
      flavors: [{ name: "辣度", value: "[\"微辣\",\"中辣\",\"重辣\"]" }]
    }
  ],
  "dish:16": [
    {
      id: 65,
      name: "草鱼 2 斤",
      price: 68,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/b544d3ba-a1ae-4d20-a860-81cb5dec9e03.png",
      description: "草鱼配黄豆芽与莲藕，外焦里嫩。",
      tag: "经典",
      kind: "dish",
      flavors: [{ name: "口味", value: "[\"香辣\",\"蒜香\",\"酱香\"]" }]
    },
    {
      id: 66,
      name: "江团鱼 2 斤",
      price: 119,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/a101a1e9-8f8b-47b2-afa4-1abd47ea0a87.png",
      description: "江团鱼肉细嫩少刺，搭配莲藕和黄豆芽。",
      tag: "品质之选",
      kind: "dish",
      flavors: [{ name: "口味", value: "[\"香辣\",\"蒜香\",\"酱香\"]" }]
    },
    {
      id: 67,
      name: "鮰鱼 2 斤",
      price: 72,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/8cfcc576-4b66-4a09-ac68-ad5b273c2590.png",
      description: "鮰鱼搭配黄豆芽与莲藕，鲜香入味。",
      kind: "dish",
      flavors: [{ name: "口味", value: "[\"香辣\",\"蒜香\",\"酱香\"]" }]
    }
  ],
  "dish:18": [
    {
      id: 58,
      name: "清蒸鲈鱼",
      price: 98,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/c18b5c67-3b71-466c-a75a-e63c6449f21c.png",
      description: "鲜活鲈鱼清蒸，原汁原味，口感细嫩。",
      tag: "鲜蒸",
      kind: "dish"
    },
    {
      id: 59,
      name: "东坡肘子",
      price: 138,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/a80a4b8c-c93e-4f43-ac8a-856b0d5cc451.png",
      description: "猪肘慢火蒸制，软糯入味，肥而不腻。",
      tag: "硬菜",
      kind: "dish"
    },
    {
      id: 60,
      name: "梅菜扣肉",
      price: 58,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/6080b118-e30a-4577-aab4-45042e3f88be.png",
      description: "梅菜吸收肉香，扣肉软糯醇厚。",
      kind: "dish"
    },
    {
      id: 61,
      name: "剁椒鱼头",
      price: 66,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/13da832f-ef2c-484d-8370-5934a1045a06.png",
      description: "鲢鱼头配剁椒蒸制，鲜辣开胃。",
      kind: "dish",
      flavors: [{ name: "辣度", value: "[\"微辣\",\"中辣\",\"重辣\"]" }]
    }
  ],
  "dish:19": [
    {
      id: 54,
      name: "清炒小油菜",
      price: 18,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/3613d38e-5614-41c2-90ed-ff175bf50716.png",
      description: "新鲜小油菜大火快炒，清脆爽口。",
      tag: "清爽",
      kind: "dish"
    },
    {
      id: 55,
      name: "蒜蓉娃娃菜",
      price: 18,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/4879ed66-3860-4b28-ba14-306ac025fdec.png",
      description: "娃娃菜搭配蒜蓉，清甜入味。",
      kind: "dish"
    },
    {
      id: 56,
      name: "清炒西兰花",
      price: 18,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/e9ec4ba4-4b22-4fc8-9be0-4946e6aeb937.png",
      description: "西兰花清炒，轻盈又解腻。",
      kind: "dish"
    },
    {
      id: 57,
      name: "炝炒圆白菜",
      price: 18,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/22f59feb-0d44-430e-a6cd-6a49f27453ca.png",
      description: "圆白菜炝炒，锅气十足。",
      kind: "dish"
    }
  ],
  "dish:11": [
    {
      id: 46,
      name: "王老吉",
      price: 6,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/41bfcacf-7ad4-4927-8b26-df366553a94c.png",
      description: "清爽凉茶，搭配川味菜更解辣。",
      kind: "dish"
    },
    {
      id: 47,
      name: "北冰洋",
      price: 4,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/4451d4be-89a2-4939-9c69-3a87151cb979.png",
      description: "还是小时候熟悉的味道。",
      kind: "dish"
    },
    {
      id: 48,
      name: "雪花啤酒",
      price: 4,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/bf8cbfc1-04d2-40e8-9826-061ee41ab87c.png",
      description: "冰爽畅饮，请适量饮酒。",
      kind: "dish"
    }
  ],
  "dish:12": [
    {
      id: 49,
      name: "米饭",
      price: 2,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/76752350-2121-44d2-b477-10791c23a8ec.png",
      description: "精选五常大米，粒粒分明。",
      kind: "dish"
    },
    {
      id: 50,
      name: "馒头",
      price: 1,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/475cc599-8661-4899-8f9e-121dd8ef7d02.png",
      description: "优质面粉制作，松软有麦香。",
      kind: "dish"
    }
  ],
  "dish:21": [
    {
      id: 68,
      name: "鸡蛋汤",
      price: 4,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/c09a0ee8-9d19-428d-81b9-746221824113.png",
      description: "鸡蛋配紫菜，清淡暖胃。",
      kind: "dish"
    },
    {
      id: 69,
      name: "平菇豆腐汤",
      price: 6,
      image: "https://sky-itcast.oss-cn-beijing.aliyuncs.com/16d0a3d6-2253-4cfc-9b49-bf7bd9eb2ad2.png",
      description: "豆腐和平菇慢煮，汤鲜味美。",
      kind: "dish"
    }
  ]
};

const DEMO_ADDRESSES = [
  {
    id: "demo-address-1",
    consignee: "体验用户",
    phone: "138****8888",
    provinceName: "北京市",
    cityName: "北京市",
    districtName: "海淀区",
    detail: "上地十街 10 号 · 前台",
    label: "公司",
    isDefault: 1
  }
];

const state = {
  mode: "demo",
  apiBase: API_BASE_CANDIDATES[0],
  token: localStorage.getItem(TOKEN_KEY) || "",
  shopOpen: true,
  categories: [],
  activeCategory: null,
  products: [],
  cart: [],
  addresses: [],
  selectedProduct: null,
  selectedFlavors: {},
  search: "",
  busy: false,
  lastFocusedElement: null
};

const elements = {};

document.addEventListener("DOMContentLoaded", initialize);

// 初始化链路：先渲染演示数据，再探测 Nginx API 前缀；若本地已有 JWT，最后切换到真实后端数据。
async function initialize() {
  cacheElements();
  bindEvents();
  useDemoMode({ showMessage: false });
  await loadShopStatus();

  if (state.token) {
    try {
      await connectLive(state.token, { showMessage: false });
    } catch (error) {
      localStorage.removeItem(TOKEN_KEY);
      state.token = "";
      useDemoMode({ showMessage: false });
      showToast(getErrorMessage(error), "error", "真实接口连接失败，已切回演示模式");
    }
  }
}

function cacheElements() {
  [
    "connectionChip",
    "connectionText",
    "userStateText",
    "shopStatusDot",
    "shopStatusText",
    "categoryCount",
    "categoryList",
    "menuTitle",
    "menuSubtitle",
    "searchInput",
    "modeNotice",
    "productGrid",
    "cartItems",
    "subtotalPrice",
    "packingPrice",
    "totalPrice",
    "checkoutButton",
    "checkoutHint",
    "clearCartButton",
    "mobileCartCount",
    "mobileTotalPrice",
    "mobileCheckoutButton",
    "tokenInput",
    "saveTokenButton",
    "productModalImage",
    "productModalTitle",
    "productModalDescription",
    "productModalPrice",
    "flavorGroups",
    "confirmAddButton",
    "addressSelect",
    "addressPreview",
    "addressModeTip",
    "deliveryTimeSelect",
    "tablewareSelect",
    "remarkInput",
    "checkoutItemCount",
    "checkoutTotal",
    "confirmOrderButton",
    "successMessage",
    "successOrderNumber",
    "toastRegion"
  ].forEach((id) => {
    elements[id] = document.getElementById(id);
  });
}

function bindEvents() {
  document.getElementById("settingsButton").addEventListener("click", openSettings);
  document.getElementById("noticeSettingsButton").addEventListener("click", openSettings);
  document.getElementById("saveTokenButton").addEventListener("click", saveAndConnectToken);
  document.getElementById("useDemoButton").addEventListener("click", () => {
    localStorage.removeItem(TOKEN_KEY);
    state.token = "";
    closeModal("settingsModal");
    useDemoMode({ showMessage: true });
  });

  elements.categoryList.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-category-key]");
    if (!button) return;
    await selectCategory(button.dataset.categoryKey);
  });

  elements.searchInput.addEventListener("input", (event) => {
    state.search = event.target.value.trim().toLowerCase();
    renderProducts();
  });

  elements.productGrid.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-product-key]");
    if (!trigger) return;
    const product = findCurrentProduct(trigger.dataset.productKey);
    if (!product) return;
    const action = trigger.dataset.action;
    if (action === "quick-add" && normalizeFlavorGroups(product.flavors).length === 0) {
      addProductToCart(product, "");
      return;
    }
    openProductModal(product);
  });

  elements.flavorGroups.addEventListener("click", (event) => {
    const button = event.target.closest("[data-flavor-group]");
    if (!button) return;
    const groupIndex = button.dataset.flavorGroup;
    state.selectedFlavors[groupIndex] = button.dataset.flavorValue;
    elements.flavorGroups
      .querySelectorAll(`[data-flavor-group="${cssEscape(groupIndex)}"]`)
      .forEach((option) => option.classList.toggle("is-selected", option === button));
  });

  elements.confirmAddButton.addEventListener("click", async () => {
    if (!state.selectedProduct) return;
    const flavors = normalizeFlavorGroups(state.selectedProduct.flavors);
    const selection = flavors
      .map((group, index) => `${group.name}：${state.selectedFlavors[index] || group.options[0] || ""}`)
      .filter(Boolean)
      .join("；");
    await addProductToCart(state.selectedProduct, selection);
    closeModal("productModal");
  });

  elements.cartItems.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-cart-action]");
    if (!button) return;
    const index = Number(button.dataset.cartIndex);
    const item = state.cart[index];
    if (!item) return;
    await updateCartItem(item, button.dataset.cartAction);
  });

  elements.clearCartButton.addEventListener("click", clearCart);
  elements.checkoutButton.addEventListener("click", openCheckout);
  document.getElementById("mobileCheckoutButton").addEventListener("click", openCheckout);
  document.getElementById("mobileCartButton").addEventListener("click", openCheckout);
  elements.addressSelect.addEventListener("change", renderSelectedAddress);
  elements.confirmOrderButton.addEventListener("click", submitOrder);
  document.getElementById("continueOrderButton").addEventListener("click", () => closeModal("successModal"));
  document.getElementById("historyButton").addEventListener("click", () => {
    showToast("第一版先完成点餐、购物车和提交订单；订单列表可以作为下一页继续开发。", "info", "我的订单");
  });

  document.addEventListener("click", (event) => {
    const closer = event.target.closest("[data-close-modal]");
    if (closer) closeModal(closer.dataset.closeModal);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const openModalElement = [...document.querySelectorAll(".modal:not([hidden])")].pop();
    if (openModalElement && openModalElement.id !== "successModal") closeModal(openModalElement.id);
  });

  document.addEventListener(
    "error",
    (event) => {
      if (event.target instanceof HTMLImageElement && !event.target.dataset.fallbackApplied) {
        event.target.dataset.fallbackApplied = "true";
        event.target.src = PLACEHOLDER_IMAGE;
      }
    },
    true
  );
}

// 数据源切换：演示模式只写 localStorage；真实模式把 JWT、分类和购物车交给现有后端接口处理。
function useDemoMode({ showMessage = false } = {}) {
  state.mode = "demo";
  state.categories = DEMO_CATEGORIES.map((category) => ({ ...category }));
  state.activeCategory = state.categories[0];
  state.products = getDemoProducts(state.activeCategory);
  state.cart = readDemoCart();
  state.addresses = DEMO_ADDRESSES.map((address) => ({ ...address }));
  state.search = "";
  if (elements.searchInput) elements.searchInput.value = "";
  renderAll();
  if (showMessage) showToast("现在使用页面内置演示数据，所有操作只保存在当前浏览器。", "info", "已切换演示模式");
}

async function connectLive(token, { showMessage = true } = {}) {
  const previousState = {
    token: state.token,
    mode: state.mode,
    categories: state.categories,
    activeCategory: state.activeCategory,
    products: state.products,
    cart: state.cart,
    addresses: state.addresses,
    search: state.search
  };
  state.token = token.trim();
  if (!state.token) throw new Error("请先填写有效的用户 JWT");

  setBusy(elements.saveTokenButton, true, "连接中…");
  try {
    const [dishCategories, setmealCategories] = await Promise.all([
      apiRequest("/category/list", { query: { type: 1 } }),
      apiRequest("/category/list", { query: { type: 2 } })
    ]);

    const categories = [
      ...normalizeCategories(setmealCategories, "setmeal"),
      ...normalizeCategories(dishCategories, "dish")
    ];

    if (categories.length === 0) throw new Error("后端没有返回可用的菜品或套餐分类");

    state.mode = "live";
    state.categories = categories;
    state.activeCategory = categories[0];
    state.search = "";
    elements.searchInput.value = "";
    await Promise.all([loadLiveProducts(state.activeCategory), refreshLiveCart()]);
    localStorage.setItem(TOKEN_KEY, state.token);
    renderAll();
    if (showMessage) showToast("分类、菜品和购物车已切换为后端真实数据。", "success", "后端连接成功");
  } catch (error) {
    Object.assign(state, previousState);
    renderAll();
    throw error;
  } finally {
    setBusy(elements.saveTokenButton, false, "保存并连接");
  }
}

function normalizeCategories(list, kind) {
  if (!Array.isArray(list)) return [];
  return list
    .filter((category) => category && category.id != null && category.status !== 0)
    .map((category) => ({ ...category, kind, type: kind === "dish" ? 1 : 2 }))
    .sort((a, b) => Number(b.sort || 0) - Number(a.sort || 0));
}

async function loadShopStatus() {
  if (window.location.protocol === "file:") return;
  for (const base of API_BASE_CANDIDATES) {
    try {
      state.apiBase = base;
      const status = await apiRequest("/shop/status", { useToken: false });
      state.shopOpen = Number(status) === 1;
      renderShopStatus();
      return;
    } catch (_error) {
      // 兼容课程自带 Nginx 的 /api/user/** 与当前运行环境的 /user/** 两种映射。
    }
  }
  state.apiBase = API_BASE_CANDIDATES[0];
  state.shopOpen = true;
  renderShopStatus();
}

// 菜单链路：分类点击 -> 加载对应菜品/套餐 -> 统一渲染商品卡片，搜索只过滤当前分类。
async function selectCategory(key) {
  const category = state.categories.find((item) => categoryKey(item) === key);
  if (!category || categoryKey(category) === categoryKey(state.activeCategory || {})) return;
  state.activeCategory = category;
  state.search = "";
  elements.searchInput.value = "";
  renderCategories();
  renderProductLoading();

  if (state.mode === "live") {
    try {
      await loadLiveProducts(category);
    } catch (error) {
      state.products = [];
      showToast(getErrorMessage(error), "error", "菜单加载失败");
    }
  } else {
    state.products = getDemoProducts(category);
  }
  renderMenuHeading();
  renderProducts();
}

async function loadLiveProducts(category) {
  const endpoint = category.kind === "setmeal" ? "/setmeal/list" : "/dish/list";
  const list = await apiRequest(endpoint, { query: { categoryId: category.id } });
  state.products = (Array.isArray(list) ? list : []).map((product) => ({
    ...product,
    kind: category.kind,
    price: Number(product.price || 0),
    description: product.description || (category.kind === "setmeal" ? "精心搭配的优惠套餐" : "今日新鲜制作")
  }));
}

function getDemoProducts(category) {
  return (DEMO_PRODUCTS[categoryKey(category)] || []).map((product) => ({ ...product }));
}

async function refreshLiveCart() {
  const list = await apiRequest("/shoppingCart/list");
  state.cart = Array.isArray(list)
    ? list.map((item) => ({ ...item, amount: Number(item.amount || 0), number: Number(item.number || 0) }))
    : [];
}

function renderAll() {
  renderMode();
  renderShopStatus();
  renderCategories();
  renderMenuHeading();
  renderProducts();
  renderCart();
}

function renderMode() {
  const live = state.mode === "live";
  elements.connectionChip.classList.toggle("is-live", live);
  elements.connectionText.textContent = live ? "后端已连接" : "演示数据";
  elements.userStateText.textContent = live ? "已连接用户" : "游客体验";
  elements.modeNotice.classList.toggle("is-live", live);
  elements.modeNotice.innerHTML = live
    ? `<span aria-hidden="true">✓</span><p><strong>真实接口模式。</strong> 分类、菜品、购物车、地址和下单均连接现有后端。</p><button type="button" id="noticeSettingsButton">更换身份</button>`
    : `<span aria-hidden="true">i</span><p><strong>当前为演示模式。</strong> 页面功能可以直接体验；填写用户 JWT 后可连接真实后端。</p><button type="button" id="noticeSettingsButton">连接后端</button>`;
  document.getElementById("noticeSettingsButton").addEventListener("click", openSettings);
}

function renderShopStatus() {
  elements.shopStatusText.textContent = state.shopOpen ? "今日营业中" : "商家已打烊";
  elements.shopStatusDot.classList.toggle("is-closed", !state.shopOpen);
}

function renderCategories() {
  elements.categoryCount.textContent = `${state.categories.length} 类`;
  elements.categoryList.innerHTML = state.categories
    .map((category) => {
      const active = categoryKey(category) === categoryKey(state.activeCategory || {});
      return `
        <button class="category-button${active ? " is-active" : ""}" type="button"
          data-category-key="${escapeHtml(categoryKey(category))}" aria-pressed="${active}">
          <span>${escapeHtml(category.name)}</span>
          <span class="category-type">${category.kind === "setmeal" ? "套餐" : "单品"}</span>
        </button>`;
    })
    .join("");
}

function renderMenuHeading() {
  const category = state.activeCategory;
  elements.menuTitle.textContent = category ? category.name : "今日菜单";
  const count = state.products.length;
  elements.menuSubtitle.textContent = category
    ? `${category.kind === "setmeal" ? "优惠组合" : "现点现做"} · 共 ${count} 款可选`
    : "请选择一个分类";
}

function renderProductLoading() {
  elements.productGrid.innerHTML = Array.from({ length: 4 }, () => '<article class="product-skeleton"></article>').join("");
}

function renderProducts() {
  const products = state.products.filter((product) => {
    if (!state.search) return true;
    return `${product.name || ""} ${product.description || ""}`.toLowerCase().includes(state.search);
  });

  if (products.length === 0) {
    elements.productGrid.innerHTML = `
      <div class="empty-state">
        <span class="empty-symbol" aria-hidden="true">餐</span>
        <strong>${state.search ? "没有找到匹配的菜品" : "当前分类暂时没有可售菜品"}</strong>
        <p>${state.search ? "试试更短的关键词，或切换其他分类。" : "可以先看看其他分类。"}</p>
      </div>`;
    return;
  }

  elements.productGrid.innerHTML = products
    .map((product) => {
      const key = productKey(product);
      const hasFlavors = normalizeFlavorGroups(product.flavors).length > 0;
      return `
        <article class="product-card">
          <button class="product-image-button" type="button" data-action="details"
            data-product-key="${escapeHtml(key)}" aria-label="查看 ${escapeHtml(product.name)} 详情">
            <img src="${escapeHtml(product.image || PLACEHOLDER_IMAGE)}" alt="${escapeHtml(product.name)}" loading="lazy" />
          </button>
          <div class="product-info">
            ${product.tag ? `<span class="product-tag">${escapeHtml(product.tag)}</span>` : ""}
            <h3 title="${escapeHtml(product.name)}">${escapeHtml(product.name)}</h3>
            <p class="product-description">${escapeHtml(product.description || "今日新鲜制作")}</p>
            <div class="product-bottom">
              <span class="product-price">¥<strong>${formatPriceNumber(product.price)}</strong></span>
              <button class="add-button" type="button" data-action="quick-add"
                data-product-key="${escapeHtml(key)}" aria-label="${hasFlavors ? "选择口味并加入" : "加入"} ${escapeHtml(product.name)}">+</button>
            </div>
          </div>
        </article>`;
    })
    .join("");
}

function renderCart() {
  const summary = getCartSummary();
  if (state.cart.length === 0) {
    elements.cartItems.innerHTML = `
      <div class="cart-empty">
        <span class="cart-empty-icon" aria-hidden="true">餐</span>
        <strong>餐篮还是空的</strong>
        <p>挑几样喜欢的菜吧，加入后可以在这里调整数量。</p>
      </div>`;
  } else {
    elements.cartItems.innerHTML = state.cart
      .map(
        (item, index) => `
          <div class="cart-item">
            <img src="${escapeHtml(item.image || PLACEHOLDER_IMAGE)}" alt="" loading="lazy" />
            <div class="cart-item-info">
              <strong title="${escapeHtml(item.name || "餐品")}">${escapeHtml(item.name || "餐品")}</strong>
              <small title="${escapeHtml(item.dishFlavor || "")}">${escapeHtml(item.dishFlavor || "默认口味")}</small>
              <div class="cart-item-price">${formatCurrency(Number(item.amount || 0) * Number(item.number || 0))}</div>
            </div>
            <div class="quantity-stepper" aria-label="调整 ${escapeHtml(item.name || "餐品")} 数量">
              <button type="button" data-cart-action="sub" data-cart-index="${index}" aria-label="减少一份">−</button>
              <span>${Number(item.number || 0)}</span>
              <button type="button" data-cart-action="add" data-cart-index="${index}" aria-label="增加一份">+</button>
            </div>
          </div>`
      )
      .join("");
  }

  elements.subtotalPrice.textContent = formatCurrency(summary.subtotal);
  elements.packingPrice.textContent = formatCurrency(summary.packingFee);
  elements.totalPrice.textContent = formatCurrency(summary.total);
  elements.checkoutButton.disabled = summary.itemCount === 0;
  elements.checkoutHint.textContent = summary.itemCount ? `共 ${summary.itemCount} 件` : "请选择餐品";
  elements.clearCartButton.disabled = summary.itemCount === 0;
  elements.mobileCartCount.textContent = String(summary.itemCount);
  elements.mobileTotalPrice.textContent = formatCurrency(summary.total);
  elements.mobileCheckoutButton.disabled = summary.itemCount === 0;
}

function openProductModal(product) {
  state.selectedProduct = product;
  const flavorGroups = normalizeFlavorGroups(product.flavors);
  state.selectedFlavors = Object.fromEntries(flavorGroups.map((group, index) => [index, group.options[0] || ""]));

  elements.productModalImage.src = product.image || PLACEHOLDER_IMAGE;
  elements.productModalImage.alt = product.name || "菜品图片";
  elements.productModalTitle.textContent = product.name || "菜品详情";
  elements.productModalDescription.textContent = product.description || "今日新鲜制作";
  elements.productModalPrice.textContent = formatCurrency(product.price);
  elements.flavorGroups.innerHTML = flavorGroups.length
    ? flavorGroups
        .map(
          (group, groupIndex) => `
            <div class="flavor-group">
              <strong>${escapeHtml(group.name)}</strong>
              <div class="flavor-options">
                ${group.options
                  .map(
                    (option, optionIndex) => `
                      <button class="flavor-option${optionIndex === 0 ? " is-selected" : ""}" type="button"
                        data-flavor-group="${groupIndex}" data-flavor-value="${escapeHtml(option)}">${escapeHtml(option)}</button>`
                  )
                  .join("")}
              </div>
            </div>`
        )
        .join("")
    : '<div class="settings-hint"><strong>默认口味</strong><span>这款餐品不需要额外选择口味，可以直接加入餐篮。</span></div>';
  openModal("productModal");
}

// 购物车链路：演示模式在浏览器内增减；真实模式调用 add/sub/clean 后重新读取服务端购物车。
async function addProductToCart(product, dishFlavor) {
  if (!state.shopOpen) {
    showToast("商家当前已打烊，暂时不能加入餐篮。", "error", "无法点餐");
    return;
  }

  if (state.mode === "live") {
    try {
      const body = product.kind === "setmeal"
        ? { setmealId: product.id }
        : { dishId: product.id, dishFlavor: dishFlavor || "" };
      await apiRequest("/shoppingCart/add", { method: "POST", body });
      await refreshLiveCart();
      renderCart();
      showToast(`${product.name} 已加入餐篮。`, "success", "添加成功");
    } catch (error) {
      showToast(getErrorMessage(error), "error", "加入餐篮失败");
    }
    return;
  }

  const cartItem = {
    dishId: product.kind === "dish" ? product.id : null,
    setmealId: product.kind === "setmeal" ? product.id : null,
    dishFlavor: dishFlavor || "",
    name: product.name,
    amount: Number(product.price || 0),
    image: product.image || PLACEHOLDER_IMAGE,
    number: 1
  };
  const existing = state.cart.find((item) => cartIdentity(item) === cartIdentity(cartItem));
  if (existing) existing.number += 1;
  else state.cart.push(cartItem);
  persistDemoCart();
  renderCart();
  showToast(`${product.name} 已加入餐篮。`, "success", "添加成功");
}

async function updateCartItem(item, action) {
  if (state.mode === "live") {
    try {
      const body = {
        dishId: item.dishId || null,
        setmealId: item.setmealId || null,
        dishFlavor: item.dishFlavor || ""
      };
      await apiRequest(`/shoppingCart/${action === "add" ? "add" : "sub"}`, { method: "POST", body });
      await refreshLiveCart();
      renderCart();
    } catch (error) {
      showToast(getErrorMessage(error), "error", "餐篮更新失败");
    }
    return;
  }

  const existing = state.cart.find((cartItem) => cartIdentity(cartItem) === cartIdentity(item));
  if (!existing) return;
  existing.number += action === "add" ? 1 : -1;
  state.cart = state.cart.filter((cartItem) => Number(cartItem.number) > 0);
  persistDemoCart();
  renderCart();
}

async function clearCart() {
  if (state.cart.length === 0) return;
  if (state.mode === "live") {
    try {
      await apiRequest("/shoppingCart/clean", { method: "DELETE" });
      state.cart = [];
      renderCart();
    } catch (error) {
      showToast(getErrorMessage(error), "error", "清空餐篮失败");
    }
    return;
  }
  state.cart = [];
  persistDemoCart();
  renderCart();
}

async function openCheckout() {
  const summary = getCartSummary();
  if (!summary.itemCount) {
    showToast("先挑选几样喜欢的餐品吧。", "info", "餐篮为空");
    return;
  }
  if (!state.shopOpen) {
    showToast("商家当前已打烊，暂时不能提交订单。", "error", "无法结算");
    return;
  }

  elements.checkoutItemCount.textContent = String(summary.itemCount);
  elements.checkoutTotal.textContent = formatCurrency(summary.total);
  elements.addressModeTip.textContent = state.mode === "live" ? "来自当前登录用户" : "演示地址";
  elements.confirmOrderButton.disabled = true;
  openModal("checkoutModal");

  if (state.mode === "live") {
    elements.addressSelect.innerHTML = '<option value="">正在加载地址…</option>';
    elements.addressPreview.textContent = "";
    try {
      const addresses = await apiRequest("/addressBook/list");
      state.addresses = Array.isArray(addresses) ? addresses : [];
    } catch (error) {
      state.addresses = [];
      showToast(getErrorMessage(error), "error", "地址加载失败");
    }
  } else {
    state.addresses = DEMO_ADDRESSES.map((address) => ({ ...address }));
  }
  renderAddressOptions();
}

function renderAddressOptions() {
  if (state.addresses.length === 0) {
    elements.addressSelect.innerHTML = '<option value="">暂无可用地址</option>';
    elements.addressSelect.disabled = true;
    elements.addressPreview.innerHTML = "请先在用户地址功能中新增一个收货地址，再提交订单。";
    elements.confirmOrderButton.disabled = true;
    return;
  }

  const ordered = [...state.addresses].sort((a, b) => Number(b.isDefault || 0) - Number(a.isDefault || 0));
  state.addresses = ordered;
  elements.addressSelect.disabled = false;
  elements.addressSelect.innerHTML = ordered
    .map(
      (address) =>
        `<option value="${escapeHtml(address.id)}">${address.isDefault ? "[默认] " : ""}${escapeHtml(address.consignee || "收货人")} · ${escapeHtml(maskPhone(address.phone))}</option>`
    )
    .join("");
  elements.confirmOrderButton.disabled = false;
  renderSelectedAddress();
}

function renderSelectedAddress() {
  const selected = state.addresses.find((address) => String(address.id) === elements.addressSelect.value);
  if (!selected) {
    elements.addressPreview.textContent = "请选择送达地址";
    elements.confirmOrderButton.disabled = true;
    return;
  }
  const fullAddress = [selected.provinceName, selected.cityName, selected.districtName, selected.detail]
    .filter(Boolean)
    .join("");
  elements.addressPreview.innerHTML = `
    <strong>${escapeHtml(selected.consignee || "收货人")} · ${escapeHtml(maskPhone(selected.phone))}${selected.label ? ` · ${escapeHtml(selected.label)}` : ""}</strong>
    ${escapeHtml(fullAddress || selected.detail || "未填写详细地址")}`;
  elements.confirmOrderButton.disabled = false;
}

// 下单链路：确认页汇总地址与配送参数；真实模式把 OrdersSubmitDTO 同步提交给 /order/submit。
async function submitOrder() {
  const summary = getCartSummary();
  const addressId = elements.addressSelect.value;
  if (!addressId || !summary.itemCount) return;

  const deliveryMinutes = Number(elements.deliveryTimeSelect.value || 35);
  const tablewareValue = elements.tablewareSelect.value;
  const tablewareStatus = tablewareValue === "auto" ? 1 : 0;
  const tablewareNumber = tablewareValue === "auto" ? summary.itemCount : Number(tablewareValue || 0);
  const orderPayload = {
    addressBookId: state.mode === "live" ? Number(addressId) : addressId,
    payMethod: 1,
    remark: elements.remarkInput.value.trim(),
    estimatedDeliveryTime: formatDateTime(new Date(Date.now() + deliveryMinutes * 60 * 1000)),
    deliveryStatus: 1,
    tablewareNumber,
    tablewareStatus,
    packAmount: summary.itemCount,
    amount: Number(summary.total.toFixed(2))
  };

  setBusy(elements.confirmOrderButton, true, "正在提交…");
  try {
    let order;
    if (state.mode === "live") {
      order = await apiRequest("/order/submit", { method: "POST", body: orderPayload });
      await refreshLiveCart();
    } else {
      await delay(480);
      order = { orderNumber: `DEMO${Date.now()}`, id: Date.now() };
      state.cart = [];
      persistDemoCart();
    }
    renderCart();
    closeModal("checkoutModal");
    elements.remarkInput.value = "";
    elements.successMessage.textContent = state.mode === "live"
      ? "订单已经写入后端并通知商家，请耐心等待接单。"
      : "这是演示订单，没有写入数据库；页面交互流程已完整走通。";
    elements.successOrderNumber.textContent = `订单号：${order?.orderNumber || order?.id || "已生成"}`;
    openModal("successModal");
  } catch (error) {
    showToast(getErrorMessage(error), "error", "订单提交失败");
  } finally {
    setBusy(elements.confirmOrderButton, false, "确认下单");
  }
}

function openSettings() {
  elements.tokenInput.value = state.token;
  openModal("settingsModal");
  setTimeout(() => elements.tokenInput.focus(), 30);
}

async function saveAndConnectToken() {
  const token = elements.tokenInput.value.trim();
  if (!token) {
    localStorage.removeItem(TOKEN_KEY);
    state.token = "";
    closeModal("settingsModal");
    useDemoMode({ showMessage: true });
    return;
  }

  try {
    await connectLive(token);
    closeModal("settingsModal");
  } catch (error) {
    showToast(getErrorMessage(error), "error", "连接失败");
  }
}

// API 统一出口：负责代理前缀、authentication 请求头、JSON 序列化及 Result.code 错误转换。
async function apiRequest(path, { method = "GET", query, body, useToken = true } = {}) {
  const queryString = query
    ? `?${new URLSearchParams(Object.entries(query).filter(([, value]) => value !== undefined && value !== null)).toString()}`
    : "";
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (useToken && state.token) headers.authentication = state.token;

  let response;
  try {
    response = await fetch(`${state.apiBase}${path}${queryString}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body)
    });
  } catch (_error) {
    throw new Error("无法访问后端，请确认使用 Nginx 地址打开页面，并检查后端服务是否已启动");
  }

  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(payload?.msg || `接口请求失败（HTTP ${response.status}）`);
  }
  if (!payload || Number(payload.code) !== 1) {
    throw new Error(payload?.msg || "后端返回了未成功的结果");
  }
  return payload.data;
}

function normalizeFlavorGroups(flavors) {
  if (!Array.isArray(flavors)) return [];
  return flavors
    .map((flavor) => {
      let options = flavor?.value;
      if (typeof options === "string") {
        try {
          options = JSON.parse(options);
        } catch (_error) {
          options = options.split(/[,，、]/).map((item) => item.trim());
        }
      }
      if (!Array.isArray(options)) options = [];
      return {
        name: flavor?.name || "口味",
        options: options.map(String).filter(Boolean)
      };
    })
    .filter((group) => group.options.length > 0);
}

// 纯函数区：价格、主键、转义和格式化逻辑集中在这里，避免散落在各个渲染方法中。
function getCartSummary() {
  const itemCount = state.cart.reduce((sum, item) => sum + Number(item.number || 0), 0);
  const subtotal = state.cart.reduce(
    (sum, item) => sum + Number(item.amount || 0) * Number(item.number || 0),
    0
  );
  const packingFee = itemCount;
  return { itemCount, subtotal, packingFee, total: subtotal + packingFee };
}

function categoryKey(category) {
  return `${category?.kind || "dish"}:${category?.id ?? ""}`;
}

function productKey(product) {
  return `${product?.kind || state.activeCategory?.kind || "dish"}:${product?.id ?? ""}`;
}

function findCurrentProduct(key) {
  return state.products.find((product) => productKey(product) === key);
}

function cartIdentity(item) {
  const type = item.dishId ? "dish" : "setmeal";
  const id = item.dishId || item.setmealId;
  return `${type}:${id}:${item.dishFlavor || ""}`;
}

function readDemoCart() {
  try {
    const value = JSON.parse(localStorage.getItem(DEMO_CART_KEY) || "[]");
    return Array.isArray(value) ? value : [];
  } catch (_error) {
    return [];
  }
}

function persistDemoCart() {
  localStorage.setItem(DEMO_CART_KEY, JSON.stringify(state.cart));
}

function openModal(id) {
  const modal = document.getElementById(id);
  if (!modal) return;
  state.lastFocusedElement = document.activeElement;
  modal.hidden = false;
  document.body.classList.add("has-modal");
  const focusTarget = modal.querySelector("button, input, textarea, select");
  setTimeout(() => focusTarget?.focus(), 20);
}

function closeModal(id) {
  const modal = document.getElementById(id);
  if (!modal) return;
  modal.hidden = true;
  if (!document.querySelector(".modal:not([hidden])")) document.body.classList.remove("has-modal");
  if (state.lastFocusedElement instanceof HTMLElement) state.lastFocusedElement.focus();
}

function showToast(message, type = "info", title = "提示") {
  const toast = document.createElement("div");
  toast.className = `toast is-${type}`;
  toast.innerHTML = `<span aria-hidden="true">${type === "success" ? "✓" : type === "error" ? "!" : "i"}</span><div><strong>${escapeHtml(title)}</strong>${escapeHtml(message)}</div>`;
  elements.toastRegion.appendChild(toast);
  setTimeout(() => toast.remove(), 3600);
}

function setBusy(button, busy, label) {
  if (!button) return;
  button.disabled = busy;
  button.textContent = label;
}

function formatCurrency(value) {
  return `¥${Number(value || 0).toFixed(2)}`;
}

function formatPriceNumber(value) {
  const number = Number(value || 0);
  return Number.isInteger(number) ? String(number) : number.toFixed(2);
}

function formatDateTime(date) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
}

function maskPhone(phone) {
  const value = String(phone || "");
  if (/^\d{11}$/.test(value)) return `${value.slice(0, 3)}****${value.slice(-4)}`;
  return value || "未填写电话";
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function cssEscape(value) {
  if (window.CSS?.escape) return window.CSS.escape(String(value));
  return String(value).replace(/[^a-zA-Z0-9_-]/g, "\\$&");
}

function getErrorMessage(error) {
  return error instanceof Error ? error.message : "发生了未知错误";
}

function delay(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}
