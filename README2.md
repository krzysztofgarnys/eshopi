Uruchom Docker Desktop, a w PowerShellu przejdź do projektu:

cd C:\git\eshopi
docker ps --filter name=eshopi-imap-pilot-imap-pilot-1
Jeśli pilot jest na liście, już działa. Jeśli go nie ma, uruchom go tak:

.\start-imap-pilot.ps1 -ImapHost mail.dogs-valley.com -MailboxUser contact@dogs-valley.com -ConfirmNewMail -AiShadow
Wpisz hasło do skrzynki w tym terminalu i poczekaj na pilot_poll. Z -AiShadow masz reguły i porównanie z Qwenem. Bez tej flagi działają same reguły. Obraz na Twoim komputerze jest już zbudowany.

Panel uruchom w drugim PowerShellu:

cd C:\git\eshopi
docker compose -f compose.mail-dashboard.yaml up -d
Otwórz panel poczty (http://127.0.0.1:8091/). Nie musisz uruchamiać n8n ani dema AI.


# zatrzymanie pilota:
docker stop eshopi-imap-pilot-imap-pilot-1
