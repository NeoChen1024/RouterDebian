# Inventory questions: ROUTER

<!-- Template of stage 1 (references/process.md#1-inventory). Copy it, fill in the parts in CAPITALS, write part C,
and remove the comments. Keep the questions of part A, also when the prompt seems to answer them: confirm the
answer in one line. If the operator is online, send part A first, before you read the exports in depth. -->

Answer by question number. A question that you do not answer gets the default that it names.

## A. Goals and constraints (blocking)

A1. Goal. What is the goal of the migration, what does "done" mean, and what is not a goal?

A2. Rule 8. For each device below, the agent makes each change of the firewall, the addresses and the routes with an
automatic rollback (safety rule 8). You can waive this for a named device that has a path that does not use the
network, while a person can use that path. Devices: LIST. Default: no waiver.
- No waiver. Cost: each change takes a confirmation from a new connection.
- Waiver for NAMED DEVICES. Cost: after a lockout, the person restores the device through the path.

A3. Paths and people. The paths that do not use the network are: LIST (console, guest agent, BMC), or none. Is a
person on site, or at one of these paths, during the work?

A4. Window. When is the maintenance window, and how long can a rollback take?

A5. Approvals. Which actions need your approval each time? Default: each write to a device other than the target,
each commit and each reboot of a production device.

A6. Updates. What is the update and reboot policy of the new router? Default: security updates, no automatic reboot.

A7. LLM path. The agent reaches its LLM API through HOST, ROUTER, WAN, PROXY. These steps break that path: LIST, or
none. For each step: route the API traffic another way first, run the step as a script with the rollback of rule 8,
or run the agent on another host.

A8. Format. Which language, length and format do you want for questions and reports?

## B. What the agent read (no answer needed if correct)

<!-- One line for each fact, with its source: export line, prompt, record or command. Put here what the export, the
prompt or the records already say. Do not ask it in part C. -->

- FACT (SOURCE)

## C. Decisions for this migration

<!-- One decision for each question. Do not put items of different risk under one approval. -->

C1. TITLE. Blocking or can wait. Changes addresses or identity items: yes or no.
QUESTION, with the facts that it depends on.
- OPTION. Cost: COST.
- OPTION. Cost: COST.
Recommendation: OPTION, because REASON.
