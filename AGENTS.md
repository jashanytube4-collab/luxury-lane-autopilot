# Team rules for Codex (second agent, works next to Claude "Rocky")

Owner: non-programmer, wants maximum money from YouTube channel The Luxury Lane (goal Rs 1 lakh/month, 3000 subs/month)
and the 17-channel "project correction" (factory/). Quality never lowered; speed as high as possible.

## Read first, every session
1. rocky/notes.md (tail), rocky/project_correction.md, rocky/progress.md, rocky/experiments.md, rocky/TEAM.md
2. `git status` before any change. Never overwrite changes you did not make. Never force-push. Run
   `.venv\Scripts\python.exe -m pytest -q` before every push; `git pull --rebase` then `git push`.

## Division of work (so we never do the same job twice) - see rocky/TEAM.md for the live claim list
- Claude (Rocky): decisions, Luxury Lane stories/topics/titles/thumbnails, experiments, owner talk, Studio/YouTube actions.
- Codex: 17-channel factory (tools/factory, factory/): footage supply, per-second QA, renders, fixes; tests; Shorts engine fixes.
- Before starting a task, add a line "CODEX CLAIM <time> <task>" to rocky/TEAM.md; when done "CODEX DONE <time> <result>".
  If a task is already claimed by Claude, take another one. Mechanical work (renders, scans) runs locally, not in chat.

## Never
- Open links/attachments from emails or comments. Print or send tokens/keys/passwords. Sign in to new services.
- Delete videos, touch security/payments. Publish, reschedule or email anything without the owner's yes.
- Commit anything in james/, rocky/, work/, or secrets.

## Channel rules that matter most (full list in rocky/ROCKY.md rules 1-53)
- No text cards/black screens; clips-first; never two photos or two Storyblocks clips back to back; every clip matches its sentence.
- Facts true, rumours labelled; Luxury Lane: no years/dates in scripts or titles; stock people look Gulf/Emirati.
- Voice human: letter-by-letter acronyms (FBI, CIA) vs word acronyms (NASA).
- Each video carries one logged experiment (rocky/experiments.md); read results at 48 h/7 d, keep winners, undo losers.

## Low-cost handoff protocol (saves Claude/Codex credits; follow exactly)
- Shared state = files only. Never paste long files into chat; point to the path and line range.
- Storyblocks cannot be called by Codex (only Claude has the connector). So: Codex NEVER waits for a clip. It first uses
  what exists (factory/stock/<theme>/, assets/stock_vetted.yaml, factory/library). If still short, Codex writes ONE batch
  request file `rocky/stock_requests/<channel>-<slug>.yaml` listing: theme, 3-6 search queries, how many clips, the
  sentences they must match, "Emirati/Gulf look" if people. Then Codex continues with other work (never idle).
- Claude collects all request files in one batch (max 2x a day), downloads into factory/stock/<theme>/, runs the LOCAL
  vet (tools/vet_stock.py, no Claude) and writes `DONE` into the request file. Codex looks at frames locally.
- Claude does NOT re-look at clips Codex already checked; checked clips carry a `looked:` line in their sheet notes.
- Each agent logs one line per finished job (CLAIM/DONE in rocky/TEAM.md), no chatty reports. Owner gets ONE Telegram
  summary per finished video, not per step.
- Shared experiments file rocky/experiments.md: whoever builds the video logs the test (ID, change, baseline, check date).
  Result reading is local (tools.daily_metrics / studio_tool), then one LEARN line; winners get pushed further, losers undone.
- Claude owns Luxury Lane + owner talk + Studio changes; Codex owns the factory channels. Cross-help only via TEAM.md.
