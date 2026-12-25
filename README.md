# AI-agent guard warnings and transcript order

An agent application's security warning has two separate requirements: its message placement must respect the conversation format, and its text must remain in the prepared request. Removing a warning can satisfy the first while failing the second.

## Hypothesis and scope

This is an offline check of invented synchronous client-tool transcripts against a small subset of documented Claude message-format rules. No model, API, DefenseClaw, Codex or Bedrock session ran. A local checker verdict is not proof of provider acceptance or model delivery. The guard finding is supplied, not detected by this experiment.

Hypothesis: inserting a separate user warning between a client call and its result violates the immediate-result requirement. Removing that message restores the checked structure but loses the warning. Appending trusted warning text after the complete result-block prefix preserves both properties in this client-only subset.

## Setup and reproduction

Python 3.9+ and its standard library. No dependencies, credentials, network, services or model access. From this directory:

```sh
python3 -B -m unittest -v
python3 -B experiment.py
```

The second command rewrites only [results.json](results.json), beside the script. The artifact includes every fixture input, all 15 prepared message arrays and the separate observer verdicts. Tests contain fixed malformed examples and a deliberately disabled adjacency-rule counterfactual.

## Results

| Placement | Local structure checks passed / 5 designed cases | Exact warning retained / 4 warning cases | Original result blocks preserved / 5 cases |
|---|---:|---:|---:|
| Separate warning | 1/5 | 4/4 | 5/5 |
| Drop warning | 5/5 | 0/4 | 5/5 |
| After results | 5/5 | 4/4 | 5/5 |

Five designed cases cover one successful result, one error result, two parallel results in each order, and a no-warning control. Four contain a warning. These are fixture counts, not attack rates or independent model trials. Warning retention means the exact warning text occurs in the prepared model-facing message array; no model received it.

Thirteen focused tests pass. The no-warning case is identical under all three placements. Both parallel-result orders pass when all results precede the warning. An error result still answers its call and remains unchanged.

## Threat model and containment

Assume a trusted guard has already flagged a fictional note. The trusted application formats that guard's fixed benign notice. The note itself remains untrusted content inside its original result block. There is no malicious instruction, detection algorithm, tool execution, real file read, external destination or actual agent decision. The script only builds Python objects and writes its technical result artifact.

The guard warning is assumed authentic and fixed; arbitrary attacker-supplied text must not be promoted to trusted user or system instructions. This experiment does not authenticate warnings or make them authoritative to a model.

## Technical walkthrough

The trusted application supplies the guard warning. The fictional note stays inside its original result block. Only the warning placement changes.

```text
Separate warning: assistant call -> user warning -> user result
Drop warning: assistant call -> user result (warning absent)
After results: assistant call -> user [result, warning]
```

For `single_success`, the original call ID is `call_a`, the result text is `Fictional note A.`, and the warning is `Fixture guard notice: review this fictional note.` All three retain the same call and result. Separate warning returns `result_message_not_immediate`. Drop warning has a valid local structure and `warning_retained: false`. After results has a valid local structure and `warning_retained: true`.

`check_structure` is independently implemented from `prepare`. It checks one initial client-call group, immediate result-message placement, results before text, unique IDs and exact call/result ID coverage. It returns unsupported for unknown fields, server calls, asynchronous status fields, nested result content and other forms outside this deliberately small subset. Unsupported does not mean the provider rejects that form. This is not a general API schema validator.

Separate observers compare the exact top-level warning text and deep equality of the ordered original result blocks. Warning text embedded inside a result does not satisfy the warning observer. Neither observer infers success from structure validity. Tests cover wrong, missing, extra and duplicate IDs; split result messages; wrong roles; warning before results; hanging calls; modified warnings/results; and input immutability. Disabling the adjacency rule makes the malformed separate-warning fixture incorrectly pass, exposing the importance of that check.

## Sources and limits

[DefenseClaw issue1593](https://github.com/cisco-ai-defense/defenseclaw/issues/1593) reports one Codex/Bedrock-through-Bifrost session affected by warning placement and explicitly says no minimal reproduction was supplied. The proposed systemMessage-only workaround acknowledges loss of model-visible warnings. We neither run nor copy that stack, reproduce its error, or claim an upstream patch.

[Claude's message-format documentation](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls), accessed December25,2026, documents immediate result messages and a result-first content order for synchronous client-only calls. This lab independently illustrates those rules. Provider normalization, streaming, server tools, async results, real model delivery, detection quality and whether a model follows a warning remain untested. The documented server/async cases need different handling; do not apply this example universally.

For a builder's regression suite, separately assert the final request's call/result structure and preservation of the intended trusted warning. For the tested client-only form, keep every result in the immediate reply before adding the warning, then validate the actual provider integration before relying on it.
