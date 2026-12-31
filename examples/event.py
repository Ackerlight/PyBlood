damage = level * 3 + 2
if damage >= 20:
    game.hit("boss", damage)
else:
    game.hit("minion", damage)
