# Lokalna klasyfikacja AI w pilocie IMAP

Domyślnie pilot nadal używa wyłącznie reguł. Opcja `-AiShadow` dodaje
porównanie z lokalnym `qwen2.5:1.5b` tylko dla wiadomości przetwarzanych po
jej włączeniu. Nie analizuje ponownie gotowych wyników. Reguły nadal
decydują o tym, co pokazuje panel; pilot niczego nie wysyła, nie przenosi
i nie oznacza jako przeczytane.

1. Przygotuj lokalną Ollamę i model `qwen2.5:1.5b` według
   [instrukcji demo](../mail-api/ai_demo/README.md). Pilotaż używa istniejącego
   wolumenu z modelami w trybie tylko do odczytu. Ollama nie ma
   opublikowanego portu i działa w wewnętrznej sieci Dockera, bez funkcji
   chmurowych.
2. Jeśli zwykły pilot działa, zatrzymaj go poleceniem
   `docker compose -p eshopi-imap-pilot -f compose.imap-pilot.yaml --profile pilot stop imap-pilot`.
3. Uruchom z katalogu repozytorium i wpisz hasło w prywatnym terminalu:

   ```powershell
   .\start-imap-pilot.ps1 -ImapHost "IMAP_HOST" -MailboxUser "ADRES_SKRZYNKI" -ConfirmNewMail -AiShadow
   ```

Pilot najpierw zapisuje wynik reguł. Następnie przekazuje do lokalnego modelu
maksymalnie 250 znaków tematu i 1500 znaków treści. Nie przekazuje adresów
jako osobnych pól ani załączników. Do tabeli `email_ai_shadow` w bazie pilota
trafiają identyfikator, model, status i etykiety, bez kopii treści.
`invalid_output` i `unavailable` nie nadpisują wyniku reguł; porównanie
nie jest automatycznie ponawiane. Wnioskowanie jest poza blokadą zapisu
SQLite, ale może opóźnić następne sprawdzenie poczty.

```sql
SELECT r.category AS rules_category, r.intent AS rules_intent,
       a.status, a.category AS ai_category, a.intent AS ai_intent
FROM email_ai_shadow a
JOIN email_results r USING (source, message_id);
```

Aby wyłączyć porównanie, zatrzymaj obie usługi i uruchom ponownie
`start-imap-pilot.ps1` bez `-AiShadow`. Nie usuwaj wolumenów.

```powershell
docker compose -p eshopi-imap-pilot -f compose.imap-pilot.yaml -f compose.imap-ai-shadow.yaml --profile pilot stop imap-pilot ollama
```
