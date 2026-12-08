# Static site: a private S3 bucket served through CloudFront (HTTPS).
# Only CloudFront can read the bucket (Origin Access Control).
#
# Created only when var.enable_cloudfront is true. New AWS accounts must be
# verified by AWS Support before they can create CloudFront distributions;
# until then the Lambda serves the pages itself through API Gateway.

data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "site" {
  count         = var.enable_cloudfront ? 1 : 0
  bucket        = "${var.project_name}-site-${data.aws_caller_identity.current.account_id}"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "site" {
  count                   = var.enable_cloudfront ? 1 : 0
  bucket                  = aws_s3_bucket.site[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_cloudfront_origin_access_control" "site" {
  count                             = var.enable_cloudfront ? 1 : 0
  name                              = "${var.project_name}-site"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_distribution" "site" {
  count               = var.enable_cloudfront ? 1 : 0
  enabled             = true
  comment             = "${var.project_name} storefront"
  default_root_object = "index.html"
  price_class         = "PriceClass_100"

  origin {
    domain_name              = aws_s3_bucket.site[0].bucket_regional_domain_name
    origin_id                = "site"
    origin_access_control_id = aws_cloudfront_origin_access_control.site[0].id
  }

  default_cache_behavior {
    target_origin_id       = "site"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    compress               = true

    # AWS managed "CachingDisabled" policy: every deploy is visible immediately.
    cache_policy_id = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}

data "aws_iam_policy_document" "site" {
  count = var.enable_cloudfront ? 1 : 0
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.site[0].arn}/*"]
    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [aws_cloudfront_distribution.site[0].arn]
    }
  }
}

resource "aws_s3_bucket_policy" "site" {
  count  = var.enable_cloudfront ? 1 : 0
  bucket = aws_s3_bucket.site[0].id
  policy = data.aws_iam_policy_document.site[0].json
}

locals {
  frontend_dir = "${path.module}/../app/frontend"
  content_types = {
    html = "text/html; charset=utf-8"
    css  = "text/css; charset=utf-8"
    js   = "application/javascript; charset=utf-8"
  }
  # config.js is generated below with the real API URL.
  static_files = [for f in fileset(local.frontend_dir, "*") : f if f != "config.js"]
}

resource "aws_s3_object" "static" {
  for_each     = var.enable_cloudfront ? toset(local.static_files) : toset([])
  bucket       = aws_s3_bucket.site[0].id
  key          = each.value
  source       = "${local.frontend_dir}/${each.value}"
  etag         = filemd5("${local.frontend_dir}/${each.value}")
  content_type = lookup(local.content_types, regex("[^.]+$", each.value), "application/octet-stream")
}

resource "aws_s3_object" "config" {
  count        = var.enable_cloudfront ? 1 : 0
  bucket       = aws_s3_bucket.site[0].id
  key          = "config.js"
  content      = "window.STORE_CONFIG = { apiBase: \"${trimsuffix(aws_apigatewayv2_stage.default.invoke_url, "/")}\" };\n"
  content_type = "application/javascript; charset=utf-8"
}

# These resources gained a count; keep the ones that already exist.
moved {
  from = aws_s3_bucket.site
  to   = aws_s3_bucket.site[0]
}

moved {
  from = aws_s3_bucket_public_access_block.site
  to   = aws_s3_bucket_public_access_block.site[0]
}

moved {
  from = aws_cloudfront_origin_access_control.site
  to   = aws_cloudfront_origin_access_control.site[0]
}

moved {
  from = aws_cloudfront_distribution.site
  to   = aws_cloudfront_distribution.site[0]
}

moved {
  from = aws_s3_bucket_policy.site
  to   = aws_s3_bucket_policy.site[0]
}

moved {
  from = aws_s3_object.config
  to   = aws_s3_object.config[0]
}
