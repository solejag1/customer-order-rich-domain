"""Богатая доменная модель заказа. Все денежные значения — целые копейки."""

from dataclasses import dataclass
from typing import ClassVar, Dict, Optional, Tuple


class DomainError(ValueError):
    """Операция нарушает бизнес-правила модели."""


def _require_text(value: str, label: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise DomainError(f"{label}: требуется непустая строка")


def _require_money(value: int) -> None:
    # bool наследует int, но денежным значением в этой модели не является.
    if type(value) is not int or value < 0:
        raise DomainError("Деньги должны быть неотрицательным целым числом копеек")


def _require_quantity(quantity: int) -> None:
    if type(quantity) is not int or not 1 <= quantity <= OrderLine.MAX_QUANTITY:
        raise DomainError("Количество должно быть целым числом от 1 до 5")


@dataclass(frozen=True)
class Product:
    """Неизменяемые сведения о товаре и его цене на момент добавления."""

    sku: str
    name: str
    price: int

    def __post_init__(self) -> None:
        _require_text(self.sku, "Артикул")
        _require_text(self.name, "Наименование")
        _require_money(self.price)


@dataclass(frozen=True)
class OrderLine:
    """Позиция отвечает за количество товара и собственную сумму."""

    MAX_QUANTITY: ClassVar[int] = 5

    product: Product
    quantity: int

    def __post_init__(self) -> None:
        if not isinstance(self.product, Product):
            raise DomainError("Позиция должна содержать товар Product")
        _require_quantity(self.quantity)

    @property
    def amount(self) -> int:
        return self.product.price * self.quantity

    def increase(self, quantity: int) -> "OrderLine":
        _require_quantity(quantity)
        return OrderLine(self.product, self.quantity + quantity)

    def decrease(self, quantity: int) -> "OrderLine":
        _require_quantity(quantity)
        # Нулевая позиция недопустима. Полное удаление выполняет Order.
        return OrderLine(self.product, self.quantity - quantity)


@dataclass(frozen=True)
class ThresholdDiscount:
    """Скидка на весь заказ при строгом превышении порога."""

    threshold: int = 1_000_000  # 10 000 рублей
    percent: int = 10

    def __post_init__(self) -> None:
        _require_money(self.threshold)
        if type(self.percent) is not int or not 0 <= self.percent <= 100:
            raise DomainError("Процент скидки должен быть целым числом от 0 до 100")

    def apply(self, amount: int) -> int:
        _require_money(amount)
        if amount <= self.threshold:
            return amount
        # Округляем итог до копейки; половина копейки округляется вверх.
        return (amount * (100 - self.percent) + 50) // 100


class Order:
    """Корень агрегата: все изменения позиций проходят через заказ."""

    MAX_LINES = 10
    __slots__ = ("_id", "_customer_id", "_discount", "_lines")

    def __init__(
        self,
        order_id: str,
        customer_id: str,
        discount: Optional[ThresholdDiscount] = None,
    ) -> None:
        _require_text(order_id, "Идентификатор заказа")
        _require_text(customer_id, "Идентификатор покупателя")
        if discount is not None and not isinstance(discount, ThresholdDiscount):
            raise DomainError("Укажите политику скидки ThresholdDiscount")
        self._id = order_id
        self._customer_id = customer_id
        self._discount = discount if discount is not None else ThresholdDiscount()
        self._lines: Dict[str, OrderLine] = {}

    @property
    def id(self) -> str:
        return self._id

    @property
    def customer_id(self) -> str:
        return self._customer_id

    @property
    def lines(self) -> Tuple[OrderLine, ...]:
        # Снимок коллекции: вызывающий код не может изменить состав заказа.
        return tuple(self._lines.values())

    @property
    def amount(self) -> int:
        return sum(line.amount for line in self._lines.values())

    @property
    def discounted_amount(self) -> int:
        return self._discount.apply(self.amount)

    def add_product(self, product: Product, quantity: int = 1) -> None:
        if not isinstance(product, Product):
            raise DomainError("Укажите товар Product")
        _require_quantity(quantity)
        existing = self._lines.get(product.sku)
        if existing is not None:
            if existing.product != product:
                raise DomainError("Для этого артикула уже сохранены другие данные товара")
            # Сначала создаём корректную позицию, затем меняем заказ.
            replacement = existing.increase(quantity)
        else:
            if len(self._lines) >= self.MAX_LINES:
                raise DomainError("Заказ не может содержать более 10 товарных позиций")
            replacement = OrderLine(product, quantity)
        self._lines[product.sku] = replacement

    def remove_product(self, sku: str, quantity: int = 1) -> None:
        _require_text(sku, "Артикул")
        _require_quantity(quantity)
        existing = self._lines.get(sku)
        if existing is None:
            raise DomainError("Товар с таким артикулом отсутствует в заказе")
        if quantity > existing.quantity:
            raise DomainError("Нельзя удалить больше товара, чем есть в позиции")
        if quantity == existing.quantity:
            del self._lines[sku]
        else:
            self._lines[sku] = existing.decrease(quantity)
