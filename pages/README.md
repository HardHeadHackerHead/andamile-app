# {{name}}

Run real and ancient places on your own treadmill: Rome in the year 320, the Great Wall, trails in Florida. Free, for Windows, and it works without internet.

**[Look at the website]({{site}})**

**The first test version is coming soon.** When it is here, you find it under [Releases]({{repo}}/releases).

![A runner on the paved street into the Forum of ancient Rome](site/pictures/share.jpg)

## What is here

| Folder | What it is |
|---|---|
| [Releases]({{repo}}/releases) | The finished game to download |
| `devices/` | Descriptions of treadmills, heart rate straps and sensors that people add together. Plain data, free for everyone |
| `site/` | The website, made from `pages/` |

## How to help

- **You own a treadmill, a strap or a sensor?** [Tell us which one]({{site}}feedback.html#device).
- **Something does not work?** [Report it]({{site}}feedback.html#problem).
- **The belt did something it should not?** Use its own buttons from now on and [tell us at once]({{site}}feedback.html#belt).

## Changing the website

Edit `pages/`, then run `node build.mjs`. It builds `site/` and checks links, pictures and descriptions in a few seconds. The name of the game is in `name.json` and nowhere else. {{working}}
