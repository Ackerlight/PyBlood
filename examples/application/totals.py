def by_category(records):
    totals = {}
    for row in records:
        category = row["category"]
        totals[category] = totals.get(category, 0) + row["minutes"]
    return totals
