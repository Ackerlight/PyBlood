from math import sqrt as root

def scale(x):
    return x * 2

def boost(points):
    points[1] += 10
    points.append(20)

def names():
    return ["red", "green", "blue"]

values = [1, 2, 3]
boost(values)
print(values, scale(2), scale(1.5), root(9))
colors = names()
print(colors, colors[-1])
prices = {"a": 1.25, "b": 0.75}
prices["b"] += 1.0
net = 0.0
for key in prices:
    net += prices[key]
print(prices, net)
for i in range(7, 0, -2):
    if i == 5:
        continue
    print(i)
n = 4
while n > 0:
    n -= 1
    if n == 2:
        break
print(n)
