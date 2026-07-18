# ADR-0002: Azure OpenAI v1 provider contract

- **Status:** accepted
- **Date:** 2026-07-18
- **Supersedes:** the provider assumptions in ADR-0001

## Context

ADR-0001 selected OpenAI-compatible capabilities but did not identify the
provider or prevent the SDK from falling back to the public OpenAI endpoint.
FUKIKAERU's hackathon environment is an Azure OpenAI/Foundry resource, and
all agents and runtime code need one explicit contract before implementation
continues.

Azure's GA v1 surface covers chat and Structured Outputs. The selected audio
operations currently use the Azure audio preview surface, so one implicit
client configuration cannot accurately describe both paths.

## Decision

### Provider and authentication

Azure OpenAI v1 with key-based authentication is the only hackathon path.
The runtime contract is fail-closed:

- `OPENAI_BASE_URL` is required. It must be an Azure endpoint and must end in
  `/openai/v1/`, for example
  `https://<resource-name>.openai.azure.com/openai/v1/`.
- `OPENAI_API_KEY` is required and contains the Azure OpenAI/Foundry resource
  key.
- Missing values, a base URL that is not an Azure endpoint, or a base URL
  without the `/openai/v1/` suffix are configuration errors. The application
  must never fall back to the public OpenAI endpoint.

Microsoft Entra ID is the recommended production authentication follow-up.
Token acquisition, RBAC, and Key Vault integration are out of scope for the
hackathon.

### Deployment aliases

Every API call passes an explicit Azure deployment alias as its `model`
value:

| Environment variable | Required capability | Used by |
|---|---|---|
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | Chat deployment supporting Structured Outputs | Translation |
| `AZURE_OPENAI_TRANSCRIBE_DEPLOYMENT` | Whisper deployment supporting `verbose_json` segments | Transcription |
| `AZURE_OPENAI_TTS_DEPLOYMENT` | `gpt-4o-mini-tts` deployment accepting style instructions | Speech synthesis |

Azure deployment names are aliases chosen when resources are provisioned;
they are not necessarily the underlying model IDs. Code must not substitute
a model ID for one of these required deployment variables.

### Separate GA and audio handling

Chat and Structured Outputs use the GA v1 client rooted at
`OPENAI_BASE_URL`. Audio uses a separately configured client for
`/audio/transcriptions` and `/audio/speech`, with
`AZURE_OPENAI_AUDIO_API_VERSION=preview`. Both clients use the same required
Azure base URL and key and both remain fail-closed.

This split preserves the selected product capabilities: Structured Outputs
for whole-array translation, Whisper `verbose_json` timestamps for source
segments, and `gpt-4o-mini-tts` style instructions for directable speech.

### Region and data residency

A single-resource configuration must use a region supporting all selected
deployments, such as East US 2. The current TTS deployment uses Global
Standard and may process data outside the resource region. Approval of that
data residency behavior is a human gate before production use; agents must
not infer approval from resource availability.

## Consequences

- Real API verification means real Azure calls using all required environment
  and deployment variables; public OpenAI calls and mocks do not verify this
  contract.
- Configuration validation must happen before any network request so invalid
  or incomplete Azure configuration fails closed.
- No secret value, resource hostname, subscription ID, deployment-specific
  credential, or real deployment name belongs in source control.
- Production authentication and data-residency approval remain explicit
  follow-up work owned by humans.

## References

- Azure OpenAI API version lifecycle: https://learn.microsoft.com/azure/foundry/openai/api-version-lifecycle
- Azure supported languages and environment setup: https://learn.microsoft.com/azure/foundry/openai/supported-languages
- Azure audio preview API: https://learn.microsoft.com/azure/foundry/openai/reference-preview-latest
- Azure model and region availability: https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability
