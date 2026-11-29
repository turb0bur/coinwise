import contextlib
import functools
import io
import itertools
import random
import statistics
import unittest
from fractions import Fraction

from main import main, plan_purchases, select_coins


def rank(wallet, payment):
    """The quantity being minimised: (variance of the leftovers, coins paid)."""
    left = [Fraction(count - payment[d]) for d, count in wallet.items() if count > 0]
    variance = statistics.pvariance(left) if left else 0
    return variance, sum(payment.values())


def value(payment):
    return sum(d * x for d, x in payment.items())


def all_payments(wallet):
    for taken in itertools.product(*(range(count + 1) for count in wallet.values())):
        yield dict(zip(wallet, taken))


def random_wallet(rng, max_denominations=4, max_count=6):
    denominations = rng.sample(range(1, 13), rng.randint(1, max_denominations))
    return {d: rng.randint(0, max_count) for d in denominations}


def best_plan_rank(price, wallet, allow_overpay):
    """Best (-purchases, money lost, variance, coins used) over every possible plan."""

    @functools.cache
    def final_wallets(stock):
        """Every (purchases, wallet left) reachable, including wasteful payments."""
        results = {(0, stock)}
        for payment in all_payments(dict(zip(wallet, stock))):
            paid = value(payment)
            if paid == price or (allow_overpay and paid > price):
                left = tuple(count - payment[d] for d, count in zip(wallet, stock))
                results |= {(n + 1, end) for n, end in final_wallets(left)}
        return frozenset(results)

    ranks = []
    for purchases, left in final_wallets(tuple(wallet.values())):
        used = {d: wallet[d] - count for d, count in zip(wallet, left)}
        ranks.append((-purchases, value(used) - price * purchases, *rank(wallet, used)))
    return min(ranks)


def brute_force(price, wallet):
    """Best rank over every possible payment, or None if none is exact."""
    ranks = []
    for payment in all_payments(wallet):
        if value(payment) == price:
            ranks.append(rank(wallet, payment))
    return min(ranks, default=None)


class SelectCoinsTest(unittest.TestCase):
    def test_equal_stock(self):
        wallet = {1: 10, 2: 10, 5: 10, 10: 10}
        self.assertEqual(select_coins(36, wallet), {1: 2, 2: 2, 5: 2, 10: 2})

    def test_missing_denomination(self):
        wallet = {1: 10, 2: 10, 5: 0, 10: 10}
        self.assertEqual(select_coins(36, wallet), {1: 2, 2: 2, 5: 0, 10: 3})

    def test_exact_payment_that_greedy_misses(self):
        self.assertEqual(select_coins(6, {5: 1, 2: 3}), {5: 0, 2: 3})

    def test_impossible_payment(self):
        self.assertIsNone(select_coins(3, {2: 5}))
        self.assertIsNone(select_coins(100, {10: 2}))
        self.assertIsNone(select_coins(1, {}))

    def test_zero_price(self):
        self.assertEqual(select_coins(0, {}), {})
        self.assertEqual(select_coins(0, {1: 3, 2: 3}), {1: 0, 2: 0})

    def test_invalid_input(self):
        for price, wallet in ((-1, {1: 1}), (1, {0: 1}), (1, {-2: 1}), (1, {1: -1})):
            with self.subTest(price=price, wallet=wallet), self.assertRaises(ValueError):
                select_coins(price, wallet)

    def test_matches_brute_force(self):
        rng = random.Random(0)
        for _ in range(2000):
            wallet = random_wallet(rng)
            price = rng.randint(0, sum(d * c for d, c in wallet.items()) + 2)
            with self.subTest(price=price, wallet=wallet):
                payment = select_coins(price, wallet)
                expected = brute_force(price, wallet)
                if expected is None:
                    self.assertIsNone(payment)
                    continue
                self.assertEqual(sum(d * x for d, x in payment.items()), price)
                self.assertTrue(all(0 <= x <= wallet[d] for d, x in payment.items()))
                self.assertEqual(rank(wallet, payment), expected)


