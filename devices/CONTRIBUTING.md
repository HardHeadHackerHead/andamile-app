# Add your treadmill, strap or sensor

**The easy way is in the app:** choose "Help add my device". It records what your device says, shows you everything before anything is sent, and needs no account.

This page is for people who want to write a description by hand.

## What a description is
One small JSON file per device, named after its `id`. It is **data, never code**: how to recognise the device, which standard it speaks, and where the numbers stand in its messages. The app's own tested code does the rest, and its own limits always win.

- `schema.json` lists every entry with its limits. Anything else is refused.
- `horizon-t101.json` is a treadmill with the common Bluetooth standard. `xiaomi-mi-band-4-7.json` describes its own layout.
- Positions count from 0. The number in the message times `scale` gives the `unit`.

## Steps
| `step` | Meaning | Who sets it |
|---|---|---|
| `heard` | Described, nobody has tried it | you |
| `reads` | A recording from a real device agrees with it | you, with a recording |
| `testing`, `works`, `withdrawn` | Control of the belt | only the owner of the project |

Please propose `heard`, or `reads` with at least one recording in `recordings/`.

## Recordings
Make them in the app, with "Save as a file". It takes out addresses, serial numbers and names. **Look through the file yourself before you publish it:** what is in a pull request can be read by everybody, for good. Never write numbers into a recording that you did not read from the screen.

## Check it yourself
Python 3.12 or newer is enough, nothing to install:

```
python devices/check/profiles.py check devices
python devices/check/profiles.py suggest my-recording.json
```

The second one looks for the numbers you typed and proposes a description. The same check runs by itself in your pull request.

## Rules
- Raise `version` with every change.
- Name your sources. Facts from other projects are fine, copied code or files are not.
- By proposing a description or a recording you give it to everybody: [CC0](https://creativecommons.org/publicdomain/zero/1.0/).
- Never try out commands on a treadmill while somebody stands on the belt, and keep the safety key in your hand.
