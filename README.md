# eShopi: lokalny pilot poczty

SQLite, Python i Docker Compose. Pilot odczytuje nowe wiadomości przez IMAP, klasyfikuje je i zapisuje lokalne wyniki. Nie zmienia poczty ani nie wysyła odpowiedzi. Bez `-AiShadow` używa samych reguł; z tą flagą porównuje je z lokalnym Qwenem. Panel pokazuje wyniki reguł.

## Start w PowerShellu

Po uruchomieniu Docker Desktop przejdź do katalogu repozytorium i zbuduj obraz (pierwszy raz lub po zmianie zależności):

```powershell
docker compose -f compose.imap-pilot.yaml --profile pilot build imap-pilot
```

Podstaw host IMAP i adres własnej skrzynki:

```powershell
.\start-imap-pilot.ps1 -ImapHost imap.example.org -MailboxUser support@example.org -ConfirmNewMail
```

Wpisz hasło wyłącznie w tym terminalu; znaki nie są wyświetlane. Poczekaj na `pilot_poll`. Przy pierwszym połączeniu pilot pomija starszą pocztę. Po podpięciu tego samego wolumenu wznawia pracę od ostatniego zapisanego miejsca. `Ctrl+P`, potem `Ctrl+Q` odłącza terminal bez zatrzymywania pilota.

- **AI:** przygotuj [lokalny model](mail-api/ai_demo/README.md), a potem uruchom skrypt z `-AiShadow`. [Instrukcja zmiany trybu](docs/imap-ai-shadow.md).
- **Panel:** po pierwszym uruchomieniu pilota wykonaj `docker compose -f compose.mail-dashboard.yaml up -d` i otwórz [127.0.0.1:8091](http://127.0.0.1:8091/).
- **Telegram:** opcjonalne [powiadomienia na prywatnym czacie](docs/powiadomienia-telegram.md).
- **Logi i pełna instrukcja:** [przewodnik eShopi](docs/przewodnik-eshopi.md), z opisem kodu, wolumenów i zapytaniem do SQLite.

## Testy bez skrzynki

```powershell
docker compose -f compose.imap-pilot.yaml --profile pilot run --rm --no-deps -T imap-pilot python -B -m unittest discover -s . -t . -v
```

Nie publikuj haseł, plików `.env`, baz SQLite ani danych klientów. Nie usuwaj wolumenu pilota, jeśli chcesz zachować wyniki i punkt wznowienia.
