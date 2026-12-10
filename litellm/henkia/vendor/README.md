# Vendored wheels

Build artifacts dropped here are installed into the image by
`litellm/deploy/docker/Dockerfile` when present, and ignored when absent, so the
stock build keeps working without them.

## henkia_sso_kit

`henkia_sso_kit` is Henkia's private SSO integration kit. It is deliberately kept
out of `pyproject.toml` and `uv.lock` (see
[../HENKIA_CUSTOMIZATION.md](../HENKIA_CUSTOMIZATION.md)), so to build an image
with the native SSO login you vendor its wheel here first.

The kit lives in the `henkia_sso` repository under `packages/sso-python`. Build the
wheel and drop it in this folder:

```bash
uv build --wheel \
  --project /path/to/henkia_sso/packages/sso-python \
  --out-dir litellm/henkia/vendor
```

The kit targets Python 3.14, while this image runs Python 3.13. The kit is pure
Python and runs on 3.13 unchanged, so if the wheel's `requires-python` floor
refuses to install, rebuild it from a copy whose `requires-python` reads `>=3.13`.

Wheels in this folder are git-ignored. Only this README is tracked.
