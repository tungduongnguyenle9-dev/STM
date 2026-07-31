"""Tests for typed environment-backed configuration."""

import unittest

from agent_stm.configuration import (
    EnvironmentSettingsProvider,
    RedisConnectionSettings,
)


class RedisConnectionSettingsTests(unittest.TestCase):
    def test_credentials_are_not_exposed_by_repr(self) -> None:
        settings = RedisConnectionSettings(
            host="redis.example.com",
            port=12345,
            password="top-secret",
        )

        self.assertNotIn("top-secret", repr(settings))

    def test_host_rejects_a_full_endpoint(self) -> None:
        with self.assertRaises(ValueError):
            RedisConnectionSettings(
                host="redis://default:secret@example.com:6379",
                port=6379,
            )


class EnvironmentSettingsProviderTests(unittest.TestCase):
    def test_loads_and_types_explicit_environment(self) -> None:
        provider = EnvironmentSettingsProvider(
            {
                "REDIS_HOST": "redis.example.com",
                "REDIS_PORT": "16379",
                "REDIS_USERNAME": "app",
                "REDIS_PASSWORD": "secret",
                "REDIS_SSL": "true",
                "REDIS_KEY_PREFIX": "company:stm:",
                "REDIS_TTL_SECONDS": "900",
                "REDIS_MAX_CONNECTIONS": "40",
                "REDIS_READ_RETRY_ATTEMPTS": "4",
            }
        )

        settings = provider.load()

        self.assertEqual(settings.redis.host, "redis.example.com")
        self.assertEqual(settings.redis.port, 16379)
        self.assertTrue(settings.redis.ssl)
        self.assertEqual(settings.redis.max_connections, 40)
        self.assertEqual(settings.stm.key_prefix, "company:stm:")
        self.assertEqual(settings.stm.ttl_seconds, 900)
        self.assertEqual(settings.stm.read_retry_attempts, 4)

    def test_url_configuration_does_not_require_host(self) -> None:
        settings = EnvironmentSettingsProvider(
            {"STM_REDIS_URL": "redis://localhost:6379/0"}
        ).load()

        self.assertEqual(settings.redis.url, "redis://localhost:6379/0")
        self.assertIsNone(settings.redis.host)

    def test_missing_connection_configuration_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "REDIS_HOST"):
            EnvironmentSettingsProvider({}).load()

    def test_invalid_boolean_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "REDIS_SSL"):
            EnvironmentSettingsProvider(
                {
                    "REDIS_HOST": "localhost",
                    "REDIS_PORT": "6379",
                    "REDIS_SSL": "sometimes",
                }
            ).load()
