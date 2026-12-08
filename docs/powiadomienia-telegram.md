# Powiadomienia Telegram (opcjonalne)

Pilot może wysłać do Twojego prywatnego czatu stały alert: „eShopi: nowy e-mail
wymaga odpowiedzi. Sprawdź skrzynkę.” Nie przekazuje treści, tematu,
nadawcy, załączników ani identyfikatora maila. Do Telegrama trafia tekst
alertu i identyfikator docelowego czatu. Decyduje wynik reguł `needs_reply`,
także przy `-AiShadow`. Bot nie odpowiada na e-maile i nie ma dostępu do skrzynki.

## Przygotowanie bota

1. W Telegramie otwórz oficjalnego [@BotFather](https://t.me/BotFather),
   użyj `/newbot` i utwórz bota przeznaczonego tylko do eShopi.
2. W projekcie utwórz folder `secrets`, a w nim plik `telegram-token`
   **bez rozszerzenia**. Zapisz w nim wyłącznie token bota. Folder jest
   ignorowany przez Git. Na serwerze Linux ogranicz dostęp poleceniami
   `chmod 700 secrets` i `chmod 600 secrets/telegram-token`. Nie wklejaj
   tokenu do czatu, URL-a w przeglądarce ani argumentów terminala.
3. Otwórz prywatny czat ze swoim botem i kliknij **Start** (lub wyślij
   `/start`). Nie używaj grupy i nie udostępniaj bota innym osobom.
4. Uruchom poniższe polecenie z katalogu repozytorium. Zwróci numer czatu;
   niczego nie wysyła. Użyj świeżego bota bez webhooka.

```powershell
$root = (Get-Location).Path
docker run --rm --mount "type=bind,source=$root\mail-api,target=/pilot-code,readonly" --mount "type=bind,source=$root\secrets\telegram-token,target=/run/secrets/telegram_bot_token,readonly" -w /pilot-code eshopi-mail-pilot python -B -m telegram_alerts chat-id
```

Na Linuksie odpowiednik z katalogu projektu to:

```bash
docker run --rm \
  --mount "type=bind,source=$PWD/mail-api,target=/pilot-code,readonly" \
  --mount "type=bind,source=$PWD/secrets/telegram-token,target=/run/secrets/telegram_bot_token,readonly" \
  -w /pilot-code eshopi-mail-pilot python -B -m telegram_alerts chat-id
```

## Włączenie powiadomień

Jeśli pilot już działa, zatrzymaj go poleceniem
`docker stop eshopi-imap-pilot-imap-pilot-1`. Włącz go ponownie z podanym
identyfikatorem prywatnego czatu (przykładowe dane poniżej):

```powershell
.\start-imap-pilot.ps1 -ImapHost imap.example.org -MailboxUser support@example.org -ConfirmNewMail -TelegramChatId 123456789
```

Opcjonalnie dodaj `-AiShadow`. Wpisz hasło IMAP w terminalu, tak jak wcześniej.
Skrypt dołącza `compose.imap-telegram.yaml` wyłącznie po podaniu ID czatu;
plik z tokenem jest montowany jako sekret tylko do odczytu. Przy ręcznym
starcie Compose na Linuksie dołącz ten plik przez `-f compose.imap-telegram.yaml`
i ustaw `ESHOPI_TELEGRAM_CHAT_ID` obok zmiennych IMAP. Zachowaj
`-p eshopi-imap-pilot`, żeby użyć tego samego wolumenu.

## Test i wyłączenie

Po pierwszym `pilot_poll` wyślij na swoją skrzynkę fikcyjny mail z treścią
`Gdzie jest moja paczka?`. Po przetworzeniu pilot spróbuje wysłać jeden
oczekujący alert w cyklu. `telegram_sent` w logu oznacza przyjęcie przez
Telegram. Przy niedostępności API kolejka ponawia próbę; w rzadkim przypadku,
gdy Telegram przyjął alert, ale odpowiedź zaginęła, alert może przyjść drugi raz.
Zmiana bota lub czatu nie przekierowuje oczekujących alertów do nowego odbiorcy.

Aby przestać wysyłać, zatrzymaj i uruchom pilota **bez** `-TelegramChatId`.
Nowe reguły i wyniki IMAP pozostają aktywne. Pilot nie nadrabia alertów
dla maili przetworzonych wtedy, gdy powiadomienia były wyłączone.
