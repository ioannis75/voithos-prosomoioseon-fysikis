# Physics Simulation and Virtual Lab Assistant

**Use it in English: https://ioannis75.github.io/voithos-prosomoioseon-fysikis/en/** · [From hand to AI: one experiment, six degrees of control](https://ioannis75.github.io/voithos-prosomoioseon-fysikis/en/spectrum/)

An open AI assistant for physics teachers (Greek-language). It co-designs, builds and checks **self-contained HTML simulations**, virtual experiments and worksheets. Teachers need no programming knowledge.

- **Write once, run anywhere.** The assistant lives in one [Agent Skills](https://agentskills.io) file, [`skills/physics-simulation-designer/SKILL.md`](skills/physics-simulation-designer/SKILL.md). `scripts/build.py` packages it for a ChatGPT plugin, Custom GPT/Project, Gemini Gem, claude.ai/Claude Code/Codex/Copilot/Gemini CLI skills, local models (Ollama) and a plain paste-in prompt that works in any chat, including free tiers.
- **Honest platform matrix.** [`docs/PLATFORMS.md`](docs/PLATFORMS.md) states per channel what works, what does not carry over and what is untested.
- **Measured, not guessed.** [`docs/COST.md`](docs/COST.md) and [`evals/pilot/`](evals/pilot/PROTOCOL.md) define how messages, tokens, teacher time and simulation quality are measured: with and without the assistant, same model, crossover design, blind rubric scoring.
- **Licence:** content CC BY 4.0, code MIT. No monetisation.

Authors: Athanasios Velentzas, Ioannis Theodonis, Nikolaos Alexis (School of Applied Mathematical and Physical Sciences, NTUA). Several practices are adapted from [Academic Research Skills](https://github.com/Imbad0202/academic-research-skills).
