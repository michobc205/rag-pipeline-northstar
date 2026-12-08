Calibration set only, top_k=3. margin = weakest supported top-1 score minus strongest unsupported top-1 score.

| Chunking | Title in embedding | Chunks | recall@3 | MRR | required terms found | weakest supported | strongest unsupported | margin |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| paragraph | no | 22 | 1.000 | 0.833 | 1.000 | 0.470 | 0.409 | +0.061 |
| paragraph | yes | 22 | 1.000 | 0.833 | 1.000 | 0.496 | 0.441 | +0.054 |
| window-30-3 | no | 30 | 1.000 | 0.833 | 0.667 | 0.485 | 0.680 | -0.195 |
| window-30-3 | yes | 30 | 1.000 | 0.833 | 0.667 | 0.506 | 0.485 | +0.020 |
| window-18-3 | no | 49 | 1.000 | 0.833 | 0.333 | 0.563 | 0.539 | +0.024 |
| window-18-3 | yes | 49 | 1.000 | 0.833 | 1.000 | 0.575 | 0.539 | +0.036 |
| document | no | 10 | 1.000 | 0.833 | 1.000 | 0.457 | 0.363 | +0.095 |
| document | yes | 10 | 1.000 | 0.833 | 1.000 | 0.474 | 0.382 | +0.092 |
