variable "aws_region" {
  description = "AWS region to deploy into"
  type        = string
  default     = "us-west-2"
}

variable "project_name" {
  description = "Prefix for all resource names"
  type        = string
  default     = "storefront-qa"
}

variable "alarm_email" {
  description = "Email that receives CloudWatch alarm notifications. Leave empty to skip."
  type        = string
  default     = ""
}

variable "log_retention_days" {
  type    = number
  default = 14
}

variable "enable_cloudfront" {
  description = "Serve the pages from S3 through CloudFront. When false, the Lambda serves them through API Gateway."
  type        = bool
  default     = false
}
