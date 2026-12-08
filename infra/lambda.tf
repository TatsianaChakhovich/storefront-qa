# The package holds the Python code plus the five pages under frontend/,
# so the Lambda can serve the site itself when CloudFront is off.
locals {
  backend_dir = "${path.module}/../app/backend/src"
}

data "archive_file" "api" {
  type        = "zip"
  output_path = "${path.module}/build/api.zip"

  dynamic "source" {
    for_each = fileset(local.backend_dir, "**/*.{py,json}")
    content {
      content  = file("${local.backend_dir}/${source.value}")
      filename = source.value
    }
  }

  dynamic "source" {
    for_each = fileset(local.frontend_dir, "*")
    content {
      content  = file("${local.frontend_dir}/${source.value}")
      filename = "frontend/${source.value}"
    }
  }
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "api" {
  name               = "${var.project_name}-api"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

# Least privilege: only this table, only the calls the code makes, and logs.
data "aws_iam_policy_document" "api" {
  statement {
    actions = [
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem",
      "dynamodb:Query",
      "dynamodb:ConditionCheckItem",
    ]
    resources = [aws_dynamodb_table.store.arn]
  }
  statement {
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.api.arn}:*"]
  }
}

resource "aws_iam_role_policy" "api" {
  name   = "api"
  role   = aws_iam_role.api.id
  policy = data.aws_iam_policy_document.api.json
}

resource "aws_cloudwatch_log_group" "api" {
  name              = "/aws/lambda/${var.project_name}-api"
  retention_in_days = var.log_retention_days
}

resource "aws_lambda_function" "api" {
  function_name    = "${var.project_name}-api"
  role             = aws_iam_role.api.arn
  runtime          = "python3.12"
  handler          = "store.handler.handler"
  filename         = data.archive_file.api.output_path
  source_code_hash = data.archive_file.api.output_base64sha256
  memory_size      = 256
  timeout          = 10

  environment {
    variables = {
      TABLE_NAME = aws_dynamodb_table.store.name
    }
  }

  depends_on = [aws_cloudwatch_log_group.api]
}
