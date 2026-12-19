# ROOM: marketing renders and videos

All of ROOM's product imagery: photoreal "hardware" renders of the plugin, cinematic close-ups, abstract card/box art, and 5-second product video clips. Everything was made in Higgsfield, with local Python/ffmpeg post-processing.

The final video download is in [`../ROOM_Videos_Final/`](../ROOM_Videos_Final/) (13 approved clips plus 2 flagged for retake).

## Folder map

| Folder | What's in it |
|---|---|
| `00_Source/` | `room_ui_reference.png`, the plugin UI screenshot every render is built from. Also the room-screen crop and the wordmark used as prompt references. `feedback/` holds the review notes and screenshots from the approval rounds. |
| `01_Studio/` | Four hero stills on pure black: three-quarter hero (**the master reference**), hero angle 2, front (4:3), top-down. |
| `02_Cinematic/` | 11 shallow-depth-of-field close-ups, in `full_res/` and `1920x1080/`. |
| `03_Abstract/` | Room cards and wireframe box as physical objects: A hero card, B ring, D card edge macro, I box alone. |
| `04_Video/` | Final processed clips (`*_final.mp4`) and `SHOT_LIST.md`. Approved clip 01 (v7b) and 02 are in `../ROOM_Videos_Final/01_Approved/`. Raw Kling downloads and the clip 01 test versions are not kept in git; re-download them from Higgsfield using the job IDs below. |
| `05_Sharp_Plates/` | All-in-focus plates and built end frames used for the video tests. |
| `06_Lower_Third/` | Product lower third: the 3D room box pops up and drifts, then "room" and PRODBYEVILLE.COM wipe in, with grain, halation and gate weave. Only the hold still is committed; render the videos with `python3 tools/lower_third.py` (about 5 min). |
| `07_Avatar/` | Instagram avatar: the (e) logo standing in a straight-on room (the ROOM mark's proportions), with the same glow and lighter grain. `avatar_check.png` shows it in circle crops at Instagram sizes. Rebuild with `python3 tools/avatar.py 00_Source/eville_logo_white.png`. |
| `08_Announcement/` | Text-free Instagram post backgrounds: the empty straight-on room with a crimson back wall, glow and grain. `announce_4x5.png` (1080x1350 feed) and `announce_3x4.png` (1080x1440 grid). Rebuild with `python3 tools/announce.py`. |
| `09_BF_Stories/` | Black Friday Instagram Stories (1080x1920), grainy style: BF40 40% off, the Refund Drop (3 orders refunded), Build a Bundle tiers. Copy taken from the live Shopify discounts and Omnisend BF emails. Rebuild with `python3 tools/stories.py`. |
| `11_Lacuna_Lower_Third/` | Lacuna (analog lab bank) lower third in the cover's cold blue X-ray look: CRT cover reveal, typed mono label, flickering title, 154 SOUNDS pill, PRODBYEVILLE.COM. Rebuild with `python3 tools/lacuna_lower_third.py`. |
| `12_Subscribe/` | Subscribe-to-Eville lower third: profile photo with a red ring, Eville bar, SUBSCRIBE button clicked by a cursor, SUBSCRIBED + bell. Rebuild with `python3 tools/subscribe.py`. |
| `13_Warp_Lower_Third/` | WARP "free until Dec 20" lower third: logo pop, wordmark warps into a countdown panel (DAYS/HRS/MIN/SEC cards) that rolls 07:00:00:00 to 06:23:59:59. Rebuild with `python3 tools/warp_lower_third.py`. |
| `14_Warp_Get_Now/` | WARP "GET WARP NOW" lower third, faux-3D: icon flips in as a lime coin, lime slab hinges down, module cards fan up behind it, PRODBYEVILLE.COM tab slides out. Transparent. Rebuild with `python3 tools/warp_get_now.py`. |
| `15_Art_Of_Texture_Titles/` | The Art of Texture chapter title reveals: lime number, distressed off-white title, rule, THE ART OF TEXTURE. Transparent. Rebuild with `python3 tools/aot_titles.py N` (or `--all`). |
| `tools/` | Scripts (see below). |

## Brand and look (keep consistent)

- **Device:** matte near-black powder-coat slab with softly rounded edges and no screws. Raised black control cards, one raised warm off-white L-shaped cream plate, and black knurled knobs with a white dot and red value arc. Flush glass screens.
- **Room screen:** a crimson-to-black gradient with a thin white wireframe box and a red hatched floor. The six cards are BASEMENT SHOW (red), BELL LOFT (salmon), CLAP HALL (magenta with a red outline, the selected card), AFTER HOURS (hot pink), BACK CHAMBER and BACK ALLEY (dusty rose). Labels sit below the cards.
- **Type:** thin, wide-tracked geometric caps (Satoshi). The logo is the chunky lowercase "room" wordmark from `plugin/Design/brand/wordmark/`.
- **Light:** one key light from the left, shadows falling right, deep blacks.

## Stills pipeline

1. **Model:** Nano Banana Pro at 2K, 2 credits per image. Prompts reference `00_Source/room_ui_reference.png` plus the Hero 1 master.
2. **New camera angles:** GPT Image 2.6 at high quality (2.75 credits). It holds a requested camera while copying the layout. Nano Banana tends to copy the reference's framing.
3. **Text fixes:** the AI often misspells small labels (2.5.5, SYVC, DELL LOFT and so on). These are fixed by hand with the scripts in `tools/still_retouch/`, which redraw glyphs in Satoshi and repaint knob dots. That costs nothing, unlike a re-render.

**Lessons:**
- Attaching the Hero 1 image makes the model copy its camera. Leave it out when you need a new angle, or use GPT Image 2.6.
- The "only references" approach (a screen crop with no module) works for the abstract card/box shots.

## Video pipeline (final recipe)

1. **First frame:** the approved still, by its Higgsfield job ID.
2. **Model:** Kling 3.0 Pro, `sound: off`, 5 s, 8.75 credits.
3. **Prompt:** keep the product static and describe one slow, eased, motion-control move: a push past a foreground element, a pedestal rise over an edge, a truck along a bar, or a small orbit. The moves are modelled on slow-glide product reference films. The prompt also says "Real camera move, not a zoom" and asks for very shallow depth of field.
4. **`tools/dof_pass.py`:** adds a time-varying depth-of-field focus pull on top of Kling's output, with one config per clip in `tools/configs/`.
5. **Conform:** 1920x1080, 24 fps, 120 frames, no audio track. `tools/process_clip.sh` does download, conform, blur pass and check strip in one step.

**Lessons from the video tests (clip 01, v1–v7):**
- **Drifting text:** starting from a blurred still makes the model invent text when the focus lands on blurred areas.
- **No blur:** starting from an all-sharp clean plate loses the depth-of-field look.
- **No camera movement:** a last frame with the same framing as the first frame kills camera motion.
- **A zoom instead of a move:** a cropped last frame produces a zoom, not a camera move.
- **Invented hardware:** large orbits make the model invent hardware (shot 12) or change screen content (shot 11).
- **What worked:** the first frame plus a gentle prompted move plus the post blur pass. That's what shots 02–I use.
- **`tools/animate_plate.py`:** a fully local 2.5D animator. It's stable but looks flat; kept for reference.

## Shot list

See [`04_Video/SHOT_LIST.md`](04_Video/SHOT_LIST.md).

## Higgsfield job IDs (for re-rendering)

| Asset | Job |
|---|---|
| UI reference (uploaded media) | `dee339cd-62c7-443c-a7ce-5fdbfe6a7129` |
| Hero 1 master (uploaded, final) | `08cf9bbb-5d71-46c9-baa5-51c4fdd9fb05` |
| Cinematic 01 knob row | `f534936f-9323-4b65-8beb-b9891f181208` |
| Cinematic 02 TONE knob | `4f9954b4-e10e-4919-9998-8b2ff2ba58f1` |
| Cinematic 04 wireframe box | `59fd5ef7-d400-4662-b062-446c10f9d44e` |
| Cinematic 05 cream panel edge | `7b18872e-0994-404d-9b4f-1f0e36c2353b` |
| Cinematic 06 D R N LEDs | `a2be881b-87cc-4db5-9674-6d479ef4e558` |
| Cinematic 07 NOISE screen | `99b2b72f-36e6-4c56-b017-66f952b6e6a3` |
| Cinematic 08 top bar | `aa5741e0-215a-4693-946e-17fb9a320ce4` |
| Cinematic 09 small controls | `97472113-6e83-46a5-8d35-8727e72ad5b2` |
| Cinematic 10 STOP button | `de4120f4-4833-42a7-a1ef-311d3bb14c9b` |
| Cinematic 11 side profile | `b99edf7b-5a9e-4e23-b592-1af452bfe9cf` |
| Cinematic 12 wide hero (GPT 2.6) | `6d396208-42ec-485c-899b-1b3089238458` |
| Abstract A / B / D / I | `326acbb9-1ffe-4c45-9ae9-fccfd6ea70e5` / `4b495103-c6a8-49d3-9c12-a6a2db3b9916` / `c619f0a8-0b70-4fbc-9936-d07c6d1a90f3` / `4497c316-6e34-428c-b91f-61c0806901af` |

**Video job IDs (Kling 3.0 Pro, final takes):**

| Clip | Job |
|---|---|
| 01 knob row (v7b) | `f248fae7-d4b9-4eb1-8032-415c8eaa79fb` |
| 02 TONE knob | `f1a98a99-7789-48e8-be19-9867161cdd34` |
| 04 wireframe box | `d192d501-2a2d-40b4-b5a7-c6bf88dea950` |
| 05 cream panel edge | `a74fc521-3e84-459b-9808-7b20db740478` |
| 06 D R N LEDs | `1e5ffce4-dcac-4f2f-bf9a-321b09eb4834` |
| 07 NOISE screen | `7464c514-c390-465b-b5c6-c2771a210a0e` |
| 08 top bar | `ca3021c4-a85b-432f-8de7-0363f5756d30` |
| 09 small controls | `94db8308-ff82-4577-9880-88e6e1800a74` |
| 10 STOP button | `eb66cba1-0d39-404c-9d79-14cd1d63da50` |
| 11 side profile (retake needed) | `c563da31-20c7-4c5b-b6d5-e5e5267f2c6c` |
| 12 wide hero (retake needed) | `2804086d-fc77-4f1b-8c0f-d5bd67607618` |
| A hero card | `1e91e10c-b3be-4acf-a76e-8b78ba613c91` |
| B ring | `49ba81c5-a3f6-4930-be5c-493ecd00924a` |
| D card edge macro | `4642ae62-cf02-44bc-b4c3-f4aa2947928c` |
| I box alone | `e5780846-7565-4e45-81c1-a9085d9ae29a` |

## Open items

- **Video 11 (side profile):** retake, because the NOISE waveform changes mid-clip.
- **Video 12 (wide hero):** retake, because the orbit invents cables and ports. Use a smaller move, or a last frame locked to a warped copy of the render.
- **Cinematic still 12:** add the red outline on the CLAP HALL card.

**Not in the repo:**
- Draft and rejected renders (`plugin/Design/renders/`, gitignored, about 220 MB).
- The stills and video download zips (the folders themselves are committed).
- Raw Kling downloads and the clip 01 test versions (re-download them via the job IDs above).
- Third-party reference videos.
