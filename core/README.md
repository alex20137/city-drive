# citydrive core

The driving simulation from `js/city.js` and `js/sim.js` in plain C++20, with no engine code and no dependencies.
Units are metres, seconds and radians; x is east, y is north, headings turn anticlockwise from east.

| File | What is in it |
| --- | --- |
| `include/citydrive/City.h` | the street network: edges, lanes, signals, crossings, routing |
| `include/citydrive/Sim.h` | the running street: learner, traffic, pedestrians, events. Start here |
| `include/citydrive/Lessons.h` | the lesson table |
| `include/citydrive/DetMath.h`, `Json.h` | repeatable maths and the JSON reader |

## Build and test

    cmake -G Ninja -S unreal/core -B <scratch>/build -DCMAKE_BUILD_TYPE=Release
    ninja -C <scratch>/build && ctest --test-dir <scratch>/build

`tests/run_parity.mjs` compares with the JavaScript for any lesson, level, seed and test driver; its first lines list the options.
`parity_node` is the same source with the last bit of sin, cos, tan, atan2 and pow matched to Node on Apple silicon, so it can be
compared bit for bit with the prototype. The normal library computes these the same way on every processor instead.

## People

`Pedestrian::state` says what the legs do (stand, walk) and `stage` where the person is: coming along the pavement, waiting at the kerb,
on the road, or walking away. Only `stage == Cross` counts for priority and for the crossing rules. `speed` is the speed at this moment.
Traffic and people find each other by where a vehicle's planned path meets the line that a person walks (`Sim::meetPath`), not by crossing.

## Inside an Unreal module

- Add `include` and `src` to the module (unity builds are fine) and set `FPSemantics = FPSemanticsMode.Precise;` and `CppStandard = CppStandardVersion.Cpp20;`.
- Unreal is in centimetres, left-handed, with yaw clockwise: `X = 100 x`, `Y = -100 y`, `Yaw = -h * 180 / pi`.
- Load one `City`, keep it alive as long as any `Sim` uses it, call `setControls` and then `advance(DeltaSeconds)` each tick.
- Draw at a higher rate than 60 Hz by interpolating between the last two steps with `stepFraction()`.

## Differences from the prototype

- Memory of stop signs and of people waiting at crossings belongs to the `Sim`, so a second drive in the same city starts clean.
- Law texts, sound and the steering-help blend stay in the interface layer and are not here.
