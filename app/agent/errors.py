"""Provider exceptions are classified without logging or returning secret-bearing text."""


class AssistantError(RuntimeError):
    def __init__(self, code: str, message: str, status_code: int = 503):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def provider_error(error: Exception) -> AssistantError:
    # Inspect privately. Never forward provider error strings, URLs, headers, or keys.
    text = str(error).lower()
    status = getattr(error, "code", None) or getattr(error, "status_code", None)
    if str(status) == "429" or "429" in text or "resource_exhausted" in text:
        return AssistantError("gemini_rate_limit", "Gemini quota or rate limit reached (429). Wait before retrying; check your project's free-tier quota.", 429)
    if str(status) in {"401", "403"} or any(token in text for token in ["api_key_invalid", "api key not valid", "unauthenticated", "permission_denied"]):
        return AssistantError("gemini_authentication", "Gemini rejected the API credentials or project access. Check GEMINI_API_KEY (or GOOGLE_API_KEY) and API permissions.")
    if str(status) == "404" or "404" in text or "not_found" in text:
        return AssistantError("gemini_model_unavailable", "Configured GEMINI_MODEL is unavailable through the Gemini Developer API. Check the exact model ID and access; no substitute model was used.")
    if str(status) == "400" or "invalid_argument" in text or "400" in text:
        return AssistantError("gemini_configuration", "Gemini rejected the request (400). Check GEMINI_MODEL support for generateContent and function calling, and the API key configuration.")
    if any(token in text for token in ["timeout", "timed out", "deadline"]):
        return AssistantError("gemini_timeout", "Gemini timed out. Retry when the service is available.", 504)
    if str(status) == "503" or "503" in text or "high demand" in text:
        return AssistantError("gemini_service_busy", "Gemini returned 503 UNAVAILABLE: the configured model is temporarily unavailable or experiencing high demand. Retry later; no substitute model was used.")
    return AssistantError("gemini_unavailable", "Could not reach Gemini or complete the model request. Check network connectivity and service availability; no substitute model was used.")
