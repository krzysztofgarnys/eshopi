# Trwała kolejka poczty: etap testowy

`mail-api/mail_queue.py` zapisuje fikcyjną wiadomość przed analizą.
Osobny proces otwiera tę samą bazę SQLite po restarcie i podejmuje pracę.
Nie pobiera prawdziwych wiadomości z IMAP i nie wysyła odpowiedzi.
Istniejący endpoint `/emails/analyze` i workflow n8n pozostają bez zmian.

- Para `source` i `message_id` zapobiega powielaniu zadań i wyników.
- Przejściowy błąd klasyfikacji zostawia zadanie do ponowienia z opóźnieniem.
- Wynik i usunięcie oczekującej treści zatwierdzane są w jednej transakcji.
- Gdy podłączymy prawdziwy odbiór, użyjemy właściwego klucza IMAP
  (konto, folder, UIDVALIDITY, UID) i zapiszemy postęp odbioru w tej samej
  transakcji co kolejkę. Tego nie zapewnia sam ten moduł.
- W testach używaj tylko fikcyjnych danych i osobnej bazy. SQLite nie
  zapewnia tu szyfrowania przechowywanej treści ani jej bezpiecznego wymazania.

## Testy

W katalogu `mail-api`, w środowisku z zależnościami z `requirements.txt`:

```powershell
python -B -m unittest discover -s tests -t . -v
```

Test restartu kolejkuje wiadomość, uruchamia pracownika w osobnym procesie,
po czym uruchamia drugi taki proces i sprawdza, że nie ma już zadania.
Tryb `python -m mail_queue --db <plik> --watch` sprawdza kolejkę automatycznie.
Nie jest uruchamiany przez obecny Compose.

