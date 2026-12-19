# Negative Input, Offline Error & Retry Recovery Report

- `ChatbotUiComponentTest` on physical Redmi 12 5G verified simulated network failure (`IOException`) triggers visible `chatbot_error_message` and `chatbot_retry_button` recovery when retried cleanly without losing Tamil input.
- `LivePhysicalDeviceIntegrationTest` verified invalid login credentials show visible UI error without crashing (`Invalid...`).
- Backend & ML negative suites verified `400`, `401`, `403`, `404`, `409`, `413`, `422`, and `429` rejections cleanly.
