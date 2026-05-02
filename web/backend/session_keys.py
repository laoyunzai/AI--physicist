import os

ENV_BY_PROVIDER = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


class SessionKeyStore:
    def __init__(self):
        self._keys: dict[str, str] = {}

    def set_keys(self, keys: dict[str, str]) -> None:
        for provider, key in keys.items():
            if key:
                self._keys[provider] = key

    def has_key(self, provider: str) -> bool:
        env_name = ENV_BY_PROVIDER.get(provider)
        return bool(self._keys.get(provider) or (env_name and os.environ.get(env_name)))

    def get_key(self, provider: str) -> str | None:
        if provider in self._keys:
            return self._keys[provider]
        env_name = ENV_BY_PROVIDER.get(provider)
        return os.environ.get(env_name) if env_name else None

    def redacted_status(self) -> dict[str, bool]:
        return {provider: self.has_key(provider) for provider in ENV_BY_PROVIDER}
