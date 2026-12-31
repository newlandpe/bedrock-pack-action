# Bedrock Resource Pack Builder

[![Test](https://github.com/newlandpe/bedrock-pack-action/actions/workflows/test.yml/badge.svg)](https://github.com/newlandpe/bedrock-pack-action/actions/workflows/test.yml)

A GitHub Action that validates a Minecraft Bedrock resource pack and builds reproducible `.mcpack` and `.zip` archives with SHA-256 checksums.

## Usage

```yaml
name: Release

on:
  push:
    tags: ['v*']

permissions:
  contents: write

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: newlandpe/bedrock-pack-action@v1
        with:
          pack-name: my-pack

      - uses: softprops/action-gh-release@v3
        with:
          files: |
            build/*.mcpack
            build/*.zip
            build/SHA256SUMS.txt
```

## Inputs

| Input            | Default  | Description                                           |
|------------------|----------|-------------------------------------------------------|
| `pack-name`      | required | Base name of the output files                         |
| `root-dir`       | `.`      | Resource pack root                                    |
| `output-dir`     | `build`  | Where the archives and `SHA256SUMS.txt` are written   |
| `styles-dir`     | `styles` | Style overlays, relative to `root-dir`                |
| `include`        |          | Extra files or directories to package, one per line   |
| `validate`       | `true`   | Validate before building                              |
| `image-sizes`    |          | Required PNG sizes as `pattern=WxH`, one per line     |
| `python-version` | `3.12`   | Python used to build                                  |

Outputs: `mcpack` (base pack), `files` (all built files, one path per line).

The build step summary lists each pack variant's version, UUID, file count, size, and SHA-256.

## What is packaged

Only standard resource pack entries are included: `manifest.json`, `pack_icon.png`, `textures`, `texts`, `ui`, `font`, `sounds`, `models`, `entity`, `subpacks` and the other Bedrock directories listed in [`scripts/pack.py`](scripts/pack.py). Add anything else with `include`. Hidden files are skipped and symlinks are rejected.

## Styles

Each directory in `styles/` is laid over the base pack and built separately:

```text
manifest.json
textures/icons/back.png
styles/
  dark/
    textures/icons/back.png
```

This produces `my-pack.mcpack` and `my-pack-dark.mcpack`. A style without its own `manifest.json` gets the base manifest with the style added to the name and new UUIDs derived from the base ones, so the UUIDs stay the same between builds. A style can replace or add files, not remove them.

## Validation

- `manifest.json` has a supported `format_version`, a non-empty pack name, a valid minimum engine version, a resources module, valid and distinct UUIDs, and versions with the format required by that manifest version. Format version 3 also requires `metadata.authors`.
- All JSON files parse (comments are allowed).
- All `.png` files have a valid header and non-zero dimensions. Files named `font/glyph_*.png` must have dimensions divisible by 16. PNGs also match `image-sizes` when given:

```yaml
with:
  pack-name: my-pack
  image-sizes: textures/newland/icons/*=16x16
```

A rule that matches no file fails the build. `*` also matches `/`.

## Development

```sh
python3 -m unittest discover -s tests
```

Requires Python 3.10+, no third-party packages.

## Contributing

Contributions are welcome and appreciated! Here's how you can contribute:

1. Fork the project
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

Please make sure to update tests as appropriate and adhere to the existing coding style.

## License

This project is licensed under the CSSM Unlimited License v2.0 (CSSM-ULv2). See the [LICENSE](LICENSE) file for details.
