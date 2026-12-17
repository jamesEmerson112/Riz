"""Prints a Hermes run's arm tool calls in order, read straight from its session.jsonl, for checking score.py by hand.

Usage: python view_run.py runs/<run_id> [--brief]

It does not use score.py's parsing, so a hand check with it is independent of the scorer. With --brief, each
result is cut down to the facts the scorer uses: where a pick failed, whether the gripper holds, the measured
block, the rehearsal's best aim, the hint, incidents and servo bits.

APIs: main, calls, parse, short, brief.
"""
import argparse
import json
import re
from pathlib import Path

FACTS = (r'"failed_at": "[a-z]+"', r'"holding": (true|false)', r'"block_mm": \[[^\]]*\]', r'"best": \{[^}]*\}',
         r'"error": "[^"]{0,160}', r'"hint": "[^"]{0,160}', r'"next": "[^"]{0,140}', r'"reachable": (true|false)',
         r'"offset_mm": \[[^\]]*\]', r'"kind": "[a-z_]+"', r'"block_mm_seen": \[[^\]]*\]', r'"status": \[[^\]]*\]',
         r'"verified": (true|false)', r'"handed_off": \[[^\]]+\]')


def main():
    """
    Description: Prints every arm call of one run with its arguments and its result, then the final answer.
    Inputs: none
    Outputs: none
    """
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("run", help="the run's folder, holding session.jsonl")
    p.add_argument("--brief", action="store_true", help="print only the facts the scorer uses")
    a = p.parse_args()
    sess = json.loads((Path(a.run) / "session.jsonl").read_text(encoding="utf-8").splitlines()[0])
    for name, args, out in calls(sess["messages"]):
        print(f"\n## {name} {args}")
        text = json.dumps(short(out), ensure_ascii=False)
        print("   " + brief(text) if a.brief else text[:1400])
    last = sess["messages"][-1] if sess["messages"] else {}
    if last.get("role") == "assistant" and last.get("content"):
        print("\nFINAL:", re.sub(r"\s+", " ", last["content"])[:600])


def calls(messages):
    """
    Description: The arm tool results in order, each with the arguments of the call that asked for it.
    Inputs:
    - messages: the session export's messages.
    Outputs: a list of (tool name, arguments, parsed result).
    """
    args, out = {}, []
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_calls"):
            tc = m["tool_calls"]
            if isinstance(tc, str):
                try:
                    tc = json.loads(tc)
                except json.JSONDecodeError:
                    tc = []
            for c in tc:
                fn = c.get("function", {})
                args[c.get("id")] = (fn.get("name"), fn.get("arguments"))
        if m["role"] == "tool" and str(m.get("tool_name", "")).startswith("arm_"):
            name, a = args.get(m["tool_call_id"], (m["tool_name"], None))
            out.append((name, a, parse(m["content"])))
    return out


def parse(content):
    """
    Description: A tool result as data. Results may carry a trailing note after the JSON, or wrap it in an
    "output" string.
    Inputs:
    - content: the tool message's content.
    Outputs: the decoded value, or the raw text.
    """
    try:
        v, _ = json.JSONDecoder().raw_decode(content)
    except (TypeError, json.JSONDecodeError):
        return content
    if isinstance(v, dict) and isinstance(v.get("output"), str):
        try:
            v, _ = json.JSONDecoder().raw_decode(v["output"])
        except json.JSONDecodeError:
            pass
    return v


def short(o):
    """
    Description: A result with images, joint traces and long strings cut out.
    Inputs:
    - o: a decoded result.
    Outputs: the shortened value.
    """
    if isinstance(o, dict):
        drop = {"frames", "image", "images", "_multimodal", "rows", "trace", "joints", "deg"}
        return {k: short(v) for k, v in o.items() if k not in drop}
    if isinstance(o, list):
        return [short(v) for v in o[:8]]
    if isinstance(o, str) and len(o) > 220:
        return o[:220] + "..."
    return o


def brief(text):
    """
    Description: The scorer's facts found in a result's JSON text, once each, in pattern order.
    Inputs:
    - text: the result as JSON text.
    Outputs: the facts joined by " | ".
    """
    return " | ".join(dict.fromkeys(m.group(0) for p in FACTS for m in re.finditer(p, text)))


if __name__ == "__main__":
    main()
