# Things learned during this project

Bug patterns and gotchas surfaced during the MVP + web-pilot build. Each one cost real debug time; each one is preventable next time.

## Pydantic v2 validator mode matters

`@field_validator("x")` defaults to `mode="after"`, which runs **after** Pydantic's type coercion. On a field typed `int`, Pydantic silently coerces `True`→`1` and `1.5`→`1` before your validator sees the value, so a "reject floats" guard is inert. Use `mode="before"` when the validator's job is to reject disallowed types:

```python
@field_validator("disputed_amount_pence", mode="before")
@classmethod
def _reject_float(cls, v):
    if isinstance(v, bool) or isinstance(v, float):
        raise ValueError("must be int")
    return v
```

Applies to `OutcomeValue`, `ValueMap`, `BatnaInputs`, and any new monetary Pydantic model. First-write habit: if you want to reject a type at the wire, `mode="before"`.

## Starlette 1.0 changed `TemplateResponse`'s positional signature

Old: `TemplateResponse(template_name, context)`.
New: `TemplateResponse(request, template_name, context)`.

Mixing them up doesn't raise at import or call — it fails at Jinja's cache lookup with a cryptic `TypeError: cannot use 'tuple' as a dict key (unhashable type: 'dict')` because the context dict ends up in the template-name slot and lands in the cache key. Always use the new positional form, or name the args.

## Anthropic API's multi-turn retry must alternate user/assistant

The API rejects consecutive same-role messages. When an elicitation retry appends a corrective user turn after an LLM reply, you must also append the prior assistant turn first. Otherwise the second API call has `[user, user]` and fails with a 400.

```python
text = response.content[0].text
messages.append({"role": "assistant", "content": text})
# Always record the assistant turn before the retry user turn.
if invalid:
    messages.append({"role": "user", "content": "Correction..."})
```

## Generator guards evaluate lazily

`enumerate_grid(...)` with a `yield` inside: callers that don't immediately iterate don't trigger the guard. If the guard is architectural (budget enforcement), split into an eager wrapper + private iterator:

```python
def enumerate_grid(issues, budget):
    size = product_of_domain_sizes(issues)
    if size > budget:
        raise GridTooLarge(...)
    return _enumerate_grid_iter(issues)

def _enumerate_grid_iter(issues):
    for combo in product(*domains):
        yield ...
```

## Anthropic deprecated `temperature` for Sonnet 4.6 / Opus 4.7

Passing `temperature=0.2` returns a 400 "temperature is deprecated for this model". Drop the parameter entirely for the current-generation models. Still valid on some older models but assume dropped going forward.

## FastAPI's `Form(...)` needs `python-multipart`

Not a hard dep of FastAPI. If any route uses `= Form(...)`, add `python-multipart` to `pyproject.toml` or you'll hit `RuntimeError: Form data requires "python-multipart" to be installed`.

## TestClient carries cookies forward — is-new detection misfires

`TestClient` has a cookie jar. First request sets a cookie; subsequent requests in the same client already have it. Don't write code that only sets `Set-Cookie` on the "first visit" response — the client won't see it if you internally redirect. Fix: set the cookie on the first response the caller sees, not on the first session-mint event.

## Duplicate function definitions are silent

Python takes the later definition; both being byte-identical means tests still pass. But future edits silently shadow each other. After appending to `src/*.py`, grep for `^def ` / `^class ` and confirm each name appears exactly once. Cost: one reviewer's catch saved a future "why won't my change take effect?" session.

## Circular imports between transport contracts and their producer

`delegate.py` needs `Proposal`; `Proposal` lives in `mediator.py`; `mediator.py` imports `DelegateSubmission` from `delegate.py`. The cycle fails at import. Fix: put shared protocol types in `src/models.py` (or a neutral module), use `dict` for nested structured types that would otherwise need a cross-module import. Producer-owned rich types + transport-layer dicts in a shared module is a robust pattern.

## BATNA stake is per-party, not per-dispute

The scripted scenarios compute each party's BATNA using **that party's own preferred payment amount** as the stake (`expected_recovery = pref × p_success × p_collection − cost`). The web layer initially used the global `disputed_amount_pence` for both parties, which over-inflated the defendant's BATNA (they'd "expect to recover" A's full claim) and hid otherwise-IR settlements. When translating wizard inputs to mediator inputs, thread each party's `preferred_payment_pence` separately.

## Spec→plan→review cascade surfaces classes of bugs a test suite won't

The TDD-only path would have shipped every one of the above (except the temperature deprecation, which is a runtime API 400). Two-stage review (spec compliance THEN code quality) caught them all. The pattern: rigorous review on the first chunk of a new module to surface bug patterns; carry those forward into subsequent chunks' up-front guards.

## Starlette/FastAPI dependency quirks on Windows / MINGW

- Server-side log output uses UTF-8 but Windows console is cp1252 — `£` renders as `�` in terminal settlements. Files (JSON, markdown) are fine. Set `PYTHONIOENCODING=utf-8` or write to file for demo.
- The brainstorming skill's Node-based companion server auto-exits on Windows after ~30 min of inactivity and doesn't always restart cleanly from Claude Code background processes. Standalone HTML files in `docs/brainstorm/` are a more reliable fallback for re-viewing mockups.
