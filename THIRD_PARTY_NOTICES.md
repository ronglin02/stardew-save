# Third-party notices

This project was designed with reference to
[MouseyPounds/stardew-checkup](https://github.com/MouseyPounds/stardew-checkup).
Its milestone coverage and versioned base-game lists informed the independent
Python data and analysis layers in this repository.

Stardew Checkup is distributed under the following license:

```text
MIT License

Copyright (c) 2017 MouseyPounds

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Stardew Predictor

The browser-only prediction page incorporates the MIT-licensed
[MouseyPounds/stardew-predictor](https://github.com/MouseyPounds/stardew-predictor)
algorithm and assets. The Chinese adaptation is based on the Biligame
`Widget:Predictor`, `MediaWiki:Tools/predictor-preload.js`, and
`MediaWiki:Tools/predictor.js` revisions maintained and translated by sizau.
The vendored Chinese algorithm was retrieved from revision `137672`
(2026-03-27); attribution is retained in the UI.

```text
MIT License

Copyright (c) 2017 MouseyPounds

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

The predictor page also vendors jQuery 3.2.1 (MIT), BigInteger.js
(Unlicense), JS xxHash (MIT), pako 2.1.0 (MIT/Zlib), and the small
`semver-compare` comparison routine (MIT), bundled or adapted by the upstream
application. The integrated revision does not call JavaScript Cookie, so that
otherwise optional upstream dependency is not shipped here.

Stardew Valley names and game content are property of their respective rights
holders. This is an unofficial fan-made developer tool.

## Volcano dungeon predictor

`web/static/vendor/volcano/` contains the WebAssembly engine, generated JavaScript
binding, and game-derived map icons from [trillllian/sdv-volcano](https://github.com/trillllian/sdv-volcano).
The upstream engine is MIT licensed, Copyright (c) 2025 trillian; its full license
is retained at `static/vendor/volcano/LICENSE`.

The browser artifacts were retrieved on 2026-09-10 from
`https://r9.pm/sdv-volcano-predictor/pkg/sdv_volcano.js` and
`https://r9.pm/sdv-volcano-predictor/pkg/sdv_volcano_bg.wasm`.
The source inspected and icon files used are from commit
`c690b87fd5b8bbcaf8793670a8e2c4204450a7c5`.
The generated binding has one local modification: rewrite `src="icons/` to
`src="/static/vendor/volcano/icons/` when setting HTML.
The binary algorithm is unchanged. The original binary checksum is recorded in
`static/vendor/volcano/SHA256SUMS`.

The independent Chinese interface and save adapter follow the controls described
by [Biligame's volcano predictor](https://wiki.biligame.com/stardewvalley/火山地牢预测)
(translated by sizau). No Wiki scripts or remote image requests are required at runtime.

## Crop profits

`web/static/crops/data.js` adapts base-game crop facts from
[Thorinair/Stardew-Profits](https://github.com/Thorinair/Stardew-Profits)
(commit `bc8b72255e6960360415de9736756496971ccdcf`) and the Biligame
`MediaWiki:Tools/profit-crops.js` / `profit-data.js` Chinese adaptation by sizau,
retrieved on 2026-09-10. Growth phases were checked against the corresponding
[official Wiki crop pages](https://stardewvalleywiki.com/Crops), with Chinese Wiki
crop pages used for cross-checking the 1.6 additions. Stardew Profits attributes its data extraction to
[polarstoat/stardew-crop-data](https://github.com/polarstoat/stardew-crop-data).

Stardew Profits is MIT licensed, Copyright (c) 2020 Thorinair. Its full license is
retained at `static/vendor/stardew-profits/LICENSE`.
The calculation and display modules in this project are independent, deterministic
implementations; the upstream D3 chart, global UI state, and simulation code are
not bundled. Calculation assumptions are documented on the page and in
`docs/WEB_TOOLS.md`.

The existing pako dependency is now shared from `static/vendor/pako/pako.min.js`;
its embedded MIT/Zlib license header is unchanged.
