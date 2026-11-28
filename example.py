"""Запуск: python example.py"""

from order import DomainError, Order, Product, ThresholdDiscount


def rubles(kopecks: int) -> str:
    return f"{kopecks // 100:,}".replace(",", " ") + f",{kopecks % 100:02d} руб."


def show(order: Order) -> None:
    print(f"\nЗаказ {order.id}, покупатель {order.customer_id}")
    for line in order.lines:
        print(f"  {line.product.name}: {line.quantity} шт. — {rubles(line.amount)}")
    print(f"Сумма: {rubles(order.amount)}")
    print(f"К оплате: {rubles(order.discounted_amount)}")


def main() -> None:
    order = Order("ORDER-001", "CUSTOMER-001", ThresholdDiscount(1_000_000, 10))
    keyboard = Product("KB-01", "Клавиатура", 500_000)
    mouse = Product("MS-01", "Мышь", 200_000)

    order.add_product(keyboard, 2)
    show(order)  # Ровно 10 000 руб.: скидки ещё нет.

    order.add_product(Product("KB-01", "Клавиатура", 500_000))
    order.add_product(mouse, 2)
    show(order)  # 2 позиции, 19 000 руб., к оплате 17 100 руб.

    order.remove_product(keyboard.sku, 2)
    order.remove_product(mouse.sku, 2)
    show(order)  # Мышь удалена целиком; 5 000 руб., скидка больше не действует.

    order.add_product(keyboard, 4)  # В позиции теперь максимально допустимые 5 шт.
    try:
        order.add_product(keyboard)
    except DomainError as error:
        print(f"\nДобавление шестой единицы отклонено: {error}")

    for index in range(9):
        order.add_product(Product(f"EXTRA-{index}", f"Товар {index + 1}", 10_000))
    try:
        order.add_product(mouse)
    except DomainError as error:
        print(f"Добавление одиннадцатой позиции отклонено: {error}")

    order.remove_product(keyboard.sku, 5)
    order.add_product(mouse)
    print(f"После удаления позиции можно добавить новую. Позиций: {len(order.lines)}")


if __name__ == "__main__":
    main()
