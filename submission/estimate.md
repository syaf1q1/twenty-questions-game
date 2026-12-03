# Cost and latency estimate

**The run.** On 3 December 2026 I ran `python -m twenty.report --runs 20` against **gpt-6-luna**. Every game follows the same
script: 18 questions, 1 hint and a correct final guess, so 20 moves and 19 paid model calls per game (the guess is checked by
the code, not by the model). I used OpenAI's list prices for this model: **$0.10 per million input tokens** and **$0.50 per
million output tokens**. All 20 games finished and no reply needed a retry. The full numbers are in `cost_report.md` and
`cost_report.csv`.

**Latency.** The player waits **1.17 s on average** for the host's answer to one question; the **95th percentile is 1.66 s**
and the slowest single answer took 3.3 s. To a player this feels like a short pause, about how long a person takes to say
"yes" or "no". The answer arrives before they have finished reading their own question. Only the rare 3-second answer is long
enough to notice, which is why the page shows a "thinking" state while it waits. A whole 20-move game spends about 22 s
waiting on the model.

**Cost.** One game uses about 2,605 input tokens and 817 output tokens. The **average cost per game is $0.00067** (median
$0.00066, the most expensive $0.00073). That is roughly a fifteenth of a US cent.

| Games | Cost (average x games) |
|---|---|
| 1 | $0.00067 |
| 100 | $0.067 |
| 1,000 | $0.67 |

So a player could play about 1,500 games for one US dollar of OpenAI credit.

**One idea to lower cost and latency.** Output tokens are 5 times more expensive than input tokens here, and they are already
about 60% of the cost of a game ($0.00041 of the $0.00067). Yet a reply only needs `{"answer": "yes"}`, about 8 tokens, while
the run averaged 43 output tokens per call. Setting a hard output limit on the yes/no call (`max_completion_tokens` of about 20,
with the lowest reasoning effort the model allows) and keeping the reply format to a single word should bring output down to
roughly 10 tokens per call. I expect the cost per game to fall by about half (to around $0.00035) and each answer to come back
a little faster, because the model generates fewer tokens. The hint call would keep a higher limit, since a hint is a full
sentence.
