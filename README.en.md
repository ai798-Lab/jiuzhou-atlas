<a name="readme-top"></a>

<div align="center">

<a href="https://ai798lab.com/jiuzhou/"><img src="docs/images/hero.jpg" alt="Jiuzhou Atlas: China's public statistics laid out as a strategy-game map, with real screenshots of the terrain lens, GDP coins over the Yangtze River Delta, and Shenzhen's specialty districts" width="100%"></a>

<h1>Jiuzhou Atlas</h1>
<h3>China's public statistics, laid out as a strategy-game map</h3>

<p>20,997 hexagons of 25 km, 21 lenses, 369 prefecture-level units.<br>Play it in the browser. The code and the cleaned data are open source, so fork it and make your own.</p>

<p><a href="README.md">简体中文</a> · <strong>English</strong></p>

<p><a href="https://ai798lab.com/jiuzhou/"><strong>Play online (ai798 Lab site)</strong></a> · <a href="https://ai798-lab.github.io/jiuzhou-atlas/">Mirror (GitHub Pages)</a> · <a href="https://ai798-lab.github.io/jiuzhou-atlas/trailer/">Web trailer</a> · <a href="#gallery">Gallery</a> · <a href="docs/数据校对报告.md">Data review (Chinese)</a> · <a href="https://github.com/ai798-Lab/jiuzhou-atlas/issues/new/choose">Feedback</a></p>

