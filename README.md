# Mail & Stock Monitor

Lokalny projekt n8n + Python/FastAPI + SQLite. Obecna wersja demonstruje
klasyfikację fikcyjnych e-maili i wykrywanie wiadomości już przeanalizowanych.
Klasyfikator używa reguł, nie modelu AI. Nie wysyła wiadomości.

- `compose.yaml` uruchamia n8n i API na jednej sieci Dockera.
- `workflows/` zawiera importowalne demo i osobny szablon testu IMAP.
- `mail-api/` zawiera analizator, Dockerfile i testy.
- `docs/integracje.md` opisuje następne etapy: pocztę produkcyjną i stany magazynowe.

## Uruchomienie lokalne

1. Jeśli poprzednie n8n nadal działa na porcie 5680, skopiuj `.env.example`
   do `.env` i zmień `N8N_PORT` na wolny port, np. 5681. Ten projekt
   używa własnych wolumenów. Nie zastępuje i nie przenosi poprzedniej instancji.
2. Uruchom z tego folderu: `docker compose up -d --build`.
3. Otwórz http://localhost:5680 (albo wybrany port) i zaimportuj
   `workflows/03-analiza-demo.json` przez menu **Import from File**.
4. Kliknij **Execute workflow**. Na wyjściu kroku **Analiza przez Python**
   zobaczysz `needs_reply` (z intencją `shipment_status`),
   `suspected_spam` i `no_reply`. Przy pierwszym uruchomieniu
   `duplicate` ma wartość `false`; przy drugim wartość `true`.
5. Po `docker compose restart mail-api` ponów test. Flaga nadal ma
   wartość `true`, bo wynik jest w wolumenie SQLite.

Testy jednostkowe: `docker compose run --rm --no-deps -v ./mail-api:/app mail-api python -B -m unittest discover -s tests -t . -v`.
Docker API usługi nie jest publikowane na hoście. Prawdziwa poczta nie jest
podłączana przez uruchomienie tego projektu. Plik bazy zawiera wyłącznie
identyfikatory i klasyfikację, bez tematów i treści.

## Przed commitem

Sprawdź `git status --short`. Nie dodawaj prawdziwych e-maili, kluczy, eksportów konta
n8n ani pliku bazy. Poświadczenia IMAP wpisuj tylko w lokalnym panelu n8n.
Nie dodawaj sekretów do plików workflow, które mają zostać opublikowane.


## 
Uruchmienie testów.

python -B -m unittest discover -s tests -t . -v


# Jak to działa:

1. > docker compose build mail-api                 <-- mail-api to nazwa usługi w compose.yaml. M
1.1 Compose znajduje usługę mail-api w compose.yaml.

w pliku compose.yam komendya:
volumes: - n8n_data:/home/node/.n8n                <-- n8n_data: trwały magazyn danych zarządzany przez
                                                   <-- /home/node/.n8n: folder wewnątrz kontenera n8n, pod którym widzi on ten magazyn
depends_on: 
   - mail-api                                      <-- pod usługą n8n znaczy: gdy uruchamiasz n8n przez Compose, wystartuj najpierw mail-api, a potem n8n.

build: ./mail-api                                  <-- wskazuje folder, z którego Docker może brać pliki

environment: MAIL_DB_PATH: /data/mail-monitor.db   <-- ustawienie dla Pythona w kontenerze mail-api: „używaj bazy SQLite pod tym adresem”. 

volumes:
      - mail_analysis_data:/data                   <-- Gdy Python zapisze /data/mail-monitor.db, plik trafi do wolumenu mail_analysis_data.

1.2. Z build: ./mail-api dowiaduje się, gdzie szukać Dockerfile i plików do budowy.
1.3. Docker wykonuje instrukcje z Dockerfile: przygotowuje środowisko Pythona, instaluje zależności i kopiuje kod do obrazu eshopi-mail-api. Jeśli nic się nie zmieniło, może użyć wyników poprzedniej budowy.