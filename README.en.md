# Pongfi Skills

![Pongfi comic banner](docs/banner.jpg)

[中文](README.md) · [Website](https://pongfi.pongfi.workers.dev/en/) · [Changelog](CHANGELOG.md)

Twelve agent skills by Pongfi for people who make videos or run a small project on their own. The skills talk to you in Chinese and are built for Chinese content.

**Free for personal, noncommercial use. No commercial use without written permission.**

| Skill | What it does |
|---|---|
| [Voiceover Misread Check](skills/voiceover-misread-check/) | Compare a script with a transcript and list the lines to re-record. |
| [Natural AI Voiceover](skills/pongfi-voiceover-natural/) | Adjust stress, pace and pauses of an existing Chinese AI voiceover. |
| [Topic Multiple Rank](skills/topic-multiple-rank/) | Rank peers’ videos by likes against each creator’s own baseline. |
| [Post Copy Fit](skills/post-copy-fit/) | Check titles and captions against each platform’s length limits. |
| [AI Mention Check](skills/ai-mention-check/) | Count how often AI assistants mention your brand and your peers. |
| [AI Tone Check](skills/pongfi-ai-tone-check/) | Find sentences in Chinese copy that sound machine-written. |
| [GEO Content Check](skills/pongfi-geo-content-check/) | Check whether a shop introduction states the facts AI assistants use. |
| [Viral Script Teardown](skills/pongfi-viral-script-teardown/) | Break down the hook, structure and pace of a short-video script. |
| [Meeting To-Do Extractor](skills/pongfi-meeting-todo/) | Turn meeting notes into who does what by when. |
| [Contract Red-Flag Scan](skills/pongfi-contract-scan/) | Spot common traps in everyday Chinese contracts. Not legal advice. |
| [Personal Bill Summary by Category](skills/pongfi-bill-summary/) | Total one exported payment-app bill by category. |
| [Social Content & Competitor Research](skills/pongfi-research/) | Research trends, competitors and comments across social platforms. |

## Hear the difference

[![The same passage three ways: my real voice, the raw AI voice, and the AI voice after tuning](docs/voice-demo/cover.jpg)](https://pongfi.pongfi.workers.dev/skills/pongfi-voiceover-natural#listen)

The same passage in my own voice, in a raw AI clone, and after `pongfi-voiceover-natural`. Click to listen on the website.

## Install

```bash
npx -y skills@latest add PongFi/Pongfi-Skills --skill voiceover-misread-check
```

You need [Node.js](https://nodejs.org) 22.20 or newer. Replace the last word with the folder name of the skill you want. You can also copy a folder from `skills/` into the place where your AI tool keeps its skills.

Most skills need only Python 3.9 or newer and work offline. `pongfi-voiceover-natural` also needs `numpy`, `ffmpeg` and a transcription tool. `pongfi-research` uses TikHub, an independent paid service, with your own API key.

## License

Copyright (c) 2026 Pongfi. From 2.0.0 on, everything here is source-available under the [PolyForm Noncommercial License 1.0.0](LICENSE). Keep the author, the repository link and the license when you share a copy or a changed version. The Pongfi name, avatar, comic character and voice samples are not licensed.

Versions up to 1.3.0 were released under MIT, and copies obtained under MIT stay under MIT.

For commercial use, write to pongfi.ai@gmail.com.

> Required Notice: Copyright (c) 2026 Pongfi (https://github.com/PongFi/Pongfi-Skills)
