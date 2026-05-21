"""
LLM Service — multi-provider abstraction using LiteLLM.

Routes AI requests to the configured provider for each role.
Persists config in Redis so changes survive restarts without DB migrations.
"""

import json
import logging
import os
from enum import Enum
from typing import Any, Optional

import httpx

logger = logging.getLogger("stonebreaker.llm")


class AIRole(str, Enum):
    translation = "translation"
    token_classify = "token_classify"
    pattern_analysis = "pattern_analysis"
    approximation = "approximation"


class ProviderType(str, Enum):
    anthropic = "anthropic"
    openai = "openai"
    google = "google"
    ollama = "ollama"
    vllm = "vllm"
    lmstudio = "lmstudio"


# Default models per provider (used when user hasn't specified one)
_DEFAULT_MODELS: dict[str, str] = {
    "anthropic": "anthropic/claude-sonnet-4-5-20250929",
    "openai": "openai/gpt-4o",
    "google": "gemini/gemini-2.0-flash",
    "ollama": "ollama_chat/llama3",
    "vllm": "openai/default",
    "lmstudio": "openai/default",
}

REDIS_CONFIG_KEY = "stonebreaker:llm_config"


class LLMService:
    """Singleton service managing LLM providers and role routing."""

    def __init__(self) -> None:
        self._initialized = False
        self._redis = None

        # Per-provider config: {provider: {enabled, api_key, base_url, model, healthy}}
        self._providers: dict[str, dict[str, Any]] = {}

        # Role -> provider assignment: {role: provider_name}
        self._role_assignments: dict[str, str] = {}

    # ------------------------------------------------------------------
    # Initialization
    # ------------------------------------------------------------------

    async def initialize(self, redis_url: str = "") -> None:
        """Bootstrap providers from env vars, then overlay Redis config."""
        from app.config import get_settings

        settings = get_settings()

        # Build provider configs from env
        self._providers = {
            "anthropic": {
                "enabled": bool(settings.ANTHROPIC_API_KEY),
                "api_key": settings.ANTHROPIC_API_KEY,
                "base_url": "",
                "model": "",
                "healthy": False,
            },
            "openai": {
                "enabled": bool(settings.OPENAI_API_KEY),
                "api_key": settings.OPENAI_API_KEY,
                "base_url": "",
                "model": "",
                "healthy": False,
            },
            "google": {
                "enabled": bool(settings.GOOGLE_API_KEY),
                "api_key": settings.GOOGLE_API_KEY,
                "base_url": "",
                "model": "",
                "healthy": False,
            },
            "ollama": {
                "enabled": bool(settings.OLLAMA_BASE_URL),
                "api_key": "",
                "base_url": settings.OLLAMA_BASE_URL,
                "model": "",
                "healthy": False,
            },
            "vllm": {
                "enabled": bool(settings.VLLM_BASE_URL),
                "api_key": "",
                "base_url": settings.VLLM_BASE_URL,
                "model": "",
                "healthy": False,
            },
            "lmstudio": {
                "enabled": bool(settings.LMSTUDIO_BASE_URL),
                "api_key": "",
                "base_url": settings.LMSTUDIO_BASE_URL,
                "model": "",
                "healthy": False,
            },
        }

        # Default role assignments from env model vars
        role_model_map = {
            "translation": settings.LLM_TRANSLATION_MODEL,
            "token_classify": settings.LLM_CLASSIFY_MODEL,
            "pattern_analysis": settings.LLM_PATTERN_MODEL,
            "approximation": settings.LLM_APPROXIMATION_MODEL,
        }

        # Auto-assign roles to first enabled cloud provider
        first_enabled = next(
            (p for p in ["anthropic", "openai", "google"]
             if self._providers[p]["enabled"]),
            None,
        )
        for role in AIRole:
            self._role_assignments[role.value] = first_enabled or ""

        # Apply env model overrides
        for role, model in role_model_map.items():
            if model:
                # Infer provider from model prefix
                for prefix, provider in [
                    ("anthropic/", "anthropic"), ("openai/", "openai"),
                    ("gemini/", "google"), ("ollama", "ollama"),
                ]:
                    if model.startswith(prefix):
                        self._role_assignments[role] = provider
                        self._providers[provider]["model"] = model
                        break

        # Try to load persisted config from Redis
        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.from_url(
                redis_url or settings.REDIS_URL,
                decode_responses=True,
            )
            await self._load_config()
        except Exception as e:
            logger.warning(f"Redis not available for LLM config persistence: {e}")

        self._initialized = True
        logger.info("LLM service initialized")

        # Probe providers in background (non-blocking)
        try:
            await self.probe_all()
        except Exception as e:
            logger.warning(f"Provider probe failed (non-fatal): {e}")

    # ------------------------------------------------------------------
    # Health probing
    # ------------------------------------------------------------------

    async def probe_all(self) -> dict[str, bool]:
        """Test connectivity for each enabled provider."""
        results: dict[str, bool] = {}
        for name, cfg in self._providers.items():
            if not cfg["enabled"]:
                cfg["healthy"] = False
                results[name] = False
                continue
            try:
                healthy = await self._probe_provider(name, cfg)
                cfg["healthy"] = healthy
                results[name] = healthy
            except Exception:
                cfg["healthy"] = False
                results[name] = False
        return results

    async def _probe_provider(self, name: str, cfg: dict) -> bool:
        """Probe a single provider. Returns True if reachable."""
        if name == "ollama":
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    r = await client.get(f"{cfg['base_url']}/api/tags")
                    return r.status_code == 200
            except Exception:
                return False

        if name in ("vllm", "lmstudio"):
            if not cfg["base_url"]:
                return False
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    r = await client.get(f"{cfg['base_url']}/v1/models")
                    return r.status_code == 200
            except Exception:
                return False

        # Cloud providers: check that we have a key
        return bool(cfg.get("api_key"))

    # ------------------------------------------------------------------
    # Completion
    # ------------------------------------------------------------------

    async def complete(
        self,
        role: AIRole,
        messages: list[dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> Optional[dict[str, Any]]:
        """
        Route a completion to the provider assigned to this role.
        Returns {content, model_used, provider, usage} or None if unavailable.
        """
        if not self.is_role_available(role):
            return None

        provider_name = self._role_assignments.get(role.value, "")
        cfg = self._providers.get(provider_name)
        if not cfg or not cfg["enabled"]:
            return None

        model = cfg.get("model") or _DEFAULT_MODELS.get(provider_name, "")
        if not model:
            return None

        # Build litellm kwargs
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        # Set env vars for litellm to pick up keys
        if cfg.get("api_key"):
            if provider_name == "anthropic":
                os.environ["ANTHROPIC_API_KEY"] = cfg["api_key"]
            elif provider_name == "openai":
                os.environ["OPENAI_API_KEY"] = cfg["api_key"]
            elif provider_name == "google":
                os.environ["GEMINI_API_KEY"] = cfg["api_key"]

        # Set base URL for self-hosted
        if provider_name in ("ollama", "vllm", "lmstudio") and cfg.get("base_url"):
            kwargs["api_base"] = cfg["base_url"]

        try:
            from litellm import acompletion
            response = await acompletion(**kwargs)

            content = response.choices[0].message.content
            usage = None
            if hasattr(response, "usage") and response.usage:
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens,
                }

            return {
                "content": content,
                "model_used": model,
                "provider": provider_name,
                "usage": usage,
            }
        except Exception as e:
            logger.error(f"LLM completion failed ({provider_name}/{model}): {e}")
            # Try fallback: any other healthy provider
            return await self._try_fallback(role, messages, temperature, max_tokens, exclude=provider_name)

    async def _try_fallback(
        self, role: AIRole, messages: list, temperature: float,
        max_tokens: int, exclude: str,
    ) -> Optional[dict]:
        """Try any other healthy provider as fallback."""
        for name, cfg in self._providers.items():
            if name == exclude or not cfg["enabled"] or not cfg["healthy"]:
                continue
            model = cfg.get("model") or _DEFAULT_MODELS.get(name, "")
            if not model:
                continue

            kwargs: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }

            if cfg.get("api_key"):
                if name == "anthropic":
                    os.environ["ANTHROPIC_API_KEY"] = cfg["api_key"]
                elif name == "openai":
                    os.environ["OPENAI_API_KEY"] = cfg["api_key"]
                elif name == "google":
                    os.environ["GEMINI_API_KEY"] = cfg["api_key"]

            if name in ("ollama", "vllm", "lmstudio") and cfg.get("base_url"):
                kwargs["api_base"] = cfg["base_url"]

            try:
                from litellm import acompletion
                response = await acompletion(**kwargs)
                content = response.choices[0].message.content
                usage = None
                if hasattr(response, "usage") and response.usage:
                    usage = {
                        "prompt_tokens": response.usage.prompt_tokens,
                        "completion_tokens": response.usage.completion_tokens,
                        "total_tokens": response.usage.total_tokens,
                    }
                logger.info(f"Fallback to {name} succeeded for role {role.value}")
                return {
                    "content": content,
                    "model_used": model,
                    "provider": name,
                    "usage": usage,
                }
            except Exception as e:
                logger.warning(f"Fallback to {name} also failed: {e}")
                continue

        return None

    # ------------------------------------------------------------------
    # Status & availability
    # ------------------------------------------------------------------

    def is_role_available(self, role: AIRole) -> bool:
        """Check if any healthy provider is assigned to this role."""
        provider_name = self._role_assignments.get(role.value, "")
        if not provider_name:
            return False
        cfg = self._providers.get(provider_name)
        return bool(cfg and cfg["enabled"])

    def get_status(self) -> dict[str, Any]:
        """Full health report."""
        providers_status = {}
        for name, cfg in self._providers.items():
            providers_status[name] = {
                "enabled": cfg["enabled"],
                "healthy": cfg["healthy"],
                "has_key": bool(cfg.get("api_key")),
                "base_url": cfg.get("base_url", ""),
                "model": cfg.get("model") or _DEFAULT_MODELS.get(name, ""),
            }

        roles_status = {}
        for role in AIRole:
            provider = self._role_assignments.get(role.value, "")
            roles_status[role.value] = {
                "provider": provider,
                "available": self.is_role_available(role),
            }

        return {
            "initialized": self._initialized,
            "providers": providers_status,
            "roles": roles_status,
        }

    # ------------------------------------------------------------------
    # Runtime config updates
    # ------------------------------------------------------------------

    async def update_provider(
        self, provider: str, *,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        enabled: Optional[bool] = None,
    ) -> dict[str, Any]:
        """Update a provider's config at runtime."""
        if provider not in self._providers:
            raise ValueError(f"Unknown provider: {provider}")

        cfg = self._providers[provider]
        if api_key is not None:
            cfg["api_key"] = api_key
            if api_key:
                cfg["enabled"] = True
        if base_url is not None:
            cfg["base_url"] = base_url
            if base_url and provider in ("ollama", "vllm", "lmstudio"):
                cfg["enabled"] = True
        if model is not None:
            cfg["model"] = model
        if enabled is not None:
            cfg["enabled"] = enabled

        # Re-probe this provider
        cfg["healthy"] = await self._probe_provider(provider, cfg)

        await self._save_config()
        return {
            "provider": provider,
            "enabled": cfg["enabled"],
            "healthy": cfg["healthy"],
        }

    async def update_role_assignment(self, role: str, provider: str) -> dict[str, Any]:
        """Assign a provider to a role."""
        if role not in [r.value for r in AIRole]:
            raise ValueError(f"Unknown role: {role}")
        if provider and provider not in self._providers:
            raise ValueError(f"Unknown provider: {provider}")

        self._role_assignments[role] = provider
        await self._save_config()
        return {"role": role, "provider": provider}

    # ------------------------------------------------------------------
    # Redis persistence
    # ------------------------------------------------------------------

    async def _save_config(self) -> None:
        """Persist current config to Redis."""
        if not self._redis:
            return
        try:
            # Strip api_keys from what we persist (they come from env)
            providers_persist = {}
            for name, cfg in self._providers.items():
                providers_persist[name] = {
                    "enabled": cfg["enabled"],
                    "base_url": cfg.get("base_url", ""),
                    "model": cfg.get("model", ""),
                }
            data = {
                "providers": providers_persist,
                "role_assignments": self._role_assignments,
            }
            await self._redis.set(REDIS_CONFIG_KEY, json.dumps(data))
        except Exception as e:
            logger.warning(f"Failed to save LLM config to Redis: {e}")

    async def _load_config(self) -> None:
        """Load config from Redis, overlay on top of env-based defaults."""
        if not self._redis:
            return
        try:
            raw = await self._redis.get(REDIS_CONFIG_KEY)
            if not raw:
                return
            data = json.loads(raw)

            # Overlay provider settings (but keep env-based api_keys)
            for name, saved in data.get("providers", {}).items():
                if name in self._providers:
                    if "enabled" in saved:
                        self._providers[name]["enabled"] = saved["enabled"]
                    if "base_url" in saved and saved["base_url"]:
                        self._providers[name]["base_url"] = saved["base_url"]
                    if "model" in saved and saved["model"]:
                        self._providers[name]["model"] = saved["model"]

            # Overlay role assignments
            for role, provider in data.get("role_assignments", {}).items():
                if role in [r.value for r in AIRole]:
                    self._role_assignments[role] = provider

        except Exception as e:
            logger.warning(f"Failed to load LLM config from Redis: {e}")


# Module-level singleton
llm_service = LLMService()
