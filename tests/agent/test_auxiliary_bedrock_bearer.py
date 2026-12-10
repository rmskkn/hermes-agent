"""Claude auxiliary requests must select the same Bedrock auth path as chat."""

from unittest.mock import MagicMock, patch

import pytest


MODELS = [None, "anthropic.claude-haiku-4-5-20251001-v1:0", "global.anthropic.claude-sonnet-5"]
DEFAULT_MODEL = "anthropic.claude-haiku-4-5-20251001-v1:0"
REGION = "us-west-2"


@pytest.mark.parametrize("model", MODELS)
def test_claude_bearer_aux_uses_converse_without_anthropic_sdk(model):
    from agent.auxiliary_client import BedrockAuxiliaryClient, _build_bedrock_client

    with (
        patch("agent.bedrock_adapter.has_aws_credentials", return_value=True),
        patch("agent.bedrock_adapter.resolve_bedrock_runtime_region", return_value=REGION),
        patch("agent.bedrock_adapter.resolve_bedrock_bearer_token", return_value="test-bearer"),
        patch("agent.anthropic_adapter.build_anthropic_bedrock_client",
              side_effect=AssertionError("Bearer auth must not build the SigV4-only SDK")) as sdk,
    ):
        client, resolved_model = _build_bedrock_client("bedrock", model, raw_codex=False)

    assert isinstance(client, BedrockAuxiliaryClient)
    assert resolved_model == (model or DEFAULT_MODEL)
    assert client._model == resolved_model
    assert client._region == REGION
    sdk.assert_not_called()


@pytest.mark.parametrize("model", MODELS)
def test_claude_iam_aux_keeps_anthropic_bedrock_sdk(model):
    from agent.auxiliary_client import _build_bedrock_client

    native_client = MagicMock()
    wrapped_client = MagicMock()
    with (
        patch("agent.bedrock_adapter.has_aws_credentials", return_value=True),
        patch("agent.bedrock_adapter.resolve_bedrock_runtime_region", return_value=REGION),
        patch("agent.bedrock_adapter.resolve_bedrock_bearer_token", return_value=""),
        patch("agent.anthropic_adapter.build_anthropic_bedrock_client", return_value=native_client) as sdk,
        patch("agent.auxiliary_client.AnthropicAuxiliaryClient", return_value=wrapped_client) as wrapper,
        patch("agent.auxiliary_client.BedrockAuxiliaryClient") as converse,
    ):
        client, resolved_model = _build_bedrock_client("bedrock", model, raw_codex=False)

    assert client is wrapped_client
    assert resolved_model == (model or DEFAULT_MODEL)
    sdk.assert_called_once_with(REGION)
    wrapper.assert_called_once_with(
        native_client, resolved_model, api_key="aws-sdk",
        base_url=f"https://bedrock-runtime.{REGION}.amazonaws.com",
    )
    converse.assert_not_called()


GATEWAY_URL = "https://gateway.example/bedrock/project/demo"
NAMED_BEDROCK_ENTRY = {"name": "bedrock", "api_mode": "bedrock_converse", "base_url": GATEWAY_URL}


def _bedrock_converse_patches():
    return (
        patch("agent.bedrock_adapter.has_aws_credentials", return_value=True),
        patch("agent.bedrock_adapter.resolve_bedrock_runtime_region", return_value=REGION),
        patch("agent.bedrock_adapter.resolve_bedrock_bearer_token", return_value="test-bearer"),
        patch("agent.auxiliary_client._create_openai_client",
              side_effect=AssertionError("bedrock_converse must not build an OpenAI-wire client")),
    )


@pytest.mark.parametrize("api_key", ["aws-sdk", lambda: "minted-token"])
def test_main_custom_bedrock_converse_runtime_routes_aux_to_converse(api_key):
    """A ``providers.bedrock`` entry with key_cmd resolves the main runtime as provider ``custom`` on
    ``bedrock_converse``; the agent then holds the ``aws-sdk`` sentinel. Aux must not send either as a bearer."""
    from agent.auxiliary_client import BedrockAuxiliaryClient, resolve_provider_client

    creds, region, bearer, openai_client = _bedrock_converse_patches()
    with creds, region, bearer, openai_client:
        client, model = resolve_provider_client(
            "custom", "global.anthropic.claude-sonnet-5", explicit_base_url=GATEWAY_URL,
            explicit_api_key=api_key, api_mode="bedrock_converse",
        )

    assert isinstance(client, BedrockAuxiliaryClient)
    assert model == "global.anthropic.claude-sonnet-5"


@pytest.mark.parametrize("provider", ["bedrock", "custom:bedrock"])
def test_named_bedrock_converse_entry_routes_aux_to_converse(provider):
    from agent.auxiliary_client import BedrockAuxiliaryClient, resolve_provider_client

    creds, region, bearer, openai_client = _bedrock_converse_patches()
    with (
        creds, region, bearer, openai_client,
        patch("hermes_cli.runtime_provider._get_named_custom_provider",
              side_effect=lambda name: NAMED_BEDROCK_ENTRY if name in {"bedrock", "custom:bedrock"} else None),
    ):
        client, model = resolve_provider_client(provider, "global.anthropic.claude-sonnet-5")

    assert isinstance(client, BedrockAuxiliaryClient)
    assert model == "global.anthropic.claude-sonnet-5"
