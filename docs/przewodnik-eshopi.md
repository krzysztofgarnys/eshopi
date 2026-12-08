# eShopi: przewodnik po projekcie

eShopi lokalnie pobiera nowe e-maile, rozpoznaje, które wymagają odpowiedzi, i zapisuje kategorię oraz intencję w SQLite. Może porównać wynik reguł z lokalnym modelem Qwen. Nie pisze odpowiedzi, nie wysyła wiadomości, nie przenosi ich do spamu i nie oznacza jako przeczytane. Integracje z Apilo i monitoring Allegro nie są jeszcze wdrożone.

## 1. Co uruchomić?

| Chcesz… | Uruchom |
| --- | --- |
| Sprawdzić analizę bez podłączania skrzynki | Demo n8n lub test AI na fikcyjnych danych (sekcja 6 i sekcja 7) |
| Odczytywać nowe maile i klasyfikować je regułami | Pilota IMAP bez `-AiShadow` (sekcja 3) |
| Porównać reguły z Qwenem na nowych mailach | Pilota IMAP z `-AiShadow` (sekcja 4) |
| Przeglądać zapisane wyniki reguł w przeglądarce | Lokalny panel (sekcja 5) |

Pilot odczytuje pocztę bezpośrednio w Pythonie. Do jego działania **nie potrzeba n8n**. Panel i demo n8n to osobne kontenery. Panel czyta bazę pilota, a demo n8n ma własną bazę.

## 2. Przygotowanie: Windows, PowerShell i Docker

Uruchom Docker Desktop w trybie kontenerów Linux. W PowerShellu przejdź do katalogu repozytorium i zbuduj obraz aplikacji:

```powershell
Set-Location C:\git\eshopi
docker compose version
docker ps
docker compose build mail-api
```

Na innym komputerze dostosuj ścieżkę. `docker ps` może zwrócić pustą tabelę. Ważne, żeby nie zgłaszał błędu połączenia. `mail-api/Dockerfile` opisuje budowę obrazu Python/FastAPI. Compose opisuje, jakie usługi uruchomić, jak je połączyć i gdzie zapisywać dane. Obraz można zbudować bez uruchamiania n8n.

## 3. Pilot IMAP: odbiór i reguły

W przykładach zastąp host i adres własnymi danymi. Użyj hosta IMAP z ustawień dostawcy poczty, nie adresu panelu WWW. Pilot używa połączenia IMAP przez TLS (port 993).

```powershell
$ImapHost = 'imap.example.org'
$MailboxUser = 'support@example.org'
.\start-imap-pilot.ps1 -ImapHost $ImapHost -MailboxUser $MailboxUser -ConfirmNewMail
```

1. Wpisz hasło do skrzynki **w tym samym terminalu**, nawet jeśli nie widać pytania o hasło. Znaki nie są wyświetlane. Skrypt nie zapisuje hasła w pliku ani w konfiguracji Dockera.
2. Poczekaj na `pilot_poll`. Samo `pilot_started_read_only` nie potwierdza jeszcze połączenia ze skrzynką. Przy pierwszym udanym połączeniu pilot zapamięta punkt startowy i nie pobierze historii. Przy kolejnym uruchomieniu z tym samym wolumenem wznowi od zapisanego miejsca.
3. Wyślij nowego maila testowego do `INBOX`. Temat może być dowolny. Pilot czeka domyślnie 120 sekund między cyklami. `queued=1 processed=1` oznacza, że w tym cyklu dodał jedną wiadomość do kolejki i przetworzył jedną.
4. Po udanym cyklu możesz odłączyć terminal bez zatrzymywania kontenera: **Ctrl+P, potem Ctrl+Q**. Po zatrzymaniu pilota lub restarcie Dockera uruchom skrypt ponownie i wpisz hasło. `restart: "no"` oznacza brak automatycznego restartu.

```powershell
docker logs --tail 30 -f eshopi-imap-pilot-imap-pilot-1
docker stop eshopi-imap-pilot-imap-pilot-1
```

