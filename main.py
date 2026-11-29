"""Pick coins for a vending machine that gives no change.

By default, pay once and keep the wallet as balanced as possible. With --max-purchases, plan as
many purchases as the coins allow.
"""

import argparse


def validate(price: int, wallet: dict[int, int]) -> None:
    if price < 0:
        raise ValueError("price must not be negative")
    if any(denomination <= 0 for denomination in wallet):
        raise ValueError("denominations must be positive")
    if any(count < 0 for count in wallet.values()):
        raise ValueError("coin counts must not be negative")


def value(payment: dict[int, int]) -> int:
    """Money held in a mapping of denomination to coin count."""
    return sum(denomination * count for denomination, count in payment.items())


def imbalance(left: tuple[int, ...]) -> int:
    """len(left)**2 times the variance of the coin counts, kept in integers."""
    return len(left) * sum(count ** 2 for count in left) - sum(left) ** 2


def smallest_payable(price: int, wallet: dict[int, int]) -> int | None:
    """The smallest amount of at least ``price`` that the coins can make, or None."""
    amounts = {0}
    for denomination, count in wallet.items():
        # A payment with the least overpayment stays below the price until its last coin.
        amounts |= {
            amount + denomination * take
            for amount in amounts if amount < price
            for take in range(1, count + 1)
        }
    return min((amount for amount in amounts if amount >= price), default=None)


