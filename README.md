# coinwise

Chooses which coins to put into a vending machine, such as a water dispenser, that gives no change. It can:

- **balance** (default): pay once and keep the coins left in your wallet as even as possible;
- **maximize purchases** (`--max-purchases`): plan as many purchases at the same price as your coins allow.

## Requirements

Python 3.10 or newer. No third-party packages.

## Usage

```
python3 main.py [--max-purchases] [--allow-overpay] PRICE DENOMINATION:COUNT [DENOMINATION:COUNT ...]
```

| Argument | Meaning |
|---|---|
| `PRICE` | Price of one purchase, a whole number, 0 or more (above 0 with `--max-purchases`) |
| `DENOMINATION:COUNT` | A coin value and how many of those coins you have. List each value once |
| `--max-purchases` | Plan as many purchases as possible instead of balancing a single payment |
| `--allow-overpay` | Allow paying more than the price. The difference is lost |

Denominations can be any positive whole numbers, in any order. A coin you have none of can be listed with a count of `0` or left out.

Run `python3 main.py --help` for a short summary.

## Examples

### Same number of each coin

```
$ python3 main.py 36 1:10 2:10 5:10 10:10
  Coin    Pay   Left
     1      2      8
     2      2      8
     5      2      8
    10      2      8
Total: 36 in 8 coins
```

`Pay` is how many coins to hand over. `Left` is how many stay in your wallet.

### A missing coin

```
$ python3 main.py 36 1:10 2:10 5:0 10:10
  Coin    Pay   Left
     1      2      8
     2      2      8
     5      0      0
    10      3      7
Total: 36 in 7 coins
```

### Uneven wallet

```
$ python3 main.py 36 1:20 2:3 5:8 10:2
  Coin    Pay   Left
     1     16      4
     2      0      3
     5      4      4
    10      0      2
Total: 36 in 20 coins
```

Balance comes before the number of coins, so evening out a very uneven wallet can mean paying many small coins.

### No exact payment

```
$ python3 main.py 36 10:8
Cannot pay exactly 36 with these coins.
Use --allow-overpay if you accept losing the extra.
```

### Overpaying

```
$ python3 main.py 36 10:8 --allow-overpay
  Coin    Pay   Left
    10      4      4
Total: 40 in 4 coins (price 36, lose 4)
```

An exact payment is still preferred whenever one exists.

### As many purchases as possible

```
$ python3 main.py 36 1:2 2:3 5:1 10:6 --max-purchases
Purchase 1: 10 + 10 + 10 + 5 + 1 = 36
Purchase 2: 10 + 10 + 10 + 2 + 2 + 2 = 36

  Coin   Left
     1      1
     2      0
     5      0
    10      0
Purchases: 2, money lost: 0
```

Balancing these coins one purchase at a time would allow only one purchase.

With `--allow-overpay`, getting one more purchase comes before saving money:

```
$ python3 main.py 36 10:8 --max-purchases --allow-overpay
Purchase 1: 10 + 10 + 10 + 10 = 40 (lose 4)
Purchase 2: 10 + 10 + 10 + 10 = 40 (lose 4)

  Coin   Left
    10      0
Purchases: 2, money lost: 8
```

## Exit codes

| Code | Meaning |
|---|---|
| `0` | A payment or purchase plan was found |
| `1` | Not even one purchase can be paid for under the chosen options |
| `2` | Invalid arguments |

## Use from Python

```python
from main import plan_purchases, select_coins

select_coins(36, {1: 10, 2: 10, 5: 0, 10: 10})  # {1: 2, 2: 2, 5: 0, 10: 3}
select_coins(36, {10: 8}, allow_overpay=True)   # {10: 4}
plan_purchases(36, {10: 8}, allow_overpay=True)  # [{10: 4}, {10: 4}]
```

`select_coins` returns `None` if the payment is impossible, and `plan_purchases` returns an empty list. Both raise `ValueError` for a negative price or count, or a denomination that is not positive. `plan_purchases` also rejects a price of 0.

## How it chooses

Balance is measured as the variance of the coin counts left in the wallet. Coins you had none of are ignored.

### Single payment

1. With `--allow-overpay`, lose as little money as possible.
2. Leave the most balanced wallet.
3. Pay with as few coins as possible.

### Maximum purchases

1. Make as many purchases as possible.
2. Lose as little money as possible.
3. Leave the most balanced wallet.
4. Leave as many coins as possible.

## Algorithms

Both modes give exact optimal results, not approximations.

| Mode | Algorithm | Function in `main.py` |
|---|---|---|
| Single payment | Bounded knapsack, solved by dynamic programming | `select_coins` |
| Smallest overpayment | Bounded subset-sum reachability | `smallest_payable` |
| Maximum purchases | Breadth-first dynamic programming over the remaining wallets | `plan_purchases` |

### Single payment: bounded knapsack

Each denomination can be used from 0 times up to the number of coins you have, and the total must equal the target amount.

1. The target is the price. With `--allow-overpay`, it is the smallest amount of at least the price that your coins can make.
2. A state is (amount paid, number of coins paid). Each state keeps only the choice with the smallest sum of squared leftover counts.
3. Denominations are added one at a time, trying every possible number of coins for each.
4. Among the states that reach the target, the one with the lowest variance wins, then the one with fewer coins.

The number of coins paid is part of the state because the variance depends on the average leftover count. For a fixed number of coins paid, that average is fixed, so the smallest sum of squares gives the smallest variance.

Running time is about `O(n × P × K × c)`: `n` denominations, target amount `P`, at most `K` coins paid, and at most `c` coins of one denomination.

### Maximum purchases: search over remaining wallets

1. List every way to pay once. Without `--allow-overpay` these are the exact payments. With it, they also include overpayments that contain no unnecessary coin.
2. Start with the full wallet. Level 1 holds every wallet that can remain after one purchase, level 2 after two purchases, and so on. A wallet appears only once in each level.
3. Stop when no further purchase is possible. The last level gives the maximum number of purchases.
4. Pick the best wallet in that level, then follow the links back to the full wallet to recover each payment.

The number of possible wallets is the product of (count + 1) over all denominations, so running time grows quickly with more coins and more denominations.

### Why not simpler methods

- **Greedy** (largest coin first) can miss a valid payment: to pay 6 with one 5 and three 2s, taking the 5 leaves no way to finish. It also cannot optimize balance.
- **Minimum-coin dynamic programming** optimizes only the number of coins, so it ignores balance.
- **Repeating the single payment** can give fewer purchases than planning them together, as in the example above.
- **Brute force** is exact but much slower. The tests use it to check the results.

## Limitations

- The machine gives no change, so the script never expects any.
- All purchases in a plan have the same price.
- Running time and memory grow quickly with large prices and coin counts. For price 36 with coins 1, 2, 5 and 10, `--max-purchases` took these times on the development Mac:

| Coins of each value | Exact only | With `--allow-overpay` |
|---|---|---|
| 10 | under 0.1 s | under 0.1 s |
| 20 | 0.2 s | 2 s |
| 30 | 1 s | 24 s |

## Tests

```
python3 -m unittest -v
```

The tests compare both modes against brute force on random small wallets.

GitHub Actions runs them on Python 3.10 to 3.15 after every push to `main`, including merged pull requests. The workflow is in [.github/workflows/ci.yml](.github/workflows/ci.yml).
