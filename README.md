# Trailhead

Run real and ancient places on your own treadmill: Rome in the year 320, the Great Wall, trails in Florida. Free, for Windows, and it works without internet.

**[Look at the website](https://hardheadhackerhead.github.io/trailhead-app/)**

**The first test version is coming soon.** When it is here, you find it under [Releases](https://github.com/HardHeadHackerHead/trailhead-app/releases).

![A runner on the paved street into the Forum of ancient Rome](site/pictures/share.jpg)

## What is here

| Folder | What it is |
|---|---|
| [Releases](https://github.com/HardHeadHackerHead/trailhead-app/releases) | The finished game to download |
| `devices/` | Descriptions of treadmills, heart rate straps and sensors that people add together. Plain data, free for everyone |
| `site/` | The website, made from `pages/` |

## How to help

- **You own a treadmill, a strap or a sensor?** [Tell us which one](https://github.com/HardHeadHackerHead/trailhead-app/issues/new?template=device.yml).
- **Something does not work?** [Report it](https://github.com/HardHeadHackerHead/trailhead-app/issues/new?template=problem.yml).
- **The belt did something it should not?** Use its own buttons from now on and [tell us at once](https://github.com/HardHeadHackerHead/trailhead-app/issues/new?template=belt.yml).

## Changing the website

Edit `pages/`, then run `node build.mjs`. It builds `site/` and checks links, pictures and descriptions in a few seconds. The name of the game is in `name.json` and nowhere else. “Trailhead” is a working title and will change.
