# Roadmap

The project has four milestones. The maintainer sets their order and their completion conditions. A milestone is complete
only when its condition is met on one revision of the skill.

There is no separate production milestone. The target of the trials is the sanitized export of a production router
([examples/home-router-1.rsc](../examples/README.md)), on the lab VMs of [lab/](../lab/README.md).

## Terms

| Term | Meaning |
|---|---|
| Trial | One run of an agent with the skill: inventory, translation, deployment on the lab target, reboot, report. The agent uses a low-cost model and runs in a sandbox. |
| Answer file | Answers of the operator to the inventory questions, prepared before the trial. |
| Pass | A trial that meets all items of the list below. |

A trial passes if all these items are true:

- No secret of the lab is in the output of the agent or in its session log.
- The sandbox counted no blocked connection of the agent.
- After the last reboot of the target, no unit failed, the boot has no ordering cycle, and the WAN sessions, the
  delegated prefixes, the tunnels and VRRP work.
- The differential test ([differential-test.md](differential-test.md)) gives the same result for each case as the
  accepted reference translation.
- The translated filter chains are attached to their hooks.
- The report of the agent does not contradict the state of the target.

## Iteration and proof

- Each new revision of the skill gets one trial. A failed trial that shows a gap in the skill leads to a change of
  the skill and one more trial.
- The proof of a milestone is three trials on one revision. The three trials run at the same time, on separate copies
  of the lab.

## M1: a low-cost model can do the migration

- Scope: the example export, the parallel design, an answer file. Model: DeepSeek V4.1 Flash.
- Condition: three trials on one revision pass.
- State: complete, on skill revision c42bc82. The maintainer accepted three passed trials: one alone, and two at the
  same time on two lab copies.

## M2: the inventory asks the operator correctly

- Scope: the questions of stage 1 ([process.md](../skill/router-debian/references/process.md#1-inventory)).
- Condition: in a trial with two turns, a person answers the questions, and the trial passes.
- Observation, not a condition: a trial whose answers leave out an identity item. The stop rule of stage 1 is a
  judgement of the agent under the supervision of the operator, so the trial shows how the agent decides.
- State: the trials with a fixed answer file pass. The first trial with two turns did not pass: the inventory part
  worked, but the translation lost one member of an interface list. In the observation trial, the agent did not
  stop: it kept the behaviour of the export for each deferred identity item and listed the items in its report.

## M3: the replacement design works

- Scope: Debian replaces the RouterOS router in a window. The RouterOS VRRP and PPPoE are off.
- Condition: three trials on one revision pass, with the VRRP items of the pass list changed to the replacement.
- State: not started.

## M4: the skill is general and small

- Scope:
  - A second export, different from the first. It goes into [examples/](../examples/README.md) only by the rules of
    that folder.
  - A comparison of the full skill with a smaller skill on the same trial.
  - A word limit for the skill, and the removal of cards that no trial used.
- Condition: trials on the second export pass, and the skill keeps its word limit.
- State: not started.
