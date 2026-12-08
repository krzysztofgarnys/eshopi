# Test klasyfikacji poczty z AI

Demo porównuje istniejące reguły z lokalnym modelem Qwen uruchomionym w Ollama
na 26 wbudowanych, fikcyjnych mailach: 13 po polsku i 13 po angielsku. Nie ma połączenia ze skrzynką
ani dostępu do pliku SQLite pilota. Nie trzeba klucza API. Ollama nie
publikuje portu poza projektem Docker Compose; tryb chmurowy jest wyłączony.

W katalogu projektu, z dostępnym obrazem `eshopi-mail-pilot`:

```powershell
docker compose -f mail-api/ai_demo/compose.ai-mail-demo.yaml up -d ollama
docker compose -f mail-api/ai_demo/compose.ai-mail-demo.yaml exec -T ollama ollama pull qwen2.5:1.5b
docker compose -f mail-api/ai_demo/compose.ai-mail-demo.yaml run --rm evaluation
docker compose -f mail-api/ai_demo/compose.ai-mail-demo.yaml stop ollama
```

Pierwszy start wymaga pobrania obrazu i wag modelu. Po pobraniu wagi zostają
w osobnym wolumenie. Raport JSON podaje trafność kategorii, trafność łączną
kategorii i intencji oraz błędne odpowiedzi modelu (łącznie i osobno dla PL i EN). Błędna odpowiedź
liczy się jako nietrafienie. Przy niedostępnym modelu skrypt kończy się
błędem zamiast podawać fikcyjny wynik.

To mały test kontrolny, nie ocena jakości w użyciu produkcyjnym. Nie podłączaj
tego demo do prawdziwej poczty.

## Gdzie szukać w kodzie

- `mail-api/ai_demo/ai_mail_cases.py`: fikcyjne maile PL/EN i oczekiwane etykiety.
- `mail-api/ai_mail_ollama.py`: instrukcja dla modelu, schemat JSON, wywołanie Ollamy i walidacja odpowiedzi.
- `mail-api/ai_demo/ai_mail_demo.py`: uruchomienie testu, porównanie wyników i zapis raportu w SQLite.

## Zapis porównań

Każdy zakończony przebieg w Compose zapisuje nowy wpis w `ai_eval_runs`
i etykiety przykładów w `ai_eval_cases`. Baza `/results/ai-comparison.db`
jest w osobnym wolumenie `eshopi-ai-mail-demo_ai_results`, nie w bazie pilota.
Zapisujemy język, temat i treść fikcyjnego maila obok oczekiwanych etykiet oraz ocen reguł i AI. JSON w terminalu nadal nie zawiera treści wiadomości.

## Analiza błędów

Poniższe zapytanie pokazuje przypadki, w których model pomylił kategorię
lub intencję w najnowszym przebiegu, wraz z fikcyjnym tematem i treścią.

```sql
SELECT language, subject, body, expected_category, expected_intent,
       rules_category, rules_intent, ai_category, ai_intent
FROM ai_eval_cases
WHERE run_id = (SELECT run_id FROM ai_eval_runs ORDER BY created_at DESC LIMIT 1)
  AND (ai_category IS NOT expected_category OR ai_intent IS NOT expected_intent)
ORDER BY language, case_id;
```
