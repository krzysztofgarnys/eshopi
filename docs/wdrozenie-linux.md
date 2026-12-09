# eShopi na serwerze Linux (24/7)

Tryb serwerowy nie pyta o hasło w terminalu. Czyta je z pliku zamontowanego
tylko do odczytu. IMAP nadal tylko do odczytu i tylko dla nowych wiadomości.
Systemd uruchamia pilota po starcie serwera. Przejściowe błędy sieciowe są
ponawiane przez pilota; systemd wznawia go po nieoczekiwanym błędzie.
Po kodzie 2 (np. odrzucone hasło, błędna konfiguracja albo certyfikat) usługa
zatrzymuje się zamiast wielokrotnie próbować logowania.

## Przygotowanie

Wymagania: Linux z systemd, Docker Engine i Docker Compose v2, dostęp do
serwera przez SSH i z serwera do IMAP na TCP 993 oraz do Telegrama przez HTTPS.
Poniższa jednostka systemd zakłada systemowy Docker pod `/usr/bin/docker`
oraz katalog kodu `/opt/eshopi` zarządzany wyłącznie przez administratora.
Dostarcz tam sprawdzoną kopię kodu przez SSH lub ze swojego repozytorium.
Nie dodawaj do Git katalogu `secrets`, pliku `.env.server` ani bazy SQLite.

W katalogu `/opt/eshopi` utwórz katalog `secrets` z prawami 700 oraz pliki
`secrets/imap-password` i `secrets/telegram-token` z prawami 600.
W pierwszym zapisz tylko hasło IMAP, w drugim tylko token Telegrama.
Wprowadź je bezpośrednio na serwerze lub przekaż pliki przez SSH. Nie podawaj
sekretów w argumentach komendy, logach ani na czacie.

Utwórz `/opt/eshopi/.env.server` z prawami 600 i ustaw zmienne:
```dotenv
ESHOPI_IMAP_PILOT_ENABLED=1
ESHOPI_IMAP_PILOT_HOST=imap.example.org
ESHOPI_IMAP_PILOT_USER=support@example.org
ESHOPI_TELEGRAM_CHAT_ID=123456789
```

Zastąp trzy przykładowe wartości swoimi. Jeśli nie używasz Telegrama, usuń
`ESHOPI_TELEGRAM_CHAT_ID` i dodaj
`COMPOSE_FILE=compose.imap-pilot.yaml:compose.imap-server.yaml`.

```sh
cd /opt/eshopi
sudo docker compose -p eshopi-imap-pilot -f compose.imap-pilot.yaml --profile pilot build imap-pilot
sudo install -m 0644 deploy/eshopi-imap.service /etc/systemd/system/eshopi-imap.service
sudo systemctl daemon-reload
```

Jeśli migrujesz działającego pilota, **nie uruchamiaj go jeszcze na VPS**.
Zatrzymaj go na Windowsie, zrób spójną kopię SQLite (API SQLite backup albo
pełna kopia zatrzymanego wolumenu, nie sam plik przy aktywnym zapisie).
Przenieś dane przez SSH do wolumenu `eshopi-imap-pilot_imap_pilot_data`
jako `pilot.db` i zachowaj identyczny host IMAP, login i folder. To przenosi
punkt wznowienia, wyniki i oczekujące alerty. Pusta baza pominie wiadomości,
które już będą w skrzynce przy pierwszym uruchomieniu. Nie uruchamiaj obu
pilotów równolegle. Zachowaj lokalną kopię do czasu weryfikacji serwera.

## Start i sprawdzenie

```sh
sudo systemctl enable --now eshopi-imap.service
sudo systemctl status eshopi-imap.service --no-pager
sudo journalctl -u eshopi-imap.service -n 40 --no-pager
```

Poczekaj na `pilot_poll`; samo `active` nie potwierdza dostępu do skrzynki.
Potem wyślij fikcyjny e-mail „Gdzie jest moja paczka?” i sprawdź
`telegram_sent` oraz wiadomość w prywatnym czacie. Zweryfikuj kolejny udany
cykl po `sudo systemctl restart eshopi-imap.service`. Panel jest opcjonalny,
dostępny tylko na localhost VPS; jeśli go uruchomisz, korzystaj z tunelu SSH.
