# Pilotaż poczty: wyłączony domyślnie

Osobny Compose, osobna baza i lokalny klasyfikator. Po wyraźnym włączeniu
odbiera nowe wiadomości z INBOX. Przy pierwszym połączeniu ustawia punkt
startowy bez pobierania historii. Kolejne uruchomienia z tym samym wolumenem
wznawiają odbiór od zapisanego UID. Nie wysyła e-maili, niczego nie przenosi
i nie oznacza jako przeczytane. Wynik zapisuje w `email_results`; tekst
jest tymczasowo w `mail_queue`. Bez flagi -AiShadow nie przekazuje treści do modelu AI.

## Uruchomienie

Zbuduj podstawowy obraz `eshopi-mail-pilot` zgodnie z [README](../README.md). W PowerShellu,
w katalogu projektu, po zatwierdzeniu zakresu:

```powershell
.\start-imap-pilot.ps1 -ImapHost imap.example.org -MailboxUser support@example.org -ConfirmNewMail
```

Wpisz hasło wyłącznie w terminalu. Nie jest zapisywane w pliku, zmiennej
środowiskowej, argumentach ani logach. Proces trzyma je w pamięci na potrzeby
ponownego łączenia. Po logu `pilot_poll` możesz odłączyć terminal przez Ctrl+P,
a potem Ctrl+Q. Domyślna przerwa między sprawdzeniami wynosi 120 sekund.

```powershell
docker compose -p eshopi-imap-pilot -f compose.imap-pilot.yaml logs --tail 30 imap-pilot
docker compose -p eshopi-imap-pilot -f compose.imap-pilot.yaml stop imap-pilot
```

Pierwszy poprawny przebieg: `initialized=True queued=0`. Zatrzymanie lub restart
Dockera wymaga ponownego podania hasła; nie kasuj wolumenu. Problemy sieciowe są
ponawiane. Błąd logowania, niepoprawny certyfikat, zmiana UIDVALIDITY lub zbyt
duża wiadomość zatrzymują pilot do sprawdzenia. Wiadomości usuniętej lub
przeniesionej z INBOX przed odczytem nie odzyskamy. To pilotaż, nie publikuj bazy.
