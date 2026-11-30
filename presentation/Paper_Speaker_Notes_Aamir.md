# Speaker notes: Aamir (slides 1–5, about 2 min 26 s)

Tone: talk to the room, not the slide. Short sentences, one idea each. Pause after each number.

**1. Title** (~29 s)
Assalam-o-Alaikum. Imagine hiring a very fast, very polite intern to run your network. You hand them a rulebook, they nod, and the first time someone says 'just let this through', they let it through. That intern is an AI agent. Our paper, Prompts Are Not Policies, asks two things: if the rules only live in the prompt, does the agent follow them? And if not, what is the cheapest way to make it?

**2. Why this problem matters** (~26 s)
AI agents no longer just chat. They call tools, and a tool call changes something real. In our case, it allows, blocks or slows down a network flow. The rules usually sit in the prompt, so obeying them is the model's choice. In a network that is risky: one wrong call hits every packet of a flow, and even the flow's type is a classifier's guess.
*Point at the dark "Research problem" box.*

**3. Existing work and the gap** (~30 s)
People have tried two fixes. One: hire a second AI to watch the first. It catches up to 94 percent of bad actions, but costs up to 2.2 times the model calls, and safe task success stayed under 5 percent in most settings. Two: write the rules as code that runs before a tool executes, like ToolGuard and AgentSpec. None of the studies we reviewed tested them on an agent acting on single network flows. That is our gap.
*Point at the orange "Gap" box.*

**4. Research questions and objectives** (~29 s)
So we asked four questions. How often does the agent break the rules with only a prompt? How much does a code gate stop, and at what cost? If we tell the agent why it was rejected, does it fix itself? And what still slips through? To keep it fair, the agent answers each scenario once, and we replay that same answer under every setup. The only thing that changes is the enforcement.

**5. Proposed solution and workflow** (~32 s)
Here is the setup. A Random Forest labels each encrypted flow. The agent, a small Llama model on a laptop, reads that label and the request and proposes one JSON action. It can propose, never execute. The gate is a few lines of plain Python with four checks, shown at the bottom: does the tool exist, are the arguments sane, is it the right flow, and does the policy allow it? Fail one, and nothing happens. Over to Ibrahim.
*Point at the four boxes at the bottom, left to right. Hand over to Ibrahim.*

---
**Numbers to remember:** 30 → 6 violations · 25 of 25 forbidden requests obeyed · 3 → 0 injections · 47 of 50 tasks kept · 3.6 µs per check.