Uruchamiaj te polecenia osobno. Pierwsze podgląda logi (`Ctrl+C` kończy podgląd), drugie zatrzymuje pilota. Nazwa kontenera składa się z projektu `eshopi-imap-pilot`, usługi `imap-pilot` i numeru instancji `1`. Zatrzymanie nie usuwa wolumenu ani wyników.

### Jak wiadomość przechodzi przez kod

1. [imap_pilot.py](../mail-api/imap_pilot.py) uruchamia pętlę. `run_cycle()` najpierw opróżnia gotową kolejkę z poprzednich cykli. Potem wywołuje przekazane `poll()`, czyli w tym przypadku `poll_remote()`. Na koniec ponownie opróżnia kolejkę.
2. [imap_intake.py](../mail-api/imap_intake.py) wybiera w `poll_once()` nowe UID-y, a `_fetch()` pobiera wiadomość przez `BODY.PEEK`. Skrzynka, folder, `UIDVALIDITY` i `UID` identyfikują odczyt niezależnie od flagi „przeczytany”. Postęp w `imap_checkpoint` jest aktualizowany razem z zapisem do kolejki.
3. [mail_queue.py](../mail-api/mail_queue.py) bierze wiadomość z `mail_queue`. `process_next()` wywołuje klasyfikator reguł z [app.py](../mail-api/app.py), zapisuje wynik w `email_results` i usuwa przetworzony wpis kolejki. Pilot nie wywołuje endpointu FastAPI.
4. Wynik składa się z kategorii (`needs_reply`, `no_reply`, `suspected_spam` lub `needs_review`) i opcjonalnej intencji, np. `shipment_status` (status przesyłki), `return_request` (zwrot), `complaint` (reklamacja) czy `other`. `suspected_spam` to etykieta w bazie, nie akcja w skrzynce.

## 4. Qwen na nowych mailach: tryb porównawczy

Najpierw pobierz lokalny model zgodnie z sekcja 7. Następnie zatrzymaj działającego pilota i uruchom go z flagą:

```powershell
docker stop eshopi-imap-pilot-imap-pilot-1
.\start-imap-pilot.ps1 -ImapHost $ImapHost -MailboxUser $MailboxUser -ConfirmNewMail -AiShadow
```

Jeśli pilot nie działa, pomiń `docker stop`. `[switch]$AiShadow` to opcjonalna flaga PowerShell. Powoduje dołączenie `compose.imap-ai-shadow.yaml` do konfiguracji przy starcie. Ollama uruchamia model `qwen2.5:1.5b` z lokalnego wolumenu; nie publikuje portu na hoście i działa w wewnętrznej sieci Dockera. Wpisz hasło ponownie.

[mail_ai_shadow.py](../mail-api/mail_ai_shadow.py) uruchamia AI po zapisie reguł. Do modelu trafia maksymalnie 250 znaków tematu i 1500 znaków treści, bez załączników. Wynik AI jest osobny i nie nadpisuje reguł. Nie ma ponownej analizy już zapisanych wyników. `ok` oznacza poprawny wynik modelu, `invalid_output` wynik odrzucony przez walidator, a `unavailable` niedostępność modelu. Żaden z tych statusów nie zmienia wiadomości w skrzynce.

### Test i podgląd SQLite

Po pierwszym `pilot_poll` wyślij fikcyjny mail: temat `Test AI: status paczki`, treść `Gdzie jest moja paczka? Zamówienie nr 12345.`. Kiedy zobaczysz przetworzoną wiadomość w logu, wklej poniższy blok do **drugiego okna PowerShell**:

