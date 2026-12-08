# Odbiornik IMAP: etap testowy

`mail-api/imap_intake.py` odczytuje skrzynkę przez TLS i nie zmienia flag.
Pierwsze wywołanie zapisuje punkt startowy na podstawie UIDNEXT i nie pobiera
starych wiadomości. Kolejne zapisują każdą wiadomość do trwałej kolejki
w tej samej transakcji co jej UID. Po rozłączeniu wznawiamy od ostatniego
zatwierdzonego UID. Zmiana UIDVALIDITY zatrzymuje odbiór do ręcznej weryfikacji.

To nie jest jeszcze konfiguracja produkcyjna. Modułu nie włączono w Compose.
Nie podłączono prawdziwej skrzynki ani nie uruchomiono stałego nasłuchu.
Na potrzeby następnego etapu użyj osobnej skrzynki lub folderu tylko z fikcyjną
treścią i oddzielnej bazy SQLite. Pierwsze wywołanie wykonaj przed wysłaniem testu.
CLI pobiera hasło z interaktywnego promptu. Nie wpisuj go w argumentach
ani nie zapisuj w repozytorium.

Ograniczenia: limit 2 MiB na wiadomość; przekroczenie pozostawia postęp bez zmian.
Do kolejki trafia jedynie temat i część tekstowa (bez załączników).
Wersja HTML bez tekstu nie jest zamieniana na tekst. Brak wiadomości, zmiana
UIDVALIDITY lub zapis niekompletny nie przesuwa kursora. Testy używają
symulowanej sesji IMAP i nie wymagają sieci.

Testy: w katalogu `mail-api` z zainstalowanymi zależnościami uruchom
`python -B -m unittest discover -s tests -t . -v`.

