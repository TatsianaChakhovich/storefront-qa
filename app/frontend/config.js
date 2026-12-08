// Local default: the API is served from the same origin under /api.
// On AWS, Terraform uploads a generated config.js that points at API Gateway.
window.STORE_CONFIG = { apiBase: "" };
