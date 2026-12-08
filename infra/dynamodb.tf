resource "aws_dynamodb_table" "store" {
  name         = "${var.project_name}-store"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "pk"
  range_key    = "sk"

  attribute {
    name = "pk"
    type = "S"
  }

  attribute {
    name = "sk"
    type = "S"
  }

  # Abandoned carts expire automatically.
  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }

  point_in_time_recovery {
    enabled = false
  }
}

# Seed the catalog. Stock changes as orders are placed, so Terraform creates
# each product once and then leaves the item alone.
locals {
  products = { for p in jsondecode(file("${path.module}/../app/backend/src/store/catalog.json")) : p.id => p }
}

resource "aws_dynamodb_table_item" "product" {
  for_each   = local.products
  table_name = aws_dynamodb_table.store.name
  hash_key   = aws_dynamodb_table.store.hash_key
  range_key  = aws_dynamodb_table.store.range_key

  item = jsonencode({
    pk          = { S = "PRODUCT" }
    sk          = { S = each.key }
    name        = { S = each.value.name }
    description = { S = each.value.description }
    price_cents = { N = tostring(each.value.price_cents) }
    stock       = { N = tostring(each.value.stock) }
  })

  lifecycle {
    ignore_changes = [item]
  }
}
