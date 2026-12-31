score = 0
tick = 0
while tick < 1000:
    score += (tick * 7) % 13
    tick += 1
print(score)
