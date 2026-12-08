"""Seed catalog, loaded from catalog.json (also read by Terraform to seed DynamoDB).

Prices are in cents to avoid floating-point rounding. A few prices are chosen
on purpose so tests can hit exact boundaries:

* Yoga Mat + Jump Rope = 4999 cents (1 cent under free shipping)
* 2 x Foam Roller      = 5000 cents (exactly at free shipping / discount minimum)
* Limited Hoodie has a small stock, so out-of-stock rules can be tested
  without ever buying it.
"""

import json
from pathlib import Path

SEED_PRODUCTS = json.loads((Path(__file__).with_name("catalog.json")).read_text())