def select_coins(
    price: int, wallet: dict[int, int], allow_overpay: bool = False
) -> dict[int, int] | None:
    """Return how many coins of each denomination to pay once, or None if that is impossible.

    ``wallet`` maps a denomination to the number of coins held. The payment is exact, unless
    ``allow_overpay`` is set, which permits the smallest possible overpayment. Among those
    payments, the result has the lowest variance of the coin counts left in the wallet and, on a
    tie, uses the fewest coins. Denominations with no coins are ignored when measuring the balance.

    This is a bounded knapsack solved by dynamic programming over (amount, coins paid).
    """
    validate(price, wallet)
    if price > value(wallet):
        return None
    if allow_overpay:
        price = smallest_payable(price, wallet)

    held = sorted((d for d, count in wallet.items() if count > 0), reverse=True)

    # (amount, coins paid) -> (smallest sum of squared leftovers, coins taken per denomination)
    states = {(0, 0): (0, ())}
    for denomination in held:
        stock = wallet[denomination]
        next_states = {}
        for (amount, paid), (squares, taken) in states.items():
            for take in range(min(stock, (price - amount) // denomination) + 1):
                key = (amount + take * denomination, paid + take)
                new_squares = squares + (stock - take) ** 2
                if key not in next_states or new_squares < next_states[key][0]:
                    next_states[key] = (new_squares, taken + (take,))
        states = next_states

    total_coins = sum(wallet.values())

    def score(state):
        (_, paid), (squares, _) = state
        # len(held)**2 * variance of the leftovers, kept in integers.
        return len(held) * squares - (total_coins - paid) ** 2, paid

    exact = [state for state in states.items() if state[0][0] == price]
    if not exact:
        return None

    _, (_, taken) = min(exact, key=score)
    return dict.fromkeys(wallet, 0) | dict(zip(held, taken))


def payment_options(
    price: int, stocks: list[tuple[int, int]], allow_overpay: bool
) -> list[tuple[int, ...]]:
    """Every useful way to pay once, as coins taken per (denomination, count) in ``stocks``.

    ``stocks`` must be ordered from the largest denomination to the smallest. Coins are added only
    while the amount is below the price, so no option contains a coin it could do without.
    """
    partial = [((), 0)]
    options = []
    for denomination, count in stocks:
        still_partial = []
        for taken, amount in partial:
            for take in range(count + 1):
                total = amount + take * denomination
                if total < price:
                    still_partial.append((taken + (take,), total))
                    continue
                if total == price or allow_overpay:
                    options.append(taken + (take,) + (0,) * (len(stocks) - len(taken) - 1))
                break
        partial = still_partial
    return options


def plan_purchases(
    price: int, wallet: dict[int, int], allow_overpay: bool = False
) -> list[dict[int, int]]:
    """Return one payment per purchase, for as many purchases as the coins allow.

    Among plans with the most purchases, the result loses the least money to overpayment, then
    leaves the most balanced wallet, then leaves the most coins.

    This is a dynamic programming search over the coins remaining after each purchase.
    """
    validate(price, wallet)
    if price == 0:
        raise ValueError("price must be positive to plan purchases")

    held = sorted((d for d, count in wallet.items() if count > 0), reverse=True)
    start = tuple(wallet[d] for d in held)
    options = payment_options(price, list(zip(held, start)), allow_overpay)

    # levels[n] maps each wallet reachable with n purchases to the wallet one purchase earlier.
    levels = [{start: None}]
    while True:
        reached = {}
        for stock in levels[-1]:
            for option in options:
                if all(take <= count for take, count in zip(option, stock)):
                    left = tuple(count - take for count, take in zip(stock, option))
                    reached.setdefault(left, stock)
        if not reached:
            break
        levels.append(reached)

    def score(left):
        # The number of purchases is equal here, so more money left means less money lost.
        return -sum(d * count for d, count in zip(held, left)), imbalance(left), -sum(left)

    stock = min(levels[-1], key=score)
    plan = []
    for level in reversed(levels[1:]):
        previous = level[stock]
        taken = (before - after for before, after in zip(previous, stock))
        plan.append(dict.fromkeys(wallet, 0) | dict(zip(held, taken)))
        stock = previous
    # Largest coins first, so the order of the output is predictable.
    plan.sort(key=lambda payment: [payment[d] for d in held], reverse=True)
    return plan


def format_payment(price: int, payment: dict[int, int]) -> str:
    coins = " + ".join(
        str(d) for d in sorted(payment, reverse=True) for _ in range(payment[d])
    )
    lost = value(payment) - price
    return f"{coins} = {value(payment)}" + (f" (lose {lost})" if lost else "")


def print_plan(price: int, wallet: dict[int, int], plan: list[dict[int, int]]) -> None:
    for number, payment in enumerate(plan, start=1):
        print(f"Purchase {number}: {format_payment(price, payment)}")
    print()
    print(f"{'Coin':>6} {'Left':>6}")
    for denomination in sorted(wallet):
        used = sum(payment[denomination] for payment in plan)
        print(f"{denomination:>6} {wallet[denomination] - used:>6}")
    lost = sum(value(payment) - price for payment in plan)
    print(f"Purchases: {len(plan)}, money lost: {lost}")


def parse_coins(text: str) -> tuple[int, int]:
    """Parse a ``DENOMINATION:COUNT`` command-line argument."""
    try:
        denomination, count = (int(part) for part in text.split(":"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected DENOMINATION:COUNT, got {text!r}") from None
    return denomination, count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("price", type=int, help="amount to pay")
    parser.add_argument(
        "coins", type=parse_coins, nargs="+", metavar="DENOMINATION:COUNT",
        help="coins you hold, for example 1:10 2:10 5:0 10:10",
    )
    parser.add_argument(
        "--max-purchases", action="store_true",
        help="plan as many purchases as possible instead of balancing a single payment",
    )
    parser.add_argument(
        "--allow-overpay", action="store_true",
        help="allow paying more than the price, losing the difference",
    )
    args = parser.parse_args(argv)

    wallet = dict(args.coins)
    if len(wallet) != len(args.coins):
        parser.error("each denomination may be listed only once")

    solve = plan_purchases if args.max_purchases else select_coins
    try:
        result = solve(args.price, wallet, args.allow_overpay)
    except ValueError as error:
        parser.error(str(error))

    if not result:
        if args.allow_overpay or value(wallet) < args.price:
            print(f"Not enough money to pay {args.price}.")
        else:
            print(f"Cannot pay exactly {args.price} with these coins.")
            print("Use --allow-overpay if you accept losing the extra.")
        return 1

    if args.max_purchases:
        print_plan(args.price, wallet, result)
        return 0

    payment = result
    print(f"{'Coin':>6} {'Pay':>6} {'Left':>6}")
    for denomination in sorted(wallet):
        pay = payment[denomination]
        print(f"{denomination:>6} {pay:>6} {wallet[denomination] - pay:>6}")
    total = value(payment)
    lost = total - args.price
    note = f" (price {args.price}, lose {lost})" if lost else ""
    print(f"Total: {total} in {sum(payment.values())} coins{note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