class OverpayTest(unittest.TestCase):
    def test_only_large_coins(self):
        self.assertIsNone(select_coins(36, {10: 8}))
        self.assertEqual(select_coins(36, {10: 8}, allow_overpay=True), {10: 4})

    def test_exact_payment_is_preferred(self):
        wallet = {1: 10, 2: 10, 5: 10, 10: 10}
        self.assertEqual(select_coins(36, wallet, allow_overpay=True), select_coins(36, wallet))

    def test_not_enough_money(self):
        self.assertIsNone(select_coins(36, {10: 3}, allow_overpay=True))

    def test_matches_brute_force(self):
        rng = random.Random(1)
        for _ in range(1000):
            wallet = random_wallet(rng)
            price = rng.randint(0, 40)
            with self.subTest(price=price, wallet=wallet):
                ranks = [
                    (value(payment) - price, *rank(wallet, payment))
                    for payment in all_payments(wallet) if value(payment) >= price
                ]
                payment = select_coins(price, wallet, allow_overpay=True)
                if not ranks:
                    self.assertIsNone(payment)
                    continue
                self.assertEqual((value(payment) - price, *rank(wallet, payment)), min(ranks))


class PlanPurchasesTest(unittest.TestCase):
    def test_plans_purchases_together(self):
        plan = plan_purchases(36, {1: 2, 2: 3, 5: 1, 10: 6})
        self.assertEqual(plan, [{1: 1, 2: 0, 5: 1, 10: 3}, {1: 0, 2: 3, 5: 0, 10: 3}])

    def test_only_large_coins(self):
        self.assertEqual(plan_purchases(36, {10: 8}), [])
        self.assertEqual(plan_purchases(36, {10: 8}, allow_overpay=True), [{10: 4}, {10: 4}])

    def test_invalid_input(self):
        for price, wallet in ((0, {1: 1}), (-1, {1: 1}), (1, {0: 1}), (1, {1: -1})):
            with self.subTest(price=price, wallet=wallet), self.assertRaises(ValueError):
                plan_purchases(price, wallet)

    def test_matches_brute_force(self):
        rng = random.Random(2)
        for _ in range(600):
            wallet = random_wallet(rng, max_denominations=3, max_count=5)
            price = rng.randint(1, 20)
            for allow_overpay in (False, True):
                with self.subTest(price=price, wallet=wallet, allow_overpay=allow_overpay):
                    plan = plan_purchases(price, wallet, allow_overpay)
                    for payment in plan:
                        if allow_overpay:
                            self.assertGreaterEqual(value(payment), price)
                        else:
                            self.assertEqual(value(payment), price)
                    used = {d: sum(payment[d] for payment in plan) for d in wallet}
                    self.assertTrue(all(used[d] <= wallet[d] for d in wallet))
                    lost = value(used) - price * len(plan)
                    self.assertEqual(
                        (-len(plan), lost, *rank(wallet, used)),
                        best_plan_rank(price, wallet, allow_overpay),
                    )


class CommandLineTest(unittest.TestCase):
    def run_main(self, *argv):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            try:
                code = main(list(argv))
            except SystemExit as exit_:
                code = exit_.code
        return code, output.getvalue()

    def test_success(self):
        code, output = self.run_main("36", "1:10", "2:10", "5:0", "10:10")
        self.assertEqual(code, 0)
        self.assertIn("Total: 36 in 7 coins", output)

    def test_impossible_payment(self):
        code, output = self.run_main("3", "2:5")
        self.assertEqual(code, 1)
        self.assertIn("Cannot pay exactly 3", output)

    def test_overpay(self):
        code, output = self.run_main("36", "10:8")
        self.assertEqual(code, 1)
        self.assertIn("--allow-overpay", output)
        code, output = self.run_main("36", "10:8", "--allow-overpay")
        self.assertEqual(code, 0)
        self.assertIn("Total: 40 in 4 coins (price 36, lose 4)", output)

    def test_max_purchases(self):
        code, output = self.run_main("36", "10:8", "--max-purchases", "--allow-overpay")
        self.assertEqual(code, 0)
        self.assertIn("Purchase 2: 10 + 10 + 10 + 10 = 40 (lose 4)", output)
        self.assertIn("Purchases: 2, money lost: 8", output)
        self.assertEqual(self.run_main("36", "10:3", "--max-purchases")[0], 1)
        self.assertEqual(self.run_main("0", "1:1", "--max-purchases")[0], 2)

    def test_invalid_arguments(self):
        for argv in (("3", "2"), ("3", "a:1"), ("3", "1:1", "1:2"), ("-1", "1:1")):
            with self.subTest(argv=argv):
                self.assertEqual(self.run_main(*argv)[0], 2)


if __name__ == "__main__":
    unittest.main()
