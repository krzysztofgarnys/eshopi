# Lokalny panel wyników poczty

Panel nie odczytuje skrzynki ani kolejki. Pokazuje kategorię i intencję z
ostatnich 50 wyników zapisanych w SQLite przez pilota. Odświeża stronę danych
co 15 sekund; rytm sprawdzania poczty przez pilota pozostaje bez zmian.

## Uruchomienie

Przygotuj lokalny obraz `eshopi-mail-pilot` i uruchom raz
[pilota IMAP](pilot-poczty.md), aby powstał wolumen z bazą. Następnie w katalogu
projektu uruchom w PowerShellu:

```powershell
docker compose -f compose.mail-dashboard.yaml up -d
```

Otwórz [panel na 127.0.0.1:8091](http://127.0.0.1:8091/).
Jeśli port jest zajęty, przed uruchomieniem ustaw
`$env:ESHOPI_DASHBOARD_PORT = '8092'` i wejdź na odpowiedni adres.
Jeśli wolumen ma inną nazwę niż `eshopi-imap-pilot_imap_pilot_data`, ustaw
`ESHOPI_DASHBOARD_VOLUME` na nazwę istniejącego wolumenu.

Panel jest dostępny tylko lokalnie i montuje bazę bez prawa zapisu. Nie zmieniaj
adresu nasłuchu portu na publiczny. Zatrzymanie samego panelu nie zatrzymuje
pilota i nie usuwa zewnętrznego wolumenu.

```powershell
docker compose -f compose.mail-dashboard.yaml stop dashboard
```
