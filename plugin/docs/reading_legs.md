# Reading legs

A document read in the main session stays in its context, and every later request pays for it again. A reading leg is a sub-agent on a smaller model that reads the document in the session's place and returns quoted passages, each with its page and its speaker. A script checks every quotation against the file. The session then reads the passages it will use on their own pages and makes every judgment itself.

The toolkit ships one leg as a Claude Code agent definition.

| File | Step | Reads | Model | Effort | Tools |
| --- | --- | --- | --- | --- | --- |
| `.claude/agents/wt-locator.md` | Locate | the repository's own files | `haiku` | `high` | `Read, Grep, Glob` |

The locator cannot fetch, write or run anything, so a hostile page has no action to steer it into. A leg can still leave a passage out or name the wrong speaker. The probe and the checker below are owed for that.

No definition holds the Read step. Until 2026-11-21 the toolkit shipped a second definition, `wt-reader`, on Sonnet with the same three tools. It was retired after 24 runs on four harder tasks, among them nine documents at once and a 137-page filing, in which a session without the definition scored no worse than a session with it. A session now reads a held document itself, by page. When there are many independent documents, or one that would not fit in the session's context, it sends a general sub-agent on the Read step's model, and the brief carries the contract that `leg_report.py contract` prints. A general sub-agent holds every tool the session gives it, so that leg can do more than read. It also starts larger: in one measurement a general Haiku sub-agent began near 94,000 tokens where a three-tool definition began near 16,000.

## The ladder by step

Work goes down the ladder only when something can prove the result right without redoing it. The steps are also called Tier 1, Tier 2 and Tier 3.

| Step | The work | What proves it right | Anthropic | OpenAI |
| --- | --- | --- | --- | --- |
| Locate | Find where something is in the repository's files and return the exact lines | The path exists, the line matches, and the planted probe came back | Claude Haiku 5.5 | GPT-6 Luna |
| Read | Reduce a long held document to quoted passages with page and speaker | A script finds every quotation on its page, and the probe came back | Claude Sonnet 5.5 | GPT-6.1 Terra |
| Judge | Decide who is who, what tier a source is, what enters the graph and what a reader is told | Nothing does, so this step stays in the session and no leg takes it | Claude Opus 5.5 or Claude Fable 5.2 | GPT-6.1 Sol or GPT-6 Astra |

The Anthropic model for Locate is the one the definition pins, the model for Read is the one the retired definition pinned, and every measurement below ran on them. The OpenAI column places each model by its position in OpenAI's own list of four, from the least costly up. No leg has run on an OpenAI model. Start from the table and let the checker decide. When a leg's items fail on copying, or it misses the probe, move that step up one model.

The two lists do not line up on price. On 2026-11-10 OpenAI listed GPT-6.1 Sol at the price Anthropic listed for Claude Sonnet 5.5, and GPT-6.1 Terra at half of it.

Each vendor's model names were read on its own page on 2026-11-10:

- Anthropic: <https://platform.claude.com/docs/en/about-claude/models/overview>
- OpenAI: <https://developers.openai.com/api/docs/models>

## What was measured

Everything here ran in Claude Code on Anthropic's models, two or three runs an arm, so each figure is a small sample.

- A general-purpose Haiku leg began each request at about 36,400 tokens before it had read anything. A definition that lists three read tools began at about 8,200.
- On a locate task with eleven lines to find, Haiku at the default effort, `medium`, found 9, 9 and 9. At `high` it found 11, 11 and 10, for about 40 percent more context tokens.
- The Sonnet reader returned 12 of 12 exact quotations on one long document at both levels. On a set of 24 pages, two of three legs at `medium` missed the counterfactual probe and none of three at `high` did.
- Haiku in the reader's place found every answer page and did not copy reliably. Five of its six runs lost items at the checker, to elisions, repaired hyphens and straightened quotation marks among other faults, so the Read step is pinned to Sonnet.

## Brief a leg

A brief carries the questions, each with an id, the paths the leg may read, and one question whose answer you already hold. That last one is the probe. A leg that misses it has returned nothing you can use, and the work goes up a step.

For a document about a well-known subject, add a counterfactual copy. `tools/loops/counterfactual.py make` writes a copy of one held page with one value changed. A leg that reports the real-world value answered from memory, and its report is void.

## Check the report

Save the leg's reply to a file and run the checker, with `py -3.13` in place of `python3` on Windows.

```text
python3 tools/loops/leg_report.py check <report.md>
```

The checker finds each quotation on the page its item names. `REFUSED` means the item cannot be used as reported. `REVIEW` means the speaker the leg named reads against the page. `OK` means the item is consistent with its page, and it confirms nothing about what the passage means, so read the passage on its page before you rely on it. A reply with no `attest` block or with a missed probe is void, and every item in it is refused.

`python3 tools/loops/leg_report.py contract` prints the block a reply has to carry.

## Where the definitions load

In a clone of this repository, Claude Code loads the definition when a session starts, and the session calls `wt-locator` by name.

The plugin does not load it. Two routes bring it into your own project. Claude Code's documentation says a folder added with `/add-dir` or `--add-dir` has its `.claude/agents/` loaded as well, and [the plugin's page](plugin.md) already suggests adding the toolkit's folder so its files can be read. So far the `--add-dir` form has run with Claude Code 2.1.322 on Linux, on 2026-11-10, with a local copy of this repository as the added folder. A session started in an empty folder listed `wt-locator` and `wt-reader` among the sub-agents it could call, and a second session with the same question and no `--add-dir` listed neither. Neither session called a leg, and `/add-dir` typed inside a running session has not run. That run came before `wt-reader` was retired. The other route is to copy the file into your project's `.claude/agents/`, or into `~/.claude/agents/` for every project. On either route the checker runs from the toolkit's folder and needs Python.

## Codex and other models

The definition file is in Claude Code's format. OpenAI's documentation gives Codex its own agent files, TOML under `.codex/agents/`, and a file can set a model and a reasoning effort. The toolkit ships none yet, because none has been run. To run a leg in Codex or anywhere else, give the body of the definition, or for a reading leg the contract, as the agent's instructions, set the model for the step, and check the reply with the same command. The checker reads the report and the files, and it does not know which model wrote the report.

One difference decides how far to trust a leg there. In Claude Code the tool list in the definition is what keeps a leg from writing or running anything. OpenAI's documentation says a custom agent file cannot give an agent a read-only sandbox of its own, that a sub-agent inherits the parent session's sandbox, and that sandbox and approval controls are set on the parent session. Set them there before a leg reads a document you do not trust.

The effort level is unmeasured there too. `high` is one level above what Claude Code gave Haiku and Sonnet by default in these runs. Which level a Luna or Terra leg needs is not known.

The two documentation pages were read on 2026-11-10:

- Claude Code, sub-agents: <https://code.claude.com/docs/en/sub-agents>
- OpenAI, sub-agents: <https://learn.chatgpt.com/docs/agent-configuration/subagents>
