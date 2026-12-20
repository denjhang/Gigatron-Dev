# Attack 4 Volleyball for Gigatron 128K7

**Preview 1** · [Download volleyball.gt1](https://github.com/denjhang/Gigatron-Dev/releases/download/volleyball-2026.12.21-preview.1/volleyball.gt1) · [Game, illustrated guide and screenshots](https://github.com/denjhang/Gigatron-Dev/releases/download/volleyball-2026.12.21-preview.1/Attack-4-Volleyball-128K7-2026.12.21-preview.1.zip) · [Release notes and checksums](https://github.com/denjhang/Gigatron-Dev/releases/tag/volleyball-2026.12.21-preview.1)

**Attack 4 Volleyball** is a single-player Gigatron port of **Attack Four Volleyball**, originally released in Japan for the **MSX1**. The Gigatron version runs on the standard **128k7s8 ROM** in **Mode 1** and targets **30 updates per second**.

You control the four players in red on the left. The computer controls the team in white on the right. A match lasts **three to five sets** on one court. The first team to win three sets wins the match.

| Title screen | Jump attack in a live match |
| --- | --- |
| ![Gigatron title, English lettering and both teams lined up at the net](games/volleyball/screenshots/title.png) | ![A red attacker jumps to spike as the ball crosses the net](games/volleyball/screenshots/spike.png) |

[Play your first rally](#play-your-first-rally) · [Build and run](#build-and-run) · [Development progress](#development-progress) · [Technical notes and tests](games/volleyball/README.md)

## Play your first rally

**To spike, pass first.** Hold **A** for the first touch, release it, then hold **B** as the next player meets the pass. She jumps automatically. B on the first touch sends an ordinary return.

| 1. Pass with A | 2. Spike with B |
| --- | --- |
| ![Red receiver approaching the yellow brackets with the A light on](games/volleyball/screenshots/demo-pass.png) | ![The front player under the arrow prepares to spike with the B light on](games/volleyball/screenshots/demo-spike.png) |
| Follow the arrow to the receiver and press A when the yellow light comes on. | Follow the arrow to the next player. The cyan light beside B shows when to spike. |

Load `volleyball.gt1` on a compatible 128K7 system or [run the included browser emulator](#build-and-run). Press **Start** at the title (**Page Up** in the browser). You serve first. Try this sequence to score with a spike.

1. **Serve deep.** Hold **Right + Down** and press **A**. Your back player serves toward the near corner of the opposing court. Release the keys and watch the return.
2. **Receive.** Look for the little arrow above a red player. Move her feet to the yellow brackets on the floor. The dark spot under the ball is its moving shadow. The brackets show where to meet it.
3. **Pass.** Hold **A** as the ball drops. The arrow moves to a teammate. Release A and follow the new marker.
4. **Spike.** Get into position, then hold **B** with a direction just before contact. Your attacker jumps automatically. Try **Up + Left** for a short shot toward the far sideline.

| Serve | Receive |
| --- | --- |
| ![The back player holds the ball at the left baseline with the A or B to serve prompt](games/volleyball/screenshots/serve.png) | ![The arrow marks the receiver, with the yellow target at her feet and the shadow to her right](games/volleyball/screenshots/receive.png) |
| The yellow square beside **YOU** shows that your team serves. | Follow the arrow and the floor marker. They appear when your team can play the ball. |

### Controls and aiming

| Gamepad | Browser keyboard | During play |
| --- | --- | --- |
| Start | Page Up | Start a match, pause during service or a rally, resume, or restart after the result |
| D-pad | Arrow keys | Move the selected receiver. At contact, aim the serve or return. |
| A | Delete | Serve, pass to a teammate, or send a third touch across the net |
| B | Insert | Serve, return a first touch directly, or spike after a pass |

**Up** aims toward the top of the screen, **Down** toward the bottom. **Left** drops the ball close to the net and **Right** sends it deep. Combine the two axes to aim at a corner. With no direction held, the shot goes toward the middle with some variation in depth. The same keys move your receiver, so get close to the marker before changing your aim.

A button press stays active for up to five game updates, about a sixth of a second. Holding a button keeps the shot ready. If you hold both buttons, B takes priority. Release the previous button when you want to change shots.

### How the four players work together

Each side starts with a front player, a far-side player, a back player and a near-side player. They share the same movement and reach. Their starting positions determine which balls they can reach first. There are no individual statistics or character upgrades.

| Position | Role |
| --- | --- |
| Front, beside the net | Receives the usual pass and can turn it into a quick attack. |
| Far side, top of the court | Covers the upper lane and takes the pass when the front player made the first touch. |
| Back, near the baseline | Steps out to serve and covers deep shots. |
| Near side, bottom of the court | Covers the lower lane and can start a counterattack with a pass. |

When the ball comes over the net, the game picks the teammate closest to the target by adding horizontal and vertical distances. You control that player until contact. A pass goes to a teammate's starting position. The other players stay where they are until they receive the ball or the next rally starts.

| Setting up the attack | Exhibition at the net |
| --- | --- |
| ![The ball rises from a pass and control switches to the front player](games/volleyball/screenshots/pass.png) | ![An attacker and an opposing front player jump at the net during the exhibition](games/volleyball/screenshots/block.png) |
| Move the new receiver under the pass and press **B**. | The exhibition adds timed block jumps. There is no manual block button. |

### Three touches, three choices

- **B on the first touch** returns the ball immediately. Use it if a teammate is too far away to set up an attack.
- **A → B** passes once and finishes with a spike. A spike reaches the receiving window in about **0.40 seconds**, compared with **0.67 seconds** for an ordinary return. The computer also takes longer to react to a spike.
- **A → A → B** uses all three touches. The third touch always crosses the net. Pressing A on that last touch gives an ordinary return.

The ball must still be high enough to play when it reaches the receiver. A low shot into the net or a ball that falls out of reach ends the rally. Move early along the vertical axis. Your player covers twice as much ground horizontally as vertically in one update.

### Scoring and match progression

This game uses **side-out scoring**. Only the serving team can score. If the receiving team wins, the display reads **SIDE OUT** and the serve changes hands without changing the score. A cheer can therefore mean either a point or a change of serve.

Win a set by reaching **15 points with a two-point lead**. At 14–14, a score of 15–14 keeps the set alive. At 16–14 the set ends. The point counters reset, the winning team serves again, and its **SET** counter increases. Both set totals sit in the lower right, yellow for you and cyan for the CPU. At three sets, press Start to play again from 0–0. The opponent and court stay the same throughout the match.

## Watch the exhibition

Leave the title untouched for **five seconds**. Directional input restarts the countdown. Start, A or B takes you straight into a fresh match from the title or any exhibition rally.

| Rally | Contacts | What to watch for | Result |
| --- | ---: | --- | --- |
| Cross-court attack | 17 | Diagonal exchanges, saves and a deep finish | Left leads 1–0 |
| Quick attack | 7 | A short set and a fast finish near the net | Right wins the serve at 1–0 |
| Back-row counter | 12 | A deep recovery followed by a counterattack | Right ties it at 1–1 |

All eight players take part. The three rallies use planned targets with live movement, contact checks, ball flight and scoring. The block jumps are choreographed and do not deflect the shot. After the third rally the score returns to 0–0 and the first serve repeats on the same court. The scoreboard and controls stay in place until and after you take over.

**Read the six lights in the lower left.** Four dots form a D-pad. White dots show which way the red team moves or aims. The yellow A and cyan B lights show the shot. Gray means released. Watch for the arrow over the selected player and the brackets at her target. The exhibition shows the equivalent inputs for each planned shot. In a match, the same lights show your actual inputs.

## Development progress

**December 21, 2026 · Preview 1** uses the standard `128k7s8` ROM, **Mode 1**, a 160 × 120 playfield and a target of **30 game updates per second**. The screenshots sample one lit VGA scanline from each logical row and enlarge each pixel 4× for readability.

| Winning a point in the exhibition | All 24 player poses |
| --- | --- |
| ![All four red players raise their arms after winning the first exhibition point](games/volleyball/screenshots/cheer.png) | ![Two rows of twelve poses, red above white, from the current sprite data](games/volleyball/screenshots/poses.png) |
| The winners now change poses together. | Each pair shows a serve, stride, return, pass, spike or cheer, from left to right. |

- **Artwork** includes a shaded ball, a separate shadow and two control markers. The port redraws the net, court lines, shoes and faces at Gigatron resolution.
- **Match play** includes serving, receiving, passes, spikes, computer returns, deuce, pause and restart. The current version supports one player. The original option menus and two-player mode remain outside this build.
- **Scene changes and celebrations** keep the court visible through transitions. All 354 sampled celebration refreshes showed complete poses across 21 changes.
- **Controls** stay visible throughout the exhibition and live play. Five consecutive exhibition loops ran at 29.98 updates/s each. A controller test produced 25 passes and 25 spikes.
- **Earlier frame pacing tests** showed an improvement during sustained pursuit. Intervals over 50 ms fell from 1,147 of 9,741 to 34 of 10,129. Three sets averaged 29.92, 29.91 and 29.91 rally updates per second on the emulated game clock. The first segment after restart averaged 29.89.
- **Shot power and sound** depend on how far the ball travels. A deep spike drops faster and sounds louder than a short one. Meeting a fast downward shot also gives the next contact a sharper sound. The game keeps the original sampled referee calls and cheers and adds no background music.

**Browser test.** A visible Chromium tab with audio suspended played 15 exhibition rallies in 144 seconds. The first loop averaged 29.95 game updates/s and the fifth averaged 29.95. The longest gap between court changes was 83.1 ms. See [canvas measurements](games/volleyball/README.md#browser-playback) for all five loops and the earlier three-set test.

The [engineering notes](games/volleyball/README.md) include the WebMSX video and sound comparisons, remaining display artifacts, original MSX routines and reproducible tests. Physical Gigatron hardware and speaker output still need testing.

## Build and run

**Play the release.** Load the [prebuilt GT1](https://github.com/denjhang/Gigatron-Dev/releases/download/volleyball-2026.12.21-preview.1/volleyball.gt1) directly in a compatible emulator. To use the emulator in this repository, save it as `build/volleyball.gt1` and skip to the [browser setup](#browser-setup). You only need the original MSX cartridge to build from source.

### Build from source

You need your own 32 KiB Japanese MSX cartridge dump with SHA-1 `c5f1897c416f62cd58cd6257282e3428155cd698`, GLCC 2.6.37 and a trusted local WebMSX 6.0.8 source tree. The build was tested with Python 3.15 and Node.js 24.

Run these PowerShell commands from the repository root. Adjust the paths to your installation. `GLCC_ROOT` contains `lib/gigatron-lcc/glcc` and `WEBMSX_ROOT` contains `src`.

```powershell
$env:GLCC_ROOT = 'C:/tools/glcc-20251127-2.6.37'
$env:WEBMSX_ROOT = 'C:/tools/WebMSX'
python -I games/volleyball/build.py --rom 'C:/games/Attack Four Volleyball (Japan).rom'
```

The first build captures graphics and audio in WebMSX. Later builds reuse `build/volleyball/webmsx/`. The playable file is **`build/volleyball.gt1`**. You can load it directly in a compatible emulator without the MSX cartridge.

### Browser setup

The included browser emulator also needs the Gigatron system ROM. If you already have `build/emulator/resources/gigatron.rom`, skip the first two commands. Otherwise, use your standard `128k7s8.rom` or follow the [ROM build guide](docs/hardware/rom128k7.md).

```powershell
New-Item -ItemType Directory -Force build/emulator/resources | Out-Null
Copy-Item -LiteralPath 'build/rom/128k7s8.rom' -Destination 'build/emulator/resources/gigatron.rom'
python -I games/volleyball/serve.py
```

[Open the local emulator](http://127.0.0.1:8768/?gt1=volleyball.gt1&watch=1&sd=0) and enable audio when prompted. Keep the server running to reload the GT1 after a rebuild. This URL disables the SD card. The emulator page loads web libraries from a CDN.

[Game logic](games/volleyball/game.c) · [Drawing](games/volleyball/draw.s) · [Sound](games/volleyball/audio.s) · [Development log in Chinese](docs/development-history.md) · [PT3 player](https://github.com/denjhang/Gigatron-Dev/blob/7f60f878934d4bb49d4daa3592fc909144b5ce92/README.md)