```powershell
@'
import sqlite3

with sqlite3.connect("file:/pilot-data/pilot.db?mode=ro", uri=True) as db:
    exists = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='email_ai_shadow'"
    ).fetchone()
    if not exists:
        print("Brak zapisanych prob AI.")
    else:
        print("MODEL | STATUS AI | KATEGORIA REGUL | INTENCJA REGUL | KATEGORIA AI | INTENCJA AI")
        for row in db.execute("""
            SELECT a.model, a.status, r.category, r.intent, a.category, a.intent
            FROM email_ai_shadow a
            JOIN email_results r USING (source, message_id)
            ORDER BY a.rowid DESC LIMIT 10
        """):
            print(*row, sep=" | ")
'@ | docker exec -i eshopi-imap-pilot-imap-pilot-1 python -B -
```

Dla tego przykładu oczekujemy `ok` i `needs_reply / shipment_status`. `processed=1` w logu nie oznacza samo w sobie, że AI zwróciło poprawny wynik. Sprawdź status w bazie. Kilka nowych wiadomości naraz oznacza kilka wpisów; sam wynik nie identyfikuje, który był mailem testowym. Zapytanie odczytuje tylko etykiety, nie treści.

Żeby wrócić do samych reguł:

```powershell
docker compose -p eshopi-imap-pilot -f compose.imap-pilot.yaml -f compose.imap-ai-shadow.yaml --profile pilot stop imap-pilot ollama
.\start-imap-pilot.ps1 -ImapHost $ImapHost -MailboxUser $MailboxUser -ConfirmNewMail
```

## 5. Lokalny panel wyników

Po utworzeniu bazy pilota uruchom:

```powershell
docker compose -f compose.mail-dashboard.yaml up -d
```

