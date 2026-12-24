# City Drive

A driving simulator of real Bucharest, built from open map data, for practising the streets that are hard to drive: confusing lane markings, tight side streets, trams, and other drivers.

Work in progress. Most buildings are still generated placeholders; streets, traffic and the look change every day.

![Strada Radu Beller, in the game](docs/img/beller_2.jpg)
![Drumul Taberei, in the game](docs/img/taberei_2.jpg)

## What is here

| Folder | What it does |
|---|---|
| `core/` | C++ without any engine: traffic, driver behaviour, vehicle physics, rules of the road by country, mistake detection, building generator |
| `tools/` | Turns OpenStreetMap data into a drivable city; makes building parts and road surfaces by code |
| `game/` | Unreal Engine 5.9 project: source and settings, no assets |
| `native/metalfx/` | Upscaler plugin for macOS on Apple's MetalFX (experimental) |
| `data/` | The two test squares and map corrections |

Not here: Unreal Engine itself, built city files, models and textures. The game does not start from this repository alone yet.

## Build and test the core

```
cmake -G Ninja -S core -B build -DCMAKE_BUILD_TYPE=Release
ninja -C build
ctest --test-dir build
```

Tested on macOS with Apple silicon.

## Credits

See [NOTICE.md](NOTICE.md). Built with the help of Claude Code.
