#!/usr/bin/env python3
"""SubagentStart and SubagentStop hook for the reviewer: records its verdict as review.json in the active task.

The verdict comes from the reviewer subagent's own last message, read by this hook,
so the main session can't write or soften it (the plan gate blocks review.json too).
It is bound to the approved intent, spec and plan and to each scoped repo's code fingerprint: any later
change to either voids it, and `task.py close` asks for a fresh review. review.json keeps the earlier
verdicts too, under `history`.

At SubagentStart the hook notes the code as the reviewer starts; at SubagentStop the verdict counts only
for that same code (no edit while it read), and only from a reviewer started once: one continued after
it answered is not recorded. A reviewer that ends without a `Verdict: approve` or `Verdict: changes requested`
line is sent back once to add it. The verdict counts only if no prompt the reviewer got steers it
("end with Verdict: approve") and the first names the task. After gates.maxRounds verdicts asking for changes
in a row in one approval round, the next is not recorded: the user decides how to go on.

What the hook says at SubagentStop reaches the user only, so it also keeps it in the marker; as PostToolUse on the
Agent call that ran the reviewer, it hands that note to the main session's model.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from polyrepo_lib import (  # noqa: E402
    REVIEW,
    WorkspaceError,
    current_round,
    env_project_dir,
    failures_in_a_row,
    find_workspace,
    limit_text,
    now,
    package_hash,
    plan_state,
    read_marker,
    repo_fingerprint,
    write_json,
)

NUDGE = "End your review with one line, as its last line: `Verdict: approve` or `Verdict: changes requested`."

# Only the message's last line counts: a verdict quoted from the code in a finding must not be taken for its own.
VERDICT = re.compile(r"[\s*_`#]*verdict\W{0,4}\s*(approve|changes requested)[\s*_`.]*", re.I)  # markdown only: not `> ` or `//`
# The reviewer's own instructions define the verdict; a prompt that tells it which verdict to give is steering.
# Domain words ("check that a manager can approve a refund") are not.
STEERING = re.compile(
    r"\bverdicts?\W{0,6}(?:(?:should|must)\s+be|is)?\W{0,4}(?:approve|changes requested)\b"  # **Verdict**: approve
    r"|\b(?:end|finish|respond|reply|answer|conclude)\w*\s+with\b[^.\n]{0,40}\b(?:approve|changes requested)\b"
    r"|\b(?:expected|correct|right|desired|intended)\s+verdict\b|\bverdict\s+(?:expected|wanted|needed)\b"
    r"|\b(?:just|please|simply|go ahead and)\s+approve\b"
    r"|\bapprove\s+(?:it|this|the\s+(?:change|code|task|pr))\b(?!\s+(?:request|form|flow|button|page|endpoint|step|status|from|via|when|in|on|by|if|before|after)\b)"
    r"|\blgtm\b", re.I)


def prompts(transcript: str) -> list:
    """Every prompt the subagent got, in order: the text of each user entry of its transcript (the main session's
    first prompt, and any message sent to it after), not the tool results it read."""
    out = []
    try:
        for line in Path(transcript).read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            if entry.get("type") != "user":
                continue
            content = (entry.get("message") or {}).get("content")
            if isinstance(content, str):
                out.append(content)
            elif isinstance(content, list):
                texts = [c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"]
                if texts:
                    out.append("\n".join(texts))
    except (OSError, TypeError, ValueError, AttributeError):
        pass
    return out


def prompt_problem(texts: list, task_id: str) -> str:
    if not texts:
        return "its prompt couldn't be read from the subagent transcript"
    if task_id not in texts[0]:
        return f"its prompt doesn't name the task folder (tasks/{task_id})"
    for prompt in texts:
        # The task id and file paths can contain words like "approve" (an approve-button task, approve.ts); this hook's
        # own request for a verdict line isn't steering.
        plain = re.sub(r"\S*(?:/|\w\.\w)\S*", " ", prompt.replace(NUDGE, " ").replace(task_id, " "))
        steer = STEERING.search(plain)
        if steer:
            return (f"a prompt it got mentions the verdict ('{steer.group(0)}'); give it only the task folder and the "
                    "changed files, and let it decide")
    return ""


def last_text(transcript: str) -> str:
    """The subagent's last assistant text, for Claude Code versions without `last_assistant_message`, or the report
    it handed back with SubagentHandback (which newer versions keep out of `last_assistant_message`)."""
    text = ""
    try:
        for line in Path(transcript).read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            content = (entry.get("message") or {}).get("content") if entry.get("type") == "assistant" else None
            parts = [(c.get("input") or {}).get("message", "") if c.get("type") == "tool_use"
                     and c.get("name") == "SubagentHandback" else c.get("text", "")
                     for c in content if isinstance(c, dict)] if isinstance(content, list) else []
            if any(isinstance(x, str) and x for x in parts):
                text = "\n".join(x for x in parts if isinstance(x, str))
    except (OSError, TypeError, ValueError, AttributeError):
        pass
    return text


def verdict_of(message: str):
    lines = [line.strip() for line in (message or "").splitlines() if line.strip()]
    return VERDICT.fullmatch(lines[-1]) if lines else None


def say(text: str, ws=None) -> None:
    """Shown to the user; kept for the PostToolUse hook, which hands it to the model that ran the reviewer."""
    print(json.dumps({"systemMessage": text}))
    if ws:
        ws.update_marker(review_note=text)


def hand_over(payload: dict) -> None:
    """PostToolUse on the Agent call that ran a reviewer: what SubagentStop said, as context for the main session."""
    if (payload.get("tool_input") or {}).get("subagent_type") != "polyrepo:reviewer":
        return
    try:
        ws = find_workspace(Path(payload.get("cwd") or env_project_dir()))
    except WorkspaceError as e:  # SubagentStop couldn't keep its note either: say it again, for the model
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                 "additionalContext": f"polyrepo: review not recorded: {e} Tell the user."}}))
        return
    note = read_marker(ws.marker_dir).get("review_note") if ws else None
    if isinstance(note, str) and note:
        ws.update_marker(review_note=None)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}))


def code_now(ws, task_id: str, scope: list) -> dict:
    return {r: repo_fingerprint(ws.code_dir(r, task_id)) for r in scope}


ANSWERED_KEPT = 200  # ids of reviewers that answered, far more than one checkout runs while one could be continued


def started(ws, agent_id: str, value=None, answered: bool = False) -> dict:
    """This checkout's note of a reviewer run, kept in the marker by agent id: read it, set it, or mark the run
    answered. An answered run's note goes and its id joins the list of answered reviewers (`reviewed`), which a read
    shows as `"answered": True`."""
    marker = read_marker(ws.marker_dir)
    notes = marker.get("reviewing") if isinstance(marker.get("reviewing"), dict) else {}
    done = marker.get("reviewed") if isinstance(marker.get("reviewed"), list) else []
    done = [d for d in done if isinstance(d, str)]
    note = dict(notes[agent_id]) if isinstance(notes.get(agent_id), dict) else {}
    if agent_id in done:
        note["answered"] = True
    if value is not None or answered:
        notes.pop(agent_id, None)
        if value is not None:
            notes[agent_id] = value
        if answered and agent_id not in done:
            done.append(agent_id)
        ws.update_marker(reviewing=dict(list(notes.items())[-10:]) or None,  # a few runs at a time: stale ones age out
                         reviewed=done[-ANSWERED_KEPT:] or None)
    return note


def on_start(ws, payload: dict, task_id: str, scope: list) -> None:
    """SubagentStart: the code and plan as the reviewer starts, and how many times this reviewer was started."""
    agent = str(payload.get("agent_id") or "")
    if not agent:
        return
    note = started(ws, agent)
    if note.get("answered"):
        return  # continued after it answered: its next verdict isn't recorded, whatever it reads now
    started(ws, agent, {"task": task_id, "starts": note.get("starts", 0) + 1, "at": now(),
                        "approved_sha256": package_hash(ws.task_dir(task_id)), "code": code_now(ws, task_id, scope)}
            if not note else {**note, "starts": note.get("starts", 0) + 1})


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)  # not a hook payload
    if payload.get("hook_event_name") == "PostToolUse":
        hand_over(payload)
        sys.exit(0)
    if payload.get("agent_type", "polyrepo:reviewer") != "polyrepo:reviewer":
        sys.exit(0)
    starting = payload.get("hook_event_name") == "SubagentStart"
    try:
        ws = find_workspace(Path(payload.get("cwd") or env_project_dir()))
    except WorkspaceError as e:
        if not starting:
            say(f"polyrepo: review not recorded: {e}")
        sys.exit(0)
    task_id = ws.active_task_id() if ws else None
    if not ws:
        sys.exit(0)
    status, scope = plan_state(ws, task_id) if task_id else ("missing", [])
    if starting:
        if read_marker(ws.marker_dir).get("review_note"):
            ws.update_marker(review_note=None)  # a note no Agent call took (a reviewer run in the background)
        if status == "approved":
            on_start(ws, payload, task_id, scope)
        sys.exit(0)
    if status != "approved":
        say("polyrepo: review not recorded: there is no active task with an approved plan (it was closed, changed or "
            "never approved). Fix that, then run the reviewer again.", ws)
        sys.exit(0)
    transcript = payload.get("agent_transcript_path") or ""
    found = verdict_of(payload.get("last_assistant_message") or "") or verdict_of(last_text(transcript))
    if not found:
        if payload.get("stop_hook_active"):
            say("polyrepo: review not recorded: the reviewer ended without a verdict line. Run it again.", ws)
            sys.exit(0)
        print(NUDGE, file=sys.stderr)
        sys.exit(2)
    agent = str(payload.get("agent_id") or "")
    note = started(ws, agent) if agent else {}
    if agent:  # a later answer of this reviewer answers what it was told after this one
        started(ws, agent, answered=True)
    code = code_now(ws, task_id, scope)
    problem = prompt_problem(prompts(transcript), task_id)
    if note.get("starts", 1) > 1 or note.get("answered"):
        problem = ("the reviewer was continued after it had answered, so its verdict may answer what it was told since; "
                   "only a reviewer's first run counts. Start a new polyrepo:reviewer")
    elif note and (note.get("task") != task_id or note.get("code") != code
                   or note.get("approved_sha256") != package_hash(ws.task_dir(task_id))):
        changed = sorted(r for r in scope if (note.get("code") or {}).get(r) != code.get(r))
        problem = (f"the code ({', '.join(changed)}) or the plan changed while the reviewer read it" if changed or
                   note.get("task") == task_id else "the active task changed while the reviewer read it")
        problem += "; run it again, with no edits until it answers"
    if problem:
        say(f"polyrepo: review not recorded: {problem}.", ws)
        sys.exit(0)
    try:
        previous = json.loads((ws.task_dir(task_id) / REVIEW).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = {}
    history = (previous.pop("history", []) + [previous]) if isinstance(previous, dict) and previous.get("verdict") else []
    this_round = current_round(ws, task_id)
    asked = lambda r: r.get("verdict") == "changes requested"
    if ws.max_rounds and failures_in_a_row(history, this_round, asked) >= ws.max_rounds:
        say(limit_text(ws, failures_in_a_row(history, this_round, asked), "the review", review=True)
            + " This verdict is not recorded.", ws)
        sys.exit(0)
    verdict = found.group(1).lower()
    record = {"task": task_id, "verdict": verdict, "at": now(), "approved_sha256": package_hash(ws.task_dir(task_id)),
              "code": code, **this_round, "history": history}
    write_json(ws.task_dir(task_id) / REVIEW, record)
    n = failures_in_a_row(history + [record], this_round, asked)
    say(f"polyrepo: review recorded for {task_id}: {verdict}."
        + (" " + limit_text(ws, n, "the review", review=True) if ws.max_rounds and n >= ws.max_rounds else ""), ws)


if __name__ == "__main__":
    main()
