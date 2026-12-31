from math import sqrt

def distance(dx, dy):
    return sqrt(dx * dx + dy * dy)

class Player:
    def __init__(self, hp, speed):
        self.hp = hp
        self.speed = speed

    def hit(self, damage):
        self.hp = max(0, self.hp - damage)
        return self.hp

    def travel(self, dt):
        return self.speed * dt

FACTOR = 1.25

def adjust(points):
    return points * FACTOR
