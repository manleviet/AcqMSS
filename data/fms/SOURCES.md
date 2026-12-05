# Provenance of the feature models in `data/fms/`

The paper's evaluation uses five configuration knowledge bases **derived from real-world feature
models published on UVLHub**, the open feature-model data repository:

> Romero-Organvidez, Galindo, Sundermann, Horcas and Benavides.
> *UVLHub: A feature model data repository using UVL and open science principles.*
> Journal of Systems and Software 216 (2024) 112150. <https://doi.org/10.1016/j.jss.2024.112150>

All files are in **UVL** (Universal Variability Language) and are parsed by flamapy's UVL reader.

| file | paper label | features | cross-tree constraints | used in the paper |
|---|---|---|---|---|
| `REAL-FM-7.uvl` | KB_1 | 14 | 2 | yes |
| `fqa.uvl` | KB_2 | 179 | 9 | yes |
| `arcade-game.uvl` | KB_3 | 65 | 34 | yes |
| `REAL-FM-4.uvl` | KB_4 | 291 | 21 | yes |
| `busybox-1.18.0.uvl` | KB_5 | 854 | 67 | yes |
| `ubuntu-12.04.uvl` | KB_6 | 267 | 84 | yes — SoSyM revision (Round 2), see below |
| `decisional.uvl` | KB_7 | 142 | 88 | yes — SoSyM revision (Round 2), see below |
| `ea2468.uvl` | — | 1,408 | 1,281 | no — scalability discussion only |
| `linux-2.6.33.3.uvl` | — | 6,467 | 7,650 | no — scalability discussion only |

Feature and constraint counts are reproduced from `README.md` in this directory; the paper's
`|C_tau|` and `|B|` figures are computed by the pipeline from these files, not transcribed.
The two Round 2 rows are the exception: `README.md` does not list them. Their counts were
measured with `apps/sosym_r2/model_profile.py` on the files themselves.

## KB_6 and KB_7 (added for the SoSyM revision, Round 2)

Both models come from a different collection from KB_1 to KB_5. Their origin is **S.P.L.O.T.**
(Mendonça, Branco, Cowan: *S.P.L.O.T.: software product lines online tools*, OOPSLA Companion
2009, <https://doi.org/10.1145/1639950.1640002>). They were taken in the UVL conversion published
by the **SoftVarE Group feature-model benchmark**
(<https://github.com/SoftVarE-Group/feature-model-benchmark>). The benchmark's metadata for both
(`feature_models/original/<domain>/<system>/Mendonca2009.json`) gives `"Source":
"http://www.splot-research.org/"`, `"OriginalFormat": "SXFM"` and the publication DOI above.

| | KB_6 | KB_7 |
|---|---|---|
| file here | `ubuntu-12.04.uvl` | `decisional.uvl` |
| path in the benchmark | `feature_models/uvl/systems_software/ubuntu/Mendonca2009-1204.uvl` | `feature_models/uvl/finance/decisional/Mendonca2009.uvl` |
| system (benchmark metadata) | Ubuntu, variant 12.04 | DecISIonAL |
| features / `|C_tau|` / `|B|` | 267 / 265 / 10,820 | 142 / 114 / 13,732 |
| sha256 | `786c55c5350fa853860dc2d75d864f85e8a70e38c0110ed9d4df08224081b22e` | `9e6a8ee1c4e1c7e080932f2befbb528f3421ae5ac0375f21b0752b27454a2c54` |
| size | 11,329 bytes | 8,669 bytes |

- **How the files were obtained.** They are copied byte for byte from a local copy of the
  benchmark archive (`SoftVarE-Group-feature-model-benchmark.zip`).
  - The archive is dated 2026-05-15, its file date on this machine.
  - Inside the archive, both entries are dated 2024-06-14.
  - The files were extracted on 2026-12-04 for the step-2 probes and placed here on 2026-12-05,
    with the sha256 checked to be identical.
  - The archive does not record which benchmark commit it was taken from, so this file does not
    name one.
- **Renaming.** The files are renamed because the benchmark's name `Mendonca2009.uvl` is shared
  by seven different models in the benchmark. The content is unchanged.

**Licence.** The benchmark repository distributes its content under the **MIT License**. Its
`LICENSE` file reads, in full:

> MIT License
>
> Copyright (c) 2022 SoftVarE Group
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.

This notice is reproduced here because the licence requires it in every copy. The benchmark does
not state a separate licence for the S.P.L.O.T. models it redistributes, and this file does not
claim one.

## What this file does and does not establish

It records the **collection** the models come from and the state in which they are shipped here. It
does **not** record a per-file retrieval date or a UVLHub record identifier: those were not captured
when the models were added to the repository, and this file will not invent them. A reader who needs
to match a specific file against its UVLHub record should search UVLHub by the file name, which was
preserved unchanged.

`ea2468.uvl` and `linux-2.6.33.3.uvl` are kept because the repository's scalability notes refer to
them. Neither contributes a **result** to any table: no acquisition run completed on either, and the
evaluation config (`apps/conf_conmin/run_conmin_eval_config.toml`) lists exactly the five knowledge
bases above. `ea2468` does contribute its **bias composition** — n, the hierarchical candidates, k
and `|B| = 2,047,362` — as the last row of the paper's bias-composition table, which is the model on
which the study reached its size limit. Those figures are computed from `ea2468.uvl` and
`data/bias-config/ea2468.yaml` by the same pipeline as every other row.

## Licensing

UVLHub content is published under open-science terms; the individual models carry the licences of
their upstream projects (for example, busybox is GPL-licensed software and its feature model
describes that project's configuration space). No model here has been modified beyond the UVL
conversion in which it was published.
