import time

import httpx


class JavaError(RuntimeError):
    pass


class UnknownWriteOutcome(JavaError):
    pass


class JavaClient:
    def __init__(
        self, base_url, *, timeout=5, read_retries=1, token_header="authentication", transport=None
    ):
        self.client = httpx.Client(
            base_url=base_url, timeout=timeout, transport=transport, follow_redirects=False
        )
        self.read_retries = read_retries
        self.token_header = token_header

    def request(self, method, path, token, *, write=False, params=None):
        attempts = 1 if write else self.read_retries + 1
        for attempt in range(attempts):
            try:
                response = self.client.request(
                    method, path, headers={self.token_header: token}, params=params
                )
                if response.status_code >= 500:
                    if write:
                        raise UnknownWriteOutcome("操作结果暂无法确认，请先查询订单")
                    if attempt + 1 < attempts:
                        time.sleep(0.1 * (attempt + 1))
                        continue
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, dict) or type(payload.get("code")) is not int:
                    raise ValueError("invalid Result envelope")
                if payload["code"] != 1:
                    raise JavaError("业务请求未获批准，请重新查询订单状态")
                return payload.get("data")
            except (httpx.TimeoutException, httpx.TransportError) as error:
                if write:
                    raise UnknownWriteOutcome("操作结果暂无法确认，请先查询订单") from error
                if attempt + 1 == attempts:
                    raise JavaError("订单服务暂不可用，请稍后再试") from error
                time.sleep(0.1 * (attempt + 1))
            except (ValueError, httpx.HTTPStatusError) as error:
                if write and not isinstance(error, httpx.HTTPStatusError):
                    raise UnknownWriteOutcome("操作结果暂无法确认，请先查询订单") from error
                raise JavaError("订单服务响应异常，请稍后再试") from error

    def history(self, token, page=1, page_size=20):
        data = self.request(
            "GET", "/user/order/historyOrders", token, params={"page": page, "pageSize": page_size}
        )
        if not isinstance(data, dict) or not isinstance(data.get("records"), list):
            raise JavaError("订单列表格式异常")
        return data

    def detail(self, token, order_id):
        data = self.request("GET", f"/user/order/orderDetail/{order_id}", token)
        if not isinstance(data, dict):
            raise JavaError("订单不存在或不属于当前用户")
        return data

    def cancel(self, token, order_id):
        return self.request("PUT", f"/user/order/cancel/{order_id}", token, write=True)

    def remind(self, token, order_id):
        # Java uses GET for this side effect; never infer retry safety from HTTP verb.
        return self.request("GET", f"/user/order/reminder/{order_id}", token, write=True)

    def reachable(self):
        try:
            response = self.client.get("/user/shop/status")
            return response.status_code < 500
        except httpx.HTTPError:
            return False

    def close(self):
        self.client.close()
