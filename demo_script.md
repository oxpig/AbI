# AbI demo — shooting script

Two deliverables from one recording session:

- **`demo.gif`** — 25 s, silent, loops, sits at the top of the README.
- **`demo.mp4`** — 2–3 min, linked under it.

The subject is the **Omalizumab parental** — the murine precursor, not the
marketed humanized antibody. It is the right choice because it genuinely needs
humanizing, so the tools have something to find. It is also the case the
campaign records cover, so every number on screen can be checked against
`research:data/ranking_by_agent/omalizumab_ranking_2026-09-03.md`.

## Before you record

| | |
|---|---|
| Window | 1280 × 720, fixed. Do not resize mid-take. |
| Cursor | visible |
| Theme | whichever you normally use — just don't switch mid-take |
| Font | bump the app's font one step; 720p eats small text |
| Recorder | Linux `Ctrl+Alt+Shift+R`, or OBS · Mac `Cmd+Shift+5` |
| Output | one file per take, named `take1.mkv` … `take5.mkv` |

**Install the plugin fresh before take 1** and let `/abi:setup` finish — you
are not filming the install, only a few seconds of it (take 5). A half-built
environment will fail mid-demo.

**Clear the chat before each take.** A visible scrollback of earlier attempts
is the thing that makes a demo look staged.

Do not rehearse the answers out loud and do not retype a reply AbI gave. If a
run returns something unexpected, keep it — it is a measurement, and the
screenshot is more convincing for not being tidy.

## The sequences

Heavy:

```
DVQLQESGPGLVKPSQSLSLACSVTGYSITSGYSWNWIRQFPGNKLEWMGSITYDGSSNYNPSLKNRISVTRDTSQNQFFLKLNSATAEDTATYYCARGSHYFGHWHFAVWGAGTTVTVSS
```

Light:

```
DIQLTQSPASLAVSLGQRATISCKASQSVDYDGDSYMNWYQQKPGQPPILLIYAASYLGSEIPARFSGSGSGTDFTLNIHPVEEEDAATFYCQQSHEDPYTFGAGTKLEIK
```

Keep both in a scratch file and paste them. Typing them is 230 keystrokes of
nothing.

---

## Take 1 — the ask and the approval  (target 12 s in the cut)

Paste both sequences and type exactly:

> Is this an antibody? How human is it?

Let it run to the end. What should appear, in order:

1. a short plan,
2. the approval box,
3. you click **Approve**,
4. ANARCI, then Humatch,
5. the answer: murine, the CDRs, and a humanness score.

**The approval box is the point of this take.** It is the difference between
AbI and a chat window, so hold on it for a beat before clicking rather than
clicking the instant it appears.

If AbI answers from the sequence without running anything, stop — that is the
bug `ab-conduct` exists to prevent, and it means the plugin did not load.
Restart the app and start again.

## Take 2 — the work  (target 6 s in the cut, sped up 8×)

Type:

> Humanize it and check developability.

Let the whole thing run. This take exists for the tool names going past —
Humatch, TAP, ABodyBuilder2 — and for the phase checkpoint between
humanization and developability. It gets compressed hard, so length does not
matter; completeness does.

Expect the parental to come back **SFvCSP-amber** on TAP. If it does, say yes
when AbI offers to look at it — that is the hand-off into take 4.

## Take 3 — the candidate report  (target 10 s in the cut)

When AbI offers the report at the end, take the **candidate report**. Then,
slowly, in this order:

1. let the page open,
2. drag once to rotate the structure — one smooth drag, not a wiggle,
3. switch the colour select to **heavy / light chain**,
4. click a substitution in the alignment, wait for the label,
5. click one more.

One second of stillness between actions. Everything here reads as fast motion
at 12 fps otherwise.

## Take 4 — the TAP patch map  (the MP4 only)

Render the patch map over the whole batch, not one antibody:

1. the comparison table — scroll it once so all the rows pass,
2. click the row that is flagged, so the page switches to it,
3. the flag rails: stop on the amber one,
4. toggle **Surface** off and on,
5. click a residue in the sequence under the structure,
6. read the line it writes — chain, position, CDR or framework, charge, which
   patch,
7. click the same letter again to clear it.

This is the take that answers "why is this flag amber". Give it room.

## Take 5 — the install  (the MP4 only, 10 s in the cut)

Three commands, one at a time:

```
/plugin marketplace add oxpig/AbI
```

```
/plugin install abi@oxpig
```

```
/abi:setup
```

Record the first ten seconds of `/abi:setup` and then **stop the recording**.
Separately, record the last twenty seconds of a setup that has finished — the
capability matrix. The cut joins the two with a caption; nobody watches a
progress bar for fifteen minutes.

---

## The cut

### `demo.gif` — 25 s

| s | from | what | caption |
|---|---|---|---|
| 0–4 | take 1 | the paste and the question | — |
| 4–8 | take 1 | the plan and the approval box | `AbI plans first, and asks` |
| 8–14 | take 2 | tools running, 8× | `ANARCI · Humatch · TAP · ABodyBuilder2` |
| 14–25 | take 3 | the report: rotate, chain colours, click a residue | `every number measured, not guessed` |

No install, no terminal, no file paths. Someone who has never heard of AbI
should be able to say what it does from these 25 seconds.

### `demo.mp4` — 2–3 min

Takes 5, 1, 2, 3, 4 in that order. Captions can be longer. End on the patch
map with the amber flag explained, not on a logo.

## What not to film

- the setup download in real time
- a terminal, unless the whole video is the CLI route
- anything with a path containing your username
- a candidate you have not actually run — if a number is on screen, it came
  out of a tool

---

## Handing the raw files over

Drop the takes anywhere under `/scratch/fast/ziv/` and say where. ffmpeg 7.1.4
is on this machine, so the trimming, the speed-ups, the captions and the
two-pass GIF palette all run here — you do not need a video editor.

I will give back `demo.gif` under 4 MB and `demo.mp4`.

## Publishing

**Neither file goes into the repository.** `main` is 1.38 MB and every install
downloads all of it; a GIF would be several times the whole plugin.

Drag the file into the GitHub README editor instead. GitHub uploads it to its
own CDN and leaves a link in the Markdown — the bytes never enter git. Put the
GIF directly under the title, and the MP4 as a link beneath it.
