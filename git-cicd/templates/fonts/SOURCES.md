# Where the fonts come from

The fonts `git-cicd docs build` writes into a site: Latin subset, normal
style, only the weights the site uses. Each file is copied unchanged from the
npm package named here (`https://registry.npmjs.org/<package>`), and each
package's `LICENSE` (SIL Open Font License 1.1) is the `OFL-*.txt` beside it.
A test (`git-cicd/tests/test_docs_build.py`) compares every file with its
sha256 below.

| File | npm package | Version | Path in the package | Bytes | sha256 |
|---|---|---|---|---|---|
| `bricolage-grotesque-latin-opsz-normal.woff2` | `@fontsource-variable/bricolage-grotesque` | 5.3.2 | `files/bricolage-grotesque-latin-opsz-normal.woff2` | 77836 | `c85c2f55d133d94342abacbf91eaff0c57422b626e2f62c34bdd45b3c19c16a5` |
| `ibm-plex-sans-latin-400-normal.woff2` | `@fontsource/ibm-plex-sans` | 5.3.1 | `files/ibm-plex-sans-latin-400-normal.woff2` | 22588 | `3b646991d30055a93a4ecc499713d4347953a74a947ecab435ab72070cbdab0e` |
| `ibm-plex-sans-latin-600-normal.woff2` | `@fontsource/ibm-plex-sans` | 5.3.1 | `files/ibm-plex-sans-latin-600-normal.woff2` | 24252 | `8960851d691c054ed38e259bdcf1a6190d157b4203ed5bb32c632a863fb8ec2f` |
| `ibm-plex-mono-latin-400-normal.woff2` | `@fontsource/ibm-plex-mono` | 5.3.2 | `files/ibm-plex-mono-latin-400-normal.woff2` | 14648 | `7ced53420784c93cecccb7c27237594f0e41e5a7990581565f0aef8eda9e9d2f` |
| `ibm-plex-mono-latin-500-normal.woff2` | `@fontsource/ibm-plex-mono` | 5.3.2 | `files/ibm-plex-mono-latin-500-normal.woff2` | 14904 | `6e618344335cc436ffd25deba4f4cb5a60ca6c3a4832e67f236ca43922f74eea` |
| `ibm-plex-mono-latin-600-normal.woff2` | `@fontsource/ibm-plex-mono` | 5.3.2 | `files/ibm-plex-mono-latin-600-normal.woff2` | 15588 | `cecb8f0bc58b996a828bc0a23e2814e4acec33f0f531adf565c0248e242061e1` |

| Licence | From |
|---|---|
| `OFL-bricolage-grotesque.txt` | `LICENSE` of `@fontsource-variable/bricolage-grotesque` 5.3.2 |
| `OFL-ibm-plex-sans.txt` | `LICENSE` of `@fontsource/ibm-plex-sans` 5.3.1 |
| `OFL-ibm-plex-mono.txt` | `LICENSE` of `@fontsource/ibm-plex-mono` 5.3.2 |
