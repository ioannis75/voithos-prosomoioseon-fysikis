# Physics Simulation Assistant: Agent Skill (SKILL.md)

Βοηθός Προσομοιώσεων Φυσικής.

Ο φάκελος `physics-simulation-assistant/` ακολουθεί το ανοιχτό πρότυπο Agent Skills. Το ίδιο περιεχόμενο, χωρίς αλλαγές, διαβάζεται από πολλές πλατφόρμες. Αλλάζει μόνο το σημείο όπου το τοποθετείτε.

| Πλατφόρμα | Πού μπαίνει |
|---|---|
| claude.ai / Claude Desktop | Από υπολογιστή claude.ai/plugins → Add → Upload plugin → το `physics-simulation-assistant.skill` ή το ZIP, όπως είναι. Μετά γράφετε `/physics-simulation-assistant` σε νέα συνομιλία. Αν βλέπετε και το παλιό `physics-simulation-designer`, αφαιρέστε το από τα Plugins. Αν δεν σας αφήνει: Settings → Capabilities → Code execution and file creation |
| Claude Code | `~/.claude/skills/physics-simulation-assistant/` ή `.claude/skills/…` στο project |
| OpenAI Codex CLI | `~/.codex/skills/physics-simulation-assistant/` ή `.agents/skills/…` |
| GitHub Copilot (VS Code / CLI) | `.github/skills/physics-simulation-assistant/` στο αποθετήριο |
| Gemini CLI | `~/.gemini/skills/physics-simulation-assistant/` |
| Άλλα εργαλεία με υποστήριξη Agent Skills | Στον φάκελο skills που ορίζει το εργαλείο |

Οι διαδρομές αλλάζουν από έκδοση σε έκδοση των εργαλείων· αν κάτι δεν δουλεύει, ελέγξτε την τεκμηρίωση του εργαλείου σας.

Ο βοηθός ενεργοποιείται όταν το αίτημα αφορά προσομοίωση ή εικονικό πείραμα Φυσικής. Μπορείτε και να τον ζητήσετε ρητά με το όνομά του.
