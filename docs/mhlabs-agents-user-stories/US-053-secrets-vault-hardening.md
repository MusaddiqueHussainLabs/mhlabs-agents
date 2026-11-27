# US-053 — Mandatory secrets provider + local-dev-vs-deployed credential chains

```
You are implementing US-053, story 5 of 6 in the current migration set (independent of US-049
through US-052 architecturally — this story is about secrets/credentials, not `create_agent()` —
but grouped into the same six-story set because it was requested and specced in the same pass;
read SPEC.md §0's v0.7.0 entry for the full rationale if you haven't in a prior session). This
story can be implemented in parallel with US-049 through US-052 if you're running multiple
sessions, or after them if you're running sequentially — it does not depend on any of them.

STEP 1 — Read SPEC.md completely. Pay close attention to:
  §4  (Runtime Configuration & Provider Selection — the forceful, explicit "SECRETS_PROVIDER is
       mandatory, full stop" paragraph)
  §8  (Shared Infrastructure Layer — the full "Local-dev vs. deployed credentials" subsection：the
       general principle for Azure/AWS/GCP's transparent credential chains, and the one deliberate
       `HashicorpVaultProvider` exception with its `_authenticate()` code example)
  §21 (Settings & .env.example — the hardened "no real secret value ever, any environment"
       paragraph at the top of the section)
  §28 (Real Services Contract — the per-provider local dev setup walkthrough, now a HARD
       REQUIREMENT statement, with concrete steps for all four providers)
  §29 (Azure DevOps CI/CD Pipeline — the Workload Identity Federation service-connection approach
       for CI's own authentication to the CI-scoped vault, and the updated `azure-pipelines.yml`)
Read CLAUDE.md completely, in particular the rewritten rule 9 and the two new "must never do" bullets.

STEP 2 — Read the existing `shared/secrets/` (all four provider files),
  `shared/config/settings.py`, `shared/config/startup.py::resolve_secrets()`, `.env.example`,
  `azure-pipelines.yml` in full before changing anything — this story hardens/completes existing
  code, it does not introduce the secrets-provider axis from scratch (that already exists).

STEP 3 — Branch:
  git checkout develop && git pull origin develop
  git checkout -b feature/phase17-secrets-vault-hardening

STEP 4 — Confirm/implement the exact credential mechanism per provider, per SPEC.md §8:
  - `AzureKeyVaultProvider`: uses `DefaultAzureCredential()` with no explicit environment branch —
    confirm the constructor doesn't special-case `ENVIRONMENT` anywhere; if it does, remove that
    branch, since `DefaultAzureCredential`'s own internal chain already handles CLI-vs-managed-
    identity resolution transparently.
  - `AwsSecretsManagerProvider`: uses `boto3`'s default credential chain via a plain
    `boto3.client("secretsmanager")` call with no explicit credentials passed — same "no
    ENVIRONMENT branch" confirmation.
  - `GcpSecretManagerProvider`: uses Application Default Credentials via the default
    `secretmanager.SecretManagerServiceClient()` constructor — same confirmation.
  - `HashicorpVaultProvider`: THIS ONE DOES branch on `ENVIRONMENT` — implement `_authenticate()`
    exactly per SPEC.md §8's code example: Kubernetes auth (or AppRole, if not running in
    Kubernetes) when `ENVIRONMENT == ENV_PRODUCTION`, CLI token auth (`VAULT_TOKEN` or
    `~/.vault-token`) otherwise. Add `VAULT_K8S_ROLE` to `Settings` if not already present.

STEP 5 — Add the validation SPEC.md §4 calls for: `Settings` must reject construction (or fail
  fast at `resolve_secrets()` time) if `SECRETS_PROVIDER` is not one of the four valid values — add
  a `field_validator`/equivalent if one doesn't already exist, raising a constants-first error
  message. Confirm there is no code path anywhere (including `main.py`'s demo scenarios) that
  bypasses `resolve_secrets()` for convenience — grep the whole codebase for any conditional that
  skips secrets resolution based on `ENVIRONMENT == development` and remove it; the ONLY thing
  `ENVIRONMENT=development` is allowed to affect regarding secrets is nothing at all — it only
  affects the checkpointer default (§17), which is a separate axis.

STEP 6 — Audit `.env.example` line by line against SPEC.md §21's field table: confirm every field
  that is a real secret VALUE (as opposed to connection info like a URL/region/project ID) is
  blank, and confirm the file's header comment matches §21's hardened language exactly (or
  substantially — the intent must be unambiguous: real values never belong here, in any
  environment).

STEP 7 — Update `azure-pipelines.yml` per SPEC.md §29: replace any stored Key-Vault-URL-as-secret
  pipeline variable with a plain (non-secret) variable, and add the `AzureCLI@2`
  Workload-Identity-Federation service-connection step shown in §29's YAML before the
  `python main.py --demo all` verification step. If your Azure DevOps project doesn't yet have a
  WIF-configured ARM service connection for this purpose, note that as a manual prerequisite in
  your PR description (creating the service connection itself is an Azure DevOps admin action
  outside this repo's source, not something this story's code changes can do).

STEP 8 — Verify:
  ruff check .
  python main.py --demo secrets
  Manually test the local-dev credential chain for whichever provider you can reach (e.g. `az
  login` then `--demo secrets` against `azure_keyvault`) and confirm it resolves without any
  `AZURE_KEY_VAULT_URL`-adjacent field containing a real secret value in your own `.env`.
  If you have access to a HashiCorp Vault dev instance, explicitly test BOTH branches of
  `HashicorpVaultProvider._authenticate()` — set `ENVIRONMENT=development` with a `vault login`
  token, then `ENVIRONMENT=production` (against a test Vault with Kubernetes or AppRole auth
  configured) — confirming the one deliberate environment-based code branch in this repo actually
  takes the correct path in each case.

STEP 9 — git add -A
          git commit -m "US-053: mandatory secrets provider + local-dev-vs-deployed credential chains per SPEC.md §4/§8/§21/§28/§29"
          git push origin feature/phase17-secrets-vault-hardening

ACCEPTANCE CRITERIA:
- `SECRETS_PROVIDER` has no `none` value and no code path bypasses `resolve_secrets()`, in any
  `ENVIRONMENT` value, anywhere in the codebase including `main.py`.
- `AzureKeyVaultProvider`/`AwsSecretsManagerProvider`/`GcpSecretManagerProvider` contain ZERO
  `ENVIRONMENT`-based branches — they call their SDK's default credential-resolution entry point
  identically regardless of environment.
- `HashicorpVaultProvider` is the ONLY provider with an explicit `ENVIRONMENT` branch, implementing
  Kubernetes/AppRole auth for `production` and CLI token auth otherwise, exactly per SPEC.md §8.
- `.env.example` contains zero real secret values, in every environment's row of §21's field table.
- `azure-pipelines.yml`'s CI job authenticates to its CI-scoped vault via a WIF-configured service
  connection, never a stored client secret.
- `python main.py --demo secrets` passes against the default `azure_keyvault` configuration.
```
