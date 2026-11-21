from collections.abc import Callable
from dataclasses import dataclass

from app.tools import orders
from app.tools.base import ListArguments, OrderArguments


@dataclass(frozen=True)
class Tool:
    name: str
    arguments: type
    handler: Callable
    write: bool = False
    confirmation: bool = False


TOOLS = {
    "list_orders": Tool("list_orders", ListArguments, orders.list_orders),
    "order_detail": Tool("order_detail", OrderArguments, orders.order_detail),
    "remind": Tool("remind", OrderArguments, orders.remind, write=True),
    "cancel": Tool("cancel", OrderArguments, orders.cancel, write=True, confirmation=True),
}
