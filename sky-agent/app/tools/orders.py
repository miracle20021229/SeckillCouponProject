def list_orders(client, token, arguments):
    return client.history(token, page=arguments.page)


def order_detail(client, token, arguments):
    return client.detail(token, arguments.order_id)


def cancel(client, token, arguments):
    return client.cancel(token, arguments.order_id)


def remind(client, token, arguments):
    return client.remind(token, arguments.order_id)
