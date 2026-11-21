(function () {
  "use strict";

  var ROUTE_PATH = "/seckillCoupon";
  var ROUTE_NAME = "SeckillCouponExtension";
  var INSTALL_FLAG = "__skySeckillCouponInstalled";

  function waitForApplication(attempt) {
    var appElement = document.getElementById("app");
    var app = appElement && appElement.__vue__;

    if (app && app.$router) {
      installExtension(app);
      return;
    }

    if (attempt < 200) {
      window.setTimeout(function () {
        waitForApplication(attempt + 1);
      }, 50);
    } else if (window.console) {
      console.error("秒杀券页面加载失败：未找到 Vue 应用实例");
    }
  }

  function installExtension(app) {
    if (window[INSTALL_FLAG]) {
      return;
    }
    window[INSTALL_FLAG] = true;

    var router = app.$router;
    var routes = router.options && router.options.routes;
    var layoutRoute = findRoute(routes, "/");

    if (!layoutRoute || !layoutRoute.component || !layoutRoute.children) {
      console.error("秒杀券页面加载失败：未找到后台 Layout 路由");
      return;
    }

    var existed = findRoute(layoutRoute.children, "seckillCoupon");
    if (existed) {
      return;
    }

    var pageComponent = createPageComponent();
    var routeMeta = {
      title: "秒杀券管理",
      icon: "icon-combo"
    };
    var menuRoute = {
      path: "seckillCoupon",
      name: ROUTE_NAME,
      component: pageComponent,
      meta: routeMeta
    };

    // Sidebar 直接读取 router.options.routes，因此这里同步追加菜单描述。
    layoutRoute.children.push(menuRoute);

    // Vue Router 3 运行时追加真实路由，复用现有 Layout 保持左侧菜单和顶部导航。
    router.addRoutes([
      {
        path: "/",
        component: layoutRoute.component,
        children: [menuRoute]
      }
    ]);

    forceUpdateTree(app);

    if (window.location.hash.indexOf("#/seckillCoupon") === 0) {
      router.replace(ROUTE_PATH);
    }
  }

  function findRoute(routes, path) {
    if (!routes) {
      return null;
    }
    for (var i = 0; i < routes.length; i += 1) {
      if (routes[i].path === path) {
        return routes[i];
      }
    }
    return null;
  }

  function forceUpdateTree(vm) {
    if (!vm) {
      return;
    }
    if (typeof vm.$forceUpdate === "function") {
      vm.$forceUpdate();
    }
    var children = vm.$children || [];
    for (var i = 0; i < children.length; i += 1) {
      forceUpdateTree(children[i]);
    }
  }

  function createPageComponent() {
    return {
      name: "SeckillCouponExtensionPage",
      render: function (createElement) {
        return createElement("div", {
          class: "seckill-extension-host"
        });
      },
      mounted: function () {
        this.__seckillCouponCleanup = mountCouponManager(this.$el, this);
      },
      beforeDestroy: function () {
        if (this.__seckillCouponCleanup) {
          this.__seckillCouponCleanup();
        }
      }
    };
  }

  function mountCouponManager(host, pageVm) {
    var state = {
      name: "",
      status: "",
      page: 1,
      pageSize: 10,
      total: 0,
      rows: [],
      loading: false,
      editingId: null
    };

    host.innerHTML = pageTemplate();

    var nameInput = host.querySelector('[data-role="search-name"]');
    var statusSelect = host.querySelector('[data-role="search-status"]');
    var tableBody = host.querySelector('[data-role="table-body"]');
    var pagination = host.querySelector('[data-role="pagination"]');
    var pageSizeSelect = host.querySelector('[data-role="page-size"]');
    var modal = host.querySelector('[data-role="modal"]');
    var modalTitle = host.querySelector('[data-role="modal-title"]');
    var form = host.querySelector('[data-role="form"]');
    var submitButton = host.querySelector('[data-role="submit"]');

    function notify(type, message) {
      if (pageVm && typeof pageVm.$message === "function") {
        pageVm.$message({ type: type, message: message });
      } else {
        window.alert(message);
      }
    }

    function confirmAction(message) {
      if (pageVm && typeof pageVm.$confirm === "function") {
        return pageVm
          .$confirm(message, "提示", {
            confirmButtonText: "确定",
            cancelButtonText: "取消",
            type: "warning",
            customClass: "customClass"
          })
          .then(function () {
            return true;
          })
          .catch(function () {
            return false;
          });
      }
      return Promise.resolve(window.confirm(message));
    }

    function loadCoupons() {
      state.loading = true;
      renderTable();

      var query = [
        "page=" + encodeURIComponent(state.page),
        "pageSize=" + encodeURIComponent(state.pageSize)
      ];
      if (state.name) {
        query.push("name=" + encodeURIComponent(state.name));
      }
      if (state.status !== "") {
        query.push("status=" + encodeURIComponent(state.status));
      }

      return apiRequest("/seckillCoupon/page?" + query.join("&"))
        .then(function (data) {
          state.rows = (data && data.records) || [];
          state.total = Number((data && data.total) || 0);
        })
        .catch(function (error) {
          state.rows = [];
          state.total = 0;
          notify("error", error.message || "秒杀券列表加载失败");
        })
        .then(function () {
          state.loading = false;
          renderTable();
          renderPagination();
        });
    }

    function renderTable() {
      if (state.loading) {
        tableBody.innerHTML =
          '<tr><td class="seckill-coupon-empty" colspan="9">正在加载秒杀券...</td></tr>';
        return;
      }

      if (!state.rows.length) {
        tableBody.innerHTML =
          '<tr><td class="seckill-coupon-empty" colspan="9">暂无秒杀券数据</td></tr>';
        return;
      }

      tableBody.innerHTML = state.rows
        .map(function (row) {
          var enabled = Number(row.status) === 1;
          var stock =
            escapeHtml(row.remainingStock) + " / " + escapeHtml(row.totalStock);
          return (
            "<tr>" +
            '<td title="' + escapeHtml(row.name) + '">' + escapeHtml(row.name) + "</td>" +
            "<td>￥" + formatMoney(row.thresholdAmount) + "</td>" +
            "<td>￥" + formatMoney(row.discountAmount) + "</td>" +
            "<td>" + stock + "</td>" +
            "<td>" + formatDate(row.claimStartTime) + "</td>" +
            "<td>" + formatDate(row.claimEndTime) + "</td>" +
            '<td><span class="seckill-coupon-status ' +
            (enabled ? "" : "seckill-coupon-status-disabled") +
            '">' +
            (enabled ? "启用" : "停用") +
            "</span></td>" +
            "<td>" + formatDate(row.updateTime) + "</td>" +
            '<td><button type="button" class="seckill-coupon-btn seckill-coupon-btn-text" data-action="edit" data-id="' +
            escapeHtml(row.id) +
            '" ' +
            (enabled ? 'disabled title="请先停用再修改"' : "") +
            ">修改</button>" +
            '<button type="button" class="seckill-coupon-btn seckill-coupon-btn-text ' +
            (enabled ? "seckill-coupon-btn-danger" : "") +
            '" data-action="status" data-id="' +
            escapeHtml(row.id) +
            '" data-status="' +
            escapeHtml(row.status) +
            '">' +
            (enabled ? "停用" : "启用") +
            "</button></td>" +
            "</tr>"
          );
        })
        .join("");
    }

    function renderPagination() {
      var pageCount = Math.max(1, Math.ceil(state.total / state.pageSize));
      if (state.page > pageCount) {
        state.page = pageCount;
      }

      var start = Math.max(1, state.page - 2);
      var end = Math.min(pageCount, start + 4);
      start = Math.max(1, end - 4);
      var buttons = [];

      buttons.push(
        '<span class="seckill-coupon-page-total">共 ' + state.total + " 条</span>"
      );
      buttons.push(
        '<button type="button" class="seckill-coupon-page-btn" data-page="' +
          (state.page - 1) +
          '" ' +
          (state.page <= 1 ? "disabled" : "") +
          ">&lt;</button>"
      );

      for (var i = start; i <= end; i += 1) {
        buttons.push(
          '<button type="button" class="seckill-coupon-page-btn ' +
            (i === state.page ? "is-active" : "") +
            '" data-page="' +
            i +
            '">' +
            i +
            "</button>"
        );
      }

      buttons.push(
        '<button type="button" class="seckill-coupon-page-btn" data-page="' +
          (state.page + 1) +
          '" ' +
          (state.page >= pageCount ? "disabled" : "") +
          ">&gt;</button>"
      );
      pagination.innerHTML = buttons.join("");
      pageSizeSelect.value = String(state.pageSize);
    }

    function openModal(row) {
      state.editingId = row ? row.id : null;
      modalTitle.textContent = row ? "修改秒杀券" : "新增秒杀券";
      form.elements.name.value = row ? valueOrEmpty(row.name) : "";
      form.elements.thresholdAmount.value = row
        ? valueOrEmpty(row.thresholdAmount)
        : "0.00";
      form.elements.discountAmount.value = row
        ? valueOrEmpty(row.discountAmount)
        : "";
      form.elements.totalStock.value = row ? valueOrEmpty(row.totalStock) : "";
      form.elements.claimStartTime.value = row
        ? toDateTimeLocal(row.claimStartTime)
        : "";
      form.elements.claimEndTime.value = row
        ? toDateTimeLocal(row.claimEndTime)
        : "";
      modal.hidden = false;
      window.setTimeout(function () {
        form.elements.name.focus();
      }, 0);
    }

    function closeModal() {
      modal.hidden = true;
      state.editingId = null;
      form.reset();
      submitButton.disabled = false;
      submitButton.textContent = "确 定";
    }

    function submitForm() {
      var payload;
      try {
        payload = readAndValidateForm(form, state.editingId);
      } catch (error) {
        notify("error", error.message);
        return;
      }

      submitButton.disabled = true;
      submitButton.textContent = "保存中...";

      apiRequest("/seckillCoupon", {
        method: state.editingId ? "PUT" : "POST",
        body: JSON.stringify(payload)
      })
        .then(function () {
          notify("success", state.editingId ? "秒杀券修改成功" : "秒杀券新增成功");
          closeModal();
          state.page = 1;
          return loadCoupons();
        })
        .catch(function (error) {
          notify("error", error.message || "秒杀券保存失败");
          submitButton.disabled = false;
          submitButton.textContent = "确 定";
        });
    }

    function changeStatus(row) {
      var nextStatus = Number(row.status) === 1 ? 0 : 1;
      var actionText = nextStatus === 1 ? "启用" : "停用";
      confirmAction("确认" + actionText + "秒杀券“" + row.name + "”吗？").then(
        function (confirmed) {
          if (!confirmed) {
            return;
          }
          apiRequest(
            "/seckillCoupon/status/" +
              nextStatus +
              "?id=" +
              encodeURIComponent(row.id),
            { method: "POST" }
          )
            .then(function () {
              notify("success", "秒杀券已" + actionText);
              return loadCoupons();
            })
            .catch(function (error) {
              notify("error", error.message || actionText + "失败");
            });
        }
      );
    }

    function findRow(id) {
      for (var i = 0; i < state.rows.length; i += 1) {
        if (String(state.rows[i].id) === String(id)) {
          return state.rows[i];
        }
      }
      return null;
    }

    function onHostClick(event) {
      var target = event.target;
      var action = target && target.getAttribute("data-action");
      if (action === "search") {
        state.name = nameInput.value.trim();
        state.status = statusSelect.value;
        state.page = 1;
        loadCoupons();
      } else if (action === "reset") {
        nameInput.value = "";
        statusSelect.value = "";
        state.name = "";
        state.status = "";
        state.page = 1;
        loadCoupons();
      } else if (action === "add") {
        openModal(null);
      } else if (action === "edit") {
        var editRow = findRow(target.getAttribute("data-id"));
        if (editRow) {
          openModal(editRow);
        }
      } else if (action === "status") {
        var statusRow = findRow(target.getAttribute("data-id"));
        if (statusRow) {
          changeStatus(statusRow);
        }
      } else if (action === "close-modal") {
        closeModal();
      } else if (action === "submit") {
        submitForm();
      }
    }

    function onPaginationClick(event) {
      var pageValue = event.target && event.target.getAttribute("data-page");
      if (!pageValue || event.target.disabled) {
        return;
      }
      var nextPage = Number(pageValue);
      var pageCount = Math.max(1, Math.ceil(state.total / state.pageSize));
      if (nextPage >= 1 && nextPage <= pageCount && nextPage !== state.page) {
        state.page = nextPage;
        loadCoupons();
      }
    }

    function onNameKeydown(event) {
      if (event.key === "Enter") {
        state.name = nameInput.value.trim();
        state.status = statusSelect.value;
        state.page = 1;
        loadCoupons();
      }
    }

    function onPageSizeChange() {
      state.pageSize = Number(pageSizeSelect.value);
      state.page = 1;
      loadCoupons();
    }

    function onModalClick(event) {
      if (event.target === modal) {
        closeModal();
      }
    }

    function onDocumentKeydown(event) {
      if (event.key === "Escape" && !modal.hidden) {
        closeModal();
      }
    }

    host.addEventListener("click", onHostClick);
    pagination.addEventListener("click", onPaginationClick);
    nameInput.addEventListener("keydown", onNameKeydown);
    pageSizeSelect.addEventListener("change", onPageSizeChange);
    modal.addEventListener("click", onModalClick);
    document.addEventListener("keydown", onDocumentKeydown);

    loadCoupons();

    return function cleanup() {
      host.removeEventListener("click", onHostClick);
      pagination.removeEventListener("click", onPaginationClick);
      nameInput.removeEventListener("keydown", onNameKeydown);
      pageSizeSelect.removeEventListener("change", onPageSizeChange);
      modal.removeEventListener("click", onModalClick);
      document.removeEventListener("keydown", onDocumentKeydown);
    };
  }

  function readAndValidateForm(form, id) {
    var name = form.elements.name.value.trim();
    var thresholdAmount = Number(form.elements.thresholdAmount.value);
    var discountAmount = Number(form.elements.discountAmount.value);
    var totalStock = Number(form.elements.totalStock.value);
    var claimStartTime = form.elements.claimStartTime.value;
    var claimEndTime = form.elements.claimEndTime.value;

    if (!name) {
      throw new Error("秒杀券名称不能为空");
    }
    if (name.length > 64) {
      throw new Error("秒杀券名称长度不能超过64个字符");
    }
    if (!isFinite(thresholdAmount) || thresholdAmount < 0) {
      throw new Error("使用门槛金额不能小于0");
    }
    if (!isFinite(discountAmount) || discountAmount <= 0) {
      throw new Error("优惠金额必须大于0");
    }
    if (thresholdAmount > 0 && discountAmount > thresholdAmount) {
      throw new Error("优惠金额不能大于使用门槛金额");
    }
    if (!isFinite(totalStock) || totalStock <= 0 || Math.floor(totalStock) !== totalStock) {
      throw new Error("总库存必须是大于0的整数");
    }
    if (!claimStartTime || !claimEndTime) {
      throw new Error("领取开始时间和结束时间不能为空");
    }
    if (claimStartTime >= claimEndTime) {
      throw new Error("领取开始时间必须早于结束时间");
    }

    var payload = {
      name: name,
      thresholdAmount: thresholdAmount,
      discountAmount: discountAmount,
      totalStock: totalStock,
      claimStartTime: toServerDateTime(claimStartTime),
      claimEndTime: toServerDateTime(claimEndTime)
    };
    if (id !== null && typeof id !== "undefined") {
      payload.id = id;
    }
    return payload;
  }

  function apiRequest(path, options) {
    options = options || {};
    var headers = options.headers || {};
    headers.Accept = "application/json";
    if (options.body) {
      headers["Content-Type"] = "application/json";
    }

    var token = getCookie("token");
    if (token) {
      headers.token = token;
    }

    return window
      .fetch("/api" + path, {
        method: options.method || "GET",
        headers: headers,
        body: options.body,
        credentials: "same-origin"
      })
      .then(function (response) {
        if (response.status === 401) {
          window.location.href = "/#/login";
          throw new Error("登录已失效，请重新登录");
        }
        return response.text().then(function (text) {
          var data;
          try {
            data = text ? JSON.parse(text) : {};
          } catch (error) {
            throw new Error("服务器返回了无法解析的数据");
          }
          if (!response.ok) {
            throw new Error(data.msg || data.desc || "请求失败：" + response.status);
          }
          return data;
        });
      })
      .then(function (result) {
        if (Number(result.code) !== 1) {
          throw new Error(result.msg || result.desc || "业务处理失败");
        }
        return result.data;
      });
  }

  function getCookie(name) {
    var encodedName = encodeURIComponent(name) + "=";
    var cookies = document.cookie ? document.cookie.split("; ") : [];
    for (var i = 0; i < cookies.length; i += 1) {
      if (cookies[i].indexOf(encodedName) === 0) {
        return decodeURIComponent(cookies[i].substring(encodedName.length));
      }
    }
    return "";
  }

  function pageTemplate() {
    return (
      '<div class="seckill-coupon-page dashboard-container">' +
      '<div class="seckill-coupon-card container">' +
      '<div class="seckill-coupon-toolbar">' +
      '<div class="seckill-coupon-field"><label>券名称：</label><input class="seckill-coupon-input" data-role="search-name" maxlength="64" placeholder="请输入券名称"></div>' +
      '<div class="seckill-coupon-field"><label>状态：</label><select class="seckill-coupon-select" data-role="search-status"><option value="">全部</option><option value="0">停用</option><option value="1">启用</option></select></div>' +
      '<button type="button" class="seckill-coupon-btn" data-action="search">查询</button>' +
      '<button type="button" class="seckill-coupon-btn" data-action="reset">重置</button>' +
      '<div class="seckill-coupon-toolbar-actions"><button type="button" class="seckill-coupon-btn seckill-coupon-btn-primary" data-action="add">+ 新增秒杀券</button></div>' +
      "</div>" +
      '<div class="seckill-coupon-table-wrap"><table class="seckill-coupon-table">' +
      "<thead><tr>" +
      '<th style="width:130px">券名称</th>' +
      '<th style="width:90px">使用门槛</th>' +
      '<th style="width:90px">优惠金额</th>' +
      '<th style="width:90px">剩余/总库存</th>' +
      '<th style="width:135px">开始领取时间</th>' +
      '<th style="width:135px">结束领取时间</th>' +
      '<th style="width:70px">状态</th>' +
      '<th style="width:135px">更新时间</th>' +
      '<th style="width:125px">操作</th>' +
      '</tr></thead><tbody data-role="table-body"></tbody></table></div>' +
      '<div class="seckill-coupon-pagination"><select class="seckill-coupon-select" data-role="page-size" style="width:100px"><option value="10">10条/页</option><option value="20">20条/页</option><option value="30">30条/页</option><option value="40">40条/页</option></select><div data-role="pagination"></div></div>' +
      "</div>" +
      '<div class="seckill-coupon-modal" data-role="modal" hidden>' +
      '<div class="seckill-coupon-dialog" role="dialog" aria-modal="true">' +
      '<div class="seckill-coupon-dialog-header"><h3 data-role="modal-title">新增秒杀券</h3><button type="button" class="seckill-coupon-dialog-close" data-action="close-modal" aria-label="关闭">×</button></div>' +
      '<form class="seckill-coupon-form" data-role="form" onsubmit="return false">' +
      '<div class="seckill-coupon-form-item seckill-coupon-form-item-full"><label class="seckill-coupon-required">券名称</label><input class="seckill-coupon-input" name="name" maxlength="64" placeholder="例如：满30减8秒杀券"></div>' +
      '<div class="seckill-coupon-form-item"><label class="seckill-coupon-required">使用门槛金额</label><input class="seckill-coupon-input" name="thresholdAmount" type="number" min="0" step="0.01" placeholder="0.00"></div>' +
      '<div class="seckill-coupon-form-item"><label class="seckill-coupon-required">优惠金额</label><input class="seckill-coupon-input" name="discountAmount" type="number" min="0.01" step="0.01" placeholder="0.00"></div>' +
      '<div class="seckill-coupon-form-item seckill-coupon-form-item-full"><label class="seckill-coupon-required">总库存</label><input class="seckill-coupon-input" name="totalStock" type="number" min="1" step="1" placeholder="请输入正整数"></div>' +
      '<div class="seckill-coupon-form-item"><label class="seckill-coupon-required">开始领取时间</label><input class="seckill-coupon-input" name="claimStartTime" type="datetime-local"></div>' +
      '<div class="seckill-coupon-form-item"><label class="seckill-coupon-required">结束领取时间</label><input class="seckill-coupon-input" name="claimEndTime" type="datetime-local"></div>' +
      '<p class="seckill-coupon-form-tip">新增后默认为停用；启用中的券需要先停用才能修改。修改总库存时，后端会保留已经领取的数量。</p>' +
      "</form>" +
      '<div class="seckill-coupon-dialog-footer"><button type="button" class="seckill-coupon-btn" data-action="close-modal">取 消</button><button type="button" class="seckill-coupon-btn seckill-coupon-btn-primary" data-role="submit" data-action="submit">确 定</button></div>' +
      "</div></div></div>"
    );
  }

  function escapeHtml(value) {
    if (value === null || typeof value === "undefined") {
      return "-";
    }
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/\"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function formatMoney(value) {
    var number = Number(value);
    return isFinite(number) ? number.toFixed(2) : "0.00";
  }

  function formatDate(value) {
    if (!value) {
      return "-";
    }
    if (Object.prototype.toString.call(value) === "[object Array]") {
      return (
        value[0] +
        "-" +
        pad(value[1]) +
        "-" +
        pad(value[2]) +
        " " +
        pad(value[3] || 0) +
        ":" +
        pad(value[4] || 0)
      );
    }
    return String(value).replace("T", " ").substring(0, 16);
  }

  function toDateTimeLocal(value) {
    var formatted = formatDate(value);
    return formatted === "-" ? "" : formatted.replace(" ", "T");
  }

  function toServerDateTime(value) {
    var result = String(value).replace("T", " ");
    return result.length === 16 ? result + ":00" : result;
  }

  function valueOrEmpty(value) {
    return value === null || typeof value === "undefined" ? "" : String(value);
  }

  function pad(value) {
    return String(value).length < 2 ? "0" + value : String(value);
  }

  waitForApplication(0);
})();