[![Deploy to GitHub Pages](https://github.com/ai798-Lab/jiuzhou-atlas/actions/workflows/pages.yml/badge.svg)](https://github.com/ai798-Lab/jiuzhou-atlas/actions/workflows/pages.yml)
[![Code license MIT](https://img.shields.io/badge/code%20license-MIT-c9a45c)](LICENSE)
[![Static site](https://img.shields.io/badge/web-static%2C%20no%20install-3b3324)](#run-locally)
[![Data year 2025](https://img.shields.io/badge/statistics-2025-3b3324)](data/sources/)

</div>

> The web app's interface, data labels and trailer are in Chinese only. This page translates the project documentation.

## 30-second trailer

https://github.com/user-attachments/assets/a5dbbdcb-c8e6-4269-a9a7-744e920bf311

<sub>The trailer has music, so turn the sound on. The web version (seekable, `?t=seconds` jumps to a moment): <a href="https://ai798lab.com/jiuzhou/trailer/">ai798 Lab site</a> · <a href="https://ai798-lab.github.io/jiuzhou-atlas/trailer/">mirror</a>.</sub>

<details>
<summary>Contents</summary>

- [What you can do with it](#what-you-can-do-with-it)
- [Gallery](#gallery)
- [Run locally](#run-locally)
- [What's in the repository](#whats-in-the-repository)
- [Rebuild the data](#rebuild-the-data)
- [Remix and contribute](#remix-and-contribute)
- [Data, assets and licenses](#data-assets-and-licenses)
- [About the map](#about-the-map)
- [Changelog](#changelog)

</details>

## What you can do with it

- **Read the country like a strategy game**: terrain, population density, GDP density, GDP per capita, the three economic sectors, urbanization, income, universities, transport, energy, wonders, city clusters and specialty districts. 21 lenses, one click each.
- **Open a city panel**: population, GDP, industry mix, universities and specialty districts, with sources in the data notes. Missing figures are marked as missing instead of being filled in.
- **Ask the advisors, open the explorer**: 9 advisors (economy, population, industry, transport, energy, education, culture and tourism, ecology, city clusters) give rankings and highlights. The explorer ranks any metric or plots two metrics against each other.
- **Use it as material**: screenshots and recordings work for geography or history lessons and for content. Read [About the map](#about-the-map) before publishing a full national map.
- **Remix it**: plain JavaScript and Canvas 2D, no build step. `docs/数据契约.md` describes the data format; adding a lens means editing one config.

Inspired by Andrej Karpathy's USA Civ. ai798 Lab built this version with Claude Code (Opus 5.5, multi-agent orchestration): 3 hours 51 minutes from start to finish, 27 agents across 4 rounds, about 11,900 lines of code. The second version added the game-style key visual and interface, and a cross-check with Codex fixed 26 data issues, listed in the [data review](docs/数据校对报告.md) (Chinese).

## Gallery

[![Jiuzhou Atlas title screen: gilded title lettering over mountains, a river and hexagonal fields](docs/images/gallery/01-intro.jpg)](docs/images/gallery/01-intro.jpg)

Every image below is a real 1600×900 screenshot of the web app. Click for the original.

<details>
<summary>Show 8 screenshots</summary>

| | |
|---|---|
| [![Terrain lens: the whole country in hexagonal terrain](docs/images/gallery/02-terrain.jpg)](docs/images/gallery/02-terrain.jpg)<br>**Terrain**: plains, mountains, desert, forest and ice at a glance | [![GDP density lens: bright east, dark west](docs/images/gallery/03-gdp-density.jpg)](docs/images/gallery/03-gdp-density.jpg)<br>**GDP density**: economic output allocated to each hexagon |
| [![Yangtze River Delta close-up with GDP coin labels on each city](docs/images/gallery/04-yangtze-delta.jpg)](docs/images/gallery/04-yangtze-delta.jpg)<br>**Yangtze River Delta**: zoom in and cities show GDP coin labels | [![Shenzhen city panel: population, GDP, industry mix and specialty districts](docs/images/gallery/05-city-panel.jpg)](docs/images/gallery/05-city-panel.jpg)<br>**City panel**: Shenzhen's indicators, industry mix and specialty districts |
| [![Advisor panel: economy and population rankings](docs/images/gallery/06-advisors.jpg)](docs/images/gallery/06-advisors.jpg)<br>**Advisors**: rankings and highlights in 9 areas | [![Explorer: prefecture GDP ranking and a two-metric scatter plot](docs/images/gallery/07-explorer.jpg)](docs/images/gallery/07-explorer.jpg)<br>**Explorer**: rank any metric, plot any two |
| [![Wonders lens: World Heritage sites, mega projects, national parks and 5A scenic areas](docs/images/gallery/08-wonders.jpg)](docs/images/gallery/08-wonders.jpg)<br>**Wonders**: 122 in total, from World Heritage sites, mega projects, national parks and 5A scenic areas | [![Trailer frame: hexagonal mountain and forest textures, with the South China Sea islands inset](docs/images/gallery/09-trailer.jpg)](docs/images/gallery/09-trailer.jpg)<br>**Trailer**: 30 seconds, rendered live from the same data |

</details>

## Run locally

The web app is fully static and needs no dependencies:

```bash
cd web && python3 -m http.server 8000
```

Then open http://localhost:8000 and the trailer at http://localhost:8000/trailer/ . Double-clicking `index.html` won't work because browsers block local pages from reading data files.

## What's in the repository

| Path | Contents |
|---|---|
| `web/` | The web app (plain JS + Canvas 2D); `web/data/` holds the built hexagon data, about 2.3 MB |
| `web/assets/` | Title-screen key visual, loop videos, logo, font subsets and background music |
| `web/trailer/` | The 30-second trailer; `?t=seconds` jumps to a moment, `export.py` renders it frame by frame |
| `scripts/` | Python scripts to download, clean, grid and verify the data |
| `data/clean/` | Cleaned economy, facility and wonder tables |
| `data/sources/` | Source, year and definition for every dataset |
| `data/grid_report.md` | Results of the 21 gridding checks |
| `docs/数据契约.md` | Data format read by the web app; start here to swap in your own data |
| `docs/数据校对报告.md` | Second-version data review: what changed, known limits, open issues |

## Rebuild the data

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Raw boundary, elevation and land-cover data (about 4.2 GB) are not in the repository; the scripts download them from the original sources. Script names are prefixed by module: `geo_` geography, `econ_` population and economy, `facilities_` facilities, `wonders_` wonders, `grid_` gridding. The entry point is `scripts/build_grid.py` and verification is `scripts/_verify_grid.py`. Run scripts with `python -I`.

## Remix and contribute

Jiuzhou Atlas is still far from a really playable strategy game, and the data surely has errors nobody has caught yet. Directions we'd love help with:

- **A different dynasty**: prefectures, capitals, population and trade routes of a historical period (historical maps follow the same mapping rules and need sourced boundaries)
- **Your own city or province**: shrink hexagons to 5 km and use county-level data
- **Wonder artwork**: illustrations, interactive pieces or 3D models
- **More dimensions**: with public data and a source, a new lens is one config change
- **Toward a real game**: turns, resources, building
- **Teaching**: teachers can use it as-is for geography and history lessons

Found a data error? Open an issue with the [data error](https://github.com/ai798-Lab/jiuzhou-atlas/issues/new?template=data-error.yml) form and include an official source link. Use [web bug](https://github.com/ai798-Lab/jiuzhou-atlas/issues/new?template=bug.yml) when something breaks, and [idea or remix](https://github.com/ai798-Lab/jiuzhou-atlas/issues/new?template=idea.yml) for proposals. Pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). The web app footer also links to feedback.

## Data, assets and licenses

- Code: [MIT license](LICENSE).
- Data follows each source's terms; see `data/sources/` for details:
  - Population and GDP: National Bureau of Statistics and provincial and city statistical bulletins.
  - Boundaries: DataV.GeoAtlas (data from the Amap open platform).
  - Elevation: CGIAR-CSI SRTM, **non-commercial use only**; the web app ships only per-hexagon aggregates.
  - Land cover: GLAD; rivers and lakes: Natural Earth.
  - Facilities and wonders: public lists from the civil aviation, transport, education and culture authorities, UNESCO and company websites.
- Fonts: subsets of Source Han Serif (SIL Open Font License 1.1); `web/trailer/make_font.py` regenerates them for new text.
- The key visual, title lettering, title-screen loop video and music (`web/assets/audio/bgm.mp3`, `web/trailer/trailer_audio.mp3`) were generated with Jimeng for this project. If your remix is commercial, check that platform's terms yourself. Interface sound effects are synthesized live with Web Audio and include no audio files.
- The README hero and social preview layouts live in `docs/images/src/`; screenshots come from the running web app.
- Known gaps: some cities lack resident population or GDP; their panels say so and the hexagons use a provincial residual estimate. 121 5A scenic areas sit at their county centers. The full list is in `docs/数据校对报告.md`.

## About the map

Boundaries here are for data visualization only. This is **not a standard map** and has no map review number. The South China Sea islands inset is always shown, and Taiwan Province, Hong Kong and Macao are provincial-level units. If you publish a full national map from a remix, switch to a basemap with an official review number, such as the Ministry of Natural Resources standard map or Tianditu, and submit it for review as required.

## Changelog

- 2026-11-30 Data fix: the Guandi hydropower station was registered twice and now counts once (Liangshan 40,712 MW, national large-plant total 1,306.5 GW); the transport lens states that the airport list follows the Civil Aviation Administration's 2025 list, assigned to cities by name.
- 2026-11-30 Repository homepage: hero image, inline trailer, real-screenshot gallery, English README, feedback forms.
- 2026-11-29 Version 3: orchestral music (looping web background music, trailer score and effects), sounds for buttons, panels and lens switches, and a music and sound toggle on the top bar and title screen (on by default, remembered).
- 2026-11-29 Version 2: title-screen key visual and loop, game-style interface (gilded logo, Source Han Serif, subtle motion), GitHub and feedback links, trailer v3; data review fixed 26 issues (universities now follow the Ministry of Education's 2,952 regular institutions, energy definitions explained, Dalian's year corrected, hover no longer shows a neighboring city's numbers, and more).
- 2026-11-28 First public release.

---

<div align="center">

By ai798 Lab · [Back to top ↑](#readme-top)

</div>
