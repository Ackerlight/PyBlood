import threading
def compute(n, output):
    total = 0
    for i in range(n):
        total += i * i
    output.append(total)

left = []
right = []
a = threading.Thread(target=compute, args=(2000, left))
b = threading.Thread(target=compute, args=(3000, right))
a.start()
b.start()
a.join()
b.join()
print(left, right)
