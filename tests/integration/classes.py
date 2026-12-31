from dataclasses import asdict, dataclass, field


class Unit:
    base = 8
    hp = base + 2

    def __init__(self, name, bonus=0):
        self.name = name
        self._health = self.hp + bonus

    @property
    def health(self):
        return self._health

    @health.setter
    def health(self, value):
        self._health = max(value, 0)

    @staticmethod
    def cost(level):
        return 2 * level

    @classmethod
    def recruit(cls, name):
        return cls(name=name, bonus=cls.cost(2))

    def score(self):
        return self.health


class Knight(Unit):
    hp = 20

    def __init__(self, name, bonus=0):
        super().__init__(name, bonus=bonus)

    def score(self):
        return super().score() + self.cost(3)


class Guard(Knight):
    @property
    def inherited(self):
        return super().health


@dataclass
class Team:
    name: str
    members: list = field(default_factory=list)
    level: int = 1

    def __post_init__(self):
        self.level += 1


a = Guard.recruit("Taran")
b = Unit("Fin")
a.health -= 2
print(a.name, a.score(), b.score(), Knight.cost(4), Guard.__name__)
print(isinstance(a, Unit), isinstance(b, Knight), isinstance(a, (str, Knight)))
Knight.hp = 11
print(a.hp, Guard.hp, b.hp)
a.hp = 7
print(a.hp, Knight.hp)
t = Team("red", level=3)
u = Team("blue")
t.members.append(a.name)
print(t.members, u.members, t.level, u.level)
print(a.inherited, issubclass(Guard, Unit), issubclass(Unit, Guard))
snapshot = asdict(t)
t.members.append("later")
print(snapshot)
