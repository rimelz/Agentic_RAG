## Sources identiques (documents)

| Mesure (moyenne par question) | Classic RAG | Multi-Agent, documents seuls |
|---|---|---|
| Exactitude (%) | 89 | 83 |
| Pertinence (sur 5) | 4,5 | 4,3 |
| Hallucinations par réponse | 0,00 | 0,00 |
| Temps moyen (s) | 3,4 | 15,2 |
| Tokens en entrée | 1159 | 5899 |
| Tokens en sortie | 188 | 1128 |
| Appels au LLM | 1,0 | 6,2 |

## Toutes les sources

| Mesure (moyenne par question) | Classic RAG | Single Agent | Multi-Agent |
|---|---|---|---|
| Exactitude (%) | 49 | 81 | 88 |
| Pertinence (sur 5) | 2,8 | 4,2 | 4,6 |
| Hallucinations par réponse | 0,25 | 0,08 | 0,50 |
| Temps moyen (s) | 3,4 | 13,7 | 22,0 |
| Tokens en entrée | 1193 | 4988 | 6822 |
| Tokens en sortie | 273 | 807 | 1446 |
| Appels au LLM | 1,0 | 4,2 | 7,7 |

## Exactitude par question

| Question | Type | Classic RAG | Single Agent | Multi-Agent |
|---|---|---|---|---|
| Q1 | Documents | 100 % | 100 % | 100 % |
| Q2 | Documents | 100 % | 100 % | 100 % |
| Q3 | Documents | 100 % | 100 % | 100 % |
| Q4 | Documents | 33 % | 67 % | 100 % |
| Q5 | Documents | 100 % | 100 % | 75 % |
| Q6 | Documents | 100 % | 0 % | 0 % |
| Q7 | SQL | 0 % | 100 % | 100 % |
| Q8 | SQL | 0 % | 100 % | 100 % |
| Q9 | Web | 0 % | 100 % | 100 % |
| Q10 | Web | 0 % | 100 % | 100 % |
| Q11 | Combinée | 50 % | 100 % | 100 % |
| Q12 | Combinée | 0 % | 0 % | 75 % |
