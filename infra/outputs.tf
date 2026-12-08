output "web_url" {
  description = "Storefront website"
  value       = var.enable_cloudfront ? "https://${aws_cloudfront_distribution.site[0].domain_name}" : trimsuffix(aws_apigatewayv2_stage.default.invoke_url, "/")
}

output "api_url" {
  description = "API base URL"
  value       = trimsuffix(aws_apigatewayv2_stage.default.invoke_url, "/")
}

output "dashboard_url" {
  description = "CloudWatch dashboard"
  value       = "https://${var.aws_region}.console.aws.amazon.com/cloudwatch/home?region=${var.aws_region}#dashboards/dashboard/${aws_cloudwatch_dashboard.main.dashboard_name}"
}

output "lambda_function_name" {
  value = aws_lambda_function.api.function_name
}
