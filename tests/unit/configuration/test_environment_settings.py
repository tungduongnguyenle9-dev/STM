"""Tests for typed environment-backed configuration."""

import unittest

from agent_stm.infrastructure.redis import (
    EnvironmentRedisSTMBackendConfigLoader,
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

    def test_client_options_use_explicit_connection_fields(self) -> None:
        settings = RedisConnectionSettings(
            host="redis.example.com",
            port=16379,
            username="app",
            password="secret",
            ssl=True,
        )

        options = settings.client_options()

        self.assertEqual(options["host"], "redis.example.com")
        self.assertEqual(options["port"], 16379)
        self.assertEqual(options["username"], "app")
        self.assertEqual(options["password"], "secret")
        self.assertTrue(options["ssl"])


class EnvironmentRedisSTMBackendConfigLoaderTests(unittest.TestCase):
    def test_loads_and_types_explicit_environment(self) -> None:
        provider = EnvironmentRedisSTMBackendConfigLoader(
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

        self.assertEqual(settings.connection.host, "redis.example.com")
        self.assertEqual(settings.connection.port, 16379)
        self.assertTrue(settings.connection.ssl)
        self.assertEqual(settings.connection.max_connections, 40)
        self.assertEqual(settings.repository.key_prefix, "company:stm:")
        self.assertEqual(settings.repository.ttl_seconds, 900)
        self.assertEqual(settings.repository.read_retry_attempts, 4)

    def test_tls_is_secure_by_default(self) -> None:
        settings = EnvironmentRedisSTMBackendConfigLoader(
            {
                "REDIS_HOST": "redis.example.com",
                "REDIS_PORT": "6379",
            }
        ).load()

        self.assertTrue(settings.connection.ssl)

    def test_production_requires_tls(self) -> None:
        with self.assertRaisesRegex(ValueError, "TLS is required"):
            EnvironmentRedisSTMBackendConfigLoader(
                {
                    "APP_ENV": "production",
                    "REDIS_HOST": "redis.example.com",
                    "REDIS_PORT": "6379",
                    "REDIS_SSL": "false",
                }
            ).load()

    def test_missing_connection_configuration_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "REDIS_HOST"):
            EnvironmentRedisSTMBackendConfigLoader({}).load()

        with self.assertRaisesRegex(ValueError, "REDIS_PORT"):
            EnvironmentRedisSTMBackendConfigLoader(
                {"REDIS_HOST": "localhost"}
            ).load()

    def test_invalid_boolean_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "REDIS_SSL"):
            EnvironmentRedisSTMBackendConfigLoader(
                {
                    "REDIS_HOST": "localhost",
                    "REDIS_PORT": "6379",
                    "REDIS_SSL": "sometimes",
                }
            ).load()
