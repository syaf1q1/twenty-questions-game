# Twenty Questions: cost and speed report

Model: gpt-6-luna. Games played: 20 (20 won). Each game is a fixed script: 18 questions, 1 hint and a final correct guess (20 moves).

## Latency (seconds)

| What | Average | Median | 95th percentile | Slowest |
|---|---|---|---|---|
| Game (20 moves) | 22.24 | 22.64 | 23.92 | 23.93 |
| Model move | 1.17 | 1.11 | 1.66 | 3.29 |
| Model call | 1.17 | 1.10 | 1.65 | 3.29 |

## Tokens and calls (average per game)

- Model calls: 19.0
- Input tokens: 2605
- Output tokens: 817
- Retries after an unreadable reply (all games): 0

## Cost (USD)

Prices used: $0.1 per million input tokens, $0.5 per million output tokens.

| What | Average | Median | 95th percentile | Most expensive |
|---|---|---|---|---|
| One game | $0.00067 | $0.00066 | $0.00073 | $0.00073 |

Total for 20 games: $0.01338
