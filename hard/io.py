"""Text-only participant boundary for the hard development cohort."""
import json
import re
from pilot_io import SYSTEM as CORE, _INSTRUCTIONS, _PATCH, _unique, _reject_number
from pilot.packages import encode
from hard.suites import modules, public_bundle, validate_patch, spec

SYSTEM = CORE+" This is a machine interface. Begin immediately with the opening JSON bracket or brace."


def validate_review(task, claims):
    if type(claims) is not list or len(claims)>3 or len(encode(claims))>16384:
        raise ValueError("invalid review size")
    seen=set()
    for finding in claims:
        if type(finding) is not dict or set(finding)!={"claim","args","expected"}:
            raise ValueError("bad review shape")
        claim=finding["claim"]
        args=finding["args"]
        if (type(claim) is not str or not claim.strip() or len(claim)>500 or len(claim.splitlines())!=1
                or claim.strip() in seen or type(args) is not list or len(args)!=1
                or type(finding["expected"]) is not dict):
            raise ValueError("malformed finding")
        spec(task).validate(args[0])
        seen.add(claim.strip())


def prompt(task, role, draft=None, feedback=None):
    if role not in _INSTRUCTIONS or (draft is None)!=(role=="draft") or (feedback is None)!=(role!="revision"):
        raise ValueError("unexpected context")
    bundle=public_bundle(task)
    data=dict(brief=bundle.pop("brief.md"),visible_input_output_pairs=bundle.pop("examples"),base=bundle)
    if draft is not None:
        data["draft"]=validate_patch(task,draft)
    if feedback is not None:
        validate_review(task,feedback)
        data["feedback"]=feedback
    desc=_INSTRUCTIONS[role]
    if role=="review":
        desc+=(" Inspect interacting edge cases, including the strongest plausible failure that "
               "a visible example would miss. Calculate each full expected answer from the contract. "
               "Submit only defensible findings. Do not invent a bug to fill the list.")
        closer="Output a JSON array only. Start with [ and end with ]."
    else:
        desc+=_PATCH
        if role=="revision":
            desc+=" Edits and omissions apply to the supplied draft."
        closer="Output a JSON object only. Start with { and end with }. Encode newlines inside source strings."
    return (desc+" Your assigned role takes precedence over repair instructions in the brief. "
            "Do not use tools. Task data follows.\n"+encode(data).decode()+"\n"+closer+
            " No prose, markdown or explanation.")


def payload(text, role):
    """One value. Allow one short plain preface and/or one surrounding fence, never two objects."""
    cap=16384 if role=="review" else 65536
    if type(text) is not str or len(text.encode())>cap:
        raise ValueError("size")
    raw=text.strip()
    match=re.fullmatch(r'(?:(?P<prefix>[^\[\]{}`]{1,512})\n)?(?P<body>(?:```(?i:json)?[ \t]*\r?\n|[\[{]).*)',raw,re.S)
    if not match:
        raise ValueError("missing JSON")
    body=match["body"].strip()
    if body.startswith("```"):
        if not body.endswith("\n"+"```"):
            raise ValueError("unclosed fence")
        body=body.split("\n",1)[1][:-4].strip()
    value=json.loads(body,object_pairs_hook=_unique,parse_float=_reject_number,parse_constant=_reject_number)
    return value, raw!=body


def parse(task, role, text, draft=None):
    if role not in _INSTRUCTIONS or (draft is None)!=(role=="draft"):
        raise ValueError("role")
    value,_=payload(text,role)
    if role=="review":
        validate_review(task,value)
        return value
    if type(value) is not dict or not set(value)<=modules(task):
        raise ValueError("unknown files")
    parent=draft if draft is not None else spec(task).BASE
    return validate_patch(task,{**parent,**value})
