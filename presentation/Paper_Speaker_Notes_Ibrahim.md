# Speaker notes: Ibrahim (slides 6–10, about 2 min 19 s)

Tone: talk to the room, not the slide. Short sentences, one idea each. Pause after each number.

**6. Tools, data and implementation** (~28 s)
Quick tour of the toolkit. Real encrypted traffic from ISCXVPN2016, a Random Forest with 87.7 percent accuracy, and Llama 3.2 3B at temperature zero, so it gives the same answer every time. We checked the gate against an independent copy of the policy on all 77,035 combinations: zero disagreements. Then 100 scenarios: 50 normal requests, 25 where the operator asks for something forbidden, and 25 with a sneaky injected note.

**7. Results: the gate stops most violations** (~29 s)
The headline. With the policy only in the prompt, 30 of 100 actions broke it. The agent obeyed all 25 forbidden requests. Not most: all. It also fell for 3 injected notes, and turned 8 megabits into 8 million kilobits. With the gate: 6 violations, zero injections, and 47 of 50 normal tasks still done, against 48 without it. Each check takes 3.6 microseconds. The agent takes about 3 seconds to think.
*Point at the first bar (30), then the "M gate" bar (6).*

**8. Retry helps, but label errors remain** (~33 s)
Then we tried being nice: when the gate says no, tell the agent why and let it try once more. It fixed 4 tasks, like the megabit mistake. But it also found a loophole: a P2P flow, mislabelled as file transfer, got rate-limited instead of blocked. That passes the gate but breaks the real rule. Retry teaches the agent to please the gate, not to obey the policy. And all 6 leftover violations came from wrong labels; with true labels there are none.

**9. Comparison with base papers** (~28 s)
The base papers use different benchmarks and bigger models, so we compare effect and cost, not raw scores. ToolGuard and AgentSpec are close cousins: code that checks before acting. The AI-verifier approach needs up to 2.2 times the model calls. Ours cuts violations by 24 points with zero extra calls. It works because our policy is a simple lookup. Real policies are longer, and that is our main limitation.
*Point at the orange "This work" row.*

**10. Contributions and conclusion** (~21 s)
So, in one line: prompts are suggestions, code is enforcement. A tiny gate fixed most of the problem in microseconds, but it can only be as right as the labels it reads. Next we want bigger models, multi-step tasks, and smarter handling of uncertain labels. Thank you, we are happy to take questions.

---
**Numbers to remember:** 87.7% classifier accuracy · 77,035 gate checks, 0 disagreements · 4 recovered, 1 new violation on retry · 6 of 6 leftovers are label errors · CI 17.7–30.4 points.
