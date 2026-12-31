import math as m
import rules
from rules import Player as Hero

def factorial(n: int) -> int:
    if n <= 1:
        return 1
    return n * factorial(n - 1)

def hurt(state, amount):
    actor = state["hero"]
    actor["hp"] -= amount
    return actor["hp"]

player = Hero(50, 2.5)
alias = player
hits = [3, 4, 5]
hits[0] += 1
log = []
for damage in hits:
    log.append(alias.hit(damage))
print(player.hp, log[-1], sum(log), len(log))
print(player.travel(0.5), rules.distance(3, 4), m.floor(m.pi), factorial(8))
state = {"hero": {"hp": 24, "armor": 2}}
print(hurt(state, 5), state["hero"]["hp"])
counts = {}
for i in range(5):
    counts[i] = i * i
print(counts[3], counts.get(7, -1), len(counts))
print(-3 // 2, -5 % 3, 1.5 ** 2, 9 / 4)
print(hits, counts, state, rules.adjust(8), rules.FACTOR)
print(2 ** 10, len("café"), 1e-3 * 2.0)
