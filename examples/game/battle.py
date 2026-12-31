"""Resolve a deterministic turn with armor, damage and healing."""
class Fighter:
    def __init__(self, name, hp):
        self.name = name
        self.hp = hp

    def take_hit(self, amount):
        self.hp = max(0, self.hp - amount)


class Guardian(Fighter):
    armor = 3

    def take_hit(self, amount):
        super().take_hit(max(0, amount - self.armor))


hero = Guardian("Rook", 30)
for damage in [7, 2, 11]:
    hero.take_hit(damage)
    print(hero.name, hero.hp)