Otwórz [panel](http://127.0.0.1:8091/). Pokazuje maksymalnie 50 ostatnich wyników reguł, odświeża dane co 15 sekund i pozwala filtrować wiadomości wymagające odpowiedzi. Nie pokazuje treści ani wyniku AI. [mail_dashboard.py](../mail-api/mail_dashboard.py) udostępnia stronę i `GET /api/mail-results`; [mail_results.py](../mail-api/mail_results.py) odczytuje SQLite. Kontener montuje wolumen tylko do odczytu, a port jest dostępny wyłącznie lokalnie.

```powershell
docker compose -f compose.mail-dashboard.yaml stop dashboard
```

Jeśli port jest zajęty, ustaw przed startem `$env:ESHOPI_DASHBOARD_PORT = '8092'`. Jeśli pilot używa innego wolumenu niż domyślny, ustaw `ESHOPI_DASHBOARD_VOLUME` na jego rzeczywistą nazwę.

## 6. Demo n8n i FastAPI, bez prawdziwej skrzynki

```powershell
$env:N8N_PORT = '5681'
docker compose up -d --build
docker compose ps
docker compose logs --tail 30 mail-api
```

Otwórz [n8n](http://localhost:5681/) i zaimportuj [03-analiza-demo.json](../workflows/03-analiza-demo.json) przez **Import from File**, a następnie wybierz **Execute workflow**. Node **Analiza przez Python** wysyła fikcyjne wiadomości do `POST http://mail-api:8000/emails/analyze`. `mail-api` to nazwa usługi w sieci Compose, a `8000` to port aplikacji Python. Port `5681` to port n8n na Windows; bez nadpisania domyślny to `5680`.

Pierwsza analiza nowego identyfikatora daje `duplicate: false`, następna `true`. Wynik przeżywa restart `mail-api`, bo jego SQLite jest w wolumenie. [01-test-bez-skrzynki.json](../workflows/01-test-bez-skrzynki.json) to prosty test n8n. [02-imap-template.json](../workflows/02-imap-template.json) to osobny, nieaktywny szablon testowy IMAP, nie mechanizm używany przez pilota.

## 7. Osobny test AI bez prywatnej poczty

Przy działającym Dockerze i zbudowanym obrazie `eshopi-mail-api`:

```powershell
docker compose -f compose.ai-mail-demo.yaml up -d ollama
docker compose -f compose.ai-mail-demo.yaml exec -T ollama ollama pull qwen2.5:1.5b
docker compose -f compose.ai-mail-demo.yaml run --rm evaluation
docker compose -f compose.ai-mail-demo.yaml stop ollama
```

Pierwsze uruchomienie pobiera obraz i wagi. Po zatrzymaniu dema wagi pozostają w wolumenie, z którego korzysta `-AiShadow`. Demo używa 26 fikcyjnych maili (13 PL, 13 EN). [ai_mail_cases.py](../mail-api/ai_mail_cases.py) zawiera przykłady i oczekiwane etykiety, [ai_mail_ollama.py](../mail-api/ai_mail_ollama.py) zleca klasyfikację i waliduje JSON, a [ai_mail_demo.py](../mail-api/ai_mail_demo.py) porównuje reguły z AI oraz zapisuje przebieg. Szczegóły metryk i zapytanie o pomyłki: [test klasyfikacji AI](klasyfikacja-ai-demo.md).

## 8. Bazy i bezpieczeństwo

| Dane | Lokalizacja |
| --- | --- |
| Pilot IMAP | `/pilot-data/pilot.db` w wolumenie `eshopi-imap-pilot_imap_pilot_data` |
| Analizator demo n8n | `/data/mail-monitor.db` w osobnym wolumenie `mail_analysis_data` projektu Compose |
| Testy AI | `/results/ai-comparison.db` w wolumenie `eshopi-ai-mail-demo_ai_results` |
| Wagi Qwena | `eshopi-ai-mail-demo_ai_models` |

Pilot trzyma treść tymczasowo w lokalnej kolejce; tabele wyników nie zapisują kopii treści. Demo zapisuje treść tylko **fikcyjnych** maili, obok oczekiwanych i uzyskanych etykiet. Nie publikuj plików baz, prawdziwych wiadomości, `.env`, haseł ani poświadczeń n8n. Nie używaj `docker compose down -v`, jeśli chcesz zachować dane. Panel zostaw na adresie lokalnym.

## 9. Testy kodu i diagnostyka

Z katalogu repozytorium, po zbudowaniu obrazu:

```powershell
docker compose run --rm --no-deps -v ./mail-api:/app mail-api python -B -m unittest discover -s tests -t . -v
```

Testy są w [mail-api/tests](../mail-api/tests). Do dodatkowych prób służą osobne scenariusze: [odbiór IMAP](odbior-imap.md), [kolejka i restart](kolejka-poczty.md), [pilot](pilot-poczty.md) oraz [tryb porównawczy](imap-ai-shadow.md).

| Objaw | Co sprawdzić |
| --- | --- |
| Brak połączenia z `dockerDesktopLinuxEngine` | Uruchom Docker Desktop, poczekaj na silnik Linux i sprawdź `docker ps`. |
| `could not connect to ollama server` zaraz po starcie | Kontener wystartował, ale serwer mógł nie być gotowy. Uruchom `docker exec eshopi-imap-pilot-ollama-1 ollama list`. Gdy pojawi się `qwen2.5:1.5b`, ponów skrypt pilota. Jeśli błąd trwa, sprawdź `docker logs --tail 30 eshopi-imap-pilot-ollama-1`. |
| Kontener jest `Up`, ale nie ma `pilot_poll` | Sprawdź pierwszy terminal. Pilot może jeszcze czekać na wpisanie hasła albo próbować połączyć się z IMAP. |
| Nie ma `email_ai_shadow` | Sprawdź, czy pilot był uruchomiony z `-AiShadow`. Tabela powstaje przy pierwszym zapisie próby AI, nie przy starcie kontenera. |
| Kolejne cykle pokazują `queued=0` | Wyślij nową wiadomość po pierwszym poprawnym `pilot_poll` i sprawdź, czy dotarła do `INBOX`. |
| Panel pokazuje tylko wynik reguł | To oczekiwane. Wynik Qwena sprawdź zapytaniem w sekcja 4. |

Dalsze prace: [integracje i stan magazynowy](integracje.md). Projekt nie prowadzi jeszcze automatycznej obsługi wątków ani nie potwierdza jakości klasyfikacji na podstawie pojedynczego udanego maila.
