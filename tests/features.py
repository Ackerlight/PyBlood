if __name__ == "__main__":
    a = "a$var" + ' hé#"\\'
    b = a
    a += '\tfoo'
    print(a,b)
    flag = True
    x = None
    print(x, flag, not flag, 1 == True, 9223372036854775807, -5 % 3, 5 % -3)
    if not x:
        n = 1
    else:
        n = 2
    while n < 7:
        if n % 2:
            print(n)
        else:
            pass
        n += 1
    print(5 * 7, True + True, -True, "hi" == "hi", x == None, 'a' != 1)
    print()
