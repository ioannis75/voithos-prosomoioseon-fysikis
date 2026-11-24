# Βοηθός Προσομοιώσεων Φυσικής: Agent Skill (SKILL.md)

Ο φάκελος `physics-simulation-designer/` ακολουθεί το ανοιχτό πρότυπο Agent Skills. Το ίδιο περιεχόμενο, χωρίς αλλαγές, διαβάζεται από πολλές πλατφόρμες. Αλλάζει μόνο το σημείο όπου το τοποθετείτε.

| Πλατφόρμα | Πού μπαίνει |
|---|---|
| claude.ai / Claude Desktop | Ρυθμίσεις → Capabilities: ενεργή η εκτέλεση κώδικα. Μετά Customize → Skills → ανέβασμα του ZIP όπως είναι |
| Claude Code | `~/.claude/skills/physics-simulation-designer/` ή `.claude/skills/…` στο project |
| OpenAI Codex CLI | `~/.codex/skills/physics-simulation-designer/` ή `.agents/skills/…` |
| GitHub Copilot (VS Code / CLI) | `.github/skills/physics-simulation-designer/` στο αποθετήριο |
| Gemini CLI | `~/.gemini/skills/physics-simulation-designer/` |
| Άλλα εργαλεία με υποστήριξη Agent Skills | Στον φάκελο skills που ορίζει το εργαλείο |

Οι διαδρομές αλλάζουν από έκδοση σε έκδοση των εργαλείων· αν κάτι δεν δουλεύει, ελέγξτε την τεκμηρίωση του εργαλείου σας.

Ο βοηθός ενεργοποιείται όταν το αίτημα αφορά προσομοίωση ή εικονικό πείραμα Φυσικής. Μπορείτε και να τον ζητήσετε ρητά με το όνομά του.
