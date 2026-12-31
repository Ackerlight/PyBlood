"""Summarize a JSON activity log without changing the input."""
import json
import sys
from totals import by_category

with open(sys.argv[1], "r") as stream:
    totals = by_category(json.load(stream))
for category in sorted(totals):
    print(category, totals[category])
print("Total", sum(totals.values()))
